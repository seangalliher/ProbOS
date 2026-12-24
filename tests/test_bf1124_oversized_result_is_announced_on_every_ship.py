"""BF-1124 (#2244): a build or design result the HXI event stream would drop is announced as a failure on every ship.

The stream drops a whole event for one string or one frame past its bounds, with a log line only. BF-1117 (#2238) made
the two routers measure first, but only on a ship whose bus forwards to peers. These tests run a real intent bus with no
federation handler, the route functions and the real event stream hub, and read what a client receives.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.api_models import BuildRequest, DesignRequest
from probos.events import EventType
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.routers import build as build_router
from probos.routers import design as design_router
from probos.types import IntentMessage, IntentResult
from probos.ws_event_stream import MAX_FRAME_BYTES, MAX_STRING_CHARS, WireValueError, _finalize_frame
from tests.test_ad1133_live_crew_session_refresh import _Runtime, _wait_until
from tests.test_bf997_ws_snapshot_and_work_state_resync import _serve, _stop

ROUTES = ["build", "design"]


def _result(route: str, *texts: str) -> dict[str, Any]:
    """A result that carries ``texts``: a build as the visiting builder makes one (each block holds the file's new text
    and the text it was made against), or a design with the texts among its proposal's risks."""
    if route == "build":
        blocks = [
            {"path": f"src/probos/big_{index}.py", "mode": "modify", "content": text, "base": text}
            for index, text in enumerate(texts)
        ]
        return {
            "file_changes": blocks, "change_count": len(blocks), "llm_output": "done", "builder_source": "visiting",
        }
    return {"proposal": {"title": "t", "risks": list(texts), "build_spec": {"title": "t"}}, "llm_output": texts[0]}


def _announced(route: str) -> tuple[str, dict[str, Any]]:
    reason = build_router.RESULT_DOES_NOT_FIT
    message = f"{route.capitalize()} failed: {reason}"
    return f"{route}_failure", {f"{route}_id": "id-1", "message": message, "error": reason}


async def _run(tmp_path: Path, route: str, **answer: Any) -> SimpleNamespace:
    """Run ``route`` on a ship without federation whose one crew member gives ``answer``: the events the router sent,
    the events a connected client received, and the pending designs."""
    runtime = _Runtime(tmp_path)
    bus = IntentBus(SignalManager())

    async def crew(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="crew-1", **answer)

    bus.subscribe("crew-1", crew, ["build_code", "design_feature"])
    assert bus.forwards_to_peers is False  # premise: no federation handler
    sent: list[tuple[str, dict[str, Any]]] = []
    pending: dict[str, Any] = {}

    def emit_event(event: EventType, data: dict[str, Any]) -> None:
        sent.append((event.value, data))
        runtime.emit(event.value, data)

    rt = SimpleNamespace(intent_bus=bus, emit_event=emit_event)
    hub, socket, connection = await _serve(runtime)
    try:
        await _wait_until(lambda: len(socket.sent) == 1, timeout_s=10.0)  # the snapshot
        if route == "design":
            await design_router._run_design(DesignRequest(feature="f"), "id-1", rt, pending)
        else:
            await build_router._run_build(BuildRequest(title="t", description="d"), "id-1", rt)
        runtime.emit("system_mode", {"mode": "active"})  # frames keep their order, so this one ends the wait
        await _wait_until(lambda: json.loads(socket.sent[-1])["type"] == "system_mode", timeout_s=10.0)
    finally:
        await _stop(hub, connection)
    frames = [json.loads(payload) for payload in socket.sent[1:-1]]
    return SimpleNamespace(sent=sent, received=[(frame["type"], frame["data"]) for frame in frames], pending=pending)


def _names(events: list[tuple[str, dict[str, Any]]]) -> list[str]:
    return [name for name, _ in events]


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("bound", ["string-bound", "frame-bound"])
async def test_a_result_the_stream_would_drop_is_announced_as_a_failure(tmp_path: Path, bound: str, route: str) -> None:
    """T1: one text over the string bound, or texts that pass it and are too large together. The client receives every
    event the router sends, and the last one is the failure with constant text; no design is left to approve."""
    texts = ["value = 1\n" * 7_000] if bound == "string-bound" else ["x" * 60_000] * 5
    if bound == "string-bound":
        assert len(texts[0]) > MAX_STRING_CHARS and 2 * len(json.dumps(texts[0])) < MAX_FRAME_BYTES  # premise
    else:
        assert len(texts[0]) < MAX_STRING_CHARS and sum(map(len, texts)) > MAX_FRAME_BYTES  # premise
    run = await _run(tmp_path, route, success=True, result=_result(route, *texts))
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    assert f"{route}_generated" not in _names(run.sent)
    assert run.received[-1] == _announced(route)
    assert run.pending == {}


@pytest.mark.parametrize("route", ROUTES)
async def test_a_result_that_fits_reaches_the_client_unchanged(tmp_path: Path, route: str) -> None:
    """T2, the control: a text exactly at the string bound arrives whole, and the design waits for approval."""
    result = _result(route, "x" * MAX_STRING_CHARS)
    run = await _run(tmp_path, route, success=True, result=result)
    assert _names(run.received) == _names(run.sent)
    name, data = run.received[-1]
    assert name == f"{route}_generated"
    if route == "build":
        assert data["file_changes"] == result["file_changes"] and run.pending == {}
    else:
        proposal = result["proposal"]
        assert data["risks"] == proposal["risks"] and data["llm_output"] == result["llm_output"]
        assert run.pending == {"id-1": {"proposal": proposal, "build_spec": proposal["build_spec"]}}


@pytest.mark.parametrize("route", ROUTES)
async def test_joined_errors_the_stream_would_drop_are_announced_with_constant_text(tmp_path: Path, route: str) -> None:
    """T3: no crew member succeeded, and the joined errors are over the string bound."""
    run = await _run(tmp_path, route, success=False, error="e" * (MAX_STRING_CHARS + 1))
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    assert run.received[-1] == _announced(route)
    assert run.pending == {}


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("over", [0, 1], ids=["at-the-bound", "one-byte-over"])
async def test_the_frame_bound_is_judged_at_the_longest_timestamp_and_stream_position(
    tmp_path: Path, over: int, route: str,
) -> None:
    """T4: an event's timestamp and stream position are set after the router measured it, so the router measures the
    longest of both. A result whose largest frame is exactly the bound arrives whole. One byte more is announced, though
    the stream could still have carried it now: the cost the contract accepts (D8), so that no admitted result is lost.
    The boundary comes from the stream's own final measure, not from the router's."""
    generated = f"{route}_generated"

    def frame_bytes(data: dict[str, Any], timestamp: float, sequence: int) -> int:
        """The bytes of the stream's final frame; it raises when the frame is over the bound."""
        return _finalize_frame(
            event_type=generated, data=data, timestamp=timestamp, generation="0" * 32, sequence=sequence,
        ).size_bytes

    result = _result(route, *["x" * 60_000] * (2 if route == "build" else 4))
    result["llm_output"] = ""
    first = await _run(tmp_path, route, success=True, result=result)
    name, data = first.sent[-1]
    assert name == generated  # premise: without model output the result fits
    room = MAX_FRAME_BYTES - frame_bytes(data, sys.float_info.max, 2**63 - 1)
    assert 0 < room < MAX_STRING_CHARS  # premise: the model output can fill the frame within the string bound
    result["llm_output"] = "y" * (room + over)
    data = {**data, "llm_output": result["llm_output"]}

    run = await _run(tmp_path, route, success=True, result=result)
    assert _names(run.received) == _names(run.sent)  # nothing was dropped
    if over:
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            frame_bytes(data, sys.float_info.max, 2**63 - 1)  # premise: its largest frame is over the bound
        assert frame_bytes(data, time.time(), 1) <= MAX_FRAME_BYTES  # the accepted cost: today's frame is not
        assert run.received[-1] == _announced(route)
        assert run.pending == {}
    else:
        assert frame_bytes(data, sys.float_info.max, 2**63 - 1) == MAX_FRAME_BYTES  # premise: exactly the bound
        assert run.received[-1] == (generated, data)
        assert list(run.pending) == ([] if route == "build" else ["id-1"])
