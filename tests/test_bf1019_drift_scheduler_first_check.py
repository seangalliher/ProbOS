"""BF-1019 (#1930): the crew-wide drift check keeps its last run across restarts and reports its state.

``DriftScheduler`` slept a whole interval before its first look and kept the last check's time in
memory only, so a vessel restarted more often than the interval never ran a check. These tests drive
the real scheduler loop with a fake wall clock and a fake sleep, a real ``QualificationStore`` on a
temporary path and, for a stasis, a real ``VesselClock`` ledger. No test sleeps on the real clock and
no test calls an LLM.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import sqlite3
from contextlib import closing
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from rich.console import Console

from probos.agents.medical.vitals_monitor import VitalsMonitorAgent
from probos.cognitive.drift_detector import DriftScheduler
from probos.cognitive.qualification import QualificationStore
from probos.config import QualificationConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.substrate.vessel_clock import VesselClock
from probos.types import AgentState
from tests.test_medical_team import _MockPool, _MockRuntime

INTERVAL = 1000.0
SETTLE = 10.0
_LOGGER = "probos.cognitive.drift_detector"
_REPO = Path(__file__).resolve().parents[1]


def _config(**overrides: Any) -> QualificationConfig:
    """A one-tier check every 1000 s with a 10 s settling delay and automatic runs on."""
    values: dict[str, Any] = {
        "drift_check_interval_seconds": INTERVAL,
        "drift_check_settle_seconds": SETTLE,
        "drift_check_tiers": [1],
        "drift_check_auto_run": True,
    }
    values.update(overrides)
    return QualificationConfig(**values)


class _Harness:
    """One Tier 1 test; records each per-agent run a crew-wide check makes."""

    def __init__(self) -> None:
        self.registered_tests = {"probe_t1": SimpleNamespace(tier=1)}
        self.tier_runs: list[tuple[str, int]] = []

    async def run_tier(self, agent_id: str, tier: int, runtime: Any) -> list:
        self.tier_runs.append((agent_id, tier))
        return []

    async def run_collective(self, tier: int, runtime: Any) -> list:
        return []


class _HeldHarness(_Harness):
    """A harness whose tier runs wait on ``release``, so a test can hold a check in flight."""

    def __init__(self) -> None:
        super().__init__()
        self.release = asyncio.Event()

    async def run_tier(self, agent_id: str, tier: int, runtime: Any) -> list:
        self.tier_runs.append((agent_id, tier))
        await self.release.wait()
        return []


class _Detector:
    """Reports no drift; raises on the analysis calls numbered in ``fail_calls`` (1-based)."""

    def __init__(self, fail_calls: tuple[int, ...] = ()) -> None:
        self.calls = 0
        self.fail_calls = fail_calls

    async def analyze_all_agents(self, agent_ids: list[str], test_names: list[str]) -> list:
        self.calls += 1
        if self.calls in self.fail_calls:
            raise RuntimeError("analysis failed")
        return []


class _Runtime:
    """What the scheduler reads from the runtime: ``pools``, ``registry`` and ``is_cold_start``.

    One crew agent, registered from wall time ``crew_from``; the fresh-start window lasts until
    ``cold_until``.
    """

    def __init__(self, now: list[float], *, cold_until: float = 0.0, crew_from: float = 0.0) -> None:
        self._now = now
        self._cold_until = cold_until
        self._crew_from = crew_from
        agent = SimpleNamespace(id="agent-1", agent_type="counselor")
        self.registry = SimpleNamespace(get=lambda agent_id: agent if agent_id == "agent-1" else None)

    @property
    def pools(self) -> dict[str, Any]:
        healthy = ["agent-1"] if self._now[0] >= self._crew_from else []
        return {"bridge": SimpleNamespace(healthy_agents=healthy)}

    @property
    def is_cold_start(self) -> bool:
        return self._now[0] < self._cold_until


class _Boot:
    """One process lifetime that ends at wall time ``end``.

    Each sleep moves the fake wall clock forward by its length. A sleep that would pass ``end``
    sets the clock to ``end`` and waits until ``stop()`` cancels it.
    """

    def __init__(self, now: list[float], end: float) -> None:
        self.now = now
        self.end = end
        self.delays: list[float] = []
        self.parked = asyncio.Event()

    async def sleep(self, seconds: float) -> None:
        self.delays.append(seconds)
        if self.now[0] + seconds > self.end:
            self.now[0] = self.end
            self.parked.set()
            await asyncio.Event().wait()
        self.now[0] += seconds


class _UnreadableStore:
    """``last_drift_check`` raises while the wall clock is before ``readable_from``; records in memory."""

    def __init__(self, now: list[float], readable_from: float) -> None:
        self._now = now
        self._readable_from = readable_from
        self.recorded: list[tuple[float, str, int]] = []

    async def last_drift_check(self) -> float | None:
        if self._now[0] < self._readable_from:
            raise OSError("database is locked")
        return None

    async def record_drift_check(self, finished_at: float, *, run_kind: str, agent_count: int) -> None:
        self.recorded.append((finished_at, run_kind, agent_count))


def _scheduler(
    now: list[float],
    *,
    store: Any,
    config: QualificationConfig | None = None,
    harness: _Harness | None = None,
    runtime: Any = None,
    clock: VesselClock | None = None,
    detector: _Detector | None = None,
    sleep_fn: Any = asyncio.sleep,
) -> DriftScheduler:
    return DriftScheduler(
        harness=harness or _Harness(),
        detector=detector or _Detector(),
        config=config or _config(),
        runtime=runtime or _Runtime(now),
        store=store,
        clock=clock,
        wall_fn=lambda: now[0],
        sleep_fn=sleep_fn,
    )


async def _run_boot(now: list[float], end: float, *, store: Any, harness: _Harness, **options: Any) -> tuple[DriftScheduler, _Boot]:
    """Start a scheduler at ``now``, let its loop run until the boot ends at ``end``, then stop it."""
    boot = _Boot(now, end)
    scheduler = _scheduler(now, store=store, harness=harness, sleep_fn=boot.sleep, **options)
    await scheduler.start()
    await asyncio.wait_for(boot.parked.wait(), timeout=5.0)
    await scheduler.stop()
    return scheduler, boot


async def _status_only(now: list[float], store: Any, **options: Any) -> DriftScheduler:
    """A started scheduler with drift checks disabled: it reads the store and starts no loop."""
    scheduler = _scheduler(now, store=store, config=_config(drift_check_enabled=False, **options))
    await scheduler.start()
    return scheduler


async def _until(predicate: Any) -> None:
    """Hand control to the event loop until ``predicate()`` holds; a hang fails after 5 s of wall time."""

    async def spin() -> None:
        while not predicate():
            await asyncio.sleep(0)

    await asyncio.wait_for(spin(), timeout=5.0)


async def _store(path: Path) -> QualificationStore:
    store = QualificationStore(data_dir=path)
    await store.start()
    return store


def _recorded_rows(path: Path) -> list[tuple[float, str, int]]:
    with closing(sqlite3.connect(path / "qualification_results.db")) as raw:
        return raw.execute("SELECT finished_at, run_kind, agent_count FROM drift_check_run ORDER BY id").fetchall()


async def _qualify_status(scheduler: DriftScheduler, store: Any) -> str:
    buffer = StringIO()
    console = Console(file=buffer, width=200, force_terminal=False, color_system=None)
    runtime = SimpleNamespace(
        _qualification_harness=_Harness(), _qualification_store=store, _drift_scheduler=scheduler, registry=None,
    )
    await cmd_qualify(runtime, console, "status")
    return buffer.getvalue()


# -- the schedule ---------------------------------------------------------------------------


async def test_restarts_shorter_than_the_interval_still_run_the_check_once_it_is_overdue(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [0.0]
        harness = _Harness()
        runs: list[int] = []
        boots: list[_Boot] = []
        for end in (400.0, 800.0, 1200.0):  # three boots back to back, each shorter than the interval
            before = len(harness.tier_runs)
            _, boot = await _run_boot(now, end, store=store, harness=harness)
            runs.append(len(harness.tier_runs) - before)
            boots.append(boot)
        assert runs == [0, 0, 1]
        assert boots[0].delays == [SETTLE, INTERVAL - SETTLE]
        assert boots[2].delays == [SETTLE, 190.0, INTERVAL]
        assert await store.last_drift_check() == 1000.0
    finally:
        await store.stop()


async def test_an_overdue_check_starts_one_settling_delay_after_boot(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [5000.0]
        harness = _Harness()
        _, boot = await _run_boot(now, 6000.0, store=store, harness=harness)
        assert boot.delays == [SETTLE, INTERVAL]
        assert harness.tier_runs == [("agent-1", 1)]
        assert await store.last_drift_check() == 5010.0
    finally:
        await store.stop()


async def test_a_stasis_neither_makes_the_check_due_nor_counts_toward_the_interval(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [0.0]
        harness = _Harness()
        clock_path = str(tmp_path / "vessel_clock.db")
        clock = VesselClock(db_path=clock_path, wall_fn=lambda: now[0])
        await clock.start()
        try:
            await _run_boot(now, 600.0, store=store, harness=harness, clock=clock)
        finally:
            await clock.stop()
        assert harness.tier_runs == []

        now[0] = 100_000.0  # a stasis of 99,400 s after the stop at 600
        clock = VesselClock(db_path=clock_path, wall_fn=lambda: now[0])
        await clock.start(previous_shutdown_wall=600.0)
        try:
            _, boot = await _run_boot(now, 100_500.0, store=store, harness=harness, clock=clock)
        finally:
            await clock.stop()
        assert boot.delays == [SETTLE, 390.0, INTERVAL]  # 600 active seconds had passed before the stop
        assert harness.tier_runs == [("agent-1", 1)]
        assert await store.last_drift_check() == 100_400.0
    finally:
        await store.stop()


async def test_a_new_crew_is_not_checked_until_its_fresh_start_window_ends(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness(), runtime=_Runtime(now, cold_until=25.0))
        assert boot.delays == [SETTLE, SETTLE, SETTLE, INTERVAL]
        assert await store.last_drift_check() == 30.0
    finally:
        await store.stop()


async def test_a_due_check_with_no_crew_registered_yet_looks_again_after_the_settling_delay(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness(), runtime=_Runtime(now, crew_from=15.0))
        assert boot.delays == [SETTLE, SETTLE, INTERVAL]
        assert await store.last_drift_check() == 20.0
    finally:
        await store.stop()


async def test_a_check_that_raises_is_tried_again_one_interval_later(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 1500.0, store=store, harness=_Harness(), detector=_Detector(fail_calls=(1,)))
        assert boot.delays == [SETTLE, INTERVAL, INTERVAL]
        assert await store.last_drift_check() == 1010.0
    finally:
        await store.stop()


async def test_a_scheduled_check_does_not_start_while_a_crew_wide_check_is_running(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _HeldHarness()
        scheduler = _scheduler(now, store=store, harness=harness)
        first = asyncio.create_task(scheduler.run_now())
        await _until(lambda: len(harness.tier_runs) == 1)
        now[0] = 1010.0
        assert await asyncio.wait_for(scheduler.run_now(run_kind="scheduled"), timeout=5.0) == []
        assert harness.tier_runs == [("agent-1", 1)]
        # An on-demand check is the Captain's own request: it runs beside the first.
        second = asyncio.create_task(scheduler.run_now())
        await _until(lambda: len(harness.tier_runs) == 2)
        harness.release.set()
        await asyncio.wait_for(asyncio.gather(first, second), timeout=5.0)
        # Both have finished, so the count is back to zero and a scheduled check starts again.
        await scheduler.run_now(run_kind="scheduled")
        assert len(harness.tier_runs) == 3
        assert [kind for _, kind, _ in _recorded_rows(tmp_path)] == ["on_demand", "on_demand", "scheduled"]
    finally:
        await store.stop()


async def test_a_crew_wide_check_that_raises_is_not_counted_as_running(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _Harness()
        scheduler = _scheduler(now, store=store, harness=harness, detector=_Detector(fail_calls=(1,)))
        with pytest.raises(RuntimeError):
            await scheduler.run_now()
        assert _recorded_rows(tmp_path) == []
        await scheduler.run_now(run_kind="scheduled")
        assert len(harness.tier_runs) == 2
        assert [kind for _, kind, _ in _recorded_rows(tmp_path)] == ["scheduled"]
    finally:
        await store.stop()


async def test_a_check_of_named_agents_does_not_hold_back_a_scheduled_check(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _HeldHarness()
        scheduler = _scheduler(now, store=store, harness=harness)
        named = asyncio.create_task(scheduler.run_now(["agent-1"]))
        await _until(lambda: len(harness.tier_runs) == 1)
        scheduled = asyncio.create_task(scheduler.run_now(run_kind="scheduled"))
        await _until(lambda: len(harness.tier_runs) == 2)
        harness.release.set()
        await asyncio.wait_for(asyncio.gather(named, scheduled), timeout=5.0)
        assert _recorded_rows(tmp_path) == [(1000.0, "scheduled", 1)]
    finally:
        await store.stop()


async def test_with_automatic_runs_off_a_due_check_waits_and_is_logged_once(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOGGER)
    store = await _store(tmp_path)
    try:
        now = [0.0]
        harness = _Harness()
        scheduler, boot = await _run_boot(now, 45.0, store=store, harness=harness, config=_config(drift_check_auto_run=False))
        assert harness.tier_runs == []
        assert boot.delays == [SETTLE] * 5
        status = scheduler.check_status()
        assert (status.state, status.automatic, status.running) == ("never", False, False)
        held = [record for record in caplog.records if "automatic runs are off" in record.getMessage()]
        assert len(held) == 1
    finally:
        await store.stop()


async def test_an_unreadable_store_reports_unknown_and_starts_no_check_until_it_reads(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    now = [0.0]
    store = _UnreadableStore(now, readable_from=25.0)
    probe = await _status_only(now, store)
    unknown = probe.check_status()
    assert (unknown.state, unknown.last_run_wall, unknown.due_in_seconds) == ("unknown", None, None)
    _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness())
    assert boot.delays == [SETTLE, SETTLE, SETTLE, INTERVAL]
    assert store.recorded == [(30.0, "scheduled", 1)]
    unreadable = [record for record in caplog.records if "could not be read" in record.getMessage()]
    assert len(unreadable) == 2  # once for each scheduler, not once per look


# -- the record -----------------------------------------------------------------------------


async def test_the_last_check_survives_a_restart_through_the_store(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    now = [0.0]
    try:
        await _run_boot(now, 100.0, store=store, harness=_Harness())  # never run: checks at 10
    finally:
        await store.stop()
    restarted = await _store(tmp_path)
    try:
        scheduler = await _status_only(now, restarted)
        status = scheduler.check_status()
        assert (status.state, status.last_run_wall, status.active_age_seconds, status.due_in_seconds) == (
            "fresh", 10.0, 90.0, 910.0,
        )
        assert scheduler.last_run_time == 10.0
    finally:
        await restarted.stop()
    assert _recorded_rows(tmp_path) == [(10.0, "scheduled", 1)]


async def test_an_on_demand_crew_check_is_recorded_and_a_named_agent_check_is_not(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [50.0]
        scheduler = await _status_only(now, store)
        await scheduler.run_now(agent_ids=["agent-1"])
        assert scheduler.check_status().state == "never"
        assert await store.last_drift_check() is None
        now[0] = 60.0
        await scheduler.run_now()
        assert scheduler.check_status().state == "fresh"
        assert await store.last_drift_check() == 60.0
    finally:
        await store.stop()
    assert _recorded_rows(tmp_path) == [(60.0, "on_demand", 1)]


async def test_the_store_returns_the_last_check_written_and_nothing_before_the_first(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        assert await store.last_drift_check() is None
        await store.record_drift_check(50.0, run_kind="scheduled", agent_count=3)
        await store.record_drift_check(40.0, run_kind="on_demand", agent_count=3)  # the wall clock moved back
        assert await store.last_drift_check() == 40.0
    finally:
        await store.stop()
    unstarted = QualificationStore()  # no data directory: start() opens no database
    await unstarted.start()
    await unstarted.record_drift_check(1.0, run_kind="scheduled", agent_count=1)
    assert await unstarted.last_drift_check() is None


async def test_a_results_file_from_before_the_change_gains_the_record_table_at_start(tmp_path: Path) -> None:
    with closing(sqlite3.connect(tmp_path / "qualification_results.db")) as raw:
        raw.execute(
            "CREATE TABLE qualification_results (id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, "
            "test_name TEXT NOT NULL, tier INTEGER NOT NULL, score REAL NOT NULL, passed INTEGER NOT NULL, "
            "timestamp REAL NOT NULL, duration_ms REAL NOT NULL, is_baseline INTEGER NOT NULL DEFAULT 0, "
            "details_json TEXT NOT NULL DEFAULT '{}', error TEXT)"
        )
        raw.execute(
            "INSERT INTO qualification_results (id, agent_id, test_name, tier, score, passed, timestamp, "
            "duration_ms, is_baseline) VALUES ('r1', 'agent-1', 'probe_t1', 1, 0.8, 1, 1776000000.0, 10.0, 1)"
        )
        raw.commit()
    store = await _store(tmp_path)
    try:
        assert await store.last_drift_check() is None
        baseline = await store.get_baseline("agent-1", "probe_t1")
        assert baseline is not None and baseline.score == 0.8
        await store.record_drift_check(2.0, run_kind="scheduled", agent_count=1)
        assert await store.last_drift_check() == 2.0
    finally:
        await store.stop()


# -- the visible state ----------------------------------------------------------------------


async def test_never_stale_and_fresh_are_states_and_a_never_run_check_has_no_time(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        never_scheduler = await _status_only([2000.0], store)
        never = never_scheduler.check_status()
        assert (never.state, never.last_run_wall, never.active_age_seconds, never.due_in_seconds) == (
            "never", None, None, 0.0,
        )
        assert never_scheduler.last_run_time is None
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        stale = (await _status_only([2000.0], store)).check_status()
        assert (stale.state, stale.last_run_wall, stale.active_age_seconds, stale.due_in_seconds) == (
            "stale", 0.0, 2000.0, 0.0,
        )
        at_interval = (await _status_only([INTERVAL], store)).check_status()
        assert (at_interval.state, at_interval.due_in_seconds) == ("stale", 0.0)
        fresh = (await _status_only([INTERVAL - 1.0], store)).check_status()
        assert (fresh.state, fresh.due_in_seconds) == ("fresh", 1.0)
    finally:
        await store.stop()


async def test_the_vitals_carry_the_check_state_on_every_pulse(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        runtime = _MockRuntime(
            pools={"filesystem": _MockPool("filesystem", 3, 3)},
            trust_scores={"a1": 0.8, "a2": 0.7},
            agents=[MagicMock(state=AgentState.ACTIVE, confidence=0.9) for _ in range(3)],
        )
        runtime._drift_scheduler = await _status_only([100.0], store)
        monitor = VitalsMonitorAgent(pool="medical", runtime=runtime)
        await monitor.collect_metrics()
        assert monitor.latest_vitals["qualification_check_state"] == "never"
        assert monitor.latest_vitals["qualification_last_check"] is None
        assert "qualification_drift_critical_count" not in monitor.latest_vitals
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        runtime._drift_scheduler = await _status_only([5000.0], store)
        await monitor.collect_metrics()
        assert monitor.latest_vitals["qualification_check_state"] == "stale"
        assert monitor.latest_vitals["qualification_last_check"] == 0.0
    finally:
        await store.stop()


async def test_qualify_status_prints_the_state_and_the_manual_path(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [2001.0]
        never = await _status_only(now, store, drift_check_auto_run=False)
        text = await _qualify_status(never, store)
        assert "Crew-wide drift check: never run (no crew-wide check recorded)" in text
        assert "automatic runs off: /qualify run starts one" in text
        assert "Last run: -" in text
        await store.record_drift_check(1.0, run_kind="scheduled", agent_count=1)
        stale = await _status_only(now, store)
        text = await _qualify_status(stale, store)
        assert "Crew-wide drift check: stale (33m 20s since the last check)" in text
        assert "automatic runs off" not in text
        assert "Last run: 1970-01-01 00:00:01" in text
    finally:
        await store.stop()


# -- settings and wiring ---------------------------------------------------------------------


def test_the_new_settings_default_to_a_900_s_settle_and_automatic_runs_off_and_refuse_bad_values() -> None:
    config = QualificationConfig()
    assert (config.drift_check_settle_seconds, config.drift_check_auto_run, config.drift_check_interval_seconds) == (
        900.0, False, 604800.0,
    )
    for bad in (
        {"drift_check_settle_seconds": 0.0},
        {"drift_check_settle_seconds": 86401.0},
        {"drift_check_interval_seconds": 0.0},
    ):
        with pytest.raises(ValidationError):
            QualificationConfig(**bad)


def test_the_runtime_builds_the_scheduler_with_the_qualification_store_and_the_vessel_clock() -> None:
    tree = ast.parse((_REPO / "src" / "probos" / "runtime.py").read_text(encoding="utf-8"))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "DriftScheduler"
    ]
    assert len(calls) == 1
    keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in calls[0].keywords}
    assert keywords["store"] == "self._qualification_store"
    assert keywords["clock"] == "self.vessel_clock"
