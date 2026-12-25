"""AD-1390 S1 (#1966): the four whole-collection episode scans read off the event loop's thread.

A real ``EpisodicMemory`` over a real ``PersistentClient`` in ``tmp_path``. ``_Watched`` wraps the collection: it notes
the thread of each whole-collection ``get``, counts reads that overlap, and can hold a finished read on an event. No
test compares a measured time with a threshold; ``_GUARD_S`` only ends a test that would wait for ever.
"""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from probos.boot_camp import BootCampCoordinator
from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.config import BootCampConfig, DreamingConfig
from probos.consensus.trust import TrustNetwork
from probos.events import EventType
from probos.mesh.routing import HebbianRouter
from probos.types import DreamReport, Episode, EpisodeStoreOutcome, IntentMessage
from tests import test_bf938_ad607_recall_gate as gate
from tests.test_ad1357_context_manifest import AGENT_ID, _agent, _OneReply, _runtime

_T0 = gate._T0  # long ago, so BF-039's last-hour limit never sees these episodes
_GUARD_S = 30.0
_REPORT = {"intent": "report", "success": True}

_SCANS: dict[str, Callable[[EpisodicMemory], Awaitable[Any]]] = {
    "recent_for_agent": lambda em: em.recent_for_agent("agent-a", k=2),
    "recent": lambda em: em.recent(k=2),
    "count_for_agent": lambda em: em.count_for_agent("agent-a"),
    "get_stats": lambda em: em.get_stats(),
}


def _ep(episode_id: str, seconds: float, agents: list[str], *outcomes: dict[str, Any], **fields: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=_T0 + seconds, user_input=f"{episode_id} reported the coolant loop reading",
        agent_ids=agents, source="direct", correlation_id=f"corr-{episode_id}",
        outcomes=[dict(outcome) for outcome in outcomes or (_REPORT,)], **fields,
    )


def _mixed() -> list[Episode]:
    """Three agents, three episodes with one time, one self-contradicted episode, one with two outcomes."""
    return [
        _ep("e-0", 0, ["agent-a"]),
        _ep("e-1", 600, ["agent-b"]),
        _ep("e-2", 1200, ["agent-a", "agent-b"]),
        _ep("e-3", 1200, ["agent-a"], {"intent": "report", "success": False}),
        _ep("e-4", 1800, ["agent-a"], self_contradicted_channels=["notebook"]),
        _ep("e-5", 1200, ["agent-b"], {"intent": "scan", "success": True}),
        _ep("e-6", 300, ["agent-c"], _REPORT, _REPORT),
    ]


class _Watched:
    """The real collection, watched. With a ``release`` a whole-collection read is held after it has its rows."""

    def __init__(self, inner: Any, release: threading.Event | None = None) -> None:
        self._inner = inner
        self._release = release
        self._count_lock = threading.Lock()
        self._running = 0
        self.loop_thread = threading.get_ident()
        self.threads: list[int] = []
        self.peak = 0
        self.started = threading.Event()  # a held read has begun
        self.has_rows = threading.Event()  # a held read has its rows and waits for the release

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)

    def get(self, *args: Any, **kwargs: Any) -> Any:
        if args or any(kwargs.get(name) is not None for name in ("ids", "where", "where_document", "limit")):
            return self._inner.get(*args, **kwargs)
        with self._count_lock:
            self.threads.append(threading.get_ident())
            self._running += 1
            self.peak = max(self.peak, self._running)
        try:
            if self._release is None:
                return self._inner.get(**kwargs)
            self.started.set()
            assert threading.get_ident() != self.loop_thread, "a held read on the loop's thread would stop the loop"
            rows = self._inner.get(**kwargs)
            self.has_rows.set()
            assert self._release.wait(_GUARD_S), "guard: the held read was never released"
            return rows
        finally:
            with self._count_lock:
                self._running -= 1


async def _until(predicate: Callable[[], bool]) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _GUARD_S
    while not predicate():
        assert loop.time() < deadline, "guard: the awaited condition never held"
        await asyncio.sleep(0.01)


async def _some_turns() -> None:
    """Gives other tasks and threads the chance to do what they must not do."""
    for _ in range(20):
        await asyncio.sleep(0.01)


def _base_newest(em: EpisodicMemory, k: int, owner: tuple[Any, ...], include: bool) -> list[Episode]:
    """The base's two list scans, transcribed; ``owner`` is () for every agent."""
    result = em._collection.get(include=["metadatas", "documents"])
    rows = []
    for i, doc_id in enumerate(result["ids"]):
        metadata = result["metadatas"][i]
        if not owner or owner[0] in json.loads(metadata.get("agent_ids_json", "[]")):
            rows.append((doc_id, metadata, result["documents"][i]))
    rows.sort(key=lambda row: row[1].get("timestamp", 0), reverse=True)
    episodes = [em._metadata_to_episode(doc_id, document, metadata) for doc_id, metadata, document in rows[:k]]
    return [ep for ep in episodes if include or not ep.self_contradicted_channels]


@pytest.mark.parametrize("populated", [True, False], ids=["populated", "empty"])
async def test_each_scan_returns_what_the_base_returned(tmp_path: Path, populated: bool) -> None:
    async with gate._memory(tmp_path, _mixed() if populated else []) as em:
        for k in (1, 2, 4, 10):
            for include in (False, True):
                assert await em.recent(k, include_self_contradicted=include) == _base_newest(em, k, (), include)
                for agent_id in ("agent-a", "agent-b", "agent-c", "nobody", None):
                    got = await em.recent_for_agent(agent_id, k, include_self_contradicted=include)  # type: ignore[arg-type]
                    assert got == _base_newest(em, k, (agent_id,), include), (agent_id, k, include)
        counts = [await em.count_for_agent(a) for a in ("agent-a", "agent-b", "agent-c", "nobody")]
        stats = await em.get_stats()
        assert stats["total"] == em._collection.count()
    if not populated:
        assert (counts, stats) == ([0, 0, 0, 0], {"total": 0})
        return
    assert counts == [4, 3, 1, 0]
    assert stats == {
        "total": 7,
        "intent_distribution": {"report": 7, "scan": 1},
        "avg_success_rate": 7 / 8,
        "most_used_agents": {"agent-a": 4, "agent-b": 3, "agent-c": 1},
    }


@pytest.mark.parametrize("name", list(_SCANS))
async def test_a_scan_reads_the_collection_once_and_off_the_loop_thread(tmp_path: Path, name: str) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        watched = em._collection = _Watched(em._collection)
        await _SCANS[name](em)
        assert len(watched.threads) == 1
        assert watched.threads[0] != watched.loop_thread


async def test_the_loop_keeps_beating_while_a_scan_is_held(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scan = asyncio.create_task(em.recent_for_agent("agent-a", k=10))
        try:
            await _until(watched.started.is_set)
            beats = 0
            for _ in range(50):
                await asyncio.sleep(0)
                beats += 1
            assert beats == 50 and not scan.done()  # the loop turned while the read was held
        finally:
            release.set()
            await asyncio.gather(scan, return_exceptions=True)
        assert {ep.id for ep in scan.result()} == {"e-0", "e-2", "e-3"}


async def test_one_scan_runs_at_a_time(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scans = [asyncio.create_task(scan(em)) for scan in _SCANS.values()]
        try:
            await _until(watched.started.is_set)
            await _some_turns()
            assert len(watched.threads) == 1  # the others wait
        finally:
            release.set()
            results = await asyncio.gather(*scans, return_exceptions=True)
        assert not [result for result in results if isinstance(result, BaseException)]
        assert (len(watched.threads), watched.peak) == (4, 1)


async def test_scans_beside_stores_lose_no_write(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        stored = asyncio.Event()

        async def _keep_scanning() -> int:
            scans = 0
            while not stored.is_set():
                await em.recent(k=5)
                await em.count_for_agent("agent-a")
                scans += 2
                await asyncio.sleep(0)  # a scan that runs on the loop never yields: without this the base would hang
            return scans

        scanners = [asyncio.create_task(_keep_scanning()) for _ in range(2)]
        try:
            outcomes = [
                await em.store(_ep(f"w-{i}", 3600 + 60 * i, [f"writer-{i}"], {"intent": f"write-{i}", "success": True}))
                for i in range(12)
            ]
        finally:
            stored.set()
            scans = await asyncio.gather(*scanners)  # an error of a scan ends the test here
        assert outcomes == [EpisodeStoreOutcome.STORED] * 12
        assert all(count > 0 for count in scans)
        assert await em.count_for_agent("agent-a") == 4
        assert (await em.get_stats())["total"] == 19


async def test_stop_waits_for_the_running_scan_and_the_queued_one_returns_empty(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        running = asyncio.create_task(em.recent_for_agent("agent-a", k=10))
        tasks = [running]
        try:
            await _until(watched.started.is_set)
            queued = asyncio.create_task(em.count_for_agent("agent-a"))
            tasks.append(queued)
            await asyncio.sleep(0)  # the queued scan is past its own check and waits for the lock
            stopping = asyncio.create_task(em.stop())
            tasks.append(stopping)
            await _some_turns()
            assert not stopping.done()  # the client is not shut under the read
        finally:
            release.set()
            await asyncio.gather(*tasks, return_exceptions=True)
        assert {ep.id for ep in running.result()} == {"e-0", "e-2", "e-3"}
        assert queued.result() == 0 and len(watched.threads) == 1
        assert stopping.exception() is None and em._client is None


async def test_a_cancelled_scan_frees_the_lock(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        scan = asyncio.create_task(em.recent(k=10))
        try:
            await _until(watched.started.is_set)
            scan.cancel()
            with pytest.raises(asyncio.CancelledError):
                await scan
        finally:
            release.set()
        assert await em.count_for_agent("agent-a") == 4


async def test_a_dm_turn_reads_no_whole_collection_on_the_loop_thread(tmp_path: Path) -> None:
    episodes = [_ep(f"own-{i}", 600 * i, [AGENT_ID]) for i in range(3)]
    async with gate._memory(tmp_path, episodes) as em:
        watched = em._collection = _Watched(em._collection)
        agent = _agent(_runtime(episodic_memory=em), _OneReply("Within limits, Captain."))
        words = "coolant loop reading"
        result = await agent.handle_intent(IntentMessage(
            intent="direct_message", target_agent_id=AGENT_ID,
            params={"text": words, "captain_message": words, "from": "hxi_profile"},
        ))
        assert result.success is True
        assert watched.threads  # premise: the turn scans the collection
        assert watched.loop_thread not in watched.threads


async def test_a_hash_repair_keeps_a_change_made_during_the_scan(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, [_ep("e-0", 0, ["agent-a"])], verify_content_hash=True) as em:
        inner = em._collection
        [metadata] = inner.get(ids=["e-0"], include=["metadatas"])["metadatas"]
        stale = {**metadata, "content_hash": "0" * 64, "ad1390_note": "before"}
        inner.update(ids=["e-0"], metadatas=[stale])
        release = threading.Event()
        watched = em._collection = _Watched(inner, release)
        scan = asyncio.create_task(em.recent_for_agent("agent-a", k=5))
        try:
            # The worker holds the older row before it is changed; a scan that ended without one shows its error below.
            await _until(lambda: watched.has_rows.is_set() or scan.done())
            inner.update(ids=["e-0"], metadatas=[{**stale, "ad1390_note": "after"}])
        finally:
            release.set()
            await asyncio.gather(scan, return_exceptions=True)
        assert [ep.id for ep in scan.result()] == ["e-0"]
        [row] = inner.get(ids=["e-0"], include=["metadatas"])["metadatas"]
        assert row["content_hash"] == metadata["content_hash"]  # repaired
        assert row["ad1390_note"] == "after"


async def test_two_overlapping_micro_dreams_replay_each_episode_once(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, [_ep(f"n-{i}", 600 * i, ["agent-a"]) for i in range(3)]) as em:
        engine = DreamingEngine(HebbianRouter(), TrustNetwork(), em, DreamingConfig())
        dreams = await asyncio.gather(engine.micro_dream(), engine.micro_dream())
        assert sorted(dream["episodes_replayed"] for dream in dreams) == [0, 3]
        assert (await engine.micro_dream())["episodes_replayed"] == 0


async def test_a_memory_built_without_init_can_scan(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _mixed()) as em:
        bare = EpisodicMemory.__new__(EpisodicMemory)
        bare._collection = em._collection
        assert await bare.count_for_agent("agent-a") == 4


async def _camp_ready_to_graduate(
    em: EpisodicMemory, clock: list[float],
) -> tuple[BootCampCoordinator, list[EventType]]:
    """A camp with the default config whose one member meets every criterion; the store holds its five episodes."""
    trust = TrustNetwork()
    events: list[EventType] = []
    camp = BootCampCoordinator(
        BootCampConfig(), trust, em, lambda event_type, _data: events.append(event_type), clock=lambda: clock[0],
    )
    await camp.activate([{"agent_id": "crew-1", "callsign": "Wesley", "department": "engineering"}])
    for _ in range(3):
        await camp.on_agent_post("crew-1", "department")
    await camp.on_agent_dm("crew-1")  # like the posts, before the hour is over: no episode is counted yet
    trust.record_outcome("crew-1", True)
    clock[0] += 3601.0
    assert camp.is_enrolled("crew-1") and events == [EventType.BOOT_CAMP_ACTIVATED]  # premise
    return camp, events


def _camp_episodes() -> list[Episode]:
    return [_ep(f"c-{i}", 600 * i, ["crew-1"]) for i in range(5)]


async def test_two_overlapping_checks_graduate_an_agent_once(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _camp_episodes()) as em:
        camp, events = await _camp_ready_to_graduate(em, [1000.0])
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        checks = [asyncio.create_task(camp.check_graduation("crew-1")) for _ in range(2)]
        try:
            await _until(lambda: watched.has_rows.is_set() or all(check.done() for check in checks))
        finally:
            release.set()
            graduated = await asyncio.gather(*checks, return_exceptions=True)
        assert len(watched.threads) == 2  # premise: both checks began before the agent had graduated
        assert graduated == [True, True]
        assert events == [EventType.BOOT_CAMP_ACTIVATED, EventType.BOOT_CAMP_GRADUATION]
        assert not camp.is_active


async def test_a_timeout_during_the_count_is_the_only_end_of_the_camp(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, _camp_episodes()) as em:
        clock = [1000.0]
        camp, events = await _camp_ready_to_graduate(em, clock)
        release = threading.Event()
        watched = em._collection = _Watched(em._collection, release)
        check = asyncio.create_task(camp.check_graduation("crew-1"))
        try:
            await _until(lambda: watched.has_rows.is_set() or check.done())
            clock[0] = 1000.0 + 120 * 60
            assert not camp.is_enrolled("crew-1")  # another reader enforces the timeout
            clock[0] += 5.0
        finally:
            release.set()
            [graduated] = await asyncio.gather(check, return_exceptions=True)
        assert graduated is True
        assert events == [EventType.BOOT_CAMP_ACTIVATED, EventType.BOOT_CAMP_TIMEOUT]
        state = camp.get_state("crew-1")
        assert state is not None and state.graduated_at == 1000.0 + 120 * 60


async def test_an_idle_dream_does_not_start_beside_a_forced_one(tmp_path: Path) -> None:
    async with gate._memory(tmp_path, []) as em:
        release, finish = threading.Event(), asyncio.Event()
        watched = em._collection = _Watched(em._collection, release)
        engine = DreamingEngine(HebbianRouter(), TrustNetwork(), em, DreamingConfig())
        dreams: list[str] = []

        async def _held_dream() -> DreamReport:
            dreams.append("full")
            await finish.wait()
            return DreamReport()

        engine.dream_cycle = _held_dream  # type: ignore[method-assign]
        scheduler = DreamScheduler(
            engine, idle_threshold_seconds=0.0, dream_interval_seconds=0.0,
            micro_dream_interval_seconds=0.0,  # a micro-dream is due on the first tick, whatever the clock's origin
        )
        scheduler.start()
        forced: list[asyncio.Task[DreamReport]] = []
        try:
            await _until(lambda: watched.has_rows.is_set() or bool(dreams))
            assert not dreams  # premise: the monitor's tick is still in its micro-dream
            forced.append(asyncio.create_task(scheduler.force_dream()))
            await _until(lambda: bool(dreams))
            release.set()
            await _until(lambda: scheduler._last_micro_dream_time > 0.0)
            assert dreams == ["full"]  # the tick went on past its micro-dream and started no second one
        finally:
            release.set()
            finish.set()
            await asyncio.gather(*forced, return_exceptions=True)
            await scheduler.stop()
