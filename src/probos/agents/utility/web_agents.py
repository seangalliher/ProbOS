"""Web + Content utility agents (AD-248).

All web-facing agents dispatch ``http_fetch`` through the mesh via
``self._runtime.intent_bus.broadcast()`` — never httpx directly.
"""

from __future__ import annotations

import asyncio
import html
import json
import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.security.secret_masking import RouteTextMask, secret_masker_of
from probos.types import (
    CapabilityDescriptor,
    IntentDescriptor,
    IntentMessage,
    IntentResult,
)
from probos.utils.html_text import HtmlTextError, html_to_text, strip_tags_linear

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Bundled agent mixin: self-deselect for unrecognized intents
# ------------------------------------------------------------------

class _BundledMixin:
    """Mixin that guards handle_intent to self-deselect unrecognized intents.

    Without this guard, the mesh broadcasts every intent to every agent.
    CognitiveAgent runs full perceive→decide→act for ANY intent, which
    causes cascading sub-intent broadcasts from perceive() overrides.
    """

    async def handle_intent(self, intent: IntentMessage) -> IntentResult | None:
        if intent.intent not in self._handled_intents:
            return None  # Self-deselect
        return await super().handle_intent(intent)


# ------------------------------------------------------------------
# Helper: dispatch http_fetch through the mesh
# ------------------------------------------------------------------

@dataclass(frozen=True)
class FetchOutcome:
    """What one mesh fetch actually produced.

    BF-807: this was a 3-tuple ``(body, status_code, final_url)``, and
    ``HttpFetchAgent``'s two truncation fields were dropped at that seam. A
    3-tuple that grows to a 5-tuple is the shape that invites the next caller
    to unpack the first three and discard the rest -- which is exactly how the
    status came to be dropped and how BF-772 happened. A record makes the extra
    fields available without making them easy to lose, and gives the next field
    somewhere to go.
    """

    body: str | None = None
    status_code: int | None = None
    final_url: str | None = None
    #: The producer capped the response. A prefix that cannot be told apart
    #: from a whole document is what produced a confident wrong answer on
    #: 2026-08-07 -- see the comment beside these fields in ``http_fetch.py``.
    truncated: bool = False
    #: Size of the full response, when the producer reported one.
    total_bytes: int | None = None


#: Said to the model, not inferred by it. Wording avoids `_CAPABILITY_GAP_RE`
#: (no "cannot"/"unable to"/"not available") so a truncated page never reads to
#: the decomposer as a capability gap.
#:
#: Deliberately states no "kept" figure. The producer caps RAW BYTES and decodes
#: afterwards, and the agents then slice the decoded text to 8,000 CHARACTERS --
#: three different quantities, no one of which is the amount the model holds. A
#: stated ratio would be wrong for any multibyte page: measured, a 5-byte cap
#: over `é` characters yields a 3-character body, which is neither 5 bytes nor
#: 3 bytes of anything the reader has. The FACT of the cut is what should change
#: the model's behaviour; a wrong number would only tell it something false with
#: confidence, which is the defect this exists to fix.
_TRUNCATION_NOTICE = (
    "[Note: the source was larger than the fetch limit. Only the beginning of a "
    "{total:,}-byte response was retrieved; the rest was cut off. Treat it as a "
    "partial document and say so if the answer might depend on the rest.]"
)

_TRUNCATION_NOTICE_NO_SIZE = (
    "[Note: the source was larger than the fetch limit and was cut off. Treat "
    "it as a partial document and say so if the answer might depend on the rest.]"
)


def _with_truncation_notice(text: str, outcome: FetchOutcome) -> str:
    """Append the producer's truncation fact to what the model will read.

    Appended AFTER the agent's own 8,000-char slice, deliberately: prepending
    it would put it inside the slice and a long page would cut it away again.
    """
    if not outcome.truncated:
        return text
    total = outcome.total_bytes
    if not isinstance(total, int) or total <= 0:
        # Truncation is reported without a size on some paths; the fact still
        # matters more than the number.
        return f"{text}\n\n{_TRUNCATION_NOTICE_NO_SIZE}"
    return f"{text}\n\n{_TRUNCATION_NOTICE.format(total=total)}"


#: BF-889: the reader's per-call budget, in characters of EXTRACTED text. The
#: figure is the one the bare ``[:8000]`` slices used; what changed is that it
#: is counted after scripts and styles are dropped, the cut is stated, and the
#: rest of a page is reachable with ``read_page``'s ``offset``.
_SECTION_CHARS = 8000

#: BF-1015 S3 (#1904): how many sections of one page a read runs in one turn before a header says
#: to stop and ask. Set against AD-1208's armed DM turn (config/system.yaml dm_agentic): 8 uncounted
#: read steps and the reply are 9 of max_total_iterations 50, and their re-sent history is estimated
#: at 163k-261k tokens of the 500,000 budget at neutral trust (contract bf-1015-s3, Decision b).
#: Mirrored in the read_page description (cognitive/agentic_dispatch.py); a test holds the two equal.
_READ_ON_SECTIONS = 8
#: A section that leaves more to read and reaches or crosses a multiple of this many characters is
#: a stopping point. From offset 0, or from the offset a stop header gave, the next one is 8 sections
#: on; from another start it comes within 8 (test H3). Stateless: a function of the section's
#: start, end and total (_is_stopping_point).
_STOP_EVERY_CHARS = _READ_ON_SECTIONS * _SECTION_CHARS

#: Said to the summarising model when it holds one section of a longer text.
#: The positions are exact: they count characters of the text the model holds,
#: unlike the byte figures BF-807 deliberately refuses to state. Avoids the
#: phrase "partial document", which is BF-807's producer-cap notice, so the two
#: facts stay distinguishable. Checked against `_CAPABILITY_GAP_RE` by tests.
_SECTION_NOTICE = (
    "[Note: this is one section of a longer text: characters {start} to {end} "
    "of {total}. The text outside that range was left out of this request. "
    "Summarise this section only and say that it is one section, not the "
    "whole.]"
)

#: Prepended to the CALLER's result, not the model's input: the summary is
#: model output and may drop the note, and the AD-869 chat render keeps only
#: the first 1,500 characters, so a trailing note could be cut. Plain integers
#: because the caller copies ``offset=`` back verbatim.
#: BF-1015 S3 (#1904): each header also says when to read on (the issue's Fix 4)
#: and that a section is a summary (Fix 5). BF-889's opening text is unchanged.
#: No sentence uses a word of ``_CAPABILITY_GAP_RE``, and each formatted header
#: stays at or under 600 characters, leaving at least 900 of the AD-869 chat
#: render's 1,500 for the summary. Tests check both.
_SECTION_IS_SUMMARY = "Each section comes back as a summary, not as its text."
_SECTION_HEADER_MORE = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. More follows: call read_page again with the same url and "
    "offset={end} to read the next section. Asked to read, review, summarise "
    "or compare the page? Then read on now, in this turn, to the end or to a "
    "section that says to stop. Stop sooner only when the part you have read "
    "answers the question, and then say how far you read; say so too if "
    "read_page is not among your tools now. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_STOP = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. More follows: call read_page again with the same url and "
    "offset={end} to read the next section. This section is a stopping point: "
    "read no further in this turn. Reply with what you have read, say that you "
    "read up to character {end} of {total}, in sections, from summaries, and "
    "ask whether to read on from offset={end}. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_END = (
    "[read_page section: characters {start} to {end} of {total} of the page "
    "text. This section reaches the end of the page text. "
    + _SECTION_IS_SUMMARY
    + " When your reply covers the page, say that you read it in sections, "
    "from summaries, not word for word.]"
)
_SECTION_HEADER_END_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "that was retrieved. The source was larger than the fetch limit, so this "
    "is the end of what was retrieved and the page itself goes on. "
    + _SECTION_IS_SUMMARY
    + " When your reply covers the page, say that you read the retrieved part "
    "in sections, from summaries, and that the page goes on past it.]"
)
#: BF-1015 S3 round 1 (#1904): on a page the fetch limit cut, ``{total}`` counts the text retrieved.
#: These two say so, and that the page goes on past it; ``_section_header`` picks them when
#: ``outcome.truncated``. BF-889's opening up to "of {total} " and the "offset={end} " text are kept.
_SECTION_HEADER_MORE_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "retrieved. The fetch limit cut the source, so the page goes on past it. "
    "More follows: call read_page again with the same url and "
    "offset={end} to read the next section. Asked to read, review, summarise "
    "or compare the page? Then read on now, in this turn, to the end or to a "
    "section that says to stop. Stop sooner only when the part you have read "
    "answers the question, and then say how far you read; say so too if "
    "read_page is not among your tools now. " + _SECTION_IS_SUMMARY + "]"
)
_SECTION_HEADER_STOP_FETCH_CUT = (
    "[read_page section: characters {start} to {end} of {total} of the text "
    "retrieved. The fetch limit cut the source, so the page goes on past it. "
    "More follows: call read_page again with the same url and "
    "offset={end} to read the next section. This section is a stopping point: "
    "read no further in this turn. Reply with what you have read, say that you "
    "read up to character {end} of the {total} retrieved, in sections, from "
    "summaries, that the page goes on, and ask whether to read on from "
    "offset={end}. " + _SECTION_IS_SUMMARY + "]"
)

_OFFSET_RE = re.compile(r"[0-9]{1,9}")


@dataclass(frozen=True)
class TextSection:
    """One bounded section of a longer text (BF-889)."""

    text: str
    start: int
    end: int
    total: int

    @property
    def is_whole(self) -> bool:
        return self.start == 0 and self.end >= self.total

    @property
    def reaches_end(self) -> bool:
        return self.end >= self.total


def _text_section(text: str, offset: int = 0, size: int = _SECTION_CHARS) -> TextSection:
    """``text[offset:offset + size]`` and the positions that describe it.

    ``offset`` is clamped into ``[0, len(text)]``; a caller that must refuse an
    offset past the end checks it before calling.
    """
    total = len(text)
    start = min(max(offset, 0), total)
    end = min(start + size, total)
    return TextSection(text=text[start:end], start=start, end=end, total=total)


def _with_section_notice(section: TextSection) -> str:
    """The section's text, plus :data:`_SECTION_NOTICE` unless it is whole.

    Appended, as BF-807's notice is, so no slice can cut it away.
    """
    if section.is_whole:
        return section.text
    notice = _SECTION_NOTICE.format(
        start=section.start, end=section.end, total=section.total
    )
    return f"{section.text}\n\n{notice}"


def _first_section(text: str) -> str:
    """BF-889: the bounded prefix this module's readers used to take with a
    bare ``[:8000]``, now stated to the model whenever it cuts."""
    return _with_section_notice(_text_section(text))


def _is_stopping_point(section: TextSection) -> bool:
    """BF-1015 S3: does this section end a turn's read (see :data:`_STOP_EVERY_CHARS`)?

    Only a section that leaves more to read can be one: the end of the text wins.
    """
    if section.reaches_end:
        return False
    return section.start // _STOP_EVERY_CHARS < section.end // _STOP_EVERY_CHARS


def _section_header(section: TextSection, outcome: FetchOutcome) -> str:
    """What the caller is told about the section it got; "" for a whole text."""
    if section.is_whole:
        return ""
    fields = {"start": section.start, "end": section.end, "total": section.total}
    if not section.reaches_end:
        if _is_stopping_point(section):
            if outcome.truncated:
                return _SECTION_HEADER_STOP_FETCH_CUT.format(**fields)
            return _SECTION_HEADER_STOP.format(**fields)
        if outcome.truncated:
            return _SECTION_HEADER_MORE_FETCH_CUT.format(**fields)
        return _SECTION_HEADER_MORE.format(**fields)
    if outcome.truncated:
        return _SECTION_HEADER_END_FETCH_CUT.format(**fields)
    return _SECTION_HEADER_END.format(**fields)


def _parse_offset(raw: object) -> int | None:
    """``read_page``'s ``offset``: whole characters into the page text, >= 0.

    Absent or blank means 0. Anything else that is not a whole number of 0 or
    more returns ``None``, which the caller reports instead of reading from 0:
    an agent that asked for section three and got section one would summarise
    the wrong text with confidence. Arrives as an ``int`` from a tool call and
    as a string from the AD-869 ``[MESH read_page url=... offset=8000]`` tag,
    whose params are all strings.
    """
    if raw is None:
        return 0
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw >= 0 else None
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() and raw >= 0 else None
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return 0
        if _OFFSET_RE.fullmatch(stripped):
            return int(stripped)
    return None


async def _mesh_fetch_detailed(runtime: Any, url: str) -> FetchOutcome:
    """One URL fetched through the mesh, with everything the producer reported.

    BF-769: the status is what tells a rate-limit page apart from a page with
    nothing on it. ``HttpFetchAgent`` reports EVERY HTTP status as a successful
    fetch -- a 429 challenge and a 200 empty-result page are both
    ``success=True`` -- so a caller that drops the status cannot tell "the
    engine refused me" from "the engine found nothing", and will state the
    second with confidence when the first is true.

    The final URL matters for the same reason: the fetch follows redirects, so
    a DuckDuckGo bang (``!w langchain``) lands on Wikipedia. That body has no
    search-result blocks and is not a search failure -- it is the page the
    Captain asked for.

    BF-807: truncation matters for the same reason again. The producer states
    it rather than leaving it to be inferred, and this seam used to drop it.
    """
    if not runtime or not hasattr(runtime, "intent_bus"):
        return FetchOutcome()
    msg = IntentMessage(intent="http_fetch", params={"url": url})
    results = await runtime.intent_bus.broadcast(msg)
    for r in results:
        if r.success and r.result:
            payload = r.result
            if isinstance(payload, dict):
                status = payload.get("status_code")
                final = payload.get("url")
                body = payload.get("body", payload.get("content"))
                if body is None:
                    body = str(payload)
                total = payload.get("total_bytes")
                return FetchOutcome(
                    body=str(body),
                    status_code=status if isinstance(status, int) else None,
                    final_url=final if isinstance(final, str) else None,
                    truncated=payload.get("truncated") is True,
                    total_bytes=total if isinstance(total, int) else None,
                )
            return FetchOutcome(body=str(payload))
    return FetchOutcome()


class _FetchGatedMixin:
    """A non-2xx is a refusal, and a refusal is not content.

    BF-769 gave ``WebSearchAgent`` this shape; BF-772 (#1229) found the three
    siblings still reading an error body as though it were the page. Measured
    by injecting a 429: PageReader summarised the string ``429 Too Many
    Requests`` as page content, Weather reported from the HTML error page, and
    News said ``No headlines found in RSS feed.`` -- an authoritative-sounding
    absence produced by a refusal, which is the same class of defect BF-769
    fixed in search.

    Shared rather than copied into each agent. Three identical ``decide``/
    ``act`` pairs are three chances for the next one to drift, and the reason
    this defect existed at all is that the BF-769 fix landed on one caller.

    Subclasses set :attr:`_fetch_failure_prefix` and call :meth:`_fetch_or_fail`.
    """

    #: How this agent names what it did not obtain, e.g. "no page was read".
    _fetch_failure_prefix = "the fetch did not succeed"

    #: BF-889: an observation key a subclass may set in ``perceive``. ``decide``
    #: carries it into the decision and ``act`` puts it ahead of the model's
    #: output on the success return only; failure returns are unchanged. It
    #: lives here, not in a subclass override, because BF-772 requires every
    #: fetch-gated reader to use this ``decide``/``act`` pair. An agent that
    #: never sets the key (Weather, News) gets no header: its success result
    #: is the model's output alone, as before.
    _RESULT_HEADER_KEY = "result_header"

    async def _fetch_or_fail(self, obs: dict, url: str) -> FetchOutcome | None:
        """The outcome for a non-empty 2xx; otherwise flag ``obs`` and return ``None``.

        An empty 2xx counts as a failure. The first draft let it through,
        reasoning that an empty page really was served and callers treat a
        falsy body as nothing to show. Review disproved that by execution: with
        no ``fetched_content`` the agents still call the LLM with no evidence,
        and News returned a fabricated headline set as ``success=True``. An
        empty response is also not a valid RSS feed -- a feed that was served
        and carried no items is a different thing, still arrives as real XML,
        and still honestly yields "No headlines found".

        BF-807: returns the whole outcome rather than the body alone, so a
        caller can tell a capped prefix from a whole document. Returning the
        body was how the producer's truncation fields got discarded.
        """
        outcome = await _mesh_fetch_detailed(getattr(self, "_runtime", None), url)
        body = outcome.body
        if body is None:
            reason = "the request did not come back"
        elif outcome.status_code is not None and not (
            200 <= outcome.status_code < 300
        ):
            reason = f"the server answered HTTP {outcome.status_code}"
        elif not body.strip():
            reason = "the response was empty"
        else:
            return outcome

        self._report_fetch_failure(obs, reason)
        logger.warning(
            "BF-772: %s reporting failure rather than reading the response as "
            "content (%s); the URL is not logged because a failed fetch can "
            "carry a credential the Captain pasted",
            type(self).__name__, reason,
        )
        return None

    def _report_fetch_failure(self, obs: dict, reason: str) -> None:
        """Mark ``obs`` as a read that produced nothing to reason over.

        ``decide`` then skips the model and ``act`` returns ``success=False``
        with ``"<prefix>: <reason>"``. BF-889 added callers (a bad ``offset``,
        a page with no readable text, an offset past the end), so the two keys
        are set in one place.
        """
        obs["fetch_failed"] = True
        obs["fetch_error"] = f"{self._fetch_failure_prefix}: {reason}"

    async def decide(self, observation: dict) -> dict:
        # Short-circuit before the LLM, as BF-769 does: with no content there is
        # nothing to reason over and ``act`` discards the output anyway, so a
        # model call would spend a request to produce a string nobody reads.
        if observation.get("fetch_failed"):
            return {
                "action": "fetch_failed",
                "fetch_failed": True,
                "fetch_error": observation.get("fetch_error", ""),
            }
        decision = await super().decide(observation)  # type: ignore[misc]
        if header := observation.get(self._RESULT_HEADER_KEY):
            # A copy: the dict returned by CognitiveAgent.decide is left
            # exactly as it was.
            decision = {**decision, self._RESULT_HEADER_KEY: header}
        return decision

    async def act(self, decision: dict) -> dict:
        if decision.get("action") == "error":  # a failed model call: no summary, so no header
            return {"success": False, "error": decision.get("reason")}
        if decision.get("fetch_failed"):
            return {"success": False, "error": decision.get("fetch_error", "")}
        output = decision.get("llm_output", "")
        if header := decision.get(self._RESULT_HEADER_KEY):
            output = f"{header}\n\n{output}"
        return {"success": True, "result": output}


# ------------------------------------------------------------------
# Helper: parse DuckDuckGo HTML search results
# ------------------------------------------------------------------

_DDG_TITLE_RE = re.compile(
    r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_DDG_SNIPPET_RE = re.compile(
    r'<a[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)


def _strip_tags(fragment: str) -> str:
    """Readable text of an HTML fragment or page (BF-889: one extractor).

    Delegates to :func:`probos.utils.html_text.html_to_text`, so a bang
    landing page drops its scripts and styles as ``read_page`` does. On
    ordinary fragments (tags, entities, whitespace) it reads as the old regex
    did; the two measured differences are fixes: a non-breaking space between
    words becomes one space, and a bare ``<`` ... ``>`` span in text is kept,
    not deleted. Pinned by ``TestStripTagsDelegation`` in
    ``tests/test_bf889_read_page_sections.py``.

    Never raises: search titles and snippets must still render. If the
    parser rejects the fragment (no such input is known on CPython 3.12 once
    references are bounded), it falls back, with a warning, to
    :func:`probos.utils.html_text.strip_tags_linear`, which still drops
    script and style blocks.
    """
    try:
        return html_to_text(fragment)
    except HtmlTextError:  # search titles and snippets must still render
        logger.warning(
            "BF-889: html.parser rejected a %d-character fragment; using the "
            "linear tag strip",
            len(fragment),
        )
        return strip_tags_linear(fragment)


def _decode_ddg_url(href: str) -> str:
    """Decode a DuckDuckGo redirect href to the underlying target URL.

    DDG HTML results wrap the real URL in a redirect of the form
    ``//duckduckgo.com/l/?uddg=<url-encoded-target>&rut=...``. Extract the
    ``uddg`` parameter when present; otherwise return the href unchanged.
    """
    href = html.unescape(href).strip()
    parsed = urllib.parse.urlparse(href)
    if "uddg" in urllib.parse.parse_qs(parsed.query):
        return urllib.parse.parse_qs(parsed.query)["uddg"][0]
    if href.startswith("//"):
        return "https:" + href
    return href


def _parse_ddg_results(body: str, *, max_results: int = 10) -> list[dict[str, str]]:
    """Parse DuckDuckGo HTML into a list of ``{title, url, snippet}`` dicts.

    Titles and snippets are emitted by DDG in parallel order (one snippet per
    result), so they are paired by index; a result missing a snippet gets an
    empty string rather than being dropped.
    """
    titles = _DDG_TITLE_RE.findall(body)
    snippets = _DDG_SNIPPET_RE.findall(body)
    out: list[dict[str, str]] = []
    for i, (href, title_html) in enumerate(titles[:max_results]):
        title = _strip_tags(title_html)
        if not title:
            continue
        snippet = _strip_tags(snippets[i]) if i < len(snippets) else ""
        out.append(
            {"title": title, "url": _decode_ddg_url(href), "snippet": snippet}
        )
    return out


def _format_ddg_results(results: list[dict[str, str]]) -> str:
    """Render parsed results as a compact, LLM-friendly block."""
    blocks = []
    for i, r in enumerate(results, start=1):
        lines = [f"Result {i}:", f"Title: {r['title']}", f"URL: {r['url']}"]
        if r["snippet"]:
            lines.append(f"Snippet: {r['snippet']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


# ------------------------------------------------------------------
# BF-769: telling a refusal apart from a result
# ------------------------------------------------------------------

def _duckduckgo_url(query: str) -> str:
    return "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote_plus(query)


# The markers on a bot-challenge page. Matching one is sufficient to know the
# search was refused; NOT matching one proves nothing, because this list cannot
# anticipate every block page DuckDuckGo will ever serve. Emptiness is therefore
# never inferred from the absence of a challenge -- see ``perceive``.
#
# Only ever applied to a body that actually came FROM DuckDuckGo: the engine
# echoes the query into its own page, and an unrelated site can mention these
# words in earnest (Wikipedia ships "hcaptcha" in its page config).
_DDG_CHALLENGE_RE = re.compile(
    r"anomaly-modal|bots use duckduckgo|unfortunately, bots|captcha|"
    r"unusual traffic", re.IGNORECASE
)


def _is_duckduckgo(url: str | None) -> bool:
    host = urllib.parse.urlparse(url or "").hostname or ""
    return host == "duckduckgo.com" or host.endswith(".duckduckgo.com")


# ------------------------------------------------------------------
# WebSearchAgent
# ------------------------------------------------------------------

class WebSearchAgent(_BundledMixin, CognitiveAgent):
    """Search the web via DuckDuckGo (dispatched through mesh http_fetch)."""

    agent_type = "web_search"
    instructions = (
        "You are a web search agent. When given a search query:\n"
        "1. The system has already run the search and parsed the results for you.\n"
        "2. Present the results clearly to the user.\n"
        "3. If no results were fetched, say the search failed and why. Do NOT\n"
        "   answer from memory as though you had searched, and never fabricate\n"
        "   results.\n"
    )
    intent_descriptors = [
        IntentDescriptor(
            name="web_search",
            params={"query": "search terms"},
            description="Search the web and return summarized results",
            requires_reflect=True,
            usage_hint="[MESH web_search query=<terms>] (search the web)",
        ),
    ]
    _handled_intents = {"web_search"}
    default_capabilities = [CapabilityDescriptor(can="web_search")]

    async def perceive(self, intent: Any) -> dict:
        obs = await super().perceive(intent)
        query = obs.get("params", {}).get("query", "")
        if not self._runtime:
            return obs
        if not query:
            # Reachable: the tool schema requires the property but permits "".
            # Falling through used to hand the LLM an empty observation, which
            # it answered from anyway -- a fabricated search reported as a
            # success, which is this defect wearing a different hat.
            obs["search_failed"] = True
            obs["search_error"] = "no search results were obtained: the query was empty"
            return obs
        outcome = await _mesh_fetch_detailed(self._runtime, _duckduckgo_url(query))
        body = outcome.body
        status = outcome.status_code
        final_url = outcome.final_url
        results = _parse_ddg_results(body) if body else []
        if results:
            # BF-611: parse the result blocks (title/url/snippet) BEFORE
            # truncating. Passing raw HTML to a fixed char budget spent the
            # budget on page chrome (head/CSS/search form) and cut off the
            # result <div>s, so the LLM never saw any results.
            obs["fetched_content"] = _with_truncation_notice(
                _first_section(_format_ddg_results(results)), outcome
            )
            return obs

        on_duckduckgo = final_url is None or _is_duckduckgo(final_url)
        if (
            body
            and (status is None or 200 <= status < 300)
            and not on_duckduckgo
        ):
            # A DuckDuckGo bang (`!w langchain`) redirects off-site. The body is
            # the page the Captain asked for, not a search-result page, so the
            # absence of result blocks is expected rather than a failure.
            obs["fetched_content"] = _with_truncation_notice(
                _first_section(_strip_tags(body)), outcome
            )
            return obs

        # BF-769: no results parsed. This used to fall through to tag-stripped
        # page text for EVERY body, so a bot-challenge page was handed to the
        # LLM, narrated as "Search Results Unavailable", and returned as a
        # SUCCESS -- invisible in the trace, and the agent then sourced the
        # answer from whichever tool still worked without saying its search had
        # failed.
        #
        # The reason is reported when it is known, but the OUTCOME is the same
        # either way: no results were obtained. It deliberately does not say
        # "there are none" -- a challenge page, an unfamiliar block page and a
        # genuinely empty result set are indistinguishable here, and asserting
        # absence on that evidence would be a more confident lie than the
        # silence this fixes.
        if body is None:
            reason = "the search request did not come back"
        elif status is not None and not (200 <= status < 300):
            reason = f"the search engine answered HTTP {status}"
        elif _DDG_CHALLENGE_RE.search(body):
            # Reached only for a body that came from DuckDuckGo: an off-site
            # redirect with a usable status returned above, so a page that
            # merely mentions "hcaptcha" in earnest never gets here.
            reason = "the search engine returned a bot challenge"
        else:
            reason = "the search engine returned nothing this parser could read"
        obs["search_failed"] = True
        obs["search_error"] = f"no search results were obtained: {reason}"
        logger.warning(
            "BF-769: web_search obtained no results (%s); reporting failure so "
            "the agent does not answer from memory as though it had searched. "
            "Query length %d chars (not logged: a failed search can carry a "
            "credential the Captain pasted).", reason, len(query),
        )
        return obs

    async def decide(self, observation: dict) -> dict:
        # Short-circuit before the LLM: with no results there is nothing to
        # reason over, and ``act`` discards the output anyway -- so calling the
        # model here spends a request and its latency to produce a string
        # nobody reads, on the path that is already the slowest.
        if observation.get("search_failed"):
            return {
                "action": "search_failed",
                "search_failed": True,
                "search_error": observation.get("search_error", ""),
            }
        return await super().decide(observation)

    async def act(self, decision: dict) -> dict:
        if decision.get("action") == "error":
            return {"success": False, "error": decision.get("reason")}
        if decision.get("search_failed"):
            return {"success": False, "error": decision.get("search_error", "")}
        return {"success": True, "result": decision.get("llm_output", "")}


# ------------------------------------------------------------------
# PageReaderAgent
# ------------------------------------------------------------------

class PageReaderAgent(_FetchGatedMixin, _BundledMixin, CognitiveAgent):
    """Read and summarize a web page (fetched through mesh http_fetch)."""

    agent_type = "page_reader"
    instructions = (
        "You are a page reader agent. When given a URL:\n"
        "1. The system has already fetched the page content for you.\n"
        "2. Extract the main text content from the HTML.\n"
        "3. Summarize the content concisely, focusing on the key information.\n\n"
        "If the page couldn't be fetched, explain what happened. Never invent content."
    )
    intent_descriptors = [
        IntentDescriptor(
            name="read_page",
            # BF-889: ``offset`` is deliberately NOT listed here. The federation
            # MCP server marks every descriptor param required
            # (``mcp_server._project_tools_from_descriptors``), so listing it
            # would break an MCP client that exposes read_page. It is taught by
            # ``usage_hint`` (AD-983a) and the agentic tool schema instead.
            params={"url": "<url>"},
            description="Read and summarize a web page",
            requires_reflect=True,
            usage_hint="[MESH read_page url=<url>] (read & summarize a web page; a long page comes in sections: the result gives the next offset, and [MESH read_page url=<url> offset=<n>] reads on)",
        ),
    ]
    _handled_intents = {"read_page"}
    default_capabilities = [CapabilityDescriptor(can="read_page")]
    _fetch_failure_prefix = "no page was read"

    async def perceive(self, intent: Any) -> dict:
        obs = await super().perceive(intent)
        params = obs.get("params", {})
        url = params.get("url", "")
        if url and self._runtime:
            offset = _parse_offset(params.get("offset"))
            if offset is None:
                # Refused before the fetch: no network call for a request that
                # cannot be served.
                self._report_fetch_failure(
                    obs, "offset must be a whole number of characters, 0 or more"
                )
                return obs
            outcome = await self._fetch_or_fail(obs, url)
            if outcome and outcome.body:
                await self._read_section(obs, outcome, offset)
        return obs

    async def _read_section(self, obs: dict, outcome: FetchOutcome, offset: int) -> None:
        """Put the section at ``offset`` into ``obs``, or report why there is none."""
        try:
            # A worker thread: measured 0.2-0.4 s at the 1 MiB fetch cap,
            # which must not stall the event loop. Pure, own parser per call.
            text = await asyncio.to_thread(html_to_text, outcome.body or "")
        except HtmlTextError:  # no text was extracted: say so, do not guess
            logger.warning(
                "BF-889: %s could not extract text from a %d-character page; "
                "reporting failure (the URL is not logged, as in BF-772)",
                type(self).__name__,
                len(outcome.body or ""),
            )
            self._report_fetch_failure(obs, "the page could not be read as HTML")
            return
        if not text:
            # A script-only page used to reach the model as its own source code.
            self._report_fetch_failure(
                obs, "the page has no readable text once scripts and styles are removed"
            )
            return
        # AD-1337 S6 (#1754): this text goes to the reader's own model, which no seam covers. It is masked before the
        # section is cut, so the section's edge splits no value it holds whole, and the offsets count the masked text.
        # In a worker thread, as above.
        mask = RouteTextMask(secret_masker_of(self._runtime), route="read_page")
        text = await asyncio.to_thread(mask, text)
        if not mask.settle():
            self._report_fetch_failure(obs, "the page text was withheld because secret masking failed")
            return
        if offset >= len(text):
            self._report_fetch_failure(
                obs,
                f"offset={offset} is at or past the end of the page text "
                f"({len(text)} characters)",
            )
            return
        section = _text_section(text, offset)
        obs["fetched_content"] = _with_truncation_notice(
            _with_section_notice(section), outcome
        )
        header = _section_header(section, outcome)
        if header:
            obs[self._RESULT_HEADER_KEY] = header


# ------------------------------------------------------------------
# WeatherAgent
# ------------------------------------------------------------------

class WeatherAgent(_FetchGatedMixin, _BundledMixin, CognitiveAgent):
    """Get current weather for a location (via wttr.in JSON through mesh)."""

    agent_type = "weather"
    instructions = (
        "You are a weather agent. When asked about weather:\n"
        "1. The system has already fetched weather data from wttr.in for you.\n"
        "2. Parse the JSON response to extract current conditions, temperature, humidity, wind.\n"
        "3. Present the weather in a clear, friendly format.\n\n"
        "If the location is ambiguous, make a reasonable assumption and note it."
    )
    intent_descriptors = [
        IntentDescriptor(
            name="get_weather",
            params={"location": "city name"},
            description="Get current weather for a location",
            requires_reflect=True,
        ),
    ]
    _handled_intents = {"get_weather"}
    default_capabilities = [CapabilityDescriptor(can="get_weather")]
    _fetch_failure_prefix = "no weather data was obtained"

    async def perceive(self, intent: Any) -> dict:
        obs = await super().perceive(intent)
        location = obs.get("params", {}).get("location", "")
        if location and self._runtime:
            encoded = urllib.parse.quote_plus(location)
            url = f"https://wttr.in/{encoded}?format=j1"
            outcome = await self._fetch_or_fail(obs, url)
            if outcome and outcome.body:
                obs["fetched_content"] = _with_truncation_notice(
                    _first_section(outcome.body), outcome
                )
        return obs


# ------------------------------------------------------------------
# NewsAgent
# ------------------------------------------------------------------

# Default RSS feeds
_DEFAULT_RSS_FEEDS: dict[str, str] = {
    "reuters": "https://feeds.reuters.com/reuters/topNews",
    "bbc": "https://feeds.bbci.co.uk/news/rss.xml",
    "npr": "https://feeds.npr.org/1001/rss.xml",
}


class NewsAgent(_FetchGatedMixin, _BundledMixin, CognitiveAgent):
    """Get latest news headlines from RSS feeds (fetched through mesh)."""

    agent_type = "news"
    instructions = (
        "You are a news headlines agent. When asked for news:\n"
        "1. The system has already fetched an RSS feed for you.\n"
        "2. The parsed headlines are included in the fetched content.\n"
        "3. Present the top headlines clearly with title and description.\n\n"
        "Default sources: Reuters, BBC, NPR.\n"
        "If the user specifies a source, note which source was used."
    )
    intent_descriptors = [
        IntentDescriptor(
            name="get_news",
            params={"source": "news source (optional)", "topic": "topic (optional)"},
            description="Get latest news headlines",
            requires_reflect=True,
        ),
    ]
    _handled_intents = {"get_news"}
    default_capabilities = [CapabilityDescriptor(can="get_news")]
    _fetch_failure_prefix = "no headlines were obtained"

    async def perceive(self, intent: Any) -> dict:
        obs = await super().perceive(intent)
        source = obs.get("params", {}).get("source", "").lower()

        # Select RSS URL
        rss_url = _DEFAULT_RSS_FEEDS.get(source, _DEFAULT_RSS_FEEDS["reuters"])
        if source and source.startswith("http"):
            rss_url = source

        if self._runtime:
            # The worst shape this fixes: an unserved feed used to arrive as
            # "No headlines found in RSS feed." -- a confident statement about
            # the world produced by a refusal. That sentence now means only
            # what it says: the feed was served and carried no items.
            outcome = await self._fetch_or_fail(obs, rss_url)
            if outcome and outcome.body:
                # Parse RSS XML and extract headlines
                headlines = self._parse_rss(outcome.body)
                # A capped feed yields a short headline list that reads exactly
                # like a genuinely short feed, so the cut has to be stated.
                obs["fetched_content"] = _with_truncation_notice(headlines, outcome)
        return obs

    @staticmethod
    def _parse_rss(xml_text: str) -> str:
        """Extract headlines from RSS XML."""
        items: list[str] = []
        try:
            root = ET.fromstring(xml_text)
            # RSS 2.0: channel/item
            for item in root.iter("item"):
                title = item.findtext("title", "")
                desc = item.findtext("description", "")
                link = item.findtext("link", "")
                if title:
                    entry = f"- {title}"
                    if desc:
                        # Strip HTML from description
                        clean = re.sub(r"<[^>]+>", "", desc).strip()
                        entry += f"\n  {clean[:200]}"
                    if link:
                        entry += f"\n  {link}"
                    items.append(entry)
                if len(items) >= 10:
                    break
        except ET.ParseError:
            return "Failed to parse RSS feed XML."
        if not items:
            return "No headlines found in RSS feed."
        return "\n\n".join(items)
