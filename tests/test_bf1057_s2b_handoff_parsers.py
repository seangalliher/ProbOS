"""BF-1057 (#2142) slice 2b: an agent's "... O'Brien, your read?" addresses O'Brien.

Contract: prompts/bf-1057-slice-2b-handoff-parsers-and-vocatives.md (D1-D6). The parser cases are pure; V1 compares
the two hand-off parsers with copies of their bodies at the slice 2a head. The fan-out cases run group_chat_fanout over
test_ad951's environment (real ChatThreadStore, real IntentBus, scripted agents) with slice 2a's real CallsignRegistry
over the default crew in place of its stand-in; F7 and F8 run the tracked facilitation values in a gated room of five.
No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.chat_facilitator import facilitation_mode
from probos.cognitive.conversation_trust import detect_conversation_corrections
from probos.cognitive.source_governance import parse_anchor_query
from probos.config import GroupChatConfig
from probos.crew_profile import extract_directed_callsign, extract_handoff_callsign
from probos.routers.thread_fanout import _assemble_speaker_signals, group_chat_fanout
from tests.test_ad951_next_speaker_selection import (
    _build_env,
    _FakeAgent,
    _FakeRegistry,
)
from tests.test_bf1057_s2a_captain_entry_points import (
    _CREW,
    _EMPTY,
    _NAMED_FIRST,
    _registry,
)

# crew_profile._HANDOFF_WINDOW at the slice 2a head, frozen with the copies below.
_OLD_HANDOFF_WINDOW = 2


def _old_directed(text: str) -> str | None:
    """extract_directed_callsign at the slice 2a head (crew_profile.py:965-997): the no-vocabulary oracle."""
    if not text:
        return None
    stripped = text.lstrip()
    m = re.match(r'@(\w+)\b', stripped)
    if m:
        return m.group(1).lower()
    m = re.match(r'(\w+)\s*[,:]', stripped)
    if m:
        return m.group(1).lower()
    return None


def _old_handoff(text: str) -> str | None:
    """extract_handoff_callsign at the slice 2a head (crew_profile.py:1006-1069)."""
    if not text:
        return None
    leading = _old_directed(text)
    if leading:
        return leading
    sentences = [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
    if not sentences:
        return None
    last = sentences[-1]
    m = re.match(r'@?(\w+)\s*[,:]', last)
    if m:
        return m.group(1).lower()
    m = re.search(r',\s*@?(\w+)\s*$', last)
    if m:
        return m.group(1).lower()
    for s in reversed(sentences[-(_OLD_HANDOFF_WINDOW + 1):-1]):
        m = re.match(r'@?(\w+)\s*[,:]', s)
        if m:
            return m.group(1).lower()
    return None


@pytest.mark.parametrize("text", [
    "@yeo what is your read?",
    "Yeo, what is your read?",
    "Yeo: what is your read?",
    "OPS, status please",
    "@Ops",
    "Data shows the variance is high",
    "I agree with @yeo on this",
    "",
    "   ",
    "Looking at the data. Yeo, anything on your end?",
    "What do you think, Yeo?",
    "The loop is warm. Anvil, you're in Engineering - is it fine? Then go.",
    "Looking at it. @yeo, your read?",
    "The coolant drifted overnight. O'Brien, your read?",
    "What do you think, Number One?",
    "@O'Brien, status?",
    "Number one priority, the coolant.",
    "I see it, ",
])
def test_without_known_callsigns_the_handoff_parsers_read_as_before(text: str) -> None:
    """D3: no vocabulary, or an empty one of any form, gives exactly what the slice 2a head's bodies give."""
    expected = (_old_directed(text), _old_handoff(text))
    assert (extract_directed_callsign(text), extract_handoff_callsign(text)) == expected
    for vocabulary in _EMPTY:
        got = (
            extract_directed_callsign(text, known_callsigns=vocabulary()),
            extract_handoff_callsign(text, known_callsigns=vocabulary()),
        )
        assert got == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("O'Brien, your read?", "o'brien"),  # registered capitalisation, an apostrophe
    ("Number One: status?", "number one"),  # a space; a colon
    ("Number One , status?", "number one"),  # whitespace before the comma
    ("Number one priority, the coolant.", None),  # not as registered: addresses no one
    ("Number One priority, the coolant.", None),  # as registered, but no comma or colon after the name
    ("number one, status?", None),  # not as registered
    ("O'Brien's read, please.", None),  # a possessive
    ("Tuckerman, status?", "tuckerman"),  # a name that starts a longer word: the word, as today
    ("Number Ones, listen.", None),  # a word character after the name
    ("\"O'Brien, stop,\" she said.", None),  # inside quotes
    ("O'Brien, Tucker, your reads?", "o'brien"),  # two names: the first
    ("tucker, status?", "tucker"),  # a single-word name in any case: the word, as today
    ("Picard, your orders?", "picard"),  # an unknown name, as today
    ("@o'brien what now?", "o'brien"),  # an @ name in any case
    ("@Number One", "number one"),  # an @ name at the end of the text
    ("I agree with O'Brien, mostly.", None),  # not leading
])
def test_a_leading_address_reads_a_known_name_whole(text: str, expected: str | None) -> None:
    """D2: extract_directed_callsign with the crew's callsigns."""
    assert extract_directed_callsign(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("The coolant drifted overnight. O'Brien, your read?", "o'brien"),  # case 2
    ("What do you think, O'Brien?", "o'brien"),  # case 3: a name at the end
    ("What do you think, Number One?", "number one"),  # case 3: a multi-word name at the end
    ("Loop B is warm. Number One, is that expected? Let me know.", "number one"),  # case 4
    ("O'Brien, loop B is warm. It rose overnight. The pumps are fine. Thoughts?", "o'brien"),  # case 1 only
    ("Over to you. @Number One, thoughts?", "number one"),  # case 2, an @ name
    ("Good point, @o'brien", "o'brien"),  # case 3, an @ name in any case
    ("Number one priority, the coolant.", None),  # not as registered
    ("What do you think, number one?", None),  # not as registered, at the end
    ("I trust O'Brien's read on this.", None),  # a possessive
    ("I told O'Brien. Then I left.", None),  # referential
    ("Loop B is warm, Tuckerman", "tuckerman"),  # a name that starts a longer word: the word, as today
    ("Picard, your orders?", "picard"),  # an unknown name, as today
])
def test_a_handoff_reads_a_known_name_whole(text: str, expected: str | None) -> None:
    """D2: extract_handoff_callsign with the crew's callsigns, cases 1-4."""
    assert extract_handoff_callsign(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("parse", "text", "expected"), [
    (extract_directed_callsign, "Number One, status?", "number one"),
    (extract_handoff_callsign, "Looking at the logs. O'Brien, your read?", "o'brien"),
], ids=["directed", "handoff"])
def test_a_one_shot_vocabulary_is_read_once(parse: Callable[..., Any], text: str, expected: str) -> None:
    """D3: the vocabulary may be any iterable and is traversed once, so an iterator or a generator reads as the tuple."""
    assert parse(text, known_callsigns=_NAMED_FIRST) == expected
    assert parse(text, known_callsigns=iter(_NAMED_FIRST)) == expected
    assert parse(text, known_callsigns=(name for name in _NAMED_FIRST)) == expected


def test_the_address_pattern_reads_as_the_rule_says() -> None:
    """D2: the pre-change pattern texts without callsigns; with them, bounded, longest first, escaped, an @ name in
    any case and a bare name only as registered."""
    from probos.callsign_grammar import address_pattern, mention_name

    assert address_pattern().pattern == r"(\w+)"
    assert address_pattern(at=True).pattern == r"@?(\w+)"
    assert address_pattern(["", ""], lead=r",\s*", suffix=r"\s*$", at=True).pattern == r",\s*@?(\w+)\s*$"

    def read(known: tuple[str, ...], text: str, *, at: bool = False) -> str:
        match = address_pattern(known, at=at).match(text)
        assert match is not None, text
        return mention_name(match)

    assert read(("Tucker",), "Tuckerman") == "Tuckerman"
    assert read(("Tucker",), "@Tuckerman", at=True) == "Tuckerman"
    assert read(("Number", "Number One"), "Number One") == "Number One"  # callsigns before the word (M7, M33)
    assert read(("Dr. Crusher",), "DrX Crusher") == "DrX"
    assert read(("O'Brien",), "@o'brien", at=True) == "o'brien"
    assert read(("O'Brien",), "o'brien") == "o"


@pytest.mark.parametrize(("query", "known", "trigger", "rest"), [
    ("what did @O'Brien report", None, "O", "what did 'Brien report"),
    ("what did @Worf observe", ["Worf"], "Worf", "what did observe"),
])
def test_without_known_callsigns_the_anchor_query_reads_as_before(
    query: str, known: list[str] | None, trigger: str, rest: str,
) -> None:
    """D3: parse_anchor_query reads @word without a vocabulary, and a single-word name the same with one."""
    anchor = parse_anchor_query(query, known_callsigns=known)
    assert (anchor.trigger_agent, anchor.semantic_query) == (trigger, rest)


@pytest.mark.parametrize(("query", "trigger", "rest"), [
    ("what did @O'Brien report about the coolant", "O'Brien", "what did report about the coolant"),
    ("what did @Number One decide about the coolant", "Number One", "what did decide about the coolant"),
    ("what did @picard say", "picard", "what did say"),
])
def test_an_anchor_query_reads_a_whole_mention(query: str, trigger: str, rest: str) -> None:
    """D4: the anchor query reads @O'Brien and @Number One whole, as written; an unknown name as before."""
    anchor = parse_anchor_query(query, known_callsigns=list(_CREW))
    assert (anchor.trigger_agent, anchor.semantic_query, anchor.has_anchor_signal) == (trigger, rest, True)


@pytest.mark.parametrize(("name", "correction"), [
    ("O'Brien", "O'Brien, that's not right: loop B reads 60."),
    ("Number One", "Number One, you're mistaken about the valves."),
])
def test_a_correction_addressed_to_a_whole_name_is_detected(name: str, correction: str) -> None:
    """D4: the detector reads its batch's speaker callsigns, so the correction is attributed to that speaker."""
    replies = [
        {"agent_id": "named1", "callsign": name, "text": "Loop B reads 40 and the valves are shut."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": correction},
    ]
    out = detect_conversation_corrections(replies, intent_type="coolant", max_signals=4)
    assert [(s.corrected_agent_id, s.corrector_id) for s in out] == [("named1", "tucker1")]


@pytest.mark.parametrize("replies", [
    [
        {"agent_id": "one1", "callsign": "Number One", "text": "Loop B reads 40."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": "Number one, you're mistaken about loop B."},
    ],
    [
        {"agent_id": "bones1", "callsign": "Bones", "text": "Loop B reads 40."},
        {"agent_id": "tucker1", "callsign": "Tucker", "text": "O'Brien, that's not right."},
    ],
], ids=["not-as-registered", "not-in-the-batch"])
def test_a_correction_needs_the_name_as_registered_and_a_prior_speaker(replies: list[dict[str, str]]) -> None:
    """D2, D4: a bare name not written as registered, or one no prior reply spoke as, gives no signal."""
    assert detect_conversation_corrections(replies, intent_type="coolant", max_signals=4) == []


_ROOM = {
    "tucker1": "training_officer", "bones1": "diagnostician", "obrien1": "operations_officer", "one1": "architect",
}
_QUIET = {
    "bones1": ["Crew vitals look steady."],
    "obrien1": ["Valves checked twice already."],
    "one1": ["Plan stands as briefed."],
}


def _room(
    tmp_path: Path, gc: GroupChatConfig, scripts: dict[str, list[str]], agents: dict[str, str] | None = None,
) -> tuple[Any, Any, list[str]]:
    """test_ad951's environment with the real registry over the default crew in place of its stand-in."""
    agents = agents or _ROOM
    store, runtime, _ = _build_env(tmp_path, agents=agents, callsigns={}, scripts=scripts, gc=gc)
    runtime.callsign_registry = _registry()
    return store, runtime, list(agents)


async def _fan(store: Any, runtime: Any, participants: list[str], body: str) -> list[str]:
    thread = store.create_thread(title="room", participants=participants)
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    replies = await group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)
    return [reply["agent_id"] for reply in replies]


@pytest.mark.parametrize(("handoff", "addressed"), [
    ("The coolant drifted overnight. O'Brien, your read?", "obrien1"),
    ("Loop B reads warm. What do you think, Number One?", "one1"),
], ids=["apostrophe", "space"])
async def test_a_handoff_to_a_whole_name_gives_that_member_the_next_turn(
    tmp_path: Path, handoff: str, addressed: str,
) -> None:
    """The issue's acceptance in the fan-out: Tucker hands off, and the addressed member takes round 1. Without the
    vocabulary round 1 is the default pick, Bones (participant order). Scale-aware facilitation is at its Pydantic
    default (off), so the room of four is capped; F7 runs the tracked values."""
    gc = GroupChatConfig(
        agent_reactivity_enabled=True, max_agent_rounds=1,
        max_speakers_per_turn=1, agent_next_speaker_selection_enabled=True,
    )
    store, runtime, room = _room(tmp_path, gc, {"tucker1": [handoff], **_QUIET})
    assert await _fan(store, runtime, room, "@Tucker kick us off") == ["tucker1", addressed]


@pytest.mark.parametrize(("body", "expected"), [
    ("@O'Brien @Tucker status?", ["obrien1", "tucker1"]),
    ("@Tucker @O'Brien status?", ["obrien1", "tucker1"]),
    ("Status please, @O'Brien and @Tucker", ["obrien1", "tucker1"]),
    ("@Number One what is the plan?", ["one1"]),
], ids=["obrien-first", "tucker-first", "after-prose", "number-one"])
async def test_the_captain_brings_in_every_member_named(tmp_path: Path, body: str, expected: list[str]) -> None:
    """Acceptance: every member the Captain @-names is hard-included past the cap of one."""
    store, runtime, room = _room(tmp_path, GroupChatConfig(max_speakers_per_turn=1), {})
    assert sorted(await _fan(store, runtime, room, body)) == expected


async def test_a_captains_vocative_to_a_whole_name_is_a_directed_turn(tmp_path: Path) -> None:
    """D4 at the turn-mode read: a directed turn is not a broadcast, so the round-robin (every member once) does not
    run and the discussion cap of one extra round holds. Which member speaks is still the facilitator's: round 0
    hard-includes only @-mentions. Without the vocabulary the turn is classed broadcast and all three speak."""
    agents = {aid: _ROOM[aid] for aid in ("tucker1", "bones1", "obrien1")}
    gc = GroupChatConfig(
        agent_reactivity_enabled=True, max_agent_rounds=1, max_speakers_per_turn=1,
        turn_mode_policy_enabled=True, broadcast_terminator_enabled=True,
    )
    scripts = {"tucker1": ["Coolant loop alpha nominal."], **_QUIET}
    store, runtime, room = _room(tmp_path, gc, scripts, agents)
    body = "O'Brien, what do you all think about the coolant?"
    assert await _fan(store, runtime, room, body) == ["tucker1", "bones1"]


# A room of five under the tracked facilitation values. config/system.yaml sets
# scale_aware_facilitation_enabled: true and facilitation_gate_threshold: 5, so a room of five or more stays
# gated by max_speakers_per_turn: 1 (AD-956). A room of 2-4 is advisory there: every member may answer in
# round 0, and when every member answered round 0, the next round, which excludes the last round's speakers,
# has no one left for a hand-off; a member who declined stays eligible (#2143 F1).
# That is pre-existing and not pinned here (contract section 15, F4).
_GATED_ROOM = {**_ROOM, "troi1": "counselor"}


def _tracked_facilitation(**flags: Any) -> GroupChatConfig:
    """The tracked file's facilitation values, mirrored rather than read from config/system.yaml, plus ``flags``."""
    gc = GroupChatConfig(
        max_speakers_per_turn=1, scale_aware_facilitation_enabled=True, facilitation_gate_threshold=5, **flags,
    )
    assert facilitation_mode(len(_GATED_ROOM), threshold=gc.facilitation_gate_threshold) == "gating"  # premise
    return gc


@pytest.mark.parametrize(("handoff", "addressed"), [
    ("The coolant drifted overnight. O'Brien, your read?", "obrien1"),
    ("Loop B reads warm. What do you think, Number One?", "one1"),
], ids=["apostrophe", "space"])
async def test_a_handoff_in_a_gated_room_gives_that_member_the_next_turn(
    tmp_path: Path, handoff: str, addressed: str,
) -> None:
    """The issue's acceptance under the tracked facilitation values: in a gated room of five, Tucker hands
    off and the addressed member takes round 1. Without the vocabulary round 1 is the default pick, Bones
    (participant order)."""
    gc = _tracked_facilitation(
        agent_reactivity_enabled=True, max_agent_rounds=1, agent_next_speaker_selection_enabled=True,
    )
    store, runtime, room = _room(tmp_path, gc, {"tucker1": [handoff], **_QUIET}, _GATED_ROOM)
    assert await _fan(store, runtime, room, "@Tucker kick us off") == ["tucker1", addressed]


@pytest.mark.parametrize("body", [
    "@O'Brien @Tucker status?",
    "Status please, @O'Brien and @Tucker",
], ids=["leading", "after-prose"])
async def test_the_captain_brings_in_every_member_named_in_a_gated_room(tmp_path: Path, body: str) -> None:
    """Acceptance under the tracked facilitation values: in a gated room of five, both members the Captain
    @-names are hard-included past the cap of one."""
    store, runtime, room = _room(tmp_path, _tracked_facilitation(), {}, _GATED_ROOM)
    assert sorted(await _fan(store, runtime, room, body)) == ["obrien1", "tucker1"]


class _CountingCallsigns:
    """The real registry over the default crew, counting reads of the whole roster; ``fail`` makes the read raise."""

    def __init__(self, *, fail: bool = False) -> None:
        self.inner = _registry()
        self.reads = 0
        self.fail = fail

    def get_callsign(self, agent_type: str) -> str:
        return self.inner.get_callsign(agent_type)

    def all_callsigns(self) -> dict[str, str]:
        self.reads += 1
        if self.fail:
            raise RuntimeError("roster unavailable")
        return self.inner.all_callsigns()


def _mentioned(callsigns: _CountingCallsigns, body: str, candidates: list[str]) -> dict[str, bool]:
    runtime = SimpleNamespace(
        registry=_FakeRegistry({aid: _FakeAgent(agent_type) for aid, agent_type in _ROOM.items()}),
        callsign_registry=callsigns,
        ontology=None,
    )
    return {s.agent_id: s.mentioned for s in _assemble_speaker_signals(runtime, body, candidates, [])}


def test_the_roster_is_read_once_and_only_for_a_turn_with_an_at_sign() -> None:
    """D5: a plain trigger leaves the registry unread; a trigger with an @ reads the roster once for both readers."""
    callsigns = _CountingCallsigns()
    room = ["tucker1", "obrien1", "bones1"]
    plain = _mentioned(callsigns, "Tucker: loop B is warm, O'Brien", room)
    assert plain == {"tucker1": False, "obrien1": False, "bones1": False}
    assert callsigns.reads == 0
    named = _mentioned(callsigns, "@O'Brien @Tucker hi", room)
    assert named == {"tucker1": True, "obrien1": True, "bones1": False}
    assert callsigns.reads == 1


def test_a_multi_word_name_does_not_also_mention_its_first_word() -> None:
    """D4: with a member called "Number" beside Number One, "@Number One" mentions only Number One (the leading run
    reads by the same vocabulary as the scan)."""
    callsigns = _CountingCallsigns()
    callsigns.inner.set_callsign("diagnostician", "Number")
    assert _mentioned(callsigns, "@Number One what is the plan?", ["bones1", "one1"]) == {
        "bones1": False, "one1": True,
    }


def test_a_failed_roster_read_keeps_reading_word_mentions() -> None:
    """D5: Tier-2: a raising roster read gives no vocabulary, and @Tucker is still read."""
    callsigns = _CountingCallsigns(fail=True)
    assert _mentioned(callsigns, "@Tucker hi", ["bones1", "tucker1"]) == {"bones1": False, "tucker1": True}
