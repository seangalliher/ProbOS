"""AD-1450 (#1946): a crew member's model change is found at the start, recorded once, and told once.

Real: ACM and its database, the crew's agents, their prompts and their chain, the model router, the model client up to
its transport, and in the last test the ship. Stand-ins: the rest of the runtime, the delivery of alerts, and the
answers of a model. The new modules are imported inside the tests, so that a tree without them fails test by test.
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest

from probos.acm import AgentCapitalService
from probos.bridge_alerts import AlertSeverity
from probos.cognitive.attention import estimate_tokens
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.crew_client import crew_client
from probos.cognitive.llm_client import MockLLMClient, OpenAICompatibleClient
from probos.cognitive.model_router import CrewModelProfiles, build_model_routing
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.analyze import AnalyzeHandler
from probos.cognitive.sub_tasks.compose import ComposeHandler
from probos.cognitive.sub_tasks.evaluate import EvaluateHandler
from probos.cognitive.sub_tasks.reflect import ReflectHandler
from probos.config import CognitiveConfig, ModelRoutingConfig, NatsConfig, SystemConfig
from probos.crew_utils import is_crew_agent
from probos.runtime import ProbOSRuntime
from probos.substrate.identity import generate_agent_id
from probos.types import LLMRequest, LLMResponse
from tests.fixtures.ad1028_golden._capture_golden import _empty_sensorium, dm_observation, wr_observation

LOGGER = "probos.crew_model_changes"
A, B, C = "model-a", "model-b", "model-c"
LONG = "m" * 130  # longer than the part of a name that an alert shows
SONNET, OPUS = "claude-sonnet-4-6", "claude-opus-4-6"
MODELS = {"fast": "model-f", "standard": "model-s", "deep": A}
INSTRUCTIONS = "INSTRUCTIONS-OF-THE-MEMBER"
ORIENTATION = "ORIENTATION-OF-THIS-START"
MEMBER_HEADER = "MODEL CHANGE RECORD (from the ship"
COUNSELOR_HEADER = "MODEL CHANGE RECORD FOR THE COUNSELOR"
CLAIMS = re.compile(r"re-?qualif|passed|verified|continuity|checked", re.IGNORECASE)


def _changes() -> Any:
    return importlib.import_module("probos.crew_model_changes")


def _records() -> Any:
    return importlib.import_module("probos.crew_model_records")


def _id(agent_type: str) -> str:
    return generate_agent_id(agent_type, agent_type, 0)


def _member(agent_type: str, *, callsign: str = "", sovereign_id: str = "") -> CognitiveAgent:
    """A crew member as a start makes her: a new object with her orientation and no notice."""
    agent = CognitiveAgent(agent_id=_id(agent_type), instructions=INSTRUCTIONS)
    agent.agent_type = agent_type
    agent.callsign = callsign or agent_type.title()
    agent.sovereign_id = sovereign_id or f"did-{agent_type}"
    agent._runtime = None
    agent._working_memory = None
    agent._dispatch_sensorium_async = _empty_sensorium  # type: ignore[method-assign]
    agent.set_orientation(ORIENTATION)
    return agent


def _crew(*agent_types: str) -> list[CognitiveAgent]:
    return [_member(agent_type) for agent_type in agent_types or ("architect", "scout")]


def _config(
    deep: str = A, *, fast: str = "model-f", standard: str = "model-s", routing: bool = True,
    ceiling: float | None = None, profiles: dict[str, dict[str, str]] | None = None,
) -> SystemConfig:
    return SystemConfig(
        cognitive=CognitiveConfig(llm_model_fast=fast, llm_model_standard=standard, llm_model_deep=deep),
        model_routing=ModelRoutingConfig(
            enabled=routing, cost_ceiling_per_million_output_tokens=ceiling, crew_model_profiles=profiles or {},
        ),
    )


async def _rows(data_dir: Path) -> list[dict[str, Any]]:
    async with aiosqlite.connect(data_dir / "acm.db") as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM crew_model_records ORDER BY id") as cursor:
            return [dict(row) for row in await cursor.fetchall()]


class Ship:
    """One data directory. Each ``start`` is a start of the ship over it, as far as this change is concerned."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.alerts: list[Any] = []
        self.answer: bool | Exception = True

    async def _deliver(self, alert: Any) -> bool:
        if isinstance(self.answer, Exception):
            raise self.answer
        if self.answer:
            self.alerts.append(alert)
        return self.answer

    async def start(self, config: SystemConfig, members: list[CognitiveAgent], *, bridge: bool = True) -> None:
        acm = AgentCapitalService(self.data_dir)
        try:
            await acm.start()
            await _changes().report_crew_model_changes(runtime=SimpleNamespace(
                acm=acm,
                registry=SimpleNamespace(all=lambda: members),
                ontology=None,
                config=config,
                model_router=build_model_routing(config),
                bridge_alerts=object() if bridge else None,
                ward_room_router=SimpleNamespace(deliver_bridge_alert=self._deliver),
            ))
        finally:
            await acm.stop()

    async def rows(self, agent_type: str = "") -> list[dict[str, Any]]:
        rows = await _rows(self.data_dir)
        return [row for row in rows if not agent_type or row["agent_id"] == _id(agent_type)]

    async def deep_changes(self, agent_type: str) -> list[tuple[str, str]]:
        """The events of a member: her model of the deep tier before and after each."""
        return [
            (json.loads(row["old_models"])["deep"], json.loads(row["new_models"])["deep"])
            for row in await self.rows(agent_type) if row["kind"] == "unannounced"
        ]


def _context(member: CognitiveAgent) -> str:
    """What her chain reads about this start: her orientation and the ship's notes after it."""
    return member._sensorium_temporal_context({})


def _given(members: list[CognitiveAgent]) -> list[int]:
    """How many notices of a change of her own each member has in her context."""
    return [_context(member).count(MEMBER_HEADER) for member in members]


def _loud(caplog: pytest.LogCaptureFixture, level: int = logging.INFO) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name == LOGGER and record.levelno >= level]


async def test_a_first_start_records_the_models_and_is_no_event(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(), crew)
    assert [
        (row["sovereign_id"], row["agent_id"], row["kind"], json.loads(row["old_models"]), json.loads(row["new_models"]))
        for row in await ship.rows()
    ] == [(f"did-{name}", _id(name), "first", {}, MODELS) for name in ("architect", "scout")]
    assert _given(crew) == [0, 0] and ship.alerts == [] and _loud(caplog) == []


@pytest.mark.parametrize(("name", "callsign"), [
    ("model-4-6", ""), ("vendor/Model-4-6", ""), ("model-4.6", ""), ("model-4-6", "Another"),
], ids=["same", "vendor-path-and-case", "dot-for-dash", "another-callsign"])
async def test_nothing_happens_when_her_models_did_not_change(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str, callsign: str,
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config("model-4-6"), [_member("scout")])
    before = await ship.rows()
    crew = [_member("scout", callsign=callsign)]
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(name), crew)
    assert await ship.rows() == before and len(before) == 1
    assert _given(crew) == [0] and ship.alerts == [] and _loud(caplog) == []


@pytest.mark.parametrize(("after", "affected"), [
    ({"deep": B}, ["architect", "scout"]),
    ({"profiles": {"scout": {"deep": B}}}, ["scout"]),
], ids=["ship-tier", "own-profile"])
async def test_a_change_is_one_event_with_both_names(
    tmp_path: Path, after: dict[str, Any], affected: list[str],
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())
    crew = _crew()
    await ship.start(_config(**after), crew)
    events = [row for row in await ship.rows() if row["kind"] != "first"]
    assert [
        (row["agent_id"], row["kind"], json.loads(row["old_models"]), json.loads(row["new_models"])) for row in events
    ] == [(_id(name), "unannounced", MODELS, MODELS | {"deep": B}) for name in affected]
    assert _given(crew) == [int(member.agent_type in affected) for member in crew]
    assert "than the one on record: deep: model-a -> model-b. " in _context(crew[1])
    assert len(ship.alerts) == 1


async def test_the_next_start_after_a_change_is_silent(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())
    await ship.start(_config(B), _crew())
    before, crew = await ship.rows(), _crew()
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.start(_config(B), crew)
    assert await ship.rows() == before and len(before) == 4
    assert _given(crew) == [0, 0] and len(ship.alerts) == 1 and _loud(caplog) == []


async def test_a_change_back_is_an_event_of_its_own(tmp_path: Path) -> None:
    ship = Ship(tmp_path)
    for deep in (A, B, A):
        await ship.start(_config(deep), _crew())
    assert await ship.deep_changes("scout") == [(A, B), (B, A)] and len(ship.alerts) == 2


@pytest.mark.parametrize(("config", "deep"), [
    ({"profiles": {"scout": {"deep": "own"}}}, "own"),
    ({"profiles": {"scout": {"fast": "own"}}}, A),
    ({"deep": SONNET, "fast": SONNET, "standard": SONNET, "ceiling": 20.0, "profiles": {"scout": {"deep": OPUS}}}, SONNET),
    ({"deep": OPUS, "fast": SONNET, "standard": SONNET, "ceiling": 20.0}, SONNET),
    ({"routing": False}, A),
], ids=["profile", "tier-left-out", "ceiling-excludes-it", "ship-tier-excluded", "routing-off"])
async def test_the_model_compared_is_the_one_a_call_asks_for_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, config: dict[str, Any], deep: str,
) -> None:
    """The record is compared with the request that the real client sends; only its transport is replaced."""
    ship, settings = Ship(tmp_path), _config(**config)
    await ship.start(settings, [_member("scout")])
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content)["model"])
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "pong"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        })

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", lambda client, tier: httpx.AsyncClient(
        base_url="https://offline.invalid/v1/", transport=httpx.MockTransport(answer),
    ))
    client = OpenAICompatibleClient(config=settings.cognitive, model_router=build_model_routing(settings))
    await crew_client(client, _id("scout")).complete(LLMRequest(prompt="ping", tier="deep"))
    assert asked == [deep]
    assert [json.loads(row["new_models"])["deep"] for row in await ship.rows()] == asked


async def test_a_table_that_cannot_be_made_turns_the_check_off_for_this_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    error: list[BaseException] = [OSError("the disk is full")]

    async def create(self: Any) -> None:
        raise error[0]

    with monkeypatch.context() as patch, caplog.at_level(logging.DEBUG, logger=LOGGER):
        patch.setattr(_records().CrewModelRecords, "create", create)
        acm = AgentCapitalService(tmp_path)
        try:
            await acm.start()
            assert acm._db is not None and acm.model_records is None
        finally:
            await acm.stop()

        caplog.clear()
        await ship.start(_config(B), crew)
        assert _given(crew) == [0, 0] and ship.alerts == [] and len(await ship.rows()) == 2
        [said] = [entry for entry in caplog.records if entry.name == "probos.crew_model_records"]
        assert said.levelno == logging.WARNING and "the next start tries again" in said.getMessage()
        assert _loud(caplog) == [] and len(_loud(caplog, logging.DEBUG)) == 1

        error[0] = asyncio.CancelledError()
        acm = AgentCapitalService(tmp_path)
        try:
            with pytest.raises(asyncio.CancelledError):
                await acm.start()
        finally:
            await acm.stop()

    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 1] and len(ship.alerts) == 1


async def test_one_members_failure_leaves_the_start_and_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, real = Ship(tmp_path), CrewModelProfiles.decide
    await ship.start(_config(), _crew())

    def decide(self: CrewModelProfiles, *, agent_id: str, tier: str) -> Any:
        if agent_id == _id("architect"):
            raise RuntimeError("no answer")
        return real(self, agent_id=agent_id, tier=tier)

    crew = _crew()
    with monkeypatch.context() as patch, caplog.at_level(logging.DEBUG, logger=LOGGER):
        patch.setattr(CrewModelProfiles, "decide", decide)
        await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and await ship.deep_changes("architect") == []
    [said] = _loud(caplog, logging.WARNING)
    assert _id("architect") in said and "the next start compares again" in said

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 0] and len(ship.alerts) == 2
    assert await ship.deep_changes("architect") == await ship.deep_changes("scout") == [(A, B)]


@pytest.mark.parametrize("method", ["newest", "unfinished"])
async def test_a_store_that_fails_does_not_stop_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, method: str,
) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), _crew())

    async def broken(*args: Any, **kwargs: Any) -> Any:
        raise OSError("the disk is gone")

    crew = _crew()
    with monkeypatch.context() as patch:
        patch.setattr(_records().CrewModelRecords, method, broken)
        await ship.start(_config(B), crew)
    assert _given(crew) == [0, 0] and ship.alerts == [] and _loud(caplog, logging.WARNING)

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 1] and len(ship.alerts) == 1


@pytest.mark.parametrize("observation", [
    dm_observation(), wr_observation(), {"intent": "proactive_think", "params": {}},
], ids=["direct_message", "ward_room_notification", "proactive_think"])
async def test_the_notice_is_in_each_kind_of_prompt_once(tmp_path: Path, observation: dict[str, Any]) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    prompt = await member._build_user_message(observation)
    assert prompt.count(MEMBER_HEADER) == 1 and prompt.count(ORIENTATION) == 1
    assert prompt.index(ORIENTATION) < prompt.index(MEMBER_HEADER)
    assert "so it did not tell you before" in prompt


async def _under_budget(member: CognitiveAgent, observation: dict[str, Any], budget: int) -> tuple[str, int]:
    """Her prompt under an attention budget, and the size of its sections as the budget counts them."""
    config = SystemConfig()
    config.memory.attention.enabled = True
    config.memory.attention.token_budget = budget
    member._runtime = SimpleNamespace(config=config)
    member._compose_organs()
    prompt = await member._build_user_message(dict(observation))
    faculty = member._active_attention_faculty()
    assert faculty is not None and faculty.last_audit is not None, "premise: a budget is in force"
    return prompt, faculty.last_audit["used_tokens"]


@pytest.mark.parametrize("observation", [
    dm_observation() | {"params": {"text": "word " * 600}}, wr_observation() | {"context": "word " * 600},
], ids=["direct_message", "ward_room_notification"])
async def test_a_finite_budget_cuts_other_sections_before_the_notice(
    tmp_path: Path, observation: dict[str, Any],
) -> None:
    """With room everything stays; with too little the orientation goes, and the words and the notice stay."""
    ship, member = Ship(tmp_path), _member("scout")
    member.set_orientation(ORIENTATION + " detail" * 100)
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    _, size = await _under_budget(member, observation, 100_000)
    assert size - 60 >= 1000, "premise: both budgets below are ones that the configuration allows"

    for budget, orientations in ((size + 60, 1), (size - 60, 0)):
        prompt, used = await _under_budget(member, observation, budget)
        assert used <= budget
        assert prompt.count(MEMBER_HEADER) == 1 and prompt.count(ORIENTATION) == orientations
        assert "word word" in prompt and "=== CROSS-TIER KNOWLEDGE" in prompt


@pytest.mark.parametrize(("full", "quiet"), [
    (dm_observation() | {"params": {"text": "word " * 790}}, dm_observation()),
    (wr_observation() | {"context": "word " * 740}, wr_observation()),
], ids=["direct_message", "ward_room_notification"])
async def test_words_that_fill_the_budget_stay_and_the_next_turn_has_the_notice(
    tmp_path: Path, full: dict[str, Any], quiet: dict[str, Any],
) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    prompt, used = await _under_budget(member, full, 1000)
    assert "word word" in prompt and MEMBER_HEADER not in prompt and used <= 1000
    prompt, used = await _under_budget(member, quiet, 1000)
    assert prompt.count(MEMBER_HEADER) == 1 and used <= 1000


async def test_a_notice_is_short_whatever_the_names(tmp_path: Path) -> None:
    ship, member = Ship(tmp_path), _member("scout")
    first, second = (_config(name * 1000, fast=name * 1000, standard=name * 1000) for name in "ab")
    await ship.start(first, [_member("scout")])
    await ship.start(second, [member])
    notice = member._orientation_notes
    assert notice.count(" -> ") == 3 and estimate_tokens(notice) <= 400


class _Mind:
    """Answers each model step of the chain in its own form, and keeps what it was sent."""

    ANSWERS = (
        '{"intended_actions": ["ward_room_post"], "contribution_assessment": "RESPOND", '
        '"composition_brief": {"situation": "quiet"}}',
        "Nothing to add.",
        '{"pass": true, "score": 0.9, "criteria": {}, "recommendation": "approve"}',
        '{"output": "Nothing to add.", "revised": false}',
    )

    def __init__(self) -> None:
        self.sent: list[str] = []

    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.sent.append(f"{request.system_prompt}\n{request.prompt}")
        return LLMResponse(
            content=self.ANSWERS[len(self.sent) - 1], model="test-model", tokens_used=10, prompt_tokens=5,
            completion_tokens=5,
        )


async def _run_chain(member: CognitiveAgent, observation: dict[str, Any]) -> tuple[list[str], set[str]]:
    """What each model step of her chain was sent, and the names of what the chain hands to its steps."""
    mind, handed = _Mind(), set[str]()

    async def query(spec: SubTaskSpec, context: dict[str, Any], prior_results: list[SubTaskResult]) -> SubTaskResult:
        handed.update(context)
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name)

    executor = SubTaskExecutor()
    executor.register_handler(SubTaskType.QUERY, query)
    for step, handler in (
        (SubTaskType.ANALYZE, AnalyzeHandler), (SubTaskType.COMPOSE, ComposeHandler),
        (SubTaskType.EVALUATE, EvaluateHandler), (SubTaskType.REFLECT, ReflectHandler),
    ):
        executor.register_handler(step, handler(llm_client=mind, runtime=None))
    member.set_sub_task_executor(executor)
    observation["intent_id"] = "intent-1"
    decision = await member._execute_chain_with_intent_routing(observation)
    assert decision is not None, "premise: the chain ran to its end"
    return mind.sent, handed


@pytest.mark.parametrize("observation", [
    wr_observation(), {"intent": "proactive_think", "context": "", "params": {"context_parts": {}}},
], ids=["ward_room_notification", "proactive_think"])
async def test_the_notice_reaches_each_model_step_of_the_chain(tmp_path: Path, observation: dict[str, Any]) -> None:
    """ANALYZE, COMPOSE, EVALUATE and REFLECT, in this order, each once."""
    ship, member = Ship(tmp_path), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    sent, _ = await _run_chain(member, dict(observation))
    assert [text.count(MEMBER_HEADER) for text in sent] == [1, 1, 1, 1]


def _temporal_off(*members: CognitiveAgent) -> None:
    """What ``_build_temporal_context`` returns with ``temporal.enabled: false``."""
    for member in members:
        member._build_temporal_context = lambda: ""  # type: ignore[method-assign]


@pytest.mark.parametrize(("temporal", "added"), [
    (True, {"_ship_note_section"}), (False, {"_ship_note_section", "_temporal_context"}),
], ids=["temporal-on", "temporal-off"])
async def test_a_chain_without_a_note_is_handed_no_key_more(
    tmp_path: Path, temporal: bool, added: set[str],
) -> None:
    """The journal keeps how many keys a step was handed, so a member without a note must have as many as before."""
    ship, member, other = Ship(tmp_path), _member("scout"), _member("scout")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    if not temporal:
        _temporal_off(member, other)
    _, noted = await _run_chain(member, wr_observation())
    _, plain = await _run_chain(other, wr_observation())
    assert ("_temporal_context" in plain) is temporal, "premise: the setting decides whether there is temporal text"
    assert plain <= noted and noted - plain == added


@pytest.mark.parametrize("temporal", [True, False], ids=["temporal-on", "temporal-off"])
async def test_a_chain_observation_used_again_keeps_no_cleared_note(tmp_path: Path, temporal: bool) -> None:
    """A new orientation drops the notes, also for a chain that runs again on the same observation."""
    ship, member, observation = Ship(tmp_path), _member("scout"), wr_observation()
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [member])
    if not temporal:
        _temporal_off(member)
    sent, _ = await _run_chain(member, observation)
    assert [text.count(MEMBER_HEADER) for text in sent] == [1, 1, 1, 1]
    member.set_orientation(ORIENTATION)
    sent, handed = await _run_chain(member, observation)
    assert [text.count(MEMBER_HEADER) for text in sent] == [0, 0, 0, 0] and "_ship_note_section" not in handed


async def test_one_alert_names_everybody_the_change_concerns(tmp_path: Path) -> None:
    ship, types = Ship(tmp_path), ("architect", "scout", "engineering_officer")
    await ship.start(_config(), _crew(*types))
    await ship.start(_config(B), _crew(*types))
    [alert] = ship.alerts
    assert (alert.severity, alert.title) == (AlertSeverity.ADVISORY, "Model change: 3 crew members")
    assert "for Architect, Scout, Engineering_Officer: deep: model-a -> model-b." in alert.detail
    assert "3 of 3 were given a notice" in alert.detail

    ship.alerts.clear()
    await ship.start(_config(C, profiles={"scout": {"deep": "own"}}), _crew(*types))
    details = {alert.title: alert.detail for alert in ship.alerts}
    assert set(details) == {"Model change: 2 crew members", "Model change: Scout"} and len(ship.alerts) == 2
    assert "for Architect, Engineering_Officer: deep: model-b -> model-c." in details["Model change: 2 crew members"]
    assert "deep: model-b -> own." in details["Model change: Scout"]


@pytest.mark.parametrize(("starts", "titles"), [
    ([
        (_config("model-4.6"), ("architect",)), (_config("model-4-6"), ("architect", "scout")),
        (_config(B), ("architect", "scout")),
    ], ["Model change: 2 crew members"]),
    ([
        (_config(), ("architect", "scout")),
        (_config(LONG + "-one", profiles={"scout": {"deep": LONG + "-two"}}), ("architect", "scout")),
    ], ["Model change: Architect", "Model change: Scout"]),
], ids=["another-spelling-on-record", "names-with-one-start"])
async def test_members_share_an_alert_when_their_change_is_the_same_one(
    tmp_path: Path, starts: list[tuple[SystemConfig, tuple[str, ...]]], titles: list[str],
) -> None:
    ship = Ship(tmp_path)
    for config, types in starts:
        await ship.start(config, _crew(*types))
    assert sorted(alert.title for alert in ship.alerts) == titles


@pytest.mark.parametrize(("answer", "bridge"), [
    (False, True), (RuntimeError("no Ward Room"), True), (True, False),
], ids=["refused", "raised", "no-bridge-alerts"])
async def test_an_alert_that_was_not_posted_is_sent_at_the_next_start(
    tmp_path: Path, answer: bool | Exception, bridge: bool,
) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    ship.answer = answer
    await ship.start(_config(B), crew, bridge=bridge)
    assert ship.alerts == [] and _given(crew) == [1, 1]

    ship.answer, crew = True, _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 0]
    [alert] = ship.alerts
    assert "2 of 2 were given a notice" in alert.detail

    await ship.start(_config(B), _crew())
    assert len(ship.alerts) == 1 and len(await ship.rows()) == 4


async def test_a_member_who_is_not_aboard_keeps_her_record(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())
    await ship.start(_config(B), _crew("architect"))
    assert [row["kind"] for row in await ship.rows("scout")] == ["first"]
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and await ship.deep_changes("scout") == [(A, B)]
    assert len(ship.alerts) == 2 and len(await ship.rows()) == 4


async def test_a_successor_in_the_same_post_starts_her_own_record(tmp_path: Path) -> None:
    ship, successor = Ship(tmp_path), _member("scout", sovereign_id="did-successor")
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [successor])
    assert [(row["sovereign_id"], row["kind"]) for row in await ship.rows()] == [
        ("did-scout", "first"), ("did-successor", "first"),
    ]
    assert _given([successor]) == [0] and ship.alerts == []


async def test_a_notice_that_could_not_be_given_is_given_at_the_next_start(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew()
    await ship.start(_config(), _crew())

    def broken(note: str) -> None:
        raise RuntimeError("no orientation")

    crew[1].add_orientation_note = broken  # type: ignore[method-assign]
    await ship.start(_config(B), crew)
    assert _given(crew) == [1, 0]
    [alert] = ship.alerts
    assert "1 of 2 were given a notice" in alert.detail

    crew = _crew()
    await ship.start(_config(B), crew)
    assert _given(crew) == [0, 1] and len(ship.alerts) == 1


async def test_the_counselor_has_one_entry_about_the_others(tmp_path: Path) -> None:
    def crew() -> list[CognitiveAgent]:
        return [_member("counselor", callsign="Troi"), _member("scout")]

    ship, second, third = Ship(tmp_path), crew(), crew()
    await ship.start(_config(), crew())
    await ship.start(_config(B), second)
    counselor, scout = (_context(member) for member in second)
    assert counselor.count(COUNSELOR_HEADER) == 1 and COUNSELOR_HEADER not in scout
    entry = counselor.partition(COUNSELOR_HEADER)[2]
    assert "Scout: deep: model-a -> model-b (found " in entry and "Troi" not in entry
    assert "It assigns you no duty." in entry and _given(second) == [1, 1]

    await ship.start(_config(B, profiles={"counselor": {"deep": "own"}}), third)
    assert _given(third) == [1, 0] and COUNSELOR_HEADER not in _context(third[0])


async def test_a_counselor_entry_that_fails_is_said_and_not_repeated(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, second, third = Ship(tmp_path), _crew("counselor", "scout"), _crew("counselor", "scout")
    await ship.start(_config(), _crew("counselor", "scout"))
    add = second[0].add_orientation_note

    def broken(note: str) -> None:
        if COUNSELOR_HEADER in note:
            raise RuntimeError("no orientation")
        add(note)

    second[0].add_orientation_note = broken  # type: ignore[method-assign]
    await ship.start(_config(B), second)
    assert _given(second) == [1, 1] and len(ship.alerts) == 1
    [said] = _loud(caplog, logging.WARNING)
    assert _id("counselor") in said and "the start goes on" in said and "is not given again" in said

    await ship.start(_config(B), third)
    assert _given(third) == [0, 0] and COUNSELOR_HEADER not in _context(third[0])
    assert len(ship.alerts) == 1


async def test_no_text_claims_a_test_that_was_not_made(tmp_path: Path) -> None:
    ship, crew = Ship(tmp_path), _crew("counselor", "scout")
    await ship.start(_config(), _crew("counselor", "scout"))
    await ship.start(_config(B), crew)
    texts = [_context(member).partition(ORIENTATION)[2] for member in crew]
    texts += [f"{alert.title}\n{alert.detail}" for alert in ship.alerts]
    assert len(texts) >= 3
    for text in texts:
        assert CLAIMS.search(text) is None and "has not tested" in text, text


async def test_a_record_holds_names_ids_and_times_only(tmp_path: Path) -> None:
    ship = Ship(tmp_path)
    await ship.start(_config(), [_member("scout")])
    await ship.start(_config(B), [_member("scout")])
    rows = await ship.rows()
    assert list(rows[0]) == [
        "id", "sovereign_id", "agent_id", "kind", "old_models", "new_models", "found_at", "told_at", "alerted_at",
    ]
    assert [(row["told_at"] is None, row["alerted_at"] is None) for row in rows] == [(True, True), (False, False)]
    assert {row["sovereign_id"] for row in rows} == {"did-scout"}
    assert [set(json.loads(row["new_models"])) for row in rows] == [set(MODELS)] * 2
    stored = json.dumps(rows)
    assert not [text for text in (INSTRUCTIONS, ORIENTATION, MEMBER_HEADER) if text in stored]


class _FailingCommit:
    """ACM's own connection, whose commit fails."""

    def __init__(self, db: Any) -> None:
        self._db = db

    def __getattr__(self, name: str) -> Any:
        return getattr(self._db, name)

    async def commit(self) -> None:
        raise OSError("the disk is full")


async def test_a_write_that_fails_leaves_nothing_for_a_later_commit(tmp_path: Path) -> None:
    acm = AgentCapitalService(tmp_path)
    await acm.start()
    try:
        assert acm.model_records is not None
        records = _records().CrewModelRecords(_FailingCommit(acm._db), asyncio.Lock())
        with pytest.raises(OSError, match="the disk is full"):
            await records.add(
                sovereign_id="did-scout", agent_id=_id("scout"), kind="first", old_models={}, new_models=MODELS,
                found_at=1.0,
            )
        await acm._db.commit()  # the next writer of the shared connection
    finally:
        await acm.stop()
    assert await _rows(tmp_path) == []


async def test_a_started_ship_finds_the_change_and_tells_it_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole path over one data directory: the configuration, the start, the prompt, the Ward Room, the record."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data_dir))  # for what does not take the runtime's data_dir
    aboard: list[list[str]] = []  # from the registry, not from the record
    told: list[list[int]] = []
    alerts: list[int] = []
    kinds: list[dict[str, list[str]]] = []
    for deep in (SONNET, OPUS, OPUS):
        config = SystemConfig()
        config.cognitive.llm_model_deep = deep
        config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
        config.onboarding.naming_ceremony = False
        config.proactive_cognitive.enabled = False
        config.qa.enabled = False
        config.archive.enabled = False  # an empty archive path is not under data_dir
        config.ward_room.enabled = True
        config.bridge_alerts.enabled = True
        assert config.nats.enabled is False, "premise: this start contacts no broker"
        runtime = ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())
        try:
            await runtime.start()
            crew = [agent for agent in runtime.registry.all() if is_crew_agent(agent, runtime.ontology)]
            aboard.append(sorted(agent.id for agent in crew))
            told.append(_given(crew))
            channel = await runtime.ward_room.get_channel_by_type("ship")
            threads = await runtime.ward_room.list_threads(channel.id)
            alerts.append(sum("Model change:" in thread.title for thread in threads))
        finally:
            await runtime.stop()
        rows = await _rows(data_dir)
        kinds.append({
            kind: sorted(row["agent_id"] for row in rows if row["kind"] == kind) for kind in ("first", "unannounced")
        })
    everybody = aboard[0]
    assert len(everybody) > 1 and aboard == [everybody] * 3, "premise: one crew of several members at each start"
    assert kinds == [
        {"first": everybody, "unannounced": []}, {"first": everybody, "unannounced": everybody},
        {"first": everybody, "unannounced": everybody},
    ]
    assert told == [[0] * len(everybody), [1] * len(everybody), [0] * len(everybody)] and alerts == [0, 1, 1]
