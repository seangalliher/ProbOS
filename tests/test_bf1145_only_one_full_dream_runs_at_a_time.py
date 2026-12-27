"""BF-1145 (#1820): only one full dream runs at a time, and whoever asks for a second one is told so.

The refusal is matched as a ``RuntimeError`` by its text, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import io
import json
import time
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.agents.medical.surgeon import SurgeonAgent
from probos.cognitive.dreaming import DreamScheduler
from probos.experience.commands.commands_memory import cmd_dream
from probos.types import DreamReport

SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
REFUSAL = "a full dream is already running, so no second one was started"
ORDER = {"llm_output": json.dumps({"action": "force_dream", "target": "system", "reason": "test"})}


class _Engine:
    """Its first full dream runs until ``finish`` is set; every later one ends at once."""

    def __init__(self, failure: Exception | None = None) -> None:
        self.runs = 0
        self.failure = failure
        self.started = asyncio.Event()
        self.finish = asyncio.Event()

    async def micro_dream(self) -> dict[str, Any]:
        return {"episodes_replayed": 0}

    async def proactive_procedure_scan(self) -> dict[str, Any]:
        return {}

    async def dream_cycle(self) -> DreamReport:
        self.runs += 1
        run = self.runs
        self.started.set()
        if run == 1:
            await self.finish.wait()
            if self.failure is not None:
                raise self.failure
        return DreamReport(episodes_replayed=run)


@contextlib.asynccontextmanager
async def _dreaming(scheduler: DreamScheduler, engine: _Engine) -> AsyncIterator[asyncio.Task[DreamReport]]:
    """A forced dream that is running inside the block and has ended after it."""
    first = asyncio.create_task(scheduler.force_dream())
    await asyncio.wait_for(engine.started.wait(), 30)
    try:
        yield first
    finally:
        engine.finish.set()
        await asyncio.gather(first, return_exceptions=True)


def _surgeon(scheduler: DreamScheduler) -> tuple[SurgeonAgent, AsyncMock]:
    log = AsyncMock()
    agent = SurgeonAgent(llm_client=MagicMock())
    agent._runtime = SimpleNamespace(dream_scheduler=scheduler, event_log=SimpleNamespace(log=log))
    return agent, log


# G1
async def test_a_second_forced_dream_is_refused_and_leaves_the_first_alone() -> None:
    engine, detector, calls = _Engine(), MagicMock(), []
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    scheduler.set_callbacks(pre_dream=lambda: calls.append("pre"), post_dream=lambda report: calls.append("post"))
    scheduler.set_emergent_detector(detector)
    async with _dreaming(scheduler, engine) as first:
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
        assert scheduler.is_dreaming is True
        assert (engine.runs, calls) == (1, ["pre"])
        assert [call.args for call in detector.set_dreaming.call_args_list] == [(True,)]
    assert (await first).episodes_replayed == 1
    assert scheduler.is_dreaming is False and calls == ["pre", "post"]
    assert (await scheduler.force_dream()).episodes_replayed == 2  # the admission is free again


# G2
async def test_a_forced_dream_is_refused_while_the_idle_dream_runs() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(
        engine, idle_threshold_seconds=0.0, dream_interval_seconds=3600.0,  # type: ignore[arg-type]
    )
    scheduler._last_dream_time = time.monotonic() - 7200.0  # one idle dream is due, and no second one in this test
    scheduler.start()
    try:
        await asyncio.wait_for(engine.started.wait(), 30)
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
        assert scheduler.is_dreaming is True and engine.runs == 1
        engine.finish.set()
        for _ in range(1000):
            if not scheduler.is_dreaming:
                break
            await asyncio.sleep(0.01)
        assert scheduler.is_dreaming is False
        assert scheduler.last_dream_report is not None and scheduler.last_dream_report.episodes_replayed == 1
    finally:
        engine.finish.set()
        await scheduler.stop()


# G3
@pytest.mark.parametrize("ending", ["raises", "cancelled"])
async def test_a_dream_that_fails_releases_the_admission(ending: str) -> None:
    engine = _Engine(failure=ValueError("the model is down") if ending == "raises" else None)
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    async with _dreaming(scheduler, engine) as first:
        if ending == "cancelled":
            first.cancel()
    with pytest.raises(ValueError if ending == "raises" else asyncio.CancelledError):
        await first
    assert scheduler.is_dreaming is False
    assert (await scheduler.force_dream()).episodes_replayed == 2


# G4
async def test_the_captains_command_says_that_a_dream_is_running() -> None:
    engine, out = _Engine(), io.StringIO()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    runtime: Any = SimpleNamespace(dream_scheduler=scheduler)
    console = Console(file=out, width=200)
    async with _dreaming(scheduler, engine):
        await cmd_dream(runtime, console, "now")
        assert "full dream is already running, so no second one was started" in out.getvalue()
        assert "Dream Report" not in out.getvalue() and engine.runs == 1
    await cmd_dream(runtime, console, "now")
    assert "Dream Report" in out.getvalue() and engine.runs == 2


# G5
async def test_the_surgeon_is_refused_and_says_so() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    agent, log = _surgeon(scheduler)
    async with _dreaming(scheduler, engine):
        result = await agent.act(ORDER)
        assert engine.runs == 1
    assert result["success"] is False and REFUSAL in result["error"]
    assert log.await_args is not None and log.await_args.kwargs["detail"].endswith("success=False")


# G6
async def test_the_surgeons_own_dream_holds_the_admission() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    agent, _log = _surgeon(scheduler)
    order = asyncio.create_task(agent.act(ORDER))
    try:
        await asyncio.wait_for(engine.started.wait(), 30)
        assert scheduler.is_dreaming is True
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
    finally:
        engine.finish.set()
        result = await order
    assert result["success"] is True and scheduler.is_dreaming is False
    assert scheduler.last_dream_report is not None and scheduler.last_dream_report.episodes_replayed == 1


# G7
def test_only_the_scheduler_and_the_organ_start_a_full_dream() -> None:
    """The organ (AD-1035) calls the engine it was given, and none is given: wiring one means joining the admission."""
    calls: Counter[str] = Counter()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8-sig")
        if "dream_cycle" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "dream_cycle":
                calls[path.relative_to(SRC).as_posix()] += 1
    assert calls == {"cognitive/dreaming.py": 2, "cognitive/dreaming_organ.py": 1}


# G8
@pytest.mark.parametrize("failing", ["detector", "callback"])
async def test_a_forced_dream_that_cannot_start_releases_the_admission(failing: str) -> None:
    engine, detector = _Engine(), MagicMock()
    engine.finish.set()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    scheduler.set_emergent_detector(detector)
    failure = ValueError("no detector") if failing == "detector" else asyncio.CancelledError()
    if failing == "detector":
        detector.set_dreaming.side_effect = [failure, None, None, None]
    else:
        scheduler.set_callbacks(pre_dream=MagicMock(side_effect=[failure, None]))
    with pytest.raises(type(failure)):
        await scheduler.force_dream()
    assert scheduler.is_dreaming is False and engine.runs == 0
    assert detector.set_dreaming.call_args.args == (False,)
    assert (await scheduler.force_dream()).episodes_replayed == 1


# G9
async def test_an_idle_dream_that_cannot_start_releases_the_admission() -> None:
    engine, detector = _Engine(), MagicMock()
    engine.finish.set()
    detector.set_dreaming.side_effect = [ValueError("no detector"), None, None, None]
    scheduler = DreamScheduler(
        engine, idle_threshold_seconds=0.0, dream_interval_seconds=3600.0,  # type: ignore[arg-type]
    )
    scheduler.set_emergent_detector(detector)
    scheduler._last_dream_time = time.monotonic() - 7200.0  # one idle dream is due
    scheduler.start()
    try:
        async with asyncio.timeout(30):
            while not detector.set_dreaming.called:
                await asyncio.sleep(0.01)
        assert scheduler.is_dreaming is False and engine.runs == 0
        assert (await scheduler.force_dream()).episodes_replayed == 1  # before the monitor's next tick, a second later
    finally:
        await scheduler.stop()
    assert [call.args for call in detector.set_dreaming.call_args_list] == [(True,), (False,), (True,), (False,)]
