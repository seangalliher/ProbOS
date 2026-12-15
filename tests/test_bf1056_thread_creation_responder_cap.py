"""BF-1056 (#2116 F2): a thread creation that carries a cap notifies at most that many agents when it is created.

Contract: prompts/bf-1056-thread-creation-responder-cap.md (D1-D3). The real WardRoomService on tmp_path, the real
WardRoomRouter and the real CallsignRegistry, built as tests/test_bf1055_mention_task_event.py builds them. Forge and
LaForge (Engineering) are stand-ins whose callsigns resolve. Tucker is a real TrainingAgent whose cognitive lifecycle
records instead of thinking; he is subscribed to the Engineering channel as a cross-department member (AD-621), so he
is the subscribed peer an uncapped notice reaches. The intent bus stands in for IntentBus's queue arm
(``Priority.classify``, then ``queue.enqueue``) and puts each intent in a real AgentCognitiveQueue; the queues are not
started. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig, WardRoomConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py): the named members first, then the request.
_WORK_NOTICE = (
    '@Forge @LaForge Pulaski asks engineering for work with event_log_query: "Coolant log". Reason: audit. '
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; Forge, LaForge and Tucker subscribed to Engineering."""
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
    forge = SimpleNamespace(id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock())
    laforge = SimpleNamespace(
        id="laforge-000000000000", agent_type="engineering_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    agents = [forge, laforge, tucker]  # registry order: T5 relies on it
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
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    # D3: the configured default stays unread. It is 1, not the model default 3, so that it differs from the three
    # recipients and from T1's cap 2: a wired default then gives 1 notice in T2, T4 and T7. Do not set it back to 3.
    config = SystemConfig(ward_room=WardRoomConfig(default_discuss_responder_cap=1))
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=config, notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department("engineering")
    assert channel is not None  # made by WardRoomService.start
    for agent in agents:
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, events=events, sent=sent, queues=queues, lifecycle=lifecycle,
        officer=officer, forge=forge, laforge=laforge, tucker=tucker, channel=channel,
    )


async def _create(
    crew: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any,
) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await crew.ward_room.create_thread(
        crew.channel.id, author_id, "[Work request] Coolant log", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in crew.events if name == _THREAD_EVENT]
    crew.events.clear()
    return created


def _notices(crew: SimpleNamespace) -> set[tuple[str, bool]]:
    assert {i.intent for i in crew.sent} <= {"ward_room_notification"}
    return {(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent}


def _pending(crew: SimpleNamespace) -> list[int]:
    return [crew.queues[a.id].pending_count() for a in (crew.forge, crew.laforge, crew.tucker)]


async def test_a_work_notice_capped_at_its_named_members_notifies_only_them(tmp_path: Path) -> None:
    """D1 across the seam: the real create_thread emits the cap, and the real router holds the creation to it."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (2, "discuss", ["Forge", "LaForge"])
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)  # the production entry; a creation routes at once
    assert len(crew.sent) == 2
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True)}
    assert _pending(crew) == [1, 1, 0]  # Tucker, the subscribed peer, is not notified


async def test_the_same_notice_without_a_cap_also_wakes_the_subscribed_peer(tmp_path: Path) -> None:
    """The control for T1 (D3: 0 is no cap): Tucker is notified too, and that notice starts his cognition."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE)
    assert created["max_responders"] == 0
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]
    [to_tucker] = [i for i in crew.sent if i.target_agent_id == crew.tucker.id]
    await crew.officer.handle_intent(to_tucker)
    assert crew.lifecycle.await_count == 1  # the cognitive turn the cap in T1 saves


async def test_an_inform_thread_with_a_cap_notifies_nobody(tmp_path: Path) -> None:
    """AD-424: an inform thread notifies no agent; carrying the cap changes nothing."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, thread_mode="inform", max_responders=2)
    assert (created["max_responders"], created["thread_mode"]) == (2, "inform")  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert crew.sent == []
    assert _pending(crew) == [0, 0, 0]


async def test_a_created_event_without_the_key_is_routed_uncapped(tmp_path: Path) -> None:
    """Legacy-envelope compatibility (D1): a thread-created event without max_responders, as one published before
    BF-1056 and delivered after the restart, is routed uncapped even for a stored thread with a cap, because cap
    selection reads the thread row only for post events. This is not the BF-082 reroute's event (proactive.py builds a
    DM envelope with a body and no mentions, thread_mode or cycle_id); no claim is made about that path here."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    del created["max_responders"]
    await crew.router.route_event(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, True), (crew.laforge.id, True), (crew.tucker.id, False)}


async def test_a_captain_thread_with_a_cap_notifies_that_many_at_creation(tmp_path: Path) -> None:
    """The Captain API class (AD-424): a discuss thread with no @mention and cap 1 notifies one agent, the first
    subscribed crew member in registry order."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
    assert (created["max_responders"], created["mentions"]) == (1, [])  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert [(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [(crew.forge.id, False)]
    assert _pending(crew) == [1, 0, 0]


@pytest.mark.parametrize("thread_mode", ["action", "memory_query"])
async def test_a_routed_non_discuss_thread_with_a_cap_notifies_every_target(tmp_path: Path, thread_mode: str) -> None:
    """AD-424 caps only discuss threads, at creation as on replies. The Captain API takes action (one of the
    ontology's four modes, BF-1072) and social_memory sends memory_query with a cap in process; such a creation with
    cap 1 notifies all."""
    crew = await _crew(tmp_path)
    created = await _create(
        crew, "captain", "Captain", "Coolant loop status, anyone?", thread_mode=thread_mode, max_responders=1,
    )
    assert (created["max_responders"], created["thread_mode"]) == (1, thread_mode)  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, False), (crew.laforge.id, False), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]


@pytest.mark.parametrize("cap", [0, -1, 7])
async def test_a_captain_thread_whose_cap_cuts_nothing_notifies_every_target(tmp_path: Path, cap: int) -> None:
    """The event carries the stored cap verbatim, and a cap that cuts nothing notifies every target. 0 is no cap (D3;
    T2 and T4 name two members, so this is the unnamed case a fallback reading 0 as 1 would fail); -1 is no cap, since
    the router reads only a cap above 0; 7 is above the three targets, so a clamp of the value would show."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "Coolant loop status, anyone?", max_responders=cap)
    assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (cap, "discuss", [])  # premise
    assert type(created["max_responders"]) is int  # premise: the value, not a look-alike (True == 1, 7.0 == 7)
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 3
    assert _notices(crew) == {(crew.forge.id, False), (crew.laforge.id, False), (crew.tucker.id, False)}
    assert _pending(crew) == [1, 1, 1]


async def test_a_cap_below_the_named_members_notifies_only_the_first_named(tmp_path: Path) -> None:
    """D1 and D2: the cap cuts named members too, in the router's order. A Captain thread naming Forge and LaForge
    with cap 1 notifies Forge only (BF-016a keeps the resolved names, in order; the cap keeps the first)."""
    crew = await _crew(tmp_path)
    created = await _create(
        crew, "captain", "Captain", "@Forge @LaForge coolant loop status? One of you is enough.", max_responders=1,
    )
    assert (created["max_responders"], created["mentions"]) == (1, ["Forge", "LaForge"])  # premise
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert [(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent] == [(crew.forge.id, True)]
    assert _pending(crew) == [1, 0, 0]
