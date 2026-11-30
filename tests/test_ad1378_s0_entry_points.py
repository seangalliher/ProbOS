"""AD-1378 S0 (M5): each entry point sets the Captain-conversation marker, and only those do.

The recipient is a subscriber on a real ``IntentBus(SignalManager())`` that records the marker
*at delivery*, so every case crosses the real bus. ``captain_conversation``, ``intent_bus.send``
and the routes are never patched. Marked: the main chat's ``_send_one``, the inline-callsign
send, the thread fan-out's round 0 with no opener (``group_chat_fanout``), the AD-1230 replay of a turn the route noted as a Captain utterance
and the CLI shell. Unmarked: an AD-935 cascade round, the AD-970 kickoff and the camera
observer. Every case asserts its own premise (what was delivered, to whom, how often), so
a case cannot pass because nothing ran.
"""

from __future__ import annotations

import asyncio
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from rich.console import Console

from probos.api import create_app
from probos.config import AuthConfig, CognitiveConfig, GroupChatConfig, SystemConfig
from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
from probos.execution.turn_provenance import CAPTAIN_CONVERSATION_AGENT, CAPTAIN_UTTERANCE_PARAM
from probos.experience.commands.session import SessionManager
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.perception.observer import ProactiveVisionObserver
from probos.routers.thread_fanout import group_chat_fanout
from probos.startup.finalize import _wire_deferred_turns
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult

EZRI = "agent-ezri"
BONES = "agent-bones"
SCOUT = "agent-scout"
CALLSIGNS = {"Ezri": EZRI, "Bones": BONES}


class Seen(NamedTuple):
    agent_id: str
    marker: str | None
    dispatched: bool
    text: str


class Recorder:
    """Subscribes recipients on a real bus and records what each one sees on delivery."""

    def __init__(self) -> None:
        self.bus = IntentBus(SignalManager())
        self.seen: list[Seen] = []

    def subscribe(self, agent_id: str, reply: str | None = None) -> None:
        async def receive(intent: IntentMessage) -> IntentResult:
            self.seen.append(Seen(
                agent_id,
                CAPTAIN_CONVERSATION_AGENT.get(),
                DISPATCHED_WORK_ITEM_RUN.get(),
                str(intent.params.get("text", "")),
            ))
            return IntentResult(
                intent_id=intent.id, agent_id=agent_id, success=True,
                result=reply if reply is not None else f"reply::{agent_id}",
            )

        self.bus.subscribe(agent_id, receive, intent_names=["direct_message"])

    def pairs(self) -> list[tuple[str, str | None]]:
        return [(s.agent_id, s.marker) for s in self.seen]


def _chat_client(rec: Recorder, tmp_path: Path) -> TestClient:
    """The real app and routes over a runtime whose bus is the real recording bus."""
    runtime = MagicMock()
    runtime.intent_bus = rec.bus
    runtime.config = SystemConfig(cognitive=CognitiveConfig(), auth=AuthConfig())
    runtime.data_dir = str(tmp_path)
    runtime._data_dir = str(tmp_path)
    runtime.ontology = None
    runtime.episodic_memory = None
    runtime.chat_thread_store = ChatThreadStore(tmp_path / "threads.db")

    def resolve(callsign: str) -> dict[str, Any] | None:
        agent_id = CALLSIGNS.get(callsign.lstrip("@").capitalize())
        if agent_id is None:
            return None
        return {
            "callsign": callsign.lstrip("@").capitalize(), "agent_id": agent_id,
            "agent_type": "counselor", "department": "medical",
        }

    runtime.callsign_registry.resolve.side_effect = resolve
    return TestClient(create_app(runtime), raise_server_exceptions=False)


def test_the_main_chat_marks_each_addressed_agent_with_its_own_id(tmp_path: Path) -> None:
    rec = Recorder()
    rec.subscribe(EZRI)
    rec.subscribe(BONES)

    response = _chat_client(rec, tmp_path).post("/api/chat", json={"message": "@Ezri @Bones status?"})

    assert response.status_code == 200, response.text
    replies = response.json()["per_agent_replies"]
    assert sorted(r["agent_id"] for r in replies) == [BONES, EZRI]
    assert all(r["status"] == "" for r in replies)
    assert sorted(rec.pairs()) == [(BONES, BONES), (EZRI, EZRI)]
    assert all(s.dispatched is False for s in rec.seen)


def test_the_inline_callsign_path_marks_the_addressed_agent(tmp_path: Path) -> None:
    rec = Recorder()
    rec.subscribe(EZRI)
    rec.subscribe(BONES)

    response = _chat_client(rec, tmp_path).post("/api/chat", json={"message": "@Ezri status?"})

    assert response.status_code == 200, response.text
    assert response.json()["response"] == f"Ezri: reply::{EZRI}"
    assert rec.pairs() == [(EZRI, EZRI)]
    assert rec.seen[0].text == "status?"


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return {"scout": "Scout", "diagnostician": "Bones", "counselor": "Ops"}.get(agent_type, "")


class _Registry:
    def __init__(self, agents: dict[str, str]) -> None:
        self._agents = {aid: SimpleNamespace(agent_type=at) for aid, at in agents.items()}

    def get(self, agent_id: str) -> Any:
        return self._agents.get(agent_id)


def _clock() -> Any:
    n = {"t": 0}

    def tick() -> float:
        n["t"] += 1
        return float(n["t"])

    return tick


def _room(
    tmp_path: Path, rec: Recorder, agents: dict[str, str], gc: GroupChatConfig,
) -> tuple[ChatThreadStore, SimpleNamespace]:
    store = ChatThreadStore(tmp_path / "threads.db", clock=_clock())
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=rec.bus, registry=_Registry(agents),
        ontology=None, callsign_registry=_Callsigns(), project_store=None, ward_room=None,
        config=SimpleNamespace(group_chat=gc, attachments=None),
    )
    for aid in agents:
        rec.subscribe(aid)
    return store, runtime


async def test_round_zero_of_a_captain_turn_is_marked_and_a_cascade_round_is_not(tmp_path: Path) -> None:
    rec = Recorder()
    agents = {SCOUT: "scout", BONES: "diagnostician", EZRI: "counselor"}
    store, runtime = _room(tmp_path, rec, agents, GroupChatConfig(
        agent_reactivity_enabled=True, max_agent_rounds=1, max_speakers_per_turn=2,
    ))
    thread = store.create_thread(title="room", participants=list(agents))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body="thoughts team?")

    replies = await group_chat_fanout(runtime, thread.id, captain_body="thoughts team?", captain_msg=captain)

    assert len(replies) == 3 and len(rec.seen) == 3, rec.seen
    round0, cascade = rec.seen[:2], rec.seen[2]
    assert len({s.agent_id for s in round0}) == 2 and cascade.agent_id not in {s.agent_id for s in round0}
    assert all(s.marker == s.agent_id for s in round0)
    assert cascade.marker is None


async def test_the_kickoff_with_an_opener_is_unmarked(tmp_path: Path) -> None:
    rec = Recorder()
    agents = {SCOUT: "scout", BONES: "diagnostician"}
    store, runtime = _room(
        tmp_path, rec, agents, GroupChatConfig(agent_reactivity_enabled=False, max_speakers_per_turn=0),
    )
    thread = store.create_thread(title="room", participants=list(agents))
    opening = store.append_message(thread.id, author_id=SCOUT, role="agent", body="Bones, status?")

    await group_chat_fanout(
        runtime, thread.id, captain_body="Bones, status?", captain_msg=opening, opener_id=SCOUT,
    )

    assert rec.pairs() == [(BONES, None)]


async def test_a_captain_turn_marks_every_round_zero_recipient_with_its_own_id(tmp_path: Path) -> None:
    rec = Recorder()
    agents = {SCOUT: "scout", BONES: "diagnostician"}
    store, runtime = _room(
        tmp_path, rec, agents, GroupChatConfig(agent_reactivity_enabled=False, max_speakers_per_turn=0),
    )
    thread = store.create_thread(title="room", participants=list(agents))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body="status?")

    await group_chat_fanout(runtime, thread.id, captain_body="status?", captain_msg=captain)

    assert sorted(rec.pairs()) == [(BONES, BONES), (SCOUT, SCOUT)]


@pytest.mark.parametrize(
    ("note", "marked"),
    [
        ({CAPTAIN_UTTERANCE_PARAM: True}, True),
        ({}, False),  # a held turn that carries no note is never marked
        ({CAPTAIN_UTTERANCE_PARAM: False}, False),
        ({CAPTAIN_UTTERANCE_PARAM: 1}, False),  # truthy, and not the bool True
        ({CAPTAIN_UTTERANCE_PARAM: "yes"}, False),
    ],
    ids=["true", "absent", "false", "one", "string"],
)
async def test_the_replay_of_a_held_turn_is_marked_only_when_the_route_noted_a_captain_utterance(
    tmp_path: Path, note: dict[str, Any], marked: bool
) -> None:
    rec = Recorder()
    rec.subscribe(EZRI)
    rec.subscribe(BONES)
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
        params = {"text": "Are you ready?", "from": "captain", "author_id": "captain", "session": False, **note}
        assert queue.offer(thread_id=thread.id, agent_id=EZRI, params=params) is True

        assert await asyncio.wait_for(queue.drain_once(), timeout=30) == 1
    finally:
        await queue.stop()

    assert rec.pairs() == [(EZRI, EZRI if marked else None)]
    assert rec.seen[0].text == "Are you ready?"
    agent_rows = [m.body for m in store.list_messages(thread.id, limit=10) if m.role == "agent"]
    assert len(agent_rows) == 1 and agent_rows[0].endswith(f"reply::{EZRI}")


async def test_the_cli_shell_marks_the_session_agent_on_every_message() -> None:
    rec = Recorder()
    rec.subscribe(EZRI)
    rec.subscribe(BONES)
    runtime = SimpleNamespace(
        intent_bus=rec.bus, episodic_memory=None, registry=SimpleNamespace(get=lambda _id: None),
        callsign_registry=SimpleNamespace(resolve=lambda _cs: {
            "callsign": "Ezri", "agent_id": EZRI, "agent_type": "counselor", "department": "medical",
        }),
    )
    console = Console(file=StringIO(), width=120)
    shell = SessionManager()

    await shell.handle_at_parsed("ezri", "hello", runtime, console)
    await shell.handle_message("and again", runtime, console)

    assert [(s.agent_id, s.marker, s.text) for s in rec.seen] == [
        (EZRI, EZRI, "hello"), (EZRI, EZRI, "and again"),
    ]
    assert f"reply::{EZRI}" in console.file.getvalue()


async def test_the_camera_observers_synthetic_turn_is_unmarked() -> None:
    rec = Recorder()
    rec.subscribe(EZRI)
    observer = object.__new__(ProactiveVisionObserver)
    observer._runtime = SimpleNamespace(intent_bus=rec.bus, perception_mode_controller=None)

    delivered = await observer._dispatch_proactive_dm(
        agent_id=EZRI, session_id="s-1", reason="novelty", observation=SimpleNamespace(novelty_score=0.9),
    )

    assert delivered is not False
    assert rec.pairs() == [(EZRI, None)]
    assert rec.seen[0].text.startswith("[SYSTEM-INITIATED")
