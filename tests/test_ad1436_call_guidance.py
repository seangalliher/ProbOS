"""AD-1436 (#2262): on a live call the crew member is told that the turn is spoken and how to judge what the moment wants.

The 1:1 tests run the production chain of ``tests/test_ad1378_s0_e2e.py``: the real ``agent_chat`` route, thread store, bus, agent,
sanity gate, reply pipeline, held-turn queue and startup wiring. Only the model is scripted, and the assertions read the request it
was sent. The mention test enters by the real ``chat`` route. The group test runs the real fan-out with two real agents. A test of the text checks its wording; whether a crew member
then talks that way is for the before-and-after comparison and the Captain. Names the change adds are imported inside the tests, so
the file collects on the base.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive import cognitive_agent as agent_module
from probos.routers.thread_fanout import group_chat_fanout
from probos.threads import MAIN_CHAT_THREAD_ID
from probos.types import Episode, IntentMessage
from tests.test_ad1357_context_manifest import AGENT_ID, GAME_QUERY, _agent, _Episodic, _group_room, _OneReply, _runtime
from tests.test_ad1378_s0_e2e import ScriptedLLM, Vessel
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is requested by name)

_HEAD = "You are on a live call with the Captain"
_MARK = "live_call"
_GREETING = "[SYSTEM: the call just began. Greet the Captain.]"


def _guided(requests: list[Any]) -> list[bool]:
    """Whether each request's system prompt holds the guidance; it may hold it once."""
    counts = [request.system_prompt.count(_HEAD) for request in requests]
    assert set(counts) <= {0, 1}
    return [count == 1 for count in counts]


def _tool_names(request: Any) -> list[str]:
    return sorted((tool.get("function") or {}).get("name", "") for tool in (request.tools or []))


# --- the 1:1 route ------------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
async def test_a_turn_in_a_call_carries_the_guidance_and_the_text_turns_around_it_do_not(
    tmp_path: Path, workers: Any, path: str,
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    model: Any = _OneReply("All is well, Captain.")
    if path == "agentic":
        model = ScriptedLLM("Quiet so far, Captain.", "Still quiet down here.", "Nothing new since we spoke.")
    await vessel.connect(model)
    vessel.runtime.config.dm_agentic.enabled = path == "agentic"

    await vessel.chat(model, "How goes the day?")
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    await vessel.chat(model, "And the evening?")
    vessel.threads.set_meeting_active(vessel.thread_id, False)
    await vessel.chat(model, "And the night watch?")

    assert len(model.requests) == 3  # premise: one request for each turn, so nothing was added for the call
    assert _guided(model.requests) == [False, True, False]
    before, call, after = [intent.params for intent in vessel.delivered]
    assert call[_MARK] is True and _MARK not in before and _MARK not in after
    words = {"text", "captain_message"}
    assert {k: v for k, v in call.items() if k not in words | {_MARK}} == {k: v for k, v in after.items() if k not in words}
    assert len({request.max_tokens for request in model.requests}) == 1
    assert _tool_names(model.requests[1]) == _tool_names(model.requests[2])


async def test_the_call_greeting_carries_the_guidance(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Good evening, Captain.")
    reply = await vessel.chat(model, _GREETING, system_trigger=True)
    assert "Good evening" in reply["response"]  # premise: the greeting reached the agent and was answered
    assert _guided(model.requests) == [True]


async def test_the_second_try_of_a_reply_in_a_call_carries_the_guidance_too(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Ok.", "The day went well, Captain.")  # "Ok." is under the sanity gate's floor, so the route asks again
    await vessel.chat(model, "How goes the day?")
    assert [intent.params.get("is_retry", False) for intent in vessel.delivered] == [False, True]  # premise
    assert _guided(model.requests) == [True, True]


async def _held_in_a_call_then_replayed(vessel: Vessel, model: ScriptedLLM, before_replay: Callable[[], object]) -> None:
    """A turn of a live call that the degraded model left unanswered, held by the real queue and replayed once the model is back."""
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    await vessel.connect(model)
    queue = vessel.hold_degraded_turns()
    vessel.empty_deliveries = 1
    try:
        reply = await vessel.chat(model, "How goes the day?")
        assert "holding that" in reply["response"] and model.requests == []  # premise: held, and never sent to the model
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 0  # premise: the model is still down
        before_replay()
        vessel.recover()
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 1
    finally:
        await queue.stop()
    assert len(vessel.delivered) == 2 and len(model.requests) == 1


@pytest.mark.parametrize("call", ["ended", "running"])
async def test_a_held_turn_is_replayed_for_the_call_as_it_is_then(tmp_path: Path, workers: Any, call: str) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    model = ScriptedLLM("The day went well, Captain.")
    await _held_in_a_call_then_replayed(
        vessel, model, lambda: vessel.threads.set_meeting_active(vessel.thread_id, call == "running"),
    )
    held, replayed = [intent.params for intent in vessel.delivered]
    assert held.get(_MARK) is True  # premise: the turn was held during the call
    assert (_MARK in replayed) is (call == "running")
    assert _guided(model.requests) == [call == "running"]


async def test_a_replay_whose_thread_read_fails_is_still_answered(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    real, failed = vessel.threads.get_thread, []

    def _fails_once(thread_id: str) -> Any:
        if not failed:
            failed.append(thread_id)
            raise RuntimeError("the thread store is busy")
        return real(thread_id)

    model = ScriptedLLM("The day went well, Captain.")
    await _held_in_a_call_then_replayed(
        vessel, model, lambda: monkeypatch.setattr(vessel.threads, "get_thread", _fails_once),
    )
    assert failed == [vessel.thread_id]  # premise: a read of the replay failed
    assert _MARK not in vessel.delivered[1].params
    assert _guided(model.requests) == [False]


async def test_the_guidance_stands_after_the_forward_move_and_before_the_personality(tmp_path: Path, workers: Any) -> None:
    style = "Speak like a sailor of the old sort."
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_personality_override(vessel.thread_id, override=style)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    model = ScriptedLLM("Fair winds today, Captain.")
    await vessel.chat(model, "How goes the day?")
    [request] = model.requests
    places = [request.system_prompt.find(text) for text in ("ONE forward move", _HEAD, style)]
    assert -1 not in places and places == sorted(places)


async def test_a_long_reply_in_a_call_reaches_the_captain_whole(tmp_path: Path, workers: Any) -> None:
    vessel = await Vessel.build(tmp_path, workers)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    full = " ".join(f"Deck {deck} reports steady power and a calm watch." for deck in range(1, 121))
    reply = await vessel.chat(ScriptedLLM(full), "Tell me everything, deck by deck.")
    assert reply["response"] == full
    assert [m.body for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "agent"][-1] == full


# --- a mention in the main chat -----------------------------------------------------------------------


@pytest.mark.parametrize("call", ["here", "elsewhere"])
@pytest.mark.parametrize("names", ["@Ezri", "@Ezri @Worf"], ids=["one_name", "two_names"])
async def test_a_mention_in_the_main_chat_carries_the_guidance_when_the_call_is_on_its_thread(
    tmp_path: Path, workers: Any, names: str, call: str,
) -> None:
    """One name goes on that agent's own 1:1 thread, two names on the main chat's. A call on the other thread does not count."""
    vessel = await Vessel.build(tmp_path, workers)
    main = vessel.threads.get_or_create_system_thread(MAIN_CHAT_THREAD_ID, title="Main Chat").id
    turn_thread, other = (vessel.thread_id, main) if names == "@Ezri" else (main, vessel.thread_id)
    vessel.threads.set_meeting_active(turn_thread if call == "here" else other, True)
    model = ScriptedLLM("The day went well, Captain.")
    reply = await vessel.main_chat(model, f"{names} How goes the day?")
    [intent] = vessel.delivered
    assert intent.thread_id == reply["thread_id"] == turn_thread and len(model.requests) == 1  # premise: the turn ran on that thread
    assert (_MARK in intent.params) is (call == "here")
    assert _guided(model.requests) == [call == "here"]


# --- the composition ----------------------------------------------------------------------------------


class _Remembering(_Episodic):
    """Episodic memory that also keeps what recall asked it for."""

    def __init__(self) -> None:
        super().__init__([
            Episode(id="ep-own-direct-0001", timestamp=1.0, user_input="The Captain and I ran the warp drill.", source="direct"),
        ])
        self.asked: list[tuple[Any, ...]] = []

    async def recall_for_agent(self, mem_id: str, query: str, k: int = 3) -> list[Episode]:
        self.asked.append(("recall_for_agent", mem_id, query, k))
        return await super().recall_for_agent(mem_id, query, k=k)

    async def recent_for_agent(self, mem_id: str, k: int = 3) -> list[Episode]:
        self.asked.append(("recent_for_agent", mem_id, k))
        return await super().recent_for_agent(mem_id, k=k)


async def _dm(marked: bool) -> SimpleNamespace:
    """One DM of a fresh agent through its own ``handle_intent``: the request, what recall asked, and what it gave the turn."""
    memory = _Remembering()
    agent = _agent(_runtime(episodic_memory=memory), _OneReply("Good game, Captain."))
    recalled: list[str] = []

    async def _keep(_intent: Any, observation: dict[str, Any], _report: Any) -> None:
        recalled.append(json.dumps(observation.get("recent_memories"), default=str, sort_keys=True))

    agent._store_action_episode = _keep  # type: ignore[method-assign]
    params: dict[str, Any] = {"text": GAME_QUERY, "captain_message": GAME_QUERY, "from": "hxi_profile"}
    if marked:
        params[_MARK] = True
    await agent.handle_intent(IntentMessage(intent="direct_message", id="intent-ad1436", target_agent_id=AGENT_ID, params=params))
    [request] = agent._llm_client.requests
    return SimpleNamespace(request=request, asked=memory.asked, recalled=recalled)


async def test_the_guidance_is_the_only_difference_and_recall_is_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive.live_call import CALL_GUIDANCE

    monkeypatch.setattr(agent_module, "new_cycle_id", lambda: "0123456789ab")
    monkeypatch.setattr(agent_module, "format_duration", lambda _seconds: "long")  # a memory's age turns over each hour
    text, call = await _dm(False), await _dm(True)
    assert "warp drill" in text.request.prompt and text.asked and text.recalled  # premise: recall ran and fed the prompt
    assert '"age": "long"' in text.recalled[0]  # premise: the memory's age is still rendered

    block = "\n\n" + CALL_GUIDANCE
    assert (text.request.system_prompt.count(block), call.request.system_prompt.count(block)) == (0, 1)
    assert call.request.system_prompt.replace(block, "") == text.request.system_prompt
    assert call.asked == text.asked and call.recalled == text.recalled
    digests = [hashlib.sha256(turn.request.prompt.encode()).hexdigest() for turn in (text, call)]
    assert digests[0] == digests[1]
    for name in ("tier", "temperature", "top_p", "max_tokens"):
        assert getattr(call.request, name) == getattr(text.request, name)


class _Captured(Exception):
    """Ends a turn once its request is kept, before any handling of a reply."""


class _CaptureLLM:
    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> Any:
        self.requests.append(request)
        raise _Captured


@pytest.mark.parametrize(
    ("intent", "params"),
    [
        pytest.param("ward_room_notification", {"channel_name": "operations", "author_callsign": "Captain", _MARK: True}, id="ward_room"),
        pytest.param("ward_room_notification", {"is_dm_channel": True, "author_callsign": "Captain", _MARK: True}, id="ward_room_dm"),
        pytest.param("proactive_think", {_MARK: True}, id="duty"),
        pytest.param("direct_message", {"text": "How goes the day?"}, id="dm_without_the_mark"),
    ],
)
async def test_no_other_turn_carries_the_guidance(intent: str, params: dict[str, Any]) -> None:
    model = _CaptureLLM()
    agent = _agent(_runtime(), model)

    async def _message(_observation: dict[str, Any]) -> str:
        return "A message."

    agent._build_user_message = _message  # type: ignore[method-assign]
    with pytest.raises(_Captured):
        await agent._decide_via_llm({"intent": intent, "intent_id": "intent-ad1436", "params": params})
    [request] = model.requests
    assert request.system_prompt and _guided([request]) == [False]


# --- the group fan-out --------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["text", "call"])
async def test_a_group_turn_carries_the_guidance_only_in_a_call(tmp_path: Path, mode: str) -> None:
    store, runtime, room = _group_room(tmp_path, {})
    models = {"scout1": _OneReply("The stars are quiet tonight."), "counselor1": _OneReply("The crew is in good spirits.")}
    for (agent_id, model), (agent_type, callsign) in zip(models.items(), (("scout", "Wesley"), ("counselor", "Ezri")), strict=True):
        agent = _agent(_runtime(), model, agent_type=agent_type)
        agent.id, agent.callsign = agent_id, callsign
        runtime.intent_bus.subscribe(agent_id, agent.handle_intent, intent_names=["direct_message"])
    if mode == "call":
        store.set_meeting_active(room.id, True)
    captain = store.append_message(room.id, author_id="captain", role="captain", body="status?")
    await group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=captain)
    for model in models.values():
        assert model.requests  # premise: both agents were asked
        assert set(_guided(model.requests)) == {mode == "call"}


# --- the mark and the text ----------------------------------------------------------------------------


def test_only_a_thread_whose_flag_is_exactly_true_is_in_a_live_call() -> None:
    from probos.cognitive.live_call import is_live_call

    not_calls: list[Any] = [None, MagicMock(), SimpleNamespace(), SimpleNamespace(metadata=None), SimpleNamespace(metadata={})]
    not_calls += [SimpleNamespace(metadata={"meeting_active": value}) for value in (False, None, 1, "yes")]
    assert [is_live_call(thread) for thread in not_calls] == [False] * len(not_calls)
    assert is_live_call(SimpleNamespace(metadata={"meeting_active": True})) is True


_NUMBER = r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|dozen|couple|few|several|single|half)\b"
_UNIT = r"\b(?:words?|sentences?|lines?|seconds?|minutes?|paragraphs?)\b"
_NEAR = r"[\w ,-]{0,24}"
_COUNTED = re.compile(rf"\d|{_NUMBER}{_NEAR}{_UNIT}|{_UNIT}{_NEAR}{_NUMBER}", re.IGNORECASE)
_LIMITS = ("keep it short", "be brief", "briefly", "concise", "at most", "no more than", "up to", "limit", "maximum", "short")


def _length_rules(text: str) -> list[str]:
    """Every place where ``text`` gives a length: a digit, a number beside a unit of speech, or a phrase that sets a limit."""
    lowered = text.lower()
    return [match.group(0) for match in _COUNTED.finditer(text)] + [phrase for phrase in _LIMITS if phrase in lowered]


def test_the_guidance_sets_no_length() -> None:
    from probos.cognitive.live_call import CALL_GUIDANCE

    assert _length_rules(CALL_GUIDANCE) == []


@pytest.mark.parametrize(
    "rule",
    ["Answer in two or three plain sentences.", "Keep it short.", "Talk for 20 seconds.", "Say at most what fits in a breath."],
    ids=["counted", "phrase", "digits", "limit"],
)
def test_the_length_check_sees_a_rule(rule: str) -> None:
    assert _length_rules(rule)


def test_the_guidance_says_each_of_its_parts() -> None:
    from probos.cognitive.decomposer import is_capability_gap
    from probos.cognitive.live_call import CALL_GUIDANCE

    assert CALL_GUIDANCE.startswith(_HEAD) and CALL_GUIDANCE.isascii() and not is_capability_gap(CALL_GUIDANCE)
    parts = (
        "what the Captain is doing", "what is at stake", "how they are engaging", "what has already been said",
        "Too little is a miss as much as too much",
        "that offer is your forward move for this turn", "asked for the full picture, give all of it",
        "no lists, headings", "internal readings unless they asked", "Use the tags",
        "Always say what is urgent", "what you are unsure of", "Keep your own voice",
        "What the Captain asks for comes before your own judgment", "a style they have set",
    )
    assert [part for part in parts if part not in CALL_GUIDANCE] == []
