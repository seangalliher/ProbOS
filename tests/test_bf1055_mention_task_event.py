"""BF-1055 (#2116 F1): the Ward Room sends no ``mention`` TaskEvent; the router's notification delivers an @mention.

Contract: prompts/bf-1055-mention-task-event.md (D1, D2). The router cases run the real WardRoomService on tmp_path,
the real WardRoomRouter and the real CallsignRegistry, built as tests/test_ad628i_drill_due_checker.py builds them.
The intent bus stands in for IntentBus's queue arm (mesh/intent.py: ``Priority.classify``, then ``queue.enqueue``)
and puts each intent in a real AgentCognitiveQueue for its agent; the queues are not started. Tucker is a real
TrainingAgent whose cognitive lifecycle records instead of thinking. No LLM runs and no test waits on the clock.
X1-X3 also fail when a step after a create's commit raises: the stores log that and routing would still pass.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.activation import task_event_for_agent
from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.messages import MessageStore
from probos.ward_room.service import WardRoomService
from probos.ward_room.threads import ThreadManager
from probos.ward_room_router import WardRoomRouter

_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; Tucker (real TrainingAgent) and O'Brien share a channel."""
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    _STARTED.append(ward_room)
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock(return_value=MagicMock(name="result"))
    officer._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    agents = [tucker, obrien]
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    queues = {a.id: AgentCognitiveQueue(agent_id=a.id, handler=a.handle_intent) for a in agents}
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        priority = Priority.classify(
            intent=intent.intent,
            is_captain=intent.params.get("is_captain", False),
            was_mentioned=intent.params.get("was_mentioned", False),
        )
        return DispatchAdmission(queues[intent.target_agent_id].enqueue(intent, priority), route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (D2)
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in agents:
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, events=events, sent=sent, queues=queues, lifecycle=lifecycle,
        officer=officer, tucker=tucker, obrien=obrien, channel=channel,
    )


async def _route(crew: SimpleNamespace) -> None:
    """Route every recorded thread or post event through the real router, then forget them."""
    for event_type, data in list(crew.events):
        if event_type in ("ward_room_thread_created", "ward_room_post_created"):
            await crew.router.route_event(event_type, data)
    crew.events.clear()


def _emitted(crew: SimpleNamespace, event_type: str) -> list[dict[str, Any]]:
    return [data for name, data in crew.events if name == event_type]


def _assert_no_post_commit_failure(caplog: pytest.LogCaptureFixture) -> None:
    """create_thread and create_post catch a raise in the steps after their commit and log a WARNING (#1969 F1,
    #2089 A2), after the created event is emitted, so routing still works. A restored emitter body raises there
    before it reaches task_event_for_agent; this check is what fails it (BF-1055 review round 1, B1)."""
    failures = [
        (r.name, r.getMessage()) for r in caplog.records
        if r.name.startswith("probos.ward_room.") and r.levelno >= logging.WARNING
    ]
    assert failures == []
    assert not [r for r in caplog.records if "AD-654d: mention" in r.getMessage()]


async def _assert_one_notice_wakes_tucker(crew: SimpleNamespace) -> None:
    assert [(i.intent, i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [
        ("ward_room_notification", crew.tucker.id, True),
    ]
    assert crew.queues[crew.tucker.id].pending_count() == 1
    assert crew.queues[crew.obrien.id].pending_count() == 0
    await crew.officer.handle_intent(crew.sent[0])
    assert crew.lifecycle.await_count == 1  # the router's notice is the delivery, and it starts cognition


def test_the_ward_room_has_no_dispatcher_seam() -> None:
    """D2: the Ward Room cannot send a TaskEvent; it keeps only the callsign registry."""
    for cls in (WardRoomService, MessageStore, ThreadManager):
        assert not hasattr(cls, "attach_dispatcher"), cls.__name__
    assert callable(WardRoomService.attach_callsign_registry)
    assert callable(MessageStore.attach_callsign_registry)


async def test_a_captain_post_mention_reaches_the_agent_once_through_the_router(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    crew = await _crew(tmp_path)
    thread = await crew.ward_room.create_thread(
        crew.channel.id, "captain", "Coolant readings", "Post each loop's reading below.", author_callsign="Captain",
    )
    crew.events.clear()  # the opening names nobody; only the post is routed
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_post(
            thread.id, "captain", "@Tucker which loop is above 140 C?", author_callsign="Captain",
        )
        assert [d["mentions"] for d in _emitted(crew, "ward_room_post_created")] == [["Tucker"]]  # premise
        await _route(crew)
    assert built.call_count == 0  # D1: no mention TaskEvent
    _assert_no_post_commit_failure(caplog)
    await _assert_one_notice_wakes_tucker(crew)


async def test_a_thread_mention_reaches_the_agent_once_through_the_router(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    crew = await _crew(tmp_path)
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_thread(
            crew.channel.id, "captain", "Loop check", "@Tucker read the loop report.", author_callsign="Captain",
        )
        [created] = _emitted(crew, "ward_room_thread_created")
        assert (created["mentions"], created["thread_mode"]) == (["Tucker"], "discuss")  # premise
        await _route(crew)
    assert built.call_count == 0  # D1: no mention TaskEvent
    _assert_no_post_commit_failure(caplog)
    await _assert_one_notice_wakes_tucker(crew)


async def test_a_mention_in_an_inform_thread_reaches_nobody(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """D1 and AD-424: an inform thread notifies no agent, a named one included."""
    crew = await _crew(tmp_path)
    with caplog.at_level(logging.DEBUG), patch(
        "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
    ) as built:
        caplog.clear()  # only the create and the route below are judged
        await crew.ward_room.create_thread(
            crew.channel.id, "captain", "Notice", "@Tucker for the record.", author_callsign="Captain",
            thread_mode="inform",
        )
        [created] = _emitted(crew, "ward_room_thread_created")
        assert (created["mentions"], created["thread_mode"]) == (["Tucker"], "inform")  # premise
        await _route(crew)
    assert built.call_count == 0
    _assert_no_post_commit_failure(caplog)
    assert crew.sent == []
    assert crew.queues[crew.tucker.id].pending_count() == 0
    assert crew.lifecycle.await_count == 0
