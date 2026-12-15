"""BF-1077 (#2143 B1): the Captain's push reaches the assignee when nothing else runs the item.

Contract: prompts/bf-1077-work-item-assigned-reaches-the-assignee.md (D1-D6). Real: the workforce router
(``POST /api/work-items/{id}/assign`` over httpx's ASGI transport), ``WorkItemStore`` on tmp_path with the production
admission (``ProbOSRuntime.resolve_workforce_pull_resource`` on a runtime object that carries only the resolver's
attributes, as tests/test_ad1187_agent_work_pull.py builds it), the AD-654c ``Dispatcher``, two ``TrainingAgent``s
(Tucker, O'Brien) whose cognitive lifecycle records instead of thinking, each with a real ``AgentCognitiveQueue`` run by
its own processor (priority, then age), the ``WorkItemRouter`` (``HybridDispatchConfig`` defaults) whose
``is_dispatchable`` is bound into the store as startup binds it, the hub's WebSocket ingress validator, and startup's
``_wire_hybrid_dispatch``. Stand-ins, named: the agent registry (``_Registry``), the admission's ontology and trust reads
(``_Ontology``, ``_Trust``), the router's department dispatcher (``_Route``: a direct decision for a named agent, or a
broadcast), the chat thread store (``_ThreadStore``), each agent's runtime (``_Runtime``: the agentic run is off, so
AD-839's handler takes its single-shot path), a store whose booking start raises (``_BrokenStore``), and the wiring
test's store (``_PredicateSink``). No LLM runs; a queue wait is bounded only as a safety net.

Red at the base src: X1 (4), X3 (2), X4 (2), X5 (3), X10[push_board_edit], X11 (5), X12, X13, X14, X16 (5). Green at the
base by design: X2 (8), X6 (8), X7, X8, X9 (2), X10[router_board_edit, router_legacy_claim], X15: pushes the assignee does
not run, the router's deliveries and a promoted turn's run stay as they are (contract section 5). X15 also drives AD-1165's
real ``run_with_promotion`` on the real store and ``ChatThreadStore``.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI

from probos.activation.dispatcher import Dispatcher
from probos.cognitive.queue import AgentCognitiveQueue
from probos.cognitive.training_officer import TrainingAgent
from probos.cognitive.turn_promotion import PROMOTION_SOURCE, run_with_promotion
from probos.config import HybridDispatchConfig, SystemConfig
from probos.events import EventType
from probos.mesh.department_dispatcher import RoutingDecision, RoutingMode
from probos.mesh.work_item_router import WorkItemRouter
from probos.routers import workforce as workforce_router
from probos.routers.deps import get_runtime, get_ws_broadcast
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_hybrid_dispatch
from probos.threads import ChatThreadStore
from probos.types import AgentState, IntentMessage, IntentResult
from probos.workforce import AGENT_WORK_METADATA_KEY, BookableResource, WorkItemStore
from probos.ws_event_stream import WSEventStreamHub

CA_LOGGER = "probos.cognitive.cognitive_agent"
WF_LOGGER = "probos.workforce"
OTHER = "operations_officer-0"


class _Registry:
    """The agent registry: the Dispatcher resolves an agent-id target with ``get`` and a broadcast with ``all``; the
    admission reads both."""

    def __init__(self, *agents: Any) -> None:
        self.agents = {agent.id: agent for agent in agents}

    def get(self, agent_id: str) -> Any:
        return self.agents.get(agent_id)

    def all(self) -> list[Any]:
        return list(self.agents.values())


class _Ontology:
    """The one ontology read the admission's identity check makes (``get_agent_department``)."""

    def get_agent_department(self, agent_type: str) -> str:
        return "operations"


class _Trust:
    """The trust read of the admission: 0.75, a commander (``Rank.from_trust``)."""

    def get_score(self, agent_id: str) -> float:
        return 0.75


class _RecordingQueue(AgentCognitiveQueue):
    """The real queue. It keeps each intent it accepted and, when its own processor runs (``_drain``), each
    (intent, result) its handler returned, in the order handled."""

    def __init__(self, *, handler: Any, **kwargs: Any) -> None:
        self.accepted: list[Any] = []
        self.handled: list[tuple[Any, Any]] = []
        self._progress = asyncio.Event()

        async def _record(intent: Any) -> Any:
            result = None
            try:
                result = await handler(intent)
                return result
            finally:
                self.handled.append((intent, result))
                self._progress.set()

        super().__init__(handler=_record, **kwargs)

    def enqueue(self, intent: Any, priority: Any, *, js_msg: Any | None = None) -> bool:
        ok = super().enqueue(intent, priority, js_msg=js_msg)
        if ok:
            self.accepted.append(intent)
        return ok

    async def handled_count(self, count: int) -> None:
        while len(self.handled) < count:
            self._progress.clear()
            await self._progress.wait()


class _Route:
    """Stands in for the router's ``DepartmentDispatcher``: a direct decision for ``agent_id`` (its Hebbian pick), or
    a broadcast when ``agent_id`` is None (no confident pick)."""

    def __init__(self, agent_id: str | None) -> None:
        self.agent_id = agent_id

    def route(self, *, intent: str, candidates: list[str], work_item: Any) -> RoutingDecision:
        if self.agent_id is None:
            return RoutingDecision(
                mode=RoutingMode.BROADCAST, agent_id=None, confidence=0.0, runner_up_weight=0.0,
                reason="test_broadcast", department_id=None,
            )
        return RoutingDecision(
            mode=RoutingMode.DIRECT, agent_id=self.agent_id, confidence=1.0, runner_up_weight=0.0,
            reason="test_route", department_id=None,
        )


class _ThreadStore:
    """Stands in for the chat thread store: the one default thread the handler writes to (test_bf900's copy)."""

    def __init__(self) -> None:
        self.thread = SimpleNamespace(id="thread-1")
        self.messages: list[dict[str, Any]] = []

    def get_or_create_default_for_agent(self, agent_id: str, agent_callsign: str) -> Any:
        return self.thread

    def append_message(
        self, thread_id: str, *, author_id: str, role: str, body: str, metadata: dict | None = None, **_kw: Any,
    ) -> None:
        self.messages.append({"thread_id": thread_id, "author_id": author_id, "role": role, "body": body})


class _Runtime(SimpleNamespace):
    """Exactly the attributes the AD-839 handler reads here; every other read is a getattr default."""


class _BrokenStore:
    """A work item store whose booking start raises (a closed database)."""

    async def start_booking(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the work item database is not open")


class _PredicateSink:
    """The wiring test's store: it records what startup binds as the router's predicate."""

    def __init__(self) -> None:
        self.bound: list[Any] = []

    def attach_dispatch_predicate(self, predicate: Any) -> None:
        self.bound.append(predicate)


class _Moves:
    """The store's ``emit_event``: every frame, in order, as (type, data). A type in ``fail_once`` is recorded, then
    raises once: a board listener that fails (X16)."""

    def __init__(self) -> None:
        self.frames: list[tuple[str, dict[str, Any]]] = []
        self.fail_once: set[str] = set()

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        kind = getattr(event_type, "value", event_type)
        self.frames.append((kind, data))
        if kind in self.fail_once:
            self.fail_once.discard(kind)
            raise RuntimeError(f"a board listener of {kind} failed")


def _member(store: WorkItemStore, agent_id: str | None = None) -> SimpleNamespace:
    """A real TrainingAgent marked active (his run loop is not started), with a recording lifecycle, his own DM thread
    store and runtime, and his own real queue whose processor hands each intent to ``handle_intent``."""
    agent = TrainingAgent(
        pool="training_officer", llm_client=MagicMock(), runtime=None, **({"agent_id": agent_id} if agent_id else {}),
    )
    agent.state = AgentState.ACTIVE

    def _answer(intent: Any, *_args: Any, **_kwargs: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=agent.id, success=True, result="On it.", confidence=0.5)

    lifecycle = AsyncMock(side_effect=_answer)
    agent._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    threads = _ThreadStore()
    agent._runtime = _Runtime(
        work_item_store=store,
        config=SimpleNamespace(agentic_dispatch=SimpleNamespace(enabled=False)),
        chat_thread_store=threads,
    )
    queue = _RecordingQueue(agent_id=agent.id, handler=agent.handle_intent)
    return SimpleNamespace(agent=agent, id=agent.id, lifecycle=lifecycle, answer=_answer, threads=threads, queue=queue)


@pytest.fixture
async def ship(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real route, store, Dispatcher, queues and router, with the production admission; Tucker and O'Brien
    aboard."""
    moves = _Moves()
    admission = object.__new__(ProbOSRuntime)  # the resolver's attributes only (tests/test_ad1187_agent_work_pull.py)
    store = WorkItemStore(
        db_path=str(tmp_path / "work.db"), emit_event=moves, tick_interval=1000,
        pull_resource_resolver=admission.resolve_workforce_pull_resource,
    )
    await store.start()
    try:
        tucker = _member(store)
        obrien = _member(store, OTHER)
        for member, callsign in ((tucker, "Tucker"), (obrien, "O'Brien")):
            store.register_resource(
                BookableResource(resource_id=member.id, agent_type="training_officer", callsign=callsign),
            )
        registry = _Registry(tucker.agent, obrien.agent)
        admission.registry = registry
        admission.ontology = _Ontology()
        admission.trust_network = _Trust()
        admission.work_item_store = store
        dispatcher = Dispatcher(
            registry=registry, ontology=None, get_queue={tucker.id: tucker.queue, obrien.id: obrien.queue}.get,
        )
        store.attach_dispatcher(dispatcher)
        routes = _Route(tucker.id)
        router = WorkItemRouter(
            dispatcher=dispatcher, department_dispatcher=routes, registry=registry, config=HybridDispatchConfig(),
        )
        # As startup binds it (_wire_hybrid_dispatch). The base has no such seam, so the red-first run of this file on
        # the base skips the binding; X13 pins the seam and its wiring.
        attach = getattr(store, "attach_dispatch_predicate", None)
        if attach is not None:
            attach(router.is_dispatchable)
        app = FastAPI()
        app.include_router(workforce_router.router)
        route_runtime = SimpleNamespace(work_item_store=store)
        app.dependency_overrides[get_runtime] = lambda: route_runtime
        app.dependency_overrides[get_ws_broadcast] = lambda: (lambda _event: None)
        yield SimpleNamespace(
            store=store, moves=moves, tucker=tucker, obrien=obrien, registry=registry, dispatcher=dispatcher,
            app=app, router=router, routes=routes,
        )
    finally:
        await store.stop()


async def _push(ship: SimpleNamespace, work_item_id: str, resource_id: str) -> dict[str, Any]:
    """The Captain's push as the HXI sends it (``{"resource_id": ...}`` only); returns the booking it answers with."""
    transport = httpx.ASGITransport(app=ship.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(f"/api/work-items/{work_item_id}/assign", json={"resource_id": resource_id})
    assert response.status_code == 200, response.text  # the route's answer is unchanged
    return response.json()["booking"]


async def _item(
    ship: SimpleNamespace, title: str, *, work_type: str = "task", moves: tuple[str, ...] = (), **fields: Any,
) -> Any:
    """A work item made by the Captain, then moved through the board's own transitions."""
    item = await ship.store.create_work_item(
        title=title, description=f"{title}.", work_type=work_type, created_by="captain", **fields,
    )
    for status in moves:
        assert await ship.store.transition_work_item(item.id, status) is not None  # premise: the move is allowed
    return await ship.store.get_work_item(item.id)


async def _dispatchable(ship: SimpleNamespace, title: str, *, priority: int = 3) -> Any:
    """An open task the router delivers (``metadata["dispatchable"]``, as AD-845's delegated task is made)."""
    return await _item(ship, title, priority=priority, metadata={"dispatchable": True})


async def _route_created(ship: SimpleNamespace, item: Any, *, to: str | None) -> None:
    """The router's creation path: the store's own ``work_item_created`` frame, in the runtime's envelope, routed to
    ``to`` (a broadcast when None)."""
    ship.routes.agent_id = to
    queues = (ship.tucker.queue, ship.obrien.queue)
    before = sum(len(queue.accepted) for queue in queues)
    data = next(d for kind, d in ship.moves.frames if kind == "work_item_created" and d["work_item"]["id"] == item.id)
    await ship.router.on_work_item_created({"type": "work_item_created", "data": data})
    # premise: the router delivered it (on_work_item_created swallows errors)
    assert sum(len(queue.accepted) for queue in queues) == before + (1 if to else 2)


async def _route_now(ship: SimpleNamespace, work_item_id: str) -> None:
    """The router as AD-855's resume and AD-875's sweep call it: ``dispatch_work_item`` on the item as it is now."""
    ship.routes.agent_id = ship.tucker.id
    assert await ship.router.dispatch_work_item((await ship.store.get_work_item(work_item_id)).to_dict()) is True


async def _drain(queue: _RecordingQueue, count: int) -> list[tuple[Any, Any]]:
    """Runs the queue's own processor until it has handled ``count`` more intents; returns those, in order."""
    start = len(queue.handled)
    await queue.start()
    try:
        await asyncio.wait_for(queue.handled_count(start + count), timeout=10)  # a safety net, not a wait on the clock
    finally:
        await queue.shutdown()
    return list(queue.handled[start:])


def _outcomes(handled: list[tuple[Any, Any]]) -> list[tuple[str, Any, Any, Any]]:
    """(intent, sender, success, error) per handled delivery; a delivery the agent does not act on (``handle_intent``
    returns None, as for ``work_item_assigned``) has success and error None."""
    return [
        (
            intent.intent, intent.params.get("_source_type"),
            None if result is None else result.success, None if result is None else result.error,
        )
        for intent, result in handled
    ]


def _not_run(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The handler's INFO lines for a push it does not run."""
    return [
        rec.getMessage() for rec in caplog.records
        if rec.name == CA_LOGGER and rec.levelno == logging.INFO
        and rec.getMessage().startswith("BF-1077: a pushed delivery")
    ]


def _claim_failures(caplog: pytest.LogCaptureFixture) -> list[str]:
    """WARNINGs of the after-run claim: BF-900's refusal, AD-839's raise, the registry's refused edge."""
    return [
        rec.getMessage() for rec in caplog.records
        if rec.name in (CA_LOGGER, WF_LOGGER) and rec.levelno >= logging.WARNING
        and rec.getMessage().startswith(("BF-900", "AD-839", "Invalid transition"))
    ]


@pytest.mark.parametrize(("work_type", "moves"), [
    ("task", ()), ("work_order", ()), ("work_order", ("open", "scheduled")), ("duty", ()),
], ids=["task-open", "work_order-draft", "work_order-scheduled", "duty-scheduled"])
async def test_a_push_of_an_item_nothing_else_runs_starts_its_booking_and_runs_the_assignee_once(
    ship: SimpleNamespace, work_type: str, moves: tuple[str, ...], caplog: pytest.LogCaptureFixture,
) -> None:
    """X1 (D1, D3, D4, D5). An item no router delivers, not agent work, never started, pushed from draft, open or
    scheduled: Tucker's queue holds one ``work_item_dispatched`` naming the push's booking; his queue processor runs
    it once, the Captain's task and his answer are in his DM thread, and the booking start moved booking and item."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Calibrate the sensor array", work_type=work_type, moves=moves)
    booking = await _push(ship, item.id, ship.tucker.id)
    assert booking["status"] == "scheduled" and booking["resource_id"] == ship.tucker.id  # premise: the push booked

    assert [(i.intent, i.params["_source_type"], i.params.get("booking_id")) for i in ship.tucker.queue.accepted] == [
        ("work_item_dispatched", "workforce", booking["id"]),
    ]

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    task = ship.tucker.lifecycle.await_args.args[0]
    assert task.intent == "direct_message" and task.params["from"] == "captain"
    assert "Calibrate the sensor array" in task.params["text"]
    assert [m["role"] for m in ship.tucker.threads.messages] == ["captain", "agent"]
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id
    started = await ship.store.get_booking(booking["id"])
    assert started.status == "active" and started.actual_start is not None
    assert _claim_failures(caplog) == [] and _not_run(caplog) == []


_NOTICES: dict[str, tuple[dict[str, Any], str, tuple[str, ...]]] = {
    "dispatchable_metadata": ({"metadata": {"dispatchable": True}}, "task", ()),  # clause a
    "dispatchable_tag": ({"tags": ["consultation"]}, "task", ()),  # clause a (HybridDispatchConfig's default tag)
    "blocked": ({}, "task", ("blocked",)),  # clause d
    "in_progress": ({}, "work_order", ("open", "blocked", "in_progress")),  # clause d (unassigned, by the board)
    "card": ({}, "card", ()),  # clause c: a card has no in_progress status
    "agent_work": ({"metadata": {AGENT_WORK_METADATA_KEY: {"kind": "request"}}}, "task", ()),  # clause b
    "thread_bound": ({"metadata": {"thread_id": "thread-7"}}, "task", ()),  # clause b: AD-1165's promoted-turn key
    "published_for_pull": ({"metadata": {"agent_pull": {"version": 1, "scope": "ship"}}}, "task", ()),  # clause b
}


@pytest.mark.parametrize("case", list(_NOTICES))
async def test_a_push_of_an_item_its_assignee_does_not_run_stays_a_notice_as_on_the_base(
    ship: SimpleNamespace, case: str,
) -> None:
    """X2 (D1, clauses a-d). An item the router delivers, started work, a card, or agent-created work: the push is
    answered and booked as before and sends ``work_item_assigned``, which the agent does not act on. Nothing runs and
    item and booking stay scheduled, as on the base."""
    fields, work_type, moves = _NOTICES[case]
    item = await _item(ship, "Purge the plasma vents", work_type=work_type, moves=moves, **fields)
    booking = await _push(ship, item.id, ship.tucker.id)

    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_assigned"]
    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_assigned", "workforce", None, None)]
    assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == ship.tucker.id
    assert (await ship.store.get_booking(booking["id"])).status == "scheduled"


@pytest.mark.parametrize("then", ["unassign", "unassign_and_push_to_obrien"])
async def test_an_unassign_during_a_pushed_run_is_kept_and_a_new_push_of_that_item_stays_a_notice(
    ship: SimpleNamespace, then: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X3 (D1 clause e, D5; review round 3 F4). While Tucker runs a pushed item, the Captain unassigns it (and pushes
    it to O'Brien). Tucker's run is not stopped (no cancellation path exists) and runs once; the claim after it does
    not undo the Captain's edit; the item had a started booking, so O'Brien's push is a notice and he runs nothing."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Realign the deflector dish")
    first = await _push(ship, item.id, ship.tucker.id)
    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_dispatched"]  # premise: the push is a delivery
    second: list[dict[str, Any]] = []

    async def _the_captain_acts_during_the_run(intent: Any, *args: Any, **kwargs: Any) -> IntentResult:
        assert await ship.store.unassign_work_item(item.id, reason="captain")
        if then == "unassign_and_push_to_obrien":
            second.append(await _push(ship, item.id, ship.obrien.id))
        return ship.tucker.answer(intent, *args, **kwargs)

    ship.tucker.lifecycle.side_effect = _the_captain_acts_during_the_run
    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    gone = await ship.store.get_booking(first["id"])
    assert gone.status == "cancelled" and gone.actual_start is not None
    current = await ship.store.get_work_item(item.id)
    if then == "unassign":
        assert current.status == "open" and current.assigned_to is None  # the claim after the run did not undo it
        assert ship.obrien.queue.accepted == []
    else:
        assert current.status == "scheduled" and current.assigned_to == ship.obrien.id
        assert [i.intent for i in ship.obrien.queue.accepted] == ["work_item_assigned"]
        notice = await _drain(ship.obrien.queue, 1)
        assert _outcomes(notice) == [("work_item_assigned", "workforce", None, None)]
        assert ship.obrien.lifecycle.await_count == 0
        assert (await ship.store.get_booking(second[0]["id"])).status == "scheduled"
    assert _claim_failures(caplog) == []


@pytest.mark.parametrize("to", ["obrien", "tucker"])
async def test_a_push_unassigned_and_pushed_again_before_its_delivery_runs_once_on_the_new_booking(
    ship: SimpleNamespace, to: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X4 (D3, D4). Pushed to Tucker, unassigned, pushed again (to O'Brien or to Tucker) before either delivery is
    handled. The first delivery names a cancelled booking: it is refused, writes nothing and logs one INFO line. The
    second starts its own booking and runs once."""
    caplog.set_level(logging.INFO)
    target = ship.obrien if to == "obrien" else ship.tucker
    item = await _item(ship, "Reroute the EPS conduits")
    first = await _push(ship, item.id, ship.tucker.id)
    assert await ship.store.unassign_work_item(item.id, reason="captain")
    second = await _push(ship, item.id, target.id)
    assert [(i.intent, i.params.get("booking_id")) for i in ship.tucker.queue.accepted][0] == (
        "work_item_dispatched", first["id"],
    )  # premise: both pushes are deliveries
    assert [(i.intent, i.params.get("booking_id")) for i in target.queue.accepted][-1] == (
        "work_item_dispatched", second["id"],
    )

    frames_before = len(ship.moves.frames)
    on_tucker = await _drain(ship.tucker.queue, 1 if to == "obrien" else 2)

    assert _outcomes(on_tucker)[0] == ("work_item_dispatched", "workforce", False, "work_item_delivery_stale")
    if to == "obrien":
        assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
        assert len(ship.moves.frames) == frames_before  # the refusal wrote nothing the board hears
        assert (await ship.store.get_work_item(item.id)).status == "scheduled"
        ran = await _drain(ship.obrien.queue, 1)
        assert _outcomes(ran) == [("work_item_dispatched", "workforce", True, None)]
    else:
        assert _outcomes(on_tucker)[1] == ("work_item_dispatched", "workforce", True, None)
    assert target.lifecycle.await_count == 1
    assert [m["role"] for m in target.threads.messages] == ["captain", "agent"]
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == target.id
    cancelled = await ship.store.get_booking(first["id"])
    assert cancelled.status == "cancelled" and cancelled.actual_start is None
    assert (await ship.store.get_booking(second["id"])).status == "active"
    lines = _not_run(caplog)
    assert len(lines) == 1 and item.id in lines[0] and first["id"] in lines[0]


@pytest.mark.parametrize("case", ["no_booking_id", "another_agents_booking", "store_raises"])
async def test_a_pushed_delivery_without_its_own_scheduled_booking_is_not_run(
    ship: SimpleNamespace, case: str, caplog: pytest.LogCaptureFixture,
) -> None:
    """X5 (D4). A workforce delivery to Tucker with no booking id, naming O'Brien's booking, or whose store cannot
    start a booking: refused with ``work_item_delivery_stale`` and one INFO line; no thread row, no lifecycle, no
    frame; O'Brien's booking and item untouched (a WARNING names the booking when the start raised)."""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Inspect the relays")
    theirs = await _push(ship, item.id, ship.obrien.id)  # O'Brien's push: his booking, the item his
    params: dict[str, Any] = {
        "work_item_id": item.id, "title": item.title, "description": item.description, "_source_type": "workforce",
    }
    if case != "no_booking_id":
        params["booking_id"] = theirs["id"]
    if case == "store_raises":
        ship.tucker.agent._runtime.work_item_store = _BrokenStore()
    frames_before = len(ship.moves.frames)

    result = await ship.tucker.agent.handle_intent(
        IntentMessage(intent="work_item_dispatched", params=params, target_agent_id=ship.tucker.id),
    )

    assert result is not None and (result.success, result.error) == (False, "work_item_delivery_stale")
    assert ship.tucker.lifecycle.await_count == 0 and ship.tucker.threads.messages == []
    assert len(ship.moves.frames) == frames_before
    assert (await ship.store.get_booking(theirs["id"])).status == "scheduled"
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == ship.obrien.id
    assert len(_not_run(caplog)) == 1
    raised = [
        rec.getMessage() for rec in caplog.records
        if rec.name == CA_LOGGER and rec.levelno == logging.WARNING and rec.getMessage().startswith("BF-1077: booking")
    ]
    assert len(raised) == (1 if case == "store_raises" else 0)


@pytest.mark.parametrize("priority", [5, 3])
@pytest.mark.parametrize("to", ["tucker", "obrien"])
@pytest.mark.parametrize("order", ["route_then_push", "push_then_route"])
async def test_a_router_delivery_and_a_push_of_a_dispatchable_item_run_it_once_as_on_the_base(
    ship: SimpleNamespace, order: str, to: str, priority: int,
) -> None:
    """X6 (D1 clause a; review rounds 2 and 3). The router delivers a dispatchable item to Tucker, and the Captain
    pushes it to Tucker or O'Brien, in either order, at priority 5 (the router's delivery is LOW, the push NORMAL) or
    3. The push is a notice, so the router's delivery is the one run, in every queue order and for one or two agents;
    the router's branch is untouched, so the item and booking end as on the base."""
    pushed = ship.tucker if to == "tucker" else ship.obrien
    item = await _dispatchable(ship, "Purge the plasma vents", priority=priority)
    if order == "route_then_push":
        await _route_created(ship, item, to=ship.tucker.id)
        booking = await _push(ship, item.id, pushed.id)
    else:
        booking = await _push(ship, item.id, pushed.id)
        await _route_created(ship, item, to=ship.tucker.id)
    queued = ship.tucker.queue.accepted + ship.obrien.queue.accepted
    assert sorted((i.intent, i.params["_source_type"]) for i in queued) == [
        ("work_item_assigned", "workforce"), ("work_item_dispatched", "work_item_router"),
    ]

    handled = await _drain(ship.tucker.queue, 2 if to == "tucker" else 1)
    if to == "obrien":
        handled += await _drain(ship.obrien.queue, 1)

    outcomes = _outcomes(handled)
    assert [o for o in outcomes if o[0] == "work_item_dispatched"] == [
        ("work_item_dispatched", "work_item_router", True, None),
    ]
    assert [o for o in outcomes if o[0] == "work_item_assigned"] == [("work_item_assigned", "workforce", None, None)]
    assert ship.tucker.lifecycle.await_count == 1 and ship.obrien.lifecycle.await_count == 0
    current = await ship.store.get_work_item(item.id)
    assert current.status == "scheduled" and current.assigned_to == pushed.id  # BF-607 and BF-900 as on the base
    assert (await ship.store.get_booking(booking["id"])).status == "scheduled"


async def test_a_broadcast_of_an_unassigned_item_runs_on_every_recipient_as_on_the_base(ship: SimpleNamespace) -> None:
    """X7 (policy a; review round 3 F1). A router broadcast reaches every crew agent; each recipient runs it, as BF-606
    describes (at least once), and the first claims it."""
    item = await _dispatchable(ship, "Scan for tachyon emissions")
    await _route_created(ship, item, to=None)

    handled = await _drain(ship.tucker.queue, 1) + await _drain(ship.obrien.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)] * 2
    assert ship.tucker.lifecycle.await_count == 1 and ship.obrien.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


async def test_an_ad855_resume_of_an_in_progress_item_still_runs(ship: SimpleNamespace) -> None:
    """X8 (the router branch untouched). Tucker's item was parked on a capability request and the Captain approved it:
    the resume moves it blocked -> in_progress and hands it to the router (capability_gap_driver.py ``_resume``,
    ``_redispatch``). The delivery runs."""
    item = await _dispatchable(ship, "Survey the nebula")
    await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id)
    assert await ship.store.transition_work_item(item.id, "in_progress")
    assert await ship.store.transition_work_item(
        item.id, "blocked", metadata_patch={"blocked_reason": "capability", "capability_request_id": "req-1"},
    )
    assert await ship.store.transition_work_item(
        item.id, "in_progress", source="capability_gap_driver", expected_status="blocked",
        expected={"capability_request_id": "req-1"},
    )
    await _route_now(ship, item.id)

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


@pytest.mark.parametrize("reason", ["assignee_live", "stalled"])
async def test_an_ad875_redispatch_still_runs(ship: SimpleNamespace, reason: str) -> None:
    """X9 (the router branch untouched). The Quartermaster re-dispatches an open item whose assignee is live
    (``live_redispatch``), or a stalled in_progress item after unassigning it (``clear_and_reroute``). The delivery
    runs; the rerouted item is claimed after the run (BF-607), as on the base."""
    item = await _dispatchable(ship, "Survey the nebula")
    await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id)
    if reason == "stalled":
        assert await ship.store.transition_work_item(item.id, "in_progress")
        assert await ship.store.unassign_work_item(item.id, reason="quartermaster: assignee not live")
    await _route_now(ship, item.id)

    handled = await _drain(ship.tucker.queue, 1)

    assert _outcomes(handled) == [("work_item_dispatched", "work_item_router", True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    current = await ship.store.get_work_item(item.id)
    assert current.status == "in_progress" and current.assigned_to == ship.tucker.id


@pytest.mark.parametrize("case", ["router_board_edit", "router_legacy_claim", "push_board_edit"])
async def test_a_board_edit_or_a_legacy_claim_before_the_delivery_leaves_it_runnable(
    ship: SimpleNamespace, case: str,
) -> None:
    """X10 (review round 3 F2). A title edit, or O'Brien's legacy claim, made before Tucker's delivery is handled: the
    router's delivery runs, as on the base; a push's delivery runs too (its booking start reads status and assignee,
    which a title edit does not change)."""
    booking: dict[str, Any] | None = None
    if case == "push_board_edit":
        item = await _item(ship, "Purge the plasma vents")
        booking = await _push(ship, item.id, ship.tucker.id)
    else:
        item = await _dispatchable(ship, "Purge the plasma vents")
        await _route_created(ship, item, to=ship.tucker.id)
    if case == "router_legacy_claim":
        claimed = await ship.store.claim_work_item(ship.obrien.id, work_item_id=item.id)
        assert claimed is not None and claimed[0].assigned_to == ship.obrien.id  # premise: the legacy claim landed
    else:
        assert await ship.store.update_work_item(item.id, title="Purge the plasma vents now") is not None

    handled = await _drain(ship.tucker.queue, 1)

    sender = "workforce" if case == "push_board_edit" else "work_item_router"
    assert _outcomes(handled) == [("work_item_dispatched", sender, True, None)]
    assert ship.tucker.lifecycle.await_count == 1
    if booking is not None:
        assert (await ship.store.get_booking(booking["id"])).status == "active"
        assert (await ship.store.get_work_item(item.id)).status == "in_progress"


@pytest.mark.parametrize(
    "case", ["item_status", "item_assignee", "booking_resource", "booking_not_scheduled", "no_booking"],
)
async def test_the_booking_start_compare_and_set_refuses_and_writes_nothing(ship: SimpleNamespace, case: str) -> None:
    """X11 (D3). ``start_booking(id, expected_status="scheduled", expected_assigned_to=Tucker)`` on a booking whose item
    was parked, whose item was reassigned by an edit, that is O'Brien's, that was cancelled, or that does not exist:
    None; the item and booking rows are as they were; no frame."""
    owner = ship.obrien if case == "booking_resource" else ship.tucker
    item = await _item(ship, "Inspect the relays", work_type="work_order" if case == "item_status" else "task")
    booking = await ship.store.assign_work_item(item.id, owner.id)
    assert booking is not None
    booking_id = booking.id
    if case == "item_status":
        assert await ship.store.transition_work_item(item.id, "blocked") is not None  # a work order's scheduled edge
    elif case == "item_assignee":
        assert await ship.store.update_work_item(item.id, assigned_to=ship.obrien.id) is not None
    elif case == "booking_resource":
        assert await ship.store.update_work_item(item.id, assigned_to=ship.tucker.id) is not None
    elif case == "booking_not_scheduled":
        assert await ship.store.unassign_work_item(item.id, reason="captain")
    else:
        booking_id = "no-such-booking"
    item_before = await ship.store.get_work_item(item.id)
    booking_before = await ship.store.get_booking(booking.id)
    frames_before = len(ship.moves.frames)

    started = await ship.store.start_booking(
        booking_id, expected_status="scheduled", expected_assigned_to=ship.tucker.id,
    )

    assert started is None
    assert await ship.store.get_work_item(item.id) == item_before
    assert await ship.store.get_booking(booking.id) == booking_before
    assert len(ship.moves.frames) == frames_before


async def test_a_booking_start_sends_the_board_one_item_frame_with_the_started_booking(ship: SimpleNamespace) -> None:
    """X12 (D6). A booking start emits ``work_item_updated`` (the moved item and the started booking, the two keys the
    HXI's case reads) and then ``booking_started``; the frame is JSON and the hub's ingress validator accepts it."""
    item = await _item(ship, "Calibrate the sensor array")
    booking = await ship.store.assign_work_item(item.id, ship.tucker.id)
    before = len(ship.moves.frames)

    started = await ship.store.start_booking(booking.id)

    frames = ship.moves.frames[before:]
    assert [kind for kind, _ in frames] == [EventType.WORK_ITEM_UPDATED.value, EventType.BOOKING_STARTED.value]
    frame = frames[0][1]
    assert frame["work_item"]["id"] == item.id and frame["work_item"]["status"] == "in_progress"
    assert frame["work_item"]["assigned_to"] == ship.tucker.id
    assert frame["booking"] == started.to_dict() and frame["booking"]["status"] == "active"
    json.dumps(frame)  # the WebSocket carries it as JSON
    # The hub's own ingress validator (no public seam returns its verdict).
    accepted = WSEventStreamHub(SimpleNamespace())._prepare_ingress(
        {"type": "work_item_updated", "data": frame, "timestamp": 1.0},
    )
    assert accepted.trigger == {"id": item.id, "work_type": "task", "status": "in_progress", "parent_id": None}


def test_hybrid_dispatch_wiring_binds_the_routers_own_predicate_into_the_store() -> None:
    """X13 (D2). Startup's hybrid dispatch wiring binds the router's own ``is_dispatchable`` into the store, once."""
    sink = _PredicateSink()
    runtime = SimpleNamespace(
        hebbian_router=MagicMock(), ontology=MagicMock(), dispatcher=MagicMock(), registry=_Registry(),
        emit_event=None, work_item_store=sink,
    )

    assert _wire_hybrid_dispatch(runtime=runtime, config=SystemConfig()) is True

    assert sink.bound == [runtime.work_item_router.is_dispatchable]


async def test_a_dispatchable_check_that_raises_leaves_the_push_a_notice(
    ship: SimpleNamespace, caplog: pytest.LogCaptureFixture,
) -> None:
    """X14 (D2). A router predicate that raises counts as dispatchable: the push is a notice, with one WARNING."""
    caplog.set_level(logging.WARNING, logger=WF_LOGGER)

    def _raises(_item: dict[str, Any]) -> bool:
        raise RuntimeError("the router's configuration is not loaded")

    ship.store.attach_dispatch_predicate(_raises)
    item = await _item(ship, "Inspect the relays")
    await _push(ship, item.id, ship.tucker.id)

    assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_assigned"]
    warned = [
        rec.getMessage() for rec in caplog.records
        if rec.name == WF_LOGGER and rec.getMessage().startswith("BF-1077: the router's dispatchable check raised")
    ]
    assert len(warned) == 1 and item.id in warned[0]


async def test_an_unassigned_promoted_turn_pushed_to_another_agent_stays_a_notice_while_its_run_goes_on(
    ship: SimpleNamespace, tmp_path: Path,
) -> None:
    """X15 (D1 clause b; review round 1 F1). Tucker's DM turn is promoted by AD-1165's real ``run_with_promotion``: its
    record is assigned to him, ``in_progress``, with no booking, while the run goes on. The Captain unassigns the record
    and pushes it to O'Brien before the run ends. The record keeps its ``thread_id``, so the push is a notice: O'Brien
    runs nothing. Released, the promoted run reports to its thread once."""
    threads = ChatThreadStore(tmp_path / "threads.db")
    thread = threads.create_thread(title="Tucker", participants=[ship.tucker.id])
    release = asyncio.Event()
    hold: set[asyncio.Task[Any]] = set()
    report = "The sensor array is calibrated."

    async def _work() -> str:
        await release.wait()
        return report

    try:
        ack = await run_with_promotion(
            _work, promote_after_seconds=0.01,
            runtime=SimpleNamespace(work_item_store=ship.store, chat_thread_store=threads),
            agent_id=ship.tucker.id, thread_id=thread.id, request_text="calibrate the sensor array", hold=hold,
        )
        promoted = [i for i in await ship.store.list_work_items() if i.metadata.get("source") == PROMOTION_SOURCE]
        assert len(promoted) == 1 and promoted[0].id in ack  # premise: the turn was promoted and its run is held
        record = promoted[0]
        assert record.status == "in_progress" and record.assigned_to == ship.tucker.id
        assert record.metadata["thread_id"] == thread.id  # the marker clause b reads
        assert await ship.store.list_bookings(work_item_id=record.id) == []  # premise: a promoted run books nothing
        assert await ship.store.unassign_work_item(record.id, reason="captain")

        await _push(ship, record.id, ship.obrien.id)

        assert [i.intent for i in ship.obrien.queue.accepted] == ["work_item_assigned"]
        notice = await _drain(ship.obrien.queue, 1)
        assert _outcomes(notice) == [("work_item_assigned", "workforce", None, None)]
        assert ship.obrien.lifecycle.await_count == 0 and ship.obrien.threads.messages == []
    finally:
        release.set()
        while hold:  # the promoted run's own tasks, as tests/test_ad1165_turn_promotion.py settles them
            await asyncio.gather(*tuple(hold), return_exceptions=True)
            await asyncio.sleep(0)
    assert [m.body for m in threads.list_messages(thread.id)].count(report) == 1


@pytest.mark.parametrize("case", [
    "push_snapshot", "push_item_frame", "positional_snapshot", "positional_item_frame", "positional_booking_frame",
])
async def test_a_booking_start_whose_publication_fails_after_its_commit_is_still_a_start(
    ship: SimpleNamespace, case: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """X16 (D7; review round 1 F2). The booking start commits, then the snapshot refresh, or a board listener of
    ``work_item_updated`` or of ``booking_started``, raises once. The start stands: a push's delivery runs once on its
    active booking, and a positional caller (AD-1187's ``_begin`` calls so) gets the started booking back. Both frames
    are still attempted and one WARNING names the booking. (X5[store_raises] keeps the raise before any write.)"""
    caplog.set_level(logging.INFO)
    item = await _item(ship, "Calibrate the sensor array")
    if case.startswith("push"):
        booking_id = (await _push(ship, item.id, ship.tucker.id))["id"]
        assert [i.intent for i in ship.tucker.queue.accepted] == ["work_item_dispatched"]  # premise: a delivery
    else:
        booking = await ship.store.assign_work_item(item.id, ship.tucker.id)
        assert booking is not None
        booking_id = booking.id
    if case.endswith("snapshot"):
        refresh = ship.store._refresh_snapshot_cache  # fault injection: no public seam reaches the cache rebuild
        failed: list[bool] = []

        async def _fails_once() -> None:
            if not failed:
                failed.append(True)
                raise RuntimeError("the snapshot read failed")
            await refresh()

        monkeypatch.setattr(ship.store, "_refresh_snapshot_cache", _fails_once)
    else:
        ship.moves.fail_once.add("booking_started" if case == "positional_booking_frame" else "work_item_updated")
    before = len(ship.moves.frames)

    if case.startswith("push"):
        handled = await _drain(ship.tucker.queue, 1)
        assert _outcomes(handled) == [("work_item_dispatched", "workforce", True, None)]
        assert ship.tucker.lifecycle.await_count == 1 and _not_run(caplog) == []
    else:
        started = await ship.store.start_booking(booking_id)
        assert started is not None and started.id == booking_id and started.status == "active"

    assert [kind for kind, _ in ship.moves.frames[before:before + 2]] == ["work_item_updated", "booking_started"]
    assert (await ship.store.get_booking(booking_id)).status == "active"
    assert (await ship.store.get_work_item(item.id)).status == "in_progress"
    warned = [
        rec.getMessage() for rec in caplog.records
        if rec.name == WF_LOGGER and rec.levelno == logging.WARNING and rec.getMessage().startswith("BF-1077: booking")
    ]
    assert len(warned) == 1 and booking_id in warned[0]
