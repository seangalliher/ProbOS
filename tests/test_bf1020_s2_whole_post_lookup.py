"""BF-1020 S2 (#1931): a Ward Room post read whole by id, in sections, through ward_room_lookup.

The unit tests render hand-built lookup results. The integration tests use a real WardRoomService on tmp_path, the
real QUERY operation, a real CognitiveAgent with a real SubTaskExecutor (ANALYZE and COMPOSE are stand-ins with no
model call, as in tests/test_ad1347_s4_chain_lookup.py) and the real proactive context. No LLM runs and no test waits
on the clock.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_user_prompt
from probos.cognitive.sub_tasks.query import QueryHandler, _query_ward_room_lookup
from probos.config_models.crew import WardRoomConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent
from probos.tools import read_record_tool
from probos.ward_room.content_firewall import ContentFirewall
from probos.ward_room.cut_notice import READER_LINE, activity_text, reader_line
from probos.ward_room.lookup import (
    GROUNDING_TTL_SECONDS,
    KIND_POST,
    KIND_THREAD,
    LOOKUP_AMBIGUOUS,
    LOOKUP_FOUND,
    LOOKUP_INVALID_REF,
    LOOKUP_NOT_FOUND,
    LOOKUP_REFUSED,
    LOOKUP_UNAVAILABLE,
    MAX_BODY_CHARS,
    MAX_GROUNDED_PER_READER,
    MAX_RENDER_CHARS,
    SECTION_CHARS,
    SOURCE_ARCHIVE,
    SOURCE_LIVE,
    LookupCandidate,
    LookupGrounding,
    LookupMatch,
    LookupPost,
    LookupResult,
    lookup_grounding,
    parse_offset,
    render_lookup,
)
from probos.ward_room.service import WardRoomService

FORGE = "forge-1"  # Engineering member
LAFORGE = "laforge-1"  # Engineering member
CHAPEL = "chapel-1"  # Medical member only
ENGINEER = "eng-1"  # the proactive agent; the test that uses it subscribes it to Engineering
POST_ID = "abcdef01-0000-4000-8000-000000000001"
THREAD_ID = "abcdef02-0000-4000-8000-000000000002"
STOP = "[The lookup's text stops here at its size limit; the rest is not shown.]"
INCOMPLETE = "The search stopped at a size limit or an unreadable record, so another matching record may exist."
PREVIEWS = (
    f"Each reply shows up to {MAX_BODY_CHARS} characters, and one that ends with ... is cut. Look up the id in its "
    "brackets to read it whole."
)
_SPEC = SubTaskSpec(sub_task_type=SubTaskType.QUERY, name="lookup", context_keys=("ward_room_lookup",))


def _more(start: int, end: int, total: int, what: str = "post") -> str:
    return (
        f"[Characters {start} to {end} of {total} of this {what}. More follows: to read the next section, look it "
        f"up again with ward_room_lookup_offset {end}.]"
    )


def _end(start: int, end: int, total: int, what: str = "post") -> str:
    return f"[Characters {start} to {end} of {total} of this {what}; this section reaches its end.]"


def _marked(count: int) -> str:
    """``count`` characters in which each 7-character run names its own position, so sections are told apart."""
    return "".join(f"({i:05d})" for i in range(count // 7 + 1))[:count]


def _post(
    body: str, *, post_id: str = POST_ID, callsign: str = "LaForge", deleted: bool = False, reason: str = "",
) -> LookupPost:
    return LookupPost(
        post_id=post_id, author_id=LAFORGE, author_callsign=callsign, body=body, created_at=1765000000.0,
        deleted=deleted, delete_reason=reason,
    )


def _found(candidate: LookupCandidate, *, complete: bool = True) -> LookupResult:
    ref = candidate.matched_post_id[:8] or candidate.thread_id[:8]
    return LookupResult(LOOKUP_FOUND, ref, (LookupMatch(candidate=candidate, channel_name="Engineering"),), complete)


def _post_result(post: LookupPost) -> LookupResult:
    return _found(LookupCandidate(
        kind=KIND_POST, source=SOURCE_LIVE, thread_id=THREAD_ID, channel_id="eng", title="Coolant",
        author_id=FORGE, author_callsign="Forge", body="opening", created_at=1765000000.0, posts=(post,),
        participants=frozenset({FORGE, LAFORGE}), post_count=1, matched_post_id=post.post_id,
    ))


def _thread_result(
    body: str, posts: tuple[LookupPost, ...], post_count: int, *, complete: bool = True,
) -> LookupResult:
    return _found(LookupCandidate(
        kind=KIND_THREAD, source=SOURCE_LIVE, thread_id=THREAD_ID, channel_id="eng", title="Coolant",
        author_id=FORGE, author_callsign="Forge", body=body, created_at=1765000000.0, posts=posts,
        participants=frozenset({FORGE, LAFORGE}), post_count=post_count,
    ), complete=complete)


class _Runtime:
    """The one runtime attribute ``QueryHandler`` reads for this operation."""

    def __init__(self, ward_room: Any) -> None:
        self.ward_room = ward_room


class _Analysis:
    """ANALYZE's JSON answer, with no model call."""

    def __init__(self, result: dict) -> None:
        self._result = result

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name=spec.name, result=dict(self._result), success=True)


class _Compose:
    """Records the COMPOSE user prompt the real builder makes from the context it is given; answers ``output``."""

    def __init__(self, output: str = "Acknowledged.") -> None:
        self.prompts: list[str] = []
        self._output = output

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.prompts.append(_build_user_prompt(context, prior_results))
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name, result={"output": self._output}, success=True,
        )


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


def _proactive_runtime(svc: Any) -> Any:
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
    agent.id = ENGINEER
    agent.agent_type = "builder"
    return agent


_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


async def _ward_room(tmp_path: Path) -> Any:
    """A started service: FORGE and LAFORGE in Engineering, CHAPEL in Medical (AD-621 memberships)."""
    started = WardRoomService(db_path=str(tmp_path / "wr.db"))
    await started.start()
    _STARTED.append(started)
    engineering = await started.get_channel_by_department("engineering")
    medical = await started.get_channel_by_department("medical")
    for agent_id in (FORGE, LAFORGE):
        await started.subscribe(agent_id, engineering.id)
    await started.subscribe(CHAPEL, medical.id)
    return started


LABEL = "[UNVERIFIED \u2014 "  # the firewall's label at the start of a flagged body (content_firewall._UNVERIFIED_LABEL)
LOCAL = "Compare with aa11bb22 and cc33dd44."  # two ids the destination's own context holds


class _Trust:
    """The one trust call the firewall makes: every author at 0.5, below scan_trust_threshold (0.65), so posts are scanned."""

    def get_score(self, agent_id: str) -> float:
        return 0.5


async def _firewalled(tmp_path: Path) -> Any:
    """``_ward_room`` with the content firewall wired as startup/finalize.py wires it."""
    wr = await _ward_room(tmp_path)
    firewall = ContentFirewall(trust_network=_Trust())
    wr._messages.set_content_firewall(firewall)
    wr._threads.set_content_firewall(firewall)
    return wr


async def _source_with_replies(wr: Any) -> tuple[Any, list[Any]]:
    """A thread in Engineering and two replies by LaForge whose 8-character marks are ids to BF-922.

    An all-digit mark is not an id (``cited_ids``), so a reply with one is not among the two returned.
    """
    engineering = await wr.get_channel_by_department("engineering")
    source = await wr.create_thread(
        engineering.id, LAFORGE, "Coolant audit", "Loop readings follow.", author_callsign="LaForge",
    )
    readings: list[Any] = []
    for n in range(1, 13):
        post = await wr.create_post(source.id, LAFORGE, f"Loop {n} reads {40 + n} C.", author_callsign="LaForge")
        if cited_ids(post.id[:8]) == (post.id[:8],):
            readings.append(post)
        if len(readings) == 2:
            break
    assert len(readings) == 2, "premise: two replies whose marks are ids"
    return source, readings


_VALID = [
    (None, 0), ("", 0), ("  ", 0), (0, 0), (4000, 4000), ("4000", 4000), (" 8000 ", 8000), (4000.0, 4000),
    (999_999_999, 999_999_999),
]
_REFUSED = [-1, True, False, 4000.5, "abc", "-4", "1e3", 1_000_000_000, [4000]]


@pytest.mark.parametrize(("raw", "expected"), _VALID)
def test_parse_offset_reads_a_whole_number_as_read_record_does(raw: object, expected: int) -> None:
    assert parse_offset(raw) == expected
    assert read_record_tool._parse_offset(raw) == expected


@pytest.mark.parametrize("raw", _REFUSED)
def test_parse_offset_refuses_anything_else_as_read_record_does(raw: object) -> None:
    assert parse_offset(raw) is None
    assert read_record_tool._parse_offset(raw) is None


def test_the_section_size_is_read_records() -> None:
    assert SECTION_CHARS == read_record_tool.SECTION_CHARS == 4000


def test_a_post_within_one_section_is_shown_whole_as_stored() -> None:
    body = "Line one.\n\n  Indented line two.\n" + "z" * 2968
    assert len(body) == 3000
    lines = render_lookup(_post_result(_post(body))).split("\n")
    start = lines.index("[All 3000 characters of this post follow.]")
    assert "\n".join(lines[start + 1:]) == body
    assert lines[start - 1].startswith("From LaForge at ")


def test_a_long_post_reads_in_sections_that_name_the_next_offset() -> None:
    body = _marked(10000)
    result = _post_result(_post(body))
    sections = []
    for offset, place in ((0, _more(0, 4000, 10000)), (4000, _more(4000, 8000, 10000)), (8000, _end(8000, 10000, 10000))):
        head, _, section = render_lookup(result, offset).partition(place + "\n")
        assert head and section, offset
        sections.append(section)
    assert "".join(sections) == body
    assert "[Characters 5 to 4005 of 10000 of this post." in render_lookup(result, 5)


@pytest.mark.parametrize("offset", [10000, 10001])
def test_an_offset_at_or_past_the_end_shows_no_text_and_says_so(offset: int) -> None:
    body = _marked(10000)
    text = render_lookup(_post_result(_post(body)), offset)
    assert text.endswith(
        f"[ward_room_lookup_offset {offset} is at or past the end of this post (10000 characters), so no text is "
        "shown. Leave ward_room_lookup_offset out to read from the start.]"
    )
    assert body[:7] not in text


def test_an_offset_that_is_not_a_whole_number_reads_from_the_start_and_says_so() -> None:
    body = _marked(5000)
    lines = render_lookup(_post_result(_post(body)), None).split("\n")
    at = lines.index("[ward_room_lookup_offset must be a whole number of 0 or more, so this reads from the start.]")
    assert lines[at + 1] == _more(0, 4000, 5000)
    assert lines[at + 2] == body[:4000]


@pytest.mark.parametrize("offset", [0, 4000])
def test_an_empty_body_says_it_has_no_text(offset: int) -> None:
    assert render_lookup(_post_result(_post("")), offset).endswith("\n[This post has no text.]")


def test_a_deleted_post_shows_its_flag_and_no_section() -> None:
    text = render_lookup(_post_result(_post("The removed words.", deleted=True, reason="moderated")), 0)
    assert text.endswith(": [deleted: moderated]")
    assert "The removed words." not in text and "characters of this post" not in text


def test_a_thread_lists_marked_reply_previews_from_the_start_only() -> None:
    opening = _marked(5000)
    replies = (
        _post("short reply", post_id="aa000001-0000-4000-8000-000000000001"),
        _post("r" * 600, post_id="aa000002-0000-4000-8000-000000000002", callsign="Chapel"),
    )
    first = render_lookup(_thread_result(opening, replies, 5), 0).split("\n")
    opened = next(i for i, line in enumerate(first) if line.startswith("Opened by Forge at "))
    assert first[opened + 1] == _more(0, 4000, 5000, "thread's opening post")
    assert first[opened + 2] == opening[:4000]
    assert first[opened + 3:opened + 5] == ["5 replies; the last 2:", PREVIEWS]
    assert first[opened + 5].startswith("- [aa000001] LaForge at ") and first[opened + 5].endswith(": short reply")
    assert first[opened + 6].startswith("- [aa000002] Chapel at ")
    assert first[opened + 6].endswith(": " + "r" * (MAX_BODY_CHARS - 3) + "...")

    later = render_lookup(_thread_result(opening, replies, 5), 4000)
    assert later.endswith(
        _end(4000, 5000, 5000, "thread's opening post") + "\n" + opening[4000:]
        + "\n5 replies; they are listed when this thread is looked up from the start."
    )
    assert "[aa000001]" not in later


@pytest.mark.parametrize("complete", [True, False])
def test_text_over_the_render_cap_ends_with_the_stop_line(complete: bool) -> None:
    replies = tuple(
        _post("p" * 600, post_id=f"bb{n:06d}-0000-4000-8000-000000000000", callsign="C" * 900) for n in range(12)
    )
    text = render_lookup(_thread_result(_marked(4000), replies, 12, complete=complete), 0)
    assert len(text) <= MAX_RENDER_CHARS
    if complete:
        assert text.endswith("\n" + STOP)
    else:
        assert text.endswith("\n" + STOP + "\n" + INCOMPLETE)


def test_the_reader_line_shows_only_when_an_item_is_cut() -> None:
    cut = activity_text({"type": "reply", "post_id": POST_ID, "body": "x" * 500, "body_chars": 501})
    whole = activity_text({"type": "reply", "post_id": POST_ID, "body": "x" * 20, "body_chars": 20})
    assert reader_line([whole, cut]) == READER_LINE
    assert reader_line([whole, None, 7]) == ""
    assert reader_line([]) == ""


def test_the_reader_line_cites_no_id() -> None:
    # BF-922's own extractors: quoting the line adds no id for the output gate or the content firewall to ground.
    assert (cited_ids(READER_LINE), shown_hex_runs(READER_LINE)) == ((), ())
    assert "thread" not in READER_LINE


def test_a_found_answer_grounds_its_ids_for_its_reader_only() -> None:
    replies = (
        _post("one", post_id="abcdef03-0000-4000-8000-000000000003"),
        _post("two", post_id="abcdef04-0000-4000-8000-000000000004"),
    )
    thread_ids = lookup_grounding(_thread_result("opening", replies, 2))
    assert thread_ids == (f"thread {THREAD_ID}", replies[0].post_id, replies[1].post_id)
    assert lookup_grounding(_post_result(_post("body"))) == (f"thread {THREAD_ID}", POST_ID)
    grounding = LookupGrounding(clock=lambda: 0.0)
    grounding.note(FORGE, thread_ids)
    assert grounding.grounding_text(FORGE) == " ".join(thread_ids)
    assert grounding.grounding_text(LAFORGE) == ""


@pytest.mark.parametrize(
    "outcome", [LOOKUP_AMBIGUOUS, LOOKUP_NOT_FOUND, LOOKUP_INVALID_REF, LOOKUP_REFUSED, LOOKUP_UNAVAILABLE],
)
def test_an_answer_that_found_no_single_record_grounds_nothing(outcome: str) -> None:
    listed = (_thread_result("opening", (), 0).matches[0], _post_result(_post("body")).matches[0])
    matches = listed if outcome == LOOKUP_AMBIGUOUS else ()
    assert lookup_grounding(LookupResult(outcome, "abcdef02", matches)) == ()


def test_lookup_grounding_forgets_after_its_window_and_holds_at_most_its_bound() -> None:
    now = [0.0]
    grounding = LookupGrounding(clock=lambda: now[0])
    grounding.note(FORGE, ("thread aaaaaaaa", "bbbbbbbb"))
    now[0] = GROUNDING_TTL_SECONDS
    assert grounding.grounding_text(FORGE) == "thread aaaaaaaa bbbbbbbb"  # at the window's edge: still held
    now[0] = GROUNDING_TTL_SECONDS + 0.001
    assert grounding.grounding_text(FORGE) == ""
    many = tuple(f"{n:08x}" for n in range(MAX_GROUNDED_PER_READER + 6))
    grounding.note(FORGE, many)
    assert grounding.grounding_text(FORGE) == " ".join(many[6:])


async def test_a_long_post_is_read_whole_in_sections_by_the_crew_and_not_found_for_anyone_else(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.sub_tasks.query")
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(engineering.id, FORGE, "Coolant audit", "Findings follow.", author_callsign="Forge")
    body = _marked(9000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    ref = post.id[:8]

    sections = []
    for offset in (None, "4000", 8000):
        context = {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": offset, "_agent_id": FORGE}
        answer = await _query_ward_room_lookup(_Runtime(wr), _SPEC, context)
        assert answer["ward_room_lookup_outcome"] == LOOKUP_FOUND, offset
        sections.append(answer["ward_room_lookup"].split("\n")[-1])
    assert "".join(sections) == body
    assert "read from offset 4000: found" in caplog.text

    smuggled = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": ref, "_agent_id": FORGE, "params": {"ward_room_lookup_offset": 8000}},
    )
    assert _more(0, 4000, 9000) in smuggled["ward_room_lookup"]

    medical = await _query_ward_room_lookup(  # AD-1437 (#2315): a crew member of another department reads it
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": CHAPEL},
    )
    assert medical["ward_room_lookup_outcome"] == LOOKUP_FOUND
    assert medical["ward_room_lookup"].split("\n")[-1] == sections[1]

    outsider = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": ref, "ward_room_lookup_offset": 4000, "_agent_id": "stranger-1"},
    )
    absent = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC,
        {"ward_room_lookup_ref": "ffff0000", "ward_room_lookup_offset": 4000, "_agent_id": "stranger-1"},
    )
    assert outsider["ward_room_lookup_outcome"] == absent["ward_room_lookup_outcome"] == "not_found"
    assert outsider["ward_room_lookup"].replace(ref, "<id>") == absent["ward_room_lookup"].replace("ffff0000", "<id>")


async def test_a_pruned_long_post_reads_in_the_same_sections(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    archive = tmp_path / "ward_room_archive"
    await wr.start_prune_loop(WardRoomConfig(prune_interval_seconds=3600.0), archive)
    await wr.stop_prune_loop()
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(engineering.id, FORGE, "Old audit", "Findings follow.", author_callsign="Forge")
    body = _marked(6000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    await wr.prune_old_threads(
        retention_days=-1, retention_days_endorsed=-1, archive_path=str(archive / "ward_room_archive_2026-10.jsonl"),
    )
    assert await wr.get_thread(thread.id) is None, "premise: only the archive holds it"

    result = await wr.lookup_record(FORGE, post.id[:8])

    assert result.outcome == LOOKUP_FOUND and result.matches[0].candidate.source == SOURCE_ARCHIVE
    assert render_lookup(result, 4000).endswith(_end(4000, 6000, 6000) + "\n" + body[4000:])
    assert render_lookup(result).split("\n")[-1] == body[:4000]


async def test_an_offset_named_in_analyze_reaches_compose_as_that_section(tmp_path: Path) -> None:
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    thread = await wr.create_thread(
        engineering.id, LAFORGE, "Coolant audit", "Forge, see my numbers.", author_callsign="LaForge",
    )
    body = _marked(9000)
    post = await wr.create_post(thread.id, LAFORGE, body, author_callsign="LaForge")
    compose = _Compose()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(_Runtime(wr)))
    executor.register_handler(SubTaskType.ANALYZE, _Analysis({
        "intended_actions": ["ward_room_reply", "ward_room_lookup"],
        "ward_room_lookup_ref": post.id[:8],
        "ward_room_lookup_offset": "4000",
        "contribution_assessment": "RESPOND",
    }))
    executor.register_handler(SubTaskType.COMPOSE, compose)
    agent: Any = CognitiveAgent(agent_id=FORGE, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = "Forge"
    agent.set_sub_task_executor(executor)
    observation = {
        "intent": "ward_room_notification",
        "intent_id": "bf1020-s2",
        "context": "LaForge: Forge, see my numbers.",
        "params": {
            "thread_id": thread.id, "channel_name": "Engineering", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge",
            "title": "Coolant audit", "text": "Forge, see my numbers.",
        },
    }

    await agent._execute_chain_with_intent_routing(observation)

    assert compose.prompts, "premise: the communication chain ran to COMPOSE"
    prompt = compose.prompts[-1]
    assert "## Ward Room Record (looked up by id)" in prompt, "premise: the lookup reached COMPOSE"
    # The QUERY step's thread_metadata Prior Data already holds the thread's whole posts, so the sections are
    # read from the looked-up record's own block of the prompt.
    record = prompt.split("## Ward Room Record (looked up by id)", 1)[1].split("\n## ", 1)[0]
    assert _more(4000, 8000, 9000) + "\n" + body[4000:8000] in record
    assert body[:7] not in record and body[8000:8007] not in record
    assert observation["ward_room_lookup_offset"] == "4000"


async def test_a_cut_item_in_the_proactive_context_names_the_reader_and_its_post_id_reads_it_whole(
    tmp_path: Path,
) -> None:
    wr = await _ward_room(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    await wr.subscribe(ENGINEER, engineering.id)
    body = _marked(4000)
    captain = await wr.create_thread(engineering.id, "captain-1", "Episode counts", body, author_callsign="Captain")
    context = await _context_loop(_proactive_runtime(wr))._gather_context(_engineer(), trust_score=0.7)

    rendered = CognitiveAgent.__new__(CognitiveAgent)._sensorium_situation_ward_room_activity(
        {"_context_parts": context},
    )

    lines = rendered.split("\n")
    assert lines[-1] == READER_LINE
    assert any(f"post:{captain.id[:8]}" in line for line in lines)
    answer = await _query_ward_room_lookup(
        _Runtime(wr), _SPEC, {"ward_room_lookup_ref": captain.id[:8], "_agent_id": ENGINEER},
    )
    assert answer["ward_room_lookup_outcome"] == LOOKUP_FOUND
    assert answer["ward_room_lookup"].endswith(
        "[All 4000 characters of this thread's opening post follow.]\n" + body + "\n0 replies:"
    )


@pytest.mark.parametrize("kind", ["reply", "thread"])
async def test_ids_a_lookup_returned_are_grounded_when_its_reader_cites_them_elsewhere(
    tmp_path: Path, kind: str,
) -> None:
    """Each write goes to a fresh destination, so no earlier write's body grounds a later one."""
    wr = await _firewalled(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    source, readings = await _source_with_replies(wr)
    cited = f"I read [{readings[0].id[:8]}] and [{readings[1].id[:8]}] in thread {source.id[:8]}. {LOCAL}"
    invented = f"I read [{readings[0].id[:8]}], [e1e2e3e4] and [f5f6f7f8]. {LOCAL}"

    async def write(author: str, body: str) -> str:
        if kind == "thread":  # a new thread's context is its title, which holds LOCAL's ids
            return (await wr.create_thread(engineering.id, author, LOCAL, body)).body
        dest = await wr.create_thread(
            engineering.id, "captain", "Current record", "Compare the audit.", author_callsign="Captain",
        )
        await wr.create_post(dest.id, "captain", LOCAL, author_callsign="Captain")  # the Captain is not scanned
        return (await wr.create_post(dest.id, author, body)).body

    assert (await wr.lookup_record(FORGE, source.id[:8])).outcome == LOOKUP_FOUND

    # Chapel wrote none of the cited records, so BF-1020 S3's own-record grounding gives her nothing.
    assert (await write(CHAPEL, cited)).startswith(LABEL), "premise: the destination's context holds none of them"
    assert await write(FORGE, cited) == cited
    assert (await write(FORGE, invented)).startswith(LABEL + "ungrounded_hex_ids")


async def test_a_reply_that_cites_ids_its_chain_looked_up_is_stored_with_no_label(tmp_path: Path) -> None:
    wr = await _firewalled(tmp_path)
    engineering = await wr.get_channel_by_department("engineering")
    source, readings = await _source_with_replies(wr)
    dest = await wr.create_thread(
        engineering.id, LAFORGE, "Current record", "Forge, compare the audit.", author_callsign="LaForge",
    )
    other = await wr.create_thread(
        engineering.id, LAFORGE, "Another record", "Unrelated.", author_callsign="LaForge",
    )
    cited = f"I read [{readings[0].id[:8]}] and [{readings[1].id[:8]}]."
    compose = _Compose(cited)
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, QueryHandler(_Runtime(wr)))
    executor.register_handler(SubTaskType.ANALYZE, _Analysis({
        "intended_actions": ["ward_room_reply", "ward_room_lookup"],
        "ward_room_lookup_ref": source.id[:8],
        "contribution_assessment": "RESPOND",
    }))
    executor.register_handler(SubTaskType.COMPOSE, compose)
    agent: Any = CognitiveAgent(agent_id=FORGE, instructions="Test instructions.", runtime=None)
    agent.agent_type = "engineering_officer"
    agent.callsign = "Forge"
    agent.set_sub_task_executor(executor)
    observation = {
        "intent": "ward_room_notification",
        "intent_id": "bf1020-s2-grounding",
        "context": "LaForge: Forge, compare the audit.",
        "params": {
            "thread_id": dest.id, "channel_name": "Engineering", "is_dm_channel": False,
            "author_id": LAFORGE, "author_callsign": "LaForge",
            "title": "Current record", "text": "Forge, compare the audit.",
        },
    }

    await agent._execute_chain_with_intent_routing(observation)

    record = compose.prompts[-1].split("## Ward Room Record (looked up by id)", 1)[1].split("\n## ", 1)[0]
    assert all(f"[{post.id[:8]}]" in record for post in readings), "premise: the chain showed the reader both marks"
    assert readings[0].id in wr._lookup_grounding.grounding_text(agent.id), "premise: noted under the agent's id"
    # Chapel wrote none of the cited records (LaForge did; BF-1020 S3 grounds an author's own records).
    assert (await wr.create_post(other.id, CHAPEL, cited)).body.startswith(LABEL), "premise: not grounded otherwise"
    # The author id every chain posting path passes (ward_room_pipeline.py:389, proactive.py:3774).
    assert (await wr.create_post(dest.id, agent.id, cited, author_callsign="Forge")).body == cited
