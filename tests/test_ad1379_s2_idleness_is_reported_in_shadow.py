"""AD-1379 S2 (#1945): a full dream reports in shadow what idleness would do to skill levels, and lowers none.

``probos.skill_decay`` is imported where it is used, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import importlib
import json
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.config import DreamingConfig, SystemConfig
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillRegistry,
)
from probos.substrate.vessel_clock import VesselClock

DAY = 86400.0
B0 = 1_800_000_000.0  # a set wall time, so that every expected value is exact
CREW = "crew-1"
SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
SHADOW = "SELECT cycles, first_wall, last_wall, examined, stases, would_drop, spared FROM skill_decay_shadow ORDER BY id"
DETAIL = "SELECT detail FROM skill_decay_shadow ORDER BY id"
SKILLS = "SELECT * FROM agent_skills ORDER BY agent_id, skill_id"
TABLE = "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'skill_decay_shadow'"


def _decay() -> Any:
    return importlib.import_module("probos.skill_decay")


def _record(skill: str, level: int, last: float, *, suspended: bool = False) -> AgentSkillRecord:
    """A record whose one exercise, in real work, was at ``last``."""
    return AgentSkillRecord(
        agent_id=CREW, skill_id=skill, proficiency=ProficiencyLevel(level), acquired_at=last, last_exercised=last,
        exercise_count=1, suspended=suspended, exercise_sources={"duty": {"count": 1, "last": last}},
    )


async def _clock(stasis_days: float = 0.0) -> VesselClock:
    """A clock in memory that knows one stasis of that length, ended a day before ``B0``; none for 0."""
    clock = VesselClock(wall_fn=lambda: B0 - DAY)
    await clock.start(previous_shutdown_wall=B0 - (1.0 + stasis_days) * DAY if stasis_days else None)
    assert len(clock.intervals()) == (1 if stasis_days else 0)  # premise
    return clock


@contextlib.asynccontextmanager
async def _service(
    path: Path, *records: AgentSkillRecord, registry: Any = None, factory: Any = None,
) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"), registry=registry, connection_factory=factory)
    await service.start()
    try:
        for record in records:
            await service._upsert_record(record)
        yield service
    finally:
        await service.stop()


async def _rows(path: Path, sql: str) -> list[tuple[Any, ...]]:
    """What the database holds, over a connection of its own."""
    async with aiosqlite.connect(path / "skills.db") as db, db.execute(sql) as cur:
        return [tuple(row) for row in await cur.fetchall()]


def _step(service: AgentSkillService | None, clock: VesselClock | None, wall: list[float]) -> Any:
    return _decay().decay_shadow_step(skills=lambda: service, clock=lambda: clock, wall=lambda: wall[0])


def _engine() -> DreamingEngine:
    """An engine whose dream finds no episodes (the pattern of AD-1341 S5's tests)."""
    engine = DreamingEngine.__new__(DreamingEngine)
    engine.micro_dream = AsyncMock(return_value={"episodes_replayed": 0, "weights_strengthened": 0})  # type: ignore[method-assign]
    engine.episodic_memory = MagicMock(recent=AsyncMock(return_value=[]))
    engine.config = MagicMock(replay_episode_count=5)
    return engine


# U1
@pytest.mark.parametrize(("stasis", "would_be_wall"), [(0.0, 3), (10.0, 3), (400.0, 1)])
async def test_a_stasis_adds_no_idle_time(stasis: float, would_be_wall: int) -> None:
    record = _record("helm", 4, B0 - (15.0 + stasis) * DAY)
    [line] = _decay().idle_report([(record, 14)], await _clock(stasis), B0)
    assert (line["would_be"], line["active_idle_days"]) == (3, 15.0)
    assert (line["would_be_wall"], line["wall_idle_days"]) == (would_be_wall, 15.0 + stasis)


# U2
async def test_a_record_idle_only_by_the_wall_clock_is_reported_as_spared() -> None:
    clock = await _clock(30.0)
    spared, fresh = _record("helm", 4, B0 - 35.0 * DAY), _record("sensors", 4, B0 - 0.5 * DAY)
    [line] = _decay().idle_report([(spared, 14), (fresh, 14)], clock, B0)
    assert (line["skill_id"], line["level"], line["would_be"], line["would_be_wall"]) == ("helm", 4, 4, 2)


# U3
@pytest.mark.parametrize(
    ("level", "idle_days", "decay_days", "would_be"),
    [(4, 14.0, 14, 3), (4, 13.9, 14, None), (2, 400.0, 14, 1), (4, 100.0, 0, None), (3, -2.0, 1, None)],
    ids=["one-period", "just-under", "floor", "no-period", "future"],
)
async def test_the_edges_of_the_rule(level: int, idle_days: float, decay_days: int, would_be: int | None) -> None:
    record = _record("helm", level, B0 - idle_days * DAY)
    lines = _decay().idle_report([(record, decay_days)], await _clock(), B0)
    assert [line["would_be"] for line in lines] == ([] if would_be is None else [would_be])


# U4
async def test_the_last_source_is_named_only_when_its_time_is_the_records() -> None:
    known, moved = _record("helm", 4, B0 - 20.0 * DAY), _record("sensors", 4, B0 - 20.0 * DAY)
    moved.last_exercised += DAY  # a level change moves the time and states no source
    lines = _decay().idle_report([(known, 14), (moved, 14)], await _clock(), B0)
    assert [line["last_source"] for line in lines] == ["duty", None]


# U5
async def test_two_dreams_give_one_row_and_change_no_skill_record(tmp_path: Path) -> None:
    records = (
        _record("helm", 4, B0 - 45.0 * DAY), _record("sensors", 4, B0 - 35.0 * DAY), _record("triage", 3, B0 - 0.5 * DAY),
    )
    wall = [B0]
    async with _service(tmp_path, *records) as service:
        step = _step(service, await _clock(30.0), wall)
        before = await _rows(tmp_path, SKILLS)
        await step()
        wall[0] = B0 + 3600.0
        await step()
        assert await _rows(tmp_path, SKILLS) == before and len(before) == 3
        assert await _rows(tmp_path, SHADOW) == [(2, B0, B0 + 3600.0, 3, 1, 1, 1)]
        [(detail,)] = await _rows(tmp_path, DETAIL)
    drops, spared = json.loads(detail)
    assert drops == {
        "agent_id": CREW, "skill_id": "helm", "level": 4, "would_be": 3, "would_be_wall": 1,
        "active_idle_days": 15.0, "wall_idle_days": 45.0, "last_source": "duty",
    }
    assert (spared["skill_id"], spared["would_be"], spared["active_idle_days"]) == ("sensors", 4, 5.0)


# U6
async def test_another_answer_is_a_new_row_from_the_stored_level(tmp_path: Path) -> None:
    wall = [B0]
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY)) as service:
        step = _step(service, await _clock(), wall)
        await step()
        wall[0] = B0 + 14.0 * DAY
        await step()
        details = [json.loads(detail) for (detail,) in await _rows(tmp_path, DETAIL)]
        cycles = [row[0] for row in await _rows(tmp_path, SHADOW)]
    assert [(line["level"], line["would_be"]) for [line] in details] == [(4, 3), (4, 2)]
    assert cycles == [1, 1]


# U7
async def test_an_empty_answer_is_stored_and_two_kinds_of_record_are_not_examined(tmp_path: Path) -> None:
    records = (_record("helm", 1, B0 - 400.0 * DAY), _record("sensors", 4, B0 - 400.0 * DAY, suspended=True))
    async with _service(tmp_path, *records) as service:
        await _step(service, await _clock(), [B0])()
        assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 0, 0, 0, 0)]
        assert await _rows(tmp_path, DETAIL) == [("[]",)]


# U8
@pytest.mark.parametrize("missing", ["clock", "service"])
async def test_without_a_clock_or_a_service_nothing_is_stored(tmp_path: Path, missing: str) -> None:
    async with _service(tmp_path, _record("helm", 4, B0 - 400.0 * DAY)) as service:
        clock = None if missing == "clock" else await _clock()
        await _step(None if missing == "service" else service, clock, [B0])()
        assert await _rows(tmp_path, TABLE) == []


# U9
async def test_a_full_dream_runs_the_step_once_and_survives_its_failure(caplog: Any) -> None:
    assert DreamingEngine.__new__(DreamingEngine)._skill_decay_shadow is None  # off unless wired
    works, broken = AsyncMock(return_value=None), AsyncMock(side_effect=RuntimeError("the database is locked"))
    engine = _engine()
    engine.set_skill_decay_shadow(works)
    await engine.dream_cycle()
    engine.set_skill_decay_shadow(broken)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.dreaming"):
        assert await engine.dream_cycle() is not None
    assert (works.await_count, broken.await_count) == (1, 1)
    assert "AD-1379: the skill decay report failed; the dream goes on" in caplog.text


# U10
@pytest.mark.parametrize("enabled", [True, False], ids=["on", "off"])
async def test_a_forced_dream_stores_one_report_only_when_the_shadow_is_on(tmp_path: Path, enabled: bool) -> None:
    config = SystemConfig()
    config.dreaming.skill_decay_shadow_enabled = enabled
    engine = _engine()
    async with _service(tmp_path, _record("helm", 4, time.time() - 15.0 * DAY)) as service:
        runtime = SimpleNamespace(config=config, skill_service=service, vessel_clock=await _clock())
        assert _decay().wire_decay_shadow(runtime, engine) is enabled
        await DreamScheduler(engine).force_dream()
        assert len(await _rows(tmp_path, TABLE)) == int(enabled)
        if enabled:
            [row] = await _rows(tmp_path, SHADOW)
            assert (row[0], *row[3:]) == (1, 1, 0, 1, 0)


# U11
async def test_the_decay_period_of_the_skill_is_used(tmp_path: Path) -> None:
    registry = SimpleNamespace(get_skill=lambda skill_id: SimpleNamespace(decay_rate_days=30))
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), registry=registry) as service:
        await _step(service, await _clock(), [B0])()
        assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 1, 0, 0, 0)]


# U12
def test_startup_wires_the_report_once_and_nothing_else_sets_it() -> None:
    tree = ast.parse((SRC / "startup" / "finalize.py").read_text(encoding="utf-8-sig"))
    calls = [
        [ast.unparse(arg) for arg in node.args] for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "wire_decay_shadow"
    ]
    assert calls == [["runtime", "engine"]]
    setters = {
        path.relative_to(SRC).as_posix() for path in SRC.rglob("*.py")
        if ".set_skill_decay_shadow(" in path.read_text(encoding="utf-8-sig")
    }
    assert setters == {"skill_decay.py"}


# U13
def test_the_shadow_is_off_by_default() -> None:
    assert DreamingConfig().skill_decay_shadow_enabled is False


# U14
async def test_a_report_that_cannot_be_stored_leaves_the_database_free(tmp_path: Path, caplog: Any) -> None:
    async def impatient(path: str) -> aiosqlite.Connection:
        db = await aiosqlite.connect(path)
        await db.execute("PRAGMA busy_timeout = 15")
        return db

    engine = _engine()
    factory = SimpleNamespace(connect=impatient)
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), factory=factory) as service:
        engine.set_skill_decay_shadow(_step(service, await _clock(), [B0]))
        await engine.dream_cycle()
        async with aiosqlite.connect(tmp_path / "skills.db") as reader:
            await reader.execute("BEGIN")
            async with reader.execute("SELECT count(*) FROM agent_skills") as cur:
                assert await cur.fetchone() == (1,)  # until it ends, this reader lets no commit through
            with caplog.at_level(logging.WARNING, logger="probos.cognitive.dreaming"):
                assert await engine.dream_cycle() is not None
            assert "AD-1379: the skill decay report failed; the dream goes on" in caplog.text  # premise
        async with aiosqlite.connect(tmp_path / "skills.db", timeout=0.015) as other:
            await other.execute("BEGIN IMMEDIATE")  # raises when the failed report still holds the file
        await engine.dream_cycle()
        assert [row[0] for row in await _rows(tmp_path, SHADOW)] == [2]  # the failed report left no trace


# U15
@pytest.mark.parametrize(("stored", "would_drop"), [(0, 0), (None, 1)], ids=["zero", "missing"])
async def test_a_stored_decay_period_survives_a_restart(tmp_path: Path, stored: Any, would_drop: int) -> None:
    """0 stays 0, so the skill does not fade; only a missing period reads as 14 days."""
    path = str(tmp_path / "skills.db")
    before, after = SkillRegistry(path), SkillRegistry(path)
    await before.start()
    await before.register_skill(SkillDefinition("helm", "Helm", SkillCategory.ACQUIRED, decay_rate_days=stored))
    await before.stop()
    await after.start()
    try:
        async with _service(tmp_path, _record("helm", 4, B0 - 100.0 * DAY), registry=after) as service:
            await _step(service, await _clock(), [B0])()
            assert await _rows(tmp_path, SHADOW) == [(1, B0, B0, 1, 0, would_drop, 0)]
    finally:
        await after.stop()


# U16
@pytest.mark.parametrize(("statement", "cycles"), [("execute", 1), ("commit", 2)], ids=["write", "commit"])
async def test_a_cancelled_dream_stores_its_report_only_from_its_commit_on(
    tmp_path: Path, caplog: Any, statement: str, cycles: int,
) -> None:
    """The cancel ends the wait for the statement. The statement is on the connection's thread and runs to its end."""
    running: list[asyncio.Task[Any]] = []

    async def connect(path: str) -> aiosqlite.Connection:
        db = await aiosqlite.connect(path)
        real = getattr(db, statement)

        def cancelling(*args: Any) -> Any:
            if running and (not args or args[0].startswith("UPDATE")):
                running.pop().cancel()  # raised at the task's next wait, which is for this statement
            return real(*args)

        setattr(db, statement, cancelling)
        return db

    caplog.set_level(logging.WARNING, logger="probos.cognitive.dreaming")
    engine = _engine()
    factory = SimpleNamespace(connect=connect)
    async with _service(tmp_path, _record("helm", 4, B0 - 15.0 * DAY), factory=factory) as service:
        engine.set_skill_decay_shadow(_step(service, await _clock(), [B0]))
        await engine.dream_cycle()
        dream = asyncio.create_task(engine.dream_cycle())
        running.append(dream)
        with pytest.raises(asyncio.CancelledError):
            await dream
    assert [row[0] for row in await _rows(tmp_path, SHADOW)] == [cycles]
    assert "the skill decay report failed" not in caplog.text
