"""BF-1096 (#2214): a broadcast question is answered by every member once.

AD-963a's broadcast mode asks every crew member of the room once ("what do you all think?") and ends when all have been
heard. Its cascade rounds still read the thread through the AD-915 convergence gate, so agreeing replies stopped the
round-robin before the last members were asked, and a round in which everyone declined ended it too. Broadcast cascade
rounds now skip the gate, a member who declines counts as heard, and the round after one with no reply answers the
last round that had replies (or the Captain's question). Round 0 and discussion rounds stay gated. The real
group_chat_fanout runs over a real ChatThreadStore and IntentBus; no LLM is called.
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

_AGENTS = {
    "scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer",
    "troi1": "counselor",
}
_CALLSIGNS = {
    "scout": "Scout", "diagnostician": "Bones", "architect": "Arch", "operations_officer": "Ops", "counselor": "Troi",
}
# Every member gives the same words: mean pairwise Jaccard 1.0, so four of them from two or more members read as
# converged at the default threshold (0.6) and minimums (four messages, two members).
_AGREED = "status nominal all systems green"
_DECLINE = "[NO_RESPONSE]"
_BROADCAST = "what do you all think?"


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


class _Shadow:
    """Stands in for the AD-1428 S1 deliberation shadow and keeps the round ends the fan-out reports."""

    def __init__(self) -> None:
        self.round_ends: list[int] | None = None

    async def record(self, config: Any, **kwargs: Any) -> None:
        self.round_ends = list(kwargs["round_ends"])

    async def record_retractions(self, **kwargs: Any) -> None:
        return None


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _clock() -> float:
        n["t"] += 1
        return float(n["t"])

    return _clock


def _gc(**overrides: Any) -> GroupChatConfig:
    """Reactivity and the broadcast terminator on, one speaker a round (the tracked cap for a room of five)."""
    values: dict[str, Any] = {
        "agent_reactivity_enabled": True, "broadcast_terminator_enabled": True, "max_speakers_per_turn": 1,
    }
    values.update(overrides)
    return GroupChatConfig(**values)


def _env(
    root: Path, gc: GroupChatConfig, *, decline_calls: frozenset[int] = frozenset(), decline_first_ask: bool = False,
) -> tuple[ChatThreadStore, SimpleNamespace, list[str]]:
    """Five crew agents answering _AGREED. The asks numbered in ``decline_calls`` (1 is the fan-out's first ask) and,
    with ``decline_first_ask``, each member's first ask answer [NO_RESPONSE]; any other ask answers, so a build that
    asks a member twice still ends. Returns the store, the runtime and the agent ids asked, in order."""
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
            first_ask = agent_id not in calls
            calls.append(agent_id)
            declines = len(calls) in decline_calls or (decline_first_ask and first_ask)
            text = _DECLINE if declines else _AGREED
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=text)

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, _handler(agent_id), intent_names=["direct_message"])
    return store, runtime, calls


def _record_rounds(monkeypatch: pytest.MonkeyPatch, calls: list[str]) -> list[tuple[int, int, str]]:
    """Each _fan_one_round call of the fan-out as (members asked, replies, trigger_body)."""
    real = thread_fanout._fan_one_round
    rounds: list[tuple[int, int, str]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        asked_before = len(calls)
        result = await real(*args, **kwargs)
        rounds.append((len(calls) - asked_before, len(result), kwargs["trigger_body"]))
        return result

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    return rounds


def _counts(rounds: list[tuple[int, int, str]]) -> list[tuple[int, int]]:
    return [(asked, answered) for asked, answered, _ in rounds]


def _line(reply: dict[str, Any]) -> str:
    """How a reply appears in the next round's trigger."""
    return f"{reply['callsign'] or reply['agent_id']}: {reply['text']}"


async def _ask(
    store: ChatThreadStore, runtime: SimpleNamespace, body: str = _BROADCAST, *, agreed_history: bool = False,
) -> list[dict[str, Any]]:
    """A room of the five members (each having said _AGREED first when ``agreed_history``), then the Captain turn
    ``body`` fanned out."""
    thread = store.create_thread(title="status round", participants=list(_AGENTS))
    if agreed_history:
        for agent_id in _AGENTS:
            store.append_message(thread.id, author_id=agent_id, role="agent", body=_AGREED)
        # Premise: the gate reads this history as converged.
        assert ChatFacilitator.from_config(runtime.config).is_converged([(agent_id, _AGREED) for agent_id in _AGENTS])
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    return await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)


async def test_five_members_who_agree_are_each_heard_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T1
    assert thread_fanout.classify_broadcast(_BROADCAST)  # premise: a broadcast turn
    store, runtime, calls = _env(tmp_path, _gc())
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    # Before BF-1096 the fifth round read the four agreeing replies as converged and the fifth member was never asked.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)
    assert _counts(rounds) == [(1, 1)] * 5  # one ask a round under the cap of one


async def test_on_a_thread_that_already_agreed_every_member_is_heard_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T2
    store, runtime, calls = _env(tmp_path, _gc())
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, agreed_history=True)
    # Before BF-1096 round 1 read the agreement as converged and only round 0's member answered.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)
    assert _counts(rounds) == [(1, 1)] * 5


async def test_a_member_who_declines_is_not_asked_again_and_the_rest_are_heard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T3
    store, runtime, calls = _env(tmp_path, _gc(), decline_calls=frozenset({2}))
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert sorted(calls) == sorted(_AGENTS)  # five asks, one per member: the decline counts as heard
    assert len(replies) == 4 and calls[1] not in {reply["agent_id"] for reply in replies}
    assert _counts(rounds) == [(1, 1), (1, 0), (1, 1), (1, 1), (1, 1)]
    # Round 2 follows the declined round, so it answers round 0's reply, the last round that had one.
    assert [trigger for _, _, trigger in rounds[1:]] == [
        _line(replies[0]), _line(replies[0]), _line(replies[1]), _line(replies[2]),
    ]
    assert shadow.round_ends == [1, 2, 3, 4]  # the declined cascade round adds no round end


async def test_when_round_zero_declines_the_others_answer_the_captains_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T4
    store, runtime, calls = _env(tmp_path, _gc(), decline_calls=frozenset({1}))
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert sorted(calls) == sorted(_AGENTS)
    assert len(replies) == 4 and calls[0] not in {reply["agent_id"] for reply in replies}
    assert _counts(rounds) == [(1, 0), (1, 1), (1, 1), (1, 1), (1, 1)]
    # Nobody answered round 0, so round 1 answers the Captain's question; round 2 answers round 1's reply.
    assert rounds[1][2] == f"Captain: {_BROADCAST}"
    assert rounds[2][2] == _line(replies[0])
    # Round 0 keeps its seed entry with no reply, as before BF-1096; each cascade round that had a reply adds one.
    assert shadow.round_ends == [0, 1, 2, 3, 4]


@pytest.mark.parametrize(
    ("terminator", "body"), [(True, "anything else?"), (False, _BROADCAST)], ids=["discussion-turn", "terminator-off"],
)
async def test_a_discussion_cascade_stays_convergence_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, terminator: bool, body: str,
) -> None:  # T5
    # Premise: discussion mode either way (no broadcast cue with the terminator on; a cue with it off).
    assert thread_fanout.classify_broadcast(body) is not terminator
    store, runtime, calls = _env(tmp_path, _gc(broadcast_terminator_enabled=terminator))
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, body, agreed_history=True)
    # Round 0 answers (BF-1093). Round 1 is a discussion round: it reads the agreement as converged, nobody is
    # mentioned, and the cascade stops there.
    assert _counts(rounds) == [(1, 1), (0, 0)]
    assert len(replies) == 1 and len(calls) == 1


async def test_a_broadcast_that_mentions_a_member_keeps_round_zero_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T6
    body = "@Scout what do you all think?"
    assert thread_fanout.classify_broadcast(body)  # premise: still a broadcast turn
    store, runtime, calls = _env(tmp_path, _gc(max_speakers_per_turn=2))
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, body, agreed_history=True)
    # Round 0 mentions Scout on a converged thread, so the gate gives the addressee alone, as before (an ungated
    # round 0 would add a second member under the cap of two). The cascade then hears the other four, two a round.
    assert replies[0]["agent_id"] == "scout1"
    assert _counts(rounds) == [(1, 1), (2, 2), (2, 2)]
    assert sorted(calls) == sorted(_AGENTS)


async def test_when_every_member_declines_each_is_asked_once_and_the_turn_ends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T7
    store, runtime, calls = _env(tmp_path, _gc(), decline_first_ask=True)
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert replies == []
    assert sorted(calls) == sorted(_AGENTS)  # five asks: each decline counts as heard, so nobody is asked twice
    assert _counts(rounds) == [(1, 0)] * 5
    assert [trigger for _, _, trigger in rounds] == [_BROADCAST] + [f"Captain: {_BROADCAST}"] * 4
    assert shadow.round_ends == [0]  # round 0's seed entry alone: no cascade round had a reply
