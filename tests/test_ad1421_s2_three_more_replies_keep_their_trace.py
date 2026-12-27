"""AD-1421 S2 (#2066): inline, held and work-item replies keep the reference to their tool trace.

Contract: prompts/ad-1421-s2-three-more-kinds-of-reply-keep-their-tool-trace.md. The routes, the bus, the queue's wire and
the conversation store are real. Names this slice adds are imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor, WorkItemAgenticOutcome
from probos.startup.finalize import _wire_deferred_turns
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult
from tests.test_ad1378_s0_entry_points import EZRI, Recorder, _chat_client
from tests.test_ad1421_s1_own_trace import _FETCH, _HEADER, _Rig
from tests.test_ad839_work_item_dispatch import (
    _dispatch_intent,
    _FakeThreadStore,
    _FakeWorkItemStore,
    _make_agent,
    _make_runtime,
)

REF = "0123456789abcdef" * 4


class _BadKey:
    """A dict key that hashes like the reference's own key and raises when a lookup compares the two."""

    asked = 0

    def __hash__(self) -> int:
        return hash("tool_trace_ref")

    def __eq__(self, other: object) -> bool:
        self.asked += 1
        raise RuntimeError("key down")


class _UnreadableOutcome(WorkItemAgenticOutcome):
    """A run whose answer can be read and whose trace reference cannot."""

    def __getattribute__(self, name: str) -> Any:
        if name == "tool_trace_ref":
            raise RuntimeError("reference down")
        return super().__getattribute__(name)


def _answering(rec: Recorder, metadata: dict[str, Any], text: str = "All clear.") -> None:
    """Ezri answers on the real bus with this result metadata."""

    async def receive(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=EZRI, success=True, result=text, metadata=dict(metadata))

    rec.bus.subscribe(EZRI, receive, intent_names=["direct_message"])


def _agent_rows(store: Any, thread_id: str) -> list[Any]:
    return [row for row in store.list_messages(thread_id, limit=20) if row.role == "agent"]


def _inline_row(tmp_path: Path, metadata: dict[str, Any]) -> tuple[Any, str]:
    rec = Recorder()
    _answering(rec, metadata)
    response = _chat_client(rec, tmp_path).post("/api/chat", json={"message": "@Ezri status?"})
    assert response.status_code == 200, response.text
    thread_id = response.json()["thread_id"]
    [row] = _agent_rows(ChatThreadStore(tmp_path / "threads.db"), thread_id)
    assert row.body == "All clear."
    return row, thread_id


# -- the inline callsign reply ----------------------------------------------


def test_an_inline_callsign_reply_keeps_its_trace_reference(tmp_path: Path) -> None:
    row, _ = _inline_row(tmp_path, {"tool_trace_ref": REF})

    assert row.metadata["tool_trace_ref"] == REF
    assert row.metadata["source"] == "inline_callsign" and row.metadata["intent_id"]


@pytest.mark.parametrize(
    "metadata",
    [{}, {"tool_trace_ref": REF[:-1]}, {"tool_trace_ref": REF.upper()}, {"tool_trace_ref": 5}, {_BadKey(): REF}],
    ids=["absent", "short", "upper", "not-text", "unreadable"],
)
def test_an_inline_reply_without_a_valid_reference_is_stored_as_before(
    tmp_path: Path, metadata: dict[str, Any],
) -> None:
    row, _ = _inline_row(tmp_path, metadata)

    assert set(row.metadata) == {"intent_id", "source"}


# -- the held turn ------------------------------------------------------------


async def _held(tmp_path: Path, metadata: dict[str, Any], *, text: str = "All clear.", drains: int = 1) -> list[Any]:
    rec = Recorder()
    _answering(rec, metadata, text)
    store = ChatThreadStore(tmp_path / "threads.db")
    thread = store.create_thread(title="1:1", participants=["captain", EZRI])
    healthy = {"tiers": {"standard": {"status": "operational", "endpoint_cooldown_remaining_seconds": 0}}}
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=rec.bus,
        llm_client=SimpleNamespace(get_health_status=lambda: healthy),
    )
    config = SimpleNamespace(dm_agentic=SimpleNamespace(hold_degraded_turns=True))
    assert _wire_deferred_turns(runtime=runtime, config=config) is True
    queue = runtime.deferred_turn_queue
    try:
        assert queue.offer(thread_id=thread.id, agent_id=EZRI, params={"text": "Status?"}) is True
        for _ in range(drains):
            await asyncio.wait_for(queue.drain_once(), timeout=30)
    finally:
        await queue.stop()
    return _agent_rows(store, thread.id)


async def test_a_held_turns_answer_keeps_its_trace_reference(tmp_path: Path) -> None:
    [row] = await _held(tmp_path, {"tool_trace_ref": REF})

    assert row.body.endswith("All clear.")
    assert row.metadata == {"source": "deferred_turn", "tool_trace_ref": REF}


@pytest.mark.parametrize("metadata", [{}, {_BadKey(): REF}], ids=["absent", "unreadable"])
async def test_a_held_turns_answer_without_a_reference_is_stored_as_before(
    tmp_path: Path, metadata: dict[Any, Any],
) -> None:
    [row] = await _held(tmp_path, metadata)

    assert row.body.endswith("All clear.")
    assert row.metadata == {"source": "deferred_turn"}


async def test_the_note_of_a_held_turn_that_is_given_up_has_no_reference(tmp_path: Path) -> None:
    """Both attempts came back empty with a trace; the note is the ship's text, not an answer of that run."""
    [row] = await _held(tmp_path, {"tool_trace_ref": REF}, text="", drains=2)

    assert "still got nothing usable" in row.body
    assert row.metadata == {"source": "deferred_turn"}


async def test_the_queue_hands_over_a_reference_only_when_the_answer_has_one() -> None:
    from probos.cognitive.deferred_turns import DeferredTurnQueue, HeldAnswer

    answers: dict[str, Any] = {"traced": HeldAnswer("Clear.", REF), "bare": HeldAnswer("Clear."), "plain": "Clear."}
    posted: dict[str, tuple[Any, ...]] = {}

    async def dispatch(thread_id: str, _agent_id: str, _params: dict[str, Any]) -> Any:
        return answers[thread_id]

    def post(*args: Any) -> None:
        posted[args[0]] = args[3:]

    queue = DeferredTurnQueue(dispatch=dispatch, post=post, is_healthy=lambda: True)
    for thread_id in answers:
        assert queue.offer(thread_id=thread_id, agent_id=EZRI, params={})

    assert await queue.drain_once() == 3
    assert posted == {"traced": (REF,), "bare": (), "plain": ()}


# -- the work item ------------------------------------------------------------


async def _work_item_row(agent: Any, thread_store: _FakeThreadStore) -> dict[str, Any]:
    result = await agent._handle_work_item_dispatch(_dispatch_intent())
    assert result.success is True and result.result == "On it, Captain."
    [row] = [entry for entry in thread_store.appended if entry["role"] == "agent"]
    assert row["body"] == "On it, Captain." and row["metadata"]["work_item_id"] == "wi-1"
    return row["metadata"]


def _fallback_agent(thread_store: _FakeThreadStore, metadata: dict[str, Any]) -> Any:
    agent = _make_agent(runtime=_make_runtime(thread_store, _FakeWorkItemStore()))
    agent.handle_intent = AsyncMock(return_value=IntentResult(
        intent_id="dm", agent_id=agent.id, success=True, result="On it, Captain.", confidence=0.5, metadata=metadata,
    ))
    return agent


async def test_a_work_item_reply_of_the_single_answer_path_keeps_its_reference() -> None:
    store = _FakeThreadStore()

    metadata = await _work_item_row(_fallback_agent(store, {"tool_trace_ref": REF}), store)

    assert metadata["tool_trace_ref"] == REF


async def _tool_loop_row(monkeypatch: pytest.MonkeyPatch, outcome: WorkItemAgenticOutcome) -> dict[str, Any]:
    """The row of a work item whose run of the tool loop ended in ``outcome``."""
    store = _FakeThreadStore()
    runtime = _make_runtime(store, _FakeWorkItemStore())
    runtime.config.agentic_dispatch.enabled = True

    async def run(_self: Any, **_kwargs: Any) -> WorkItemAgenticOutcome:
        return outcome

    monkeypatch.setattr(WorkItemAgenticExecutor, "run", run)
    return await _work_item_row(_make_agent(runtime=runtime), store)


async def test_a_work_item_reply_of_the_tool_loop_keeps_its_reference(monkeypatch: pytest.MonkeyPatch) -> None:
    outcome = WorkItemAgenticOutcome(final_text="On it, Captain.", tool_trace_ref=REF)

    metadata = await _tool_loop_row(monkeypatch, outcome)

    assert metadata["tool_trace_ref"] == REF


async def test_a_tool_loop_reply_survives_a_reference_that_cannot_be_read(monkeypatch: pytest.MonkeyPatch) -> None:
    metadata = await _tool_loop_row(monkeypatch, _UnreadableOutcome(final_text="On it, Captain."))

    assert set(metadata) == {"intent_id", "work_item_id"}


@pytest.mark.parametrize("unread", [{}, {_BadKey(): REF}], ids=["absent", "unreadable"])
async def test_a_work_item_reply_without_a_reference_is_stored_as_before(unread: dict[Any, Any]) -> None:
    store = _FakeThreadStore()

    metadata = await _work_item_row(_fallback_agent(store, unread), store)

    assert set(metadata) == {"intent_id", "work_item_id"}


# -- the seam: a real trace, the real route, slice 1's section ---------------------


async def test_a_traced_inline_reply_is_listed_in_her_own_trace_section(tmp_path: Path, request: Any) -> None:
    from probos.cognitive.own_trace import own_trace_segments

    rig = _Rig(tmp_path, request)
    ref = await rig.trace(_FETCH)
    _, thread_id = await asyncio.to_thread(_inline_row, tmp_path, {"tool_trace_ref": ref})

    lines = await own_trace_segments(rig.runtime, thread_id=thread_id, agent_id=EZRI)

    assert _HEADER in lines
    assert any(f"(trace {ref[:12]})" in line for line in lines)
    assert any("1. http_fetch(" in line for line in lines)


# -- the helpers --------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (REF, {"tool_trace_ref": REF}),
        (REF.upper(), {}), (REF[:-1], {}), (REF + "\n", {}), ("", {}), (5, {}), (None, {}),
    ],
    ids=["valid", "upper", "short", "newline", "empty", "number", "none"],
)
def test_only_a_valid_reference_becomes_row_metadata(value: object, expected: dict[str, str]) -> None:
    from probos.cognitive.trace_analysis import trace_ref_metadata

    assert trace_ref_metadata(value) == expected


def test_reading_a_results_reference_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive import trace_analysis

    class _Broken:
        @property
        def metadata(self) -> Any:
            raise RuntimeError("metadata down")

    monkeypatch.setattr(trace_analysis, "logger", None)  # a diagnostic of the helper would raise
    read, key = trace_analysis.result_trace_ref, _BadKey()
    unreadable = [None, _Broken(), SimpleNamespace(metadata="text"), SimpleNamespace(metadata={key: REF})]

    assert read(SimpleNamespace(metadata={"tool_trace_ref": REF})) == REF
    assert [read(value) for value in unreadable] == ["", "", "", ""]
    assert key.asked == 1  # premise: the lookup did compare
