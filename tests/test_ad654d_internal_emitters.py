"""AD-654d: Tests for internal TaskEvent emitters.

Covers 4 emitters:
 1. RecreationService — move_required
 2. Delegation tags — [ASSIGN]/[HANDOFF]
 3. WorkItemStore — work_item_assigned
 4. Ward Room @mention — mention
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import uuid
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.activation.task_event import TaskEvent, task_event_for_agent
from probos.activation.dispatcher import Dispatcher, DispatchResult
from probos.types import Priority


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_dispatch_result(accepted=1, rejected=0, unroutable=0):
    return DispatchResult(
        event_id=uuid.uuid4().hex,
        target_count=accepted + rejected + unroutable,
        accepted=accepted,
        rejected=rejected,
        unroutable=unroutable,
        agent_ids=["agent-1"],
    )


def _make_dispatcher():
    """Mock dispatcher with dispatch() returning a successful DispatchResult."""
    d = MagicMock()
    d.dispatch = AsyncMock(return_value=_make_dispatch_result())
    return d


def _make_callsign_registry(mapping: dict[str, str] | None = None):
    """Mock CallsignRegistry.  mapping: {callsign: agent_id}."""
    mapping = mapping or {}
    reg = MagicMock()

    def _resolve(callsign):
        if callsign in mapping:
            return {"callsign": callsign, "agent_id": mapping[callsign], "agent_type": callsign.lower()}
        return None
    reg.resolve = MagicMock(side_effect=_resolve)
    return reg


# ───────────────────────────────────────────────────────────────────────────
# 1) RecreationService — move_required
# ───────────────────────────────────────────────────────────────────────────

class TestRecreationMoveRequired:
    """RecreationService emits move_required TaskEvent after a non-finishing move."""

    def _make_service(self, dispatcher=None, callsign_registry=None):
        from probos.recreation.service import RecreationService
        return RecreationService(
            ward_room=MagicMock(),
            records_store=None,
            emit_event_fn=MagicMock(),
            dispatcher=dispatcher,
            callsign_registry=callsign_registry,
        )

    @pytest.mark.asyncio
    async def test_move_required_emitted_after_move(self):
        """make_move() emits TaskEvent targeting next player's agent_id."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Wesley": "agent-wes"})
        svc = self._make_service(dispatcher=disp, callsign_registry=cr)

        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")
        game_id = game_info["game_id"]
        await svc.make_move(game_id, "Atlas", "0")

        disp.dispatch.assert_called_once()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        assert event.event_type == "move_required"
        assert event.target.agent_id == "agent-wes"
        assert event.priority == Priority.NORMAL
        assert event.source_type == "recreation"

    @pytest.mark.asyncio
    async def test_move_required_not_emitted_on_game_over(self):
        """No TaskEvent when game finishes."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Atlas": "agent-atl", "Wesley": "agent-wes"})
        svc = self._make_service(dispatcher=disp, callsign_registry=cr)

        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")
        game_id = game_info["game_id"]
        # Play a winning game for X (Atlas) — positions 0,1,2 = top row
        moves = [
            ("Atlas", "0"), ("Wesley", "3"),
            ("Atlas", "1"), ("Wesley", "4"),
            ("Atlas", "2"),  # Atlas wins (top row)
        ]
        for player, move in moves:
            disp.dispatch.reset_mock()
            await svc.make_move(game_id, player, move)

        # The last move (winning) should NOT have dispatched a move_required
        last_event = disp.dispatch.call_args
        if last_event is not None:
            event = last_event[0][0]
            assert event.event_type != "move_required", \
                "move_required should not be emitted on game-ending move"

    @pytest.mark.asyncio
    async def test_move_required_skipped_without_dispatcher(self):
        """Graceful degradation when dispatcher is None."""
        svc = self._make_service(dispatcher=None)
        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")
        game_id = game_info["game_id"]
        await svc.make_move(game_id, "Atlas", "0")

    @pytest.mark.asyncio
    async def test_move_required_payload_contains_game_context(self):
        """Payload includes game_id, board, valid_moves, opponent, your_symbol."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Wesley": "agent-wes"})
        svc = self._make_service(dispatcher=disp, callsign_registry=cr)

        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")
        game_id = game_info["game_id"]
        await svc.make_move(game_id, "Atlas", "0")

        event: TaskEvent = disp.dispatch.call_args[0][0]
        payload = event.payload
        assert payload["game_id"] == game_id
        assert payload["game_type"] == "tictactoe"
        assert "board" in payload
        assert "valid_moves" in payload
        assert payload["opponent"] == "Atlas"
        assert "your_symbol" in payload

    @pytest.mark.asyncio
    async def test_move_required_callsign_resolution_failure(self):
        """Unresolvable callsign: no crash, no dispatch."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({})  # Empty — nothing resolves
        svc = self._make_service(dispatcher=disp, callsign_registry=cr)

        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")
        game_id = game_info["game_id"]
        await svc.make_move(game_id, "Atlas", "0")

        disp.dispatch.assert_not_called()


# ───────────────────────────────────────────────────────────────────────────
# 2) Delegation Tags — [ASSIGN] / [HANDOFF]
# ───────────────────────────────────────────────────────────────────────────

class TestRecreationTurnQueueBinding:
    @pytest.mark.asyncio
    async def test_noncrew_cognitive_agent_binds_without_queue_admission(self) -> None:
        from probos.cognitive.counselor import CounselorAgent
        from probos.recreation.service import RecreationService
        from probos.startup.finalize import make_cognitive_queue_rehydrator

        service = RecreationService()
        runtime = SimpleNamespace(ontology=None, recreation_service=service)
        agent = CounselorAgent(runtime=runtime)
        agent.agent_type = "plain"
        bus = MagicMock()
        assert agent.recreation_turns is None

        await make_cognitive_queue_rehydrator(runtime, bus)(agent)

        assert agent.recreation_turns is service.turns
        assert bus.mock_calls == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "scenario", ["initial", "late", "stale", "recycled", "service_absent"],
    )
    async def test_rehydrator_binds_owner_before_queue_early_return(self, scenario: str) -> None:
        from probos.cognitive.counselor import CounselorAgent
        from probos.mesh.intent import IntentBus
        from probos.mesh.signal import SignalManager
        from probos.recreation.service import RecreationService
        from probos.startup.finalize import make_cognitive_queue_rehydrator

        bus = IntentBus(SignalManager())
        runtime = SimpleNamespace(ontology=None, emit_event=lambda kind, data: None)
        service = RecreationService()
        if scenario != "late":
            runtime.recreation_service = service
        agent = CounselorAgent(runtime=runtime)
        assert agent.recreation_turns is None
        rehydrate = make_cognitive_queue_rehydrator(runtime, bus)
        queues = []
        try:
            with patch.object(bus, "register_queue", wraps=bus.register_queue) as register:
                await rehydrate(agent)
                assert register.call_count == 1
                queues.append(register.call_args.args[1])
                assert agent.recreation_turns is (None if scenario == "late" else service.turns)

                if scenario == "late":
                    runtime.recreation_service = service
                elif scenario == "stale":
                    agent.recreation_turns = RecreationService().turns
                    assert agent.recreation_turns is not service.turns
                elif scenario == "recycled":
                    original = agent
                    bus.unregister_queue(original.id)
                    await queues[0].shutdown()
                    agent = CounselorAgent(runtime=runtime)
                    agent.id = original.id
                    assert agent is not original
                    assert agent.recreation_turns is None
                elif scenario == "service_absent":
                    runtime.recreation_service = None

                await rehydrate(agent)
                expected_count = 2 if scenario == "recycled" else 1
                if register.call_count == 2:
                    queues.append(register.call_args.args[1])
                assert register.call_count == expected_count
                expected = None if scenario == "service_absent" else service.turns
                assert agent.recreation_turns is expected
                assert register.call_args.args[0] == agent.id
        finally:
            for queue in queues:
                await queue.shutdown()
            bus.unregister_queue(agent.id)


class TestRecreationLifecycleWiring:
    @pytest.mark.asyncio
    async def test_production_construction_binds_registry_identity_and_existing_agent(self) -> None:
        from probos.cognitive.cognitive_agent import CognitiveAgent
        from probos.cognitive.counselor import CounselorAgent
        from probos.recreation.service import RecreationService
        from probos.types import IntentMessage

        finalize = import_module("probos.startup.finalize")
        tree = ast.parse(inspect.getsource(finalize))
        owners = [
            node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef)
            and any(isinstance(statement, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "recreation_registry"
                for target in statement.targets
            ) for statement in node.body)
        ]
        assert len(owners) == 1
        body = owners[0].body
        start = next(index for index, statement in enumerate(body) if isinstance(statement, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "recreation_registry" for target in statement.targets))
        statements = body[start:start + 4]
        assert [type(statement) for statement in statements] == [ast.Assign, ast.Assign, ast.Assign, ast.For]
        assert isinstance(statements[1].value, ast.Call)
        assert statements[1].value.func.id == "RecreationService"
        agent = CounselorAgent()
        agents = [agent]
        registry = SimpleNamespace(
            all=lambda: list(agents), get=lambda actor_id: next((item for item in agents if item.id == actor_id), None),
        )
        runtime = SimpleNamespace(
            registry=registry, ward_room=None, _records_store=None,
            emit_event=lambda kind, data: None, dispatcher=_make_dispatcher(), callsign_registry=None,
        )
        namespace = dict(runtime=runtime, RecreationService=RecreationService, CognitiveAgent=CognitiveAgent)
        exec(compile(ast.Module(body=statements, type_ignores=[]), finalize.__file__, "exec"), namespace)
        service = runtime.recreation_service
        try:
            assert agent.recreation_turns is service.turns
            game = await service.create_game("tictactoe", "Captain", "Counselor", opponent_agent_id=agent.id)
            await service.make_move(game["game_id"], "Captain", "4")
            runtime.dispatcher.dispatch.assert_awaited_once()
            event = runtime.dispatcher.dispatch.call_args.args[0]
            assert event.target.agent_id == agent.id
            assert game["opponent_turn_status"] == "queued"
            agents.clear()
            intent = IntentMessage(intent="move_required", target_agent_id=agent.id, params={
                **event.payload, "_task_event_id": event.id, "_source_type": event.source_type,
                "_source_id": event.source_id,
            })
            assert service.turns.claim_turn(intent, agent.id) is None
            assert game["opponent_turn_reason"] == "actor_unavailable"
            assert game["moves_count"] == 1
        finally:
            await service.turns.stop()

    @pytest.mark.asyncio
    async def test_forfeit_completion_reaches_production_engagement_cleanup_without_reward(self) -> None:
        from probos.events import EventType
        from probos.recreation.service import RecreationService

        finalize = import_module("probos.startup.finalize")
        tree = ast.parse(inspect.getsource(finalize))
        callbacks = [node for node in ast.walk(tree) if isinstance(node, ast.AsyncFunctionDef) and node.name == "_on_game_completed"]
        assert len(callbacks) == 1
        engagements = {}
        removed = []

        def remove_engagement(game_id):
            removed.append(game_id)
            engagements.pop(game_id, None)

        memory = SimpleNamespace(get_engagement=engagements.get, remove_engagement=remove_engagement)
        agent = SimpleNamespace(id="crew-id", agent_type="counselor", callsign="Counselor", working_memory=memory)
        runtime = SimpleNamespace(
            registry=SimpleNamespace(all=lambda: [agent]), ontology=None,
            trust_network=MagicMock(), reward_service=MagicMock(),
        )
        assert finalize.is_crew_agent(agent, runtime.ontology)
        namespace = dict(runtime=runtime, is_crew_agent=finalize.is_crew_agent, logger=logging.getLogger(__name__))
        exec(compile(ast.Module(body=callbacks, type_ignores=[]), finalize.__file__, "exec"), namespace)
        callback = namespace["_on_game_completed"]
        events = []
        service = RecreationService(emit_event_fn=lambda kind, data: events.append((kind, data)))
        game = await service.create_game("tictactoe", "Captain", "Counselor")
        engagements[game["game_id"]] = object()
        assert memory.get_engagement(game["game_id"]) is not None
        await service.make_move(game["game_id"], "Captain", "4")
        await service.forfeit_game(game["game_id"], "Captain")
        completed = [data for kind, data in events if kind == EventType.GAME_COMPLETED]
        assert len(completed) == 1
        assert completed[0]["result"] == {"status": "forfeited", "winner": "", "forfeited_by": "Captain"}
        await callback({"data": completed[0]})
        await callback({"data": completed[0]})
        assert memory.get_engagement(game["game_id"]) is None
        assert removed == [game["game_id"]]
        assert runtime.trust_network.mock_calls == []
        assert runtime.reward_service.mock_calls == []
        assert service.turns.snapshot(game)["board"][4] == "X"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("scenario", ["owned", "absent", "cancelled"])
    async def test_shutdown_stops_same_support_before_queue_drain(self, scenario: str) -> None:
        from probos.recreation.service import RecreationService
        from probos.startup.shutdown import shutdown

        tree = ast.parse(inspect.getsource(shutdown))
        body = tree.body[0].body
        starts = [index for index, statement in enumerate(body) if isinstance(statement, ast.ImportFrom)
                  and statement.module == "probos.recreation.turns"]
        assert len(starts) == 1
        statements = body[starts[0]:starts[0] + 4]
        assert [type(statement) for statement in statements] == [ast.ImportFrom, ast.Assign, ast.If, ast.If]
        assert any(isinstance(node, ast.Attribute) and node.attr == "shutdown" for node in ast.walk(statements[-1]))
        wrapper = ast.parse("async def run_slice():\n    pass\n").body[0]
        wrapper.body = statements
        module = ast.fix_missing_locations(ast.Module(body=[wrapper], type_ignores=[]))
        service = RecreationService()
        order = []
        original_stop = service.turns.stop

        async def stop():
            order.append("stop")
            await original_stop()
            if scenario == "cancelled":
                raise asyncio.CancelledError

        async def drain():
            order.append("drain")
            if scenario != "absent":
                assert service.turns.stopped
                with pytest.raises(ValueError, match="stopped"):
                    await service.create_game("tictactoe", "Captain", "Counselor")

        runtime = SimpleNamespace(
            recreation_service=None if scenario == "absent" else service,
            intent_bus=SimpleNamespace(_agent_queues={
                "crew-id": SimpleNamespace(request_shutdown=lambda: None, shutdown=drain),
            }),
        )
        namespace = dict(runtime=runtime, logger=logging.getLogger(__name__), asyncio=asyncio)
        exec(compile(module, shutdown.__code__.co_filename, "exec"), namespace)
        try:
            with patch.object(service.turns, "stop", side_effect=stop) as observed:
                if scenario == "cancelled":
                    with pytest.raises(asyncio.CancelledError):
                        await namespace["run_slice"]()
                    assert order == ["stop"]
                else:
                    await namespace["run_slice"]()
                    assert order == (["drain"] if scenario == "absent" else ["stop", "drain"])
                assert observed.await_count == (0 if scenario == "absent" else 1)
        finally:
            await original_stop()


class TestDelegationTags:
    """Delegation tag parsing in _extract_and_execute_actions()."""

    def _make_runtime(self, dispatcher=None, callsign_registry=None, trust_score=0.8):
        """Mock runtime with dispatcher, callsign_registry, and trust_network."""
        rt = MagicMock()
        rt.dispatcher = dispatcher
        rt.callsign_registry = callsign_registry
        rt.ward_room = MagicMock()
        rt.trust_network = MagicMock()
        rt.trust_network.get_score = MagicMock(return_value=trust_score)
        rt.ward_room.create_post = AsyncMock()
        rt.ward_room.get_channel_by_name = AsyncMock(return_value=None)
        rt.ward_room.get_or_create_dm_channel = AsyncMock()
        rt.ward_room.create_thread = AsyncMock()
        rt.recreation_service = None
        # Mock ward_room_router methods used by _extract_and_execute_actions
        rt.ward_room_router = MagicMock()
        rt.ward_room_router.extract_endorsements = MagicMock(
            side_effect=lambda text: (text, [])
        )
        return rt

    def _make_agent(self, agent_id="agent-sender", callsign="Sender"):
        agent = MagicMock()
        agent.id = agent_id
        agent.callsign = callsign
        agent.agent_type = "test_agent"
        return agent

    async def _run_extract(self, text, rt, agent):
        """Run _extract_and_execute_actions on text."""
        from probos.proactive import ProactiveCognitiveLoop
        loop = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
        loop._runtime = rt
        loop._config = MagicMock()
        loop._config.max_dm_per_cycle = 3
        cleaned, actions = await loop._extract_and_execute_actions(agent, text)
        return cleaned, actions

    @pytest.mark.asyncio
    async def test_assign_tag_parsed_and_dispatched(self):
        """[ASSIGN @Atlas] text [/ASSIGN] → task_assigned TaskEvent to Atlas."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Atlas": "agent-atlas"})
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.8)
        agent = self._make_agent()

        text = "Some analysis. [ASSIGN @Atlas] investigate anomaly [/ASSIGN] Done."
        cleaned, actions = await self._run_extract(text, rt, agent)

        disp.dispatch.assert_called()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        assert event.event_type == "task_assigned"
        assert event.target.agent_id == "agent-atlas"
        assert event.priority == Priority.NORMAL
        assert event.payload["task_description"] == "investigate anomaly"
        assert any(a["type"] == "assign" for a in actions)

    @pytest.mark.asyncio
    async def test_handoff_tag_parsed_and_dispatched(self):
        """[HANDOFF @Reed] context [/HANDOFF] → task_handoff with CRITICAL priority."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Reed": "agent-reed"})
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.3)
        agent = self._make_agent()

        text = "I'm stuck. [HANDOFF @Reed] taking over analysis [/HANDOFF]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        disp.dispatch.assert_called()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        assert event.event_type == "task_handoff"
        assert event.target.agent_id == "agent-reed"
        assert event.priority == Priority.CRITICAL
        assert event.payload["handoff_context"] == "taking over analysis"
        assert any(a["type"] == "handoff" for a in actions)

    @pytest.mark.asyncio
    async def test_assign_rank_gated(self):
        """Agents below Lieutenant rank: [ASSIGN] tag ignored."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Atlas": "agent-atlas"})
        # trust_score 0.3 → Ensign rank (below Lieutenant)
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.3)
        agent = self._make_agent()

        text = "[ASSIGN @Atlas] do this [/ASSIGN]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        # ASSIGN dispatch should not have happened (rank too low)
        assign_calls = [
            c for c in disp.dispatch.call_args_list
            if c[0][0].event_type == "task_assigned"
        ]
        assert len(assign_calls) == 0

    @pytest.mark.asyncio
    async def test_handoff_no_rank_gate(self):
        """Any rank can use [HANDOFF] — escalation always allowed."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Reed": "agent-reed"})
        # Very low trust → Ensign
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.3)
        agent = self._make_agent()

        text = "[HANDOFF @Reed] need help [/HANDOFF]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        handoff_calls = [
            c for c in disp.dispatch.call_args_list
            if c[0][0].event_type == "task_handoff"
        ]
        assert len(handoff_calls) == 1

    @pytest.mark.asyncio
    async def test_assign_self_skipped(self):
        """Agent assigning to itself is a no-op."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Sender": "agent-sender"})
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.8)
        agent = self._make_agent(agent_id="agent-sender", callsign="Sender")

        text = "[ASSIGN @Sender] do my own thing [/ASSIGN]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        assign_calls = [
            c for c in disp.dispatch.call_args_list
            if c[0][0].event_type == "task_assigned"
        ]
        assert len(assign_calls) == 0

    @pytest.mark.asyncio
    async def test_handoff_self_skipped(self):
        """Agent handing off to itself is a no-op."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Sender": "agent-sender"})
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.8)
        agent = self._make_agent(agent_id="agent-sender", callsign="Sender")

        text = "[HANDOFF @Sender] context [/HANDOFF]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        handoff_calls = [
            c for c in disp.dispatch.call_args_list
            if c[0][0].event_type == "task_handoff"
        ]
        assert len(handoff_calls) == 0

    @pytest.mark.asyncio
    async def test_assign_unknown_callsign_skipped(self):
        """Unresolvable callsign: no crash, no dispatch."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({})  # Nothing resolves
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.8)
        agent = self._make_agent()

        text = "[ASSIGN @Nobody] do thing [/ASSIGN]"
        cleaned, actions = await self._run_extract(text, rt, agent)

        disp.dispatch.assert_not_called()

    @pytest.mark.asyncio
    async def test_assign_tag_stripped_from_output(self):
        """Tag text removed from agent's post body after extraction."""
        disp = _make_dispatcher()
        cr = _make_callsign_registry({"Atlas": "agent-atlas"})
        rt = self._make_runtime(dispatcher=disp, callsign_registry=cr, trust_score=0.8)
        agent = self._make_agent()

        text = "Analysis complete. [ASSIGN @Atlas] investigate [/ASSIGN] Signing off."
        cleaned, _ = await self._run_extract(text, rt, agent)

        assert "[ASSIGN" not in cleaned
        assert "[/ASSIGN]" not in cleaned
        assert "investigate" not in cleaned
        assert "Analysis complete." in cleaned
        assert "Signing off." in cleaned


# ───────────────────────────────────────────────────────────────────────────
# 3) WorkItemStore — work_item_assigned
# ───────────────────────────────────────────────────────────────────────────

class TestWorkItemAssignment:
    """WorkItemStore sends the assigned agent a TaskEvent (BF-1077: a push nothing else runs is work_item_dispatched)."""

    @pytest.fixture
    async def store(self, tmp_path):
        from probos.workforce import WorkItemStore
        db_path = str(tmp_path / "work.db")
        s = WorkItemStore(db_path=db_path, emit_event=MagicMock())
        await s.start()
        yield s
        await s.stop()

    def _register(self, store, resource_id, name="Agent", capabilities=None):
        from probos.workforce import BookableResource
        res = BookableResource(resource_id=resource_id, callsign=name)
        store.register_resource(res)

    @pytest.mark.asyncio
    async def test_work_item_assigned_emits_taskevent(self, store):
        """assign_work_item() emits TaskEvent to assigned agent."""
        disp = _make_dispatcher()
        store.attach_dispatcher(disp)

        # Create work item and bookable resource
        item = await store.create_work_item(title="Fix bug", work_type="task")
        self._register(store, "agent-eng")

        await store.assign_work_item(item.id, "agent-eng", source="captain")

        disp.dispatch.assert_called_once()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        # BF-1077 (#2143 B1): an open task with no router bound is the push's own to run, so it goes as the intent
        # AD-839's handler acts on; a legacy claim keeps work_item_assigned (test_work_item_legacy_claim_emits_taskevent).
        assert event.event_type == "work_item_dispatched"
        assert event.target.agent_id == "agent-eng"
        assert event.priority == Priority.NORMAL

    @pytest.mark.asyncio
    async def test_work_item_assigned_payload(self, store):
        """Payload includes work_item_id, title, description, work_type, status, assigned_by."""
        disp = _make_dispatcher()
        store.attach_dispatcher(disp)

        item = await store.create_work_item(
            title="Investigate anomaly",
            description="Sensor readings are off",
            work_type="incident",
        )
        self._register(store, "agent-sci")
        await store.assign_work_item(item.id, "agent-sci", source="bridge")

        event: TaskEvent = disp.dispatch.call_args[0][0]
        payload = event.payload
        assert payload["work_item_id"] == item.id
        assert payload["title"] == "Investigate anomaly"
        assert payload["description"] == "Sensor readings are off"
        assert payload["work_type"] == "incident"
        assert payload["status"] == "scheduled"
        assert payload["assigned_by"] == "bridge"

    @pytest.mark.asyncio
    async def test_work_item_assigned_no_dispatcher(self, store):
        """Graceful degradation when dispatcher is None."""
        # Don't attach dispatcher
        item = await store.create_work_item(title="Task", work_type="task")
        self._register(store, "agent-eng")
        # Should not raise
        await store.assign_work_item(item.id, "agent-eng")

    @pytest.mark.asyncio
    async def test_work_item_legacy_claim_emits_taskevent(self, store):
        """Legacy Captain pull keeps its assignment notification."""
        disp = _make_dispatcher()
        store.attach_dispatcher(disp)

        item = await store.create_work_item(title="Task", work_type="task")
        self._register(store, "agent-eng")
        # The old reversed arguments selected no resource, so assert_not_called
        # pinned a failed claim rather than governed self-claim suppression.
        result = await store.claim_work_item("agent-eng", "task")

        assert result is not None and result[0].id == item.id
        assert result[1].resource_id == "agent-eng"
        disp.dispatch.assert_called_once()
        event: TaskEvent = disp.dispatch.call_args[0][0]
        assert event.event_type == "work_item_assigned"
        assert event.target.agent_id == "agent-eng"


# ───────────────────────────────────────────────────────────────────────────
# 4) Ward Room @mention -- no TaskEvent (BF-1055)
# ───────────────────────────────────────────────────────────────────────────

class TestWardRoomMention:
    """BF-1055 (#2116 F1, D1 of prompts/bf-1055-mention-task-event.md): the Ward Room sends no ``mention``
    TaskEvent. AD-654d's emitter was dropped by the repository's default catalog (no ``_handled_intents`` and no
    repository skill lists ``mention``; the contract's section 1 states the scope), and the router's ``ward_room_notification`` is an @mention's delivery. These cases held the emission; each now
    holds that nothing is built, with the emitted ``mentions`` as premise."""

    @pytest.fixture
    async def ward_room(self, tmp_path):
        from probos.ward_room.service import WardRoomService
        emit = MagicMock()
        svc = WardRoomService(db_path=str(tmp_path / "wardroom.db"), emit_event=emit)
        await svc.start()
        yield SimpleNamespace(svc=svc, emit=emit)
        await svc.stop()

    @staticmethod
    def _mentions(emit: MagicMock, event_type: str) -> list[list[str]]:
        return [
            c.args[1]["mentions"] for c in emit.call_args_list
            if getattr(c.args[0], "value", c.args[0]) == event_type
        ]

    @pytest.mark.asyncio
    async def test_a_post_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_emits_taskevent (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
        ch = await ward_room.svc.create_channel("test", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Test Thread", "Initial body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Reed check this out", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_post_created") == [["Reed"]]  # premise
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_post_naming_two_agents_builds_no_taskevent(self, ward_room):
        """Was test_mention_multiple_agents (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed", "Atlas": "agent-atlas"}))
        ch = await ward_room.svc.create_channel("test2", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Multi Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Reed and @Atlas", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_post_created") == [["Reed", "Atlas"]]  # premise
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_self_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_self_excluded (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Author": "agent-author"}))
        ch = await ward_room.svc.create_channel("test3", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Self Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "I'm @Author talking to myself", author_callsign="Author")
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_an_unknown_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_unknown_callsign_skipped (AD-654d): no crash, nothing built."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({}))
        ch = await ward_room.svc.create_channel("test4", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "Unknown Thread", "body", author_callsign="Author")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_post(thread.id, "agent-author", "Hey @Nobody are you there?", author_callsign="Author")
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_a_thread_mention_builds_no_taskevent(self, ward_room):
        """Was test_mention_thread_creation (AD-654d)."""
        ward_room.svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
        ch = await ward_room.svc.create_channel("test5", "department", "system")
        with patch("probos.activation.task_event_for_agent", wraps=task_event_for_agent) as built:
            await ward_room.svc.create_thread(ch.id, "agent-author", "Attention @Reed", "Please review this @Reed", author_callsign="Author")
        assert self._mentions(ward_room.emit, "ward_room_thread_created") == [["Reed"]]  # premise: the body names Reed
        assert built.call_count == 0

    @pytest.mark.asyncio
    async def test_mention_no_registry(self, ward_room):
        """Was test_mention_no_dispatcher (AD-654d): with nothing bound, a mention still stores the thread."""
        ch = await ward_room.svc.create_channel("test6", "department", "system")
        thread = await ward_room.svc.create_thread(ch.id, "agent-author", "No Dispatch", "@Reed ignored", author_callsign="Author")
        assert thread.title == "No Dispatch"


# ───────────────────────────────────────────────────────────────────────────
# 6) BF-810 — a dispatch that reached nobody is reported, not swallowed
# ───────────────────────────────────────────────────────────────────────────


def _rejecting_dispatcher():
    d = MagicMock()
    d.dispatch = AsyncMock(
        return_value=_make_dispatch_result(accepted=0, rejected=1)
    )
    return d


class TestUnrecordedDelegationWhenNobodyAccepts:
    """BF-810: [ASSIGN] and [HANDOFF] recorded an action unconditionally, so a
    dispatch nobody took was reported to the Captain as delegated work.

    Behavioural, not structural. An earlier version of this asserted the AST
    shape only, and review showed `if True or _res.accepted` satisfied it while
    restoring the defect.
    """

    def _harness(self, disp, callsign: str, agent_id: str):
        holder = TestDelegationTags()
        cr = _make_callsign_registry({callsign: agent_id})
        rt = holder._make_runtime(
            dispatcher=disp, callsign_registry=cr, trust_score=0.8
        )
        return holder, rt, holder._make_agent()

    async def test_a_rejected_assign_is_not_recorded_as_an_action(self):
        disp = _rejecting_dispatcher()
        holder, rt, agent = self._harness(disp, "Atlas", "agent-atlas")

        _cleaned, actions = await holder._run_extract(
            "[ASSIGN @Atlas] investigate anomaly [/ASSIGN]", rt, agent
        )

        disp.dispatch.assert_called()
        assert not [a for a in actions if a["type"] == "assign"], (
            "an assignment nobody accepted was recorded as executed"
        )

    async def test_an_accepted_assign_is_still_recorded(self):
        disp = _make_dispatcher()
        holder, rt, agent = self._harness(disp, "Atlas", "agent-atlas")

        _cleaned, actions = await holder._run_extract(
            "[ASSIGN @Atlas] investigate anomaly [/ASSIGN]", rt, agent
        )

        assert [a for a in actions if a["type"] == "assign"]

    async def test_a_rejected_handoff_is_not_recorded_as_an_action(self):
        disp = _rejecting_dispatcher()
        holder = TestDelegationTags()
        cr = _make_callsign_registry({"Reed": "agent-reed"})
        rt = holder._make_runtime(
            dispatcher=disp, callsign_registry=cr, trust_score=0.3
        )
        agent = holder._make_agent()

        _cleaned, actions = await holder._run_extract(
            "[HANDOFF @Reed] taking over analysis [/HANDOFF]", rt, agent
        )

        disp.dispatch.assert_called()
        assert not [a for a in actions if a["type"] == "handoff"], (
            "a handoff nobody accepted was recorded as executed"
        )

    async def test_an_accepted_handoff_is_still_recorded(self):
        disp = _make_dispatcher()
        holder = TestDelegationTags()
        cr = _make_callsign_registry({"Reed": "agent-reed"})
        rt = holder._make_runtime(
            dispatcher=disp, callsign_registry=cr, trust_score=0.3
        )
        agent = holder._make_agent()

        _cleaned, actions = await holder._run_extract(
            "[HANDOFF @Reed] taking over analysis [/HANDOFF]", rt, agent
        )

        assert [a for a in actions if a["type"] == "handoff"]


class TestUnacceptedNotificationsAreReported:

    async def test_recreation_reports_an_unheard_move_prompt(self, caplog):
        from probos.recreation.service import RecreationService

        disp = _rejecting_dispatcher()
        cr = _make_callsign_registry({"Wesley": "agent-wes"})
        svc = RecreationService(
            ward_room=MagicMock(), records_store=None,
            emit_event_fn=MagicMock(), dispatcher=disp, callsign_registry=cr,
        )
        game_info = await svc.create_game("tictactoe", "Atlas", "Wesley")

        with caplog.at_level(logging.WARNING):
            await svc.make_move(game_info["game_id"], "Atlas", "0")

        assert any(
            "move_required" in r.message and "reached no agent" in r.message
            for r in caplog.records
        ), f"no warning for an unheard move prompt; got {[r.message for r in caplog.records]}"

    async def test_workforce_reports_an_unheard_assignment(self, tmp_path, caplog):
        from probos.workforce import BookableResource, WorkItemStore

        store = WorkItemStore(db_path=str(tmp_path / "w.db"), emit_event=MagicMock())
        await store.start()
        try:
            store.attach_dispatcher(_rejecting_dispatcher())
            item = await store.create_work_item(title="Fix bug", work_type="task")
            store.register_resource(
                BookableResource(resource_id="agent-eng", callsign="Eng")
            )

            with caplog.at_level(logging.WARNING):
                await store.assign_work_item(item.id, "agent-eng", source="captain")

            # BF-1077 (#2143 B1): the warning names the intent the push sent.
            assert any(
                "work_item_dispatched" in r.message and "reached no agent" in r.message
                for r in caplog.records
            ), "no warning for an unheard assignment notification"
        finally:
            await store.stop()

    async def test_ward_room_post_sends_no_mention_to_go_unheard(self, tmp_path, caplog):
        """BF-1055 (D1): BF-810's warning reported a mention TaskEvent nobody accepted. No such event is sent
        now, so a post that names an agent builds nothing and warns about nothing."""
        from probos.ward_room.service import WardRoomService

        svc = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=MagicMock())
        await svc.start()
        try:
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
            ch = await svc.create_channel("test", "department", "system")
            thread = await svc.create_thread(ch.id, "agent-author", "T", "body", author_callsign="Author")
            with caplog.at_level(logging.WARNING), patch(
                "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
            ) as built:
                await svc.create_post(thread.id, "agent-author", "Hey @Reed look", author_callsign="Author")
            assert built.call_count == 0
            assert not [r for r in caplog.records if "reached no agent" in r.getMessage()]
        finally:
            await svc.stop()

    async def test_ward_room_thread_sends_no_mention_to_go_unheard(self, tmp_path, caplog):
        """BF-1055 (D1): as the post case, for a thread that names an agent."""
        from probos.ward_room.service import WardRoomService

        svc = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=MagicMock())
        await svc.start()
        try:
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))
            ch = await svc.create_channel("test", "department", "system")
            with caplog.at_level(logging.WARNING), patch(
                "probos.activation.task_event_for_agent", wraps=task_event_for_agent,
            ) as built:
                await svc.create_thread(ch.id, "agent-author", "T", "Hey @Reed look", author_callsign="Author")
            assert built.call_count == 0
            assert not [r for r in caplog.records if "reached no agent" in r.getMessage()]
        finally:
            await svc.stop()

    async def test_an_accepted_notification_warns_about_nothing(self, tmp_path, caplog):
        """The happy path must stay silent, or the warning is just noise."""
        from probos.ward_room.service import WardRoomService

        svc = WardRoomService(db_path=str(tmp_path / "wr.db"), emit_event=MagicMock())
        await svc.start()
        try:
            svc.attach_callsign_registry(_make_callsign_registry({"Reed": "agent-reed"}))  # BF-1055 D2
            ch = await svc.create_channel("test", "department", "system")
            thread = await svc.create_thread(
                ch.id, "agent-author", "T", "body", author_callsign="Author",
            )

            with caplog.at_level(logging.WARNING):
                await svc.create_post(
                    thread.id, "agent-author", "Hey @Reed look",
                    author_callsign="Author",
                )

            assert not [
                r for r in caplog.records if "reached no agent" in r.message
            ]
        finally:
            await svc.stop()


# ───────────────────────────────────────────────────────────────────────────
# 5) End-to-End Delivery
# ───────────────────────────────────────────────────────────────────────────

class TestEndToEndDelivery:
    """TaskEvent dispatched through real Dispatcher reaches cognitive queue."""

    @pytest.mark.asyncio
    async def test_move_required_reaches_cognitive_queue(self):
        """Dispatcher routes move_required to agent's cognitive queue."""
        from probos.cognitive.queue import AgentCognitiveQueue

        # Build a real queue
        received = []

        async def _handler(intent):
            received.append(intent)

        queue = AgentCognitiveQueue(
            agent_id="agent-wes",
            handler=_handler,
            emit_event=MagicMock(),
        )
        await queue.start()

        try:
            # Build a real Dispatcher
            reg = MagicMock()
            agent_mock = MagicMock()
            agent_mock.id = "agent-wes"
            reg.get = MagicMock(return_value=agent_mock)

            dispatcher = Dispatcher(
                registry=reg,
                ontology=MagicMock(),
                get_queue=lambda aid: queue if aid == "agent-wes" else None,
                emit_event=MagicMock(),
            )

            event = task_event_for_agent(
                agent_id="agent-wes",
                source_type="recreation",
                source_id="game-123",
                event_type="move_required",
                priority=Priority.NORMAL,
                payload={"game_id": "game-123", "board": "..."},
            )
            result = await dispatcher.dispatch(event)

            assert result.accepted == 1
            assert result.rejected == 0

            # Give the queue a moment to process
            await asyncio.sleep(0.1)

            # The intent should have been delivered
            assert len(received) == 1
            assert received[0].intent == "move_required"
            assert received[0].params.get("game_id") == "game-123"
        finally:
            await queue.shutdown()

    @pytest.mark.asyncio
    async def test_assign_reaches_cognitive_queue(self):
        """Dispatcher routes task_assigned to target agent's queue."""
        from probos.cognitive.queue import AgentCognitiveQueue

        received = []

        async def _handler(intent):
            received.append(intent)

        queue = AgentCognitiveQueue(
            agent_id="agent-atlas",
            handler=_handler,
            emit_event=MagicMock(),
        )
        await queue.start()

        try:
            reg = MagicMock()
            agent_mock = MagicMock()
            agent_mock.id = "agent-atlas"
            reg.get = MagicMock(return_value=agent_mock)

            dispatcher = Dispatcher(
                registry=reg,
                ontology=MagicMock(),
                get_queue=lambda aid: queue if aid == "agent-atlas" else None,
                emit_event=MagicMock(),
            )

            event = task_event_for_agent(
                agent_id="agent-atlas",
                source_type="agent",
                source_id="agent-sender",
                event_type="task_assigned",
                priority=Priority.NORMAL,
                payload={
                    "from_agent_id": "agent-sender",
                    "from_callsign": "Sender",
                    "task_description": "investigate anomaly",
                },
            )
            result = await dispatcher.dispatch(event)

            assert result.accepted == 1
            await asyncio.sleep(0.1)

            assert len(received) == 1
            assert received[0].intent == "task_assigned"
            assert received[0].params.get("task_description") == "investigate anomaly"
        finally:
            await queue.shutdown()
