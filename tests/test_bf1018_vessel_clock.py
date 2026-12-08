"""BF-1018 (#1927): a stasis does not age crew memory.

The vessel-active clock records each stasis once; the activation tracker and dream
Step 12 measure age on it. Every store lives under tmp_path: no test reads or
writes the vessel's data directory.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.activation_tracker import ActivationTracker
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch, so every expected value is exact


class _Wall:
    """A settable wall clock. ``crashed`` makes each read raise, as in a process that died."""

    def __init__(self, t: float) -> None:
        self.t = t
        self.crashed = False

    def __call__(self) -> float:
        if self.crashed:
            raise RuntimeError("the process is gone")
        return self.t


def _freeze_tracker_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    """The tracker reads wall time from its own module (the tests/test_ad1340_s2b_restore.py pattern)."""
    monkeypatch.setattr(
        "probos.cognitive.activation_tracker.time", SimpleNamespace(time=lambda: wall.t),
    )


async def _boot(
    ledger: Path, wall: _Wall, previous_shutdown: float | None, *, heartbeat: float = HOUR,
) -> VesselClock:
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=heartbeat)
    await clock.start(previous_shutdown_wall=previous_shutdown)
    return clock


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


# --- the clock ---------------------------------------------------------------------------------------


async def test_a_first_boot_records_no_stasis_and_maps_wall_time_to_itself(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    try:
        assert clock.boot_stasis is None and clock.intervals() == ()
        assert clock.to_active(B0 - 5 * DAY) == B0 - 5 * DAY
        assert clock.wall_cutoff(24 * HOUR, B0) == B0 - 24 * HOUR
    finally:
        await clock.stop()
    assert _rows(ledger, "SELECT count(*) FROM stasis_interval") == [(0,)]
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]


async def test_two_stases_in_a_row_add_one_interval_each_and_survive_a_reload(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    first_stop, first_resume = B0 + DAY, B0 + 5 * DAY
    second_stop = first_resume + 3 * HOUR
    second_resume = second_stop + 2 * DAY
    clock = await _boot(ledger, wall, None)
    wall.t = first_stop
    await clock.stop()
    wall.t = first_resume
    clock = await _boot(ledger, wall, first_stop)
    wall.t = second_stop
    await clock.stop()
    wall.t = second_resume
    clock = await _boot(ledger, wall, second_stop)
    try:
        assert clock.intervals() == (
            StasisInterval(first_stop, first_resume, "session_record"),
            StasisInterval(second_stop, second_resume, "session_record"),
        )
        assert clock.active_elapsed(B0, second_resume) == DAY + 3 * HOUR  # neither stasis counts
        assert clock.active_elapsed(first_resume, second_resume) == 3 * HOUR
    finally:
        await clock.stop()
    assert _rows(ledger, "SELECT start_wall, end_wall FROM stasis_interval ORDER BY id") == [
        (first_stop, first_resume), (second_stop, second_resume),
    ]
    reloaded = await _boot(ledger, wall, None)  # the same instant: nothing new to record
    try:
        assert reloaded.boot_stasis is None and len(reloaded.intervals()) == 2
    finally:
        await reloaded.stop()


async def test_a_resume_with_no_clean_shutdown_record_starts_at_the_last_heartbeat(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    stale_record = B0 - 2 * DAY  # written by an earlier clean stop; this run never rewrites it
    clock = await _boot(ledger, wall, stale_record, heartbeat=0.01)
    last_beat = B0 + 6 * HOUR
    wall.t = last_beat
    for _ in range(300):
        await asyncio.sleep(0.01)
        if _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_beat,)]:
            break
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_beat,)]  # the heartbeat wrote it
    wall.crashed = True  # the process dies: no final mark is written
    await clock.stop()  # releases the handle the dead process would have dropped
    wall.crashed = False

    wall.t = last_beat + 3 * DAY
    resumed = await _boot(ledger, wall, stale_record)
    try:
        assert resumed.boot_stasis == StasisInterval(last_beat, last_beat + 3 * DAY, "heartbeat")
        # Each row keeps both marks its start was chosen from (the first boot had no heartbeat yet).
        assert _rows(ledger, "SELECT heartbeat_wall, session_shutdown_wall FROM stasis_interval ORDER BY id") == [
            (None, stale_record), (last_beat, stale_record),
        ]
    finally:
        await resumed.stop()


async def test_a_clean_stop_bounds_the_next_stasis_when_the_session_record_is_missing(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = B0 + 5 * HOUR
    await clock.stop()  # the final mark
    wall.t = B0 + 5 * HOUR + 4 * DAY
    resumed = await _boot(ledger, wall, None)
    try:
        assert resumed.boot_stasis == StasisInterval(B0 + 5 * HOUR, B0 + 5 * HOUR + 4 * DAY, "heartbeat")
        assert _rows(ledger, "SELECT heartbeat_wall, session_shutdown_wall FROM stasis_interval") == [
            (B0 + 5 * HOUR, None),
        ]
    finally:
        await resumed.stop()


async def test_a_mark_never_reaches_into_a_recorded_stasis_or_past_now(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = B0 + HOUR
    await clock.stop()
    wall.t = B0 + 3 * DAY
    clock = await _boot(ledger, wall, B0 + HOUR)
    await clock.stop()
    conn = sqlite3.connect(str(ledger))
    conn.execute("DELETE FROM vessel_alive")  # arrange: a ledger whose mark was lost
    conn.commit()
    conn.close()

    wall.t = B0 + 5 * DAY
    clock = await _boot(ledger, wall, B0)  # a stale record from before the recorded stasis
    try:
        assert clock.boot_stasis == StasisInterval(B0 + 3 * DAY, B0 + 5 * DAY, "session_record")
    finally:
        await clock.stop()
    wall.t = B0 + 6 * DAY
    skewed = await _boot(ledger, wall, B0 + 7 * DAY)  # a record from the future: the wall clock moved back
    try:
        assert skewed.boot_stasis is None and len(skewed.intervals()) == 2
    finally:
        await skewed.stop()


async def test_the_unpersisted_clock_keeps_its_boot_stasis_in_memory_and_creates_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    clock = VesselClock(wall_fn=_Wall(B0))
    await clock.stop()  # safe before start
    assert await clock.start(previous_shutdown_wall=B0 - HOUR) == StasisInterval(B0 - HOUR, B0, "session_record")
    assert clock.to_active(B0) == B0 - HOUR
    await clock.stop()
    await clock.stop()
    assert list(tmp_path.iterdir()) == []


async def test_a_cancelled_stop_still_closes_the_connection(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    db = clock._db
    assert db is not None  # premise: the clock holds its connection
    in_final_write = asyncio.Event()

    async def stuck_write(*, clean: bool = False) -> None:  # a final mark write that never ends: the shutdown bound cancels the stop
        in_final_write.set()
        await asyncio.sleep(60)

    clock._write_mark = stuck_write
    stopping = asyncio.create_task(clock.stop())
    await asyncio.wait_for(in_final_write.wait(), 5)
    stopping.cancel()
    try:
        with pytest.raises(asyncio.CancelledError):
            await stopping
        assert clock._db is None
        with pytest.raises(ValueError):  # closed, not merely dropped
            await db.execute("SELECT 1")
    finally:
        with contextlib.suppress(Exception):
            await db.close()  # releases the worker if the stop did not


@pytest.mark.parametrize(
    ("supplied", "heartbeat", "rows", "active"),
    [
        pytest.param(float("-inf"), None, [], B0, id="supplied_minus_inf"),
        pytest.param(
            float("inf"), B0 - DAY, [(B0 - DAY, B0, B0 - DAY, None)], B0 - DAY, id="supplied_plus_inf_with_heartbeat",
        ),
        pytest.param(
            B0 - 2 * DAY, float("-inf"), [(B0 - 2 * DAY, B0, None, B0 - 2 * DAY)], B0 - 2 * DAY, id="heartbeat_minus_inf",
        ),
    ],
)
async def test_a_non_finite_mark_is_never_persisted(
    tmp_path: Path, supplied: float, heartbeat: float | None, rows: list[tuple], active: float,
) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    if heartbeat is not None:  # arrange: a ledger from an earlier run, its last-alive mark replaced
        earlier = await _boot(ledger, _Wall(B0 - 5 * DAY), None)
        await earlier.stop()
        conn = sqlite3.connect(str(ledger))
        conn.execute("UPDATE vessel_alive SET last_alive_wall = ?", (heartbeat,))
        conn.commit()
        conn.close()
    clock = await _boot(ledger, wall, supplied)
    try:
        assert clock.to_active(B0) == active
    finally:
        await clock.stop()
    sql = "SELECT start_wall, end_wall, heartbeat_wall, session_shutdown_wall FROM stasis_interval ORDER BY id"
    assert _rows(ledger, sql) == rows


async def test_a_non_finite_wall_time_is_refused_and_never_persisted(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    broken = VesselClock(db_path=str(ledger), wall_fn=_Wall(float("nan")))
    try:
        with pytest.raises(ValueError):
            await broken.start()
        assert broken._db is None and not ledger.exists()  # refused before a connection opened
    finally:
        await broken.stop()
    wall = _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = float("inf")
    await clock.stop()  # the final mark reads infinity: it is logged and not persisted
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]


async def test_wall_cutoff_is_exactly_the_strict_vessel_active_age_boundary(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    stops = (B0 + DAY, B0 + 5 * DAY + 3 * HOUR)
    resumes = (B0 + 5 * DAY, B0 + 7 * DAY)
    clock = await _boot(ledger, wall, None)
    for stop, resume in zip(stops, resumes):
        wall.t = stop
        await clock.stop()
        wall.t = resume
        clock = await _boot(ledger, wall, stop)
    now = resumes[-1] + 2 * HOUR
    try:
        assert len(clock.intervals()) == 2  # premise
        grid = [
            B0, stops[0] - HOUR, stops[0], stops[0] + HOUR, resumes[0], resumes[0] + 1.0,
            stops[1], stops[1] + DAY, resumes[1], now - HOUR, now,
        ]
        ages = [
            HOUR, 3 * HOUR, DAY,
            clock.to_active(now) - clock.to_active(stops[0]),  # lands exactly on a stasis start
            clock.to_active(now) - clock.to_active(stops[1]),
        ]
        for age in ages:
            cutoff = clock.wall_cutoff(age, now)
            for ts in grid:
                assert (ts < cutoff) == (clock.active_elapsed(ts, now) > age), (age, ts, cutoff)
    finally:
        await clock.stop()


# --- memory on the clock -----------------------------------------------------------------------------


async def test_a_four_day_stasis_leaves_activation_and_both_prune_tiers_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger, log = tmp_path / VESSEL_CLOCK_DB, tmp_path / "activation.db"
    shutdown = B0 + 10 * DAY
    # Formed and recalled once 9 days, 30 hours and 2 hours before the stop:
    # the aggressive tier, the standard tier, neither.
    formed = {"ep-old": shutdown - 9 * DAY, "ep-day": shutdown - 30 * HOUR, "ep-new": shutdown - 2 * HOUR}
    importance = {"ep-old": 8, "ep-day": 5, "ep-new": 2}
    ids = sorted(formed)
    clock = await _boot(ledger, wall, None)
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()

    async def measure() -> dict[str, object]:
        standard_cut = tracker.age_cutoff(24 * HOUR)
        aggressive_cut = tracker.age_cutoff(168 * HOUR)
        standard = sorted(e for e in ids if formed[e] < standard_cut)
        aggressive = sorted(e for e in ids if formed[e] < aggressive_cut)
        return {
            "activation": await tracker.get_activations_batch(ids),
            "weighted": {e: tracker.compute_activation_with_importance([formed[e]], importance[e]) for e in ids},
            "standard": standard,
            "aggressive": aggressive,
            "standard_low": await tracker.find_low_activation_episodes_with_importance(
                standard, importance, threshold=-2.0, max_prune_fraction=1.0,
            ),
            "aggressive_low": await tracker.find_low_activation_episodes(
                aggressive, threshold=0.0, max_prune_fraction=1.0,
            ),
        }

    for eid in ids:
        wall.t = formed[eid]
        await tracker.record_access(eid)
    wall.t = shutdown
    before = await measure()
    assert before["standard"] == ["ep-day", "ep-old"] and before["aggressive"] == ["ep-old"]  # premise
    assert before["aggressive_low"] == ["ep-old"]  # premise: the aggressive tier would take it
    await tracker.stop()
    await clock.stop()

    wall.t = shutdown + 4 * DAY
    clock = await _boot(ledger, wall, shutdown)
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()
    try:
        assert clock.boot_stasis == StasisInterval(shutdown, shutdown + 4 * DAY, "session_record")
        assert await measure() == before
        # Premise: on wall-clock time the same resume ages every episode, and the 2-hour one enters the standard tier.
        wall_only = ActivationTracker(db_path=str(log))
        await wall_only.start()
        try:
            aged = await wall_only.get_activations_batch(ids)
            assert all(aged[e] < before["activation"][e] for e in ids)
            assert formed["ep-new"] < wall_only.age_cutoff(24 * HOUR)
        finally:
            await wall_only.stop()
    finally:
        await tracker.stop()
        await clock.stop()


async def test_access_log_retention_counts_vessel_active_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger, log = tmp_path / VESSEL_CLOCK_DB, tmp_path / "activation.db"
    clock = await _boot(ledger, wall, None)
    tracker = ActivationTracker(db_path=str(log), access_max_age_days=1, clock=clock)
    await tracker.start()
    await tracker.record_access("ep-1")
    wall.t = B0 + 10 * HOUR
    await tracker.stop()
    await clock.stop()
    wall.t = B0 + 10 * HOUR + 3 * DAY
    clock = await _boot(ledger, wall, B0 + 10 * HOUR)
    tracker = ActivationTracker(db_path=str(log), access_max_age_days=1, clock=clock)
    await tracker.start()
    try:
        assert await tracker.cleanup_old_accesses() == 0  # 10 h of active age: kept
        wall.t += 15 * HOUR
        assert await tracker.cleanup_old_accesses() == 1  # 25 h of active age: past the one-day bound
    finally:
        await tracker.stop()
        await clock.stop()


async def test_dream_step_12_asks_for_the_vessel_active_cutoff_of_both_tiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.dreaming import DreamingEngine
    from probos.config import DreamingConfig

    shutdown, resume = B0 + 10 * DAY, B0 + 14 * DAY
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger = tmp_path / VESSEL_CLOCK_DB
    clock = await _boot(ledger, wall, None)
    wall.t = shutdown
    await clock.stop()
    wall.t = resume
    clock = await _boot(ledger, wall, shutdown)
    tracker = ActivationTracker(db_path=str(tmp_path / "activation.db"), clock=clock)
    await tracker.start()
    config = DreamingConfig(activation_enabled=True, aggressive_prune_enabled=True)
    router = MagicMock()
    router.all_weights.return_value = {}
    router.get_weight.return_value = 0.5
    router.strengthen.return_value = None
    router.weaken.return_value = None
    trust = MagicMock()
    trust.raw_scores.return_value = {}
    trust.consolidate = AsyncMock(return_value=[])
    memory = AsyncMock()
    episode = Episode(
        user_input="before the stop", timestamp=shutdown - DAY, agent_ids=["agent-001"],
        source="direct", outcomes=[{"intent": "test_intent", "success": True}],
    )
    memory.recent = AsyncMock(return_value=[episode])
    memory.get_stats = AsyncMock(return_value={"total": 1})
    memory.evict_by_ids = AsyncMock(return_value=0)
    memory.get_episode_ids_older_than = AsyncMock(return_value=[])
    engine = DreamingEngine(
        router=router, trust_network=trust, episodic_memory=memory, config=config, activation_tracker=tracker,
    )
    try:
        await engine.dream_cycle()
    finally:
        await tracker.stop()
        await clock.stop()
    asked = [call.args[0] for call in memory.get_episode_ids_older_than.await_args_list]
    assert asked == [
        shutdown - config.prune_min_age_hours * HOUR,
        shutdown - config.aggressive_prune_min_age_hours * HOUR,
    ]


async def test_a_stasis_does_not_age_restored_working_memory_out(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive.agent_working_memory import AgentWorkingMemory

    wall = _Wall(B0)
    monkeypatch.setattr("probos.cognitive.agent_working_memory.time", SimpleNamespace(time=lambda: wall.t))
    shutdown = B0 - 4 * DAY
    clock = VesselClock(wall_fn=wall)
    await clock.start(previous_shutdown_wall=shutdown)  # unpersisted: one 4-day stasis, in memory only
    fresh, stale = shutdown - 2 * HOUR, shutdown - 30 * HOUR

    def entry(content: str, ts: float) -> dict[str, object]:
        return {"content": content, "category": "action", "source_pathway": "dm", "timestamp": ts}

    frozen = {
        "recent_actions": [entry("fresh action", fresh), entry("stale action", stale)],
        "conclusions": [
            {"thread_id": "t-fresh", "summary": "fresh conclusion", "timestamp": fresh},
            {"thread_id": "t-stale", "summary": "stale conclusion", "timestamp": stale},
        ],
        "named_buffers": {"duty": {"entries": [entry("fresh duty", fresh), entry("stale duty", stale)]}},
    }

    def kept(with_clock: VesselClock | None) -> list[str]:
        restored = AgentWorkingMemory.from_dict(frozen, stale_threshold_seconds=24 * HOUR, clock=with_clock).to_dict()
        return sorted(
            [e["content"] for e in restored["recent_actions"]]
            + [c["summary"] for c in restored["conclusions"]]
            + [e["content"] for e in restored["named_buffers"]["duty"]["entries"]]
        )

    try:
        # Two hours of active age at the stop: kept at all three sites; thirty hours: past the 24-hour bound.
        assert kept(clock) == ["fresh action", "fresh conclusion", "fresh duty"]
        assert kept(None) == []  # premise: on wall-clock time the 4-day stop drops every entry
    finally:
        await clock.stop()


async def test_phase_four_starts_the_runtime_clock_and_hands_it_to_the_tracker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import SystemConfig
    from probos.startup.cognitive_services import init_cognitive_services

    wall = _Wall(B0)
    ledger = tmp_path / VESSEL_CLOCK_DB
    earlier = await _boot(ledger, _Wall(B0 - 2 * DAY), None)  # the run that ended two days ago ...
    await earlier.stop()
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 - 4 * DAY}))  # ... left this stale
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    _freeze_tracker_time(monkeypatch, wall)
    em = EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0, eviction_disposition="archive")
    monkeypatch.setenv("PROBOS_SKIP_EPISODIC_MIGRATIONS", "1")
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    config.dreaming.activation_enabled = True
    result = None
    try:
        result = await init_cognitive_services(
            config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
            trust_network=object(), hebbian_router=object(), episodic_memory=em, intent_bus=object(),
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
        assert result.lifecycle_state == "stasis_recovery"
        assert clock.boot_stasis is not None and clock.boot_stasis.source == "heartbeat"
        assert result.stasis_duration == 2 * DAY  # not the stale record's 4 days
        assert result.activation_tracker.age_cutoff(HOUR) == B0 - 2 * DAY - HOUR  # the tracker reads the started clock
    finally:
        if result is not None and result.activation_tracker is not None:
            await result.activation_tracker.stop()
        await clock.stop()
        await em.stop()


@pytest.mark.parametrize(("soft", "kept"), [(True, True), (False, False)])
def test_recommissioning_removes_the_ledger_with_the_session_record_and_a_soft_reset_keeps_both(
    tmp_path: Path, soft: bool, kept: bool,
) -> None:
    from probos.__main__ import _cmd_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / VESSEL_CLOCK_DB).write_bytes(b"")
    (data_dir / "session_last.json").write_text("{}")
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    args = argparse.Namespace(
        yes=True, soft=soft, full=False, dry_run=False, wipe_records=False, config=None, data_dir=data_dir,
    )
    config = MagicMock()
    config.knowledge.repo_path = str(knowledge)
    config.archive.enabled = False  # as tests/test_reset_integration.py: the tier loop, not the promotion
    with patch("probos.__main__._load_config_with_fallback", return_value=(config, None)):
        with patch("probos.__main__._default_data_dir", return_value=data_dir):
            assert _cmd_reset(args) == 0
    assert (data_dir / VESSEL_CLOCK_DB).exists() is kept
    assert (data_dir / "session_last.json").exists() is kept
