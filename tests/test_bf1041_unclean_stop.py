"""BF-1041 (#2068): after an unclean stop the stasis record says so and bounds its Duration.

The vessel clock keeps one vessel_run row. start() sets it to running; only a stop() that saves its
final mark sets it to stopped clean, in the same commit, and shutdown() stops the clock after the
working-memory freeze. The next boot reads the row into the boot interval's ``stop``. The warm-boot
record and the All Hands post add the Stop text only when it is "unclean", and the warm-boot orientation
then leaves out its two sentences that the memories are unchanged. Every store lives under tmp_path and
every wall time is a constant epoch, so no test waits on real time.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.orientation import (
    CognitiveArchitectureManifest,
    OrientationContext,
    OrientationService,
    stasis_recovery_announcement,
    stasis_stop_note,
)
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.finalize import _orient_crew_after_stasis
from probos.startup.shutdown import shutdown
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock

B0 = 1_800_000_000.0  # a constant wall epoch on a whole second, so every expected stamp is exact
HOUR = 3600.0
_PHASE_FOUR_LOG = "probos.startup.cognitive_services"

# The ledger schema before BF-1041: the two BF-1018 tables, no vessel_run table.
_LEGACY_SCHEMA = """
CREATE TABLE stasis_interval (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_wall REAL NOT NULL,
    end_wall REAL NOT NULL,
    source TEXT NOT NULL,
    heartbeat_wall REAL,
    session_shutdown_wall REAL,
    recorded_at REAL NOT NULL
);
CREATE TABLE vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
"""


class _Wall:
    """A settable wall clock. ``crashed`` makes each read raise, as in a process that died."""

    def __init__(self, t: float) -> None:
        self.t = t
        self.crashed = False

    def __call__(self) -> float:
        if self.crashed:
            raise RuntimeError("BF-1041 test: the process is gone")
        return self.t


class _CrewMember:
    """A crew agent as the warm-boot loop reads it (the shape tests/test_bf1033_stasis_record_one_instant.py uses)."""

    agent_type = "counselor"
    id = "counselor-0"
    sovereign_id = None
    callsign = "Troi"

    def __init__(self) -> None:
        self.orientation_text = ""

    def set_orientation(self, rendered: str, ctx: Any) -> None:
        self.orientation_text = rendered


def _stamp(wall_s: float) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _execute(db: Path, sql: str, params: tuple = ()) -> None:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def _legacy_ledger(db: Path, last_alive: float) -> None:
    """A ledger written before BF-1041: the two BF-1018 tables and a last-alive mark."""
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        conn.executescript(_LEGACY_SCHEMA)
        conn.execute("INSERT INTO vessel_alive (id, last_alive_wall) VALUES (1, ?)", (last_alive,))
        conn.commit()
    finally:
        conn.close()


def _record(tmp_path: Path, shutdown_wall: float) -> None:
    """The session record shutdown() writes first, at the start of a stop."""
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": shutdown_wall}))


async def _clean_run(ledger: Path, started: float, stopped: float) -> None:
    """A run that started the clock at ``started`` and stopped cleanly at ``stopped``."""
    wall = _Wall(started)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    wall.t = stopped
    await clock.stop()


async def _killed_run(ledger: Path, started: float, last_beat: float) -> None:
    """A run that started the clock at ``started``, saved a heartbeat at ``last_beat`` and died."""
    wall = _Wall(started)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    _execute(ledger, "UPDATE vessel_alive SET last_alive_wall = ?", (last_beat,))  # its last heartbeat
    wall.crashed = True  # the process dies: stop() cannot read the time, so it saves no final mark
    await clock.stop()  # only releases the handle the dead process would have dropped


async def _phase_four(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Any, wall: _Wall) -> Any:
    """Phase 4 alone, with the Ship's Archive off, its wall reads on ``wall`` (as in the BF-1033 tests)."""
    monkeypatch.setattr(
        "probos.startup.cognitive_services.time",
        SimpleNamespace(time=wall, perf_counter=time.perf_counter),
    )
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    return await init_cognitive_services(
        config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
        trust_network=object(), hebbian_router=object(), episodic_memory=None, intent_bus=object(),
        working_memory=object(), event_log=object(), workflow_cache=object(), qa_reports={},
        submit_intent_with_consensus_fn=lambda *args, **kwargs: None,
        register_designed_agent_fn=lambda *args, **kwargs: None,
        unregister_designed_agent_fn=lambda *args, **kwargs: None,
        create_designed_pool_fn=lambda *args, **kwargs: None,
        set_probationary_trust_fn=lambda *args, **kwargs: None,
        add_skill_to_agents_fn=lambda *args, **kwargs: None,
        create_pool_fn=lambda *args, **kwargs: None,
        vessel_clock=clock,
    )


async def _rendered_record(result: Any) -> str:
    """Finalize's warm-boot orientation for one crew member, from the fields Phase 4 gives the runtime."""
    crew = _CrewMember()
    runtime = SimpleNamespace(
        _orientation_service=OrientationService(config=SystemConfig()),
        registry=SimpleNamespace(all=lambda: [crew]),
        ontology=None,
        episodic_memory=None,
        trust_network=None,
        callsign_registry=None,
        _lifecycle_state=result.lifecycle_state,
        _previous_session=result.previous_session,
        _stasis_duration=result.stasis_duration,
        _stasis_interval=result.stasis_interval,
    )
    assert await _orient_crew_after_stasis(runtime=runtime) == 1
    return crew.orientation_text


async def _boot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, resume_wall: float) -> tuple[Any, str]:
    """Phase 4 at ``resume_wall`` on the ledger under tmp_path, then the record finalize renders from it."""
    wall = _Wall(resume_wall)
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        text = await _rendered_record(result) if result.lifecycle_state == "stasis_recovery" else ""
    finally:
        await clock.stop()
    return result, text


async def test_after_a_clean_stop_the_record_and_the_post_read_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    final_mark = B0 + 5 * HOUR + 10.0
    await _clean_run(ledger, B0, final_mark)
    _record(tmp_path, B0 + 5 * HOUR)  # written at the start of that stop, before the clock's final mark
    resume = final_mark + HOUR
    result, text = await _boot(tmp_path, monkeypatch, resume)
    assert result.stasis_interval == StasisInterval(final_mark, resume, "heartbeat")
    assert result.stasis_interval.stop == "clean"
    assert (
        "  Duration: 1h 0m (3600 s)\n"
        f"  Shutdown: {_stamp(final_mark)} (the last moment the vessel was known to be running)\n"
        f"  Resume: {_stamp(resume)} (when the stasis ended, early in boot; Duration is Resume minus Shutdown)\n"
        "\n"
        "Your identity and memories are intact"
    ) in text
    assert "Stop:" not in text
    assert stasis_recovery_announcement(result.stasis_interval) == (
        "All hands: The ship has returned from stasis. Stasis duration: 1h 0m. "
        f"Stasis began: {_stamp(final_mark)}; ended: {_stamp(resume)}. "
        "All crew identities and memories are intact. Resume normal operations."
    )
    assert "BF-1041: the previous stop was clean" in caplog.text


async def test_a_hard_kill_after_a_newer_heartbeat_reads_unclean_and_bounds_the_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """The issue's case: the session record of the clean stop before the crashed run, and a newer heartbeat."""
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _clean_run(ledger, B0, B0 + HOUR)
    _record(tmp_path, B0 + HOUR - 5.0)  # the clean stop's record; the crashed run never rewrites it
    last_beat = B0 + 8 * HOUR
    await _killed_run(ledger, B0 + 2 * HOUR, last_beat)
    resume = last_beat + HOUR + 0.4
    result, text = await _boot(tmp_path, monkeypatch, resume)
    interval = result.stasis_interval
    assert interval == StasisInterval(last_beat, resume, "heartbeat")  # not from the stale record
    assert (interval.stop, interval.heartbeat_seconds) == ("unclean", 60.0)
    assert result.stasis_duration == pytest.approx(HOUR + 0.4)
    assert f"  Shutdown: {_stamp(last_beat)} (the last moment the vessel was known to be running)" in text
    assert "  Duration: 1h 0m (3600 s)\n" in text
    assert (
        "  Stop: unclean. The previous session did not complete its shutdown (a crash, a kill, a power loss, "
        "or a shutdown cut short). The vessel stopped after the last moment it was known to be running, "
        "within 60 s of it if its heartbeat kept time, so the true stasis is between about 3540 s and 3600 s. "
    ) in text
    assert "working-memory freeze may not have run" in text
    post = stasis_recovery_announcement(interval)
    assert f"Stasis began: {_stamp(last_beat)}; ended: {_stamp(resume)}. Stop: unclean. " in post
    assert "memories are intact" not in post and post.endswith("Resume normal operations.")
    assert any(
        record.levelno == logging.WARNING and "BF-1041: the previous stop was unclean" in record.getMessage()
        for record in caplog.records
    )


async def test_a_stop_cut_short_after_the_session_record_reads_unclean_from_the_record_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """shutdown() writes session_last.json first; a stop that ends before the clock's step (the 10 s
    bound, a kill) leaves the run marked running, and the stasis starts at the later record."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    last_beat = B0 + 2 * HOUR
    await _killed_run(ledger, B0, last_beat)
    stop_began = last_beat + 30.0
    _record(tmp_path, stop_began)
    resume = stop_began + 600.0
    result, text = await _boot(tmp_path, monkeypatch, resume)
    assert result.stasis_interval == StasisInterval(stop_began, resume, "session_record")
    assert result.stasis_interval.stop == "unclean"
    assert "  Duration: 10m 0s (600 s)\n" in text
    assert "so the true stasis is between about 540 s and 600 s." in text


async def test_a_first_boot_records_no_stasis_and_marks_this_run_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
    finally:
        await clock.stop()
    assert result.lifecycle_state == "first_boot"
    assert result.stasis_interval is None and result.stasis_duration == 0.0
    assert stasis_stop_note(result.stasis_interval) == ""
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]


async def test_a_ledger_from_before_bf1041_reads_unrecorded_never_unclean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    _legacy_ledger(ledger, B0 + HOUR)
    _record(tmp_path, B0 + HOUR - 3.0)
    result, text = await _boot(tmp_path, monkeypatch, B0 + 2 * HOUR)
    assert result.stasis_interval == StasisInterval(B0 + HOUR, B0 + 2 * HOUR, "heartbeat")
    assert result.stasis_interval.stop == "unrecorded"
    assert "Stop:" not in text and "(3600 s)" in text
    assert "BF-1041: the previous stop was unrecorded" in caplog.text
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]  # the table was added; this run stopped clean


async def test_a_heartbeat_leaves_the_run_running_and_only_a_completed_stop_marks_it_clean(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    try:
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
        wall.t = B0 + 60.0
        await clock._write_mark()  # what one heartbeat writes
        assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0 + 60.0,)]
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
    finally:
        wall.t = B0 + 90.0
        await clock.stop()
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0 + 90.0,)]
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]
    wall.t = B0 + 150.0
    resumed = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        assert (await resumed.start()).stop == "clean"
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]  # the new run is running
    finally:
        await resumed.stop()


async def test_a_final_mark_whose_clean_stop_cannot_be_saved_saves_neither(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    _execute(ledger, "DROP TABLE vessel_run")  # the clean-stop write will fail
    wall.t = B0 + 90.0
    await clock.stop()  # logs the failed write and releases the handle
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]  # the final mark was not saved either


def test_shutdown_stops_the_vessel_clock_after_the_working_memory_freeze_and_before_the_pools() -> None:
    source = inspect.getsource(shutdown)
    assert source.count('steps("vessel clock stop"') == 1
    # BF-1047 slice 2a (#2106): the freeze and its line moved into a helper that shutdown() calls twice. The clean
    # mark must follow the last of the two writes.
    freeze = source.index("await _freeze_working_memory(runtime, rollback=rollback, early=False)")
    clock_stop = source.index('steps("vessel clock stop"')
    pools = source.index('steps("pools stop and intent bus drain")')
    assert freeze < clock_stop < pools


@pytest.mark.parametrize(
    ("stop", "seconds", "period", "expected"),
    [
        pytest.param("clean", 20.0, 60.0, "", id="clean"),
        pytest.param("unrecorded", 20.0, 60.0, "", id="unrecorded"),
        pytest.param(
            "unclean", 20.0, 60.0,
            "within 60 s of it if its heartbeat kept time, so the true stasis is between about 0 s and 20 s.",
            id="unclean-shorter-than-one-period",
        ),
        pytest.param(
            "unclean", 700.0, 30.5,
            "within 31 s of it if its heartbeat kept time, so the true stasis is between about 669 s and 700 s.",
            id="unclean-period-not-sixty",
        ),
    ],
)
def test_the_stop_note_is_only_for_an_unclean_stop_and_bounds_the_true_stasis(
    stop: str, seconds: float, period: float, expected: str,
) -> None:
    interval = StasisInterval(B0, B0 + seconds, "heartbeat", stop=stop, heartbeat_seconds=period)
    note = stasis_stop_note(interval)
    if not expected:
        assert note == ""
        assert "All crew identities and memories are intact. " in stasis_recovery_announcement(interval)
    else:
        assert note.startswith("unclean. ") and expected in note
        assert f"Stop: {note} Resume normal operations." in stasis_recovery_announcement(interval)
    assert stasis_stop_note(None) == ""


@pytest.mark.parametrize("stop", ["clean", "unclean"])
def test_an_unclean_warm_boot_orientation_leaves_out_the_promise_that_the_memories_are_unchanged(stop: str) -> None:
    interval = StasisInterval(B0, B0 + 600.0, "heartbeat", stop=stop, heartbeat_seconds=60.0)
    ctx = OrientationContext(
        callsign="Troi", post="Counselor", department="Medical", lifecycle_state="stasis_recovery",
        stasis_duration_seconds=600.0, stasis_shutdown_utc=_stamp(B0), stasis_resume_utc=_stamp(B0 + 600.0),
        stasis_stop_note=stasis_stop_note(interval), episodic_memory_count=7, manifest=CognitiveArchitectureManifest(),
    )
    text = OrientationService(config=SystemConfig()).render_warm_boot_orientation(ctx)
    assert "You have 7 episodic memories from before stasis." in text
    if stop == "unclean":
        assert "Your identity is intact \u2014 you are still Troi, Counselor in Medical." in text
        assert "- Nothing processed during your stasis.\n" in text
        assert "memories are intact" not in text and "exactly as they were" not in text
    else:
        assert "Your identity and memories are intact \u2014 you are still Troi, Counselor in Medical." in text
        assert "- Nothing processed during your stasis \u2014 memories are exactly as they were.\n" in text


@pytest.mark.parametrize(
    ("held", "last_mark", "stopped_clean", "next_boot"),
    [
        pytest.param("UPDATE vessel_run", B0, 0, "unclean", id="cancelled-before-the-commit-starts"),
        pytest.param("COMMIT", B0 + 90.0, 1, "clean", id="cancelled-while-the-commit-runs"),
    ],
)
async def test_a_stop_cancelled_while_its_final_write_runs_saves_the_mark_and_the_flag_together_or_neither(
    tmp_path: Path, held: str, last_mark: float, stopped_clean: int, next_boot: str,
) -> None:
    """stop() writes the final mark and the clean flag in one commit. A cancellation that lands before the
    COMMIT is submitted rolls both back; one that lands after it is submitted, queued or running, does not
    stop it, and both are saved: aiosqlite runs each call in submission order on one worker thread, and the
    close stop() queues next runs after the COMMIT. The worker is held at the statement named by ``held``
    (before submission: the flag update; after it: the COMMIT, running) while the task is cancelled. The
    queued-not-started state differs from the running one only by its place in that FIFO queue."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    reached = threading.Event()
    released = threading.Event()

    def hold(statement: str) -> None:  # called on the SQLite worker thread as each statement starts
        if statement.startswith(held) and not reached.is_set():
            reached.set()
            released.wait(15)

    await clock._db.set_trace_callback(hold)
    wall.t = B0 + 90.0
    stopping = asyncio.create_task(clock.stop())
    try:
        assert await asyncio.to_thread(reached.wait, 10), f"the worker never reached {held!r}"
        stopping.cancel()
        await asyncio.sleep(0)  # the cancellation reaches stop(), which releases its handle; the worker stays held
    finally:
        released.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(stopping, 10)
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_mark,)]
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(stopped_clean,)]
    wall.t = B0 + 600.0
    resumed = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        assert (await resumed.start()).stop == next_boot
    finally:
        await resumed.stop()
