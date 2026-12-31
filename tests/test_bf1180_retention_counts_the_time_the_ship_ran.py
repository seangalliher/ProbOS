"""BF-1180 (#2337): retention ages rows in time the ship ran, and the first Ward Room prune waits for the Captain.

Real ``EventLog``, ``CognitiveJournal`` and ``WardRoomService`` files under ``tmp_path`` and a real ``VesselClock``.
The two runtime loops run as written, on a namespace that holds what they read. The Ward Room's loop runs on
``_ShipTime``: its waits take no real time, and a session ends at the first wait it is too short for. No BF-1180
name is imported, so every case also runs on the tree before it.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
import threading
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CognitiveJournalConfig, EventLogConfig, WardRoomConfig
from probos.routers import wardroom_admin
from probos.routers.deps import get_runtime
from probos.runtime import ProbOSRuntime
from probos.substrate import event_log as event_log_module
from probos.substrate.event_log import EventLog
from probos.substrate.vessel_clock import VesselClock
from probos.ward_room import threads as threads_module
from probos.ward_room.lookup import LOOKUP_FOUND, SOURCE_LIVE, render_lookup
from probos.ward_room.service import WardRoomService
from tests.fixtures.runtime_lifecycle import lifecycle_config

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0
FORGE, LAFORGE = "forge-1", "laforge-1"
GUARD = 10.0  # seconds after which a handshake that never comes fails its test; no test waits for it to pass

_OPEN: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_what_was_started() -> AsyncIterator[None]:
    yield
    while _OPEN:
        opened = _OPEN.pop()
        if isinstance(opened, WardRoomService):
            await opened.stop_prune_loop()  # its stop() closes the database and leaves the loop running
        await opened.stop()


class _Wall:
    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _event_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    """``log()`` stamps rows, and ``prune()`` takes its cutoff, from ``wall``."""

    class _Now(datetime):
        @classmethod
        def now(cls, tz: Any = None) -> datetime:
            return datetime.fromtimestamp(wall.t, tz)

    monkeypatch.setattr(event_log_module, "datetime", _Now)


async def _clock(wall: Callable[[], float], *, stopped: float) -> VesselClock:
    """A clock whose boot, now, recorded one stasis from ``stopped``."""
    clock = VesselClock(wall_fn=wall)
    _OPEN.append(clock)
    assert await clock.start(previous_shutdown_wall=stopped) is not None, "premise: the stasis is recorded"
    return clock


async def _one_prune(loop_fn: Callable[[Any], Awaitable[None]], runtime: Any, store: Any) -> None:
    """Run a runtime prune loop until it has pruned ``store`` once."""
    done, real = asyncio.Event(), store.prune

    async def counted(**kwargs: Any) -> int:
        try:
            return await real(**kwargs)
        finally:
            done.set()

    store.prune = counted
    task = asyncio.create_task(loop_fn(runtime))
    try:
        await asyncio.wait_for(done.wait(), GUARD)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        store.prune = real


async def _event_log(tmp_path: Path) -> EventLog:
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    _OPEN.append(log)
    return log


async def _log_events(log: EventLog, count: int) -> None:
    for i in range(count):
        await log.log(category="c", event=f"e{i}")


def _ship(**stores: Any) -> Any:
    config = SimpleNamespace(
        event_log=EventLogConfig(prune_interval_seconds=0.01, max_rows=stores.pop("max_rows", 100_000)),
        cognitive_journal=CognitiveJournalConfig(prune_interval_seconds=0.01),
    )
    return SimpleNamespace(config=config, **stores)


# ---------------------------------------------------------------- EventLog and journal


async def test_after_ten_days_off_the_last_sessions_events_are_there_an_hour_after_the_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 10 * DAY - 2 * HOUR)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 3)
    stopped, wall.t = B0 - 10 * DAY - HOUR, B0 - HOUR
    clock = await _clock(wall, stopped=stopped)
    wall.t = B0
    await _one_prune(ProbOSRuntime._event_log_prune_loop, _ship(event_log=log, vessel_clock=clock), log)
    assert await log.count() == 3
    assert tuple(await log.verify_chain()) == (True, None)


async def test_events_older_than_seven_days_the_ship_ran_go_and_the_chain_verifies_as_truncated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    stopped = B0 - 10 * DAY
    wall = _Wall(stopped - 8 * DAY)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 2)
    wall.t = stopped - HOUR
    await _log_events(log, 3)
    wall.t = B0
    clock = await _clock(wall, stopped=stopped)
    await _one_prune(ProbOSRuntime._event_log_prune_loop, _ship(event_log=log, vessel_clock=clock), log)
    verdict = await log.verify_chain()
    assert (await log.count(), tuple(verdict), verdict.state) == (3, (True, None), "truncated")


async def test_without_a_loaded_ledger_no_event_goes_by_age_and_the_row_cap_still_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 10 * DAY)
    _event_time(monkeypatch, wall)
    log = await _event_log(tmp_path)
    await _log_events(log, 3)
    wall.t = B0
    never_started = VesselClock(wall_fn=wall)
    ship = _ship(event_log=log, vessel_clock=never_started, max_rows=2)
    await _one_prune(ProbOSRuntime._event_log_prune_loop, ship, log)
    assert await log.count() == 2


async def test_the_journal_and_its_two_other_tables_age_in_time_the_ship_ran(tmp_path: Path) -> None:
    journal = CognitiveJournal(db_path=str(tmp_path / "journal.db"))
    await journal.start()
    _OPEN.append(journal)
    now = time.time()
    stopped = now - 20 * DAY
    for name, at in (("old", stopped - 15 * DAY), ("kept", stopped - HOUR)):
        await journal._db.execute("INSERT INTO journal (id, timestamp, agent_id) VALUES (?, ?, 'a')", (name, at))
        await journal._db.execute(
            "INSERT INTO chain_traces (chain_id, step_index, step_name, sub_task_type, started_at) "
            "VALUES (?, 0, 's', 't', ?)", (name, at),
        )
        await journal._db.execute(
            "INSERT INTO cycle_posts (post_id, kind, created_at) VALUES (?, 'post', ?)", (name, at),
        )
    await journal._db.commit()
    clock = await _clock(time.time, stopped=stopped)
    ship = _ship(cognitive_journal=journal, vessel_clock=clock)
    await _one_prune(ProbOSRuntime._journal_prune_loop, ship, journal)
    left = {}
    for table, key in (("journal", "id"), ("chain_traces", "chain_id"), ("cycle_posts", "post_id")):
        async with journal._db.execute(f"SELECT {key} FROM {table}") as cursor:
            left[table] = [row[0] async for row in cursor]
    assert left == {"journal": ["kept"], "chain_traces": ["kept"], "cycle_posts": ["kept"]}


# ---------------------------------------------------------------- the Ward Room


async def _ward_room(tmp_path: Path, **kwargs: Any) -> Any:
    service = WardRoomService(db_path=str(tmp_path / "wr.db"), **kwargs)
    await service.start()
    _OPEN.append(service)
    channel = await service.get_channel_by_department("engineering")
    await service.subscribe(FORGE, channel.id)
    return service


async def _close(service: Any) -> None:
    _OPEN.remove(service)
    await service.stop()


async def _thread(wr: Any, title: str, *, days_old: float, replies: int = 0) -> str:
    channel = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(channel.id, FORGE, title, f"{title} body", author_callsign="Forge")
    for i in range(replies):
        await wr.create_post(thread.id, LAFORGE, f"{title} reply {i}", author_callsign="LaForge")
    at = time.time() - days_old * DAY
    await wr._db.execute("UPDATE threads SET created_at = ?, last_activity = ? WHERE id = ?", (at, at, thread.id))
    await wr._db.commit()
    return thread.id


async def _last_pass(wr: Any) -> float | None:
    """The stored time of the last completed pass; None where the table does not exist."""
    try:
        async with wr._db.execute("SELECT last_completed_at FROM prune_state") as cursor:
            row = await cursor.fetchone()
    except sqlite3.OperationalError:
        return None
    return row[0] if row else None


class _ShipTime:
    """The clock and the waits of the Ward Room's prune loop. It stands in for the ``time`` and ``asyncio`` of
    ``threads.py``; all but the clock and ``sleep`` is the real ``asyncio``."""

    def __init__(self) -> None:
        self.at = float(int(time.time()))  # whole seconds, so that sums of waits are exact
        self.left = 0.0  # seconds until the session under way ends
        self.ended = asyncio.Event()

    def time(self) -> float:
        return self.at

    async def sleep(self, seconds: float) -> None:
        if seconds <= self.left:
            self.left -= seconds
            self.at += seconds
            return
        self.at += self.left
        self.left = 0.0
        self.ended.set()
        await asyncio.Event().wait()  # the session is over: the loop waits until it is cancelled

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)


@pytest.fixture
def ship_time(monkeypatch: pytest.MonkeyPatch) -> _ShipTime:
    ship = _ShipTime()
    monkeypatch.setattr(threads_module, "time", ship)
    monkeypatch.setattr(threads_module, "asyncio", ship)
    return ship


async def _session(wr: Any, archive: Path, ship: _ShipTime, *, hours: float) -> None:
    """The prune loop of a ship that runs for ``hours``: all it does in that time is done when this returns."""
    ship.left = hours * HOUR
    ship.ended.clear()
    await wr.start_prune_loop(WardRoomConfig(enabled=True), archive)
    try:
        await asyncio.wait_for(ship.ended.wait(), GUARD)
    finally:
        await wr.stop_prune_loop()


async def _attach(wr: Any, archive: Path) -> None:
    await wr.start_prune_loop(WardRoomConfig(enabled=True), archive)
    await wr.stop_prune_loop()


def _elsewhere(tmp_path: Path, sql: str, *values: Any) -> int:
    """One statement on a connection of its own, committed: what the file holds, and what changes it from any thread."""
    other = sqlite3.connect(tmp_path / "wr.db", timeout=5)
    try:
        row = other.execute(sql, values).fetchone()
        other.commit()
        return row[0] if row else 0
    finally:
        other.close()


async def _turns() -> None:
    """Twenty turns of the event loop: a cancelled task that waits for nothing else has ended by then."""
    for _ in range(20):
        await asyncio.sleep(0)


async def _drain(work: asyncio.Task[Any], gate: asyncio.Event | threading.Event) -> None:
    """Open the gate that holds ``work`` and see it end, also when the test failed before it cancelled it."""
    gate.set()
    await asyncio.wait({work}, timeout=GUARD)
    work.cancel()  # nothing to a task that has ended
    await asyncio.gather(work, return_exceptions=True)


async def test_pruning_runs_when_it_is_due_across_several_short_sessions(tmp_path: Path, ship_time: _ShipTime) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=8)  # a new ship: its first pass finds nothing and is not held
    old = await _thread(wr, "Old", days_old=10)
    seen = []
    for _ in range(3):  # they end 16, 24 and 32 hours after the first start
        await _close(wr)
        wr = await _ward_room(tmp_path)
        await _session(wr, archive, ship_time, hours=8)
        seen.append(await wr.get_thread(old) is None)
    assert seen == [False, False, True]
    assert len(list(archive.glob("ward_room_archive_*.jsonl"))) == 1


async def test_a_pass_that_fails_is_not_recorded_and_runs_at_the_next_start(
    tmp_path: Path, ship_time: _ShipTime,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=1)
    old = await _thread(wr, "Old", days_old=10)
    before = await _last_pass(wr)
    ship_time.at += 30 * HOUR
    reached: list[int] = []

    def broken(_path: str, records: list[dict]) -> None:
        reached.append(len(records))
        raise OSError("the disk is full")

    wr._threads._write_archive_sync = broken
    await _session(wr, archive, ship_time, hours=1)
    assert reached == [1], "the pass came to the failing writer, once"
    assert (await wr.get_thread(old) is not None, await _last_pass(wr)) == (True, before)
    await _close(wr)
    wr = await _ward_room(tmp_path)
    await _session(wr, archive, ship_time, hours=1)
    assert (await wr.get_thread(old) is None, await _last_pass(wr) != before) == (True, True)


async def test_a_ship_with_a_backlog_holds_its_first_pass_and_logs_the_report(
    tmp_path: Path, ship_time: _ShipTime, caplog: pytest.LogCaptureFixture,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    old = [await _thread(wr, f"Old {i}", days_old=40) for i in range(2)]
    with caplog.at_level(logging.WARNING, logger="probos.ward_room.threads"):
        await _session(wr, archive, ship_time, hours=1)
    assert any("held for the Captain; it would move 2 threads" in r.getMessage() for r in caplog.records)
    assert [await wr.get_thread(t) is not None for t in old] == [True, True]
    assert (archive.exists(), await _last_pass(wr)) == (False, None)


async def test_the_captain_approves_the_first_pass_by_number_and_later_passes_need_no_approval(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    config = WardRoomConfig(enabled=True)
    await _attach(wr, tmp_path / "ward_room_archive")
    old = [await _thread(wr, f"Old {i}", days_old=40) for i in range(2)]
    app = FastAPI()
    app.include_router(wardroom_admin.router)
    ship = SimpleNamespace(ward_room=wr, config=SimpleNamespace(ward_room=config), _data_dir=tmp_path)
    app.dependency_overrides[get_runtime] = lambda: ship
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://ship") as client:
        for body in (None, {"approve_up_to": 1}):
            answer = await client.post("/api/ward-room/prune", json=body)
            assert (answer.status_code, answer.json().get("status")) == (409, "held"), body
            assert answer.json()["report"]["threads"] == 2
        assert [await wr.get_thread(t) is not None for t in old] == [True, True]
        report = (await client.get("/api/ward-room/prune-report")).json()
        assert (report["held"], report["threads"]) == (True, 2)
        approved = await client.post("/api/ward-room/prune", json={"approve_up_to": report["threads"]})
        assert (approved.status_code, approved.json()["threads_pruned"]) == (200, 2)
        await _thread(wr, "Later", days_old=40)
        later = await client.post("/api/ward-room/prune")
        assert (later.status_code, later.json()["threads_pruned"]) == (200, 1)


async def test_the_report_says_what_the_pass_then_writes_and_changes_nothing(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    earlier = archive / "ward_room_archive_2026-07.jsonl"
    earlier.write_bytes(b"{}\n")
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    await _thread(wr, "First", days_old=50, replies=2)
    second = await _thread(wr, "Second", days_old=40, replies=1)
    await wr.endorse(second, "thread", LAFORGE, "down")
    changes = wr._db.total_changes
    report = await wr.prune_report()
    assert wr._db.total_changes == changes
    assert (report["threads"], report["posts"], report["endorsements"]) == (2, 3, 1)
    assert (report["archive_files"], report["archive_bytes"]) == (1, 3)
    assert report["threads_by_channel_type"] == {"department": 2}
    result = await wr.run_prune(approve_up_to=2)
    assert (result["threads_pruned"], result["posts_pruned"], result["endorsements_pruned"]) == (2, 3, 1)
    written = sum(p.stat().st_size for p in archive.glob("*.jsonl")) - 3
    assert abs(written - report["archive_bytes_added"]) <= 2 * 10  # pruned_at's digits may differ in each record


@pytest.mark.parametrize("reported", [0, 1])
async def test_a_thread_that_ages_after_the_report_waits_for_the_next_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ship_time: _ShipTime, reported: int,
) -> None:
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    old = [await _thread(wr, "Old", days_old=40) for _ in range(reported)]
    later = await _thread(wr, "Later", days_old=6.5)
    size = threads_module._archive_size

    def a_day_later(archive_dir: Any) -> tuple[int, int]:
        ship_time.at += DAY  # the report has read its threads by now, and "Later" passes its limit
        return size(archive_dir)

    monkeypatch.setattr(threads_module, "_archive_size", a_day_later)
    result = await wr.run_prune(approve_up_to=reported or None)
    assert (result["status"], result["threads_pruned"]) == ("completed", reported)
    assert [await wr.get_thread(t) for t in old] == [None] * reported
    assert await wr.get_thread(later) is not None
    assert (await wr.run_prune())["threads_pruned"] == 1


@pytest.mark.parametrize("change", ["voted", "pinned"])
async def test_a_thread_that_the_rules_keep_by_then_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str,
) -> None:
    """Voted up after the report (kept for 30 days then), or pinned while the archive is written."""
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Wanted", days_old=10)
    size, write = threads_module._archive_size, wr._threads._write_archive_sync

    def voted(archive_dir: Any) -> tuple[int, int]:
        _elsewhere(tmp_path, "UPDATE threads SET net_score = 1 WHERE id = ?", thread)
        return size(archive_dir)

    def pinned(path: str, records: list[dict]) -> None:
        write(path, records)
        _elsewhere(tmp_path, "UPDATE threads SET pinned = 1 WHERE id = ?", thread)

    if change == "voted":
        monkeypatch.setattr(threads_module, "_archive_size", voted)
    else:
        wr._threads._write_archive_sync = pinned
    result = await wr.run_prune(approve_up_to=1)
    assert (result["threads_pruned"], await wr.get_thread(thread) is not None) == (0, True)


async def test_a_cancelled_pass_ends_the_batch_at_work_before_it_ends(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    thread = await _thread(wr, "Old", days_old=40)
    loop, entered, release = asyncio.get_running_loop(), asyncio.Event(), threading.Event()
    write = wr._threads._write_archive_sync

    def slow(path: str, records: list[dict]) -> None:
        loop.call_soon_threadsafe(entered.set)
        release.wait(GUARD)
        write(path, records)

    wr._threads._write_archive_sync = slow
    work = asyncio.create_task(wr.run_prune(approve_up_to=1))
    try:
        await asyncio.wait_for(entered.wait(), GUARD)
        work.cancel()
        await _turns()
        assert not work.done(), "the pass ended, and freed its lock, while its archive write went on"
    finally:
        await _drain(work, release)
    assert work.cancelled()
    assert (await wr.get_thread(thread), await _last_pass(wr)) == (None, None)
    assert (await wr.run_prune())["status"] == "completed"


@pytest.mark.parametrize("commit", [1, 2], ids=["delete", "completion"])
async def test_a_cancel_between_a_write_and_its_commit_leaves_nothing_uncommitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, commit: int,
) -> None:
    """The first commit of a pass is its batch's, the second its stored time. Both are read from the file."""
    wr = await _ward_room(tmp_path)
    await _attach(wr, tmp_path / "ward_room_archive")
    await _thread(wr, "Old", days_old=40)
    entered, release, commits = asyncio.Event(), asyncio.Event(), []
    real = wr._db.commit

    async def held() -> None:
        commits.append(len(commits) + 1)
        if commits[-1] == commit:
            entered.set()
            await release.wait()
        await real()

    monkeypatch.setattr(wr._db, "commit", held)
    work = asyncio.create_task(wr.run_prune(approve_up_to=1))
    try:
        await asyncio.wait_for(entered.wait(), GUARD)
        work.cancel()
        await _turns()
    finally:
        await _drain(work, release)
    assert work.cancelled()
    assert _elsewhere(tmp_path, "SELECT COUNT(*) FROM threads") == 0
    assert _elsewhere(tmp_path, "SELECT COUNT(*) FROM prune_state") == commit - 1


async def test_a_thread_does_not_age_while_the_ship_is_off(tmp_path: Path) -> None:
    clock = await _clock(time.time, stopped=time.time() - 10 * DAY)
    wr = await _ward_room(tmp_path, vessel_clock=clock)
    await _thread(wr, "Last session", days_old=11)  # one day the ship ran
    await _thread(wr, "Old", days_old=18)  # eight
    assert await wr.count_pruneable(retention_days=7) == 1


async def test_without_a_loaded_ledger_no_thread_moves(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path, vessel_clock=VesselClock())
    await _attach(wr, tmp_path / "ward_room_archive")
    old = await _thread(wr, "Old", days_old=40)
    assert await wr.run_prune(approve_up_to=10) == {"status": "unavailable"}
    assert (await wr.get_thread(old) is not None, await _last_pass(wr)) == (True, None)


async def test_a_backlog_above_sqlites_variable_limit_is_archived_once_and_deleted(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    threads = [await _thread(wr, f"Long {i}", days_old=40) for i in range(3)]
    await wr._db.executemany(
        "INSERT INTO posts (id, thread_id, author_id, body, created_at) VALUES (?, ?, 'a', 'b', 1.0)",
        [(str(uuid.uuid4()), thread, ) for thread in threads for _ in range(250)],
    )
    await wr._db.commit()
    await wr._db._execute(wr._db._conn.setlimit, sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 600)
    path = tmp_path / "ward_room_archive_2026-12.jsonl"
    result = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (result["threads_pruned"], result["posts_pruned"]) == (3, 750)
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert sorted(r["thread_id"] for r in records) == sorted(threads)
    assert [len(r["posts"]) for r in records] == [250, 250, 250]


async def test_a_thread_archived_twice_after_a_failed_delete_is_found_once_with_its_posts(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Twice", days_old=40, replies=2)
    path = archive / "ward_room_archive_2026-12.jsonl"
    await wr._db.execute(
        "CREATE TEMP TRIGGER no_room BEFORE DELETE ON threads BEGIN SELECT RAISE(ABORT, 'the disk is full'); END"
    )
    with pytest.raises(sqlite3.DatabaseError, match="the disk is full"):
        await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    live = await wr.lookup_record(FORGE, thread)
    assert (live.matches[0].candidate.source, live.matches[0].candidate.post_count) == (SOURCE_LIVE, 2)
    assert not wr._db.in_transaction, "a pass that fails leaves no open transaction to the next writer"
    await wr._db.execute("DROP TRIGGER no_room")
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    copies = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [len(copy["posts"]) for copy in copies] == [2, 2], "premise: two copies"
    left_before_bf1180 = {**copies[1], "posts": [], "pruned_at": copies[1]["pruned_at"] + 1}
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(left_before_bf1180) + "\n")
    result = await wr.lookup_record(FORGE, thread)
    assert result.outcome == LOOKUP_FOUND
    assert result.matches[0].candidate.post_count == 2


async def test_the_archive_keeps_the_votes_the_reply_order_and_the_deletion(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Whole", days_old=40)
    first = await wr.create_post(thread, LAFORGE, "a remark that was removed", author_callsign="LaForge")
    answer = await wr.create_post(thread, FORGE, "an answer", parent_id=first.id, author_callsign="Forge")
    await wr.edit_post(answer.id, FORGE, "an edited answer")
    await wr.endorse(answer.id, "post", LAFORGE, "up")
    await wr._db.execute(
        "UPDATE posts SET deleted = 1, delete_reason = 'off topic', deleted_by = 'captain' WHERE id = ?", (first.id,),
    )
    await wr._db.execute("UPDATE threads SET last_activity = ? WHERE id = ?", (time.time() - 40 * DAY, thread))
    await wr._db.commit()
    path = archive / "ward_room_archive_2026-12.jsonl"
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    record = json.loads(path.read_text(encoding="utf-8"))
    posts = {post["id"]: post for post in record["posts"]}
    assert (posts[answer.id]["parent_id"], posts[answer.id]["edited_at"] is not None) == (first.id, True)
    assert (posts[first.id]["deleted"], posts[first.id]["deleted_by"]) == (1, "captain")
    votes = [(e["target_id"], e["voter_id"], e["direction"]) for e in record["endorsements"]]
    assert votes == [(answer.id, LAFORGE, "up")]
    shown = render_lookup(await wr.lookup_record(FORGE, thread))
    assert "[deleted: off topic]" in shown and "a remark that was removed" not in shown
    not_in_the_record = {}
    for table, held in (("threads", record), ("posts", posts[answer.id]), ("endorsements", record["endorsements"][0])):
        async with wr._db.execute(f"PRAGMA table_info({table})") as cursor:
            not_in_the_record[table] = {row[1] async for row in cursor} - set(held)
        assert _elsewhere(tmp_path, f"SELECT COUNT(*) FROM {table}") == 0, table
    # Held under another name (thread_id, endorsement_id), and the thread a post is listed under.
    assert not_in_the_record == {"threads": {"id"}, "posts": {"thread_id"}, "endorsements": {"id"}}


_VOTE = (
    "INSERT INTO endorsements (id, target_id, target_type, voter_id, direction, created_at) "
    "SELECT ?, id, 'post', ?, ?, created_at + ? FROM posts WHERE thread_id = ?"
)
_LATE = {  # what happens to the thread -> its one statement, and then its replies and votes
    "reply": (
        "INSERT INTO posts (id, thread_id, author_id, body, created_at) VALUES ('late', ?, 'a', 'late', 4e9)",
        ["Waking reply 0", "late"], ["down", "up"],
    ),
    "edit": (
        "UPDATE posts SET body = 'edited', edited_at = created_at + 9 WHERE thread_id = ?", ["edited"], ["down", "up"],
    ),
    "unvote": (
        "DELETE FROM endorsements WHERE voter_id = 'v1' AND target_id IN (SELECT id FROM posts WHERE thread_id = ?)",
        ["Waking reply 0"], ["up"],
    ),
    "flip": (
        "UPDATE endorsements SET direction = 'up', created_at = created_at + 9 "
        "WHERE voter_id = 'v1' AND target_id IN (SELECT id FROM posts WHERE thread_id = ?)",
        ["Waking reply 0"], ["up", "up"],
    ),
}


@pytest.mark.parametrize("change", list(_LATE))
async def test_a_thread_that_changes_while_it_is_archived_stays_whole_until_a_later_pass(
    tmp_path: Path, ship_time: _ShipTime, change: str,
) -> None:
    archive = tmp_path / "ward_room_archive"
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Waking", days_old=40, replies=1)
    _elsewhere(tmp_path, _VOTE, "e1", "v1", "down", 1.0, thread)
    _elsewhere(tmp_path, _VOTE, "e2", "v2", "up", 2.0, thread)
    path = archive / "ward_room_archive_2026-12.jsonl"
    statement, replies, votes = _LATE[change]
    write = wr._threads._write_archive_sync

    def write_then_change(archive_path: str, records: list[dict]) -> None:
        write(archive_path, records)
        _elsewhere(tmp_path, statement, thread)

    async def looked_up() -> list[str]:
        return [post.body for post in (await wr.lookup_record(FORGE, thread)).matches[0].candidate.posts]

    wr._threads._write_archive_sync = write_then_change
    first = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (first["threads_pruned"], await looked_up()) == (0, replies)
    wr._threads._write_archive_sync = write
    ship_time.at += HOUR
    second = await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (second["threads_pruned"], await wr.get_thread(thread), await looked_up()) == (1, None, replies)
    copies = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(copies) == 2 and sorted(vote["direction"] for vote in copies[1]["endorsements"]) == votes


async def test_a_torn_last_line_does_not_swallow_the_next_record(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    path = archive / "ward_room_archive_2026-12.jsonl"
    path.write_bytes(b'{"thread_id": "torn')
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "After the tear", days_old=40)
    await wr.prune_old_threads(retention_days=7, archive_path=str(path))
    assert (await wr.lookup_record(FORGE, thread)).outcome == LOOKUP_FOUND


async def test_the_lookup_reaches_a_record_behind_65_mib_of_newer_archive(tmp_path: Path) -> None:
    archive = tmp_path / "ward_room_archive"
    archive.mkdir()
    wr = await _ward_room(tmp_path)
    await _attach(wr, archive)
    thread = await _thread(wr, "Long ago", days_old=40)
    await wr.prune_old_threads(retention_days=7, archive_path=str(archive / "ward_room_archive_2026-07.jsonl"))
    other = {"thread_id": "another-thread", "channel_id": "c", "posts": [], "body": "x" * (1024 * 1024)}
    line = (json.dumps(other) + "\n").encode("ascii")  # a whole record, which the scan reads and passes over
    with open(archive / "ward_room_archive_2026-12.jsonl", "wb") as handle:
        for _ in range(65):
            handle.write(line)
    result = await wr.lookup_record(FORGE, thread)
    assert (result.outcome, result.complete) == (LOOKUP_FOUND, True)


async def test_a_started_ship_gives_its_ward_room_the_running_clock(tmp_path: Path) -> None:
    runtime = ProbOSRuntime(
        config=lifecycle_config(tmp_path, zero_grace=True), data_dir=tmp_path / "data", llm_client=MockLLMClient(),
    )
    await runtime.start()
    try:
        assert runtime.vessel_clock is not None and runtime.vessel_clock.ready
        assert runtime.ward_room._threads._vessel_clock is runtime.vessel_clock
    finally:
        await runtime.stop()
