"""AD-1379 S1 (#1945): a skill record says whether the skill was ever exercised, and what each exercise was.

Sources are written as text, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.skill_bridge import SkillBridge
from probos.routers.crew import crew_developmental_skills
from probos.routers.crew import router as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import AgentSkillRecord, AgentSkillService, ProficiencyLevel
from probos.skills.violin.skill import VIOLIN_BY_EAR, ViolinSkillChain
from probos.sop.jit_bridge import BillJITBridge
from probos.types import IntentMessage

CREW = "crew-1"
SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
OLD_COLUMNS = (
    "agent_id, skill_id, proficiency, acquired_at, last_exercised, exercise_count, acquisition_source, "
    "suspended, assessment_history"
)
OLD_TABLE = """
CREATE TABLE agent_skills (
    agent_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    proficiency INTEGER DEFAULT 1,
    acquired_at REAL DEFAULT 0,
    last_exercised REAL DEFAULT 0,
    exercise_count INTEGER DEFAULT 0,
    acquisition_source TEXT DEFAULT 'commissioning',
    suspended INTEGER DEFAULT 0,
    assessment_history TEXT DEFAULT '[]',
    PRIMARY KEY (agent_id, skill_id)
)
"""


@contextlib.asynccontextmanager
async def started(path: Path) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


async def held(service: AgentSkillService, skill_id: str, agent_id: str = CREW) -> AgentSkillRecord:
    """The record as the database holds it."""
    return next(r for r in await service.get_all_records(agent_id) if r.skill_id == skill_id)


async def held_when_exercised(service: AgentSkillService, skill_id: str, agent_id: str) -> AgentSkillRecord:
    """The record once its first exercise is stored: the turn records it in a task of its own."""
    for _ in range(500):
        for record in await service.get_all_records(agent_id):
            if record.skill_id == skill_id and record.exercise_count > 0:
                return record
        await asyncio.sleep(0.01)
    raise AssertionError(f"no exercise of {skill_id} was stored")


# T1
async def test_a_commissioned_skill_is_latent_and_says_why(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        data = (await held(service, "sensors")).to_dict()
    assert data["state"] == "latent"
    assert data["state_reason"] == (
        "No exercise is on record: the model may be able to do this, and nothing shows that the agent has done it yet."
    )
    assert data["exercise_sources"] == {}


# T2
@pytest.mark.parametrize(
    ("source", "label"), [("duty", "in real work"), ("practice", "in practice"), ("dream", "replayed in dreams")]
)
async def test_an_exercise_is_stored_under_its_source(tmp_path: Path, source: str, label: str) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source=source)
        record = await held(service, "sensors")
    assert record.exercise_count == 1
    assert record.exercise_sources == {source: {"count": 1, "last": record.last_exercised}}
    assert record.state == "exercised"
    assert record.state_reason.startswith(f"Exercises on record: 1 {label} (last ")


# T3
async def test_an_exercise_with_no_source_is_counted_and_said_so(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors")
        data = (await held(service, "sensors")).to_dict()
    assert (data["state"], data["exercise_count"], data["exercise_sources"]) == ("exercised", 1, {})
    assert data["state_reason"] == "Exercises on record: 1 with no source on record."


# T4
def test_the_reason_keeps_the_sources_apart() -> None:
    today = 1_798_243_200.0  # 2026-12-26, 00:00 UTC
    record = AgentSkillRecord(
        agent_id=CREW,
        skill_id="sensors",
        exercise_count=7,
        exercise_sources={
            "dream": {"count": 2, "last": today - 2 * 86400},
            "duty": {"count": 3, "last": today},
            "practice": {"count": 1, "last": today - 86400},
        },
    )
    assert record.state_reason == (
        "Exercises on record: 3 in real work (last 2026-12-26), 1 in practice (last 2026-12-25), "
        "2 replayed in dreams (last 2026-12-24), 1 with no source on record."
    )


# T5
async def test_a_passed_qualification_does_not_read_as_proven(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await service.update_proficiency(CREW, "sensors", ProficiencyLevel.ASSIST, source="qualification")
        record = await held(service, "sensors")
    assert record.proficiency is ProficiencyLevel.ASSIST
    assert record.state == "exercised"
    assert record.state_reason.endswith("so the skill does not read as proven.")
    assert record.exercise_sources["duty"]["count"] == 1  # another write keeps what was recorded


# T6
async def test_a_table_from_before_the_column_reads_truthfully(tmp_path: Path) -> None:
    path = str(tmp_path / "skills.db")
    rows = [
        (CREW, "never_done", 1, 100.0, 100.0, 0, "commissioning", 0, "[]"),
        (CREW, "often_done", 3, 100.0, 900.0, 4, "mentoring", 0, '[{"source": "captain", "level": 3}]'),
    ]
    async with aiosqlite.connect(path) as db:
        await db.execute(OLD_TABLE)
        await db.executemany(f"INSERT INTO agent_skills ({OLD_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        await db.commit()

    for _start in range(2):  # the second start finds the column
        async with started(tmp_path) as service:
            never, often = await held(service, "never_done"), await held(service, "often_done")
            assert never.to_dict()["state"] == "latent"
            assert often.to_dict()["state"] == "exercised"
            assert often.state_reason == "Exercises on record: 4 with no source on record."

    async with aiosqlite.connect(path) as db:
        cursor = await db.execute(f"SELECT {OLD_COLUMNS} FROM agent_skills ORDER BY skill_id")
        assert [tuple(row) for row in await cursor.fetchall()] == rows


# T7
async def test_an_unknown_source_is_refused_and_counts_nothing(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        with pytest.raises(ValueError):
            await service.record_exercise(CREW, "sensors", source="holiday")
        assert (await held(service, "sensors")).exercise_count == 0


# T8
async def test_a_dream_says_dream(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        engine = DreamingEngine(
            router=None, trust_network=None, episodic_memory=None, config=None,
            skill_service=service, intent_skill_map={"scan": "sensors"},
        )
        assert await engine._reinforce_skills_for_episodes([SimpleNamespace(agent_ids=[CREW], intent_type="scan")]) == 1
        record = await held(service, "sensors")
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"dream": 1}


# T9
@pytest.mark.parametrize(("practice", "source"), [(False, "duty"), (True, "practice")], ids=["work", "probe"])
async def test_the_bridge_says_work_or_practice_on_every_use(tmp_path: Path, practice: bool, source: str) -> None:
    async with started(tmp_path) as service:
        bridge = SkillBridge(None, None, service)
        entry = SimpleNamespace(name="scan-well", skill_id="sensors")
        await bridge.record_skill_exercise(CREW, entry, practice=practice)  # she holds none: it is given, then exercised
        await bridge.record_skill_exercise(CREW, entry, practice=practice)
        record = await held(service, "sensors")
    assert record.exercise_count == 2
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {source: 2}


# T10
async def test_a_bill_step_is_work_on_every_use(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        jit = BillJITBridge(
            skill_bridge=SkillBridge(None, None, service),
            catalog=SimpleNamespace(list_entries=lambda: []),
            skill_service=service,
        )
        step = {"bill_id": "bill", "step_id": "step", "action": "cognitive_skill", "agent_id": CREW}
        for _ in range(2):
            await jit.on_step_completed({"type": "bill_step_completed", "data": step})
        record = await held(service, "duty_execution")
    assert record.exercise_count == 2
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"duty": 2}


class _Turn(CognitiveAgent):
    """A real agent whose model steps are stand-ins, so that one real cycle runs without a model."""

    agent_type = "skill_state_test"
    instructions = "Skill state test agent."

    async def perceive(self, intent: Any) -> dict:
        return {"params": {}, "correlation_id": "", "memories": []}

    async def _recall_relevant_memories(self, intent: Any, observation: dict) -> dict:
        return observation

    async def decide(self, observation: dict) -> dict:
        return {"llm_output": ""}

    async def act(self, decision: dict) -> dict:
        return {"success": True, "result": "ok"}

    async def report(self, result: dict) -> dict:
        return {"success": True, "result": "ok"}


# T11
@pytest.mark.parametrize(
    ("params", "source"),
    [({"text": "scan"}, "duty"), ({"text": "scan", "_qualification_test": True}, "practice")],
    ids=["work", "probe"],
)
async def test_a_turn_records_work_and_a_probe_records_practice(tmp_path: Path, params: dict, source: str) -> None:
    async with started(tmp_path) as service:
        agent = _Turn()
        agent._skill_bridge = SkillBridge(None, None, service)
        agent._augmentation_skills_used = [SimpleNamespace(name="write-well", skill_id="writing")]
        await agent._run_cognitive_lifecycle(
            IntentMessage(intent="direct_message", params=params),
            "Scan well.",
            [SimpleNamespace(name="scan-well", skill_id="sensors")],
        )
        matched = await held_when_exercised(service, "sensors", agent.id)
        augmented = await held_when_exercised(service, "writing", agent.id)
    for record in (matched, augmented):
        assert {k: v["count"] for k, v in record.exercise_sources.items()} == {source: 1}


# T12
async def test_violin_rounds_are_practice(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        chain = ViolinSkillChain(skills=service, harness=None, bridge=None, timeline=lambda: None)
        lesson = {"lesson_id": "lesson-1", "agent_id": CREW}
        await chain.opened(lesson)
        await chain.round_completed(lesson)
        await chain.round_completed(lesson)
        record = await held(service, VIOLIN_BY_EAR.skill_id)
    assert {k: v["count"] for k, v in record.exercise_sources.items()} == {"practice": 2}


# T13
async def test_the_crew_console_read_carries_the_state(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.acquire_skill(CREW, "writing")
        await service.record_exercise(CREW, "writing", source="practice")
        answer = await crew_developmental_skills(
            CREW, runtime=SimpleNamespace(skill_service=service, skill_registry=None)
        )
    skills = {item["skill_id"]: item for item in answer["skills"]}
    assert {name: item["state"] for name, item in skills.items()} == {"sensors": "latent", "writing": "exercised"}
    assert skills["writing"]["exercise_sources"]["practice"]["count"] == 1
    assert skills["writing"]["state_reason"].startswith("Exercises on record: 1 in practice (last ")


def sources_stated(text: str) -> list[bool]:
    """For each call of ``record_exercise`` in a source text: does it state a source?"""
    if "record_exercise" not in text:
        return []
    return [
        any(keyword.arg == "source" for keyword in node.keywords)
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "record_exercise"
    ]


# T14
def test_every_caller_states_a_source_but_the_api_route() -> None:
    """A new caller must say what its exercise was, or be added here with a reason why it cannot."""
    found = {p.relative_to(SRC).as_posix(): sources_stated(p.read_text(encoding="utf-8")) for p in SRC.rglob("*.py")}
    assert {name: calls for name, calls in found.items() if calls} == {
        "cognitive/dreaming.py": [True],
        "cognitive/skill_bridge.py": [True, True],
        "proactive.py": [True],
        "routers/skills.py": [False],  # the route is told an exercise happened, not what it was
        "skills/violin/skill.py": [True],
        "sop/jit_bridge.py": [True, True],
        "ward_room_pipeline.py": [True],
    }


# T15
async def test_an_exercise_moves_no_level_and_its_event_is_as_before(tmp_path: Path) -> None:
    events: list[tuple[str, dict[str, Any]]] = []
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors", proficiency=ProficiencyLevel.APPLY)
        service.set_event_emitter(lambda event, payload: events.append((event.name, payload)))
        await service.record_exercise(CREW, "sensors")
        record = await held(service, "sensors")
    assert record.proficiency is ProficiencyLevel.APPLY
    assert events == [
        (
            "SKILL_EXERCISED",
            {
                "agent_id": CREW,
                "skill_id": "sensors",
                "to_level": 3,
                "source": "exercise",
                "timestamp": record.last_exercised,
                "reason": "recorded_exercise",
            },
        )
    ]


UNUSABLE = {
    "count above": '{"duty": {"count": 2, "last": 100.0}}',
    "counts together above": '{"duty": {"count": 1, "last": 100.0}, "dream": {"count": 1, "last": 100.0}}',
    "no last": '{"duty": {"count": 1}}',
    "extra field": '{"duty": {"count": 1, "last": 100.0, "note": NaN}}',
    "not an object": "[1]",
    "tally not an object": '{"duty": 1}',
    "negative count": '{"duty": {"count": -1, "last": 100.0}}',
    "zero count": '{"duty": {"count": 0, "last": 100.0}}',
    "count true": '{"duty": {"count": true, "last": 100.0}}',
    "last true": '{"duty": {"count": 1, "last": true}}',
    "last NaN": '{"duty": {"count": 1, "last": NaN}}',
    "last infinite": '{"duty": {"count": 1, "last": Infinity}}',
    "last huge": '{"duty": {"count": 1, "last": 1e18}}',
    "last negative": '{"duty": {"count": 1, "last": -86400.0}}',
    "unknown source": '{"holiday": {"count": 1, "last": 100.0}}',
    "not JSON": "{",
    "too deep": "[" * 100_000,
}


async def overwrite(path: Path, column: str, value: str | float) -> None:
    """Put a value in the ``sensors`` row past the service, as a hand edit or another build could."""
    async with aiosqlite.connect(str(path / "skills.db")) as db:
        await db.execute(f"UPDATE agent_skills SET {column} = ? WHERE skill_id = 'sensors'", (value,))
        await db.commit()


async def console_read(service: AgentSkillService) -> dict[str, dict[str, Any]]:
    """The crew member's skills by id, as the console gets them over HTTP."""
    app = FastAPI()
    app.include_router(crew_router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(skill_service=service, skill_registry=None)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        answer = await client.get(f"/api/crew/{CREW}/skills")
    assert answer.status_code == 200
    return {item["skill_id"]: item for item in answer.json()["skills"]}


# T16
@pytest.mark.parametrize("stored", list(UNUSABLE.values()), ids=list(UNUSABLE))
async def test_unusable_sources_read_as_not_on_record(tmp_path: Path, stored: str) -> None:
    async with started(tmp_path) as service:
        for skill_id in ("sensors", "writing"):
            await service.acquire_skill(CREW, skill_id)
            await service.record_exercise(CREW, skill_id, source="practice")
        await overwrite(tmp_path, "exercise_sources", stored)
        skills = await console_read(service)
    assert skills["sensors"]["exercise_count"] == 1
    assert skills["sensors"]["exercise_sources"] == {}
    assert skills["sensors"]["state_reason"] == "Exercises on record: 1 with no source on record."
    assert skills["writing"]["state_reason"].startswith("Exercises on record: 1 in practice (last ")
    async with aiosqlite.connect(str(tmp_path / "skills.db")) as db:
        cursor = await db.execute("SELECT exercise_count, exercise_sources FROM agent_skills WHERE skill_id = 'sensors'")
        assert await cursor.fetchone() == (1, stored)  # the read changed nothing


# T17
async def test_an_exercise_on_unusable_sources_starts_a_clean_tally(tmp_path: Path) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await overwrite(tmp_path, "exercise_sources", UNUSABLE["count above"])
        await service.record_exercise(CREW, "sensors", source="practice")
        record = await held(service, "sensors")
    assert record.exercise_count == 2
    assert record.exercise_sources == {"practice": {"count": 1, "last": record.last_exercised}}
    assert record.state_reason.endswith(", 1 with no source on record.")


# T18
async def test_unusable_sources_are_warned_about_once(tmp_path: Path, caplog: Any) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        with caplog.at_level(logging.WARNING, logger="probos.skill_framework"):
            await overwrite(tmp_path, "exercise_sources", "")
            await held(service, "sensors")  # an empty text holds nothing to report
            await overwrite(tmp_path, "exercise_sources", UNUSABLE["not an object"])
            await held(service, "sensors")
            await held(service, "sensors")
    warnings = [record.getMessage() for record in caplog.records if record.name == "probos.skill_framework"]
    assert len(warnings) == 1
    assert "agent crew-1 for skill sensors" in warnings[0] and "'[1]'" in warnings[0]


# T19
@pytest.mark.parametrize(
    ("column", "value", "state"),
    [
        ("assessment_history", "[1]", "exercised"),
        ("assessment_history", "null", "exercised"),
        ("exercise_count", "many", "latent"),
    ],
    ids=["history entry", "history null", "count"],
)
async def test_other_columns_of_the_wrong_kind_do_not_end_the_read(
    tmp_path: Path, column: str, value: str, state: str
) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await service.record_exercise(CREW, "sensors", source="duty")
        await overwrite(tmp_path, column, value)
        assert (await console_read(service))["sensors"]["state"] == state


# T20
def test_the_census_sees_a_call_in_any_layout() -> None:
    assert sources_stated("service.record_exercise ('crew', 'skill')\n") == [False]
    assert sources_stated("service.record_exercise\\\n    ('crew', 'skill', source='duty')\n") == [True]


# T21
@pytest.mark.parametrize("count", [10**20, 10**20 + 1], ids=["equal", "one above"])
async def test_sources_beside_a_counter_that_rounds_read_as_not_on_record(tmp_path: Path, count: int) -> None:
    async with started(tmp_path) as service:
        await service.acquire_skill(CREW, "sensors")
        await overwrite(tmp_path, "exercise_count", 1e20)  # beyond 64 bits, so SQLite keeps it as REAL
        await overwrite(tmp_path, "exercise_sources", f'{{"duty": {{"count": {count}, "last": 100.0}}}}')
        before = (await console_read(service))["sensors"]
        await service.record_exercise(CREW, "sensors", source="practice")
        after = (await console_read(service))["sensors"]
    for skill in (before, after):
        assert skill["exercise_count"] == 1e20
        assert skill["exercise_sources"] == {}
        assert skill["state_reason"] == "Exercises on record: 1e+20 with no source on record."
    async with aiosqlite.connect(str(tmp_path / "skills.db")) as db:
        cursor = await db.execute("SELECT exercise_sources FROM agent_skills WHERE skill_id = 'sensors'")
        stored = (await cursor.fetchone())[0]
    assert stored.startswith('{"practice": {"count": 1, "last": ')  # a clean tally; the old one is gone
