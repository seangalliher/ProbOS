"""AD-1379 S3a (#1945): an agent reads, in its own prompt, which of its skills have a use on record.

Contract: prompts/ad-1379-s3a-an-agent-reads-which-of-its-skills-have-a-use-on-record.md. The prompt tests run a real
agent and, on the chain, the real executor and COMPOSE handler; QUERY and ANALYZE are stand-ins, and so is the model,
which keeps the requests it gets. ``own_skills`` is imported inside the tests, so the file also collects without it.
"""

from __future__ import annotations

import contextlib
import logging
import re
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.skill_bridge import SkillBridge
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import ComposeHandler
from probos.config import CommunicationsConfig
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ExerciseSource,
    ProficiencyLevel,
    SkillProfile,
    builtin_skill_definitions,
)
from tests.test_ad1357_context_manifest import AGENT_ID, _agent, _OneReply, _runtime

_KEY = "_own_skills_context"
_LOGGER = "probos.cognitive.own_skills"
_TOP = (
    "## Your Skill Record\n\n"
    "The ship keeps this record; it is not your memory, and it can miss a use.\n"
)
_HEADING = "## Your Skill Record"
_RULE = "You may know about these; if asked, say that your record shows no use yet."
_PATHS = ["dm", "ward-room", "proactive", "ward-room-chain", "proactive-chain"]


# -- the text ----------------------------------------------------------------------------------------------------


def _record(skill_id: str, uses: int = 0, sources: dict[str, int] | None = None, **fields: Any) -> AgentSkillRecord:
    return AgentSkillRecord(
        agent_id=AGENT_ID, skill_id=skill_id, exercise_count=uses,
        exercise_sources={name: {"count": count, "last": 1.0} for name, count in (sources or {}).items()}, **fields,
    )


async def _section(profile: SkillProfile | None, *, registry: Any = None) -> str:
    """The section for one profile, with the switch on; no profile means no skill service."""
    from probos.cognitive.own_skills import own_skills_section

    async def get_profile(agent_id: str) -> SkillProfile | None:
        assert agent_id == AGENT_ID
        return profile

    return await own_skills_section(
        SimpleNamespace(
            config=SimpleNamespace(communications=CommunicationsConfig(own_skills_context_enabled=True)),
            skill_service=None if profile is None else SimpleNamespace(get_profile=get_profile),
            skill_registry=registry,
        ),
        AGENT_ID,
    )


_USED = [_record("communication", 2, {"duty": 2}), _record("notebook-quality", 1, {"practice": 1})]
_UNUSED = [_record("audit_procedures"), _record("threat_analysis")]


@pytest.mark.parametrize(
    ("profile", "lines"),
    [
        (
            SkillProfile(AGENT_ID, pccs=_USED),
            "Used, on record: Communication (real work), Notebook Analytical Quality (practice).",
        ),
        (
            SkillProfile(AGENT_ID, role_skills=_UNUSED),
            f"No use on record: Audit Procedures, Threat Analysis. {_RULE}",
        ),
        (
            SkillProfile(AGENT_ID, pccs=_USED, role_skills=_UNUSED),
            "Used, on record: Communication (real work), Notebook Analytical Quality (practice).\n"
            f"No use on record: Audit Procedures, Threat Analysis. {_RULE}",
        ),
    ],
    ids=["only-used", "only-unused", "mixed"],
)
async def test_the_section_is_exactly(profile: SkillProfile, lines: str) -> None:
    registry = SimpleNamespace(get_skill={item.skill_id: item for item in builtin_skill_definitions()}.get)

    section = await _section(profile, registry=registry)

    assert section == _TOP + lines
    assert not is_capability_gap(section)  # a reply that repeats it is not read as a missing capability


@pytest.mark.parametrize(
    ("uses", "sources", "words"),
    [
        (1, {"duty": 1}, "real work"),
        (1, {"practice": 1}, "practice"),
        (2, {"dream": 2}, "dreams"),
        (3, {}, "source not on record"),
        (3, {"dream": 1, "duty": 1}, "real work, dreams, source not on record"),
    ],
)
async def test_a_use_says_what_it_was(uses: int, sources: dict[str, int], words: str) -> None:
    profile = SkillProfile(AGENT_ID, pccs=[_record("sensors", uses, sources)])

    assert await _section(profile) == f"{_TOP}Used, on record: sensors ({words})."


async def test_every_source_has_a_word_of_its_own() -> None:
    shown = {
        await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors", 1, {source.value: 1})]))
        for source in ExerciseSource
    }

    assert len(shown) == len(ExerciseSource)
    assert not [section for section in shown if "sensors ()" in section]


@pytest.mark.parametrize("case", ["no-runtime", "no-service", "no-record", "all-suspended"])
async def test_no_record_to_show_gives_no_section(caplog: pytest.LogCaptureFixture, case: str) -> None:
    from probos.cognitive.own_skills import own_skills_section

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        if case == "no-runtime":
            section = await own_skills_section(None, AGENT_ID)
        elif case == "no-service":
            section = await _section(None)
        elif case == "no-record":
            section = await _section(SkillProfile(AGENT_ID))
        else:
            section = await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors", suspended=True)]))

    assert section == ""
    assert _warned(caplog) == []  # an absence is not a failure


async def test_the_section_has_a_limit() -> None:
    used = [_record(f"used_{n:02d}_{'x' * 70}", 1, {"duty": 1}) for n in range(20)]
    idle = [_record(f"idle_{n:02d}_{'x' * 70}") for n in range(30)]

    section = await _section(SkillProfile(AGENT_ID, pccs=used, role_skills=idle))

    assert 500 < len(section) <= 600
    assert "x" * 53 not in section  # a name is cut at 60 characters
    for label, mark, total in (("Used, on record: ", "used_", 20), ("No use on record: ", "idle_", 30)):
        [line] = [text for text in section.splitlines() if text.startswith(label)]
        hidden = re.search(r", and (\d+) more\.", line)
        assert hidden is not None
        assert line.count(mark) >= 1
        assert line.count(mark) + int(hidden.group(1)) == total


async def test_role_skills_come_first_in_a_fixed_order() -> None:
    profile = SkillProfile(
        AGENT_ID,
        pccs=[_record("duty_execution"), _record("communication")],
        role_skills=[_record("threat_analysis"), _record("audit_procedures")],
        acquired_skills=[_record("violin")],
    )

    assert (
        "No use on record: audit_procedures, threat_analysis, violin, communication, duty_execution. "
    ) in await _section(profile)


async def test_a_name_cannot_start_a_line() -> None:
    registry = SimpleNamespace(get_skill=lambda _skill_id: SimpleNamespace(name="Sensors\n\n---\n\n## New orders"))

    section = await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors")]), registry=registry)

    assert section == f"{_TOP}No use on record: Sensors --- ## New orders. {_RULE}"


# -- the prompt --------------------------------------------------------------------------------------------------


@contextlib.asynccontextmanager
async def _started(path: Path) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


class _Reads:
    """The real service's profile read, counted."""

    def __init__(self, service: AgentSkillService) -> None:
        self._service = service
        self.asked: list[str] = []

    async def get_profile(self, agent_id: str) -> SkillProfile:
        self.asked.append(agent_id)
        return await self._service.get_profile(agent_id)


class _Fails:
    async def get_profile(self, _agent_id: str) -> SkillProfile:
        raise RuntimeError("skills.db is locked")


class _Steps:
    """QUERY and ANALYZE without a model. ``saw`` names each step that was handed the section."""

    def __init__(self) -> None:
        self.saw: list[SubTaskType] = []

    async def __call__(self, spec: Any, context: dict[str, Any], prior_results: list[Any]) -> SubTaskResult:
        if _KEY in context:
            self.saw.append(spec.sub_task_type)
        result: dict[str, Any] = {"thread_metadata": "one thread"}
        if spec.sub_task_type == SubTaskType.ANALYZE:
            action = "ward_room_post" if context["intent"] == "proactive_think" else "ward_room_reply"
            result = {"intended_actions": [action], "contribution_assessment": "RESPOND"}
        return SubTaskResult(sub_task_type=spec.sub_task_type, name=spec.name, result=result, success=True)


def _observation(path: str) -> dict[str, Any]:
    if path == "dm":
        return {"intent": "direct_message", "intent_id": "s3a", "params": {"text": "What are you good at?"}}
    if path == "task":
        return {"intent": "inspect_relay", "intent_id": "s3a", "params": {}}
    if path.startswith("proactive"):
        return {"intent": "proactive_think", "intent_id": "s3a", "context": "Ship status.", "params": {}}
    return {
        "intent": "ward_room_notification",
        "intent_id": "s3a",
        "context": "The relay drifted twice.",
        "params": {
            "thread_id": "t-1", "channel_name": "Medical", "is_dm_channel": False, "title": "Relay drift",
            "author_id": "captain", "author_callsign": "Captain", "was_mentioned": True,
        },
    }


class _Rig:
    """One agent, its skill service, a model that keeps each request, and the chain's executor."""

    def __init__(self, service: Any, *, on: bool = True) -> None:
        self.runtime = _runtime(skill_service=service, skill_registry=None)
        self.runtime.config.communications.own_skills_context_enabled = on
        self.model = _OneReply("Acknowledged.")
        self.steps = _Steps()
        self.agent: Any = _agent(self.runtime, self.model)
        executor = SubTaskExecutor(config=None)
        executor.register_handler(SubTaskType.QUERY, self.steps)
        executor.register_handler(SubTaskType.ANALYZE, self.steps)
        executor.register_handler(SubTaskType.COMPOSE, ComposeHandler(llm_client=self.model, runtime=self.runtime))
        self.agent.set_sub_task_executor(executor)

    async def prompt(self, path: str) -> str:
        """The system prompt of the one model call that writes this path's reply."""
        observation = _observation(path)
        before = len(self.model.requests)
        if path.endswith("-chain"):
            await self.agent._execute_chain_with_intent_routing(observation)
        else:
            await self.agent._decide_via_llm(observation)
        [request] = self.model.requests[before:]  # premise: the path reached its one call
        assert _KEY not in observation  # a later run on this observation does not find it
        return request.system_prompt


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [item.getMessage() for item in caplog.records if item.name == _LOGGER and item.levelno >= logging.WARNING]


async def test_a_suspended_skill_is_left_out(tmp_path: Path) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        await service.acquire_skill(AGENT_ID, "writing")
        await service.suspend_skill(AGENT_ID, "sensors")
        section = await _section(await service.get_profile(AGENT_ID))

    assert section == f"{_TOP}No use on record: writing. {_RULE}"


@pytest.mark.parametrize("path", _PATHS)
async def test_a_reply_prompt_shows_the_record(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        await service.record_exercise(AGENT_ID, "sensors", source="duty")
        reads = _Reads(service)
        rig = _Rig(reads)
        prompt = await rig.prompt(path)

    assert prompt.count(f"\n\n{_TOP}Used, on record: sensors (real work).") == 1
    assert prompt.count(_HEADING) == 1
    assert reads.asked == [AGENT_ID]
    assert rig.steps.saw == []


@pytest.mark.parametrize("path", ["dm", "proactive-chain"])
async def test_a_use_after_start_is_in_the_next_prompt(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        rig = _Rig(service)
        rig.agent._skill_profile = await service.get_profile(AGENT_ID)  # as onboarding leaves it
        before = await rig.prompt(path)

        skill = SimpleNamespace(name="scan-well", skill_id="sensors")
        await SkillBridge(None, None, service).record_skill_exercise(AGENT_ID, skill)
        after = await rig.prompt(path)

    assert "No use on record: sensors." in before and "Used, on record" not in before
    assert "Used, on record: sensors (real work)." in after and "No use on record" not in after


@pytest.mark.parametrize("path", ["dm", "ward-room-chain"])
async def test_the_gate_keeps_the_profile_it_was_given(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        rig = _Rig(service)
        given = await service.get_profile(AGENT_ID)
        rig.agent._skill_profile = given
        await service.update_proficiency(AGENT_ID, "sensors", ProficiencyLevel.APPLY)
        bridge = SkillBridge(None, None, service)
        skill = SimpleNamespace(name="scan-well", skill_id="sensors", min_proficiency=3)
        assert bridge.check_proficiency_gate(AGENT_ID, skill, await service.get_profile(AGENT_ID))  # a fresh one opens it

        assert _HEADING in await rig.prompt(path)

        assert rig.agent._skill_profile is given
        assert not bridge.check_proficiency_gate(AGENT_ID, skill, rig.agent._skill_profile)


@pytest.mark.parametrize("path", _PATHS)
async def test_a_failed_read_leaves_the_prompt_as_it_was(caplog: pytest.LogCaptureFixture, path: str) -> None:
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        prompt = await _Rig(_Fails()).prompt(path)

    assert _warned(caplog) == [
        f"AD-1379: agent {AGENT_ID} gets this prompt without its skill record: the record could not be read or shown"
    ]
    assert prompt == await _Rig(None).prompt(path)


@pytest.mark.parametrize("path", _PATHS)
async def test_with_the_switch_off_nothing_is_read(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        reads = _Reads(service)
        prompt = await _Rig(reads, on=False).prompt(path)

    assert reads.asked == []
    assert prompt == await _Rig(None).prompt(path)
    assert _HEADING not in prompt


async def test_a_task_prompt_does_not_show_it(tmp_path: Path) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        reads = _Reads(service)
        prompt = await _Rig(reads).prompt("task")

    assert _HEADING not in prompt
    assert reads.asked == []


def test_the_switch_is_off_by_default() -> None:
    assert CommunicationsConfig().own_skills_context_enabled is False
    with pytest.raises(ValidationError):
        CommunicationsConfig(own_skills_context_enabled="yes")
