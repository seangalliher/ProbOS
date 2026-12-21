"""BF-1093 (#2209): a Captain question in a converged group chat is answered.

Round 0 of a Captain turn reads the window before the Captain's message. When the last agent messages there agreed,
the AD-915 gate let only the members the turn mentions speak, so a turn that mentioned no member got no reply. Such a
turn is now facilitated as a room that has not converged; a turn that mentions a member, and every discussion cascade
round, stay convergence-gated (a broadcast cascade round is not: BF-1096, #2214). The real group_chat_fanout runs
over a real ChatThreadStore and IntentBus; no LLM is called.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.config import CommunicationsConfig, GroupChatConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult

_AGENTS = {"scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer"}
_CALLSIGNS = {"scout": "Scout", "diagnostician": "Bones", "architect": "Arch", "operations_officer": "Ops"}
# The same words from four members: mean pairwise Jaccard 1.0, at or above the default 0.6, with at least four
# messages from at least two members, so the gate reads the history as converged.
_AGREED = "status nominal all systems green"


class _Agent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type


class _Registry:
    def __init__(self, agents: dict[str, _Agent]) -> None:
        self._agents = agents

    def get(self, agent_id: str) -> _Agent | None:
        return self._agents.get(agent_id)


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return _CALLSIGNS.get(agent_type, "")

    def all_callsigns(self) -> dict[str, str]:
        return dict(_CALLSIGNS)


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _clock() -> float:
        n["t"] += 1
        return float(n["t"])

    return _clock


def _env(root: Path, gc: GroupChatConfig) -> tuple[ChatThreadStore, SimpleNamespace, list[str]]:
    """Four crew agents; each answers every direct_message with _AGREED. Returns the store, the runtime and the
    agent ids dispatched, in call order."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus,
        registry=_Registry({agent_id: _Agent(agent_type) for agent_id, agent_type in _AGENTS.items()}),
        ontology=None, callsign_registry=_Callsigns(), project_store=None, trust_network=TrustNetwork(),
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=None, independent_convergence=None,
    )
    calls: list[str] = []

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            calls.append(agent_id)
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=_AGREED)

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, _handler(agent_id), intent_names=["direct_message"])
    return store, runtime, calls


async def _ask_after_agreement(store: ChatThreadStore, runtime: SimpleNamespace, body: str) -> list[dict[str, Any]]:
    """A thread whose four members each said _AGREED, then the Captain turn ``body`` fanned out."""
    thread = store.create_thread(title="status round", participants=list(_AGENTS))
    for agent_id in _AGENTS:
        store.append_message(thread.id, author_id=agent_id, role="agent", body=_AGREED)
    # Premise: the gate reads this history as converged.
    assert ChatFacilitator.from_config(runtime.config).is_converged([(agent_id, _AGREED) for agent_id in _AGENTS])
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    return await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)


async def test_an_unaddressed_captain_question_after_agreement_is_answered(tmp_path: Path) -> None:  # N1
    store, runtime, calls = _env(tmp_path, GroupChatConfig())
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    # Before BF-1093 the gate read the four agreeing messages as converged and nobody answered.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)  # each member once: the per-turn cap is off by default


async def test_round_zero_of_that_turn_keeps_the_per_turn_cap(tmp_path: Path) -> None:  # N2
    store, runtime, calls = _env(tmp_path, GroupChatConfig(max_speakers_per_turn=2))
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    assert len(replies) == 2 and len(calls) == 2
    assert len({reply["agent_id"] for reply in replies}) == 2


async def test_a_turn_that_mentions_a_member_stays_gated(tmp_path: Path) -> None:  # N3
    store, runtime, calls = _env(tmp_path, GroupChatConfig())
    replies = await _ask_after_agreement(store, runtime, "@Scout anything else?")
    assert [reply["agent_id"] for reply in replies] == ["scout1"]
    assert calls == ["scout1"]


async def test_the_cascade_round_after_it_stays_convergence_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # N4
    real = thread_fanout._fan_one_round
    rounds: list[tuple[bool, int]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        result = await real(*args, **kwargs)
        rounds.append((bool(kwargs.get("captain_turn", False)), len(result)))
        return result

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    store, runtime, calls = _env(
        tmp_path, GroupChatConfig(agent_reactivity_enabled=True, max_agent_rounds=2, max_speakers_per_turn=2),
    )
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    # Round 0 answers under the cap. Its two agreeing replies join the agreed history, so round 1's gate reads the
    # exchange as converged; nobody is mentioned, and the cascade stops there.
    assert rounds == [(True, 2), (False, 0)]
    assert len(replies) == 2 and len(calls) == 2
