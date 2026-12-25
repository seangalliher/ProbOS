"""BF-1047 (#2106), slice 2b: busy crew members share one wait, and a stop at the terminal has time to end.

The real shutdown() runs on a bare runtime with real cognitive queues whose turns do not end by themselves. Two tests
go through the real _boot_and_run, where only the boot, the shell and the end of the process are doubles. No test waits
for a length of time: once the stop has reached the step in question, the event loop's clock is moved ahead.
"""

from __future__ import annotations

import asyncio
import io
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from rich.console import Console

import probos.__main__ as main_module
from probos.cognitive.queue import _CANCEL_GRACE_SECONDS, _INFLIGHT_GRACE_SECONDS, AgentCognitiveQueue
from probos.config import MemoryConfig, SystemConfig
from probos.execution.long_runs import LONG_RUN_SETTLE_SECONDS
from probos.startup.shutdown import SHUTDOWN_DISPATCH_GRACE_S, SHUTDOWN_WRITE_GRACE_S, shutdown
from probos.substrate.vessel_clock import VesselClock
from probos.types import Priority
from tests.fixtures.runtime_lifecycle import BareRuntime

_SHUTDOWN_LOGGER = "probos.startup.shutdown"
_STOP_LOGGER = "probos.stop"


class _CrewMember:
    """A crew member's real cognitive queue. Each turn is held until ``release`` is set or the turn is cancelled; a turn
    that is named in ``own_release`` waits for that event instead."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.began: list[str] = []
        self.ended: list[str] = []
        self.busy = asyncio.Event()
        self.release = asyncio.Event()
        self.own_release: dict[str, asyncio.Event] = {}
        self.queue = AgentCognitiveQueue(agent_id=name, handler=self._turn)

    async def _turn(self, intent: Any) -> None:
        self.began.append(intent.intent)
        self.busy.set()
        try:
            await self.own_release.get(intent.intent, self.release).wait()
        finally:
            self.ended.append(intent.intent)


class _QueueOfAnOlderBuild:
    """What a stop finds in a process that started before request_shutdown() existed: a real queue with a real turn, of
    which only ``shutdown()`` can be reached. A subclass could not lack a method that it inherits."""

    def __init__(self, queue: AgentCognitiveQueue) -> None:
        self._queue = queue

    async def shutdown(self) -> None:
        await self._queue.shutdown()


_Join = Callable[..., Awaitable[_CrewMember]]


@pytest.fixture
async def join() -> AsyncIterator[_Join]:
    """``await join(name, *turns)``: a crew member that is busy with the first turn and has the others waiting."""
    crew: list[_CrewMember] = []

    async def _join(name: str, *turns: str) -> _CrewMember:
        member = _CrewMember(name)
        crew.append(member)
        await member.queue.start()
        for turn in turns:
            assert member.queue.enqueue(SimpleNamespace(intent=turn), Priority.NORMAL)
        await member.busy.wait()
        return member

    yield _join
    for member in crew:  # a stop that was cut short, or never asked, leaves them running
        member.release.set()
        await member.queue.shutdown()


def _vessel(tmp_path: Path, queues: dict[str, Any]) -> tuple[BareRuntime, asyncio.Event]:
    """A bare runtime with these queues on its bus, and the event its stop sets in the step before the queues."""
    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config, started=True)
    queues_are_next = asyncio.Event()

    async def turns_stop() -> None:
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=turns_stop))
    runtime.intent_bus = SimpleNamespace(close_to_new_dispatches=lambda: None, _agent_queues=queues)
    return runtime, queues_are_next


class _Terminal:
    """``probos`` at a terminal whose shell has ended: the real ``_boot_and_run`` and the real shutdown()."""

    def __init__(self, runtime: BareRuntime, monkeypatch: pytest.MonkeyPatch) -> None:
        self.exits: list[int] = []
        self.out = io.StringIO()

        async def boot(*args: Any, **kwargs: Any) -> tuple[Any, Any, Console]:
            return runtime, runtime.config, Console(file=self.out, width=200)

        async def run() -> None:
            return None

        async def stop(reason: str = "") -> None:
            await shutdown(runtime, reason)  # type: ignore[arg-type]

        runtime.stop = stop
        monkeypatch.setattr(main_module, "_boot_runtime", boot)
        monkeypatch.setattr(main_module, "ProbOSShell", lambda *args, **kwargs: SimpleNamespace(run=run))
        monkeypatch.setattr(main_module.os, "_exit", self.exits.append)
        self.task = asyncio.create_task(main_module._boot_and_run())

    async def leave(self) -> None:
        """End the task while os._exit is still the double."""
        await _end(self.task)


async def _end(task: asyncio.Task[None]) -> None:
    task.cancel()
    await asyncio.wait({task})


async def _reached(event: asyncio.Event, task: asyncio.Task[None]) -> bool:
    """Wait until ``event`` is set or the task has ended, whichever comes first. No clock is read."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, task}, return_when=asyncio.FIRST_COMPLETED)
    waiter.cancel()
    return event.is_set()


async def _turns_of_the_loop() -> None:
    for _ in range(50):
        await asyncio.sleep(0)


@contextmanager
def _clock_ahead(monkeypatch: pytest.MonkeyPatch, seconds: float) -> Iterator[None]:
    """Move the event loop's clock ahead, so that every timer of a shorter length is due in the next turn."""
    loop = asyncio.get_running_loop()
    clock = loop.time
    with monkeypatch.context() as patch:
        patch.setattr(loop, "time", lambda: clock() + seconds)
        yield


def _stop_line(caplog: pytest.LogCaptureFixture) -> str:
    [record] = [record for record in caplog.records if record.name == _STOP_LOGGER]
    return record.getMessage()


async def test_busy_crew_members_share_one_wait_when_the_vessel_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, join: _Join,
) -> None:
    """On 2026-12-24 the stretch of the stop that holds the queues took 45 s."""
    crew = [await join(name, "turn") for name in ("first", "second", "third")]
    runtime, queues_are_next = _vessel(tmp_path, {member.name: member.queue for member in crew})

    stop = asyncio.create_task(shutdown(runtime, reason="together"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        assert [member.ended for member in crew] == [[], [], []]  # each turn still has its grace

        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
            assert [member.ended for member in crew] == [["turn"], ["turn"], ["turn"]]
        await stop
    finally:
        await _end(stop)

    assert runtime._started is False


async def test_no_crew_member_starts_another_turn_once_the_queues_are_asked_to_stop(
    tmp_path: Path, join: _Join,
) -> None:
    first = await join("first", "long")
    second = await join("second", "now", "next")
    runtime, queues_are_next = _vessel(tmp_path, {"first": first.queue, "second": second.queue})

    stop = asyncio.create_task(shutdown(runtime, reason="backlog"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        second.release.set()
        await _turns_of_the_loop()
        assert first.ended == []  # the first member's turn still holds the stop
        assert second.began == ["now"] and second.ended == ["now"]

        first.release.set()
        await stop
    finally:
        await _end(stop)


async def test_a_turn_that_can_end_as_the_queue_step_begins_is_the_last_one_of_its_crew_member(
    tmp_path: Path, join: _Join,
) -> None:
    """Both processors are due before any task the queue step creates, so only a request made at once is in time."""
    crew = [await join(name, "now", "next") for name in ("first", "second")]
    runtime, _ = _vessel(tmp_path, {member.name: member.queue for member in crew})

    async def both_turns_can_end() -> None:  # the step before the queues; it returns without a suspension
        for member in crew:
            member.release.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=both_turns_can_end))
    await shutdown(runtime, reason="ready at entry")  # type: ignore[arg-type]

    assert [member.began for member in crew] == [["now"], ["now"]]
    assert [member.ended for member in crew] == [["now"], ["now"]]


async def test_a_queue_that_is_stopped_by_itself_starts_no_other_turn(join: _Join) -> None:
    """The bus stops one queue alone when its agent is removed; nobody calls request_shutdown() for it."""
    member = await join("removed", "now", "next")

    member.release.set()
    await member.queue.shutdown()

    assert member.began == ["now"] and member.ended == ["now"]


async def test_queues_of_an_older_build_stop_in_the_same_wait_as_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, join: _Join,
) -> None:
    """A console that was updated while it ran loads the new stop code at its stop, over the queues it already has."""
    older = [await join(name, "turn") for name in ("older one", "older two")]
    newer = await join("newer", "now", "next")
    queues: dict[str, Any] = {member.name: _QueueOfAnOlderBuild(member.queue) for member in older}
    runtime, queues_are_next = _vessel(tmp_path, {**queues, "newer": newer.queue})

    async def the_newer_turn_can_end() -> None:  # the step before the queues; it returns without a suspension
        newer.release.set()
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=the_newer_turn_can_end))

    stop = asyncio.create_task(shutdown(runtime, reason="two builds"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        assert not stop.done()  # a queue without the request does not end the stop
        assert newer.began == ["now"] and newer.ended == ["now"]  # told at once, although it stands last
        assert [member.ended for member in older] == [[], []]

        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
            assert [member.ended for member in older] == [["turn"], ["turn"]]
        await stop
    finally:
        await _end(stop)

    assert runtime._started is False


async def test_the_turn_an_older_queue_is_in_when_its_shutdown_first_runs_is_its_last(
    tmp_path: Path, join: _Join,
) -> None:
    """Nothing but its ``shutdown()`` tells such a queue. How many waiting turns it starts before that first runs is
    an accepted cost of the update and is not asserted here; that it starts none afterwards is."""
    member = await join("older", "now", "fast", "fast", "long", "last")
    long_can_end = member.own_release["long"] = asyncio.Event()
    runtime, queues_are_next = _vessel(tmp_path, {"older": _QueueOfAnOlderBuild(member.queue)})

    async def the_first_turn_can_end() -> None:  # the step before the queues; it returns without a suspension
        member.release.set()
        queues_are_next.set()

    runtime.recreation_service = SimpleNamespace(turns=SimpleNamespace(stop=the_first_turn_can_end))

    stop = asyncio.create_task(shutdown(runtime, reason="older backlog"))  # type: ignore[arg-type]
    try:
        assert await _reached(queues_are_next, stop)
        await _turns_of_the_loop()
        long_can_end.set()
        await stop
        await _turns_of_the_loop()
        assert "last" not in member.began
    finally:
        long_can_end.set()
        await _end(stop)


@pytest.mark.parametrize("rollback", [False, True], ids=["normal", "rollback"])
async def test_a_queue_that_fails_to_stop_does_not_keep_the_others_from_stopping(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, rollback: bool,
) -> None:
    caplog.set_level(logging.WARNING, logger=_SHUTDOWN_LOGGER)
    error = RuntimeError("the queue did not stop")
    asked: list[str] = []

    async def fails() -> None:
        asked.append("first")
        raise error

    async def stops() -> None:
        asked.append("second")

    runtime, _ = _vessel(tmp_path, {
        "first": SimpleNamespace(request_shutdown=lambda: None, shutdown=fails),
        "second": SimpleNamespace(request_shutdown=lambda: None, shutdown=stops),
    })

    if rollback:
        runtime._started = False
        await shutdown(runtime, reason="startup_failed", rollback=True)  # type: ignore[arg-type]
        [record] = [record for record in caplog.records if "'cognitive queue shutdown'" in record.getMessage()]
        assert "agent first;" in record.getMessage()
        assert record.exc_info and record.exc_info[1] is error
    else:
        with pytest.raises(RuntimeError) as raised:
            await shutdown(runtime, reason="normal")  # type: ignore[arg-type]
        assert raised.value is error

    assert asked == ["first", "second"]


async def test_a_terminal_stop_with_a_busy_crew_member_ends_by_itself_and_the_next_boot_reads_it_as_clean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, join: _Join,
) -> None:
    """From the terminal to the next boot. The log of eight stops between 2026-11-28 and 2026-12-18 ends in the
    stretch that holds the queues; what held each of them is not known."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    member = await join("busy", "turn")
    runtime, queues_are_next = _vessel(tmp_path, {"busy": member.queue})
    ledger = str(tmp_path / "vessel_clock.db")
    clock = VesselClock(db_path=ledger)
    await clock.start()
    runtime.vessel_clock = clock

    terminal = _Terminal(runtime, monkeypatch)
    try:
        assert await _reached(queues_are_next, terminal.task)
        await _turns_of_the_loop()
        with _clock_ahead(monkeypatch, _INFLIGHT_GRACE_SECONDS + 1.0):
            await _turns_of_the_loop()
        await terminal.task

        assert _stop_line(caplog).startswith("BF-1047: runtime.stop() returned; the console path ")
        assert terminal.exits == [0]
        assert member.ended == ["turn"]

        next_run = VesselClock(db_path=ledger, wall_fn=lambda: time.time() + 60.0)
        try:
            stasis = await next_run.start()
        finally:
            await next_run.stop()
        assert stasis is not None and stasis.stop == "clean"
    finally:
        await terminal.leave()
        await clock.stop()


async def test_a_terminal_stop_that_hangs_is_ended_by_the_bound_and_not_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    runtime, _ = _vessel(tmp_path, {})
    entered = asyncio.Event()

    async def hangs() -> None:
        entered.set()
        await asyncio.Event().wait()

    runtime.acm = SimpleNamespace(stop=hangs)

    terminal = _Terminal(runtime, monkeypatch)
    try:
        assert await _reached(entered, terminal.task)
        with _clock_ahead(monkeypatch, 30.0):
            await _turns_of_the_loop()
            assert not terminal.task.done()
        with _clock_ahead(monkeypatch, 61.0):
            await _turns_of_the_loop()
            assert terminal.task.done()
        await terminal.task
    finally:
        await terminal.leave()

    assert _stop_line(caplog).startswith(
        "BF-1047: the 60 s bound ended runtime.stop() (wait_for raised TimeoutError); the console path "
    )
    assert "timed out (60s)" in terminal.out.getvalue()
    assert terminal.exits == [0]


def test_the_bound_leaves_room_for_a_running_dream_and_a_busy_crew() -> None:
    """A step limit that is raised past the bound would bring the cut stops back."""
    steps = (
        LONG_RUN_SETTLE_SECONDS + SHUTDOWN_WRITE_GRACE_S + SHUTDOWN_DISPATCH_GRACE_S
        + MemoryConfig().shutdown_drain_timeout_s
        + _INFLIGHT_GRACE_SECONDS + _CANCEL_GRACE_SECONDS
    )
    shed_messages = 5.0  # the last wait of AgentCognitiveQueue.shutdown()
    assert main_module._RUNTIME_STOP_BOUND_S >= steps + shed_messages
