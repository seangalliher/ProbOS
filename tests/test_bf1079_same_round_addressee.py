"""BF-1079 (#2143 F1): a member handed the turn in the round it also spoke in answers the next round.

Contract: prompts/bf-1079-hand-off-addressee-answers-the-next-round.md. A cascade round's replies are dispatched in
parallel, so a member addressed by a reply of the round it also spoke in has not read the hand-off. In discussion mode
that member stays eligible for the next round; broadcast mode keeps every member once (AD-963a). The cases run
group_chat_fanout over test_ad951's environment (real ChatThreadStore, real IntentBus, scripted agents) with the real
CallsignRegistry over the default crew, under the turn-taking values of the tracked config/system.yaml, mirrored.
No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.chat_facilitator import facilitation_mode
from probos.config import GroupChatConfig
from probos.routers.thread_fanout import classify_broadcast, group_chat_fanout
from probos.types import IntentMessage, IntentResult
from tests.test_ad951_next_speaker_selection import _build_env, _make_scripted_handler
from tests.test_bf1057_s2a_captain_entry_points import _registry

_ROOM = {
    "tucker1": "training_officer", "bones1": "diagnostician", "obrien1": "operations_officer", "one1": "architect",
}
_GATED_ROOM = {**_ROOM, "troi1": "counselor"}
_DECLINE = "[NO_RESPONSE]"
_TO_OBRIEN = "The coolant drifted overnight. O'Brien, your read?"
_DISCUSSION = "Coolant status?"
_QUIET_FIVE = {
    "tucker1": [_TO_OBRIEN],
    "bones1": ["Crew vitals look steady."],
    "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
    "one1": ["Plan stands as briefed."],
    "troi1": ["Morale holds."],
}


def _tracked(**overrides: Any) -> GroupChatConfig:
    """The group_chat turn-taking values of the tracked config/system.yaml (:2493-2545), mirrored rather than read so
    an operator's local file cannot move them. max_address_extensions and turn_mode_policy_enabled are not set there
    and keep their model defaults (1 and False). ``overrides`` replace single values."""
    values: dict[str, Any] = {
        "agent_reactivity_enabled": True, "max_agent_rounds": 2, "max_speakers_per_turn": 1,
        "agent_next_speaker_selection_enabled": True, "weight_exploration": 0.15,
        "broadcast_terminator_enabled": True, "scale_aware_facilitation_enabled": True,
        "facilitation_gate_threshold": 5, "force_facilitation_min": 0,
    }
    values.update(overrides)
    return GroupChatConfig(**values)


async def _fan(
    tmp_path: Path, gc: GroupChatConfig, scripts: dict[str, list[str]], agents: dict[str, str], body: str,
) -> tuple[list[str], list[str], Counter[str]]:
    """One Captain turn: the reply agent ids and texts in order, and how often each agent was dispatched."""
    store, runtime, dispatched = _build_env(tmp_path, agents=agents, callsigns={}, scripts=scripts, gc=gc)
    runtime.callsign_registry = _registry()
    thread = store.create_thread(title="room", participants=list(agents))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)
    return (
        [reply["agent_id"] for reply in replies],
        [reply["text"] for reply in replies],
        Counter(entry["agent_id"] for entry in dispatched),
    )


@pytest.mark.parametrize("extensions", [1, 0], ids=["extension-budget-1", "extension-budget-0"])
async def test_a_member_addressed_in_the_round_it_spoke_answers_the_next_round(tmp_path: Path, extensions: int) -> None:
    """Item F1, four crew who all answered round 0. Tucker's round-0 reply hands off to O'Brien, who spoke in round 0
    too. Before this change round 1 excluded all four and the exchange ended after four replies. Now O'Brien alone is
    eligible and answers round 1 once; round 2 offers the other three, who decline. The exemption is a normal round,
    so the extension budget does not matter."""
    assert facilitation_mode(len(_ROOM), threshold=5) == "advisory"  # premise: every member may answer round 0
    assert not classify_broadcast(_DISCUSSION)  # premise: a discussion turn
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    gc = _tracked(max_address_extensions=extensions)
    ids, texts, calls = await _fan(tmp_path, gc, scripts, _ROOM, _DISCUSSION)
    assert sorted(ids[:4]) == sorted(_ROOM)
    assert ids[4:] == ["obrien1"]
    assert texts[4] == "Pressure holds at nominal."
    assert calls == {"tucker1": 2, "bones1": 2, "obrien1": 2, "one1": 2}


async def test_a_member_who_declined_round_0_answers_the_handoff_as_before(tmp_path: Path) -> None:
    """Item F1, a room of four where O'Brien declined round 0. He did not speak, so he was eligible before this change
    and still is: there is no one to exempt."""
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": [_DECLINE, "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, texts, _ = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert ids == ["tucker1", "bones1", "one1", "obrien1"]
    assert texts[3] == "Pressure holds at nominal."


async def test_in_a_gated_room_the_captains_named_member_answers_a_handoff_from_the_other(tmp_path: Path) -> None:
    """Item F1, a room of five (gated: one speaker who is not addressed). The Captain's @O'Brien @Tucker brings both
    into round 0 and Tucker hands off to O'Brien. Before this change round 1 excluded both, so Bones answered and then
    Number One. Now O'Brien answers round 1 (an addressed member fills the cap of one, so no one else joins it) and
    Bones answers round 2."""
    assert facilitation_mode(len(_GATED_ROOM), threshold=5) == "gating"  # premise
    assert not classify_broadcast("@O'Brien @Tucker status?")  # premise: a discussion turn
    ids, _, calls = await _fan(tmp_path, _tracked(), _QUIET_FIVE, _GATED_ROOM, "@O'Brien @Tucker status?")
    assert sorted(ids[:2]) == ["obrien1", "tucker1"]
    assert ids[2:] == ["obrien1", "bones1"]
    assert calls["obrien1"] == 2


@pytest.mark.parametrize(("body", "expected"), [
    ("@O'Brien @Tucker what do you all think about the coolant?", ["tucker1", "obrien1", "bones1", "one1", "troi1"]),
    ("@O'Brien what do you all think about the coolant?", ["obrien1", "tucker1", "bones1", "one1", "troi1"]),
], ids=["handoff-in-the-addressees-round", "handoff-a-round-later"])
async def test_a_broadcast_turn_keeps_every_member_once(tmp_path: Path, body: str, expected: list[str]) -> None:
    """Item F1, a broadcast turn (AD-963a) in a gated room of five: each member answers once, and O'Brien, handed the
    turn after he spoke, is not asked again, whether Tucker's hand-off came in O'Brien's own round (first case) or a
    round later (the case the item measured)."""
    assert classify_broadcast(body)  # premise: turn_mode_policy_enabled is off, so this cue decides broadcast mode
    ids, _, _ = await _fan(tmp_path, _tracked(), _QUIET_FIVE, _GATED_ROOM, body)
    assert ids == expected


async def test_a_member_addressed_by_two_handoffs_answers_once(tmp_path: Path) -> None:
    """Tucker and Bones both hand off to O'Brien in round 0, where all four answered. His callsign is in the addressed
    set once and he is in the pool once, so round 1 dispatches him once and he answers once."""
    scripts = {
        "tucker1": [_TO_OBRIEN, _DECLINE],
        "bones1": ["Crew vitals look steady. What do you think, O'Brien?", _DECLINE],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, _, calls = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert ids[4:] == ["obrien1"]
    assert calls["obrien1"] == 2


async def test_two_members_who_hand_off_to_each_other_in_one_round_each_answer_once(tmp_path: Path) -> None:
    """Tucker hands off to O'Brien and O'Brien to Tucker in round 0. Both were addressed in their own round, so round 1
    holds exactly the two of them; round 2 offers Bones and Number One, who decline, and the exchange ends."""
    scripts = {
        "tucker1": [_TO_OBRIEN, "Loop A is the one to watch."],
        "bones1": ["Crew vitals look steady.", _DECLINE],
        "obrien1": ["Valves checked twice already. Tucker, your read?", "Pressure holds at nominal."],
        "one1": ["Plan stands as briefed.", _DECLINE],
    }
    ids, _, calls = await _fan(tmp_path, _tracked(), scripts, _ROOM, _DISCUSSION)
    assert sorted(ids[4:]) == ["obrien1", "tucker1"]
    assert calls == {"tucker1": 2, "bones1": 2, "obrien1": 2, "one1": 2}


@pytest.mark.parametrize(("extensions", "tail", "tail_texts"), [
    (1, ["one1"], ["Loop B is the priority."]),
    (0, [], []),
], ids=["one-extension", "no-extension"])
async def test_a_same_round_handoff_in_the_last_round_uses_the_extension(
    tmp_path: Path, extensions: int, tail: list[str], tail_texts: list[str],
) -> None:
    """AD-961 with one normal cascade round. Round 0: Tucker and O'Brien answer, Bones and Number One decline. Round 1,
    the last normal round: Bones and Number One answer, and Bones hands off to Number One. Before this change Number
    One had spoken in that round, so no address was answerable and the exchange ended. Now the one extension round
    runs: Number One answers it, and Tucker and O'Brien, offered it too in an advisory room, decline. With no
    extension budget the exchange ends at the cap as before."""
    scripts = {
        "tucker1": ["Loop reads warm.", _DECLINE],
        "bones1": [_DECLINE, "Crew vitals look steady. What do you think, Number One?"],
        "obrien1": ["Valves checked twice already.", _DECLINE],
        "one1": [_DECLINE, "Plan stands as briefed.", "Loop B is the priority."],
    }
    gc = _tracked(max_agent_rounds=1, max_address_extensions=extensions)
    ids, texts, _ = await _fan(tmp_path, gc, scripts, _ROOM, _DISCUSSION)
    assert ids[:4] == ["tucker1", "obrien1", "bones1", "one1"]
    assert ids[4:] == tail
    assert texts[4:] == tail_texts


async def test_a_callsign_changed_during_round_0_still_earns_the_extension(tmp_path: Path) -> None:
    """Review round 1 F1: the callsign map is read after round 0, as before this change, not taken from the roster read
    before it. Round 0 awaits, and onboarding's naming ceremony renames a member in the registry meanwhile; here
    O'Brien's round-0 handler renames him to Miles. Round 1, the last normal round: Bones hands off to Miles. Miles did
    not speak in round 1, so the one extension round runs and he answers it. A map built from the pre-round-0 roster
    holds O'Brien, not Miles, and the exchange would end at the cap."""
    scripts = {
        "tucker1": ["Loop reads warm.", _DECLINE],
        "bones1": [_DECLINE, "Crew vitals look steady. What do you think, Miles?"],
        "obrien1": ["Valves checked twice already.", "Pressure holds at nominal."],
        "one1": [_DECLINE],
    }
    store, runtime, dispatched = _build_env(
        tmp_path, agents=_ROOM, callsigns={}, scripts=scripts, gc=_tracked(max_agent_rounds=1),
    )
    callsigns = _registry()
    runtime.callsign_registry = callsigns
    scripted = _make_scripted_handler("obrien1", scripts["obrien1"], dispatched)

    async def _named_during_round_0(intent: IntentMessage) -> IntentResult:
        callsigns.set_callsign("operations_officer", "Miles")  # what the naming ceremony does; idempotent
        return await scripted(intent)

    runtime.intent_bus.subscribe("obrien1", _named_during_round_0, intent_names=["direct_message"])
    thread = store.create_thread(title="room", participants=list(_ROOM))
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=_DISCUSSION)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=_DISCUSSION, captain_msg=captain)
    ids = [reply["agent_id"] for reply in replies]
    assert callsigns.get_callsign("operations_officer") == "Miles"  # premise: the rename took
    assert callsigns.resolve("O'Brien") is None  # premise: set_callsign dropped the old name
    assert sorted(ids[:2]) == ["obrien1", "tucker1"]
    assert ids[2:3] == ["bones1"]
    assert ids[3:] == ["obrien1"]
    assert replies[3]["text"] == "Pressure holds at nominal."
