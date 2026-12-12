"""AD-628i (#1928) S1: the drill calendar keeps its drills across a restart and measures due times in vessel-active time.

Every store lives in the test's own temporary directory: no test reads or writes the
vessel's data directory. Wall time is a settable function, so every expected value is exact.
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive import qualification
from probos.cognitive.drill_calendar import DrillCalendar
from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB, SCHEMA_VERSION, DrillCalendarStore, DrillEvent
from probos.storage.sqlite_factory import default_factory
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch, as in tests/test_bf1018_vessel_clock.py


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _harness(wall: _Wall) -> Any:
    """A harness with one registered test, ``test_a``, whose result carries the wall time of the run."""
    harness = MagicMock()
    type(harness).registered_tests = property(lambda self: {"test_a": MagicMock()})
    harness.run_test = AsyncMock(side_effect=lambda agent_id, test_name, runtime: qualification.TestResult(
        agent_id=agent_id, test_name=test_name, tier=1, score=0.9, passed=True,
        timestamp=wall.t, duration_ms=5.0,
    ))
    return harness


async def _calendar(
    db: Path, wall: _Wall, *, clock: VesselClock | None = None, factory: Any = None,
) -> tuple[DrillCalendar, DrillCalendarStore]:
    store = DrillCalendarStore(db_path=str(db), connection_factory=factory)
    calendar = DrillCalendar(_harness(wall), store=store, clock=clock, wall_fn=wall)
    await calendar.load()
    return calendar, store


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


class _Connection:
    """A real connection that answers ``PRAGMA quick_check`` with ``check`` and, with ``fail_inserts``, fails every INSERT."""

    def __init__(self, inner: Any, *, check: str, fail_inserts: bool) -> None:
        self._inner = inner
        self._check = check
        self._fail_inserts = fail_inserts
        self.inserts = 0

    async def execute(self, sql: str, *args: Any) -> Any:
        if sql == "PRAGMA quick_check":
            cursor = MagicMock()
            cursor.fetchone = AsyncMock(return_value=(self._check,))
            return cursor
        if sql.startswith("INSERT"):
            self.inserts += 1
            if self._fail_inserts:
                raise sqlite3.OperationalError("disk I/O error (injected)")
        return await self._inner.execute(sql, *args)

    async def executescript(self, sql: str) -> Any:
        return await self._inner.executescript(sql)

    async def commit(self) -> None:
        await self._inner.commit()

    async def close(self) -> None:
        await self._inner.close()


class _Factory:
    """A ``ConnectionFactory`` that wraps each real connection in a ``_Connection`` and keeps the last one."""

    def __init__(self, *, check: str = "ok", fail_inserts: bool = False) -> None:
        self.check = check
        self.fail_inserts = fail_inserts
        self.connection: _Connection | None = None

    async def connect(self, db_path: str, *, read_only: bool = False) -> _Connection:
        inner = await default_factory.connect(db_path)
        self.connection = _Connection(inner, check=self.check, fail_inserts=self.fail_inserts)
        return self.connection


# --- persistence --------------------------------------------------------------------------------------


async def test_a_drill_scheduled_before_a_restart_is_present_after_it_with_its_status(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    # LIMDU's call as limdu.py makes it: keywords, and a wall time 24 h out
    kept = calendar.schedule_drill(agent_id="agent-1", qualification_test="test_a", scheduled_at=B0 + DAY)
    run = calendar.schedule_drill("agent-2", "test_a", B0, actor="training-officer")
    lapsed = calendar.schedule_drill("agent-3", "test_a", B0)
    wall.t = B0 + 60.0
    await calendar.execute_drill(run)
    calendar.mark_missed(lapsed, reason="not run in its window", actor="drill-check")
    await store.stop()  # stop() commits the queued rows: no flush() before it
    assert calendar.persistence == "intact"

    wall.t = B0 + HOUR
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "intact" and again.confirmed_intact_at == B0 + HOUR
        assert again.get_drill(kept) == calendar.get_drill(kept)
        assert again.get_drill(kept).status == "scheduled" and again.get_drill(kept).created_at == B0
        executed = again.get_drill(run)
        assert executed.status == "executed" and executed.result is None
        assert executed.result_ref == f"test_a@{B0 + 60.0!r}" == calendar.get_drill(run).result_ref
        missed = again.get_drill(lapsed)
        assert missed.status == "missed" and missed.reason == "not run in its window"
        assert again.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-4"  # ids go on after the highest stored
    finally:
        await store2.stop()


async def test_the_change_record_keeps_each_change_with_its_actor_and_both_clocks(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    wall.t = B0 + 10.0
    calendar.mark_missed(did, reason="r", actor="drill-check")
    await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    assert _rows(db, "SELECT drill_id, kind, actor, reason, wall, active FROM drill_event ORDER BY seq") == [
        (did, "scheduled", "unattributed", "", B0, None),  # no clock: no active time
        (did, "missed", "drill-check", "r", B0 + 10.0, None),
    ]


# --- the due time on the vessel-active clock ---------------------------------------------------------


async def test_a_drill_due_during_a_four_day_stasis_is_neither_due_nor_missed_at_resume_and_comes_due_after_its_active_interval(
    tmp_path: Path,
) -> None:
    db, ledger, wall = tmp_path / DRILL_CALENDAR_DB, tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start()
    calendar, store = await _calendar(db, wall, clock=clock)
    did = calendar.schedule_drill(agent_id="agent-1", qualification_test="test_a", scheduled_at=B0 + DAY)
    wall.t = B0 + 2 * HOUR
    await store.stop()
    await clock.stop()  # the final last-alive mark: B0 + 2 h

    resume = B0 + 2 * HOUR + 4 * DAY
    wall.t = resume
    clock2 = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock2.start()
    calendar2, store2 = await _calendar(db, wall, clock=clock2)
    try:
        assert [(iv.start_wall, iv.end_wall) for iv in clock2.intervals()] == [(B0 + 2 * HOUR, resume)]
        entry = calendar2.get_drill(did)
        assert entry.status == "scheduled" and entry.scheduled_at < resume  # the AD-628d wall rule: due at resume
        assert calendar2.list_due_drills(before=resume) == []
        assert calendar2.active_seconds_until_due(entry, now_wall=resume) == 22 * HOUR
        assert calendar2.list_due_drills(before=resume + 22 * HOUR - 1.0) == []
        assert [e.drill_id for e in calendar2.list_due_drills(before=resume + 22 * HOUR)] == [did]
        wall.t = resume + HOUR
        calendar2.mark_missed(did, reason="checked after resume")
        await store2.flush()
        assert _rows(db, "SELECT wall, active FROM drill_event ORDER BY seq") == [
            (B0, B0),  # scheduled on the first clock, with an empty ledger
            (resume + HOUR, B0 + 3 * HOUR),  # 4 d of stasis left out
        ]
    finally:
        await store2.stop()
        await clock2.stop()


def test_without_a_clock_a_drill_is_due_at_its_wall_time_as_in_ad628d() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    assert calendar.persistence == "unpersisted"
    assert calendar.list_due_drills(before=B0 + DAY - 1.0) == []
    assert [e.drill_id for e in calendar.list_due_drills(before=B0 + DAY)] == [did]


# --- a store the calendar cannot read is never written -----------------------------------------------


async def test_a_store_that_is_not_a_database_leaves_the_calendar_unknown_in_memory_and_the_file_untouched(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    garbage = b"not a sqlite database, " * 64
    db.write_bytes(garbage)
    with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar"):
        calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown" and calendar.confirmed_intact_at is None
        assert any("drill calendar store could not be read" in r.getMessage() for r in caplog.records)
        did = calendar.schedule_drill("agent-1", "test_a", B0)  # LIMDU's path still works, in memory
        assert calendar.get_drill(did) is not None
    finally:
        await store.stop()
    assert db.read_bytes() == garbage


async def test_a_store_of_a_later_schema_version_is_refused_and_never_written(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    _first, store = await _calendar(db, wall)
    await store.stop()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        conn.commit()
    finally:
        conn.close()
    later, store2 = await _calendar(db, wall)
    try:
        assert later.persistence == "unknown"
        later.schedule_drill("agent-1", "test_a", B0)
        await store2.flush()
    finally:
        await store2.stop()
    assert _rows(db, "SELECT count(*) FROM drill_event") == [(0,)]
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION + 1,)]


async def test_a_change_record_row_without_its_schedule_fails_the_whole_load(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0)
    await store.stop()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(
            "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, reason, actor, wall) "
            "VALUES ('drill-9', 'missed', 'agent-9', 'test_a', ?, '', 'by hand', ?)",
            (B0, B0),
        )
        conn.commit()
    finally:
        conn.close()
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "unknown"
        assert again.get_drill(did) is None  # no stored drill is loaded
    finally:
        await store2.stop()


async def test_a_store_whose_integrity_check_fails_is_refused_and_never_written(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    factory = _Factory(check="*** in database main ***\nPage 3: btreeInitPage() returns error code 11")
    calendar, store = await _calendar(db, wall, factory=factory)
    try:
        assert calendar.persistence == "unknown"
        calendar.schedule_drill("agent-1", "test_a", B0)
        await store.flush()
        assert factory.connection is not None and factory.connection.inserts == 0
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(0,)]  # no schema was written


async def test_a_failed_write_turns_persistence_unknown_and_the_calendar_writes_no_more(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    factory = _Factory(fail_inserts=True)
    with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar_store"):
        calendar, store = await _calendar(db, wall, factory=factory)
        try:
            assert calendar.persistence == "intact"
            first = calendar.schedule_drill("agent-1", "test_a", B0)
            await store.flush()
            assert calendar.persistence == "unknown"
            calendar.schedule_drill("agent-2", "test_a", B0)
            await store.flush()
            assert factory.connection is not None and factory.connection.inserts == 1
            assert calendar.get_drill(first) is not None
        finally:
            await store.stop()
    assert sum("could not write its change record" in r.getMessage() for r in caplog.records) == 1


async def test_a_new_store_is_intact_and_empty_and_records_when_it_was_confirmed(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "intact" and calendar.confirmed_intact_at == B0
        assert calendar.list_drills_for_agent("agent-1") == [] and calendar.list_due_drills(before=B0) == []
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    assert _rows(db, "SELECT count(*) FROM drill_event") == [(0,)]


async def test_the_store_stop_is_safe_before_start_and_twice_and_a_row_after_it_is_dropped(tmp_path: Path) -> None:
    store = DrillCalendarStore(db_path=str(tmp_path / DRILL_CALENDAR_DB))
    await store.stop()
    assert await store.start() == []
    handle = store._db
    await store.stop()
    with pytest.raises(ValueError):  # the released connection refuses work
        await handle.execute("SELECT 1")
    await store.stop()
    assert store.write_failed is False
    store.append(DrillEvent("drill-1", "scheduled", "agent-1", "test_a", B0, B0, None, "", "unattributed", B0, None))
    assert store.write_failed is True


# --- reset --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("soft", "kept"), [(True, True), (False, False)])
def test_recommissioning_removes_the_drill_calendar_and_a_soft_reset_keeps_it(
    tmp_path: Path, soft: bool, kept: bool,
) -> None:
    from probos.__main__ import _cmd_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / DRILL_CALENDAR_DB).write_bytes(b"")
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    args = argparse.Namespace(
        yes=True, soft=soft, full=False, dry_run=False, wipe_records=False, config=None, data_dir=data_dir,
    )
    config = MagicMock()
    config.knowledge.repo_path = str(knowledge)
    config.archive.enabled = False  # as tests/test_bf1018_vessel_clock.py: the tier loop, not the promotion
    with patch("probos.__main__._load_config_with_fallback", return_value=(config, None)):
        with patch("probos.__main__._default_data_dir", return_value=data_dir):
            assert _cmd_reset(args) == 0
    assert (data_dir / DRILL_CALENDAR_DB).exists() is kept
