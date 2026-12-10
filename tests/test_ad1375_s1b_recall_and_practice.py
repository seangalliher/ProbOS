"""AD-1375 (#1932) slice S1b: recall recency, AD-873 strength age and AD-541c due practice leave out a recorded stasis.

#2116 Part B items B3, B4 and B6. Each reader converts the stored wall timestamps when it computes an age, with the
runtime's ``VesselClock`` (BF-1018); without a clock each computes what it computed before. Recall reads the wall
clock itself, so the episodic cases record a 3-day stasis that ended four hours before the test.
"""

from __future__ import annotations

import ast
import asyncio
import json
import math
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.procedure_store import ProcedureStore
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.dreaming import init_dreaming
from probos.startup.results import DreamingResult
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch for the practice cases, so every expected value is exact
_AGENT = "agent-ad1375"
_TEXT = "the quarterly coolant audit found the valve seals within limits"
_REPO_ROOT = Path(__file__).resolve().parent.parent


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class _Trust:
    """A boot with no trust records (``init_dreaming``'s cold-start detector reads none)."""

    def raw_scores(self) -> dict[str, dict[str, float]]:
        return {}


async def _idle() -> None:
    await asyncio.sleep(3600)


async def _process(_text: str, **_kwargs: Any) -> None:
    return None


async def _clock_four_hours_after_a_stasis(now0: float) -> VesselClock:
    """An unpersisted clock that booted four hours before ``now0`` after a 3-day stasis."""
    clock = VesselClock(wall_fn=_Wall(now0 - 4 * HOUR))
    interval = await clock.start(previous_shutdown_wall=now0 - 4 * HOUR - 3 * DAY)
    assert interval is not None and interval.seconds == pytest.approx(3 * DAY)  # premise
    return clock


def _episode(episode_id: str, timestamp: float, *, strength: float = 1.0) -> Episode:
    return Episode(id=episode_id, timestamp=timestamp, user_input=_TEXT, agent_ids=[_AGENT], strength=strength)


def _memory(tmp_path: Path, **kwargs: Any) -> EpisodicMemory:
    return EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0, **kwargs)


# --- B3 and B4: episodic memory -------------------------------------------------------------------


async def test_startup_hands_episodic_memory_the_runtime_clock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The crossing: the session record -> Phase 4 starts the clock -> the episodic memory recalls on it."""
    monkeypatch.setenv("PROBOS_SKIP_EPISODIC_MIGRATIONS", "1")
    now0 = time.time()
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": now0 - 4 * HOUR - 3 * DAY}))
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=_Wall(now0 - 4 * HOUR))
    em = _memory(tmp_path)
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    config.dreaming.activation_enabled = False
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
        assert result.lifecycle_state == "stasis_recovery"  # premise: the boot recorded the stop
        assert await em.seed([_episode("ad1375-boot", now0 - 5 * HOUR - 3 * DAY)]) == 1
        (score,) = [s for s in await em.recall_weighted(_AGENT, _TEXT, k=5) if s.episode.id == "ad1375-boot"]
        assert score.recency_weight > 0.96  # five active hours: exp(-5/168) = 0.971; wall: exp(-77/168) = 0.632
    finally:
        await clock.stop()
        await em.stop()


@pytest.mark.parametrize("path", ["recall_weighted", "recall_by_anchor_scored"])
async def test_recall_recency_leaves_out_a_recorded_stasis(tmp_path: Path, path: str) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path)
    await em.start()
    try:
        assert await em.seed([_episode("ad1375-pre", now0 - 5 * HOUR - 3 * DAY)]) == 1

        async def recency() -> float:
            if path == "recall_weighted":
                scores = await em.recall_weighted(_AGENT, _TEXT, k=5)
            else:
                scores = await em.recall_by_anchor_scored(agent_id=_AGENT, time_range=(0.0, now0))
            (score,) = [s for s in scores if s.episode.id == "ad1375-pre"]
            return score.recency_weight

        assert await recency() < 0.64  # premise, wall time: exp(-77/168) = 0.632
        em.set_vessel_clock(clock)
        assert await recency() > 0.96  # five active hours: exp(-5/168) = 0.971
    finally:
        await em.stop()
        await clock.stop()


async def test_the_composite_rerank_measures_recency_in_vessel_active_time(tmp_path: Path) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path, recall_rerank_enabled=True, recall_rerank_weights={"recency": 1.0, "strength": 1.0})
    await em.start()
    try:
        before = _episode("ad1375-before-stop", now0 - 5 * HOUR - 3 * DAY, strength=1.0)
        after = _episode("ad1375-after-resume", now0 - 3 * HOUR, strength=0.9)
        assert await em.seed([before, after]) == 2
        # Premise, wall time: 0.9 * exp(-3/168) = 0.884 beats exp(-77/168) = 0.632.
        assert [ep.id for ep in await em.recall(_TEXT, k=2)] == [after.id, before.id]
        em.set_vessel_clock(clock)
        # Active time: exp(-5/168) = 0.971 beats 0.884.
        assert [ep.id for ep in await em.recall(_TEXT, k=2)] == [before.id, after.id]
    finally:
        await em.stop()
        await clock.stop()


async def test_the_strength_sweep_ages_an_episode_in_vessel_active_time(tmp_path: Path) -> None:
    now0 = time.time()
    clock = await _clock_four_hours_after_a_stasis(now0)
    em = _memory(tmp_path)
    await em.start()
    try:
        episode = _episode("ad1375-swept", now0 - 5 * HOUR - 3 * DAY)
        assert await em.seed([episode]) == 1

        async def swept_strength() -> float:
            assert (await em.sweep_episode_decay(None))["swept"] == 1
            metadata = await em.get_episode_metadata(episode.id)
            assert metadata is not None
            return float(metadata["strength"])

        assert await swept_strength() < 0.86  # premise, wall time: exp(-77 h / 20 d) = 0.852
        em.set_vessel_clock(clock)
        assert await swept_strength() > 0.98  # the next sweep rewrites it: exp(-5 h / 20 d) = 0.990
    finally:
        await em.stop()
        await clock.stop()


async def test_a_hand_built_episodic_memory_reads_wall_time() -> None:
    em = EpisodicMemory.__new__(EpisodicMemory)  # the AD-590 tests' double: no __init__, so no clock
    em._query_reformulation_enabled = False
    em._activation_tracker = None
    episode = _episode("ad1375-hand-built", time.time() - 3 * DAY)
    em.recall_for_agent_scored = AsyncMock(return_value=[(episode, 0.8)])
    em.keyword_search = AsyncMock(return_value=[])
    (score,) = await em.recall_weighted(_AGENT, _TEXT)
    assert score.recency_weight == pytest.approx(math.exp(-72.0 / 168.0), abs=1e-3)


def test_the_mock_episodic_memory_takes_the_clock_startup_hands_it() -> None:
    assert MockEpisodicMemory().set_vessel_clock(VesselClock()) is None


# --- B6: retrieval practice -----------------------------------------------------------------------


@asynccontextmanager
async def _dreaming(tmp_path: Path, config: SystemConfig, clock: VesselClock) -> AsyncIterator[DreamingResult]:
    """``init_dreaming`` over a started real ``ProcedureStore``; its background tasks are stopped afterwards."""
    store = ProcedureStore(data_dir=tmp_path / "procedures")
    await store.start()
    result: DreamingResult | None = None
    try:
        result, _cold_start = await init_dreaming(
            config=config,
            trust_network=_Trust(),  # type: ignore[arg-type]
            hebbian_router=MagicMock(),
            episodic_memory=MagicMock(),
            pool_scaler=None,
            knowledge_store=None,
            registry=None,
            on_gap_predictions_fn=lambda _predictions: None,
            on_contradictions_fn=lambda _contradictions: None,
            on_post_dream_fn=lambda _report: None,
            on_pre_dream_fn=lambda: None,
            on_post_micro_dream_fn=lambda _report: None,
            process_natural_language_fn=_process,
            periodic_flush_loop_fn=_idle,
            refresh_emergent_detector_roster_fn=lambda: None,
            emit_event_fn=lambda _event_type, _payload: None,
            llm_client=MagicMock(),
            procedure_store=store,
            vessel_clock=clock,
        )
        yield result
    finally:
        if result is not None:
            await result.dream_scheduler.stop()
            await result.task_scheduler.stop()
            result.flush_task.cancel()
            with suppress(asyncio.CancelledError):
                await result.flush_task
            if result.retrieval_practice_engine is not None:
                await result.retrieval_practice_engine.stop()
        await store.stop()


async def test_a_practice_scheduled_before_a_stasis_comes_due_after_its_interval_of_active_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0 - 3 * DAY - HOUR)  # practised one hour before the stop
    monkeypatch.setattr("probos.cognitive.retrieval_practice.time", SimpleNamespace(time=lambda: wall.t))
    clock = VesselClock(wall_fn=wall)
    config = SystemConfig()
    config.dreaming.active_retrieval_enabled = True
    episode = Episode(id="ad1375-practised", user_input=_TEXT, agent_ids=[_AGENT], source="direct")
    on_wall = RetrievalPracticeEngine()
    try:
        async with _dreaming(tmp_path, config, clock) as result:
            engine = result.retrieval_practice_engine
            assert isinstance(engine, RetrievalPracticeEngine)
            for practice in (engine, on_wall):
                assert practice.update_schedule(_AGENT, episode.id, accuracy=1.0).interval_hours == 48.0  # premise
            wall.t = B0
            await clock.start(previous_shutdown_wall=B0 - 3 * DAY)  # the boot records the 3-day stop
            assert on_wall.select_episodes_for_practice([episode], _AGENT) == [episode]  # premise: due on wall time
            assert engine.select_episodes_for_practice([episode], _AGENT) == []  # one active hour of 48
            wall.t = B0 + 47 * HOUR - 1.0
            assert engine.select_episodes_for_practice([episode], _AGENT) == []
            wall.t = B0 + 47 * HOUR  # 48 active hours
            assert engine.select_episodes_for_practice([episode], _AGENT) == [episode]
    finally:
        await clock.stop()


async def test_a_schedule_with_no_recorded_practice_keeps_its_wall_due_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    monkeypatch.setattr("probos.cognitive.retrieval_practice.time", SimpleNamespace(time=lambda: wall.t))
    clock = VesselClock(wall_fn=wall)
    await clock.start(previous_shutdown_wall=B0 - 3 * DAY)
    first = RetrievalPracticeEngine(data_dir=tmp_path)
    await first.start()  # creates the schema
    await first.stop()
    connection = sqlite3.connect(str(tmp_path / "retrieval_practice.db"))
    try:
        connection.execute(
            "INSERT INTO retrieval_schedules (agent_id, episode_id, interval_hours, last_practiced, next_due) "
            "VALUES (?, ?, ?, ?, ?)",
            (_AGENT, "ad1375-legacy", 24.0, 0.0, B0 - HOUR),
        )
        connection.commit()
    finally:
        connection.close()
    engine = RetrievalPracticeEngine(data_dir=tmp_path, clock=clock)
    await engine.start()
    try:
        episode = Episode(id="ad1375-legacy", user_input=_TEXT, agent_ids=[_AGENT], source="direct")
        assert engine.select_episodes_for_practice([episode], _AGENT) == [episode]
    finally:
        await engine.stop()
        await clock.stop()


def test_the_runtime_hands_its_clock_to_the_dreaming_phase() -> None:
    tree = ast.parse((_REPO_ROOT / "src" / "probos" / "runtime.py").read_text(encoding="utf-8"))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "init_dreaming"
    ]
    assert len(calls) == 1
    (keyword,) = [kw for kw in calls[0].keywords if kw.arg == "vessel_clock"]
    assert ast.unparse(keyword.value) == "self.vessel_clock"
