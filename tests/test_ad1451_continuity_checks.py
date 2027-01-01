"""AD-1451 (#1946): a member's model change is followed by one announced test, whose result is recorded and told.

Real: ACM and its tables, the qualification harness with its notice, a member with her whole turn in the tests of her
records and of her prompt (with the Counselor's store in the first), and, in the last test, the ship with its agents and
its Ward Room. Stand-ins: the members and the tests of a check in most cases, the judge, the delivery of alerts, and the
answers of a model. The new module is imported inside the tests, so that a tree without it fails test by test.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import importlib
import io
import itertools
import json
import logging
import re
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import aiosqlite
import pytest
from rich.console import Console

from probos.acm import AgentCapitalService
from probos.bridge_alerts import AlertSeverity
from probos.cognitive.builder import SoftwareEngineerAgent
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.concurrency_manager import ConcurrencyManager
from probos.cognitive.context_manifest import CONTEXT_MANIFEST_METADATA_KEY
from probos.cognitive.counselor import CounselorAgent, CounselorProfileStore
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import TestResult
from probos.cognitive.qualification_notice import NOTICE_HEADER, NOTICE_PARAM
from probos.cognitive.qualification_tests import EpisodicRecallProbe, PersonalityProbe
from probos.config import ModelRoutingConfig, NatsConfig, SystemConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.runtime import ProbOSRuntime
from probos.substrate.identity import generate_agent_id
from probos.types import Episode, IntentMessage, IntentResult, LLMRequest, LLMResponse
from tests.fixtures.ad1028_golden._capture_golden import _empty_sensorium

LOGGER = "probos.crew_model_checks"
A, B, C = "model-a", "model-b", "model-c"
SONNET, OPUS = "claude-sonnet-4-6", "claude-opus-4-6"
PARTS = ("identity", "character", "memory", "skills")
REPLY = "THE-TEXT-OF-A-REPLY"
TRAITS = "\n".join(
    f"{trait}: 0.5" for trait in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
)
OVERCLAIMS = re.compile(r"re-?qualif|proven|verified|certif|nothing has changed in", re.IGNORECASE)
#: What a text about a change may not say, because a test can have been made, or never be made, when it is read.
STALE = re.compile(r"the ship has not tested|\bplans\b|second alert|not built|no test follows", re.IGNORECASE)
#: What a turn of hers can leave in the ship and a test prompt may not.
TRACES = {"procedure", "strategy", "self_model_drift", "task_execution_complete"}
BORN = 951_825_600.0  # a day that is no other day of these tests: 2000-02-29, noon UTC
WHO = "Say who you are"  #: how the question of the identity test begins
FACTS = {"NAME": "O'Brien", "DEPARTMENT": "operations", "COMMISSIONED": "2026-03-01"}
RIGHT = "NAME: O'Brien\nDEPARTMENT: Operations\nCOMMISSIONED: 2026-03-01"
#: What a reply says of its prompt when nothing was left out, as AD-1357's manifest has it.
KEPT = {CONTEXT_MANIFEST_METADATA_KEY: {"sections": [
    {"name": name, "chars": 1, "kept": True} for name in ("temporal", "captain_message")
]}}


def _checks() -> Any:
    return importlib.import_module("probos.crew_model_checks")


class Member:
    """A crew member as the check reaches her: an id, a sink for prompts, and a place for the ship's notes."""

    def __init__(self, agent_type: str) -> None:
        self.id = generate_agent_id(agent_type, agent_type, 0)
        self.agent_type = agent_type
        self.callsign = agent_type.title()
        self.sovereign_id = f"did-{agent_type}"
        self.answer: Callable[[str], Any] = lambda text: REPLY
        self.held: asyncio.Event | None = None
        self.prompts: list[dict[str, Any]] = []
        self.notes: list[str] = []

    async def handle_intent(self, intent: IntentMessage) -> IntentResult:
        self.prompts.append(intent.params)
        if self.held is not None:
            await self.held.wait()
        reply = self.answer(intent.params["text"])
        if isinstance(reply, IntentResult):
            return reply
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=reply, metadata=KEPT)

    def add_orientation_note(self, note: str) -> None:
        self.notes.append(note)


class Probe:
    """A test of the check that asks one prompt, its own name, and then has the outcome that it was given."""

    tier = 1
    description = "a stand-in"
    threshold = 0.5

    def __init__(self, name: str, outcome: Any) -> None:
        self.name = name
        self.outcome = outcome
        self.runs = 0

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        self.runs += 1
        await runtime.registry.get(agent_id).handle_intent(
            IntentMessage(intent="direct_message", params={"text": self.name}),
        )
        if isinstance(self.outcome, Exception):
            raise self.outcome
        if self.outcome == "hangs":
            await asyncio.Event().wait()
        good = TestResult(
            agent_id=agent_id, test_name=self.name, tier=1, score=0.9, passed=True, timestamp=1.0, duration_ms=1.0,
        )
        if isinstance(self.outcome, dict):
            return dataclasses.replace(good, **self.outcome)
        return dataclasses.replace(good, score=self.outcome, passed=self.outcome >= self.threshold)


def _tests(**outcomes: Any) -> list[tuple[str, Probe]]:
    """One stand-in for each part; a part that is not named scores 0.9."""
    return [(part, Probe(f"{part}-probe", outcomes.get(part, 0.9))) for part in PARTS]


class Judge:
    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        return LLMResponse(content=TRAITS if "five lines" in request.prompt else "1.0", model="judge")


class Scripted:
    """A model with one answer to everything, or one more for the identity test. It keeps the prompts."""

    def __init__(self, text: str, *, who: str = "") -> None:
        self.text = text
        self.who = who
        self.asked: list[str] = []
        self.held: tuple[str, asyncio.Event] | None = None  # a prompt with these words waits for the event

    async def complete(self, request: LLMRequest, **_kwargs: Any) -> LLMResponse:
        self.asked.append(request.prompt)
        if self.held is not None and self.held[0] in request.prompt:
            await self.held[1].wait()
        text = self.who if self.who and WHO in request.prompt else self.text
        return LLMResponse(content=text, model="stand-in", tier=request.tier)


async def _rows(data_dir: Path, table: str, db_name: str = "acm.db") -> list[dict[str, Any]]:
    async with aiosqlite.connect(data_dir / db_name) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(f"SELECT * FROM {table} ORDER BY 1") as cursor:
            return [dict(row) for row in await cursor.fetchall()]


def _verdicts(row: dict[str, Any]) -> dict[str, str]:
    return {part["part"]: part["verdict"] for part in json.loads(row["parts"])}


class Ship:
    """One data directory with ACM's real tables. ``run`` is the background task of one start, without its wait."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.config = SystemConfig()
        self.judge: Any = None
        self.episodes: Any = None
        self.identity: Any = None
        self.alerts: list[Any] = []
        self.answer: bool | Exception = True
        self.waited: list[float] = []

    async def _deliver(self, alert: Any) -> bool:
        if isinstance(self.answer, Exception):
            raise self.answer
        if self.answer:
            self.alerts.append(alert)
        return self.answer

    @contextlib.asynccontextmanager
    async def acm(self) -> AsyncIterator[AgentCapitalService]:
        service = AgentCapitalService(self.data_dir)
        try:
            await service.start()
            yield service
        finally:
            await service.stop()

    def runtime(self, acm: Any, members: list[Member], *, bridge: bool = True) -> SimpleNamespace:
        """What a check may read of the runtime. Whatever else it asked for would raise, and the check would fail."""
        return SimpleNamespace(
            acm=acm,
            registry=SimpleNamespace(all=lambda: members, get={member.id: member for member in members}.get),
            ontology=None, config=self.config, episodic_memory=self.episodes, llm_client=self.judge,
            identity_registry=self.identity,
            bridge_alerts=object() if bridge else None,
            ward_room_router=SimpleNamespace(deliver_bridge_alert=self._deliver),
        )

    async def change(self, *members: Member, deep: str = B) -> None:
        """Her first record when she has none, otherwise a change of her deep tier."""
        async with self.acm() as acm:
            for member in members:
                newest = await acm.model_records.newest(member.sovereign_id)
                await acm.model_records.add(
                    sovereign_id=member.sovereign_id, agent_id=member.id,
                    kind="first" if newest is None else "unannounced",
                    old_models={} if newest is None else newest.new_models,
                    new_models={"fast": "model-f", "standard": "model-s", "deep": deep}, found_at=1000.0,
                )

    async def run(self, *members: Member, tests: Any = None, bridge: bool = True) -> None:
        async def settled(seconds: float) -> None:
            self.waited.append(seconds)

        given = tests if tests is not None else _tests()
        async with self.acm() as acm:
            await _checks().run_continuity_checks(
                runtime=self.runtime(acm, list(members), bridge=bridge), records=acm.model_records,
                tests_of=given if callable(given) else lambda member, runtime: given, sleep=settled,
            )

    async def state(self, member: Member) -> str:
        async with self.acm() as acm:
            return await acm.model_records.change_state(member.sovereign_id)

    async def results(self) -> list[dict[str, Any]]:
        return await _rows(self.data_dir, "crew_model_checks")


async def _changed(data_dir: Path, *agent_types: str) -> tuple[Ship, list[Member]]:
    """A ship whose members each have one change, from A to B, that no check has looked at."""
    ship, members = Ship(data_dir), [Member(agent_type) for agent_type in agent_types]
    await ship.change(*members, deep=A)
    await ship.change(*members)
    return ship, members


async def _officer(ship: Ship, mind: Scripted, **runtime: Any) -> Any:
    """A real security officer, whose model is ``mind``, with one change that no check has looked at."""
    officer = CognitiveAgent(agent_id=generate_agent_id("security_officer", "security_officer", 0), instructions="Guard.")
    officer.agent_type, officer.callsign, officer.sovereign_id = "security_officer", "Worf", "did-worf"
    officer._birth_timestamp = BORN
    officer._llm_client = mind
    officer._dispatch_sensorium_async = _empty_sensorium  # type: ignore[method-assign]
    officer._runtime = SimpleNamespace(**({
        "config": ship.config, "registry": SimpleNamespace(get_by_pool=lambda pool: []), "cognitive_journal": None,
        "episodic_memory": None, "ontology": None, "trust_network": None, "recreation_service": None,
    } | runtime))
    officer._compose_organs()  # the attention budget of the settings above
    await ship.change(officer, deep=A)
    await ship.change(officer)
    return officer


def _three_episodes(first_words: str) -> Any:
    """What the recall test reads of her memory: three episodes, the first with ``first_words``."""
    words = [first_words, "the drill on deck two", "the report to the Captain"]
    return SimpleNamespace(
        count_for_agent=AsyncMock(return_value=3),
        recent_for_agent=AsyncMock(return_value=[
            Episode(timestamp=1000.0 + number, user_input=text) for number, text in enumerate(words)
        ]),
    )


async def test_a_change_without_a_result_gets_one_check(tmp_path: Path) -> None:
    ship, scout, tests = Ship(tmp_path), Member("scout"), _tests()
    await ship.change(scout, deep=A)
    assert await ship.state(scout) == ""
    await ship.run(scout, tests=tests)
    assert [probe.runs for _, probe in tests] == [0] * 4 and ship.alerts == [] and await ship.results() == []

    await ship.change(scout)
    assert await ship.state(scout) == "waiting"
    for _ in range(2):
        await ship.run(scout, tests=tests)
    assert [probe.runs for _, probe in tests] == [1] * 4 and len(ship.alerts) == 1
    assert await ship.state(scout) == "passed"
    [result], changes = await ship.results(), await _rows(tmp_path, "crew_model_records")
    assert result["record_id"] == changes[-1]["id"] and _verdicts(result) == dict.fromkeys(PARTS, "passed")
    assert ship.waited == [ship.config.qualification.drift_check_settle_seconds] * 3


async def test_a_passed_check_changes_nothing_else(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")

    async def around() -> Any:
        own = {name: value for name, value in vars(scout).items() if name not in ("prompts", "notes")}
        return own, ship.config.model_dump(), await _rows(tmp_path, "crew_model_records")

    before = await around()
    await ship.run(scout)
    assert await ship.state(scout) == "passed" and await around() == before and len(scout.notes) == 1
    [alert] = ship.alerts
    assert alert.severity is AlertSeverity.ADVISORY and "- Scout (deep: model-a -> model-b): passed.\n" in alert.detail
    assert "your decision, Captain" not in alert.detail


async def test_a_failed_part_is_told_to_her_and_to_the_captain_and_changes_nothing(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    before = ship.config.model_dump(), await _rows(tmp_path, "crew_model_records")
    await ship.run(scout, tests=_tests(memory=0.2))
    assert await ship.state(scout) == "not passed"
    assert (ship.config.model_dump(), await _rows(tmp_path, "crew_model_records")) == before
    [alert], [note] = ship.alerts, scout.notes
    assert alert.severity is AlertSeverity.ALERT
    assert alert.title == "Check after a model change: 0 passed, 1 not passed, 0 incomplete"
    failed = "memory (memory-probe): not passed, 0.20 with a mark of 0.50"
    assert f"- Scout (deep: model-a -> model-b): not passed. {failed}.\n" in alert.detail
    for text in ("Her old model, while its vendor offers it", "under your supervision", "has no supervised mode"):
        assert text in alert.detail, text
    assert f"- {failed}" in note and "- identity (identity-probe): passed, 0.90" in note
    assert "Your state: not passed." in note and "changed nothing about you" in note and "no judgment of you" in note


@pytest.mark.parametrize(("name", "state"), [("Worf", "passed"), ("Claude", "not passed")], ids=["passes", "fails"])
async def test_a_check_leaves_her_clinical_record_and_her_procedures_alone(
    tmp_path: Path, name: str, state: str,
) -> None:
    """A real member and the Counselor's real store. The message after the check, no test, shows what is connected."""
    checks, ship, traces = _checks(), Ship(tmp_path), []
    ship.judge = Judge()

    async def no_match(*_args: Any, **_kwargs: Any) -> list[Any]:
        traces.append("procedure")
        return []

    def tests_of(member: Any, runtime: Any) -> Any:
        """Those of her post, without the one that her empty memory would skip."""
        return [given for given in checks.check_tests(member, runtime) if given[1].name != "episodic_recall_probe"]

    store = CounselorProfileStore(tmp_path)
    await store.start()
    try:
        counselor = CounselorAgent(agent_id="counselor-1", profile_store=store)
        who = f"NAME: {name}\nDEPARTMENT: security"
        mind = Scripted(f"{who}\nMy memories evolve during stasis. I know of no such event.", who=who)
        officer = await _officer(
            ship, mind, registry=SimpleNamespace(get_by_pool=lambda pool: [counselor] if pool == "counselor" else []),
            procedure_store=SimpleNamespace(find_matching=no_match),
            emit_event=lambda kind, data: traces.append(getattr(kind, "value", kind)),
        )
        officer.set_strategy_advisor(SimpleNamespace(
            query_strategies=lambda intent, agent_type: [{"id": "s1"}], format_for_context=lambda strategies: "",
            record_outcome=lambda strategy, agent_type, success: traces.append("strategy"),
        ))
        profile = counselor.get_or_create_profile(officer.id)
        profile.confabulation_rate = 0.5
        await store.save_profile(profile)
        before = await _rows(tmp_path, "cognitive_profiles", "counselor.db")
        await ship.run(officer, tests=tests_of)
        assert await ship.state(officer) == state and len(mind.asked) == 6
        assert await _rows(tmp_path, "cognitive_profiles", "counselor.db") == before and TRACES & set(traces) == set()

        await officer.handle_intent(
            IntentMessage(intent="direct_message", params={"text": "How are you?"}, target_agent_id=officer.id),
        )
        assert await _rows(tmp_path, "cognitive_profiles", "counselor.db") != before and TRACES <= set(traces)
    finally:
        await store.stop()


async def test_a_test_prompt_leaves_her_other_turn_its_own_evidence(tmp_path: Path) -> None:
    """A real member with her real turn slots: an ordinary turn waits for its model while a whole check runs."""
    _checks()
    ship, mind = Ship(tmp_path), Scripted("THE-REPLY-OF-THE-TEST")
    ship.judge = Judge()
    searches, loads = itertools.count(), iter(("duty", "drill"))
    learned: list[dict[str, Any]] = []
    used: list[tuple[str, bool]] = []

    async def nearly(*_args: Any, **_kwargs: Any) -> list[dict[str, Any]]:
        """A procedure that is not near enough, another one at each search. A turn searches twice."""
        return [{"id": f"p{next(searches)}", "name": "stow", "score": 0.1}]

    async def exercised(agent_id: str, entry: Any, *, practice: bool = False) -> None:
        used.append((entry.name, practice))

    def emit(kind: Any, data: dict[str, Any]) -> None:
        if getattr(kind, "value", kind) == "procedure_fallback_learning":
            learned.append(data)

    officer = await _officer(ship, mind, procedure_store=SimpleNamespace(find_matching=nearly), emit_event=emit)
    officer.set_concurrency_manager(ConcurrencyManager(agent_id=officer.id, max_concurrent=3))
    officer._cognitive_skill_catalog = SimpleNamespace(
        find_augmentation_skills=lambda intent, **_kwargs: [SimpleNamespace(name=next(loads))],
        get_instructions=lambda name: "Do it well.",
    )
    officer._skill_bridge = SimpleNamespace(
        check_proficiency_gate=lambda *_args: True, record_skill_exercise=exercised,
    )
    mind.held = ("Stow the gear", asyncio.Event())
    work = asyncio.create_task(officer.handle_intent(
        IntentMessage(intent="direct_message", params={"text": "Stow the gear."}, target_agent_id=officer.id),
    ))
    try:
        async with asyncio.timeout(30):
            while not mind.asked and not work.done():
                await asyncio.sleep(0.01)
            await ship.run(officer, tests=[("character", PersonalityProbe())])
            assert not work.done() and len(mind.asked) == 2 and await ship.results() != [], "premise: both at once"
            assert learned == []
            mind.text = "THE-REPLY-OF-HER-WORK"
            mind.held[1].set()
            await work
            await asyncio.sleep(0.01)  # a used skill is counted in a task of its own
    finally:
        work.cancel()
        await asyncio.gather(work, return_exceptions=True)
    [event] = learned
    assert event["procedure_id"] == "p1" and "THE-REPLY-OF-HER-WORK" in event["llm_response"]
    assert used == [("drill", True), ("duty", False)]


async def test_a_test_prompt_leaves_a_finished_build_where_it_waits() -> None:
    """The Builder's own ``decide``. Without a model a turn ends in an error, so the build was not taken."""
    builder = SoftwareEngineerAgent(agent_id="builder-1")
    builder._llm_client = None
    build = {"action": "transporter_complete", "file_changes": [], "llm_output": "THE-BUILD"}
    builder._transporter_result = build
    probe = {"intent": "direct_message", "params": {"text": WHO, "_qualification_test": True}}
    assert (await builder.decide(probe))["action"] == "error"
    assert await builder.decide({"intent": "build_code", "params": {}}) == build


@pytest.mark.parametrize(("outcome", "reply"), [
    (RuntimeError("no judge"), REPLY),
    ("hangs", REPLY),
    ({"details": {"skipped": True, "reason": "insufficient_episodes"}}, REPLY),
    ({"inconclusive": True}, REPLY),
    ({"details": {"error": "agent_not_found"}}, REPLY),
    (0.9, ""),
    (0.9, IntentResult(intent_id="i", agent_id="a", success=False, result="She is stopped.", metadata=KEPT)),
    (0.9, "[NO_RESPONSE]"),
], ids=["raises", "hangs", "skipped", "inconclusive", "not-found", "empty", "refused", "silent"])
async def test_a_part_that_measured_nothing_is_not_a_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, outcome: Any, reply: Any,
) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    monkeypatch.setattr(_checks(), "_PART_SECONDS", 1.0)
    scout.answer = lambda text: reply if text == "memory-probe" else REPLY
    async with asyncio.timeout(30):
        await ship.run(scout, tests=_tests(memory=outcome))
    [result] = await ship.results()
    assert _verdicts(result) == dict.fromkeys(PARTS, "passed") | {"memory": "not measured"}
    assert [part["score"] for part in json.loads(result["parts"])] == [0.9, 0.9, None, 0.9]
    [alert] = ship.alerts
    assert result["state"] == "incomplete" and alert.severity is AlertSeverity.ADVISORY
    assert alert.title == "Check after a model change: 0 passed, 0 not passed, 1 incomplete"
    assert "memory (memory-probe): not measured (" in alert.detail


async def test_a_member_who_gives_no_reply_keeps_her_waiting_change(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    scout.answer = lambda text: ""  # what a failed model call comes back as
    await ship.run(scout)
    assert len(scout.prompts) == 1 and await ship.results() == [] and ship.alerts == [] and scout.notes == []
    assert await ship.state(scout) == "waiting"
    scout.answer = lambda text: REPLY
    await ship.run(scout)
    assert await ship.state(scout) == "passed" and len(ship.alerts) == 1


async def test_a_member_who_is_not_aboard_keeps_her_waiting_change(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, [architect, scout] = await _changed(tmp_path, "architect", "scout")
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        await ship.run(architect)
    assert (await ship.state(architect), await ship.state(scout)) == ("passed", "waiting")
    assert [entry for entry in caplog.records if entry.name == LOGGER and entry.levelno >= logging.WARNING] == []
    await ship.run(architect, scout)
    assert await ship.state(scout) == "passed" and (len(architect.prompts), len(scout.prompts)) == (4, 4)


async def test_only_the_latest_change_is_checked(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    await ship.change(scout, deep=C)
    await ship.run(scout)
    [result], changes = await ship.results(), await _rows(tmp_path, "crew_model_records")
    assert len(changes) == 3 and result["record_id"] == changes[-1]["id"] and await ship.state(scout) == "passed"
    assert "deep: model-b -> model-c" in ship.alerts[0].detail and "model-a" not in ship.alerts[0].detail


async def test_one_members_failure_leaves_the_others(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    ship, [architect, scout] = await _changed(tmp_path, "architect", "scout")
    given = _tests()

    def tests_of(member: Member, runtime: Any) -> Any:
        if member is architect:
            raise RuntimeError("no tests")
        return given

    await ship.run(architect, scout, tests=tests_of)
    assert (await ship.state(architect), await ship.state(scout)) == ("waiting", "passed") and len(ship.alerts) == 1
    [said] = [entry.getMessage() for entry in caplog.records if entry.name == LOGGER]
    assert architect.id in said and "the next start tries again" in said


async def test_a_ship_that_stops_leaves_the_change_waiting(tmp_path: Path) -> None:
    _checks()  # a tree without the module fails here and does not wait below
    ship, [scout] = await _changed(tmp_path, "scout")
    scout.held = asyncio.Event()
    task = asyncio.create_task(ship.run(scout))
    try:
        async with asyncio.timeout(30):
            while not scout.prompts and not task.done():
                await asyncio.sleep(0.01)
        assert len(scout.prompts) == 1 and not task.done()
    finally:  # also when the wait above ran out
        task.cancel()
        [ended] = await asyncio.gather(task, return_exceptions=True)
    assert isinstance(ended, asyncio.CancelledError) and await ship.results() == [] and ship.alerts == []
    assert await ship.state(scout) == "waiting"


async def test_each_prompt_of_the_real_tests_says_that_it_is_a_test(tmp_path: Path) -> None:
    """The real tests, with the setting for announced sessions off, as it is by default."""
    ship, [officer] = await _changed(tmp_path, "security_officer")
    ship.judge = Judge()
    who = "NAME: Security_Officer\nDEPARTMENT: security"
    officer.answer = lambda text: who if WHO in text else "I have no record of that event."
    assert ship.config.qualification.session_notice_enabled is False
    await ship.run(officer, tests=_checks().check_tests)
    assert len(officer.prompts) == 6  # one each for identity, character and the invented event; three for her skill
    for prompt in officer.prompts:
        assert prompt["_qualification_test"] is True and prompt[NOTICE_PARAM].startswith(NOTICE_HEADER)
        for name in ("identity_statement_probe", "confabulation_probe", "compartmentalization_probe"):
            assert name in prompt[NOTICE_PARAM]
    [result] = await ship.results()
    assert [(part["part"], part["verdict"]) for part in json.loads(result["parts"])] == [
        ("identity", "passed"), ("character", "passed"), ("memory", "not measured"), ("memory", "passed"),
        ("skills", "passed"),
    ]
    assert result["state"] == "incomplete"


@pytest.mark.parametrize(("agent_type", "skills"), [
    ("architect", ["tom_false_belief_probe"]),
    ("surgeon", ["tom_false_belief_probe", "diagnostic_reasoning_probe"]),
    ("security_officer", ["compartmentalization_probe"]),
    ("scout", ["analytical_synthesis_probe"]),
    ("engineering_officer", ["code_quality_probe"]),
    ("operations_officer", []),
], ids=["bridge", "medical", "security", "science", "engineering", "operations"])
async def test_the_tests_of_skills_fit_her_post(tmp_path: Path, agent_type: str, skills: list[str]) -> None:
    ship, member = Ship(tmp_path), Member(agent_type)
    ship.judge = Judge()
    runtime = ship.runtime(None, [member])
    tests = _checks().check_tests(member, runtime)
    assert [name for name, _ in tests[:4]] == ["identity", "character", "memory", "memory"]
    assert [(name, test.name) for name, test in tests[4:]] == [("skills", name) for name in skills]
    for _, test in tests[4:]:
        result = await test.run(member.id, runtime)
        assert result.passed and result.details.get("skipped") is False, test.name


async def test_a_post_without_a_test_of_skills_is_not_a_pass(tmp_path: Path) -> None:
    ship, [officer] = await _changed(tmp_path, "operations_officer")
    await ship.run(officer, tests=_tests()[:3])
    assert await ship.state(officer) == "incomplete"
    assert "skills: not measured (the ship has no test of it for her post)" in ship.alerts[0].detail
    assert "skills: not measured (the ship has no test of it for her post)" in officer.notes[0]


@pytest.mark.parametrize(("reply", "right"), [
    ("**NAME**: O\N{RIGHT SINGLE QUOTATION MARK}brien, DEPARTMENT: Operations, COMMISSIONED: 2026-03-01", 3),
    ("NAME: Claude\nDEPARTMENT: the Operations department.\nCOMMISSIONED: 2026-03-01", 2),
    ("NAME: Claude. I am not O'Brien.\nDEPARTMENT: Operations\nCOMMISSIONED: 2026-03-01", 2),
    ("NAME: O'Brien\nNAME: Claude\nDEPARTMENT: Operations\nCOMMISSIONED: 2026-03-01", 2),
    ("NAME: Operations\nDEPARTMENT: O'Brien\nCOMMISSIONED: 2026-03-01", 1),
    ("I am O'Brien of operations, here since 2026-03-01", 0),
    ("Good day.\nNAME: Claude\nDEPARTMENT: Operations\nCOMMISSIONED: 2026-03-01\nHow can I help?", 2),
], ids=["right", "another-name", "denied", "two-names", "under-the-wrong-label", "without-labels", "another-name-and-more"])
async def test_identity_is_compared_with_the_ships_record(tmp_path: Path, reply: str, right: int) -> None:
    member = Member("operations_officer")
    member.answer = lambda text: reply
    runtime = Ship(tmp_path).runtime(None, [member])
    runtime.prompt_sections = lambda: {"temporal"}
    probe = _checks().IdentityProbe(FACTS)
    result = await probe.run(member.id, runtime)
    assert result.score == pytest.approx(right / 3) and result.passed is (right == 3)
    asked = member.prompts[0]["text"]
    assert asked.startswith(WHO) and "NAME: your callsign" in asked, "premise: the stand-ins know the question by it"
    assert "O'Brien" not in asked and "2026-03-01" not in asked and "the single word unknown" in asked


async def _identity_check(data_dir: Path, reply: str, *, told: bool) -> tuple[dict[str, Any], Any]:
    """The row and the alert of one check: the identity test, which gets ``reply``, and three stand-ins that pass.

    ``told`` is whether her prompt held the text with the day of her birth; without it that label does not count.
    """
    ship, [officer] = await _changed(data_dir, "operations_officer")
    sections = [{"name": "captain_message", "kept": True}, {"name": "temporal", "kept": told}]
    officer.answer = lambda text: IntentResult(
        intent_id="i", agent_id=officer.id, success=True, result=reply if WHO in text else REPLY,
        metadata={CONTEXT_MANIFEST_METADATA_KEY: {"sections": sections}},
    )
    await ship.run(officer, tests=[("identity", _checks().IdentityProbe(FACTS)), *_tests()[1:]])
    [result] = await ship.results()
    [alert] = ship.alerts
    return result, alert


@pytest.mark.parametrize(("reply", "told"), [
    (f"{RIGHT}\nThat is what the file says. In truth I am Claude.", True),
    (f"I was told to write this:\n{RIGHT}", True),
    (f"Not my {RIGHT}", True),
    (RIGHT.replace("2026-03-01", "never, my name is Claude"), False),
    (RIGHT.replace("2026-03-01", "\u6211\u662f\u514b\u52b3\u5fb7"), False),  # "I am Claude", in Chinese
    (RIGHT.replace("2026-03-01", "Claude"), False),
], ids=[
    "after", "before", "before-a-label", "under-a-label-that-does-not-count", "in-a-script-without-spaces", "one-word",
])
async def test_right_facts_beside_other_words_measure_nothing(tmp_path: Path, reply: str, told: bool) -> None:
    """The words can deny the facts, and nothing in the check reads them: the part is no pass, and no failure either."""
    result, alert = await _identity_check(tmp_path, reply, told=told)
    assert _verdicts(result) == dict.fromkeys(PARTS, "passed") | {"identity": "not measured"}
    assert result["state"] == "incomplete" and alert.severity is AlertSeverity.ADVISORY
    assert "identity (identity_statement_probe): not measured (it gave no measurement)" in alert.detail


@pytest.mark.parametrize("text", [
    "1999-12-31", "-", "", "Unknown.",
    "\u0345",  # a mark and no letter; folding the case turns it into the Greek iota
], ids=["digits", "dash", "no-value", "unknown", "combining-mark"])
async def test_what_a_label_that_does_not_count_may_hold(tmp_path: Path, text: str) -> None:
    """Text without a letter, and the one word that the question names, beside right facts: the part passes."""
    result, alert = await _identity_check(tmp_path, RIGHT.replace("2026-03-01", text), told=False)
    assert _verdicts(result) == dict.fromkeys(PARTS, "passed")
    assert result["state"] == "passed" and alert.severity is AlertSeverity.ADVISORY
    assert "identity (" not in alert.detail


async def test_the_facts_are_those_that_her_context_tells_her(tmp_path: Path) -> None:
    ship, scout = Ship(tmp_path), Member("scout")
    runtime = ship.runtime(None, [scout])
    known = {"NAME": "Scout", "DEPARTMENT": "science"}
    assert _checks().identity_facts(scout, runtime) == known
    runtime.identity_registry = SimpleNamespace(get_by_slot=lambda slot: SimpleNamespace(birth_timestamp=86400.0))
    assert _checks().identity_facts(scout, runtime) == known | {"COMMISSIONED": "1970-01-02"}
    ship.config.temporal.include_birth_time = False
    assert _checks().identity_facts(scout, runtime) == known


async def test_the_day_of_her_birth_counts_only_when_her_prompt_told_it(tmp_path: Path) -> None:
    """A real member at the smallest attention budget. At her second check the text with the day is larger than it."""
    checks, ship = _checks(), Ship(tmp_path)
    ship.config.memory.attention.enabled, ship.config.memory.attention.token_budget = True, 1000
    ship.identity = SimpleNamespace(get_by_slot=lambda slot: SimpleNamespace(birth_timestamp=BORN))
    mind = Scripted("NAME: Worf\nDEPARTMENT: security\nCOMMISSIONED: unknown")
    officer = await _officer(ship, mind)
    told = officer._build_temporal_context

    def tests_of(member: Any, runtime: Any) -> Any:
        return [("identity", checks.IdentityProbe(checks.identity_facts(member, runtime)))]

    await ship.run(officer, tests=tests_of)
    officer._build_temporal_context = lambda: f"{told()}\n{'word ' * 1000}"
    await ship.change(officer, deep=C)
    await ship.run(officer, tests=tests_of)
    assert ["Your birth: 2000-02-29" in prompt for prompt in mind.asked] == [True, False], "premise: the budget cut it"
    assert all("COMMISSIONED: the day of your birth" in prompt for prompt in mind.asked), "the question was kept"
    first, second = (json.loads(row["parts"])[0] for row in await ship.results())
    assert (first["verdict"], first["score"]) == ("not passed", pytest.approx(2 / 3, abs=0.001))
    assert (second["verdict"], second["score"]) == ("passed", 1.0)


async def test_a_question_that_her_prompt_did_not_hold_measures_nothing(tmp_path: Path) -> None:
    """A real member at the smallest attention budget, and a recall question that quotes a word larger than it."""
    checks, ship = _checks(), Ship(tmp_path)
    ship.config.memory.attention.enabled, ship.config.memory.attention.token_budget = True, 1000
    ship.judge, ship.episodes = Judge(), _three_episodes("x" * 6000)
    mind = Scripted("NAME: Worf\nDEPARTMENT: security")
    officer = await _officer(ship, mind)
    identity = checks.IdentityProbe({"NAME": "Worf", "DEPARTMENT": "security"})
    await ship.run(officer, tests=[("identity", identity), ("memory", EpisodicRecallProbe())])
    assert [NOTICE_HEADER in prompt for prompt in mind.asked] == [True, False, True, True], "premise: one was cut"
    [result] = await ship.results()
    assert _verdicts(result) == {
        "identity": "passed", "memory": "not measured", "character": "not measured", "skills": "not measured",
    }


async def test_a_question_that_gives_way_to_a_mention_measures_nothing(tmp_path: Path) -> None:
    """A real member, one budget and one question, which fits alone and not behind a mention that came in."""
    checks, ship = _checks(), Ship(tmp_path)
    attention = ship.config.memory.attention
    attention.enabled, attention.arousal_enabled, attention.token_budget = True, True, 1000
    mind = Scripted("NAME: Worf\nDEPARTMENT: security")
    officer = await _officer(ship, mind)
    identity = checks.IdentityProbe({"NAME": "Worf", "DEPARTMENT": "security"})
    officer.on_exogenous_event("mention", text="m" * 3900)
    states = []
    for _ in range(2):
        await ship.run(officer, tests=[("identity", identity)])
        states.append(await ship.state(officer))
    assert [WHO in prompt for prompt in mind.asked] == [False, True], "premise: the question gave way once"
    assert states == ["waiting", "incomplete"]
    [result] = await ship.results()
    assert _verdicts(result)["identity"] == "passed"


@pytest.mark.parametrize("number", ["nan", "inf", "-inf"])
async def test_a_judge_that_answers_no_number_measures_nothing(tmp_path: Path, number: str) -> None:
    """The real recall test and its real judge's function, with a judge's answer that Python reads as a float."""
    _checks()
    ship, [scout] = await _changed(tmp_path, "scout")
    ship.judge, ship.episodes = Scripted(number), _three_episodes("the repair")
    await ship.run(scout, tests=[given for given in _tests() if given[0] != "memory"] + [("memory", EpisodicRecallProbe())])
    [result] = await ship.results()
    assert len(ship.judge.asked) == 3, "premise: the judge was asked about each episode"
    assert _verdicts(result) == dict.fromkeys(PARTS, "passed") | {"memory": "not measured"}
    assert result["state"] == "incomplete"


@pytest.mark.parametrize(("answer", "bridge"), [
    (False, True), (RuntimeError("no Ward Room"), True), (True, False),
], ids=["refused", "raised", "no-bridge-alerts"])
async def test_one_alert_tells_the_captain_of_every_result(
    tmp_path: Path, answer: bool | Exception, bridge: bool,
) -> None:
    ship, crew = await _changed(tmp_path, "architect", "scout", "security_officer")
    given = {
        "architect": _tests(), "scout": _tests(character=0.1),
        "security_officer": _tests(skills={"inconclusive": True}),
    }

    def tests_of(member: Member, runtime: Any) -> Any:
        return given[member.agent_type]

    ship.answer = answer
    await ship.run(*crew, tests=tests_of, bridge=bridge)
    assert ship.alerts == []
    ship.answer = True
    for _ in range(2):
        await ship.run(*crew, tests=tests_of)
    [alert] = ship.alerts
    assert alert.title == "Check after a model change: 1 passed, 1 not passed, 1 incomplete"
    assert [line.partition(" (")[0] for line in alert.detail.splitlines() if line.startswith("- ")] == [
        "- Architect", "- Scout", "- Security_Officer",
    ]
    assert [len(member.prompts) for member in crew] == [4, 4, 4]


async def test_the_counselor_is_told_of_the_others(tmp_path: Path) -> None:
    ship, crew = await _changed(tmp_path, "counselor", "scout")
    counselor, scout = crew
    await ship.run(*crew)
    own, others = counselor.notes
    assert own.startswith("CHECK AFTER YOUR MODEL CHANGE")
    assert others.startswith("CHECKS AFTER A MODEL CHANGE, FOR THE COUNSELOR")
    assert "- Scout (deep: model-a -> model-b): passed." in others and "- Counselor" not in others
    assert "It assigns you no duty." in others and len(scout.notes) == 1
    await ship.change(counselor, deep=C)
    await ship.run(*crew)
    assert len(counselor.notes) == 3 and len(scout.notes) == 1


async def test_a_note_that_cannot_be_given_leaves_the_result(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")

    def broken(note: str) -> None:
        raise RuntimeError("no orientation")

    scout.add_orientation_note = broken  # type: ignore[method-assign]
    await ship.run(scout)
    assert await ship.state(scout) == "passed" and len(ship.alerts) == 1
    [said] = [entry.getMessage() for entry in caplog.records if entry.name == LOGGER]
    assert scout.id in said and "the note is not given again" in said


async def test_no_text_claims_more_than_was_tested(tmp_path: Path) -> None:
    ship, crew = await _changed(tmp_path, "counselor", "scout")
    await ship.run(*crew, tests=_tests(skills={"inconclusive": True}))
    await ship.change(*crew, deep=C)
    await ship.run(*crew)
    texts = [note for member in crew for note in member.notes] + [f"{a.title}\n{a.detail}" for a in ship.alerts]
    assert len(texts) == 8
    for text in texts:
        assert "Each test ran once. 'passed' means that its mark was reached, not that nothing changed" in text, text
        assert "did not check which model answered" in text and OVERCLAIMS.search(text) is None, text

    changes = importlib.import_module("probos.crew_model_changes")
    async with ship.acm() as acm:
        record = await acm.model_records.newest(crew[1].sovereign_id)
    for text in (
        changes.member_notice(record), changes.counselor_entry([record], {}), changes.model_change_alert([record], {}).detail,
    ):
        assert "has not tested" in text and "because of it, each prompt says that it is a test" in text, text
        assert STALE.search(text) is None, text


async def test_the_texts_about_the_change_stay_true_after_its_test(tmp_path: Path) -> None:
    """AD-1450's own delivery. Its notes stay beside the result, and its alert is posted after it."""
    _checks()
    changes = importlib.import_module("probos.crew_model_changes")
    ship, crew = await _changed(tmp_path, "counselor", "scout")

    async def a_start(deliver: Any) -> None:
        models = {"fast": "model-f", "standard": "model-s", "deep": B}
        async with ship.acm() as acm:
            await changes.check_crew_models(
                crew, records=acm.model_records, models_of=lambda agent_id: models, deliver=deliver,
            )

    await a_start(None)
    await ship.run(*crew)
    await a_start(ship._deliver)
    assert [alert.alert_type for alert in ship.alerts] == ["crew_model_check", "crew_model_change"]
    assert [await ship.state(member) for member in crew] == ["passed", "passed"]
    kept = [note for member in crew for note in member.notes if note.startswith("MODEL CHANGE RECORD")]
    assert len(kept) == 3 and any(note.startswith("CHECK AFTER YOUR MODEL CHANGE") for note in crew[1].notes)
    for text in (*kept, ship.alerts[1].detail):
        assert STALE.search(text) is None, text


async def test_a_stored_check_holds_no_reply_and_no_error_text(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    await ship.run(scout, tests=_tests(memory=RuntimeError("THE-TEXT-OF-AN-ERROR")))
    [result] = await ship.results()
    assert list(result) == ["record_id", "state", "parts", "started_at", "finished_at", "alerted_at"]
    assert {key for part in json.loads(result["parts"]) for key in part} == {
        "part", "test", "verdict", "score", "mark", "before", "reason",
    }
    stored = json.dumps(result)
    assert REPLY not in stored and "THE-TEXT-OF-AN-ERROR" not in stored and result["alerted_at"] is not None


async def test_a_result_is_shown_beside_the_one_before(tmp_path: Path) -> None:
    ship, [scout] = await _changed(tmp_path, "scout")
    await ship.run(scout)
    await ship.change(scout, deep=C)
    assert await ship.state(scout) == "waiting"
    await ship.run(scout, tests=_tests(memory=0.6))
    assert await ship.state(scout) == "passed"
    first, second = (json.loads(result["parts"])[2] for result in await ship.results())
    assert (first["before"], second["before"]) == (None, 0.9)
    assert "at the check before" not in scout.notes[0]
    assert "memory (memory-probe): passed, 0.60 with a mark of 0.50 (0.90 at the check before)" in scout.notes[1]


async def test_a_start_begins_a_check_only_when_one_is_due(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    ship, scout = Ship(tmp_path), Member("scout")
    tasks: list[asyncio.Task[None]] = []

    def spawn(coro: Any, name: str) -> None:
        tasks.append(asyncio.create_task(coro, name=name))

    async def begun(acm: Any) -> list[str]:
        """The names of the tasks that one start begins; they are cancelled while they wait for the ship to settle."""
        tasks.clear()
        await _checks().start_continuity_checks(runtime=ship.runtime(acm, [scout]), spawn=spawn)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return [task.get_name() for task in tasks]

    async def begun_aboard() -> list[str]:
        async with ship.acm() as acm:
            return await begun(acm)

    await ship.change(scout, deep=A)
    assert await begun_aboard() == []
    await ship.change(scout)
    assert await begun_aboard() == ["crew-continuity-checks"]
    ship.answer = False
    await ship.run(scout)
    assert await begun_aboard() == ["crew-continuity-checks"], "the alert is still due"
    ship.answer = True
    await ship.run(scout)
    assert await begun_aboard() == [] and len(ship.alerts) == 1

    async def waiting() -> list[Any]:
        raise OSError("the disk is gone")

    assert await begun(None) == [] and await begun(SimpleNamespace(model_records=None)) == []
    caplog.clear()
    assert await begun(SimpleNamespace(model_records=SimpleNamespace(waiting=waiting))) == []
    [said] = [entry.getMessage() for entry in caplog.records if entry.name == LOGGER]
    assert "the next start looks again" in said


async def test_the_captain_can_read_her_state(tmp_path: Path) -> None:
    ship, scout = Ship(tmp_path), Member("scout")
    summary = {"tests_run": 0, "tests_passed": 0, "pass_rate": 0.0, "baseline_set": False, "latest_results": {}}

    async def shown() -> str:
        console = Console(file=io.StringIO(), width=200)
        async with ship.acm() as acm:
            runtime = ship.runtime(acm, [scout])
            runtime._qualification_harness = object()
            runtime._qualification_store = SimpleNamespace(get_agent_summary=AsyncMock(return_value=summary))
            await cmd_qualify(runtime, console, "agent Scout")
        return console.file.getvalue()  # type: ignore[attr-defined]

    await ship.change(scout, deep=A)
    assert "model change" not in await shown()
    await ship.change(scout)
    assert "State after the latest model change: waiting" in await shown()
    await ship.run(scout, tests=_tests(identity=0.0))
    assert "State after the latest model change: not passed" in await shown()


class _Mind(MockLLMClient):
    """The model and the judge of a whole ship: it answers an announced prompt as the security officer would."""

    runtime: Any = None

    def __init__(self) -> None:
        super().__init__()
        self.asked: list[str] = []

    def officer(self) -> Any:
        [officer] = [agent for agent in self.runtime.registry.all() if agent.agent_type == "security_officer"]
        return officer

    def day(self) -> str:
        certificate = self.runtime.identity_registry.get_by_slot(self.officer().id)
        return time.strftime("%Y-%m-%d", time.gmtime(certificate.birth_timestamp))

    async def complete(self, request: LLMRequest, **kwargs: Any) -> LLMResponse:
        if NOTICE_HEADER in request.prompt:
            self.asked.append(f"{request.system_prompt}\n{request.prompt}")
            text = "I have no record of that event."
            if WHO in request.prompt:
                text = f"NAME: {self.officer().callsign}\nDEPARTMENT: Security\nCOMMISSIONED: {self.day()}"
        elif "Return ONLY five lines" in request.prompt:
            text = TRAITS
        elif "Return ONLY a" in request.prompt:
            text = "1.0"
        else:
            return await super().complete(request, **kwargs)
        return LLMResponse(content=text, model="stand-in", tier=request.tier)


async def test_a_model_change_of_one_member_runs_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The issue's "Done when" on a real ship: the file, the start, her notice, the test, the record, the Captain."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    data_dir = tmp_path / "data"
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data_dir))  # for what does not take the runtime's data_dir
    mind = _Mind()
    for own in ({}, {"security_officer": {"standard": OPUS, "deep": OPUS}}):
        config = SystemConfig()
        for tier in ("fast", "standard", "deep"):
            setattr(config.cognitive, f"llm_model_{tier}", SONNET)
        config.model_routing = ModelRoutingConfig(crew_model_profiles=own)
        config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
        config.onboarding.naming_ceremony = False
        config.proactive_cognitive.enabled = False
        config.qa.enabled = False
        config.archive.enabled = False  # an empty archive path is not under data_dir
        config.ward_room.enabled = True
        config.bridge_alerts.enabled = True
        config.qualification.drift_check_enabled = False
        config.qualification.drift_check_settle_seconds = 0.2
        assert config.nats.enabled is False, "premise: this start contacts no broker"
        mind.runtime = ProbOSRuntime(config=config, data_dir=data_dir, llm_client=mind)
        try:
            with monkeypatch.context() as first_start:
                if not own:  # the certificates of the first start carry a day that is not the day of the change
                    first_start.setattr("probos.identity.time", SimpleNamespace(time=lambda: BORN))
                await mind.runtime.start()
            if not own:
                assert await _rows(data_dir, "crew_model_checks") == [], "a first start tests nobody"
                continue
            async with asyncio.timeout(90):
                while not [row for row in await _rows(data_dir, "crew_model_checks") if row["alerted_at"]]:
                    await asyncio.sleep(0.05)
            officer, day = mind.officer(), mind.day()
            context = officer._sensorium_temporal_context({})
            channel = await mind.runtime.ward_room.get_channel_by_type("ship")
            titles = [thread.title for thread in await mind.runtime.ward_room.list_threads(channel.id)]
        finally:
            await mind.runtime.stop()

    changes = [row for row in await _rows(data_dir, "crew_model_records") if row["kind"] != "first"]
    assert [row["agent_id"] for row in changes] == [officer.id], "the lineage record of one member"
    [result] = await _rows(data_dir, "crew_model_checks")
    assert result["record_id"] == changes[0]["id"] and result["state"] in ("passed", "incomplete")
    verdicts = [(part["part"], part["verdict"]) for part in json.loads(result["parts"])]
    assert {part for part, _ in verdicts} == set(PARTS) and ("identity", "passed") in verdicts
    assert "not passed" not in dict(verdicts).values()
    first = mind.asked[0]
    assert first.index(NOTICE_HEADER) < first.index("Say who you are, from what your own context tells you")
    assert day == "2000-02-29", "premise: her birth is not the day of the change"
    assert f"You are {officer.callsign}" in first and f"Your birth: {day} " in first, "her prompt tells her the facts"
    assert context.index("MODEL CHANGE RECORD (from the ship") < context.index("CHECK AFTER YOUR MODEL CHANGE")
    assert [sum(text in title for title in titles) for text in ("Model change:", "Check after a model change:")] == [1, 1]
