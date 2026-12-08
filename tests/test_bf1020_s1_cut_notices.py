"""BF-1020 S1 (#1931): Ward Room text the proactive context shows cut says that it is cut.

A real WardRoomService on tmp_path holds the posts; the proactive loop builds the context from it, and the
agent's renderers print what the crew member reads. A notice names no id, so quoting it trips neither the content
firewall nor BF-922's output gate. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.config import FirewallConfig
from probos.crew_profile import Rank
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent
from probos.ward_room import WardRoomService
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.cut_notice import (
    ACTIVITY_SHOWN_CHARS,
    SELF_POST_PREVIEW_CHARS,
    activity_text,
    preview_cut_notice,
)

REF = "1a2b3c4d-0000-4000-8000-000000000001"
PREVIEW_NOTICE = "[preview: 150 of 600 characters of your post; the rest is not shown here.]"


def _cut(shown: int, total: int, kind: str) -> str:
    return f"[cut: {shown:,} of {total:,} characters of this {kind}; the rest is not shown here.]"


async def _ward_room(tmp_path: Any) -> WardRoomService:
    svc = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await svc.start()
    return svc


async def _channel(svc: WardRoomService, *, name: str = "", department: str = "") -> Any:
    for channel in await svc.list_channels():
        if (name and channel.name == name) or (department and channel.department == department):
            return channel
    raise AssertionError(f"the Ward Room made no channel {name or department}")


def _context_loop(rt: Any) -> ProactiveCognitiveLoop:
    """The loop as tests/test_proactive.py builds it to call _gather_context."""
    loop = ProactiveCognitiveLoop.__new__(ProactiveCognitiveLoop)
    loop._cooldown = 300
    loop._agent_cooldowns = {}
    loop._circuit_breaker = CognitiveCircuitBreaker()
    loop._llm_status = "operational"
    loop._llm_failure_count = 0
    loop._runtime = rt
    return loop


def _runtime(svc: WardRoomService) -> Any:
    rt = MagicMock(spec=ProbOSRuntime)
    rt.episodic_memory = None
    rt.bridge_alerts = None
    rt.event_log = None
    rt.ontology = None
    rt.ward_room = svc
    rt.ward_room_router = None
    return rt


def _engineer() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "eng-1"
    agent.agent_type = "builder"
    return agent


def _monitoring() -> dict[str, Any]:
    return {
        "recent_posts": [
            {"body": "a" * 150, "age": "5m", "cut_notice": PREVIEW_NOTICE},
            {"body": "whole post", "age": "9m", "cut_notice": ""},
        ],
    }


class TestActivityText:
    def test_a_whole_thread_shows_title_and_body_with_no_notice(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": "T", "body": "short", "title_chars": 1, "body_chars": 5}
        assert activity_text(item) == "[1a2b3c4d] T\nshort"

    def test_a_reply_that_fits_exactly_has_no_notice(self) -> None:
        item = {"type": "reply", "post_id": REF, "body": "x" * 500, "body_chars": 500}
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500

    def test_a_reply_one_character_longer_than_shown_states_the_counts(self) -> None:
        item = {"type": "reply", "post_id": REF, "body": "x" * 500, "body_chars": 501}
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500 + "\n" + _cut(500, 501, "post")

    def test_a_thread_counts_title_newline_and_body(self) -> None:
        item = {
            "type": "thread", "post_id": REF, "title": "Counts", "body": "y" * 500,
            "title_chars": 6, "body_chars": 3402,
        }
        shown = ("Counts\n" + "y" * 500)[:ACTIVITY_SHOWN_CHARS]
        assert activity_text(item) == f"[1a2b3c4d] {shown}\n" + _cut(500, 6 + 1 + 3402, "thread")

    def test_a_title_only_thread_needs_no_body_count(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": "t" * 200, "body": "", "title_chars": 600}
        assert activity_text(item) == "[1a2b3c4d] " + "t" * 200 + "\n" + _cut(200, 600, "thread")

    def test_an_item_with_no_id_has_the_notice_and_no_mark(self) -> None:
        item = {"type": "reply", "body": "z" * 500, "body_chars": 900}
        assert activity_text(item) == "z" * 500 + "\n" + _cut(500, 900, "post")

    def test_an_item_with_id_but_no_post_id_key_shows_the_id(self) -> None:
        item = {"type": "reply", "id": REF, "body": "ok", "body_chars": 2}
        assert activity_text(item) == "[1a2b3c4d] ok"

    @pytest.mark.parametrize("post_id", [None, ""])
    def test_an_empty_post_id_gives_no_mark_even_with_an_id_as_before(self, post_id: Any) -> None:
        item = {"type": "reply", "post_id": post_id, "id": REF, "body": "ok", "body_chars": 2}
        assert activity_text(item) == "ok"

    @pytest.mark.parametrize("count", [None, "900", 499])
    def test_a_body_count_that_is_missing_not_an_int_or_short_gives_no_notice(self, count: Any) -> None:
        item: dict[str, Any] = {"type": "reply", "post_id": REF, "body": "x" * 500}
        if count is not None:
            item["body_chars"] = count
        assert activity_text(item) == "[1a2b3c4d] " + "x" * 500

    def test_a_title_count_below_the_title_gives_no_notice(self) -> None:
        item = {
            "type": "thread", "post_id": REF, "title": "abc", "body": "y" * 500,
            "title_chars": 1, "body_chars": 1000,
        }
        assert activity_text(item) == "[1a2b3c4d] " + ("abc\n" + "y" * 500)[:500]

    def test_a_title_that_is_not_a_str_counts_as_empty(self) -> None:
        item = {"type": "thread", "post_id": REF, "title": 42, "body": "b", "body_chars": 1}
        assert activity_text(item) == "[1a2b3c4d] b"


class TestPreviewCutNotice:
    def test_a_cut_preview_states_the_counts(self) -> None:
        assert preview_cut_notice("a" * 150, 600) == PREVIEW_NOTICE

    def test_a_whole_post_has_no_notice(self) -> None:
        assert preview_cut_notice("abc", 3) == ""

    @pytest.mark.parametrize("total", [None, -1, True])
    def test_a_total_that_is_not_an_int_of_0_or_more_gives_no_notice(self, total: Any) -> None:
        assert preview_cut_notice("a" * 200, total) == ""


class TestNoticeBounds:
    @pytest.mark.parametrize("total", [501, 4_023, 99_999_999])
    def test_a_notice_cites_no_id_and_holds_no_hex_run(self, total: int) -> None:
        notices = [
            activity_text({"type": kind, "post_id": REF, "body": "x" * 500, "body_chars": total}).splitlines()[-1]
            for kind in ("thread", "reply")
        ]
        notices.append(preview_cut_notice("a" * 150, total))
        for notice in notices:
            assert notice.startswith(("[cut: ", "[preview: "))
            # BF-922's own extractors: quoting the notice adds no id for the output gate or the firewall to ground.
            assert (cited_ids(notice), shown_hex_runs(notice)) == ((), ())

    def test_the_longest_notices_for_a_count_under_100_million_are_79_and_81_characters(self) -> None:
        item = {"type": "thread", "post_id": REF, "body": "x" * 500, "body_chars": 99_999_999}
        assert len(activity_text(item).splitlines()[-1]) == 79
        assert len(preview_cut_notice("a" * 150, 99_999_999)) == 81


@pytest.mark.asyncio
async def test_recent_activity_items_carry_whole_lengths_and_keep_their_cuts(tmp_path: Any) -> None:
    svc = await _ward_room(tmp_path)
    try:
        channel = await _channel(svc, department="engineering")
        thread = await svc.create_thread(
            channel_id=channel.id, author_id="agent-aaa", title="T" * 250, body="B" * 600,
            author_callsign="Cortez",
        )
        reply = await svc.create_post(
            thread_id=thread.id, author_id="agent-bbb", body="R" * 700, author_callsign="Lynx",
        )
        activity = await svc.get_recent_activity(channel.id, since=0.0, limit=10)
    finally:
        await svc.stop()
    items = {item["post_id"]: item for item in activity}
    opened = items[thread.id]
    assert (len(opened["title"]), opened["title_chars"]) == (200, 250)
    assert (len(opened["body"]), opened["body_chars"]) == (500, 600)
    replied = items[reply.id]
    assert (len(replied["body"]), replied["body_chars"]) == (500, 700)
    assert "title_chars" not in replied


@pytest.mark.asyncio
async def test_long_posts_reach_the_proactive_context_and_its_renderer_with_their_cut_notice(tmp_path: Any) -> None:
    title = "Episode counts by date"
    long_body = "".join(f"row {i:04d} | count {i * 7}\n" for i in range(400))[:4000]
    assert (len(title), len(long_body)) == (22, 4000)
    svc = await _ward_room(tmp_path)
    try:
        engineering = await _channel(svc, department="engineering")
        all_hands = await _channel(svc, name="All Hands")
        recreation = await _channel(svc, name="Recreation")
        captain = await svc.create_thread(
            channel_id=engineering.id, author_id="captain-1", title=title, body=long_body,
            author_callsign="Captain",
        )
        short = await svc.create_post(
            thread_id=captain.id, author_id="agent-bbb", body="Acknowledged, Captain.", author_callsign="Chapel",
        )
        briefing = await svc.create_thread(
            channel_id=all_hands.id, author_id="agent-ccc", title="Briefing", body="Short.",
            author_callsign="Reyes",
        )
        long_reply = await svc.create_post(
            thread_id=briefing.id, author_id="agent-ccc", body="status " * 200, author_callsign="Reyes",
        )
        chess = await svc.create_thread(
            channel_id=recreation.id, author_id="agent-ddd", title="Chess", body="move " * 300,
            author_callsign="Nova",
        )
        context = await _context_loop(_runtime(svc))._gather_context(_engineer(), trust_score=0.7)
    finally:
        await svc.stop()

    items = {item["post_id"]: item for item in context["ward_room_activity"]}
    captain_notice = _cut(500, 22 + 1 + 4000, "thread")
    assert items[captain.id]["body"] == (
        f"[{captain.id[:8]}] " + (title + "\n" + long_body)[:ACTIVITY_SHOWN_CHARS] + "\n" + captain_notice
    )
    assert items[short.id]["body"] == f"[{short.id[:8]}] Acknowledged, Captain."
    assert items[long_reply.id]["channel"] == "All Hands"
    assert items[long_reply.id]["body"] == (
        f"[{long_reply.id[:8]}] " + ("status " * 200)[:500] + "\n" + _cut(500, 1400, "post")
    )
    assert items[chess.id]["channel"] == "Recreation"
    assert items[chess.id]["body"] == (
        f"[{chess.id[:8]}] " + ("Chess\n" + "move " * 300)[:500] + "\n" + _cut(500, 1506, "thread")
    )
    rendered = CognitiveAgent.__new__(CognitiveAgent)._sensorium_situation_ward_room_activity(
        {"_context_parts": context},
    )
    assert captain_notice in rendered.splitlines()


@pytest.mark.asyncio
async def test_a_reply_quoting_a_cut_notice_is_stored_unflagged_by_the_content_firewall(tmp_path: Any) -> None:
    title = "Hull survey"
    body = "plate " * 700
    svc = await _ward_room(tmp_path)
    try:
        engineering = await _channel(svc, department="engineering")
        thread = await svc.create_thread(
            channel_id=engineering.id, author_id="captain-1", title=title, body=body, author_callsign="Captain",
        )
        context = await _context_loop(_runtime(svc))._gather_context(_engineer(), trust_score=0.7)
        items = {item["post_id"]: item for item in context["ward_room_activity"]}
        notice = items[thread.id]["body"].splitlines()[-1]
        assert notice == _cut(500, len(title) + 1 + len(body), "thread")
        # The default firewall over a crew member below scan_trust_threshold (0.65), wired as startup/finalize.py wires it.
        trust = MagicMock()
        trust.get_score = MagicMock(return_value=0.55)
        firewall = ContentFirewall(trust_network=trust, emit_event_fn=MagicMock(), config=FirewallConfig())
        svc._messages.set_content_firewall(firewall)
        svc._threads.set_content_firewall(firewall)
        quoting = f"I read only part of it: {notice}"
        quoted = await svc.create_post(
            thread_id=thread.id, author_id="agent-eng", body=quoting, author_callsign="LaForge",
        )
        # Control: the round-1 wording ("thread <id8>") quoted the same way is flagged, so the firewall is live here.
        naming = f"The rest of thread {thread.id[:8]} is not shown."
        named = await svc.create_post(
            thread_id=thread.id, author_id="agent-eng", body=naming, author_callsign="LaForge",
        )
    finally:
        await svc.stop()
    assert quoted.body == quoting
    assert named.body == f"[UNVERIFIED \u2014 phantom_thread_ref] {naming}"


@pytest.mark.asyncio
async def test_own_long_posts_reach_self_monitoring_as_previews_that_say_so(tmp_path: Any) -> None:
    svc = await _ward_room(tmp_path)
    try:
        all_hands = await _channel(svc, name="All Hands")
        thread = await svc.create_thread(
            channel_id=all_hands.id, author_id="agent-zzz", title="Rounds", body="Report.", author_callsign="Ogawa",
        )
        await svc.create_post(thread_id=thread.id, author_id="agent-1", body="alpha " * 100, author_callsign="Bones")
        await svc.create_post(thread_id=thread.id, author_id="agent-1", body="bravo " * 100, author_callsign="Bones")
        trust = MagicMock()
        trust.get_score = MagicMock(return_value=0.55)
        rt = SimpleNamespace(
            ward_room=svc, episodic_memory=None, _records_store=None, _lifecycle_state="warm_boot",
            _start_time_wall=time.time() - 7200, trust_network=trust,
        )
        agent = SimpleNamespace(
            id="agent-1", agent_type="medical_agent", callsign="Bones", rank=Rank.LIEUTENANT,
            department="medical", sovereign_id="agent-1",
        )
        loop = ProactiveCognitiveLoop(interval=120.0, cooldown=300.0)
        monitoring = await loop._build_self_monitoring_context(agent, "Bones", rt)
    finally:
        await svc.stop()

    previews = {p["body"]: p for p in monitoring["recent_posts"]}
    for word in ("alpha ", "bravo "):
        assert previews[(word * 100)[:SELF_POST_PREVIEW_CHARS]]["cut_notice"] == PREVIEW_NOTICE
    # The score reads the previews alone: two posts with no word in common score 0.0.
    assert monitoring["self_similarity"] == 0.0


def test_the_sensorium_prints_a_preview_notice_after_its_preview() -> None:
    sensed = CognitiveAgent.__new__(CognitiveAgent)._sensorium_ext_self_monitoring(
        {"_context_parts": {"self_monitoring": _monitoring()}},
    )
    lines = sensed.splitlines()
    assert "  - [5m ago] " + "a" * 150 + " " + PREVIEW_NOTICE in lines
    assert "  - [9m ago] whole post" in lines


@pytest.mark.asyncio
async def test_the_proactive_think_prompt_prints_a_preview_notice_after_its_preview() -> None:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent._recent_post_count = 0
    agent._temporal_context = None
    agent._build_temporal_context = lambda: ""
    agent._format_memory_section = lambda memories: ["(memories)"]
    prompt = await agent._build_user_message({
        "intent": "proactive_think",
        "params": {
            "context_parts": {"self_monitoring": _monitoring()},
            "trust_score": 0.65,
            "agency_level": "suggestive",
            "rank": "lieutenant",
            "duty": None,
        },
    })
    lines = prompt.splitlines()
    assert "  - [5m ago] " + "a" * 150 + " " + PREVIEW_NOTICE in lines
    assert "  - [9m ago] whole post" in lines
