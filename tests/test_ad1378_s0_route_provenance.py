"""AD-1378 S0 (M5 r2b): the Captain-conversation marker, proved across the seam.

The route (``agent_chat``), the real ``IntentBus``, the agent's own ``handle_intent``, the real ``DmReplyPipeline`` and the real
``ConversationPacingScheduler`` run together; only the model and the worker are stand-ins. ``captain_conversation``,
``intent_bus.send`` and the pipeline are never patched. A unit test cannot see these cases: each is a run that reaches the agent
through something other than the Captain's own send, inside a context that the send's marker could have leaked into.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import pytest

from probos.api_models import CapabilityRequestDecideRequest
from probos.capability_request import CapabilityRequestStore
from probos.cognitive.capability_gap_driver import CapabilityGapDriver
from probos.cognitive.dm.pacing_scheduler import ConversationPacingScheduler
from probos.cognitive.turn_promotion import PROMOTION_TAG
from probos.routers.capability_requests import decide_capability_request
from probos.threads import MAIN_CHAT_THREAD_ID
from probos.tools.synth_phrase_tool import SYNTH_TOOL_ID
from probos.types import IntentMessage
from probos.workforce import WorkItemStore
from tests.test_ad1378_s0_e2e import TWO_NOTES, GatedLLM, ScriptedLLM, Vessel, work_item
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_bf887_continue_resumes_the_promoted_turn import _Bus

FOLLOW_UP_REPLY = "I will check in shortly. [FOLLOW_UP 1 mid_thought]"
RETRY_REPLY = "Played it, and it sounded steady."


def offered(llm: ScriptedLLM, *indexes: int) -> list[bool]:
    return [SYNTH_TOOL_ID in llm.offered(index) for index in indexes]


async def test_t1_a_follow_up_the_scheduler_emits_is_not_offered_the_tool_and_plays_nothing(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.runtime.config.avatars.pacing_enabled = True
    scheduler = ConversationPacingScheduler(vessel.runtime)
    vessel.runtime.conversation_pacing_scheduler = scheduler
    # The second call is scripted too: were the follow-up offered the tool it would play, and were it not, the call is refused.
    model = ScriptedLLM(TWO_NOTES, FOLLOW_UP_REPLY, TWO_NOTES, "The follow-up is finished.")
    await scheduler.start()
    try:
        reply = await vessel.chat(model)
        assert len(model.requests) == 2 and offered(model, 0, 1) == [True, True], "premise: the Captain's own run is offered the tool"
        assert len(vessel.recorded_plays()) == 1 and "[FOLLOW_UP" not in reply["response"]
        pending = list(scheduler.pending_followups.values())
        assert len(pending) == 1, "premise: the real pipeline scheduled exactly one follow-up"
        await asyncio.wait_for(asyncio.gather(*pending), timeout=HANG_GUARD_S)
    finally:
        await scheduler.stop()
    assert [intent.params["from"] for intent in vessel.delivered] == ["hxi_profile", "pacing_scheduler"]
    assert len(model.requests) == 4, "premise: the scheduler's turn reached the agent and the model answered it"
    assert offered(model, 2, 3) == [False, False]
    assert len(vessel.recorded_plays()) == 1
    assert len(vessel.registry.calls) == 1 and not vessel.registry.calls[0].result.error, "the follow-up's scripted call never reached the registry"


async def test_the_sanity_gate_retry_of_a_captain_turn_is_not_offered_the_tool_and_plays_nothing(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    # "Ok." is under the gate's length floor, which is what makes the route ask the agent again.
    model = ScriptedLLM(TWO_NOTES, "Ok.", TWO_NOTES, RETRY_REPLY)
    reply = await vessel.chat(model)
    assert [intent.params.get("is_retry", False) for intent in vessel.delivered] == [False, True], "premise: the gate made the pipeline retry"
    assert len(model.requests) == 4 and RETRY_REPLY in reply["response"], "premise: the retry reached the agent and the model answered it"
    assert offered(model, 0, 1) == [True, True]
    assert offered(model, 2, 3) == [False, False]
    assert len(vessel.recorded_plays()) == 1
    assert len(vessel.registry.calls) == 1 and not vessel.registry.calls[0].result.error


async def settle(agent: Any, bus: _Bus) -> None:
    """Wait for the promoted task and every event callback it caused."""
    for _ in range(50):
        held = set(agent._promoted_turn_tasks) | set(bus.tasks)
        if not held:
            return
        done, pending = await asyncio.wait(held, timeout=0.25)
        for task in done:
            if not task.cancelled() and task.exception() is not None:
                raise task.exception()
        if not pending:
            await asyncio.sleep(0)
    raise AssertionError("the promoted run and its event callbacks did not settle")


async def promoted_then_approved(tmp_path: Path, workers: Any, origin: str) -> dict[str, Any]:
    """A run promoted to the background, parked on a continue ask, approved through the real route, and resumed in memory."""
    items = WorkItemStore(db_path=str(tmp_path / "work-items.db"), tick_interval=1000)
    bus = _Bus()
    requests = CapabilityRequestStore(db_path=str(tmp_path / "capabilities.db"), emit_event=bus.emit)
    await items.start()
    await requests.start()
    vessel = await Vessel.build(tmp_path, workers)
    model = GatedLLM(TWO_NOTES, TWO_NOTES)
    agent = None
    foreground = None
    try:
        config = vessel.runtime.config
        config.dm_agentic.promote_to_task_after_seconds = 0.05
        config.dm_agentic.max_iterations = 1
        config.dm_agentic.continue_or_ask_enabled = True
        config.dm_agentic.continue_or_ask_max_passes = 1
        config.agentic_dispatch.enabled = False
        vessel.runtime.work_item_store = items
        vessel.runtime.capability_request_store = requests
        driver = CapabilityGapDriver(runtime=vessel.runtime, work_item_store=items, capability_request_store=requests)
        vessel.runtime.capability_gap_driver = driver
        bus.listeners.append(driver.on_capability_event)
        vessel.runtime.emit_event = bus.emit
        agent = await vessel.connect(model)
        if origin == "fallback":
            assignment = await items.create_work_item(
                title="Play a short phrase", description="A scheduled practice assignment.", work_type="task",
                assigned_to=vessel.agent_id, created_by="captain",
            )
            intent = work_item(vessel.agent_id)
            intent.params["work_item_id"] = assignment.id
            foreground = asyncio.create_task(agent.handle_intent(intent))
        else:
            foreground = asyncio.create_task(vessel.chat(model, "Play a short phrase."))
        for _ in range(int(HANG_GUARD_S * 100)):
            if agent._promoted_turn_tasks:
                break
            await asyncio.sleep(0.01)
        assert agent._promoted_turn_tasks, "premise: the real run_with_promotion created the background task"
        assert await asyncio.wait_for(foreground, timeout=HANG_GUARD_S) is not None
        promoted = [item for item in await items.list_work_items(status="in_progress") if PROMOTION_TAG in item.tags]
        assert len(promoted) == 1, "premise: a promoted item exists and the foreground acknowledged it"
        model.release.set()
        await settle(agent, bus)
        pending = await requests.list_pending()
        assert len(pending) == 1 and pending[0].kind == "continue", "premise: the first pass ended and filed a continue ask"
        held = await items.get_work_item(promoted[0].id)
        assert held.status == "blocked" and held.id in agent._promoted_turn_continuations, "premise: the continuation is held in memory"
        plays_before = len(vessel.recorded_plays())
        approved = await decide_capability_request(pending[0].id, CapabilityRequestDecideRequest(approve=True), runtime=vessel.runtime)
        await settle(agent, bus)
        assert approved["fulfilled"] is True and len(model.requests) == 2, "premise: the approval resumed the held pass, without recovery"
        return {
            "first": SYNTH_TOOL_ID in model.offered(0), "resumed": SYNTH_TOOL_ID in model.offered(1),
            "plays_first": plays_before, "plays_resumed": len(vessel.recorded_plays()) - plays_before,
        }
    finally:
        model.release.set()
        if foreground is not None and not foreground.done():
            foreground.cancel()
            await asyncio.gather(foreground, return_exceptions=True)
        if agent is not None and agent._promoted_turn_tasks:
            for task in list(agent._promoted_turn_tasks):
                task.cancel()
            await asyncio.gather(*list(agent._promoted_turn_tasks), return_exceptions=True)
        if bus.tasks:
            await asyncio.gather(*list(bus.tasks), return_exceptions=True)
        await requests.stop()
        await items.stop()


async def test_t2a_a_promoted_work_item_run_is_not_offered_the_tool_after_the_approval_resume(tmp_path: Path, workers: Any) -> None:
    seen = await promoted_then_approved(tmp_path, workers, "fallback")
    assert seen == {"first": False, "resumed": False, "plays_first": 0, "plays_resumed": 0}


async def test_t2b_a_promoted_captain_turn_is_offered_on_its_first_pass_and_not_after_the_approval_resume(tmp_path: Path, workers: Any) -> None:
    """The documented cost: a turn resumed after the Captain approves a continue ask is not offered the tool."""
    seen = await promoted_then_approved(tmp_path, workers, "captain")
    assert seen == {"first": True, "resumed": False, "plays_first": 1, "plays_resumed": 0}


GREETING = "[SYSTEM: the call just opened. Greet the Captain.]"


async def test_r3_a_call_open_greeting_is_not_offered_the_tool_and_plays_nothing(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    control = ScriptedLLM(TWO_NOTES, "Played it.")
    await vessel.chat(control)
    assert offered(control, 0) == [True] and len(vessel.recorded_plays()) == 1, "premise: the Captain's own turn on this vessel plays"
    greeting = ScriptedLLM(TWO_NOTES, "Good evening, Captain.")  # a call would play, were the tool offered
    reply = await vessel.chat(greeting, GREETING, system_trigger=True)
    assert len(greeting.requests) >= 1 and "Good evening" in reply["response"], "premise: the greeting reached the agent and the model answered it"
    assert offered(greeting, 0) == [False]
    assert len(vessel.recorded_plays()) == 1 and len(vessel.registry.calls) == 1
    captain_rows = [m.body for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "captain"]
    assert captain_rows == ["Play it for the Captain."], "the route logs no Captain row for a system trigger"


async def held_then_replayed(tmp_path: Path, workers: Any, text: str, *, system_trigger: bool) -> tuple[Vessel, ScriptedLLM]:
    """A turn the degraded model answered with nothing, held by the real route in the real AD-1230 queue, and replayed once the model is back."""
    vessel = await Vessel.build(tmp_path, workers)
    model = ScriptedLLM(TWO_NOTES, "Played it for you.")
    await vessel.connect(model)
    queue = vessel.hold_degraded_turns()
    vessel.empty_deliveries = 1
    try:
        reply = await vessel.chat(model, text, system_trigger=system_trigger)
        assert "holding that" in reply["response"] and queue.held_count() == 1, "premise: the route held the turn"
        assert model.requests == [], "premise: the held send never reached the model"
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 0, "premise: the model is still down"
        vessel.recover()
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 1, "premise: the held turn was replayed"
    finally:
        await queue.stop()
    assert len(vessel.delivered) == 2 and vessel.delivered[0].params["text"] == vessel.delivered[1].params["text"] == text
    return vessel, model


async def test_r3_a_held_call_open_greeting_is_not_offered_the_tool_when_replayed(tmp_path: Path, workers: Any) -> None:
    vessel, model = await held_then_replayed(tmp_path, workers, GREETING, system_trigger=True)
    assert len(model.requests) >= 1 and offered(model, 0) == [False]
    assert vessel.recorded_plays() == [] and vessel.registry.calls == []


async def test_r3_a_held_captain_turn_is_offered_the_tool_when_replayed_and_plays_once(tmp_path: Path, workers: Any) -> None:
    vessel, model = await held_then_replayed(tmp_path, workers, "Play it for the Captain.", system_trigger=False)
    assert offered(model, 0) == [True]
    assert len(vessel.recorded_plays()) == 1 and len(vessel.registry.calls) == 1
    assert vessel.registry.calls[0].result.output["status"] == "played"


async def test_r3_a_main_chat_turn_plays_once_with_the_thread_the_record_names(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    model = ScriptedLLM(TWO_NOTES, "Played it for you.")
    reply = await vessel.main_chat(model)
    assert reply["thread_id"] == MAIN_CHAT_THREAD_ID and [r["status"] for r in reply["per_agent_replies"]] == ["", ""], "premise: both answered"
    assert [intent.thread_id for intent in vessel.delivered] == [MAIN_CHAT_THREAD_ID]
    assert vessel.threads.get_thread(MAIN_CHAT_THREAD_ID).participants == [], "premise: nobody is named in the main chat's roster"
    assert offered(model, 0) == [True]
    assert len(vessel.recorded_plays()) == 1 and len(vessel.registry.calls) == 1
    [call] = vessel.registry.calls
    assert call.result.output["status"] == "played" and call.context["thread_id"] == MAIN_CHAT_THREAD_ID
    assert vessel.entry(call.result.output["record"])[1]["thread_id"] == MAIN_CHAT_THREAD_ID
