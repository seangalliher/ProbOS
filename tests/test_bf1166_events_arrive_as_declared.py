"""BF-1166 (#1419 F-2, #2165 L14): a listener gets the tool lock events by their type, and the chain event's fields
under ``data``.

The contract is ``prompts/bf-1166-tool-lock-events-carry-their-type-and-the-chain-event-is-wrapped-once.md``. Real
objects: an unstarted ProbOSRuntime (its listeners and its emitter, wired as startup wires them), the tool registry and
the sub-task executor. The step's handler is AD-632a's stand-in. Each event is read at a listener, not at the callback.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.sub_task import SubTaskChain, SubTaskExecutor, SubTaskSpec, SubTaskStepError, SubTaskType
from probos.config import SystemConfig
from probos.events import EventType
from probos.runtime import ProbOSRuntime
from tests.test_ad423b_tool_permissions import _make_registry_with_tool
from tests.test_ad632a_sub_task_foundation import _sync_make_handler


@contextlib.contextmanager
def _listening(tmp_path: Path, *members: EventType) -> Iterator[tuple[ProbOSRuntime, list[dict[str, Any]]]]:
    """A runtime, and the list of events that a listener of these types hears while the block runs."""
    runtime, heard = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path), []
    try:
        runtime.add_event_listener(heard.append, event_types=members)
        yield runtime, heard
    finally:
        runtime.profile_store.close()  # opened in __init__; nothing else was started


async def test_a_tool_lock_and_its_release_reach_a_listener_of_their_types(tmp_path: Path) -> None:
    registry, _tool = _make_registry_with_tool(concurrency="exclusive")

    with _listening(tmp_path, EventType.TOOL_LOCKED, EventType.TOOL_UNLOCKED) as (runtime, heard):
        registry.set_event_callback(runtime.emit_event)
        assert registry.acquire_lock("test_tool", "agent_1", "work") is True
        assert registry.break_lock("test_tool", "Captain override") is True

    assert [(event["type"], event["data"]) for event in heard] == [
        ("tool_locked", {"tool_id": "test_tool", "holder": "agent_1", "reason": "work"}),
        ("tool_unlocked", {"tool_id": "test_tool", "holder": "agent_1"}),
    ]


@pytest.mark.parametrize("success", [True, False])
async def test_the_chain_event_has_its_fields_under_data(tmp_path: Path, success: bool) -> None:
    """A chain that ends well and one whose step fails: one event each, with the declared fields one level down."""
    handler = _sync_make_handler(success=success, error="" if success else "no")
    chain = SubTaskChain(steps=[SubTaskSpec(sub_task_type=SubTaskType.ANALYZE, name="a")], source="bf1166")

    with _listening(tmp_path, EventType.SUB_TASK_CHAIN_COMPLETED) as (runtime, heard):
        executor = SubTaskExecutor(emit_event_fn=runtime.emit_event)
        executor.register_handler(SubTaskType.ANALYZE, handler)
        with contextlib.nullcontext() if success else pytest.raises(SubTaskStepError):
            await executor.execute(chain, {}, agent_id="agent-1", agent_type="scout", intent="look")

    [event] = heard
    names = ("agent_id", "agent_type", "intent", "chain_steps", "success", "source")
    assert [event["data"].get(name) for name in names] == ["agent-1", "scout", "look", 1, success, "bf1166"]
