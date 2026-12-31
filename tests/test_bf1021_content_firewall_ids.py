"""BF-1021 (#1954): the Ward Room content firewall counts only hex ids that hold a letter, and the Captain's posts pass unscanned.

On 2026-11-29 a Captain's reply in a DM thread cited two six-digit EventLog row ids and was stored with the
``[UNVERIFIED -- ungrounded_hex_ids]`` label (the stored dash is U+2014). The firewall's id pattern matched decimal
numbers, and the author id ``captain`` holds no trust record, so it was scanned at the prior.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import aiosqlite
import pytest

from probos.config import FirewallConfig
from probos.events import EventType
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.messages import MessageStore

#: Two EventLog row ids, cited as the Captain's post of 2026-11-29 cited them: six-digit decimal integers.
EVENTLOG_CITATION = "EventLog rows 417153 and 417158 record both restarts."
#: Two invented hex fragments: the shape BF-204 and AD-529 exist to catch.
INVENTED = "Episodes 3fa9c2d1 and b77e04aa show the same drift."
#: A reply citing two EventLog rows, a thread and a post, none of them in the thread context.
CAPTAIN_REPLY = "EventLog rows 417153 and 417158 are the source; see thread ac5c306b and post 964fa671."
#: The label ``MessageStore.create_post`` puts before a flagged body (messages.py writes the dash itself).
LABEL = "[UNVERIFIED \u2014 "

_SCHEMA = """
    CREATE TABLE threads (
        id TEXT PRIMARY KEY, locked INTEGER DEFAULT 0,
        channel_id TEXT, reply_count INTEGER DEFAULT 0,
        last_activity REAL DEFAULT 0
    );
    CREATE TABLE posts (
        id TEXT PRIMARY KEY, thread_id TEXT, parent_id TEXT,
        author_id TEXT, body TEXT, created_at REAL,
        author_callsign TEXT DEFAULT '', origin_ref TEXT
    );
    CREATE TABLE credibility (
        agent_id TEXT PRIMARY KEY, total_posts INTEGER DEFAULT 0,
        restrictions TEXT NOT NULL DEFAULT '[]'
    );
"""


def _firewall(trust: float = 0.5, emit: MagicMock | None = None) -> ContentFirewall:
    """The firewall with the default ``FirewallConfig``, over a trust network that gives every author *trust*.

    0.5 is what ``TrustNetwork.get_score`` gives an id with no record at the default Beta(2, 2) prior: the Captain's case."""
    network = MagicMock()
    network.get_score = MagicMock(return_value=trust)
    return ContentFirewall(
        trust_network=network,
        emit_event_fn=emit if emit is not None else MagicMock(),
        config=FirewallConfig(),
    )


async def _post(author_id: str, body: str) -> tuple[str, str, list[tuple[str, dict]]]:
    """Post *body* as *author_id* through ``MessageStore.create_post`` with a real firewall, wired as ``startup/finalize.py`` wires it.

    Returns the body ``create_post`` returned, the body the posts table holds, and each event the firewall emitted as (type, payload)."""
    emit = MagicMock()
    db = await aiosqlite.connect(":memory:")
    try:
        await db.executescript(_SCHEMA)
        await db.execute("INSERT INTO threads (id, locked, channel_id) VALUES ('t1', 0, 'ch1')")
        await db.commit()
        store = MessageStore(db=db, emit_fn=MagicMock())
        store.set_content_firewall(_firewall(emit=emit))
        with patch("probos.ward_room.threads.check_peer_similarity", new_callable=AsyncMock, return_value=[]):
            post = await store.create_post("t1", author_id, body)
        async with db.execute("SELECT body FROM posts WHERE id = ?", (post.id,)) as cursor:
            (stored,) = await cursor.fetchone()
    finally:
        await db.close()
    return post.body, stored, [(c.args[0], c.args[1]) for c in emit.call_args_list]


class TestTheIdRule:
    """An id is a whole word of six or more hex characters with at least one letter a-f (``output_grounding.cited_ids``)."""

    def test_two_decimal_eventlog_row_ids_are_not_ids(self):
        result = _firewall().scan_post("agent-1", EVENTLOG_CITATION)
        assert (result.flagged, result.reasons) == (False, [])

    def test_two_invented_hex_fragments_are_flagged(self):
        result = _firewall().scan_post("agent-1", INVENTED)
        assert (result.flagged, result.reasons, result.severity) == (True, ["ungrounded_hex_ids"], "low")

    def test_a_digit_only_uuid_group_does_not_count_toward_the_threshold(self):
        # 80593080 is the first group of a live channel id in BF-922's live grounding cases; with no letter it is not
        # counted, so one id remains and the threshold of two is not reached.
        result = _firewall().scan_post("agent-1", "Channel 80593080 and post 8a66bf93 are open.")
        assert result.flagged is False

    def test_one_invented_id_repeated_is_counted_once(self):
        result = _firewall().scan_post("agent-1", "Episode 3fa9c2d1 matches episode 3fa9c2d1.")
        assert result.flagged is False

    def test_ids_inside_the_uuids_the_thread_context_holds_are_grounded(self):
        context = "Episodes 3fa9c2d1-7a0b-4c1d-9e2a-05b2bd92121b and b77e04aa-0c1d-4e2f-8a3b-1c2d3e4f5a6b were stored."
        result = _firewall().scan_post("agent-1", INVENTED, thread_context=context)
        assert result.flagged is False


class TestTheCaptainsPosts:
    """The author id ``captain`` passes unscanned; every other author id is scanned by trust as before."""

    @pytest.mark.parametrize("trust", [0.1, 0.5])
    def test_the_captains_post_passes_unscanned(self, trust):
        result = _firewall(trust=trust).scan_post("captain", CAPTAIN_REPLY)
        assert (result.flagged, result.reasons, result.severity) == (False, [], "none")

    def test_the_same_post_by_an_agent_is_flagged(self):
        result = _firewall().scan_post("agent-1", CAPTAIN_REPLY)
        assert (result.flagged, result.reasons, result.severity) == (
            True, ["ungrounded_hex_ids", "phantom_thread_ref"], "medium",
        )

    @pytest.mark.parametrize("author_id", ["Captain", " captain", "captain-ab12cd34"])
    def test_only_the_exact_captain_author_id_passes_unscanned(self, author_id):
        result = _firewall().scan_post(author_id, CAPTAIN_REPLY)
        assert result.flagged is True


class TestThroughTheStore:
    """``MessageStore.create_post`` with a real firewall: the stored body and the flag record follow the scan."""

    @pytest.mark.asyncio
    async def test_the_captains_post_is_stored_as_written_and_no_flag_is_recorded(self):
        returned, stored, emitted = await _post("captain", CAPTAIN_REPLY)
        assert (returned, stored, emitted) == (CAPTAIN_REPLY, CAPTAIN_REPLY, [])

    @pytest.mark.asyncio
    async def test_an_agents_post_citing_eventlog_rows_is_stored_as_written(self):
        returned, stored, emitted = await _post("agent-1", EVENTLOG_CITATION)
        assert (returned, stored, emitted) == (EVENTLOG_CITATION, EVENTLOG_CITATION, [])

    @pytest.mark.asyncio
    async def test_an_agents_post_with_invented_ids_is_labelled_and_its_flag_recorded(self):
        returned, stored, emitted = await _post("agent-1", INVENTED)
        assert stored == returned == LABEL + "ungrounded_hex_ids] " + INVENTED
        assert [event_type for event_type, _ in emitted] == [EventType.CONTENT_CONTAGION_FLAGGED.value]
        assert (emitted[0][1]["agent_id"], emitted[0][1]["reasons"]) == ("agent-1", ["ungrounded_hex_ids"])
