"""BF-1057 (#2142) slice 1: an @mention of a callsign with an apostrophe, a space or a hyphen names that callsign.

Contract: prompts/bf-1057-registry-aware-mention-matcher.md (D1-D4). The extract_mentions cases are pure. The seam
cases run the real WardRoomService on tmp_path, the real WardRoomRouter and the real CallsignRegistry over the default
crew profiles, built as tests/test_bf1056_thread_creation_responder_cap.py builds them, with the registry bound into
the Ward Room as startup/finalize.py binds it. Five stand-ins (O'Brien, Number One, Tucker, Worf, Rahda) are subscribed
to Tucker's department channel. The intent bus stands in for IntentBus's queue arm and puts each intent in a real
AgentCognitiveQueue; the queues are not started. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive.queue import AgentCognitiveQueue
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission, Priority
from probos.ward_room.models import _MENTION_PATTERN, extract_mentions
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
_POST_EVENT = "ward_room_post_created"
# The default crew's callsigns (config/standing_orders/crew_profiles/*.yaml, line 2), written out so that the pure
# cases do not read the profiles on disk.
_CREW = (
    "Rahda", "Number One", "LaForge", "Forge", "Bones", "O'Brien", "Selar", "Troi", "Wesley", "Brahms", "Ogawa",
    "Worf", "Pulaski", "Tucker", "Dax",
)
# Callsigns that are prefixes of others, listed shortest first on purpose: the matcher orders them itself.
_NESTED = ("Jean", "Number", "O'Brien", "Jean-Luc", "Number One", "O'Brien Junior")
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py): the named members first, then the request.
_WORK_NOTICE = (
    "@O'Brien @Tucker Worf asks operations for work with event_log_query: \"Relay log\". Reason: audit. "
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_STARTED: list[Any] = []


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien check the relays", ["O"]),
    ("@Number One status?", ["Number"]),
    ("@Forge and @LaForge", ["Forge", "LaForge"]),
    ("@Tucker's report", ["Tucker"]),
    ("No mentions here", []),
    ("x @ y", []),
])
def test_without_known_callsigns_the_word_reading_is_unchanged(text: str, expected: list[str]) -> None:
    """D2: no vocabulary, or an empty one of any form (a list, an iterator, a generator), reads @word exactly as before
    BF-1057."""
    assert _MENTION_PATTERN.findall(text) == expected  # premise: the reading before BF-1057
    assert extract_mentions(text) == expected
    assert extract_mentions(text, known_callsigns=None) == expected
    assert extract_mentions(text, known_callsigns=[]) == expected
    assert extract_mentions(text, known_callsigns=iter([])) == expected
    assert extract_mentions(text, known_callsigns=(name for name in ())) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@O'Brien check the relays", ["O'Brien"]),  # an apostrophe
    ("@Number One status?", ["Number One"]),  # a space
    ("@o'brien and @NUMBER ONE", ["o'brien", "NUMBER ONE"]),  # any case, returned as written
    ("@Tucker's report", ["Tucker"]),  # a possessive after a one-word callsign
    ("@O'Brien's report", ["O'Brien"]),  # a possessive after an apostrophe callsign
    ("ask @O'Brien", ["O'Brien"]),  # the end of the text
    ("@Number One.", ["Number One"]),  # punctuation
    ("@O'Brien-style relays", ["O'Brien"]),  # a hyphen after it
    ("@Number Ones are rare", ["Number"]),  # a word character after it: not the callsign
    ("@Number  One", ["Number"]),  # the callsign's own spacing only
    ("@Tuckerman ready?", ["Tuckerman"]),  # a callsign that begins a longer word
    ("@captain please", ["captain"]),  # a name the registry does not know
    ("@Picard's orders", ["Picard"]),
    ("@Forge and @LaForge", ["Forge", "LaForge"]),
    ("@Tucker and @Number One", ["Tucker", "Number One"]),  # text order
    ("@Worf @Worf", ["Worf", "Worf"]),  # repeats kept
    ("@Number One@Worf", ["Number One", "Worf"]),
    ("user@forge.example", ["forge"]),
    ("x @ y", []),
])
def test_the_crews_callsigns_are_read_whole(text: str, expected: list[str]) -> None:
    """D1 over the default crew: a callsign is read whole when a non-word character or the end follows it; else @word."""
    assert extract_mentions(text, known_callsigns=_CREW) == expected


@pytest.mark.parametrize(("text", "expected"), [
    ("@Number One status?", ["Number One"]),
    ("@Number, status?", ["Number"]),
    ("@O'Brien Junior here", ["O'Brien Junior"]),
    ("@O'Brien Juniors here", ["O'Brien"]),  # the longer one fails its boundary: the shorter callsign, not @word
    ("@Jean-Luc here", ["Jean-Luc"]),
    ("@Jean-Paul here", ["Jean"]),
])
def test_a_callsign_that_is_a_prefix_of_another_is_read_longest_first(text: str, expected: list[str]) -> None:
    """D1: longest first, whatever order the vocabulary comes in (here shortest first)."""
    assert extract_mentions(text, known_callsigns=_NESTED) == expected


@pytest.mark.parametrize(("known", "text", "expected"), [
    (["", "Worf"], "@ nobody, @Worf", ["Worf"]),  # an empty callsign is dropped, not matched at every @
    (["Dr. Crusher"], "@DrX Crusher and @Dr. Crusher", ["DrX", "Dr. Crusher"]),  # a callsign is matched literally
    (["O'Brien", "Number One"], "@O'Brien and @Number One", ["O'Brien", "Number One"]),  # the first callsign named
])
def test_the_vocabulary_is_read_literally_and_empty_names_are_dropped(
    known: list[str], text: str, expected: list[str],
) -> None:
    """D1: the vocabulary is cleaned and escaped before it is matched. It may be any iterable and is traversed once, so
    a one-shot iterator or generator over the same callsigns gives the list's reading."""
    assert extract_mentions(text, known_callsigns=known) == expected
    assert extract_mentions(text, known_callsigns=iter(known)) == expected
    assert extract_mentions(text, known_callsigns=(name for name in known)) == expected


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _crew(tmp_path: Path, *, bind: bool = True, obrien_alive: bool = True) -> SimpleNamespace:
    """The real Ward Room, router and callsign registry; five stand-ins subscribed to Tucker's department channel."""
    events: list[tuple[str, dict[str, Any]]] = []
    hebbian = MagicMock()
    hebbian.get_weight.return_value = 0.5  # format_trust rounds it
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
        hebbian_router=hebbian,
    )
    await ward_room.start()
    _STARTED.append(ward_room)

    def stand_in(agent_id: str, agent_type: str, alive: bool = True) -> SimpleNamespace:
        return SimpleNamespace(id=agent_id, agent_type=agent_type, is_alive=alive, handle_intent=AsyncMock())

    obrien = stand_in("obrien-0000000000000", "operations_officer", obrien_alive)
    number_one = stand_in("numberone-0000000000", "architect")
    tucker = stand_in("tucker-0000000000000", "training_officer")
    worf = stand_in("worf-000000000000000", "security_officer")
    rahda = stand_in("rahda-00000000000000", "data_analyst")
    agents = [obrien, number_one, tucker, worf, rahda]  # registry order
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    if bind:
        ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (D4)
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
        ward_room=ward_room, router=router, events=events, sent=sent, callsigns=callsigns, hebbian=hebbian,
        agents=agents, obrien=obrien, number_one=number_one, tucker=tucker, worf=worf, rahda=rahda, channel=channel,
    )


async def _create(
    crew: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any,
) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await crew.ward_room.create_thread(
        crew.channel.id, author_id, "Relay status", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in crew.events if name == _THREAD_EVENT]
    crew.events.clear()
    return created


def _notices(crew: SimpleNamespace) -> set[tuple[str, bool]]:
    assert {i.intent for i in crew.sent} <= {"ward_room_notification"}
    return {(i.target_agent_id, i.params["was_mentioned"]) for i in crew.sent}


@pytest.mark.parametrize(("body", "name", "member"), [
    ("@O'Brien status of your last task?", "O'Brien", "obrien"),
    ("@Number One status of your last task?", "Number One", "number_one"),
    ("@Tucker's report, please.", "Tucker", "tucker"),
])
async def test_a_captain_thread_naming_one_member_notifies_that_member_alone(
    tmp_path: Path, body: str, name: str, member: str,
) -> None:
    """The issue's acceptance across the seam: the real create_thread reads the callsign whole, and the real router's
    BF-016a rule notifies the named member alone, marked as mentioned."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", body)
    assert created["mentions"] == [name]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)  # the production entry; a creation routes at once
    assert len(crew.sent) == 1
    assert _notices(crew) == {(getattr(crew, member).id, True)}


@pytest.mark.parametrize(("body", "name", "member"), [
    ("@Number One, status of the relays?", "Number One", "number_one"),
    ("@Number, status of the relays?", "Number", "rahda"),
])
async def test_a_callsign_that_is_a_prefix_of_another_names_the_one_written(
    tmp_path: Path, body: str, name: str, member: str,
) -> None:
    """D1 across the seam: with Rahda renamed Number, a prefix of Number One, each name notifies its own member."""
    crew = await _crew(tmp_path)
    crew.callsigns.set_callsign("data_analyst", "Number")
    created = await _create(crew, "captain", "Captain", body)
    assert created["mentions"] == [name]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 1
    assert _notices(crew) == {(getattr(crew, member).id, True)}


async def test_an_unknown_name_falls_back_to_the_word_and_names_no_one(tmp_path: Path) -> None:
    """D1: a name the registry does not know is read as @word, resolves to no one, and the Captain thread routes as
    one that names no one: every subscribed member, unmarked."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "captain", "Captain", "@Picard's orders: all hands report status.")
    assert created["mentions"] == ["Picard"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 5
    assert _notices(crew) == {(a.id, False) for a in crew.agents}


async def test_an_agent_post_naming_obrien_marks_him_mentioned_and_links_him(tmp_path: Path) -> None:
    """D4, the post path: one reading of the @mentions feeds the post-created event and the AD-453 link, and the real
    router marks O'Brien mentioned; the subscribed peers are notified unmarked (agent path, find_targets_for_agent)."""
    crew = await _crew(tmp_path)
    thread = await crew.ward_room.create_thread(
        crew.channel.id, "captain", "Relay count", "Report the relay count below.", author_callsign="Captain",
    )
    crew.events.clear()  # the opening names nobody; only the post is routed
    crew.hebbian.record_interaction.reset_mock()
    await crew.ward_room.create_post(
        thread.id, crew.worf.id, "@O'Brien can you confirm the count?", author_callsign="Worf",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["O'Brien"]
    linked = {c.kwargs["target"] for c in crew.hebbian.record_interaction.call_args_list}
    assert linked == {"captain", crew.obrien.id}  # the reply link to the thread author, and the mention link
    await crew.router.route_event(_POST_EVENT, posted)  # route_event: the coalesced entry delays posts on a timer
    assert len(crew.sent) == 4
    assert _notices(crew) == {
        (crew.obrien.id, True), (crew.number_one.id, False), (crew.tucker.id, False), (crew.rahda.id, False),
    }


async def test_a_ward_room_with_no_callsign_registry_reads_words_as_before(tmp_path: Path) -> None:
    """D4: with no registry bound (as before startup/finalize.py binds it), both events read @word."""
    crew = await _crew(tmp_path, bind=False)
    created = await _create(crew, "captain", "Captain", "@O'Brien status of your last task?")
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@Number One as well, please.", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert (created["mentions"], posted["mentions"]) == (["O"], ["Number"])


async def test_a_named_member_who_is_not_alive_is_named_but_not_notified(tmp_path: Path) -> None:
    """D3: the vocabulary is every callsign the registry maps, so the payload names O'Brien; he resolves to no live
    id, and the Captain thread routes as one that names no one, to the four others. The post path reads the same
    vocabulary: a Captain post naming him names him in its event."""
    crew = await _crew(tmp_path, obrien_alive=False)
    assert crew.callsigns.resolve("O'Brien")["agent_id"] is None  # premise
    created = await _create(crew, "captain", "Captain", "@O'Brien status of your last task?")
    assert created["mentions"] == ["O'Brien"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 4
    assert _notices(crew) == {(a.id, False) for a in crew.agents if a is not crew.obrien}
    crew.events.clear()
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@O'Brien are you receiving?", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["O'Brien"]


async def test_a_work_notice_naming_obrien_gives_him_his_named_slot(tmp_path: Path) -> None:
    """AD-1347's shape (Ship's Computer author, the named members first, cap = the number named, BF-1056): both named
    members are notified and marked, and no peer takes O'Brien's slot."""
    crew = await _crew(tmp_path)
    created = await _create(crew, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
    assert (created["mentions"], created["max_responders"]) == (["O'Brien", "Tucker"], 2)
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 2
    assert _notices(crew) == {(crew.obrien.id, True), (crew.tucker.id, True)}


async def test_a_callsign_chosen_after_the_registry_is_bound_is_read_whole(tmp_path: Path) -> None:
    """D3: the vocabulary is read at each creation, so a name the naming ceremony sets after boot (set_callsign,
    AD-442) is read whole at once, by the thread path and by the post path."""
    crew = await _crew(tmp_path)
    crew.callsigns.set_callsign("security_officer", "Mister Worf")
    created = await _create(crew, "captain", "Captain", "@Mister Worf, report.")
    assert created["mentions"] == ["Mister Worf"]
    await crew.router.route_event_coalesced(_THREAD_EVENT, created)
    assert len(crew.sent) == 1
    assert _notices(crew) == {(crew.worf.id, True)}
    crew.events.clear()
    await crew.ward_room.create_post(
        created["thread_id"], "captain", "@Mister Worf, and the relay log.", author_callsign="Captain",
    )
    [posted] = [data for name, data in crew.events if name == _POST_EVENT]
    assert posted["mentions"] == ["Mister Worf"]
