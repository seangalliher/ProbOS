"""BF-1015 S3 (#1904): a paged read_page finishes in one turn, with a stopping point every 8 sections.

Contract: prompts/bf-1015-s3-finish-paged-read.md, Section 3. H1-H8 pin the reader's bound, its headers and the
read_page description. L1-L5 cross the producer-to-model seam with real objects (``PageReaderAgent``, the mesh adapter
and its description, ``ToolRegistry``, ``WorkItemAgenticExecutor``, the agentic loop); only the fetch, the two LLMs and
the bus are stubbed. The scripted model obeys the text it is shown, so L1-L5 prove the plumbing (the rule reaches the
model; offsets, iterations), not a model's judgement; that is the live run's. Every name S3 adds is imported inside
the test that uses it, so the file collects on the base source and each test fails there on its own. L2 is the
exception: it pins AD-1208's premise (read steps are uncounted while the turn is armed) and passes on both.
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.agents.utility.web_agents import (
    _SECTION_CHARS,
    _SECTION_HEADER_END,
    _SECTION_HEADER_END_FETCH_CUT,
    _SECTION_HEADER_MORE,
    FetchOutcome,
    PageReaderAgent,
    _section_header,
    _text_section,
)
from probos.cognitive.agentic_dispatch import _MESH_TOOL_SPECS, WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.dm.reply_pipeline import _MESH_READ_RENDER_MAX_CHARS
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.types import LLMResponse
from probos.utils.html_text import html_to_text
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_bf889_read_page_sections import _agent

_URL = "https://e.co/paged"
# AD-1208's armed DM turn (config/system.yaml: max_iterations 25, token_budget 500000, max_total_iterations 50).
VESSEL = {"max_iterations": 25, "token_budget": 500_000, "max_total_iterations": 50}
# The read_page description of Decision (a), frozen text: not read from the code under test.
DESC = (
    "Fetch a web page by URL and return a summary of its text. A long page is read in sections of 8,000 characters: "
    "the result then starts with a note giving the next offset, and calling read_page again with that offset reads "
    "the next section. When you are asked to read, review, summarise or compare a page, read every section in the "
    "same turn, following each note's offset, to the end or to a section whose note says to stop (a stopping point "
    "comes at most every 8 sections, 64,000 characters). Stop sooner only when the part you have read answers the "
    "question, and then say how far you read. Each section comes back as a summary, not as its text: when you report "
    "on a page read in sections, say that you read it in sections, from summaries, not word for word."
)
# The sentence every "more follows" header carries (H6), and the one L1 finds in the headers the model was shown.
_READ_ON_SENTENCE = (
    "Asked to read, review, summarise or compare the page? Then read on now, in this turn, "
    "to the end or to a section that says to stop."
)


def _coded(n: int) -> str:
    """n characters of 10-character tokens; each token codes its own start position."""
    assert n % 10 == 0
    text = "".join(f"P{p:08d}." for p in range(0, n, 10))
    assert len(text) == n
    return text


def _page(n: int) -> str:
    return f"<html><body><p>{_coded(n)}</p></body></html>"


class _SectionSummariser:
    """The page reader's LLM: its summary names the first and the last position in the section it was handed."""

    async def complete(self, request: Any, **_kw: Any) -> Any:
        tokens = re.findall(r"P(\d{8})\.", request.prompt + "\n" + (request.system_prompt or ""))
        resp = MagicMock()
        resp.content = f"SUMMARY P{tokens[0]} to P{tokens[-1]}" if tokens else "SUMMARY none"
        resp.tokens_used = 10
        resp.tier = "fast"
        return resp


class _PageBus:
    """The intent bus the mesh adapter broadcasts on: the page reader answers each intent."""

    def __init__(self, agent: PageReaderAgent) -> None:
        self._agent = agent

    async def broadcast(self, message: Any, **_kw: Any) -> list[Any]:
        result = await self._agent.handle_intent(message)
        return [] if result is None else [result]


class _PagingLLM:
    """The tool-using model: reads on while the last header says to, and obeys the text it is shown.

    ``mode="whole"`` reads on to the end or to a header that says "stopping point"; ``mode="part"`` stops after the
    first section. It records the requests, the ``read_page`` arguments it sends (``calls``) and the last header it
    was shown on each request that carried one (``headers``).
    """

    _HEADER_RE = re.compile(r"\[read_page section: [^\]]*\]")
    _NEXT_RE = re.compile(r"offset=(\d+) to read the next section")

    def __init__(self, url: str, *, mode: str = "whole", start: int | None = None) -> None:
        self._url = url
        self._mode = mode
        self._start = start
        self.requests: list[Any] = []
        self.calls: list[dict[str, Any]] = []
        self.headers: list[str] = []

    def _read(self, arguments: dict[str, Any]) -> LLMResponse:
        self.calls.append(arguments)
        call = ToolCallRequest(name="read_page", arguments=arguments, id=f"read-{len(self.requests)}")
        return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])

    async def complete(self, request: Any, **_kw: Any) -> LLMResponse:
        self.requests.append(request)
        shown = self._HEADER_RE.findall(request.prompt)
        if not shown:
            first: dict[str, Any] = {"url": self._url}
            if self._start is not None:
                first["offset"] = self._start
            return self._read(first)
        last = shown[-1]
        self.headers.append(last)
        next_offset = self._NEXT_RE.search(last)
        if self._mode == "whole" and next_offset and "stopping point" not in last:
            return self._read({"url": self._url, "offset": int(next_offset.group(1))})
        return LLMResponse(content=last, tokens_used=1, content_blocks=[TextBlock(text=last)])


def _reader(monkeypatch: pytest.MonkeyPatch, n: int, **fetch: Any) -> PageReaderAgent:
    """A real PageReaderAgent over an n-character page, summarising each section with ``_SectionSummariser``.

    ``fetch`` adds ``FetchOutcome`` fields: L5 passes ``truncated`` and ``total_bytes`` for a page the fetch limit cut.
    """
    agent = _agent(PageReaderAgent, monkeypatch, FetchOutcome(body=_page(n), status_code=200, **fetch))
    agent._llm_client = _SectionSummariser()
    return agent


async def _run(
    monkeypatch: pytest.MonkeyPatch,
    store: ToolPermissionStore,
    n: int,
    llm: Any,
    *,
    agent: PageReaderAgent | None = None,
    **loop: Any,
) -> Any:
    """One executor run over an n-character page; ``agent`` reuses a reader a first run built (L3)."""
    reader = _reader(monkeypatch, n) if agent is None else agent
    registry = ToolRegistry()
    registry.set_permission_store(store)
    runtime = _agentic_runtime(tool_registry=registry, permission_store=store)
    runtime.intent_bus = _PageBus(reader)
    return await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id="agent-ezri",
        instructions="Answer the Captain.",
        task_text=f"Read this article and review it: {_URL}",
        runtime=runtime,
        department="medical",
        rank="ensign",
        tier="standard",
        **loop,
    )


@pytest.fixture
async def store() -> AsyncIterator[ToolPermissionStore]:
    permission_store = ToolPermissionStore()
    await permission_store.start()
    try:
        yield permission_store
    finally:
        await permission_store.stop()


# -- H: the reader's bound, its headers and the description -------------------------------------------------------


def test_the_bound_is_eight_sections_of_8000_characters() -> None:  # H1
    from probos.agents.utility.web_agents import _READ_ON_SECTIONS, _STOP_EVERY_CHARS

    assert _READ_ON_SECTIONS == 8
    assert _SECTION_CHARS == 8_000
    assert _STOP_EVERY_CHARS == 64_000 == 8 * _SECTION_CHARS


def test_from_offset_0_a_stopping_point_falls_every_eight_sections() -> None:  # H2
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    text = "x" * 200_000
    outcome = FetchOutcome(body="x")
    more: list[tuple[int, int]] = []
    stops: list[tuple[int, int]] = []
    ends: list[tuple[int, int]] = []
    offset = 0
    while True:
        section = _text_section(text, offset)
        header = _section_header(section, outcome)
        fields = {"start": section.start, "end": section.end, "total": section.total}
        span = (section.start, section.end)
        if header == _SECTION_HEADER_STOP.format(**fields):
            stops.append(span)
        elif header == _SECTION_HEADER_END.format(**fields):
            ends.append(span)
        else:
            assert header == _SECTION_HEADER_MORE.format(**fields), span
            more.append(span)
        if section.reaches_end:
            break
        offset = section.end

    assert stops == [(56_000, 64_000), (120_000, 128_000), (184_000, 192_000)]
    assert ends == [(192_000, 200_000)]
    assert len(more) == 21
    assert len(more) + len(stops) + len(ends) == 25


def test_from_any_start_a_stopping_point_comes_within_eight_sections() -> None:  # H3
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    text = "x" * 300_000
    outcome = FetchOutcome(body="x")
    for start in range(0, 128_001, 500):
        n = 0
        offset = start
        while True:
            section = _text_section(text, offset)
            n += 1
            fields = {"start": section.start, "end": section.end, "total": section.total}
            if _section_header(section, outcome) == _SECTION_HEADER_STOP.format(**fields):
                break
            assert not section.reaches_end, f"no stopping point from start={start} before the end of the text"
            offset = section.end
        assert n == -(-(64_000 - start % 64_000) // 8_000), f"start={start}"
        assert 1 <= n <= 8, f"start={start}"


def test_the_end_wins_over_a_stopping_point() -> None:  # H4
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP, _is_stopping_point

    plain = FetchOutcome(body="x")

    section = _text_section("x" * 64_000, 56_000)
    assert (section.start, section.end, section.total) == (56_000, 64_000, 64_000)
    assert _is_stopping_point(section) is False
    assert _section_header(section, plain) == _SECTION_HEADER_END.format(start=56_000, end=64_000, total=64_000)

    longer = "x" * 64_001
    section = _text_section(longer, 56_000)
    assert (section.start, section.end, section.total) == (56_000, 64_000, 64_001)
    stop = _section_header(section, plain)
    assert stop == _SECTION_HEADER_STOP.format(start=56_000, end=64_000, total=64_001)
    assert "offset=64000 " in stop
    last = _text_section(longer, 64_000)
    assert _section_header(last, plain) == _SECTION_HEADER_END.format(start=64_000, end=64_001, total=64_001)

    cut = FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)
    section = _text_section("x" * 64_000, 56_000)
    assert _section_header(section, cut) == _SECTION_HEADER_END_FETCH_CUT.format(
        start=56_000, end=64_000, total=64_000
    )


def test_every_header_says_a_section_is_a_summary_and_stays_short() -> None:  # H5
    from probos.agents.utility.web_agents import (
        _SECTION_HEADER_MORE_FETCH_CUT,
        _SECTION_HEADER_STOP,
        _SECTION_HEADER_STOP_FETCH_CUT,
        _SECTION_IS_SUMMARY,
    )

    fields = {"start": 999_991_999, "end": 999_999_999, "total": 999_999_999}  # 9 digits: the most _OFFSET_RE allows
    more = _SECTION_HEADER_MORE.format(**fields)
    stop = _SECTION_HEADER_STOP.format(**fields)
    end = _SECTION_HEADER_END.format(**fields)
    fetch_cut = _SECTION_HEADER_END_FETCH_CUT.format(**fields)
    more_cut = _SECTION_HEADER_MORE_FETCH_CUT.format(**fields)
    stop_cut = _SECTION_HEADER_STOP_FETCH_CUT.format(**fields)

    for header in (more, stop, end, fetch_cut, more_cut, stop_cut):
        assert _SECTION_IS_SUMMARY in header
        assert _CAPABILITY_GAP_RE.search(header) is None, header
        assert len(header) <= 600
    assert _MESH_READ_RENDER_MAX_CHARS - 600 >= 900  # the chat render keeps 900 or more characters of the summary
    for header in (stop, end, fetch_cut, stop_cut):
        assert "in sections, from summaries" in header
    for header in (more, stop, more_cut, stop_cut):
        assert "offset=999999999 " in header  # BF-889's regex needs the space after the offset
    for header in (end, fetch_cut):
        assert "offset=" not in header
    assert "reaches the end of the page text" not in fetch_cut


def test_the_more_and_stop_headers_carry_the_rule() -> None:  # H6
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    more = _SECTION_HEADER_MORE.format(start=0, end=8000, total=33000)
    assert _READ_ON_SENTENCE in more
    assert "Stop sooner only when the part you have read answers the question, and then say how far you read;" in more
    assert "read_page is not among your tools now." in more

    stop = _SECTION_HEADER_STOP.format(start=56000, end=64000, total=100000)
    assert "read no further in this turn" in stop
    assert "read up to character 64000 of 100000, in sections, from summaries" in stop
    assert "ask whether to read on from offset=64000." in stop


def test_the_description_teaches_the_rule_and_matches_the_reader() -> None:  # H7
    descriptions = {tool_id: description for tool_id, _intent, _name, description, _schema in _MESH_TOOL_SPECS}
    description = descriptions["read_page"]

    assert description == DESC
    # Imported after the equality, so on the base source H7 fails there (round 1).
    from probos.agents.utility.web_agents import _READ_ON_SECTIONS, _SECTION_IS_SUMMARY, _STOP_EVERY_CHARS

    assert f"sections of {_SECTION_CHARS:,} characters" in description
    assert f"at most every {_READ_ON_SECTIONS} sections, {_STOP_EVERY_CHARS:,} characters" in description
    assert _SECTION_IS_SUMMARY[:-1] in description
    assert "in sections, from summaries" in description
    assert _CAPABILITY_GAP_RE.search(DESC) is None


def test_a_page_the_fetch_limit_cut_counts_the_text_retrieved_before_the_end() -> None:  # H8
    text = "x" * 100_000
    cut = FetchOutcome(body="x", truncated=True, total_bytes=2_000_000)

    more = _section_header(_text_section(text, 0), cut)
    stop = _section_header(_text_section(text, 56_000), cut)
    end = _section_header(_text_section(text, 96_000), cut)
    for header in (more, stop):
        assert "of 100000 of the text retrieved. " in header
        assert "The fetch limit cut the source, so the page goes on past it." in header
        assert "of the page text" not in header
    assert _READ_ON_SENTENCE in more
    assert "offset=8000 to read the next section" in more
    assert "stopping point" not in more
    assert "This section is a stopping point: read no further in this turn." in stop
    assert (
        "read up to character 64000 of the 100000 retrieved, in sections, from summaries, "
        "that the page goes on, and ask whether to read on from offset=64000." in stop
    )
    # Imported after the cut checks, so they run without the cut constants.
    from probos.agents.utility.web_agents import (
        _SECTION_HEADER_MORE_FETCH_CUT,
        _SECTION_HEADER_STOP,
        _SECTION_HEADER_STOP_FETCH_CUT,
    )

    assert more == _SECTION_HEADER_MORE_FETCH_CUT.format(start=0, end=8000, total=100000)
    assert stop == _SECTION_HEADER_STOP_FETCH_CUT.format(start=56000, end=64000, total=100000)
    assert end == _SECTION_HEADER_END_FETCH_CUT.format(start=96000, end=100000, total=100000)

    plain = FetchOutcome(body="x")
    assert _section_header(_text_section(text, 56_000), plain) == _SECTION_HEADER_STOP.format(
        start=56000, end=64000, total=100000
    )


# -- L: the producer-to-model seam, with the real reader, adapter, registry, executor and loop --------------------


async def test_asked_to_read_a_33000_character_page_the_agent_reads_every_section_in_one_turn(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore,
) -> None:  # L1
    assert html_to_text(_page(33_000)) == _coded(33_000)  # premise: 33,000 characters of text, so 5 sections
    llm = _PagingLLM(_URL)

    outcome = await _run(monkeypatch, store, 33_000, llm, **VESSEL)

    offered = {d["function"]["name"]: d["function"] for d in llm.requests[0].tools}
    assert offered["read_page"]["description"] == DESC
    assert [c.get("offset") for c in llm.calls] == [None, 8000, 16000, 24000, 32000]
    for k in range(1, 6):
        summary = f"SUMMARY P{8000 * (k - 1):08d} to P{min(8000 * k, 33000) - 10:08d}"
        assert summary in llm.requests[k].prompt
    assert len(llm.headers) == 5
    for header in llm.headers[:4]:
        assert _READ_ON_SENTENCE in header
    end = _SECTION_HEADER_END.format(start=32000, end=33000, total=33000)
    assert llm.headers[4] == end
    assert outcome.stopped_reason == "complete"
    assert len(llm.requests) == 6  # 5 reads and 1 reply
    assert outcome.iterations == 6  # premise: AD-1190's count equals the requests
    assert outcome.final_text == end


@pytest.mark.parametrize("armed", [True, False])
async def test_read_page_steps_do_not_count_while_the_turn_is_armed(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore, armed: bool,
) -> None:  # L2
    loop = {"token_budget": 500_000, "max_total_iterations": 50} if armed else {}
    reason, requests, reads = ("complete", 6, 5) if armed else ("max_iterations", 1, 1)
    llm = _PagingLLM(_URL)

    outcome = await _run(monkeypatch, store, 33_000, llm, max_iterations=1, **loop)

    assert outcome.stopped_reason == reason
    assert len(llm.requests) == requests
    assert len(llm.calls) == reads


async def test_a_longer_page_stops_at_the_stopping_point_and_a_later_turn_reads_on(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore,
) -> None:  # L3
    agent = _reader(monkeypatch, 100_000)  # 100,000 = 12 x 8,000 + 4,000

    # Run 1: the read starts at 0 and the header at 56,000 to 64,000 says to stop.
    first = _PagingLLM(_URL)
    outcome = await _run(monkeypatch, store, 100_000, first, agent=agent, **VESSEL)

    assert [c.get("offset") for c in first.calls] == [None, 8000, 16000, 24000, 32000, 40000, 48000, 56000]
    # Imported after the offsets, so on the base source L3 fails there (round 1).
    from probos.agents.utility.web_agents import _SECTION_HEADER_STOP

    assert len(first.requests) == 9
    assert outcome.final_text == _SECTION_HEADER_STOP.format(start=56000, end=64000, total=100000)
    assert all((c.get("offset") or 0) < 64_000 for c in first.calls)

    # Run 2: a later turn, a new model, the same reader: 36,000 = 4 x 8,000 + 4,000 is 5 sections,
    # which end before the next stopping point at 128,000.
    second = _PagingLLM(_URL, start=64_000)
    outcome = await _run(monkeypatch, store, 100_000, second, agent=agent, **VESSEL)

    assert [c.get("offset") for c in second.calls] == [64000, 72000, 80000, 88000, 96000]
    end = _SECTION_HEADER_END.format(start=96000, end=100000, total=100000)
    assert second.headers[-1] == end
    assert outcome.stopped_reason == "complete"
    assert len(second.requests) == 6


async def test_a_question_answered_by_the_first_section_stops_early(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore,
) -> None:  # L4
    llm = _PagingLLM(_URL, mode="part")

    outcome = await _run(monkeypatch, store, 33_000, llm, **VESSEL)

    assert len(llm.calls) == 1
    assert outcome.stopped_reason == "complete"
    assert len(llm.requests) == 2
    assert "Stop sooner only when the part you have read answers the question" in llm.requests[1].prompt


async def test_a_long_page_the_fetch_limit_cut_stops_with_the_cut_in_the_header(
    monkeypatch: pytest.MonkeyPatch, store: ToolPermissionStore,
) -> None:  # L5
    agent = _reader(monkeypatch, 100_000, truncated=True, total_bytes=2_000_000)
    llm = _PagingLLM(_URL)

    outcome = await _run(monkeypatch, store, 100_000, llm, agent=agent, **VESSEL)

    assert [c.get("offset") for c in llm.calls] == [None, 8000, 16000, 24000, 32000, 40000, 48000, 56000]
    assert len(llm.headers) == 8
    for header in llm.headers:
        assert "The fetch limit cut the source, so the page goes on past it." in header
    # Imported after the cut checks, so they run without the cut constants.
    from probos.agents.utility.web_agents import _SECTION_HEADER_MORE_FETCH_CUT, _SECTION_HEADER_STOP_FETCH_CUT

    for k, header in enumerate(llm.headers[:7]):
        assert header == _SECTION_HEADER_MORE_FETCH_CUT.format(start=8000 * k, end=8000 * (k + 1), total=100_000)
    stop = _SECTION_HEADER_STOP_FETCH_CUT.format(start=56_000, end=64_000, total=100_000)
    assert llm.headers[7] == stop
    assert outcome.final_text == stop
    assert outcome.stopped_reason == "complete"
    assert len(llm.requests) == 9
