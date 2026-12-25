"""BF-1047 (#2106), slice 2a: shutdown() saves working memory at its start and freezes it near its end.

The real shutdown() runs on a bare runtime with a real SQLite working-memory store, which already holds a row of the
previous session. A stop that is cut short in a held step keeps this session's entry; a normal stop also keeps what
came after the first write; a rollback writes nothing. No test waits for a length of time: a held step sets an event
and waits for ever, and the test then cancels the stop, as the bound of the console and server paths does.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.working_memory_store import WorkingMemoryStore
from probos.config import MemoryConfig, SystemConfig
from probos.startup.shutdown import shutdown
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from tests.fixtures.runtime_lifecycle import BareRuntime

_SHUTDOWN_LOGGER = "probos.startup.shutdown"
_EARLY = "AD-573: Saved working memory of 1 agents at the start of the stop"
_EARLY_FAILED = "AD-573: Working memory save at the start of the stop failed: "
_LATE = "AD-573: Froze working memory for 1 agents"

_PREVIOUS = "held in the previous session"
_THIS = "held in this session"
_LAST = "added after the first write"
_A_DAY = 86_400.0


def _memory(content: str) -> AgentWorkingMemory:
    memory = AgentWorkingMemory()
    memory.record_action(content, source="proactive")
    return memory


class _Vessel:
    """A bare runtime with one crew member, one agent that is not crew, and a real store on disk."""

    def __init__(self, tmp_path: Path) -> None:
        config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
        self.runtime = BareRuntime(tmp_path / "data", config=config, started=True)
        self._db_path = str(tmp_path / "working_memory.db")
        self.store = self._new_store()
        self.runtime.working_memory_store = self.store
        self.memory = _memory(_THIS)

    def _new_store(self) -> WorkingMemoryStore:
        return WorkingMemoryStore(connection_factory=SQLiteConnectionFactory(), db_path=self._db_path)

    async def start(self) -> None:
        await self.store.start()
        await self.store.save_all({"crew-1": _memory(_PREVIOUS).to_dict()})
        members = (("crew-1", "counselor", self.memory), ("tool-1", "calculator", _memory("not a crew member's")))
        for agent_id, agent_type, memory in members:
            await self.runtime.registry.register(SimpleNamespace(
                id=agent_id, agent_type=agent_type, pool="p", is_alive=False, working_memory=memory,
            ))

    async def on_disk(self) -> dict[str, list[str]]:
        """What the next boot would load, read through a second connection: the actions by agent."""
        reader = self._new_store()
        await reader.start()
        try:
            rows = await reader.load_all()
        finally:
            await reader.stop()
        return {agent_id: [entry["content"] for entry in state["recent_actions"]] for agent_id, state in rows.items()}


@pytest.fixture
async def vessel(tmp_path: Path) -> AsyncIterator[_Vessel]:
    built = _Vessel(tmp_path)
    await built.start()
    yield built
    await built.store.stop()  # a stop that was cut short leaves it running


class _WardRoom:
    """The Ward Room as shutdown() uses it; ``on_post`` runs inside the All Hands post."""

    is_started = True

    def __init__(self, on_post: Callable[[], Awaitable[None]]) -> None:
        self._on_post = on_post

    async def get_channel_by_name(self, name: str) -> Any:
        return SimpleNamespace(id="all-hands")

    async def create_thread(self, **kwargs: Any) -> None:
        await self._on_post()

    async def stop_prune_loop(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _HeldStep:
    """A step of the stop that sets ``entered`` and never returns by itself."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def __call__(self, **kwargs: Any) -> None:
        self.entered.set()
        await asyncio.Event().wait()


class _HeldSave:
    """The store's real ``save_all``, held until ``release`` is set."""

    def __init__(self, store: WorkingMemoryStore) -> None:
        self._save_all = store.save_all
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, states: dict[str, dict[str, Any]]) -> None:
        self.entered.set()
        await self.release.wait()
        await self._save_all(states)


def _last_turn_during_the_post(vessel: _Vessel) -> list[dict[str, list[str]]]:
    """Give the vessel a Ward Room. Each post notes what is on disk, then the crew member adds one more entry."""
    posts: list[dict[str, list[str]]] = []

    async def on_post() -> None:
        posts.append(await vessel.on_disk())
        vessel.memory.record_action(_LAST, source="proactive")

    vessel.runtime.ward_room = _WardRoom(on_post)
    return posts


async def _reached(event: asyncio.Event, stop: asyncio.Task[None]) -> bool:
    """Wait until ``event`` is set or the stop has ended, whichever comes first. No clock is read."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, stop}, return_when=asyncio.FIRST_COMPLETED)
    waiter.cancel()
    return event.is_set()


def _memory_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage() for record in caplog.records
        if record.name == _SHUTDOWN_LOGGER and record.getMessage().startswith("AD-573:")
    ]


@pytest.mark.parametrize("held_step", ["dream-drain", "cognitive-queue"])
async def test_a_stop_cut_short_in_a_held_step_keeps_this_sessions_working_memory(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture, held_step: str,
) -> None:
    """The live cases: one stop ended in Phase 1 while a dream ran, others in Phase 2 before the freeze."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    held = _HeldStep()
    if held_step == "dream-drain":
        vessel.runtime.dream_scheduler = SimpleNamespace(stop_gracefully=held)
    else:
        vessel.runtime.intent_bus = SimpleNamespace(
            close_to_new_dispatches=lambda: None,
            _agent_queues={"crew-1": SimpleNamespace(request_shutdown=lambda: None, shutdown=held)},
        )

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="cut short"))
    try:
        assert await _reached(held.entered, stop)
    finally:
        stop.cancel()
        await asyncio.wait({stop})

    assert stop.cancelled()
    await vessel.store.stop()  # as when the process ends: a write that was not committed is gone
    assert await vessel.on_disk() == {"crew-1": [_THIS]}
    assert _memory_lines(caplog) == [_EARLY]


async def test_a_normal_stop_saves_before_the_all_hands_post_and_keeps_what_came_after_it(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    posts = _last_turn_during_the_post(vessel)

    await shutdown(vessel.runtime, reason="normal")

    assert posts == [{"crew-1": [_THIS]}]  # the first write was on disk before the post began
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}
    assert _memory_lines(caplog) == [_EARLY, _LATE]
    assert vessel.runtime._started is False


async def test_each_stop_writes_one_freeze_line_after_its_early_line(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """#2106 counts the "Froze working memory" lines against the stop records, so the early line must not be one."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)

    await shutdown(vessel.runtime, reason="normal")

    messages = [record.getMessage() for record in caplog.records if record.name == _SHUTDOWN_LOGGER]
    expected = ["ProbOS shutting down...", _EARLY, "Shutdown grace period (0s)...", _LATE]
    assert [message for message in messages if message in expected] == expected
    assert sum("Froze working memory" in message for message in messages) == 1


async def test_a_rollback_writes_no_working_memory(vessel: _Vessel, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    vessel.runtime._started = False

    await shutdown(vessel.runtime, reason="startup_failed", rollback=True)

    assert await vessel.on_disk() == {"crew-1": [_PREVIOUS]}
    assert _memory_lines(caplog) == []


async def test_a_first_save_that_fails_stops_neither_the_teardown_nor_the_freeze(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """A real failure of the real store: a state that is not JSON raises inside its transaction, which it rolls
    back. The cause is gone by the time of the freeze, which then writes on the same connection."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    parts: list[object] = [object()]  # record_action copies the metadata but keeps this list
    vessel.memory.record_action(_LAST, source="proactive", metadata={"parts": parts})
    posts: list[dict[str, list[str]]] = []

    async def on_post() -> None:
        posts.append(await vessel.on_disk())
        parts.clear()

    vessel.runtime.ward_room = _WardRoom(on_post)

    await shutdown(vessel.runtime, reason="normal")

    assert posts == [{"crew-1": [_PREVIOUS]}]
    lines = _memory_lines(caplog)
    assert len(lines) == 2 and lines[0].startswith(_EARLY_FAILED) and lines[1] == _LATE
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}
    assert "llm_client.close" in vessel.runtime.calls
    assert vessel.runtime._started is False


async def test_a_slow_first_save_is_waited_for(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No timeout stands around the first write: a cancelled write leaves its transaction in the way of the freeze.
    The event loop's clock is moved a day ahead while the write is held, so a timer of any shorter length is due."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    posts = _last_turn_during_the_post(vessel)
    held = _HeldSave(vessel.store)
    vessel.store.save_all = held  # type: ignore[method-assign]
    loop = asyncio.get_running_loop()
    clock = loop.time

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="normal"))
    try:
        assert await _reached(held.entered, stop)
        with monkeypatch.context() as patch:
            patch.setattr(loop, "time", lambda: clock() + _A_DAY)
            for _ in range(20):
                await asyncio.sleep(0)
        assert not stop.done()
        assert posts == [] and _memory_lines(caplog) == []
        held.release.set()
        await stop
    finally:
        held.release.set()
        stop.cancel()
        await asyncio.wait({stop})

    assert posts == [{"crew-1": [_THIS]}]
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}


async def test_a_cancellation_during_the_first_save_ends_the_stop(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """The bound can expire inside the write itself: the stop ends there and the previous row stays."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    held = _HeldSave(vessel.store)
    vessel.store.save_all = held  # type: ignore[method-assign]

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="cut short"))
    try:
        assert await _reached(held.entered, stop)
    finally:
        stop.cancel()
        held.release.set()  # after the cancellation, so it matters only to a stop that swallowed it
        await asyncio.wait({stop})

    assert stop.cancelled()
    assert await vessel.on_disk() == {"crew-1": [_PREVIOUS]}
    assert _memory_lines(caplog) == []
