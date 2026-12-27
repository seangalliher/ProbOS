"""AD-1378 S2 L6a (#1935): the violin skill, its by-ear qualification, the chain between them, the registration and the chain's three
points in the lesson (contract section 13).

L6a1: real components over ``tmp_path`` SQLite: the skill registry and the agent skill service (``skills.db``), the qualification store, the
harness and the bridge. The skill's level is read through ``get_profile`` and a result through the store, as their consumers read them,
never from a return value alone. The record a lesson hands over at its close is the dict the service builds; the tests build the same shape
(``tests/test_ad1378_s2_lesson_beats.py`` pins its blocks), and one test grades the blocks the real ``measure`` makes.

L6a2 (from ``# L6a2`` on): the real lesson service (S2a's ``world`` over a real recording store, its stand-ins for the writer and the
event bus) given the real chain, over the same real parts, as the wiring gives it. A lesson is played through the service's own calls
(beats, rounds, End, expiry), so each hook is reached the way the service reaches it, and what it did is read from the stopped
component: skills.db, the harness's store and ``lesson.json``, never from a return value alone.
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
import logging
import threading
import time
from collections.abc import Callable, Coroutine, Iterator, Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.recordings import IO_THREAD_PREFIX, FilesystemRecordingStore
from probos.cognitive.qual_skill_bridge import QualificationSkillBridge
from probos.cognitive.qualification import QualificationHarness, QualificationStore, QualificationTest
from probos.config import SystemConfig
from probos.events import EventType
from probos.runtime import ProbOSRuntime
from probos.skill_framework import AgentSkillRecord, AgentSkillService, ProficiencyLevel, SkillCategory, SkillRegistry
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin import qualification as qualification_module
from probos.skills.violin.lesson import LessonService, phrase_key_of
from probos.skills.violin.lesson_beats import measure
from probos.skills.violin.lesson_record import parse_lesson
from probos.skills.violin.progress import STATS_KEYS
from probos.skills.violin.qualification import (
    NAME,
    OFF_CLOSE_ERROR,
    QUALIFYING_LABEL,
    QUALIFYING_PHRASE_KEY,
    REFUSED_ERROR,
    LessonAtClose,
    ViolinByEarQualification,
    by_ear_attempts,
    grade,
)
from probos.skills.violin.skill import VIOLIN_BY_EAR, ViolinSkillChain
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.tools.lesson_port import LessonRefusal
from tests.test_ad1378_s0_synth_tool import record_of, workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_ad1378_s1_e2e import _spawns  # noqa: F401  (an autouse fixture)
from tests.test_ad1378_s2_e2e import (  # noqa: F401  (``lesson_vessel`` and ``_every_worker_exits`` are fixtures)
    CAPTAIN,
    TIMING,
    LessonLLM,
    _action,
    _every_worker_exits,
    _lesson,
    lesson_vessel,
    round_steps,
)
from tests.test_ad1378_s2_e2e import TIMELINE as E2E_TIMELINE
from tests.test_ad1378_s2_e2e import _start as _route_start
from tests.test_ad1378_s2_lesson_beats import MODEL, RIGHT, WRONG_PITCH, as_s0_notes
from tests.test_ad1378_s2_lesson_service import (  # noqa: F401  (``world`` is a fixture)
    AGENT as WORLD_AGENT,
    EARLIER_TIMELINE as WORLD_EARLIER,
    TIMELINE as WORLD_TIMELINE,
    World,
    _a_take,
    _at,
    _completed,
    _finish,
    _heard,
    _hold_close,
    _hosted,
    _iso,
    _play_ticket,
    _read_lesson,
    _start,
    _ticket,
    world,
)

SKILL = "violin_by_ear"
AGENT, OTHER_AGENT = "agent-ezri-0001", "agent-worf-0002"
LESSON, LATER_LESSON = "lesson-20261202T120000Z-abc12345", "lesson-20261203T120000Z-def67890"
TIMELINE, EARLIER_TIMELINE = "vessel-instance-now", "vessel-instance-earlier"
ENDED_AT = "2026-12-02T12:20:00Z"
DAY = 86400.0
WIRING = finalize_module.logger.name
SKILL_LOG = "probos.skills.violin.skill"
LESSON_LOG = lesson_module.logger.name
QUALIFICATION_LOG = qualification_module.logger.name
SENTINEL = "SENTINEL-fault-text"
ANSWER_KEYS = {"name", "passed", "score", "level_before", "level_after", "lesson_id", "take_ids", "timeline_id", "at", "error"}


# --------------------------------------------------------------------------- #
# The record a lesson hands over at its close, and the real components that read it
# --------------------------------------------------------------------------- #
def stats_of(*, errors: Any = 0, median: Any = 20.0, most: Any = 45.0, n_model: Any = 8) -> dict[str, Any]:
    stats = dict.fromkeys(STATS_KEYS)
    stats.update(n_model=n_model, note_errors=errors, median_abs_onset_ms=median, max_abs_onset_ms=most)
    return stats


def measured_of(number: int, stats: dict[str, Any], *, beat: str = "phrase", lesson_id: str = LESSON) -> dict[str, Any]:
    against = {"lesson_id": lesson_id, "round": number, "beat": beat, "listen_id": f"listen-{number}"}
    return {
        "against": against,
        "method": "probos.audio.hearing.compare v1",
        "comparison": {"matched": [{"sentinel": "SENTINEL-COMPARISON"}], "summary": {}},
        "stats": stats,
        "note": "Her notes are exact pitches.",
    }


def a_block(number: int, *, take: str | None = None, stats: dict[str, Any] | None = None, **measured: Any) -> dict[str, Any]:
    """A played beat's block as ``play_block`` stores it, with the things the figures must never carry along."""
    return {
        "take_id": f"take-{number}" if take is None else take,
        "record": f"C:/ships-records/SENTINEL-RECORD-PATH-{number}.md",
        "notes": [{"pitch": 69, "start_s": 0.0, "dur_s": 0.5, "sentinel": "SENTINEL-NOTE"}],
        "measured": measured_of(number, stats_of() if stats is None else stats, **measured),
        "recording": {"recording_id": f"rec-{number}", "path": "C:/SENTINEL-RECORDING/take.wav", "sha256": "SENTINEL-SHA"},
        "state_sha256": "SENTINEL-STATE-HASH",
        "instrument": "SENTINEL-INSTRUMENT",
        "remarks_take_id": f"take-{number}",
    }


def a_round(number: int, spec: str = "ok", *, decoys: bool = True, lesson_id: str = LESSON) -> dict[str, Any]:
    """Round ``number``. ``ok`` is an attempt that meets every condition; ``bad`` has one wrong note; ``none`` has no attempt;
    ``unmeasured`` has no figures; the others each fail one condition of the attempt alone (``wrong_beat``, ``wrong_round``,
    ``other_lesson``, ``no_take``, ``empty_take``, ``no_stats``). With ``decoys`` the round also holds, where the qualification must
    not look, perfect blocks that would be ok attempts if they were read as one: the retry, and the model's block."""
    item: dict[str, Any] = {"round": number, "started_at": ENDED_AT, "completed": True, "events": []}
    if decoys:
        perfect = stats_of(errors=0, median=0.0, most=0.0)
        item["model"] = {
            "heard": [],
            "take_id": f"model-{number}",
            "measured": measured_of(number, perfect, lesson_id=lesson_id),
            "attempt_vs_model": measured_of(number, perfect, lesson_id=lesson_id),
        }
        item["retry"] = a_block(number, take=f"retry-{number}", stats=perfect, lesson_id=lesson_id)
    block = a_block(number, lesson_id=lesson_id)
    attempts = {
        "ok": block,
        "bad": a_block(number, stats=stats_of(errors=1), lesson_id=lesson_id),
        "unmeasured": {**block, "measured": None},
        "no_stats": {**block, "measured": {"against": block["measured"]["against"]}},
        "wrong_beat": a_block(number, beat="model", lesson_id=lesson_id),
        "wrong_round": a_block(number + 1, take=f"take-{number}", lesson_id=lesson_id),  # measured against the next round's phrase
        "other_lesson": a_block(number, lesson_id="lesson-another"),
        "no_take": {**block, "take_id": None},
        "empty_take": {**block, "take_id": ""},
    }
    if spec != "none":
        item["attempt"] = attempts[spec]
    return item


def a_lesson(specs: list[str], *, decoys: bool = True, **fields: Any) -> dict[str, Any]:
    perfect = stats_of(errors=0, median=0.0, most=0.0)
    lesson_id = fields.get("lesson_id", LESSON)
    record: dict[str, Any] = {
        "lesson_id": lesson_id,
        "agent_id": AGENT,
        "phrase_key": QUALIFYING_PHRASE_KEY,
        "timeline_id": TIMELINE,
        "status": "closed",
        "ended_by": "captain",
        "ended_at": ENDED_AT,
        "interpretation": "SENTINEL-INTERPRETATION",
        "performance": {"tuning": "SENTINEL-TUNING"},
        "retention": {"status": "measured", "take_id": "retention-take", "measured": measured_of(0, perfect, lesson_id=lesson_id)} if decoys else None,
        "rounds": [a_round(number, spec, decoys=decoys, lesson_id=lesson_id) for number, spec in enumerate(specs, start=1)],
        "summary": {},
    }
    return {**record, **fields}


@dataclass
class Parts:
    path: Path
    registry: SkillRegistry
    skills: AgentSkillService
    store: QualificationStore
    harness: QualificationHarness
    bridge: QualificationSkillBridge

    def chain(self, **over: Any) -> ViolinSkillChain:
        wanted = {"skills": self.skills, "harness": self.harness, "bridge": self.bridge, "timeline": lambda: TIMELINE}
        return ViolinSkillChain(**{**wanted, **over})


async def start_parts(path: Path, *, harness_cls: type = QualificationHarness, bridge_cls: type = QualificationSkillBridge) -> Parts:
    registry = SkillRegistry(db_path=str(path / "skills.db"))
    await registry.start()
    skills = AgentSkillService(db_path=str(path / "skills.db"), registry=registry)
    await skills.start()
    store = QualificationStore(data_dir=path)
    await store.start()
    return Parts(
        path, registry, skills, store, harness_cls(store=store), bridge_cls(skill_service=skills, qualification_store=store)
    )


async def stop_parts(parts: Parts) -> None:
    await parts.store.stop()
    await parts.skills.stop()
    await parts.registry.stop()


@pytest.fixture
async def parts(tmp_path: Path) -> Any:
    """Registered the way ``_wire_lessons`` registers: the definition, the test, and the test's mapping to the skill."""
    started = await start_parts(tmp_path)
    await started.registry.register_skill(VIOLIN_BY_EAR)
    started.harness.register_test(ViolinByEarQualification())
    started.bridge.register_mapping(NAME, SKILL)
    yield started
    await stop_parts(started)


async def skill_record(skills: AgentSkillService, agent: str = AGENT) -> AgentSkillRecord | None:
    profile = await skills.get_profile(agent)
    return next((item for item in profile.all_skills if item.skill_id == SKILL), None)


async def level_of(skills: AgentSkillService, agent: str = AGENT) -> int | None:
    held = await skill_record(skills, agent)
    return None if held is None else held.proficiency.value


async def whole_profile(skills: AgentSkillService, agent: str = AGENT) -> list[dict[str, Any]]:
    """Everything skills.db holds for an agent, as the profile reads it."""
    profile = await skills.get_profile(agent)
    return [{**item.to_dict(), "history": item.assessment_history} for item in profile.all_skills]


JUNK = [
    None, 3, "x", [], {}, {"round": "1"}, {"round": 7, "attempt": "not a mapping"}, {"round": True, "attempt": {"take_id": "t", "measured": {}}},
    {"round": 0, "attempt": None}, {"attempt": {"take_id": "t"}},
]


def with_junk(record: Any) -> Any:
    """``record`` with items that are no round put between its rounds and after them, and a stray key: a record the grader reads
    as it reads ``record``."""
    if not isinstance(record, dict) or not isinstance(record.get("rounds"), list):
        return record
    noisy = copy.deepcopy(record)
    noisy["rounds"] = [thing for item in noisy["rounds"] for thing in (*JUNK, item)] + JUNK
    noisy["unexpected"] = {"rounds": "x"}
    return noisy


async def graded(parts: Parts, record: Any, *, agent: str = AGENT, timeline: str | None = TIMELINE) -> Any:
    """The harness's result for a closed lesson, checked against the row the store holds, and against the grade of the same record
    with junk among its rounds."""
    result = await parts.harness.run_test(agent, NAME, LessonAtClose(record, timeline))
    stored = await parts.store.get_latest(agent, NAME)
    assert stored is not None
    assert (stored.score, stored.passed, stored.inconclusive, stored.error, stored.details) == (
        result.score, result.passed, result.inconclusive, result.error, result.details
    )
    assert grade(with_junk(record), agent_id=agent, timeline_id=timeline) == grade(record, agent_id=agent, timeline_id=timeline)
    return result


class Unreadable(Mapping[str, Any]):
    """A mapping whose every read raises, as a record would be if what stored it failed under the reader. It notes the keys asked for."""

    def __init__(self) -> None:
        self.asked: list[str] = []

    def __getitem__(self, key: str) -> Any:
        self.asked.append(key)
        raise RuntimeError(SENTINEL)

    def get(self, key: str, default: Any = None) -> Any:
        self.asked.append(key)
        raise RuntimeError(SENTINEL)

    def __iter__(self) -> Iterator[str]:
        raise RuntimeError(SENTINEL)

    def __len__(self) -> int:
        raise RuntimeError(SENTINEL)


class ItemsFail(dict):
    """A lesson record that reads as any other, but for ``items()``, the read a snapshot makes of a ``dict``: it raises."""

    def items(self) -> Any:
        raise RuntimeError(SENTINEL)


class CancelsOnItems(dict):
    """A lesson record whose ``items()`` raises ``CancelledError``, which is no ``Exception``: a catch-all around the read would
    swallow it."""

    def items(self) -> Any:
        raise asyncio.CancelledError


class TwoFaced(dict):
    """A lesson record that answers its own lesson id on the first ``items()`` and another on every later one, and notes each way of
    reading it. JSON writes a ``dict`` through ``items()``, so a snapshot is the one read it expects."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.reads: list[str] = []

    def items(self) -> Any:
        self.reads.append("items")
        face = LESSON if self.reads.count("items") == 1 else LATER_LESSON
        return [(key, face if key == "lesson_id" else value) for key, value in super().items()]

    def get(self, key: str, default: Any = None) -> Any:
        self.reads.append("get")
        return super().get(key, default)

    def __getitem__(self, key: str) -> Any:
        self.reads.append("__getitem__")
        return super().__getitem__(key)

    def __iter__(self) -> Iterator[str]:
        self.reads.append("__iter__")
        return super().__iter__()

    def keys(self) -> Any:
        self.reads.append("keys")
        return super().keys()

    def __len__(self) -> int:
        self.reads.append("__len__")
        return super().__len__()

    def __contains__(self, key: object) -> bool:
        self.reads.append("__contains__")
        return super().__contains__(key)


# --------------------------------------------------------------------------- #
# The definition
# --------------------------------------------------------------------------- #
async def test_definition_acquired_with_deliberate_decay(parts: Parts) -> None:
    assert (VIOLIN_BY_EAR.skill_id, VIOLIN_BY_EAR.name, VIOLIN_BY_EAR.category) == (SKILL, "Violin, by ear", SkillCategory.ACQUIRED)
    assert (VIOLIN_BY_EAR.origin, VIOLIN_BY_EAR.domain, VIOLIN_BY_EAR.decay_rate_days) == ("acquired", "*", 90)
    assert VIOLIN_BY_EAR.description == (
        "Playing a synthesizer violin voice by ear: reproducing a phrase the Captain plays, "
        "measured by the hearing faculty against what he played."
    )
    reopened = SkillRegistry(db_path=str(parts.path / "skills.db"))
    await reopened.start()
    try:
        assert reopened.get_skill(SKILL) == VIOLIN_BY_EAR  # what skills.db holds is the definition, to the field
    finally:
        await reopened.stop()
    # The 90 days are what decay reads: at ASSIST she keeps the level until 90 days have passed, where the default 14 would have taken it.
    await parts.skills.acquire_skill(AGENT, SKILL, source="mentoring", proficiency=ProficiencyLevel.ASSIST)
    now = time.time()
    assert await parts.skills.check_decay(now=now + 89 * DAY) == [] and await level_of(parts.skills) == 2
    [decayed] = await parts.skills.check_decay(now=now + 91 * DAY)
    assert (decayed.skill_id, decayed.proficiency) == (SKILL, ProficiencyLevel.FOLLOW) and await level_of(parts.skills) == 1


def test_the_phrase_and_the_field_names_are_the_producers() -> None:
    assert QUALIFYING_LABEL == "Twinkle, phrase 1" and QUALIFYING_PHRASE_KEY == phrase_key_of(QUALIFYING_LABEL) == "twinkle-phrase-1"
    assert {"n_model", "note_errors", "median_abs_onset_ms", "max_abs_onset_ms"} <= set(STATS_KEYS)  # a renamed figure must fail here
    test = ViolinByEarQualification()
    assert (test.name, test.tier, test.threshold) == ("violin_by_ear_twinkle_1", 2, 1.0) and test.description
    assert isinstance(test, QualificationTest)  # the harness's protocol


# --------------------------------------------------------------------------- #
# The registration (_wire_lessons)
# --------------------------------------------------------------------------- #
class _Callsigns:
    def get_callsign(self, role: str) -> str:
        return "Ezri"


def _runtime(tmp_path: Path, **skill_parts: Any) -> SimpleNamespace:
    """The runtime ``_wire_lessons`` reads, with the skill parts it is given: lessons on, one role allowlisted, nothing recorded yet."""
    config = SystemConfig()
    config.lessons.enabled, config.lessons.crew_allowlist = True, ["counselor"]
    return SimpleNamespace(
        config=config,
        data_dir=tmp_path / "data",
        emit_event=lambda *_args, **_kwargs: None,
        music_host=object(),
        practice_records=object(),
        hearing_control=object(),
        audio_floor=object(),
        creative_output_writer=object(),
        chat_thread_store=object(),
        callsign_registry=_Callsigns(),
        **skill_parts,
    )


@pytest.fixture
def wired() -> Any:
    """Closes what each wiring built, as the shutdown does, and waits for the store's thread."""
    runtimes: list[Any] = []
    yield runtimes.append
    for runtime in runtimes:
        shutdown_module._close_lessons(runtime)
    for thread in [item for item in threading.enumerate() if item.name.startswith(IO_THREAD_PREFIX)]:
        thread.join(timeout=5)


def _runtime_of(parts: Parts, tmp_path: Path) -> SimpleNamespace:
    return _runtime(
        tmp_path,
        skill_registry=parts.registry,
        skill_service=parts.skills,
        qualification_harness=parts.harness,
        qual_skill_bridge=parts.bridge,
    )


async def test_registration_runs_on_every_start_without_duplicates(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, wired: Any
) -> None:
    first = await start_parts(tmp_path)  # a start: nothing registered yet
    try:
        runtime = _runtime_of(first, tmp_path)
        with caplog.at_level(logging.DEBUG, logger=WIRING):
            assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
        wired(runtime)
        [registered] = [r for r in caplog.records if r.name == WIRING and "registered for the violin skill" in r.getMessage()]
        assert registered.levelno == logging.INFO and SKILL in registered.getMessage() and NAME in registered.getMessage()
        assert [r for r in caplog.records if r.name == WIRING and r.levelno >= logging.WARNING] == []
        assert first.registry.get_skill(SKILL) == VIOLIN_BY_EAR
        assert isinstance(first.harness.registered_tests[NAME], ViolinByEarQualification)
        assert first.bridge.get_mappings() == {NAME: SKILL}
    finally:
        await stop_parts(first)

    # The next start: new objects over the same files, and a definition an older build left stale in skills.db.
    second = await start_parts(tmp_path)
    try:
        await second.registry.register_skill(dataclasses.replace(VIOLIN_BY_EAR, decay_rate_days=14))
        runtime = _runtime_of(second, tmp_path)
        for _ in range(2):  # and a second wiring in the same process
            assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
            shutdown_module._close_lessons(runtime)
        assert [item.skill_id for item in second.registry.list_skills()].count(SKILL) == 1
        assert second.registry.get_skill(SKILL) == VIOLIN_BY_EAR  # registered again on this start: the stale row is replaced
        assert [name for name, test in second.harness.registered_tests.items() if isinstance(test, ViolinByEarQualification)] == [NAME]
        assert second.bridge.get_mappings() == {NAME: SKILL}
        reread = SkillRegistry(db_path=str(tmp_path / "skills.db"))  # skills.db holds one definition: a registry started over it reads one
        await reread.start()
        try:
            assert [item.skill_id for item in reread.list_skills()].count(SKILL) == 1 and reread.get_skill(SKILL) == VIOLIN_BY_EAR
        finally:
            await reread.stop()
        # What the wiring registered is what the chain needs: a lesson opens, is graded and advances her one level.
        record, chain = a_lesson(["ok", "ok", "ok"]), second.chain()
        await chain.opened(record)
        answer = await chain.closed(record)
        assert answer is not None and (answer["level_before"], answer["level_after"], answer["error"]) == (1, 2, None)
        assert await level_of(second.skills) == 2
    finally:
        await stop_parts(second)


@pytest.mark.parametrize("how", ["absent", "none"])
async def test_wiring_without_skill_parts_logs_nothing_at_info_or_above(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, wired: Any, how: str
) -> None:
    names = ("skill_registry", "skill_service", "qualification_harness", "qual_skill_bridge")
    runtime = _runtime(tmp_path, **({} if how == "absent" else dict.fromkeys(names)))
    with caplog.at_level(logging.DEBUG, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    wired(runtime)
    records = [r for r in caplog.records if r.name == WIRING]
    loud = [r.getMessage() for r in records if r.levelno >= logging.INFO]
    assert len(loud) == 1 and "allowlisted for lessons: counselor (Ezri)" in loud[0]  # the service's own line, and no other
    assert not any(word in message for message in loud for word in ("skill", "qualification", "violin"))
    [said] = [r for r in records if r.levelno == logging.DEBUG and "violin skill" in r.getMessage()]  # premise: the step ran
    assert all(name in said.getMessage() for name in names)


async def test_wiring_with_only_the_registry_registers_the_skill_and_says_the_rest_is_absent(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, wired: Any
) -> None:
    (tmp_path / "skills").mkdir()
    bare = await start_parts(tmp_path / "skills")  # nothing registered by the fixture
    try:
        runtime = _runtime(tmp_path, skill_registry=bare.registry)
        with caplog.at_level(logging.DEBUG, logger=WIRING):
            assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
        wired(runtime)
        assert bare.registry.get_skill(SKILL) == VIOLIN_BY_EAR and bare.harness.registered_tests == {} and bare.bridge.get_mappings() == {}
    finally:
        await stop_parts(bare)
    said = [r.getMessage() for r in caplog.records if r.name == WIRING and "violin skill" in r.getMessage()]
    assert len(said) == 2 and all(NAME not in message for message in said)  # one INFO for the skill, one DEBUG for the rest
    assert [r for r in caplog.records if r.name == WIRING and r.levelno >= logging.WARNING] == []


async def test_a_registration_that_fails_is_one_warning_and_lessons_still_wire(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, wired: Any
) -> None:
    class BrokenRegistry(SkillRegistry):
        async def register_skill(self, defn: Any) -> Any:
            raise RuntimeError(SENTINEL)

    class BrokenHarness(QualificationHarness):
        def register_test(self, test: Any) -> None:
            raise RuntimeError(SENTINEL)

    registry = BrokenRegistry(db_path=str(tmp_path / "skills.db"))
    store = QualificationStore(data_dir=tmp_path)
    runtime = _runtime(
        tmp_path, skill_registry=registry, qualification_harness=BrokenHarness(store=store), qual_skill_bridge=QualificationSkillBridge()
    )
    with caplog.at_level(logging.DEBUG, logger=WIRING):
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
    wired(runtime)
    warnings = [r.getMessage() for r in caplog.records if r.name == WIRING and r.levelno == logging.WARNING]
    assert len(warnings) == 2 and SKILL in warnings[0] and NAME in warnings[1] and all(SENTINEL not in message for message in warnings)
    assert runtime.lessons is not None  # the lessons are wired all the same
    assert runtime.qual_skill_bridge.get_mappings() == {}  # no mapping to a test that is not there


def test_public_properties_return_the_private_objects(tmp_path: Path) -> None:
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data")
    try:
        assert {"_qualification_harness", "_qual_skill_bridge"} <= set(vars(runtime))  # both are set in __init__, not first in start()
        assert (runtime.qualification_harness, runtime.qual_skill_bridge) == (None, None)  # before start()
        harness, bridge = object(), object()
        runtime._qualification_harness, runtime._qual_skill_bridge = harness, bridge  # noqa: SLF001
        assert runtime.qualification_harness is harness and runtime.qual_skill_bridge is bridge
        for name in ("qualification_harness", "qual_skill_bridge"):
            assert isinstance(getattr(ProbOSRuntime, name), property) and getattr(ProbOSRuntime, name).fset is None
            with pytest.raises(AttributeError):
                setattr(runtime, name, object())  # read-only
        assert runtime.qualification_harness is harness and runtime.qual_skill_bridge is bridge
    finally:
        # Closes the profile store, which a never-started runtime would otherwise keep open
        # (``stop()`` closes nothing of a runtime that never started).
        runtime.profile_store.close()


# --------------------------------------------------------------------------- #
# The qualification: what is graded
# --------------------------------------------------------------------------- #
async def test_qualification_measures_by_ear_attempts_only(parts: Parts) -> None:
    # Rounds 1 and 2 are right by ear. Round 3's attempt has a wrong note, round 4's has no figures and round 5 has no attempt. Every
    # round also holds a perfect retry and a perfect model block, the retention check's take is perfect, and so is an item numbered 0:
    # each would be an ok attempt if it were read as one, and none is a by-ear attempt.
    record = a_lesson(["ok", "ok", "bad", "unmeasured", "none"])
    record["rounds"].insert(0, a_round(0, "ok"))
    perfect_blocks = [
        record["retention"]["measured"]["stats"],
        record["rounds"][0]["attempt"]["measured"]["stats"],
        *(item[beat]["measured"]["stats"] for item in record["rounds"][3:] for beat in ("retry", "model")),
        *(item["model"]["attempt_vs_model"]["stats"] for item in record["rounds"][3:]),
    ]
    assert all(stats["note_errors"] == 0 and stats["max_abs_onset_ms"] <= 120 for stats in perfect_blocks)  # premise: the decoys are perfect

    result = await graded(parts, record)

    assert (result.score, result.passed, result.error, result.inconclusive) == (2 / 3, False, None, False)
    assert result.details["longest_run"] == 2 and result.details["take_ids"] == ["take-1", "take-2"]
    assert [item["round"] for item in result.details["attempts"]] == [1, 2, 3, 4]  # no round 0, no retry, no model block, no round 5
    assert [item["ok"] for item in result.details["attempts"]] == [True, True, False, False]
    # With every attempt wrong and everything else perfect she has made none by ear.
    every_wrong = await graded(parts, a_lesson(["bad", "bad", "bad"]))
    assert (every_wrong.score, every_wrong.passed, every_wrong.details["take_ids"], every_wrong.details["longest_run"]) == (0.0, False, [], 0)


@pytest.mark.parametrize("spec", ["wrong_beat", "wrong_round", "other_lesson", "no_take", "empty_take", "no_stats", "unmeasured"])
async def test_an_attempt_not_measured_against_his_phrase_of_this_round_of_this_lesson_or_without_a_take_is_not_ok(
    parts: Parts, spec: str
) -> None:
    result = await graded(parts, a_lesson(["ok", spec, "ok"]))

    assert (result.score, result.passed, result.error) == (1 / 3, False, None)
    assert [item["ok"] for item in result.details["attempts"]] == [True, False, True]  # the one that fails a condition breaks the run


async def test_the_grader_reads_the_blocks_the_real_measure_makes(parts: Parts) -> None:
    def real_round(number: int, played: tuple[tuple[int, float, float], ...]) -> dict[str, Any]:
        against = {"lesson_id": LESSON, "round": number, "beat": "phrase", "listen_id": f"listen-{number}"}
        return {"round": number, "attempt": {"take_id": f"take-{number}", "measured": measure(MODEL, as_s0_notes(played), against)}}

    record = a_lesson([], rounds=[real_round(1, RIGHT), real_round(2, RIGHT), real_round(3, WRONG_PITCH), real_round(4, RIGHT)])
    assert [item["attempt"]["measured"]["stats"]["note_errors"] for item in record["rounds"]] == [0, 0, 1, 0]  # premise

    result = await graded(parts, record)

    assert (result.score, result.passed, result.details["take_ids"]) == (2 / 3, False, ["take-1", "take-2"])
    passing = await graded(parts, a_lesson([], rounds=[real_round(number, RIGHT) for number in (1, 2, 3)]))
    assert (passing.score, passing.passed, passing.details["take_ids"]) == (1.0, True, ["take-1", "take-2", "take-3"])


@pytest.mark.parametrize(
    ("specs", "score", "passed", "takes", "longest"),
    [
        (["ok", "ok", "ok"], 1.0, True, [1, 2, 3], 3),
        (["ok", "ok", "ok", "ok"], 1.0, True, [1, 2, 3], 4),  # the first window of three
        (["bad", "ok", "ok", "ok"], 1.0, True, [2, 3, 4], 3),
        (["ok", "ok", "bad", "ok", "ok"], 2 / 3, False, [1, 2], 2),  # four right in all, but never three in a row
        (["ok", "bad", "ok", "ok"], 2 / 3, False, [3, 4], 2),  # the first longest run
        (["ok", "ok", "bad", "ok", "ok", "ok"], 1.0, True, [4, 5, 6], 3),  # the first run of three is the later one
        (["ok", "bad", "ok"], 1 / 3, False, [1], 1),
        (["bad", "bad"], 0.0, False, [], 0),
        (["ok", "ok", "none", "ok"], 1.0, True, [1, 2, 4], 3),  # a round with no attempt breaks nothing
        (["ok", "ok", "unmeasured", "ok", "ok"], 2 / 3, False, [1, 2], 2),  # an attempt with no figures does
    ],
)
async def test_qualification_needs_three_consecutive(
    parts: Parts, specs: list[str], score: float, passed: bool, takes: list[int], longest: int
) -> None:
    result = await graded(parts, a_lesson(specs))

    assert (result.score, result.passed, result.error, result.inconclusive) == (score, passed, None, False)
    assert result.details["take_ids"] == [f"take-{number}" for number in takes]
    assert result.details["longest_run"] == longest


@pytest.mark.parametrize("timeline", [TIMELINE, EARLIER_TIMELINE, None, "", "unknown"], ids=["current", "earlier", "null", "empty", "unknown"])
@pytest.mark.parametrize("current", [TIMELINE, None, "unknown"], ids=["now", "no_current", "unknown_current"])
async def test_qualification_reads_current_timeline_only(parts: Parts, timeline: str | None, current: str | None) -> None:
    record = a_lesson(["ok", "ok", "ok"], timeline_id=timeline)

    result = await graded(parts, record, timeline=current)

    if timeline == TIMELINE and current == TIMELINE:
        assert (result.score, result.passed, result.error) == (1.0, True, None)
        return
    # An earlier crew's lesson, one with no timeline, and any lesson when this crew has none, are not graded: a null never matches a null.
    assert (result.score, result.passed, result.error, result.inconclusive, result.details) == (0.0, False, REFUSED_ERROR, True, {})
    assert (await parts.store.get_baseline(AGENT, NAME)) is None


def _no_lesson_id(record: dict[str, Any]) -> None:
    del record["lesson_id"]


@pytest.mark.parametrize(
    "change",
    [
        lambda r: r.update(phrase_key="mary-had-a-little-lamb"),
        lambda r: r.update(phrase_key="twinkle-phrase-2"),
        lambda r: r.pop("phrase_key"),
        lambda r: r.update(agent_id=OTHER_AGENT),
        lambda r: r.update(ended_by="restart"),
        lambda r: r.update(status="open"),
        lambda r: r.update(status=None),
        lambda r: r.update(rounds=[]),
        lambda r: r.update(rounds=[a_round(1, "none"), a_round(2, "none")]),
        lambda r: r.update(rounds=None),
        lambda r: r.update(rounds="not a list"),
        lambda r: r.pop("rounds"),
        _no_lesson_id,
    ],
    ids=[
        "another_phrase", "twinkle_2", "no_phrase", "another_agent", "restart_close", "still_open", "no_status",
        "no_rounds", "rounds_without_attempts", "rounds_null", "rounds_not_a_list", "rounds_missing", "no_lesson_id",
    ],
)
async def test_another_phrase_another_agent_a_restart_close_or_no_attempt_is_not_graded(parts: Parts, change: Any) -> None:
    perfect = a_lesson(["ok", "ok", "ok"])
    assert grade(perfect, agent_id=AGENT, timeline_id=TIMELINE) is not None  # premise: the unchanged record is graded
    record = copy.deepcopy(perfect)
    change(record)

    assert grade(record, agent_id=AGENT, timeline_id=TIMELINE) is None
    result = await graded(parts, record)
    assert (result.score, result.passed, result.error, result.inconclusive) == (0.0, False, REFUSED_ERROR, True)
    assert await parts.store.get_baseline(AGENT, NAME) is None


@pytest.mark.parametrize("record", [None, "text", 7, [], {}, {"rounds": [None, 3, "x", {"round": 1}]}], ids=repr)
def test_the_grader_is_total_over_a_record_of_any_shape(record: Any) -> None:
    assert grade(record, agent_id=AGENT, timeline_id=TIMELINE) is None
    assert grade(record, agent_id=None, timeline_id=None) is None  # type: ignore[arg-type]
    assert by_ear_attempts(record) == ()


UNREADABLE_AT = {
    "the_record": (),
    "an_attempt": ("attempt",),
    "its_measured": ("attempt", "measured"),
    "its_stats": ("attempt", "measured", "stats"),
    "its_against": ("attempt", "measured", "against"),
}


def _one_warning(caplog: pytest.LogCaptureFixture) -> None:
    """Exactly one record on the grader's logger since the last call: a WARNING that holds the exception and nothing of the record."""
    [line] = [r for r in caplog.records if r.name == QUALIFICATION_LOG]
    assert line.levelno == logging.WARNING and line.exc_info is not None and line.exc_info[0] is RuntimeError
    assert not [text for text in (SENTINEL, LESSON, AGENT, TIMELINE) if text in line.getMessage()]
    caplog.clear()


@pytest.mark.parametrize("where", list(UNREADABLE_AT))
async def test_a_record_whose_reads_raise_is_not_graded_and_nothing_raises(
    parts: Parts, caplog: pytest.LogCaptureFixture, where: str
) -> None:
    path, record = UNREADABLE_AT[where], a_lesson(["ok", "ok", "ok"])
    assert grade(record, agent_id=AGENT, timeline_id=TIMELINE).passed is True  # type: ignore[union-attr]  (premise: it grades as it stands)
    holder: Any = record["rounds"][1]  # the middle round: the round before it has been read when it fails
    for key in path[:-1]:
        holder = holder[key]
    if path:
        holder[path[-1]] = Unreadable()
    else:
        record = Unreadable()

    with caplog.at_level(logging.DEBUG, logger=QUALIFICATION_LOG):
        assert by_ear_attempts(record) == ()  # all or nothing: the attempts read before the failure are not kept
        _one_warning(caplog)
        assert grade(record, agent_id=AGENT, timeline_id=TIMELINE) is None
        _one_warning(caplog)
        result = await parts.harness.run_test(AGENT, NAME, LessonAtClose(record, TIMELINE))
        _one_warning(caplog)

    assert (result.score, result.passed, result.error, result.inconclusive, result.details) == (0.0, False, REFUSED_ERROR, True, {})
    stored = await parts.store.get_latest(AGENT, NAME)
    assert stored is not None and (stored.error, stored.inconclusive) == (REFUSED_ERROR, True)  # the fixed refusal, never the exception's text
    assert await parts.store.get_baseline(AGENT, NAME) is None


def test_a_round_number_that_comes_twice_counts_once_and_the_items_of_a_round_are_read_in_round_order() -> None:
    # One round number in two items counts once, by its first item that holds an attempt: an ok first item beats a failing later one, a
    # failing first item beats an ok later one, and an item with no attempt is passed over. The items carry different take ids, to show
    # which of them counted; a reversal of first and last fails the first, the third and the fourth.
    for first, second, ok, take in (
        ("ok", "bad", True, "take-1"),  # the first item is ok and the second fails: ok, and the first item's take
        ("none", "ok", True, "take-1-again"),  # the first item holds no attempt: the second is the first that does
        ("bad", "ok", False, "take-1"),  # the first fails and the second is ok: the first wins, so the round is not ok
        ("ok", "ok", True, "take-1"),  # the same attempt twice is one attempt, the first item's
    ):
        record = a_lesson([first], decoys=False)
        again = a_round(1, second, decoys=False)
        if "attempt" in again:
            again["attempt"]["take_id"] = "take-1-again"
        record["rounds"].append(again)
        assert [(item.round, item.ok, item.take_id) for item in by_ear_attempts(record)] == [(1, ok, take)], (first, second)
    twice = a_lesson(["ok", "ok"])
    twice["rounds"].append(copy.deepcopy(twice["rounds"][0]))  # round 1 again, which must not make a third attempt
    assert [attempt.round for attempt in by_ear_attempts(twice)] == [1, 2]
    assert grade(twice, agent_id=AGENT, timeline_id=TIMELINE).passed is False  # type: ignore[union-attr]
    backwards = a_lesson(["ok", "ok", "ok"])
    backwards["rounds"].reverse()
    assert [attempt.round for attempt in by_ear_attempts(backwards)] == [1, 2, 3]
    for number in (True, 0, -1, 1.0, "1", None):  # no round is numbered with a bool, a float, a word or less than 1
        odd = a_lesson(["ok"])
        odd["rounds"][0]["round"] = number
        assert by_ear_attempts(odd) == (), number


# --------------------------------------------------------------------------- #
# The qualification: figures that are not plain numbers
# --------------------------------------------------------------------------- #
def _with_figure(field: str, value: Any) -> dict[str, Any]:
    """Three attempts, the second of which carries ``value`` in ``field`` of its figures."""
    record = a_lesson(["ok", "ok", "ok"])
    record["rounds"][1]["attempt"]["measured"]["stats"][field] = value
    return record


BAD_FIGURES = {
    "note_errors": [False, True, None, "0", 0.0, 1, 2, -1, float("nan"), float("inf")],
    "median_abs_onset_ms": [False, True, None, "0", "20", float("nan"), float("inf"), float("-inf"), -1, -0.001, 60.001, 61, 10**400, [], {}],
    "max_abs_onset_ms": [False, True, None, "0", "45", float("nan"), float("inf"), float("-inf"), -1, -0.001, 120.001, 121, 10**400, [], {}],
}
GOOD_FIGURES = {"note_errors": [0], "median_abs_onset_ms": [0, 0.0, 20, 60, 60.0], "max_abs_onset_ms": [0, 0.0, 45, 120, 120.0]}


@pytest.mark.parametrize(
    ("field", "value"), [(field, value) for field, values in BAD_FIGURES.items() for value in values], ids=lambda value: repr(value)[:24]
)
def test_figures_that_are_not_plain_numbers_never_pass(field: str, value: Any) -> None:
    assert grade(_with_figure(field, GOOD_FIGURES[field][-1]), agent_id=AGENT, timeline_id=TIMELINE).passed is True  # premise: it passes
    record = _with_figure(field, value)

    result = grade(record, agent_id=AGENT, timeline_id=TIMELINE)

    assert result is not None and result.passed is False and result.score == 1 / 3
    [first, second, third] = result.details["attempts"]
    assert (first["ok"], second["ok"], third["ok"]) == (True, False, True)
    plain = isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and value not in (float("inf"), float("-inf"))
    assert second[field] == (value if plain else None)  # a figure that is not a plain number is None, never the value
    json.dumps(result.details, allow_nan=False)  # and the details are strict JSON, whatever the record held


@pytest.mark.parametrize(
    ("field", "value"), [(field, value) for field, values in GOOD_FIGURES.items() for value in values], ids=lambda value: repr(value)[:24]
)
def test_a_figure_on_a_bound_passes(field: str, value: Any) -> None:
    result = grade(_with_figure(field, value), agent_id=AGENT, timeline_id=TIMELINE)

    assert result is not None and result.passed is True and result.score == 1.0  # exactly 60 and 120 pass: the bounds are inclusive


def test_a_figure_one_millisecond_over_a_bound_does_not_pass() -> None:
    for field, bound in (("median_abs_onset_ms", 60), ("max_abs_onset_ms", 120)):
        on, over = (grade(_with_figure(field, bound + step), agent_id=AGENT, timeline_id=TIMELINE) for step in (0, 1))
        assert on is not None and on.passed is True and over is not None and over.passed is False, field


# --------------------------------------------------------------------------- #
# The qualification: what the details and the stored row hold
# --------------------------------------------------------------------------- #
async def test_details_carry_ids_and_figures_only(parts: Parts) -> None:
    record = a_lesson(["ok", "ok", "ok", "bad"])
    before = copy.deepcopy(record)

    result = await graded(parts, record)

    assert record == before  # the grader changed nothing in the record
    assert set(result.details) == {"lesson_id", "phrase_key", "timeline_id", "take_ids", "longest_run", "bounds", "attempts"}
    assert result.details["bounds"] == {"note_errors": 0, "median_abs_onset_ms": 60, "max_abs_onset_ms": 120}
    assert (result.details["lesson_id"], result.details["phrase_key"], result.details["timeline_id"]) == (LESSON, QUALIFYING_PHRASE_KEY, TIMELINE)
    for item in result.details["attempts"]:
        assert set(item) == {"round", "take_id", "note_errors", "median_abs_onset_ms", "max_abs_onset_ms", "n_model", "ok"}
    assert result.details["attempts"][0] == {
        "round": 1, "take_id": "take-1", "note_errors": 0, "median_abs_onset_ms": 20.0, "max_abs_onset_ms": 45.0, "n_model": 8, "ok": True
    }
    seen = [json.dumps(result.details)]
    for stored in (await parts.store.get_latest(AGENT, NAME), *await parts.store.get_history(AGENT, NAME)):
        assert stored is not None
        seen.append(json.dumps(stored.details))
    # The seeded notes, recording, record path, state, comparison, interpretation and performance are in the record, and in none of the rows.
    assert "SENTINEL" in json.dumps(record)  # premise
    assert not [text for text in seen if "SENTINEL" in text or "C:/" in text or "sha" in text.lower()]


async def test_an_off_close_run_is_inconclusive_sets_no_baseline_and_advances_nothing(parts: Parts) -> None:
    await parts.skills.acquire_skill(AGENT, SKILL, source="mentoring", proficiency=ProficiencyLevel.FOLLOW)
    before = await whole_profile(parts.skills)
    # A runtime that even carries a perfect lesson: only a lesson's close hands one over, so this run is not graded.
    carrying = SimpleNamespace(record=a_lesson(["ok", "ok", "ok"]), timeline_id=TIMELINE, lessons=SimpleNamespace())

    tiered = await parts.harness.run_tier(AGENT, 2, carrying)  # the drift scheduler's weekly run
    everything = await parts.harness.run_all(AGENT, carrying)  # /qualify
    baselines = await parts.harness.run_baseline(AGENT, None)

    for result in (*tiered, *everything, *baselines):
        assert (result.test_name, result.tier, result.score, result.passed, result.duration_ms) == (NAME, 2, 0.0, False, 0.0)
        assert (result.error, result.inconclusive, result.is_baseline, result.details) == (OFF_CLOSE_ERROR, True, False, {})
    assert len(tiered) == len(everything) == len(baselines) == 1
    stored = await parts.store.get_latest(AGENT, NAME)
    assert stored is not None and (stored.error, stored.inconclusive, stored.is_baseline) == (OFF_CLOSE_ERROR, True, False)
    assert await parts.store.get_baseline(AGENT, NAME) is None  # the error keeps the harness from capturing one
    assert len(await parts.store.get_history(AGENT, NAME)) == 3
    # Nothing advanced: the bridge refuses the result, and skills.db is as it was.
    assert await parts.bridge.process_qualification(AGENT, NAME, stored.score, stored.passed) is None
    assert await whole_profile(parts.skills) == before and await parts.harness.compare(AGENT, NAME) is None
    assert OFF_CLOSE_ERROR != REFUSED_ERROR and qualification_module.OFF_CLOSE_ERROR is OFF_CLOSE_ERROR


# --------------------------------------------------------------------------- #
# The chain
# --------------------------------------------------------------------------- #
async def test_chain_closed_advances_one_level_through_the_real_bridge(parts: Parts) -> None:
    chain, record = parts.chain(), a_lesson(["ok", "ok", "ok"])
    await chain.opened(record)
    assert await level_of(parts.skills) == 1
    before = copy.deepcopy(record)

    answer = await chain.closed(record)

    assert record == before  # the chain changed nothing in the record
    assert answer is not None and set(answer) == ANSWER_KEYS  # section 13's keys, and the error
    assert answer == {
        "name": NAME, "passed": True, "score": 1.0, "level_before": 1, "level_after": 2, "lesson_id": LESSON,
        "take_ids": ["take-1", "take-2", "take-3"], "timeline_id": TIMELINE, "at": ENDED_AT, "error": None,
    }
    held = await skill_record(parts.skills)
    assert held is not None and held.proficiency is ProficiencyLevel.ASSIST  # one level, though a score of 1.0 clears every threshold
    assert held.assessment_history[-1]["source"] == "qualification" and "violin_by_ear_twinkle_1" in held.assessment_history[-1]["notes"]
    row = await parts.store.get_latest(AGENT, NAME)
    assert row is not None and (row.passed, row.score, row.tier, row.inconclusive, row.error) == (True, 1.0, 2, False, None)
    assert (row.details["lesson_id"], row.details["take_ids"], row.details["longest_run"]) == (LESSON, answer["take_ids"], 3)
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    # The next lesson, passed too, is the next level.
    later = await chain.closed(a_lesson(["ok", "ok", "ok"], lesson_id=LATER_LESSON))
    assert later is not None and (later["level_before"], later["level_after"]) == (2, 3) and await level_of(parts.skills) == 3


async def test_chain_closed_failed_advances_nothing_and_says_so(parts: Parts) -> None:
    chain = parts.chain()
    record = a_lesson(["ok", "ok", "bad"])  # 2/3 is 0.67: above the 0.50 the first level asks, but it is not a pass
    await chain.opened(record)
    before = await whole_profile(parts.skills)

    answer = await chain.closed(record)

    assert answer == {
        "name": NAME, "passed": False, "score": 2 / 3, "level_before": 1, "level_after": 1, "lesson_id": LESSON,
        "take_ids": ["take-1", "take-2"], "timeline_id": TIMELINE, "at": ENDED_AT, "error": None,
    }
    assert await whole_profile(parts.skills) == before and parts.bridge.get_advancement_history() == []
    row = await parts.store.get_latest(AGENT, NAME)
    assert row is not None and (row.passed, row.score, row.inconclusive, row.error) == (False, 2 / 3, False, None)


async def test_chain_pass_at_shape_or_without_a_record_says_so(parts: Parts) -> None:
    chain = parts.chain()
    await parts.skills.acquire_skill(AGENT, SKILL, source="mentoring", proficiency=ProficiencyLevel.SHAPE)
    shaped = await whole_profile(parts.skills)

    at_shape = await chain.closed(a_lesson(["ok", "ok", "ok"]))

    assert at_shape is not None and (at_shape["passed"], at_shape["level_before"], at_shape["level_after"], at_shape["error"]) == (True, 7, 7, None)
    assert await whole_profile(parts.skills) == shaped  # nothing above SHAPE to move to

    unheld = await chain.closed(a_lesson(["ok", "ok", "ok"], agent_id=OTHER_AGENT))

    assert unheld is not None and (unheld["passed"], unheld["level_before"], unheld["level_after"], unheld["error"]) == (True, None, None, None)
    assert (await parts.skills.get_profile(OTHER_AGENT)).all_skills == []  # the bridge does not create a record
    assert [advance.agent_id for advance in parts.bridge.get_advancement_history()] == []


async def test_chain_opened_acquires_by_mentoring_once_and_never_resets(parts: Parts) -> None:
    chain, record = parts.chain(), a_lesson(["ok", "ok", "ok"])

    await chain.opened(record)

    first = await skill_record(parts.skills)
    assert first is not None and (first.proficiency, first.acquisition_source, first.exercise_count) == (ProficiencyLevel.FOLLOW, "mentoring", 0)
    await chain.closed(record)
    await chain.round_completed(record)
    await chain.round_completed(record)
    advanced = await skill_record(parts.skills)
    assert advanced is not None and (advanced.proficiency, advanced.exercise_count) == (ProficiencyLevel.ASSIST, 2)

    await chain.opened(a_lesson(["ok"], lesson_id=LATER_LESSON))  # the next lesson's start

    assert await skill_record(parts.skills) == advanced  # level, exercises, history and first date are all kept
    await parts.skills.suspend_skill(AGENT, SKILL, True)
    suspended = await skill_record(parts.skills)
    await chain.opened(a_lesson(["ok"], lesson_id=LATER_LESSON))
    assert suspended is not None and suspended.suspended and await skill_record(parts.skills) == suspended  # a suspension is kept too


async def test_chain_opened_that_fails_is_one_warning_and_the_next_start_tries_again(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, parts: Parts
) -> None:
    class FlakySkills(AgentSkillService):
        failures = 1

        async def acquire_skill(self, *args: Any, **kwargs: Any) -> Any:
            if FlakySkills.failures:
                FlakySkills.failures -= 1
                raise RuntimeError(SENTINEL)
            return await super().acquire_skill(*args, **kwargs)

    flaky = FlakySkills(db_path=str(parts.path / "skills.db"), registry=parts.registry)
    await flaky.start()
    try:
        chain = parts.chain(skills=flaky)
        with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
            await chain.opened(a_lesson(["ok"]))
            warnings = [r for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.WARNING]
            assert len(warnings) == 1 and LESSON in warnings[0].getMessage() and SENTINEL not in warnings[0].getMessage()
            assert await level_of(flaky) is None  # nothing was given

            await chain.opened(a_lesson(["ok"], lesson_id=LATER_LESSON))  # the next lesson start tries again

        assert await level_of(flaky) == 1 and len([r for r in caplog.records if r.levelno >= logging.WARNING]) == 1
    finally:
        await flaky.stop()


async def test_chain_opened_by_two_starts_at_once_acquires_once(parts: Parts) -> None:
    emitted: list[Any] = []
    parts.skills.set_event_emitter(lambda event, payload: emitted.append(payload["reason"]))
    chain = parts.chain()

    await asyncio.gather(*(chain.opened(a_lesson(["ok"], lesson_id=f"lesson-{index}")) for index in range(3)))

    assert emitted == ["acquired"] and await level_of(parts.skills) == 1


async def test_chain_round_completed_records_exercise(parts: Parts, caplog: pytest.LogCaptureFixture) -> None:
    chain, record = parts.chain(), a_lesson(["ok"])
    await chain.opened(record)
    first = await skill_record(parts.skills)
    assert first is not None and first.exercise_count == 0

    await chain.round_completed(record)
    await chain.round_completed(record)

    held = await skill_record(parts.skills)
    assert held is not None and held.exercise_count == 2 and held.last_exercised >= first.last_exercised
    assert held.proficiency is ProficiencyLevel.FOLLOW  # an exercise moves no level
    # A missing record is no error: a DEBUG line, and nothing is created.
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await chain.round_completed(a_lesson(["ok"], agent_id=OTHER_AGENT))
    assert [r.levelno for r in caplog.records if r.name == SKILL_LOG] == [logging.DEBUG]
    assert (await parts.skills.get_profile(OTHER_AGENT)).all_skills == []


async def test_chain_round_completed_that_fails_is_one_warning_and_not_retried(
    parts: Parts, caplog: pytest.LogCaptureFixture
) -> None:
    class Counting(AgentSkillService):
        calls = 0

        async def record_exercise(self, agent_id: str, skill_id: str, *, source: Any = None) -> Any:
            Counting.calls += 1
            raise RuntimeError(SENTINEL)

    failing = Counting(db_path=str(parts.path / "skills.db"), registry=parts.registry)
    await failing.start()
    try:
        with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
            await parts.chain(skills=failing).round_completed(a_lesson(["ok"]))
    finally:
        await failing.stop()
    warnings = [r for r in caplog.records if r.name == SKILL_LOG]
    assert Counting.calls == 1 and [r.levelno for r in warnings] == [logging.WARNING] and SENTINEL not in warnings[0].getMessage()


class CountingBridge(QualificationSkillBridge):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.asked: list[tuple[Any, ...]] = []

    async def process_qualification(self, agent_id: str, test_name: str, score: float, passed: bool) -> Any:
        self.asked.append((agent_id, test_name, score, passed))
        return await super().process_qualification(agent_id, test_name, score, passed)


class RaisingBridge(CountingBridge):
    async def process_qualification(self, agent_id: str, test_name: str, score: float, passed: bool) -> Any:
        self.asked.append((agent_id, test_name, score, passed))
        raise RuntimeError(SENTINEL)


class RaisingHarness(QualificationHarness):
    async def run_test(self, agent_id: str, test_name: str, runtime: Any) -> Any:
        raise RuntimeError(SENTINEL)


class RaisingTest(ViolinByEarQualification):
    async def run(self, agent_id: str, runtime: Any) -> Any:
        raise RuntimeError(SENTINEL)


class UnreadableDetailsHarness(QualificationHarness):
    """The real harness, which stores the real result and answers the chain one whose ``details`` cannot be read."""

    async def run_test(self, agent_id: str, test_name: str, runtime: Any) -> Any:
        return dataclasses.replace(await super().run_test(agent_id, test_name, runtime), details=Unreadable())


@pytest.mark.parametrize("fault", ["run_test", "bridge", "test"])
async def test_chain_degrades_with_a_fixed_code_when_a_part_raises(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, fault: str
) -> None:
    harness_cls = RaisingHarness if fault == "run_test" else QualificationHarness
    bridge_cls = RaisingBridge if fault == "bridge" else CountingBridge
    started = await start_parts(tmp_path, harness_cls=harness_cls, bridge_cls=bridge_cls)
    try:
        await started.registry.register_skill(VIOLIN_BY_EAR)
        started.harness.register_test(RaisingTest() if fault == "test" else ViolinByEarQualification())
        started.bridge.register_mapping(NAME, SKILL)
        chain, record = started.chain(), a_lesson(["ok", "ok", "ok"])
        await chain.opened(record)
        with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
            answer = await chain.closed(record)  # never raises

        assert answer is not None and set(answer) == ANSWER_KEYS
        assert SENTINEL not in json.dumps(answer)  # a fixed code, never an exception text
        assert (answer["level_before"], answer["level_after"], answer["lesson_id"], answer["timeline_id"]) == (1, 1, LESSON, TIMELINE)
        assert await level_of(started.skills) == 1  # no level moved
        errors = [r.getMessage() for r in caplog.records if r.name == SKILL_LOG and r.levelno == logging.ERROR]
        stored = await started.store.get_latest(AGENT, NAME)
        if fault == "run_test":
            assert (answer["error"], answer["passed"], answer["score"], answer["take_ids"]) == ("not_run", False, None, [])
            assert started.bridge.asked == [] and stored is None  # the bridge is not asked when the harness did not answer
        elif fault == "bridge":  # pins ``skill_not_updated`` and, with the shared (1, 1) above, ``level_after == level_before``
            assert (answer["error"], answer["passed"], answer["score"]) == ("skill_not_updated", True, 1.0)
            assert started.bridge.asked == [(AGENT, NAME, 1.0, True)] and stored is not None and stored.passed  # the grade stands
        else:
            assert (answer["error"], answer["passed"], answer["score"], answer["take_ids"]) == ("not_graded", False, 0.0, [])
            assert started.bridge.asked == [(AGENT, NAME, 0.0, False)]  # asked once, with a result that is not a pass
            assert stored is not None and stored.inconclusive and SENTINEL in (stored.error or "")  # the harness keeps its own account...
            assert stored.details == {}  # ...and stores no details: the answer's lesson id (checked above) is the pre-check grade's
        assert len(errors) == 1 and LESSON in errors[0] and answer["error"] in errors[0] and SENTINEL not in errors[0]
    finally:
        await stop_parts(started)


async def test_chain_closed_grades_nothing_without_a_harness_a_bridge_or_a_gradable_lesson(
    parts: Parts, caplog: pytest.LogCaptureFixture
) -> None:
    perfect, counting = a_lesson(["ok", "ok", "ok"]), CountingBridge(skill_service=parts.skills, qualification_store=parts.store)
    await parts.chain().opened(perfect)
    before = await whole_profile(parts.skills)

    def raising() -> str:
        raise RuntimeError(SENTINEL)

    cases = [
        (parts.chain(harness=None), perfect),
        (parts.chain(bridge=None), perfect),
        (parts.chain(bridge=counting), a_lesson(["ok", "ok", "ok"], phrase_key="mary-had-a-little-lamb")),
        (parts.chain(bridge=counting), a_lesson(["ok", "ok", "ok"], timeline_id=EARLIER_TIMELINE)),
        (parts.chain(bridge=counting), a_lesson(["ok", "ok", "ok"], ended_by="restart")),
        (parts.chain(bridge=counting), a_lesson(["ok", "ok", "ok"], status="open")),
        (parts.chain(bridge=counting, timeline=lambda: None), perfect),
        (parts.chain(bridge=counting, timeline=lambda: "unknown"), perfect),
        (parts.chain(bridge=counting, timeline=raising), perfect),
        (parts.chain(bridge=counting), None),
        (parts.chain(bridge=counting), "not a record"),
        (parts.chain(bridge=counting), {"agent_id": ""}),
    ]
    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answers = [await chain.closed(record) for chain, record in cases]  # type: ignore[arg-type]

    assert answers == [None] * len(cases)
    assert counting.asked == [] and await parts.store.get_latest(AGENT, NAME) is None  # nothing graded, nothing written
    assert await whole_profile(parts.skills) == before
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR or SENTINEL in r.getMessage()]


@pytest.mark.parametrize("record", [None, "text", {}, {"agent_id": 7}, {"agent_id": ""}], ids=repr)
async def test_chain_opened_and_round_completed_never_raise_for_a_record_that_names_no_agent(
    parts: Parts, caplog: pytest.LogCaptureFixture, record: Any
) -> None:
    before = await whole_profile(parts.skills)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await parts.chain().opened(record)
        await parts.chain().round_completed(record)

    assert [r.levelno for r in caplog.records if r.name == SKILL_LOG] == [logging.WARNING, logging.WARNING]
    assert await whole_profile(parts.skills) == before and await parts.store.get_latest(AGENT, NAME) is None


@pytest.mark.parametrize("method", ["opened", "round_completed"])
async def test_chain_never_raises_for_a_record_whose_reads_raise_and_logs_it_without_reading_it_again(
    parts: Parts, caplog: pytest.LogCaptureFixture, method: str
) -> None:
    record, before = Unreadable(), await whole_profile(parts.skills)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await getattr(parts.chain(), method)(record)  # never raises

    assert answer is None
    [line] = [r for r in caplog.records if r.name == SKILL_LOG]
    assert line.levelno == logging.WARNING and "(no lesson id)" in line.getMessage() and SENTINEL not in line.getMessage()
    # Each identity field is read once, before anything is logged: a log line is worded from what was read, never from a second read.
    assert sorted(record.asked) == ["agent_id", "lesson_id"]
    assert await whole_profile(parts.skills) == before and await parts.store.get_latest(AGENT, NAME) is None


UNSNAPSHOTTABLE: dict[str, type[Exception]] = {  # the kind of record -> the exception its snapshot raises
    "none": TypeError,
    "text": TypeError,
    "a_list": TypeError,
    "a_mapping_that_is_not_a_dict": TypeError,
    "a_dict_whose_items_raises": RuntimeError,
    "a_value_that_is_not_json_a_set": TypeError,
    "a_value_that_is_not_json_an_object": TypeError,
    "a_circular_reference": ValueError,
    "a_figure_that_is_nan": ValueError,
    "a_figure_that_is_infinite": ValueError,
    "a_figure_that_is_minus_infinite": ValueError,
    "a_nested_mapping_that_is_not_a_dict_unreadable": TypeError,
    "a_nested_mapping_that_is_not_a_dict_readable": TypeError,
}
NOT_AN_OBJECT = {"none": None, "text": "not a record", "a_list": []}
NON_FINITE = {
    "a_figure_that_is_nan": float("nan"),
    "a_figure_that_is_infinite": float("inf"),
    "a_figure_that_is_minus_infinite": float("-inf"),
}


def a_record_that_cannot_be_snapshotted(kind: str) -> tuple[Any, list[Unreadable]]:
    """A lesson record of that kind, and the unreadable mappings in it, which a snapshot must refuse without asking them anything."""
    record, unreadable = a_lesson(["ok", "ok", "ok"]), []
    if kind in NOT_AN_OBJECT:
        return NOT_AN_OBJECT[kind], []
    if kind == "a_mapping_that_is_not_a_dict":
        whole = Unreadable()
        return whole, [whole]
    if kind == "a_dict_whose_items_raises":
        return ItemsFail(record), []
    if kind == "a_value_that_is_not_json_a_set":
        record["summary"] = {"unplayed": {1, 2}}
    elif kind == "a_value_that_is_not_json_an_object":
        record["summary"] = {"unplayed": object()}
    elif kind == "a_circular_reference":
        record["summary"] = record
    elif kind in NON_FINITE:
        record["rounds"][0]["attempt"]["measured"]["stats"]["median_abs_onset_ms"] = NON_FINITE[kind]
    elif kind == "a_nested_mapping_that_is_not_a_dict_unreadable":
        nested = Unreadable()
        record["rounds"][1]["attempt"] = nested
        unreadable.append(nested)
    elif kind == "a_nested_mapping_that_is_not_a_dict_readable":
        record["rounds"][1]["attempt"] = MappingProxyType(record["rounds"][1]["attempt"])
    else:
        raise AssertionError(kind)
    return record, unreadable


def _noting(touched: list[str], name: str, real: Any) -> Any:
    async def noted(*args: Any, **kwargs: Any) -> Any:
        touched.append(name)
        return await real(*args, **kwargs)

    return noted


def watch_parts(parts: Parts, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Notes, by name, each call made of the harness, the bridge and the skill service: the parts a refused close must not touch."""
    touched: list[str] = []
    for owner, name in (
        (parts.harness, "run_test"),
        (parts.bridge, "process_qualification"),
        (parts.skills, "get_profile"),
        (parts.skills, "acquire_skill"),
        (parts.skills, "record_exercise"),
    ):
        monkeypatch.setattr(owner, name, _noting(touched, name, getattr(owner, name)))
    return touched


@pytest.mark.parametrize("kind", list(UNSNAPSHOTTABLE))
async def test_chain_closed_drops_a_record_that_cannot_be_snapshotted_before_anything_runs(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    record, unreadable = a_record_that_cannot_be_snapshotted(kind)
    await parts.chain().opened(a_lesson(["ok", "ok", "ok"]))  # her record exists at FOLLOW: a refused close leaves it as it is
    before, touched = await whole_profile(parts.skills), watch_parts(parts, monkeypatch)
    caplog.clear()

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await parts.chain().closed(record) is None  # never raises

    [line] = [r for r in caplog.records if r.name == SKILL_LOG]  # the one line, of any level
    assert line.levelno == logging.WARNING and line.exc_info is not None and line.exc_info[0] is UNSNAPSHOTTABLE[kind]
    assert not [text for text in (LESSON, AGENT, "(no lesson id)", SENTINEL) if text in line.getMessage()]  # no lesson id, none of the record
    assert [key for held in unreadable for key in held.asked] == []  # a mapping that is not a dict is refused without a question
    assert touched == [] and await parts.store.get_latest(AGENT, NAME) is None  # no part was touched and nothing was stored...
    assert await whole_profile(parts.skills) == before and parts.bridge.get_advancement_history() == []  # ...or moved


@pytest.mark.parametrize("agent", [None, 7, ""], ids=repr)
async def test_chain_closed_for_a_record_that_names_no_agent_is_none_and_one_warning_that_names_the_lesson(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, agent: Any
) -> None:
    touched = watch_parts(parts, monkeypatch)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        assert await parts.chain().closed(a_lesson(["ok", "ok", "ok"], agent_id=agent)) is None

    [line] = [r for r in caplog.records if r.name == SKILL_LOG]
    assert line.levelno == logging.WARNING and LESSON in line.getMessage() and "no agent" in line.getMessage()
    assert touched == [] and await parts.store.get_latest(AGENT, NAME) is None  # nothing was graded


async def test_chain_closed_reads_the_record_once_so_its_answer_is_what_the_harness_stored(parts: Parts) -> None:
    chain, record = parts.chain(), TwoFaced(a_lesson(["ok", "ok", "ok"]))
    await chain.opened(a_lesson(["ok", "ok", "ok"]))  # an ordinary record: her record exists at FOLLOW

    answer = await chain.closed(record)

    assert record.reads == ["items"]  # one read, whole: the caller's object is asked nothing more after it
    stored = await parts.store.get_latest(AGENT, NAME)
    assert answer is not None and stored is not None
    assert answer["lesson_id"] == LESSON == stored.details["lesson_id"]  # the first read's id; the later face, LATER_LESSON, is never read
    assert (answer["take_ids"], answer["passed"], answer["score"]) == (stored.details["take_ids"], stored.passed, stored.score)
    [advancement] = parts.bridge.get_advancement_history()
    assert advancement.to_level == 2 and await level_of(parts.skills) == 2
    assert answer == {
        "name": NAME, "passed": True, "score": 1.0, "level_before": 1, "level_after": 2, "lesson_id": LESSON,
        "take_ids": ["take-1", "take-2", "take-3"], "timeline_id": TIMELINE, "at": ENDED_AT, "error": None,
    }


async def test_chain_closed_is_none_and_one_error_that_names_the_lesson_when_its_answer_cannot_be_built(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    started = await start_parts(tmp_path, harness_cls=UnreadableDetailsHarness)
    try:
        await started.registry.register_skill(VIOLIN_BY_EAR)
        started.harness.register_test(ViolinByEarQualification())
        started.bridge.register_mapping(NAME, SKILL)
        chain, record = started.chain(), a_lesson(["ok", "ok", "ok"])
        await chain.opened(record)
        with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
            assert await chain.closed(record) is None  # never raises

        [line] = [r for r in caplog.records if r.name == SKILL_LOG and r.levelno >= logging.WARNING]
        assert line.levelno == logging.ERROR and line.exc_info is not None and line.exc_info[0] is RuntimeError
        assert LESSON in line.getMessage() and SENTINEL not in line.getMessage()  # worded with the lesson id of the snapshot
        stored = await started.store.get_latest(AGENT, NAME)
        assert stored is not None and stored.passed and stored.details["lesson_id"] == LESSON  # the harness's own row stands
    finally:
        await stop_parts(started)


async def test_chain_a_failed_level_read_leaves_level_before_none_while_the_real_bridge_still_advances(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``closed`` reads her level once before the bridge runs (``level_before``), and the bridge reads her profile itself. A failure
    of the first is a WARNING and a null ``level_before``, never a fault of the update: the bridge advances her and ``error`` stays
    ``None``. The other half of the distinction, the bridge raising, is pinned by the ``bridge`` parameter of
    ``test_chain_degrades_with_a_fixed_code_when_a_part_raises`` (``error == "skill_not_updated"``, and ``level_after == level_before``
    through its shared ``(1, 1)`` assertion)."""
    chain, record = parts.chain(), a_lesson(["ok", "ok", "ok"])
    await chain.opened(record)  # her record exists, at FOLLOW, before the close
    real, asked = parts.skills.get_profile, []

    async def failing_once(agent_id: str) -> Any:
        asked.append(agent_id)
        if len(asked) == 1:  # the level read, which comes before the bridge; the bridge's own read and every later one succeed
            raise RuntimeError(SENTINEL)
        return await real(agent_id)

    monkeypatch.setattr(parts.skills, "get_profile", failing_once)

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        answer = await chain.closed(record)

    assert asked == [AGENT, AGENT]  # the level read, then the bridge's own: nothing else of a close reads her profile
    [advancement] = parts.bridge.get_advancement_history()
    assert advancement.to_level == 2
    assert answer == {
        "name": NAME, "passed": True, "score": 1.0, "level_before": None, "level_after": advancement.to_level, "lesson_id": LESSON,
        "take_ids": ["take-1", "take-2", "take-3"], "timeline_id": TIMELINE, "at": ENDED_AT, "error": None,
    }
    assert await level_of(parts.skills) == 2  # skills.db holds what the bridge wrote
    lines = [r for r in caplog.records if r.name == SKILL_LOG and r.levelno >= logging.WARNING]
    assert [r.levelno for r in lines] == [logging.WARNING] and LESSON in lines[0].getMessage() and SENTINEL not in lines[0].getMessage()


class Gate:
    """A part held mid-call: ``entered`` says it was reached, and ``release`` is never set, so only a cancellation ends the wait."""

    def __init__(self) -> None:
        self.entered, self.release = asyncio.Event(), asyncio.Event()

    def holding(self, real: Any) -> Any:
        async def held(*args: Any, **kwargs: Any) -> Any:
            self.entered.set()
            await self.release.wait()
            return await real(*args, **kwargs)

        return held


async def cancelled_while_held(gate: Gate, call: Coroutine[Any, Any, Any], timeout: float = 10) -> None:
    """Runs ``call`` as a task, cancels it once its part is held (``TimeoutError`` if that takes more than ``timeout`` seconds), and
    shows that it ended cancelled: neither an answer nor a fault. Whatever ends the helper first, the task is not left pending: one
    that is not done is cancelled and awaited on the way out."""
    task = asyncio.create_task(call)
    try:
        await asyncio.wait_for(gate.entered.wait(), timeout=timeout)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert task.cancelled()
    finally:
        task.cancel()  # a no-op for a task that is done
        await asyncio.gather(task, return_exceptions=True)  # awaited, so that it is finished and nothing of it outlives the helper


def _no_fault_logged(caplog: pytest.LogCaptureFixture) -> None:
    assert [r.getMessage() for r in caplog.records if r.name == SKILL_LOG and r.levelno >= logging.WARNING] == []  # a cancellation is no fault


async def test_a_cancelled_opened_passes_the_cancellation_acquires_nothing_and_logs_no_fault(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    gate = Gate()
    monkeypatch.setattr(parts.skills, "acquire_skill", gate.holding(parts.skills.acquire_skill))

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(gate, parts.chain().opened(a_lesson(["ok"])))

    assert await level_of(parts.skills) is None  # nothing was acquired
    _no_fault_logged(caplog)


async def test_a_cancelled_round_completed_passes_the_cancellation_and_records_no_exercise(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain, record = parts.chain(), a_lesson(["ok"])
    await chain.opened(record)
    gate = Gate()
    monkeypatch.setattr(parts.skills, "record_exercise", gate.holding(parts.skills.record_exercise))

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(gate, chain.round_completed(record))

    held = await skill_record(parts.skills)
    assert held is not None and held.exercise_count == 0
    _no_fault_logged(caplog)


async def test_a_cancelled_closed_in_the_harness_passes_the_cancellation_and_never_asks_the_bridge(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    counting = CountingBridge(skill_service=parts.skills, qualification_store=parts.store)
    chain, record = parts.chain(bridge=counting), a_lesson(["ok", "ok", "ok"])
    await chain.opened(record)
    gate = Gate()
    monkeypatch.setattr(parts.harness, "run_test", gate.holding(parts.harness.run_test))

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(gate, chain.closed(record))

    assert counting.asked == [] and await parts.store.get_latest(AGENT, NAME) is None and await level_of(parts.skills) == 1
    _no_fault_logged(caplog)


async def test_a_cancelled_closed_in_the_bridge_passes_the_cancellation_keeps_the_grade_and_moves_no_level(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    chain, record = parts.chain(), a_lesson(["ok", "ok", "ok"])
    await chain.opened(record)
    gate = Gate()
    monkeypatch.setattr(parts.bridge, "process_qualification", gate.holding(parts.bridge.process_qualification))

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG):
        await cancelled_while_held(gate, chain.closed(record))

    stored = await parts.store.get_latest(AGENT, NAME)
    assert stored is not None and stored.passed  # the harness had answered, and its row stands
    assert await level_of(parts.skills) == 1 and parts.bridge.get_advancement_history() == []  # the bridge never updated her
    _no_fault_logged(caplog)


async def test_a_cancellation_raised_by_the_read_of_the_record_passes_through_closed_and_nothing_runs(
    parts: Parts, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    await parts.chain().opened(a_lesson(["ok", "ok", "ok"]))
    before, touched = await whole_profile(parts.skills), watch_parts(parts, monkeypatch)
    caplog.clear()

    with caplog.at_level(logging.DEBUG, logger=SKILL_LOG), pytest.raises(asyncio.CancelledError):
        await parts.chain().closed(CancelsOnItems(a_lesson(["ok", "ok", "ok"])))

    assert touched == [] and await parts.store.get_latest(AGENT, NAME) is None and await whole_profile(parts.skills) == before
    _no_fault_logged(caplog)


async def test_cancelled_while_held_leaves_no_task_pending_when_its_part_is_never_reached() -> None:
    gate, before = Gate(), asyncio.all_tasks()

    async def never_reaches_its_part() -> None:
        await asyncio.Event().wait()

    with pytest.raises(TimeoutError):
        await cancelled_while_held(gate, never_reaches_its_part(), timeout=0.05)

    assert asyncio.all_tasks() - before == set()  # the helper's task has finished: no child of it is left pending


# --------------------------------------------------------------------------- #
# L6a2: the chain at the lesson's three points, in the real lesson service
# --------------------------------------------------------------------------- #
class Spy:
    """The real chain, noted: each hook call is kept as ``(name, a copy of the record it was handed)`` and named in ``order``, the list
    the world's writer and event bus note their own calls in. Every call is passed on to the chain."""

    def __init__(self, chain: ViolinSkillChain, order: list[str]) -> None:
        self.chain, self.order = chain, order
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.answers: list[Any] = []

    def names(self) -> list[str]:
        return [name for name, _ in self.calls]

    def note(self, name: str, record: Any) -> None:
        self.order.append(name)
        self.calls.append((name, copy.deepcopy(record)))

    async def opened(self, record: Any) -> None:
        self.note("opened", record)
        await self.chain.opened(record)

    async def round_completed(self, record: Any) -> None:
        self.note("round_completed", record)
        await self.chain.round_completed(record)

    async def closed(self, record: Any) -> Any:
        self.note("closed", record)
        answer = await self.chain.closed(record)
        self.answers.append(answer)
        return answer


class Spoiling(Spy):
    """A hook that changes what it is handed, once the chain has read it."""

    @staticmethod
    def spoil(record: dict[str, Any]) -> None:
        record["lesson_id"], record["status"], record["stray"] = "lesson-spoiled", "spoiled", True
        record["summary"]["rounds_completed"] = 99
        record["rounds"].clear()

    async def opened(self, record: Any) -> None:
        await super().opened(record)
        self.spoil(record)

    async def round_completed(self, record: Any) -> None:
        await super().round_completed(record)
        self.spoil(record)

    async def closed(self, record: Any) -> Any:
        answer = await super().closed(record)
        self.spoil(record)
        return answer


class Raising(Spy):
    """A hook that raises, before it does anything, at the one point it is told: ``opened``, ``round_completed`` or ``closed``."""

    def __init__(self, chain: ViolinSkillChain, order: list[str], at: str) -> None:
        super().__init__(chain, order)
        self.at = at

    async def opened(self, record: Any) -> None:
        if self.at != "opened":
            return await super().opened(record)
        self.note("opened", record)
        raise RuntimeError(SENTINEL)

    async def round_completed(self, record: Any) -> None:
        if self.at != "round_completed":
            return await super().round_completed(record)
        self.note("round_completed", record)
        raise RuntimeError(SENTINEL)

    async def closed(self, record: Any) -> Any:
        if self.at != "closed":
            return await super().closed(record)
        self.note("closed", record)
        raise RuntimeError(SENTINEL)


@dataclass
class Rig:
    world: World
    parts: Parts
    spy: Spy
    writes: list[dict[str, Any]]  # every lesson.json the real store was asked to write, as it was asked
    ended: Any = None  # what the Captain's End answered, in ``passed_lesson``


def rigged(world: World, parts: Parts, monkeypatch: pytest.MonkeyPatch, make: type[Spy] = Spy, **extra: Any) -> Rig:
    """The world's service rebuilt with the chain over the real parts (``parts``: the registrations the wiring makes), as the wiring
    gives it: the chain reads the world's own timeline. The store's writes and the skill service's exercises are noted in the world's
    ``order``, after the writer's entries and the bus's events."""
    spy = make(parts.chain(timeline=world.timeline), world.order, **extra)
    world.parts["skills"] = spy
    world.service = LessonService(**world.parts)
    writes: list[dict[str, Any]] = []
    real_write, real_exercise = world.store.write_lesson, parts.skills.record_exercise

    async def noted_write(lesson_id: str, data: dict[str, Any]) -> None:
        world.order.append("write")
        writes.append(copy.deepcopy(data))
        await real_write(lesson_id, data)

    async def noted_exercise(*args: Any, **kwargs: Any) -> Any:
        world.order.append("exercise")
        return await real_exercise(*args, **kwargs)

    monkeypatch.setattr(world.store, "write_lesson", noted_write)
    monkeypatch.setattr(parts.skills, "record_exercise", noted_exercise)
    return Rig(world, parts, spy, writes)


@pytest.fixture
def rigging(world: World, parts: Parts, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Rig]:
    """Builds the rig, with the spy class a test wants (the world, the parts and the monkeypatch are closed over)."""
    return partial(rigged, world, parts, monkeypatch)


@pytest.fixture
def rig(rigging: Callable[..., Rig]) -> Rig:
    return rigging()


MOVE = ["write", "publish", "emit:lesson_changed"]  # what a move of the lesson does before the hooks: its record, its entry, its event


def shaped(order: list[str]) -> list[str]:
    """The world's and the rig's notes with the entry's path left out."""
    return ["publish" if item.startswith("publish:") else item for item in order]


async def heard_beat(world: World) -> None:
    """His phrase, or his correction, is heard: a real listen over S1's ``slurred`` track."""
    ticket = await _ticket(world.service)
    await _completed(world.service, ticket, _heard(ticket, "slurred"))


async def play(world: World, second: str = "B4", *, complete: bool = True) -> SimpleNamespace:
    """Her play: A4 then ``second`` (B4 is what he played, any other is a wrong second note), begun and, unless told not to, completed
    by the real service with S0's real take and the host's report."""
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", second)
    outcome = _hosted(ticket)
    if complete:
        await _finish(world.service, ticket, made, outcome)
    return SimpleNamespace(ticket=ticket, made=made, outcome=outcome)


async def played_round(world: World, spec: str = "ok") -> None:
    """One whole round: his phrase is heard, she plays her attempt (``ok``: every note right, ``bad``: her second note a semitone
    high), his correction is heard and she plays her retry, every note right. The retry completes the round."""
    await heard_beat(world)
    await play(world, "B4" if spec == "ok" else "C5")
    await heard_beat(world)
    await play(world, "B4")


async def lesson_with_rounds(world: World, *specs: str, **start: Any) -> str:
    """A lesson on Twinkle phrase 1 started with no retention check, then one whole round for each of ``specs``. Its id."""
    lesson_id = (await _start(world, retention_check=False, **start))["lesson_id"]
    for spec in specs:
        await played_round(world, spec)
    return lesson_id


async def passed_lesson(rig: Rig) -> str:
    """Three right attempts in three rounds, then the Captain's End: the id of the lesson, closed."""
    lesson_id = await lesson_with_rounds(rig.world, "ok", "ok", "ok")
    ended = await rig.world.service.end(lesson_id)
    assert isinstance(ended, dict) and ended["status"] == "closed"  # premise: the End closed it
    rig.ended = ended
    return lesson_id


def attempt_figures(record: dict[str, Any]) -> list[tuple[Any, ...]]:
    """``(note_errors, median_abs_onset_ms, max_abs_onset_ms)`` of each round's by-ear attempt, as ``lesson.json`` holds them."""
    keys = ("note_errors", "median_abs_onset_ms", "max_abs_onset_ms")
    return [tuple(item["attempt"]["measured"]["stats"][key] for key in keys) for item in record["rounds"] if "attempt" in item]


def attempt_takes(record: dict[str, Any]) -> list[str]:
    return [item["attempt"]["take_id"] for item in record["rounds"] if "attempt" in item]


async def exercise_count(skills: AgentSkillService, agent: str = WORLD_AGENT) -> int | None:
    held = await skill_record(skills, agent)
    return None if held is None else held.exercise_count


def the_lessons_errors(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == LESSON_LOG and r.levelno >= logging.ERROR]


async def test_first_lesson_acquires_by_mentoring_once(rig: Rig) -> None:
    world, skills = rig.world, rig.parts.skills
    assert await skill_record(skills, WORLD_AGENT) is None  # premise: she holds nothing before her first lesson

    first = (await _start(world, retention_check=False))["lesson_id"]

    held = await skill_record(skills, WORLD_AGENT)
    assert held is not None and (held.proficiency, held.acquisition_source, held.exercise_count) == (ProficiencyLevel.FOLLOW, "mentoring", 0)
    assert rig.spy.names() == ["opened"]
    given = await whole_profile(skills, WORLD_AGENT)
    await heard_beat(world)  # a later move of the same lesson opens nothing
    assert rig.spy.names() == ["opened"] and await whole_profile(skills, WORLD_AGENT) == given

    await world.service.end(first)  # no attempt, so nothing is graded
    await skills.update_proficiency(
        agent_id=WORLD_AGENT, skill_id=SKILL, new_level=ProficiencyLevel.ASSIST, source="qualification", notes="an earlier pass"
    )
    assert await skills.record_exercise(WORLD_AGENT, SKILL) is not None
    advanced = await whole_profile(skills, WORLD_AGENT)
    assert advanced != given  # premise: acquiring her again would reset a level and its exercises

    second = (await _start(world, retention_check=False))["lesson_id"]  # the next lesson's start

    assert second != first and rig.spy.names() == ["opened", "closed", "opened"]  # the hook ran, and the adapter kept what she holds
    assert await whole_profile(skills, WORLD_AGENT) == advanced
    held = await skill_record(skills, WORLD_AGENT)
    assert held is not None and (held.proficiency, held.exercise_count) == (ProficiencyLevel.ASSIST, 1)


async def test_round_records_exercise(rig: Rig) -> None:
    world, skills = rig.world, rig.parts.skills
    await _start(world, retention_check=False)
    assert await exercise_count(skills) == 0  # premise: she holds the skill, with no exercise

    await heard_beat(world)  # his phrase
    assert await exercise_count(skills) == 0
    await play(world)  # her attempt
    assert await exercise_count(skills) == 0
    await heard_beat(world)  # his correction
    assert await exercise_count(skills) == 0 and rig.spy.names() == ["opened"]

    await play(world)  # her retry completes the round: exactly one exercise
    assert await exercise_count(skills) == 1 and rig.spy.names() == ["opened", "round_completed"]
    assert rig.spy.calls[-1][1]["summary"]["rounds_completed"] == 1  # the record the hook was handed is the one written

    await heard_beat(world)  # round 2's phrase
    assert await exercise_count(skills) == 1 and rig.spy.names() == ["opened", "round_completed"]
    moved = await world.service.next_round((await world.service.snapshot())["lesson_id"])  # the Captain closes round 2 early: not completed
    assert isinstance(moved, dict) and moved["round"] == 3
    assert await exercise_count(skills) == 1 and rig.spy.names() == ["opened", "round_completed"]


async def test_lesson_close_advances_through_the_bridge(rig: Rig) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    open_record = _read_lesson(world, lesson_id)
    figures = attempt_figures(open_record)
    assert len(figures) == 3 and all(errors == 0 and median <= 60 and most <= 120 for errors, median, most in figures)  # premise: right attempts
    assert (open_record["status"], await level_of(parts.skills, WORLD_AGENT), await exercise_count(parts.skills)) == ("open", 1, 3)

    ended = await world.service.end(lesson_id)

    assert isinstance(ended, dict) and (ended["status"], ended["ended_by"]) == ("closed", "captain")
    held = await skill_record(parts.skills, WORLD_AGENT)  # skills.db: one level, through the real bridge
    assert held is not None and held.proficiency is ProficiencyLevel.ASSIST
    assert held.assessment_history[-1]["source"] == "qualification" and NAME in held.assessment_history[-1]["notes"]
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    [row] = await parts.store.get_history(WORLD_AGENT, NAME)  # the harness's store, qualification_results.db: one row
    assert (parts.path / "qualification_results.db").is_file()
    assert (row.passed, row.score, row.tier, row.inconclusive, row.error) == (True, 1.0, 2, False, None)
    assert (row.details["lesson_id"], row.details["take_ids"]) == (lesson_id, attempt_takes(open_record))
    closed = _read_lesson(world, lesson_id)  # lesson.json
    assert closed["status"] == "closed" and closed["summary"]["qualification"]["level_after"] == held.proficiency.value
    assert rig.spy.names() == ["opened", "round_completed", "round_completed", "round_completed", "closed"]  # the close ran its hook once


async def test_pass_writes_lineage_summary(rig: Rig) -> None:
    world = rig.world
    lesson_id = await passed_lesson(rig)

    record = _read_lesson(world, lesson_id)
    assert record["ended_at"] == _iso(world.clock.now)  # premise: the End's time
    qualification = record["summary"]["qualification"]
    assert qualification == {
        "name": NAME, "passed": True, "score": 1.0, "level_before": 1, "level_after": 2, "lesson_id": lesson_id,
        "take_ids": attempt_takes(record)[:3], "timeline_id": WORLD_TIMELINE, "at": record["ended_at"], "error": None,
    }
    assert set(qualification) == ANSWER_KEYS and qualification["at"] == record["ended_at"]
    assert set(record["summary"]) == {"rounds_completed", "first_attempt", "best_retry", "qualification"}  # the one key it gained
    assert len(set(qualification["take_ids"])) == 3 and all(isinstance(take, str) and take for take in qualification["take_ids"])
    assert rig.spy.answers == [qualification]  # what the hook answered is what was written
    written = rig.writes[-2]  # the close as the service wrote it, before the qualification
    assert rig.ended == {
        **lesson_module.lesson_changed_payload(written), "phrase_label": written["phrase_label"], "started_at": written["started_at"],
        "last_measured": lesson_module.lesson_beats.last_measured(written),
    }  # the End answers the closed snapshot as it always did: the summary is not in it
    entry = parse_lesson(world.records.published[-1]["content"])  # the Ship's Records entry carries the same JSON
    assert entry == record and entry["summary"]["qualification"] == qualification


async def test_a_failed_qualification_writes_its_summary_and_advances_nothing(rig: Rig) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "bad", "ok")  # the longest run of right attempts is one
    before = await whole_profile(parts.skills, WORLD_AGENT)

    await world.service.end(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert attempt_figures(record)[1][0] == 1  # premise: round 2's attempt has a wrong note
    assert record["summary"]["qualification"] == {
        "name": NAME, "passed": False, "score": 1 / 3, "level_before": 1, "level_after": 1, "lesson_id": lesson_id,
        "take_ids": attempt_takes(record)[:1], "timeline_id": WORLD_TIMELINE, "at": record["ended_at"], "error": None,
    }
    assert parse_lesson(world.records.published[-1]["content"]) == record  # the entry says so too
    assert await level_of(parts.skills, WORLD_AGENT) == 1 and parts.bridge.get_advancement_history() == []
    assert await whole_profile(parts.skills, WORLD_AGENT) == before  # the close moved nothing of hers, her exercises included
    row = await parts.store.get_latest(WORLD_AGENT, NAME)
    assert row is not None and (row.passed, row.score, row.inconclusive, row.error) == (False, 1 / 3, False, None)


@pytest.mark.parametrize("case", ["another_phrase", "null_timeline", "another_timeline", "no_attempt"])
async def test_a_lesson_on_another_phrase_writes_no_qualification(rig: Rig, case: str) -> None:
    """Each case is the passing lesson of ``test_lesson_close_advances_through_the_bridge`` with the one thing the grader refuses: the
    phrase, a vessel with no instance id (a lesson of no crew), a vessel that is another crew's by the close, or no attempt at all."""
    world, parts = rig.world, rig.parts
    if case == "null_timeline":
        world.timeline.value = None
    start = {"phrase_label": "Mary had a little lamb"} if case == "another_phrase" else {}
    lesson_id = await lesson_with_rounds(world, *(() if case == "no_attempt" else ("ok", "ok", "ok")), **start)
    if case == "another_timeline":
        world.timeline.value = WORLD_EARLIER
    open_record = _read_lesson(world, lesson_id)
    assert open_record["timeline_id"] == (None if case == "null_timeline" else WORLD_TIMELINE)  # premise: what the lesson was started as
    assert len(attempt_figures(open_record)) == (0 if case == "no_attempt" else 3)  # premise: three right attempts, or none
    before, writes = await whole_profile(parts.skills, WORLD_AGENT), len(rig.writes)

    ended = await world.service.end(lesson_id)

    assert isinstance(ended, dict) and ended["status"] == "closed"
    closed = _read_lesson(world, lesson_id)
    assert closed["status"] == "closed" and "qualification" not in closed["summary"]
    assert len(rig.writes) == writes + 1  # the close alone: nothing is written for a qualification that does not exist
    assert rig.spy.names()[-1] == "closed" and rig.spy.answers == [None]  # the hook ran, and answered nothing
    assert await whole_profile(parts.skills, WORLD_AGENT) == before and parts.bridge.get_advancement_history() == []
    assert await parts.store.get_latest(WORLD_AGENT, NAME) is None  # nothing was graded


async def test_a_close_that_is_not_written_runs_no_chain(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    names, written = rig.spy.names(), world.store.write_lesson
    before = await whole_profile(parts.skills, WORLD_AGENT)

    async def refusing(lesson: str, data: dict[str, Any]) -> None:
        raise OSError(SENTINEL)

    monkeypatch.setattr(world.store, "write_lesson", refusing)
    refused = await world.service.end(lesson_id)

    assert isinstance(refused, LessonRefusal) and refused.code == "lesson_not_saved"
    assert rig.spy.names() == names  # the close was not written, so no hook ran for it
    assert await whole_profile(parts.skills, WORLD_AGENT) == before and parts.bridge.get_advancement_history() == []
    assert await parts.store.get_latest(WORLD_AGENT, NAME) is None
    assert world.service._beats.live is not None and _read_lesson(world, lesson_id)["status"] == "open"  # the lesson is as it was

    monkeypatch.setattr(world.store, "write_lesson", written)  # the store works again: the next End is the lesson's one close
    ended = await world.service.end(lesson_id)

    assert isinstance(ended, dict) and ended["status"] == "closed"
    assert rig.spy.names() == [*names, "closed"] and await level_of(parts.skills, WORLD_AGENT) == 2
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]


async def test_the_chain_runs_after_the_close_is_written_and_announced(rig: Rig) -> None:
    world = rig.world
    await passed_lesson(rig)

    shape = shaped(world.order)
    assert "emit:lesson_changed" in shape  # premise: the bus's notes are in the list
    points = ("opened", "round_completed", "closed")
    assert [item for item in shape if item in points] == ["opened", "round_completed", "round_completed", "round_completed", "closed"]
    for index, item in enumerate(shape):
        if item in points:
            assert shape[index - 3 : index] == MOVE, (index, item)  # each hook comes straight after its move's record, entry and event
        if item == "round_completed":
            assert shape[index + 1] == "exercise"
    assert shape[shape.index("closed") + 1 :] == ["write", "publish"]  # the rewrite of the record is last, and no event follows it
    assert len(world.events.of(EventType.LESSON_CHANGED)) == shape.count("write") - 1  # one event for each move, none for the rewrite
    assert len(world.records.published) == shape.count("write")
    closed, rewritten = (parse_lesson(entry["content"]) for entry in world.records.published[-2:])
    assert "qualification" not in closed["summary"] and rewritten["summary"]["qualification"]["passed"] is True
    assert {key: value for key, value in rewritten.items() if key != "summary"} == {key: value for key, value in closed.items() if key != "summary"}


@pytest.mark.parametrize("held", ["captain_end", "expired"])
async def test_a_held_back_close_exercises_then_qualifies_once(rig: Rig, held: str) -> None:
    world, parts = rig.world, rig.parts
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await lesson_with_rounds(world, "ok", "ok")  # rounds 1 and 2, whole
    await heard_beat(world)
    await play(world)
    await heard_beat(world)  # round 3: his phrase, her attempt and his correction
    world.clock.now = _at(9)
    retry = await play(world, complete=False)  # her retry is out
    await _hold_close(world, lesson_id, held)  # the Captain's End, or the maximum minutes, is held back until it completes (A88)
    names = rig.spy.names()
    assert names == ["opened", "round_completed", "round_completed"] and await exercise_count(parts.skills) == 2  # premise: round 3 is open
    assert await level_of(parts.skills, WORLD_AGENT) == 1
    world.clock.now = _at(12)
    writes = len(rig.writes)

    await _finish(world.service, retry.ticket, retry.made, retry.outcome)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "captain" if held == "captain_end" else "expired", _iso(_at(12)))
    assert record["summary"]["rounds_completed"] == 3 and record["summary"]["qualification"]["at"] == record["ended_at"]
    assert rig.spy.names() == [*names, "round_completed", "closed"]  # one move: its round's exercise first, then the close's one qualification
    assert shaped(world.order)[-8:] == [*MOVE, "round_completed", "exercise", "closed", "write", "publish"]
    assert len(rig.writes) == writes + 2 and await exercise_count(parts.skills) == 3  # the move's record and the one rewrite
    assert await level_of(parts.skills, WORLD_AGENT) == 2 and [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]


async def test_a_failed_exercise_does_not_keep_the_close_it_comes_with_from_qualifying(
    rigging: Callable[..., Rig], caplog: pytest.LogCaptureFixture
) -> None:
    """The held-back close of ``test_a_held_back_close_exercises_then_qualifies_once``, with every round's hook raising before it
    reaches the chain: the move that completes round 3 and closes the lesson fails its exercise hook, and the close is still graded."""
    rig = rigging(Raising, at="round_completed")
    world, parts = rig.world, rig.parts
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await lesson_with_rounds(world, "ok", "ok")  # rounds 1 and 2, whole
    await heard_beat(world)
    await play(world)
    await heard_beat(world)  # round 3: his phrase, her attempt and his correction
    world.clock.now = _at(9)
    retry = await play(world, complete=False)  # her retry is out
    await _hold_close(world, lesson_id, "captain_end")  # the Captain's End is held back until it completes (A88)
    names = rig.spy.names()
    assert names == ["opened", "round_completed", "round_completed"]  # premise: the hooks of rounds 1 and 2 were reached, and raised
    assert _read_lesson(world, lesson_id)["status"] == "open" and world.service._beats.live.closing == "captain_end"  # premise: End held
    world.clock.now = _at(12)
    caplog.clear()  # the ERRORs of rounds 1 and 2 are not this move's

    with caplog.at_level(logging.DEBUG, logger=LESSON_LOG):
        await _finish(world.service, retry.ticket, retry.made, retry.outcome)

    errors = the_lessons_errors(caplog)
    assert len(errors) == 1 and lesson_id in errors[0].getMessage() and "round_completed" in errors[0].getMessage()  # one ERROR, naming both
    assert SENTINEL not in errors[0].getMessage() and errors[0].exc_info is not None and errors[0].exc_info[0] is RuntimeError
    assert rig.spy.names() == [*names, "round_completed", "closed"]  # the failed hook did not keep the close's from running
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["summary"]["rounds_completed"]) == ("closed", 3)
    qualification = record["summary"]["qualification"]
    assert qualification["passed"] is True and qualification["level_after"] == 2
    assert await level_of(parts.skills, WORLD_AGENT) == 2 and [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    assert len(await parts.store.get_history(WORLD_AGENT, NAME)) == 1 and await exercise_count(parts.skills) == 0  # one grade, no exercise
    assert world.service._beats.live is None and not world.service._lock.locked()


async def test_an_expiry_close_qualifies(rig: Rig) -> None:
    world, parts = rig.world, rig.parts
    world.config.idle_minutes, world.config.max_minutes = 20, 90
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    world.clock.now = _at(25)  # the idle minutes ran out at minute 20

    assert await world.service.snapshot() is None  # the lazy expiry closes the lesson

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))
    assert record["summary"]["qualification"] == {
        "name": NAME, "passed": True, "score": 1.0, "level_before": 1, "level_after": 2, "lesson_id": lesson_id,
        "take_ids": attempt_takes(record)[:3], "timeline_id": WORLD_TIMELINE, "at": record["ended_at"], "error": None,
    }
    assert rig.spy.names().count("closed") == 1 and await level_of(parts.skills, WORLD_AGENT) == 2
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]


async def test_a_cancelled_end_still_qualifies_once(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    gate = Gate()
    monkeypatch.setattr(parts.bridge, "process_qualification", gate.holding(parts.bridge.process_qualification))
    caller = asyncio.create_task(world.service.end(lesson_id))
    try:
        await asyncio.wait_for(gate.entered.wait(), 10)  # the close is written, and the chain is in the bridge
        assert caller.cancel() is True  # the Captain's call is cancelled while the hook is held
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await caller
    finally:
        gate.release.set()
        caller.cancel()
        await asyncio.gather(caller, return_exceptions=True)  # a premise that failed leaves nothing pending

    assert await level_of(parts.skills, WORLD_AGENT) == 2 and [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    record = _read_lesson(world, lesson_id)  # what the stopped components hold: the level once, and the summary written
    assert record["status"] == "closed" and record["summary"]["qualification"]["level_after"] == 2
    assert rig.spy.names().count("closed") == 1 and world.service._beats.live is None and not world.service._lock.locked()


@pytest.mark.parametrize("where", ["in_the_hook", "in_the_rewrite"])
async def test_a_cancelled_commit_task_is_never_retried(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, where: str
) -> None:
    """The one exception to the chain's run (contract A140 (d)): the task that runs the move's write, its hooks and its rewrite (it
    is the End's own, and no caller's cancellation reaches it) is itself cancelled. It stops at the await it is in, and nothing runs
    again for the move: the hook is not retried, the level moves once, and the record is whole."""
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    cancelled: list[asyncio.Task[Any]] = []
    never = asyncio.Event()

    async def cancel_this_task() -> None:
        task = asyncio.current_task()
        assert task is not None
        cancelled.append(task)
        task.cancel()
        await never.wait()  # the cancellation arrives here

    if where == "in_the_hook":
        real = parts.bridge.process_qualification

        async def advanced_then_cancelled(*args: Any, **kwargs: Any) -> Any:
            answer = await real(*args, **kwargs)
            await cancel_this_task()
            return answer

        monkeypatch.setattr(parts.bridge, "process_qualification", advanced_then_cancelled)
    else:
        real_write, closed_writes = world.store.write_lesson, []

        async def written_then_cancelled(lesson: str, data: dict[str, Any]) -> None:
            await real_write(lesson, data)
            if data.get("status") == "closed":
                closed_writes.append(lesson)
                if len(closed_writes) == 2:  # the second write of the closed lesson is the qualification's
                    await cancel_this_task()

        monkeypatch.setattr(world.store, "write_lesson", written_then_cancelled)

    caller = asyncio.current_task()
    with caplog.at_level(logging.DEBUG, logger=LESSON_LOG), pytest.raises(asyncio.CancelledError):
        await world.service.end(lesson_id)  # the cancellation reaches the caller

    [task] = cancelled  # premise: it was the commit's own task that was cancelled, and not the End's caller
    assert task is not caller and task.cancelled()
    errors = [r.getMessage() for r in the_lessons_errors(caplog)]
    assert len(errors) == 1 and "was cancelled before it finished" in errors[0]  # the service said so, and no hook failed for it
    assert rig.spy.names().count("closed") == 1 and await level_of(parts.skills, WORLD_AGENT) == 2  # once: never twice
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    record = _read_lesson(world, lesson_id)  # whole: it parses and says what the service wrote
    assert (record["lesson_id"], record["status"], record["ended_by"]) == (lesson_id, "closed", "captain")
    assert world.service._beats.live is None and not world.service._lock.locked()

    assert await world.service.snapshot() is None  # nothing retries it, whatever is asked of the service later
    again = await world.service.end(lesson_id)
    assert isinstance(again, LessonRefusal) and again.code == "lesson_not_found"
    assert rig.spy.names().count("closed") == 1 and await level_of(parts.skills, WORLD_AGENT) == 2
    assert [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]
    assert len(await parts.store.get_history(WORLD_AGENT, NAME)) == 1  # the harness ran once


async def test_a_restart_close_is_never_qualified(rig: Rig) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")  # three right attempts, and the lesson is still open
    names, before = rig.spy.names(), await whole_profile(parts.skills, WORLD_AGENT)
    path = world.root / lesson_id / "lesson.json"
    held_open = path.read_bytes()

    shutdown_module._close_lessons(SimpleNamespace(lesson_recordings=FilesystemRecordingStore(world.root)))  # the stop: no close at all

    assert path.read_bytes() == held_open and _read_lesson(world, lesson_id)["status"] == "open" and rig.spy.names() == names
    restarted = LessonService(**world.parts)  # the next boot: a new service over the same directories, given the chain as well
    assert restarted._beats._skills is rig.spy  # premise: a hook it called would be noted

    findings = await restarted.reconcile()

    assert findings.restarted == (lesson_id,)
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"]) == ("closed", "restart") and "qualification" not in record["summary"]
    assert rig.spy.names() == names  # no hook ran for the restart's close
    assert await whole_profile(parts.skills, WORLD_AGENT) == before and parts.bridge.get_advancement_history() == []
    assert await parts.store.get_latest(WORLD_AGENT, NAME) is None


@pytest.mark.parametrize("at", ["opened", "round_completed", "closed"])
async def test_a_raising_hook_never_undoes_the_move(rigging: Callable[..., Rig], caplog: pytest.LogCaptureFixture, at: str) -> None:
    rig = rigging(Raising, at=at)
    world, parts = rig.world, rig.parts
    with caplog.at_level(logging.DEBUG, logger=LESSON_LOG):
        if at == "closed":
            lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
            answer = await world.service.end(lesson_id)
        else:
            lesson_id = (await _start(world, retention_check=False))["lesson_id"]
            answer = None
            if at == "round_completed":
                await played_round(world)
    errors = the_lessons_errors(caplog)

    assert len(errors) == 1 and lesson_id in errors[0].getMessage() and SENTINEL not in errors[0].getMessage()  # one ERROR, naming the lesson
    assert at in errors[0].getMessage()  # and the hook
    assert errors[0].exc_info is not None and errors[0].exc_info[0] is RuntimeError
    assert rig.spy.names().count(at) == 1  # premise: the hook was reached, once
    record = _read_lesson(world, lesson_id)
    assert record == rig.writes[-1]  # the move was written, and nothing came after it
    live = world.service._beats.live
    if at == "closed":
        assert isinstance(answer, dict) and answer["status"] == "closed" and record["status"] == "closed" and live is None
        assert "qualification" not in record["summary"] and await level_of(parts.skills, WORLD_AGENT) == 1  # nothing was graded
    else:
        assert live is not None and live.lesson_id == lesson_id and live.record == record  # the lesson is open, held as it was written
    if at == "round_completed":
        assert record["summary"]["rounds_completed"] == 1 and "retry" in record["rounds"][0]  # the retry's beat is stored
        assert await exercise_count(parts.skills) == 0  # the exercise the hook would have recorded
    if at == "opened":
        assert await skill_record(parts.skills, WORLD_AGENT) is None and record["status"] == "open"


async def test_a_rewrite_that_cannot_be_written_is_one_error_and_the_move_stands(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    world, parts = rig.world, rig.parts
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    real_write, closed_writes = world.store.write_lesson, []

    async def second_closed_write_fails(lesson: str, data: dict[str, Any]) -> None:
        if data.get("status") == "closed":
            closed_writes.append(lesson)
            if len(closed_writes) == 2:
                raise OSError(SENTINEL)
        await real_write(lesson, data)

    monkeypatch.setattr(world.store, "write_lesson", second_closed_write_fails)

    with caplog.at_level(logging.DEBUG, logger=LESSON_LOG):
        ended = await world.service.end(lesson_id)

    assert closed_writes == [lesson_id, lesson_id]  # premise: the write that failed was the second of the closed lesson
    assert isinstance(ended, dict) and ended["status"] == "closed"
    [line] = the_lessons_errors(caplog)
    assert lesson_id in line.getMessage() and line.exc_info is not None and line.exc_info[0] is OSError
    record = _read_lesson(world, lesson_id)
    assert record["status"] == "closed" and "qualification" not in record["summary"]  # the close stands as it was written
    assert parse_lesson(world.records.published[-1]["content"]) == record  # and so does its entry
    assert await level_of(parts.skills, WORLD_AGENT) == 2 and rig.spy.names().count("closed") == 1  # her level moved, once


async def test_a_hook_that_changes_its_argument_changes_nothing(rigging: Callable[..., Rig]) -> None:
    rig = rigging(Spoiling)
    world, parts = rig.world, rig.parts
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    live = world.service._beats.live
    assert live is not None and live.record == _read_lesson(world, lesson_id)  # ``opened`` spoiled its own copy, and nothing else
    await played_round(world)
    live = world.service._beats.live
    assert live is not None and live.record == _read_lesson(world, lesson_id)  # so did the round's hook
    await played_round(world)
    await heard_beat(world)
    await play(world)
    await heard_beat(world)  # round 3: his phrase, her attempt and his correction
    world.clock.now = _at(9)
    retry = await play(world, complete=False)
    await _hold_close(world, lesson_id, "captain_end")
    world.clock.now = _at(12)

    await _finish(world.service, retry.ticket, retry.made, retry.outcome)  # one move: the round's hook, which spoils, then the close's

    written, rewritten = rig.writes[-2:]  # the move's own record, then the same record with the qualification
    assert [name for name, _ in rig.spy.calls[-2:]] == ["round_completed", "closed"]
    assert all(record == written for _, record in rig.spy.calls[-2:])  # each hook was handed the record as written, whatever the first did
    qualification = rig.spy.answers[-1]
    assert qualification is not None and qualification["passed"] is True  # the close was graded on a whole record
    assert rewritten == {**written, "summary": {**written["summary"], "qualification": qualification}}  # the summary gained one key
    assert _read_lesson(world, lesson_id) == rewritten and "stray" not in rewritten
    assert (rewritten["lesson_id"], rewritten["status"]) == (lesson_id, "closed") and len(rewritten["rounds"]) == 4
    assert await level_of(parts.skills, WORLD_AGENT) == 2


def ref_statuses(node: Any) -> list[str]:
    """The ``status`` of every recording ref a lesson record holds."""
    if isinstance(node, dict):
        if isinstance(node.get("recording_id"), str) and "status" in node:
            return [node["status"]]
        return [status for value in node.values() for status in ref_statuses(value)]
    if isinstance(node, list):
        return [status for item in node for status in ref_statuses(item)]
    return []


async def test_a_removal_after_the_close_keeps_the_qualification(rig: Rig) -> None:
    world = rig.world
    lesson_id = await passed_lesson(rig)
    ids = [meta.recording_id for meta in await world.store.list_recordings(lesson_id=lesson_id)]
    closed = _read_lesson(world, lesson_id)
    assert len(ids) == 12 and ref_statuses(closed) == ["kept"] * 12  # premise: four recordings in each of three rounds, all kept

    removed = await world.service.remove_recordings(ids)

    assert set(removed.values()) == {"removed"}
    record = _read_lesson(world, lesson_id)
    assert record["summary"]["qualification"] == closed["summary"]["qualification"]  # the removal's rewrite read the record that had it
    assert ref_statuses(record) == ["removed"] * 12 and parse_lesson(world.records.published[-1]["content"]) == record


class WatchedLock(asyncio.Lock):
    """The service's lock, which says once something waits for it while it is held."""

    def __init__(self) -> None:
        super().__init__()
        self.contended = asyncio.Event()

    async def acquire(self) -> bool:
        if self.locked():
            self.contended.set()
        return await super().acquire()


async def test_a_removal_cannot_slip_between_the_close_and_its_qualification(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    world, parts = rig.world, rig.parts
    service, lock = world.service, WatchedLock()
    service._lock = service._history._lock = service._beats._lock = lock  # the one lock the three share
    lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
    ids = [meta.recording_id for meta in await world.store.list_recordings(lesson_id=lesson_id)]
    gate = Gate()
    monkeypatch.setattr(parts.bridge, "process_qualification", gate.holding(parts.bridge.process_qualification))
    ending, removing = asyncio.create_task(service.end(lesson_id)), None
    try:
        await asyncio.wait_for(gate.entered.wait(), 10)  # the close is written, and the chain is in the bridge
        assert lock.locked() and not lock.contended.is_set()  # premise: the hook holds the lock, and nothing waits for it yet
        closed = _read_lesson(world, lesson_id)
        assert closed["status"] == "closed" and "qualification" not in closed["summary"]
        removing = asyncio.create_task(service.remove_recordings(ids))
        await asyncio.wait_for(lock.contended.wait(), 10)  # the removal has tombstoned the recordings, and its marking waits for the lock
        assert _read_lesson(world, lesson_id) == closed  # it has marked nothing
        gate.release.set()
        assert (await ending)["status"] == "closed"
        assert set((await removing).values()) == {"removed"}
    finally:
        gate.release.set()
        tasks = [task for task in (ending, removing) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)  # a premise that failed leaves nothing pending

    record = _read_lesson(world, lesson_id)
    assert record["summary"]["qualification"]["level_after"] == 2  # the qualification, and every mark of the removal, in one record
    assert ref_statuses(record) == ["removed"] * 12


async def test_without_skills_the_service_writes_exactly_what_it_wrote(rig: Rig, caplog: pytest.LogCaptureFixture) -> None:
    world, parts = rig.world, rig.parts
    chained_id = await passed_lesson(rig)
    chained, writes, entries = _read_lesson(world, chained_id), len(rig.writes), len(world.records.published)
    names, exercised = rig.spy.names(), await exercise_count(parts.skills)
    rig.writes.clear()
    plain = LessonService(**{**world.parts, "skills": None})
    world.service = plain
    assert plain._beats._skills is None  # premise
    caplog.clear()  # the chained lesson's lines are not the plain service's

    with caplog.at_level(logging.DEBUG, logger=LESSON_LOG):
        lesson_id = await lesson_with_rounds(world, "ok", "ok", "ok")
        ended = await plain.end(lesson_id)

    assert [r.getMessage() for r in caplog.records if r.name == LESSON_LOG and r.levelno >= logging.WARNING] == []  # it says nothing of skills
    assert isinstance(ended, dict) and ended["status"] == "closed"
    record = _read_lesson(world, lesson_id)
    assert len(rig.writes) == writes - 1  # the same moves, and none for a qualification
    assert len(world.records.published) == entries + writes - 1
    assert set(record) == set(chained) and set(record["summary"]) == set(chained["summary"]) - {"qualification"}
    assert record == rig.writes[-1]  # the close is the last write
    assert rig.spy.names() == names and await exercise_count(parts.skills) == exercised  # no hook, so nothing of hers moved either
    assert await level_of(parts.skills, WORLD_AGENT) == 2 and [advance.to_level for advance in parts.bridge.get_advancement_history()] == [2]


# --------------------------------------------------------------------------- #
# The wiring and the whole vessel
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("how", ["all_parts", "service_only", "no_service"])
async def test_wiring_gives_the_service_its_chain_only_with_the_skill_service(tmp_path: Path, wired: Any, how: str) -> None:
    (tmp_path / "skills").mkdir()
    made = await start_parts(tmp_path / "skills")
    try:
        held = {
            "skill_registry": made.registry, "skill_service": made.skills, "qualification_harness": made.harness, "qual_skill_bridge": made.bridge,
        }
        if how == "service_only":
            held = {"skill_service": made.skills}
        if how == "no_service":
            del held["skill_service"]
        runtime = _runtime(tmp_path, **held)
        assert await finalize_module._wire_lessons(runtime=runtime, config=runtime.config) is True
        wired(runtime)

        chain = runtime.lessons._beats._skills
        if how == "no_service":
            assert chain is None
        else:
            assert isinstance(chain, ViolinSkillChain) and chain._skills is made.skills
            assert chain._harness is held.get("qualification_harness") and chain._bridge is held.get("qual_skill_bridge")  # absent: None
            assert chain._timeline is runtime.lessons._history._timeline  # the one callable the service reads the instance id with
    finally:
        await stop_parts(made)


@TIMING
async def test_e2e_wired_chain_advances_her_skill(lesson_vessel: Any, tmp_path: Path) -> None:
    vessel = await lesson_vessel()
    (tmp_path / "skills").mkdir()
    made = await start_parts(tmp_path / "skills")  # nothing registered: the wiring does it
    try:
        runtime = vessel.runtime
        runtime.skill_registry, runtime.skill_service = made.registry, made.skills
        runtime.qualification_harness, runtime.qual_skill_bridge = made.harness, made.bridge
        await vessel.restart()  # the next boot: ``_wire_lessons`` registers the skill and its test and gives the service its chain
        assert isinstance(vessel.runtime.lessons._beats._skills, ViolinSkillChain)  # premise
        assert made.registry.get_skill(SKILL) == VIOLIN_BY_EAR and NAME in made.harness.registered_tests

        lesson_id = (await _route_start(vessel))["lesson_id"]
        agent = _lesson(vessel, lesson_id)["agent_id"]
        assert await level_of(made.skills, agent) == 1  # the start gave her the skill at FOLLOW
        llm = LessonLLM(*round_steps(0), *round_steps(0), *round_steps(0))  # three whole rounds, her attempt of each every note right
        for _ in range(3):
            for words in CAPTAIN:
                await vessel.chat(llm, words)
        held = await skill_record(made.skills, agent)
        assert held is not None and (held.proficiency, held.acquisition_source, held.exercise_count) == (ProficiencyLevel.FOLLOW, "mentoring", 3)

        ended = await _action(vessel, lesson_id, "end")

        assert (ended["status"], ended["ended_by"]) == ("closed", "captain")
        held = await skill_record(made.skills, agent)  # skills.db, as the profile reads it
        assert held is not None and held.proficiency is ProficiencyLevel.ASSIST
        assert [advance.to_level for advance in made.bridge.get_advancement_history()] == [2]
        lesson = _lesson(vessel, lesson_id)
        figures = attempt_figures(lesson)
        assert len(figures) == 3 and all(errors == 0 and median <= 60 and most <= 120 for errors, median, most in figures)
        assert lesson["summary"]["qualification"] == {
            "name": NAME, "passed": True, "score": 1.0, "level_before": 1, "level_after": 2, "lesson_id": lesson_id,
            "take_ids": attempt_takes(lesson)[:3], "timeline_id": E2E_TIMELINE, "at": lesson["ended_at"], "error": None,
        }
        row = await made.store.get_latest(agent, NAME)
        assert row is not None and (row.passed, row.score, row.details["lesson_id"]) == (True, 1.0, lesson_id)
        [entry] = (vessel.records_root / "creative" / "Ezri").glob("music-lesson-*.md")
        assert record_of(entry.read_text(encoding="utf-8")) == lesson  # the readable publication says what lesson.json says
    finally:
        await stop_parts(made)
