"""BF-1047 (#2106), slice 1: a second shutdown request does not end a running stop, and a bounded stop
writes how it ended, with the step it reached, to probos.log.

The route's process exit belongs to the path whose runtime.stop() entered shutdown() first: a request
that finds shutdown_has_started(runtime) True after its start delay calls neither runtime.stop() nor the
exit. The console and server paths of __main__ await their bounded stop through _await_runtime_stop,
which keeps their console messages and writes one WARNING line to the probos.stop logger naming the
outcome, the seconds since the bounded stop began and shutdown_step_reached(runtime). No test waits out a
stop: a held stop waits on an asyncio.Event, the bound case times out a stop that never returns, and the
route's exit is replaced through the module name _exit_process.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from rich.console import Console

import probos.__main__ as main_module
from probos.api import create_app
from probos.config import MemoryConfig, SystemConfig
from probos.routers import system as system_routes
from probos.runtime import ProbOSRuntime
from probos.startup.shutdown import shutdown, shutdown_has_started, shutdown_step_reached
from tests.fixtures.runtime_lifecycle import BareRuntime

_ROUTE_LOGGER = "probos.routers.system"
_STOP_LOGGER = "probos.stop"
_SHUTDOWN = "/api/system/shutdown"


def _no_waits() -> SystemConfig:
    return SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))


class _HeldStop:
    """runtime.stop() as the route sees it.

    The first call marks the stop started, as shutdown() does before its first await, sets ``entered``
    and waits for ``release``. A later call returns at once, as the BF-598 guard makes shutdown() do.
    """

    def __init__(self, runtime: Any) -> None:
        self._runtime = runtime
        self.calls: list[str] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, reason: str = "") -> None:
        self.calls.append(reason)
        if self.entered.is_set():
            return
        self._runtime._shutdown_started = True
        self.entered.set()
        await self.release.wait()


class _HangingStop:
    """A component whose stop() never returns: it sets ``entered`` and waits on an event nobody sets."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def stop(self) -> None:
        self.entered.set()
        await asyncio.Event().wait()


def _route_runtime() -> Any:
    runtime = MagicMock(spec=ProbOSRuntime)
    runtime._started = True
    return runtime


def _route_app(runtime: Any) -> tuple[Any, list[asyncio.Task[Any]]]:
    """The real app with its task tracker wrapped, so the test holds every task the route schedules."""
    app = create_app(runtime)
    scheduled: list[asyncio.Task[Any]] = []
    real_track_task = app.state.track_task

    def spy_track_task(coro: Any, *, name: str | None = None) -> asyncio.Task[Any]:
        task = real_track_task(coro, name=name)
        scheduled.append(task)
        return task

    app.state.track_task = spy_track_task
    return app, scheduled


def _route_refusals(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == _ROUTE_LOGGER and record.getMessage().startswith("BF-1047: ")
    ]


def _stop_lines(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == _STOP_LOGGER]


@pytest.fixture
def exits(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The route's process exit, replaced: each call appends its status instead of ending the process."""
    statuses: list[int] = []
    monkeypatch.setattr(system_routes, "_exit_process", statuses.append)
    return statuses


async def test_a_second_request_during_a_held_stop_does_not_end_the_process_before_the_first_stop_returns(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """The acceptance case: the first request's stop is held open and the second request arrives while
    it runs. Until ``release`` the process has not been ended and stop() ran once; after it, the first
    request ends the process once. Both answers are the route's usual answer."""
    monkeypatch.setattr(system_routes, "SHUTDOWN_START_DELAY_S", 0.0)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    held = _HeldStop(runtime)
    runtime.stop = held
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(_SHUTDOWN, json={"reason": "first"})
        await asyncio.wait_for(held.entered.wait(), timeout=10)
        second = await client.post(_SHUTDOWN, json={"reason": "second"})
        assert len(scheduled) == 2
        await asyncio.wait_for(scheduled[1], timeout=10)

        assert exits == []
        assert held.calls == ["first"]
        assert not scheduled[0].done()

        held.release.set()
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert exits == [0]
    assert held.calls == ["first"]
    assert first.status_code == 200 and second.status_code == 200
    assert first.json() == {"status": "shutting_down", "reason": "first"}
    assert second.json() == {"status": "shutting_down", "reason": "second"}
    [refusal] = _route_refusals(caplog)
    assert "found a stop already running" in refusal and "reason='second'" in refusal


async def test_two_requests_answered_inside_the_start_delay_run_one_stop_and_end_the_process_once(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """Two presses inside the start delay: both tasks are asleep when the second answer returns. The
    first to wake runs the stop; the second wakes after it and finds the stop running. A check made
    before the delay would let both call runtime.stop(). The assertions hold whatever the timing; both
    answers normally return well inside the 0.2 s delay."""
    monkeypatch.setattr(system_routes, "SHUTDOWN_START_DELAY_S", 0.2)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    held = _HeldStop(runtime)
    runtime.stop = held
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(_SHUTDOWN, json={"reason": "first"})
        await client.post(_SHUTDOWN, json={"reason": "second"})
        assert len(scheduled) == 2
        await asyncio.wait_for(held.entered.wait(), timeout=10)
        await asyncio.wait_for(scheduled[1], timeout=10)

        assert exits == []
        assert held.calls == ["first"]

        held.release.set()
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert exits == [0]
    assert held.calls == ["first"]
    assert len(_route_refusals(caplog)) == 1


async def test_a_request_during_a_stop_another_path_began_neither_stops_nor_ends_the_process(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """The console or server path's shutdown() has begun (its flag is set) when the Bridge request
    arrives: that path owns the exit, and the request's answer is the usual one."""
    monkeypatch.setattr(system_routes, "SHUTDOWN_START_DELAY_S", 0.0)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    runtime._shutdown_started = True
    runtime.stop = AsyncMock()
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(_SHUTDOWN, json={"reason": "late"})
        assert len(scheduled) == 1
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert response.status_code == 200
    assert response.json() == {"status": "shutting_down", "reason": "late"}
    runtime.stop.assert_not_awaited()
    assert exits == []
    [refusal] = _route_refusals(caplog)
    assert "found a stop already running" in refusal and "reason='late'" in refusal


@pytest.mark.parametrize(
    ("attribute", "step"),
    [("knowledge_edges", "knowledge edge store stop"), ("acm", "ACM stop")],
    ids=["sidecar", "named-step"],
)
async def test_the_bound_ending_a_stop_that_hangs_in_a_step_writes_that_step_to_the_stop_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, attribute: str, step: str,
) -> None:
    """The real shutdown() on a bare runtime hangs in one step; the server path's helper awaits it
    through asyncio.wait_for, whose bound fires on a stop that never returns. The line names the 10 s
    bound and the step the stop had entered. "sidecar" hangs in the runtime SQLite sidecar step, after
    the elastic team store; "named-step" hangs in a step the shutdown step guard names."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    runtime = BareRuntime(tmp_path / "data", config=_no_waits(), started=True)
    hanging = _HangingStop()
    setattr(runtime, attribute, hanging)
    assert shutdown_has_started(runtime) is False
    assert shutdown_step_reached(runtime) == ""

    stop_task = asyncio.create_task(shutdown(runtime, "bf1047"))
    await asyncio.wait_for(hanging.entered.wait(), timeout=10)
    out = io.StringIO()
    returned = await main_module._await_runtime_stop(
        runtime, Console(file=out, width=200), "server", asyncio.wait_for(stop_task, timeout=0.01),
    )

    assert returned is False
    assert stop_task.cancelled()
    assert shutdown_has_started(runtime) is True
    assert shutdown_step_reached(runtime) == step
    assert "timed out (10s)" in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(
        "BF-1047: the 10 s bound ended runtime.stop() (wait_for raised TimeoutError); "
        "the server path ends the process next (os._exit), "
    )
    assert message.endswith(f"s after the bounded stop began; last named shutdown step entered: {step!r}")


async def _stop_returns() -> None:
    return None


async def _stop_raises() -> None:
    raise RuntimeError("boom")


async def _stop_interrupted() -> None:
    raise SystemExit(3)


@pytest.mark.parametrize(
    ("make_stop", "returned", "printed", "outcome", "with_traceback"),
    [
        (_stop_returns, True, " done", "runtime.stop() returned", False),
        (_stop_raises, False, " warn: boom", "runtime.stop() raised", True),
        (
            _stop_interrupted,
            False,
            " interrupted",
            "runtime.stop() was interrupted (KeyboardInterrupt or SystemExit)",
            False,
        ),
    ],
    ids=["returned", "raised", "interrupted"],
)
async def test_each_end_of_the_bounded_stop_keeps_its_console_message_and_writes_one_stop_line(
    caplog: pytest.LogCaptureFixture,
    make_stop: Any,
    returned: bool,
    printed: str,
    outcome: str,
    with_traceback: bool,
) -> None:
    """Each outcome prints the console message the paths printed before and writes one line naming the
    outcome, the path and the step reached; only a stop that raised carries its traceback."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    out = io.StringIO()
    runtime = SimpleNamespace(_shutdown_step_reached="ACM stop")

    result = await main_module._await_runtime_stop(
        runtime, Console(file=out, width=200), "console", make_stop(),
    )

    assert result is returned
    assert printed in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(f"BF-1047: {outcome}; the console path ends the process next (os._exit), ")
    assert message.endswith("s after the bounded stop began; last named shutdown step entered: 'ACM stop'")
    assert (record.exc_info is not None) is with_traceback


async def test_a_cancelled_bounded_stop_still_writes_its_line_and_the_cancellation_goes_on(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A cancellation of the task awaiting the stop: the line is written in the helper's finally and
    the cancellation reaches the caller, whose own finally ends the process."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    entered = asyncio.Event()

    async def held() -> None:
        entered.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(
        main_module._await_runtime_stop(
            SimpleNamespace(), Console(file=io.StringIO(), width=200), "console", held(),
        )
    )
    await asyncio.wait_for(entered.wait(), timeout=10)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=10)

    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert message.startswith(
        "BF-1047: runtime.stop() did not finish (the task awaiting it was cancelled); "
        "the console path ends the process next (os._exit), "
    )
    assert message.endswith("last named shutdown step entered: ''")


def test_the_readers_report_nothing_for_a_runtime_whose_shutdown_never_began(tmp_path: Path) -> None:
    """BareRuntime answers every unknown name with None and a bare MagicMock with a MagicMock; neither
    is a step name or the bool True. A SimpleNamespace has neither attribute."""
    for runtime in (BareRuntime(tmp_path / "data"), MagicMock(), SimpleNamespace()):
        assert shutdown_step_reached(runtime) == ""
        assert shutdown_has_started(runtime) is False


def test_the_route_ends_the_process_with_os_exit_after_a_one_second_delay_by_default() -> None:
    assert system_routes._exit_process is os._exit
    assert system_routes.SHUTDOWN_START_DELAY_S == 1.0
