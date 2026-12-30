"""BF-1165 (#1419 F-1): a member that leaves the registry is announced, and AD-880's reclaim runs on it.

The contract is ``prompts/bf-1165-a-member-that-leaves-the-registry-is-announced-and-the-reactive-reclaim-runs.md``.
Real objects: an unstarted ProbOSRuntime with its registry, spawner and event dispatch; a pool of two; the work item
store on tmp_path; the Quartermaster; and the subscription that startup makes (``_wire_board_reconciler``). A stand-in:
AD-880's router, which records what it is given. NATS is not connected, so events go to the local listeners. One case
runs the real ``shutdown()`` as the rollback of a start: on a runtime that never booted, that is the way to the steps
that stop the ticker, the passes and the store, in the order a stop has them.

Time: ``_settle``, ``_until`` and the join of the shutdown poll or wait for at most 30 s each, so a host that stalls for
longer ends a case with a TimeoutError. The 5 s that ``stop_passes()`` waits in production decide no case: the one about
the order of the stop raises them past its own guards, and the one whose pass does not end sets them to 0.05 s, waits
that long for real, and is marked ``process_timing``.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agents.quartermaster import QuartermasterAgent
from probos.config import MemoryConfig, PoolConfig, SystemConfig
from probos.events import EventType
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_board_reconciler
from probos.startup.shutdown import shutdown
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState
from probos.workforce import WorkItemStore
from tests.test_ad880_reactive_reclaim import _FakeRouter, _LiveAgent, _wiring_config


class _Worker(_LiveAgent):
    """A member whose next starts can be made to fail."""

    failing_starts = 0

    async def start(self) -> None:
        if type(self).failing_starts:
            type(self).failing_starts -= 1
            raise RuntimeError("no start")
        await super().start()


def _pool(spawner: AgentSpawner, registry: AgentRegistry) -> ResourcePool:
    """Two members, ``w-1`` and ``w-2``; the pool's own health loop stays out of the way."""
    spawner.register_template("worker", _Worker)
    config = PoolConfig(health_check_interval_seconds=3600.0)
    return ResourcePool("workers", "worker", spawner, registry, config, target_size=2, agent_ids=["w-1", "w-2"])


@contextlib.contextmanager
def _runtime(tmp_path: Path) -> Iterator[ProbOSRuntime]:
    """An unstarted runtime. Its profile store, opened in __init__, is released even if the rig's tidying raises."""
    no_waits = MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0)  # shutdown()'s two grace waits
    runtime = ProbOSRuntime(config=SystemConfig(memory=no_waits), data_dir=tmp_path)
    try:
        yield runtime
    finally:
        runtime.profile_store.close()


@contextlib.asynccontextmanager
async def _rig(tmp_path: Path, *, reactive_reclaim: bool = True) -> AsyncIterator[SimpleNamespace]:
    with _runtime(tmp_path) as rt:
        store, board = WorkItemStore(db_path=str(tmp_path / "bf1165.db")), _FakeRouter()
        rt.work_item_store, rt.work_item_router = store, board
        quartermaster = QuartermasterAgent(pool="quartermaster", agent_id="qm-1")
        pool = _pool(rt.spawner, rt.registry)
        heard: list[dict[str, Any]] = []
        await store.start()
        try:
            await rt.registry.register(quartermaster)
            await pool.start()
            assert _wire_board_reconciler(runtime=rt, config=_wiring_config(reactive_reclaim=reactive_reclaim)) is True
            rt.add_event_listener(heard.append, event_types=[EventType.AGENT_REMOVED])
            yield SimpleNamespace(
                rt=rt, store=store, board=board, pool=pool, quartermaster=quartermaster, heard=heard,
            )
        finally:
            rt._shutdown_started = True  # as the real shutdown sets it before its pools stop
            # Tidying only, for the tasks that the runtime holds; a case that makes tasks itself settles them itself.
            # shutdown() does not do this: what it does for a reclaim under way is shown by the case that runs it.
            await asyncio.gather(*rt._event_listener_tasks, return_exceptions=True)
            ticker = getattr(rt, "board_reconciler_ticker", None)
            if ticker is not None:
                await ticker.stop()
            await pool.stop()
            await store.stop()


async def _settle(rig: SimpleNamespace) -> None:
    async with asyncio.timeout(30.0):
        while rig.rt._event_listener_tasks:
            await asyncio.sleep(0.01)


async def _item(rig: SimpleNamespace, assignee: str) -> str:
    """The id of a new open item of this member that the router may send out."""
    item = await rig.store.create_work_item(
        title=f"work of {assignee}", status="open", assigned_to=assignee, metadata={"dispatchable": True},
    )
    return str(item.id)


async def _assignee(rig: SimpleNamespace, item_id: str) -> str | None:
    return (await rig.store.get_work_item(item_id)).assigned_to


def _left(rig: SimpleNamespace) -> list[str]:
    """The members announced as gone, in order."""
    return [event["data"]["agent_id"] for event in rig.heard]


async def _until(reached: Callable[[], bool]) -> None:
    async with asyncio.timeout(30.0):
        while not reached():
            await asyncio.sleep(0.01)


def _hold_dispatches(rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> asyncio.Event:
    """The router takes an item and then keeps the pass waiting until the returned event is set."""
    let_go, send = asyncio.Event(), rig.board.dispatch_work_item

    async def _held(work_item: dict[str, Any]) -> bool:
        taken = await send(work_item)
        await let_go.wait()
        return taken

    monkeypatch.setattr(rig.board, "dispatch_work_item", _held)
    return let_go


async def test_a_member_that_leaves_has_its_items_rerouted_at_once(tmp_path: Path) -> None:
    """The whole seam: the pool removes the member, the registry announces it, the subscriber re-routes its item."""
    async with _rig(tmp_path) as rig:
        mine, other = await _item(rig, "w-1"), await _item(rig, "w-2")

        assert await rig.pool.remove_specific_agent("w-1") is True
        await _settle(rig)

        assert [event["data"] for event in rig.heard] == [{"agent_id": "w-1", "agent_type": "worker"}]
        assert rig.board.dispatched == [mine]
        assert (await _assignee(rig, mine), await _assignee(rig, other)) == (None, "w-2")


async def test_a_recycled_member_keeps_its_items(tmp_path: Path) -> None:
    """The pool replaces a degraded member under the same id. The event is sent; the item is not sent out again."""
    async with _rig(tmp_path) as rig:
        mine, old = await _item(rig, "w-1"), rig.rt.registry.get("w-1")
        old.state = AgentState.DEGRADED

        await rig.pool.check_health()
        await _settle(rig)

        assert _left(rig) == ["w-1"]
        assert rig.rt.registry.get("w-1") not in (None, old)
        assert rig.board.dispatched == []
        assert await _assignee(rig, mine) == "w-1"


async def test_a_recycle_whose_replacement_does_not_start_reroutes_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The member leaves twice, before and after the failed start, so there are two events and one item to re-route."""
    async with _rig(tmp_path) as rig:
        mine = await _item(rig, "w-1")
        rig.rt.registry.get("w-1").state = AgentState.DEGRADED
        monkeypatch.setattr(_Worker, "failing_starts", 1)

        await rig.pool.check_health()
        await _settle(rig)

        assert _left(rig) == ["w-1", "w-1"]
        assert rig.board.dispatched == [mine]
        assert await _assignee(rig, mine) is None


async def test_a_sweep_and_a_reclaim_at_once_reroute_an_item_once(tmp_path: Path) -> None:
    async with _rig(tmp_path) as rig:
        orphan = await _item(rig, "gone")

        await asyncio.gather(rig.quartermaster.reconcile(), rig.quartermaster.reconcile_for_agent("gone"))

        assert rig.board.dispatched == [orphan]


async def test_a_shutdown_announces_nobody(tmp_path: Path) -> None:
    """The first removal shows that the event is sent; the second comes after shutdown has begun."""
    async with _rig(tmp_path) as rig:
        await rig.pool.remove_specific_agent("w-1")
        rig.rt._shutdown_started = True
        await rig.pool.remove_specific_agent("w-2")

        assert _left(rig) == ["w-1"]


async def test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real shutdown() finds one reclaim in the middle of its first item, and one that waits for its turn.

    The listener is called by tasks that the runtime does not know, as a NATS subscription calls it.
    """
    async with _rig(tmp_path) as rig:
        await _item(rig, "gone")
        await _item(rig, "gone")
        let_go = _hold_dispatches(rig, monkeypatch)
        # Longer than the two 30 s guards that follow it together: a late observer must not let production's own limit
        # run out. ``raising=False`` lets this case show the order on a tree without the limit; the next one pins it.
        monkeypatch.setattr("probos.agents.quartermaster._STOP_WAIT_SECONDS", 120.0, raising=False)
        event = {"type": EventType.AGENT_REMOVED.value, "data": {"agent_id": "gone"}}
        ended: list[list[bool]] = []
        stop_store = rig.store.stop

        async def _stop() -> None:
            ended.append([task.done() for task in passes])
            await stop_store()

        monkeypatch.setattr(rig.store, "stop", _stop)
        passes = [asyncio.create_task(rig.rt.board_reactive_reclaim_handler(event)) for _ in range(2)]
        tasks = [*passes]
        try:
            await _until(lambda: bool(rig.board.dispatched))

            tasks.append(asyncio.create_task(shutdown(rig.rt, reason="test", rollback=True)))
            await _until(lambda: rig.rt.board_reconciler_ticker is None)  # the step before the passes are ended
            let_go.set()
            async with asyncio.timeout(30.0):
                await asyncio.gather(*tasks)

            assert ended == [[True, True]]
            assert len(rig.board.dispatched) == 1  # the pass ended with its item; the other one is left on the board
            assert (await rig.quartermaster.reconcile())["degraded"] is True  # and no pass begins after that
        finally:
            let_go.set()
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.process_timing(
    reason="BF-1165: stop_passes() must return inside 10 s when its own limit is 0.05 s and the pass does not end",
)
async def test_a_pass_that_does_not_end_does_not_hold_the_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _rig(tmp_path) as rig:
        await _item(rig, "gone")
        let_go = _hold_dispatches(rig, monkeypatch)
        monkeypatch.setattr("probos.agents.quartermaster._STOP_WAIT_SECONDS", 0.05)
        running = asyncio.create_task(rig.quartermaster.reconcile_for_agent("gone"))
        try:
            await _until(lambda: bool(rig.board.dispatched))
            with caplog.at_level(logging.WARNING, logger="probos.agents.quartermaster"):
                async with asyncio.timeout(10.0):
                    await rig.quartermaster.stop_passes()

            assert running.done() is False
            assert len([r for r in caplog.records if r.getMessage().startswith("BF-1165: a board pass is still")]) == 1
        finally:
            let_go.set()
            await running


async def test_with_the_setting_off_the_event_is_sent_and_the_item_waits_for_the_sweep(tmp_path: Path) -> None:
    """The default vessel: a listener hears of the removal, and nothing touches the board."""
    async with _rig(tmp_path, reactive_reclaim=False) as rig:
        mine = await _item(rig, "w-1")

        await rig.pool.remove_specific_agent("w-1")
        await _settle(rig)

        assert _left(rig) == ["w-1"]
        assert rig.board.dispatched == []
        assert await _assignee(rig, mine) == "w-1"


async def test_an_emitter_that_raises_does_not_undo_a_removal(caplog: pytest.LogCaptureFixture) -> None:
    """The pool sees a finished removal and lets the member go."""
    def _broken(event_type: EventType, data: dict[str, Any]) -> None:
        raise RuntimeError("bus down")

    registry = AgentRegistry(emit_event=_broken)
    pool = _pool(AgentSpawner(registry), registry)
    await pool.start()
    try:
        with caplog.at_level(logging.WARNING, logger="probos.substrate.registry"):
            assert await pool.remove_specific_agent("w-1") is True
        assert (pool.get_agent_ids(), registry.get("w-1")) == (["w-2"], None)
        assert len([r for r in caplog.records if r.getMessage().startswith("BF-1165: AGENT_REMOVED for w-1")]) == 1
    finally:
        await pool.stop()
