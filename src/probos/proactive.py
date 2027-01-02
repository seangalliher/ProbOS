"""Proactive Cognitive Loop — periodic idle-think for crew agents (Phase 28b)."""

from __future__ import annotations

import asyncio
import json
import hashlib
import logging
import math
import re
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

# BF-174: Pattern to strip self-monitoring bracket markers that LLMs parrot back.
# Matches [observed], [observed clinical consensus], [surgical validation], etc.
_BRACKET_MARKER_RE = re.compile(
    r'\s*\[(?:observed|analyzed|verified|confirmed|validated|noted|monitored|detected'
    r'|assessed|reviewed|investigated|evaluated|checked|inspected|measured|recorded'
    r'|tracked|surveyed|documented|reported|logged|flagged|identified|resolved'
    r')[^\]]{0,80}\]\s*',
    re.IGNORECASE,
)


def _strip_bracket_markers(text: str) -> str:
    """BF-174: Remove self-monitoring bracket markers from agent output."""
    return _BRACKET_MARKER_RE.sub(' ', text).strip()

from probos.config import format_trust
from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_PROACTIVE, active_stop
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_PROACTIVE, observe_attention  # AD-1393 S3a
from probos.cognitive.added_sources import AddedSources, note_added, noting_added  # AD-1459 (#2325)
from probos.cognitive.context_ages import (  # AD-1444, AD-1453 (#2316); AD-1454 (#2325)
    NOT_READ_KEY,
    READINGS_KEY,
    SourceReadings,
    add_ages,
)
from probos.execution.workspace_results import await_result_task  # BF-1180: the shared wait that outlasts a cancel
from probos.cognitive.ward_room_read_shadow import (  # AD-1438 (#2311)
    READ_FAILED,
    READ_SKIPPED,
    READ_THOUGHT,
    WardRoomReadShadow,
)
from probos.ward_room.origins import ORIGIN_REFUSED, take_source  # AD-1443 (#2320)
from probos.ward_room.unread import (  # BF-1174 (#2312)
    MAX_WINDOW_ITEMS,
    NO_REPLY_NEEDED,
    ReadUpTo,
    awaiting_items,
    left_out_notice,
)
from probos.crew_profile import Rank
from probos.callsign_grammar import CHALLENGE_TAG_PATTERN  # BF-1073 (#2143 F12): the one CHALLENGE tag grammar
from probos.crew_utils import is_crew_agent
from probos.cycle_trace import cycle_scope, result_cycle_id  # AD-1360 (#1828)
from probos.cognitive.cognitive_agent import SHED_METADATA_KEY, CognitiveAgent
from probos.duty_schedule import DutySchedule
from probos.event_persistence import ROUTED_CATEGORY
from probos.events import EventType
from probos.duty_schedule import DutyScheduleTracker
from probos.earned_agency import AgencyLevel, agency_from_rank, can_think_proactively
from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
from probos.cognitive.dm_sanity_gate import apply_dm_sanity
from probos.cognitive.action_accounting import settle_intended_actions  # BF-934
from probos.cognitive.action_billets import withdrawal_reason  # BF-976
from probos.cognitive.proposal_block import PROPOSAL_PATTERN, parse_proposal_block  # BF-934
from probos.cognitive.orientation import OrientationContext, count_agent_episodes, derive_watch_section
from probos.cognitive.provenance import iso_utc, record_write_time
from probos.cognitive.skill_catalog import read_skill_standing  # BF-1076 (#2143 J7)
from probos.knowledge.claim_currency import context_read_now, context_read_scope, reply_currency_at  # AD-1458 (#2316)
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
from probos.types import AnchorFrame, IntentMessage, Priority
from probos.utils import format_duration
from probos.ward_room.content_firewall import strip_unverified_label  # BF-934 A5
from probos.ward_room.cut_notice import (  # BF-1020 S1 and S3 (#1931)
    MEMORY_SOURCE_KEY,
    SELF_POST_PREVIEW_CHARS,
    activity_text,
    episode_source_notice,
    preview_cut_notice,
)

if TYPE_CHECKING:
    from probos.cognitive.belief_shadow import BeliefShadowRecorder
    from probos.cognitive.divergence_conflicts import DivergenceConflicts
    from probos.cognitive.novelty_gate import NoveltyGate
    from probos.cognitive.perception_receipts import PerceptionReceipts
    from probos.cognitive.standing_interests import StandingInterestService
    from probos.config import DutyScheduleConfig, ProactiveCognitiveConfig, WardRoomConfig
    from probos.knowledge.store import KnowledgeStore
    from probos.runtime import ProbOSRuntime
    from probos.substrate.vessel_clock import VesselClock
    from probos.ward_room_pipeline import PostBudget

logger = logging.getLogger(__name__)


# AD-635f: Per-domain recency caps for clinical telemetry context injection.
# Module-level constants (NOT config) — signal-density tuning for LLM context.
_DREAM_RECENT_LIMIT = 5
_CHAIN_TRACE_RECENT_LIMIT = 5
_BREAKER_RECENT_LIMIT = 5


# AD-924: agent-facing trigger for ad-hoc group chats. Matches
# [GROUP_CHAT title="Short room name" @cs,@cs] optional first message [/GROUP_CHAT]
# group(1)=title, group(2)=participant blob (>=1 named ref required), group(3)=body.
_GROUP_CHAT_PATTERN = re.compile(
    r'\[GROUP_CHAT\s+title="([^"]+)"\s+([^\]]+?)\]'  # 1=title, 2=participant blob
    r'\s*(.*?)'                                       # 3=optional first message
    r'\[/GROUP_CHAT\]',
    re.DOTALL | re.IGNORECASE,
)


# AD-927: agent-facing trigger to deposit a versioned artifact into the
# agent's task room (AD-925). Matches [ARTIFACT name="Final report"] body [/ARTIFACT].
# group(1)=name, group(2)=body (text/markdown written inline).
_ARTIFACT_PATTERN = re.compile(
    r'\[ARTIFACT\s+name="([^"]+)"\s*\]'  # 1=name
    r'(.*?)'                              # 2=body
    r'\[/ARTIFACT\]',
    re.DOTALL | re.IGNORECASE,
)


# AD-928: agent-facing "show your work" status protocol. Matches a progress
# narration [STATUS]...[/STATUS] or a final result [STATUS final]...[/STATUS]
# posted into the agent's task room (AD-925). group(1)=" final" marker or None,
# group(2)=body (the status / final-result text).
_STATUS_PATTERN = re.compile(
    r'\[STATUS(\s+final)?\s*\]'  # 1=optional " final" marker
    r'(.*?)'                     # 2=body
    r'\[/STATUS\]',
    re.DOTALL | re.IGNORECASE,
)


# AD-612 / BF-874 (#1429): the [DM @callsign] ... [/DM] action tag. The callsign runs to the
# first closing bracket, so a multi-word callsign ("Number One") parses; the character class
# and the 64-character bound are those of the AD-1229 title reader
# (``ward_room.receipt_facts._ADDRESSED_TITLE_RE``), so a delivered DM's title is one it reads.
# Tier 1+2 is a closed block whose body cannot cross another [DM tag; tier 3 is an unclosed
# block whose body runs to the next [DM tag or the end of the text.
_DM_OPEN_TAG = r'\[DM\s+@?([^\[\]\r\n]{1,64})\]'
_DM_CLOSED_PATTERN = re.compile(_DM_OPEN_TAG + r'\s*((?:(?!\[DM\s).)*?)\[/DM\]', re.DOTALL | re.IGNORECASE)
_DM_UNCLOSED_PATTERN = re.compile(_DM_OPEN_TAG + r'\s*(.+?)(?=\[DM\s|\Z)', re.DOTALL | re.IGNORECASE)
# BF-874: DM syntax the two tiers could not read -- an opening tag with no space after DM, a
# callsign past the bound, no closing bracket -- goes WITH its body: every other [DM word and
# [/DM] is paired by depth, and an opener nothing closes takes the rest of the text (the tier-3
# rule). A [/DM] nothing opened takes the text back to the block before it (a nested or doubled
# closer ends a body the first one did not). Removing only a tag posts its body, which is what
# BF-203's catch-all does (measured).
_DM_TAG_PATTERN = re.compile(r'\[\s*(?:(?P<close>/\s*DM\s*\])|DM\b)', re.IGNORECASE)


@dataclass(frozen=True)
class DmStrip:
    """BF-874: a text with every DM block removed, and how many of each kind went."""

    text: str
    readable: int
    unreadable: int
    stray_closers: int


def _dm_step_blocks(text: str) -> list[tuple[int, int]]:
    """BF-874: the spans the DM step reads as blocks -- closed ones, then unclosed ones in what is left."""
    closed = [m.span() for m in _DM_CLOSED_PATTERN.finditer(text)]
    keep = list(zip([0, *(b for _, b in closed)], [*(a for a, _ in closed), len(text)]))
    origin = [i for a, b in keep for i in range(a, b)]
    rest = ''.join(text[a:b] for a, b in keep)
    return closed + [(origin[m.start()], origin[m.end() - 1] + 1) for m in _DM_UNCLOSED_PATTERN.finditer(rest)]


def strip_dm_blocks(text: str) -> DmStrip:
    """BF-874: remove every [DM ...] block, readable or not, and every stray [/DM] with the text before it."""
    readable = sorted(_dm_step_blocks(text))
    spans = list(readable)
    unreadable = strays = depth = opened = bound = k = 0
    for tag in _DM_TAG_PATTERN.finditer(text):
        while k < len(readable) and readable[k][1] <= tag.start():
            bound = max(bound, readable[k][1])
            k += 1
        if k < len(readable) and readable[k][0] <= tag.start():
            continue  # inside a block the DM step reads
        if not tag.group('close'):
            if not depth:
                opened = tag.start()
            depth += 1
        elif depth:
            depth -= 1
            if not depth:
                spans.append((opened, tag.end()))
                unreadable += 1
                bound = tag.end()
        else:
            spans.append((bound, tag.end()))
            strays += 1
    if depth:
        spans.append((opened, len(text)))
        unreadable += 1
    public, pos = [], 0
    for a, b in sorted(spans):
        public.append(text[pos:max(pos, a)])
        pos = max(pos, b)
    public.append(text[pos:])
    return DmStrip(''.join(public).strip(), len(readable), unreadable, strays)


def split_dm_blocks(text: str) -> tuple[str, list[str]]:
    """AD-1156: ``text`` as ``extract_and_execute_dms`` leaves it, and the blocks it
    reads, in the order it sends them: closed ones, then unclosed ones in what is
    left. Sends nothing."""
    blocks = [match.group(0).strip() for match in _DM_CLOSED_PATTERN.finditer(text)]
    rest = _DM_CLOSED_PATTERN.sub('', text).strip()
    blocks += [match.group(0).strip() for match in _DM_UNCLOSED_PATTERN.finditer(rest)]
    return _DM_UNCLOSED_PATTERN.sub('', rest).strip(), blocks


def withhold_dm_blocks(text: str, *, agent_id: str, where: str, dm_step_ran: bool = False) -> str:
    """BF-874: fail closed before agent text is posted -- no DM block, sent or not, is posted.

    A block still here was never sent: its tag could not be read, its author is below
    ``communications.dm_min_rank``, it sat inside a [REPLY] block, or no proactive loop ran.
    ``dm_step_ran``: ``text`` is the DM step's input, whose readable blocks that step already
    sent or dropped with its own log; they are removed but not reported as unsent.
    """
    stripped = strip_dm_blocks(text)
    blocks = stripped.unreadable + (0 if dm_step_ran else stripped.readable)
    if blocks or stripped.stray_closers:
        logger.warning(
            "BF-874: withheld %d unsent DM block(s) (%d unreadable) and %d stray [/DM] (each with the text "
            "before it) from agent %s's %s; none of it was sent or posted",
            blocks, stripped.unreadable, stripped.stray_closers, agent_id, where,
        )
    return stripped.text


# AD-1157: the [NOTEBOOK] action tag, with the classification an agent selects.
# Matches [NOTEBOOK topic-slug] body [/NOTEBOOK] and the newer
# [NOTEBOOK topic-slug private|department|ship] body [/NOTEBOOK].
# group(1)=topic slug, group(2)=optional classification token, group(3)=body.
#
# One compiled pattern because the literal previously existed twice — the
# proactive path and the DM path each carried their own copy, which is how the
# two could accept different syntax without anything failing.
#
# group(2) matches any word rather than an alternation of the valid
# classifications on purpose. An alternation would make an unrecognised token
# fail the *whole* tag match, so `[NOTEBOOK notes fleeet]` would parse as no
# notebook at all and the agent's entry would be silently discarded along with
# its content. Accepting any token and validating it afterwards costs the
# classification (which falls back to the default) and never the entry.
#
# No IGNORECASE: the previous literal had none, and the surrounding action-tag
# vocabulary is upper-case by convention.
_NOTEBOOK_PATTERN = re.compile(
    r'\[NOTEBOOK\s+([\w-]+)'      # 1=topic slug
    r'(?:\s+([\w-]+))?\]'         # 2=optional classification token
    r'(.*?)'                      # 3=body
    r'\[/NOTEBOOK\]',
    re.DOTALL,
)


def split_notebook_blocks(text: str) -> tuple[str, list[str]]:
    """AD-1156: ``text`` as the notebook writer leaves it -- every block it reads
    removed, the rest trimmed -- and the entries it would save: each non-empty
    body, trimmed, in order. Saves nothing."""
    bodies = [match.group(3).strip() for match in _NOTEBOOK_PATTERN.finditer(text)]
    return _NOTEBOOK_PATTERN.sub("", text).strip(), [body for body in bodies if body]


def carries_actionable_block(text: str) -> bool:
    """BF-934: whether *text* holds a block the extractor would carry out: a proposal it can file, or a notebook entry with a body.

    An output that withdraws the observation with ``[NO_RESPONSE]`` but still carries one is read for its blocks, not discarded as silence."""
    return parse_proposal_block(text).valid or bool(split_notebook_blocks(text)[1])


_BLOCK_BREAK = "\f"  # whitespace, not a line break: what a removed block leaves while the blocks are found (withdrawal_outside_blocks)


def withdrawal_outside_blocks(text: str) -> str | None:
    """BF-976 (#1807): the reason of the first ``[WITHDRAWN]`` line in *text* outside its notebook and proposal blocks, or None.

    A marker inside one of those blocks is that block's own text and is carried out with it, as it was before the line existed: only a line the model wrote outside
    them withdraws the observation. The blocks come out with the patterns the extractor takes them out with: the notebook blocks, then every strict proposal block,
    filed or refused (it also removes ``[READ_NOTEBOOK]`` tags and ``[NOTE]`` blocks between the two, which this does not). The extractor joins the text around a removed
    notebook block, so while the blocks are found each removed block is a form feed: whitespace, which the proposal pattern passes over as it passes over the join, and not
    a line break, which could close a block early or make a closer that the joined text lacks. Then each becomes a line break for the parser, so that no marker forms across
    a removed block and no reason runs on past one. A form feed in the text itself is a space first, as the parser reads it. A proposal tag that only the removal of a
    notebook block completes is one the extractor finds and this does not (contract L7)."""
    view = re.sub(PROPOSAL_PATTERN, _BLOCK_BREAK, _NOTEBOOK_PATTERN.sub(_BLOCK_BREAK, text.replace(_BLOCK_BREAK, " ")), flags=re.DOTALL)
    return withdrawal_reason(view.replace(_BLOCK_BREAK, "\n"))


def _as_read(text: Any) -> str:
    """BF-934: *text* as a person reads "the same words": the case and the spacing aside, every other character kept, so a changed number, sign or mark is a changed text.

    A5: the content firewall's ``[UNVERIFIED ...]`` labels at the start are not words the author wrote. ``create_post`` puts one before the stored body of a flagged reply and the text the
    agent sends has none, so both texts are read without them (``strip_unverified_label``); a reply that itself begins with a label loses it on both sides."""
    return " ".join(strip_unverified_label(str(text or "")).split()).casefold()


def repeats_own_reply(thread: Any, author_id: str, body: str) -> bool:
    """BF-934: whether *body* says, word for word, what the newest live post by *author_id* in the thread (as ``WardRoomService.get_thread`` returns it) says.

    BF-105's check reads no posts (L2), so a reply repeated on every cycle is caught here, on the thread the reply extractor has already fetched; the posts are
    persisted, so a restart changes nothing. Equality, not likeness: a threshold on the words fails for a longer reply in which one value changed ("41 C" and
    "49 C" share all but one word), and a changed fact must be posted. Only the newest live post counts, as AD-614's gate on a DM compares the pair's last body:
    a reply the agent took back and now says again has changed the thread. Two newest posts that differ are no evidence, and a reply worded differently is a new
    reply (L23). The stored body of a reply the content firewall flagged starts with its ``[UNVERIFIED ...]`` label and the reply about to be posted does not: ``_as_read`` removes the
    label from both sides (A5), so a flagged reply that is repeated is a repeat. A thread of another shape is no evidence of a repeat: the check fails open."""
    try:
        wanted = _as_read(body)
        own: list[tuple[float, str]] = []
        stack = list(thread.get("posts", []))
        while stack:
            post = stack.pop()
            stack.extend(post.get("children", []))
            if post.get("author_id") == author_id and not post.get("deleted"):
                own.append((post.get("created_at") or 0.0, _as_read(post.get("body", ""))))
        newest = max((stamp for stamp, _ in own), default=None)
        return bool(wanted) and newest is not None and all(text == wanted for stamp, text in own if stamp == newest)
    except Exception:
        logger.debug("BF-934: the repeated-reply check failed; the reply is allowed", exc_info=True)
    return False

# AD-1157: what an agent may select on the tag. ``fleet`` is deliberately
# absent — a fleet-classified record is level 3 against the ``ship`` scope every
# query on this node uses, so it would be durable, committed and reachable by
# nobody including its author. AD-1140 reached the same conclusion for
# ``publish_finding`` and routes fleet intent to a ship-scope write; a notebook
# tag has no such envelope to record the request in, so the value is simply not
# offered.
_NOTEBOOK_CLASSIFICATIONS = frozenset({"private", "department", "ship"})


def _resolve_notebook_classification(
    token: str | None, *, callsign: str, topic_slug: str,
) -> str | None:
    """AD-1157: map a ``[NOTEBOOK]`` classification token to a stored value.

    Returns ``None`` for *the agent expressed no preference*, which
    :meth:`RecordsStore.write_notebook` reads as "default on create, keep what
    is there on update" (AD-1157a). A recognised token is the agent's own
    choice and is returned as-is, so tagging an existing note re-scopes it in
    either direction.

    An unrecognised token yields ``None`` and a warning naming the offender.
    It is deliberately treated as *no preference* rather than as the default:
    the agent did intend something, we simply could not read it, and acting on
    an unreadable intent by re-scoping an existing note would be a guess
    applied to a document nobody asked to change. The entry is always written
    either way — losing an agent's analysis over a misspelled scope would be a
    far worse outcome than filing it narrowly.
    """
    if not token:
        return None
    if token in _NOTEBOOK_CLASSIFICATIONS:
        return token
    logger.warning(
        "AD-1157: %s tagged notebook %r with unrecognised classification %r; "
        "leaving the entry's classification to the store default. Valid "
        "values are %s.",
        callsign, topic_slug, token,
        ", ".join(sorted(_NOTEBOOK_CLASSIFICATIONS)),
    )
    return None


# BF-1015 S2 (#1904): [READ_NOTEBOOK] reads an entry back up to this many characters, which holds a normal entry whole
# (Ezri's is 1,251). Past it the block says how much it shows. The proactive cycle runs no tool loop, so it cannot page.
NOTEBOOK_READ_BACK_CHARS = 4000
# AD-504's tag, parsed in _extract_and_execute_actions; a read-back notice offers a tag only if it parses.
_READ_NOTEBOOK_TAG_RE = re.compile(r"\[READ_NOTEBOOK\s+([\w-]+)\]")
_READ_BACK_MORE = (
    "[read back: {shown:,} of {total:,} characters of this entry. {tag} reads up to {bound:,} characters of it "
    "next cycle.]"
)
_READ_BACK_REST = "[read back: {shown:,} of {total:,} characters of this entry; the rest is not shown here.]"


def _read_back_cut_notice(topic: Any, shown: str, total: Any) -> str:
    """BF-1015 S2: ``""`` when the read-back is the whole entry, else how much of it the block shows.

    ``total`` is the entry body's length (an int); anything else was not counted and gives no notice. When a
    ``[READ_NOTEBOOK]`` of this topic would show more, the notice gives that tag; otherwise it says the rest is not
    shown.
    """
    if type(total) is not int or total <= len(shown):
        return ""
    tag = f"[READ_NOTEBOOK {topic}]"
    if len(shown) < NOTEBOOK_READ_BACK_CHARS and type(topic) is str and _READ_NOTEBOOK_TAG_RE.fullmatch(tag):
        return _READ_BACK_MORE.format(shown=len(shown), total=total, tag=tag, bound=NOTEBOOK_READ_BACK_CHARS)
    return _READ_BACK_REST.format(shown=len(shown), total=total)


def _notebook_read_back(
    topic: str, snippet: str, frontmatter: Any, *, total_chars: Any = None,
) -> dict[str, Any]:
    """BF-950: the notebook entry self-monitoring reads back, with the entry's own date.

    ``updated`` is when the entry was last written, as ISO-8601 UTC to the second
    (its frontmatter's ``updated``, else ``created``; ``record_write_time``), or
    ``""`` when neither parses. ``revision`` is the frontmatter's ``revision`` when
    that is a positive int, else ``None``: a first write carries no ``revision``
    key, and the read-back does not guess one.
    ``cut_notice`` (BF-1015 S2) states a read-back shorter than its entry.
    """
    fields = frontmatter if type(frontmatter) is dict else {}
    written = record_write_time(fields)
    revision = fields.get("revision")
    return {
        "topic": topic,
        "snippet": snippet,
        "updated": iso_utc(written) if written is not None else "",
        "revision": revision if type(revision) is int and revision >= 1 else None,
        # BF-1015 S2 (#1904): "" for a whole entry; _notebook_block_lines renders it inside the block.
        "cut_notice": _read_back_cut_notice(topic, snippet, total_chars),
    }


def _notebook_index_topic(entry: dict[str, Any]) -> str:
    """BF-950 Amendment 2: the topic an AD-550 index entry shows, always text.

    The frontmatter's ``topic`` when that is non-empty text, else the file's name (the
    last component of its path) without its final ``.md``, or the whole name when
    removing it leaves nothing: the file ``.md`` is shown as ``.md``. The store
    writes ``topic`` only from a non-empty argument (``write_entry``) and every agent
    writer passes the slug as text, so their index is unchanged. The records API can
    store a non-text topic and names the file ``f"{topic}.md"``: a topic text without
    a ``/`` is shown as that text, one containing a ``/`` as the part after its last
    ``/`` (the file lies in a subdirectory), and an empty topic as ``.md`` (L19). A
    topic edited into a number, a null, a list or a blank is named by its file: both
    renderers join the topic into one line, and the topic count hashes it.
    Amendment 3: removing every ``.md`` showed ``notes.md`` and ``notes.md.md`` as one
    name, and ``.md.md`` as an empty one.
    """
    frontmatter = entry.get("frontmatter")
    topic = frontmatter.get("topic") if type(frontmatter) is dict else None
    if isinstance(topic, str) and topic:
        return topic
    name = entry["path"].split("/")[-1]
    slug = name.removesuffix(".md")
    return slug or name


def _parse_hhmm(value: str) -> tuple[int, int]:
    """Parse HH:MM into (hour, minute) for schedule threshold checks."""
    parts = value.split(":", 1)
    hour = int(parts[0])
    minute = int(parts[1]) if len(parts) > 1 else 0
    return hour, minute


def collect_notebook_metrics(runtime: Any, agent_id: str = "") -> dict[str, Any]:
    """AD-553: Collect standardized metrics snapshot for notebook attachment.

    Returns flat dict of metric_name -> value. Degrades gracefully:
    returns empty dict if runtime/VitalsMonitor unavailable.
    """
    metrics: dict[str, Any] = {}
    if runtime is None:
        return metrics

    # VitalsMonitor cached data (no I/O)
    vitals = None
    try:
        for agent in runtime.registry.all():
            if getattr(agent, "agent_type", "") == "vitals_monitor":
                vitals = agent.latest_vitals
                break
    except Exception:
        pass  # Registry unavailable

    if vitals:
        for key in ("trust_mean", "trust_min", "system_health"):
            val = vitals.get(key)
            if val is not None:
                metrics[key] = round(val, 3)

        # Pool health mean
        pool_health = vitals.get("pool_health")
        if pool_health and isinstance(pool_health, dict):
            vals = [v for v in pool_health.values() if isinstance(v, (int, float))]
            if vals:
                metrics["pool_health_mean"] = round(sum(vals) / len(vals), 3)

        # Emergence (AD-557)
        for key in ("emergence_capacity", "coordination_balance"):
            val = vitals.get(key)
            if val is not None:
                metrics[key] = round(val, 3)

        # LLM health
        llm = vitals.get("llm_health")
        if isinstance(llm, dict):
            overall = llm.get("overall")
            if overall:
                metrics["llm_health"] = overall

    # Agent's own trust score
    if agent_id and hasattr(runtime, "trust_network") and runtime.trust_network:
        try:
            score = runtime.trust_network.get_score(agent_id)
            if score is not None:
                metrics["agent_trust"] = round(score, 3)
        except Exception:
            pass

    # Active agent count
    try:
        metrics["active_agents"] = len(runtime.registry.all())
    except Exception:
        pass

    return metrics


def compute_metrics_delta(
    old_metrics: dict[str, Any],
    new_metrics: dict[str, Any],
    *,
    min_numeric_delta: float = 0.01,
) -> dict[str, Any]:
    """AD-553: Compute delta between two metrics snapshots.

    Returns dict of metric_name -> delta for numeric values that changed
    by more than min_numeric_delta, and "old -> new" strings for changed
    string values. Returns empty dict if no meaningful changes.
    """
    delta: dict[str, Any] = {}
    all_keys = set(old_metrics) | set(new_metrics)

    for key in sorted(all_keys):
        old_val = old_metrics.get(key)
        new_val = new_metrics.get(key)

        if old_val is None or new_val is None:
            continue  # Skip if either side is missing

        if isinstance(old_val, (int, float)) and isinstance(new_val, (int, float)):
            diff = new_val - old_val
            if abs(diff) >= min_numeric_delta:
                delta[key] = round(diff, 3)
        elif isinstance(old_val, str) and isinstance(new_val, str):
            if old_val != new_val:
                delta[key] = f"{old_val} \u2192 {new_val}"

    return delta


@dataclass
class ProactiveStatusSnapshot:
    """Runtime-facing proactive status projection for API/UI surfaces."""

    next_inbox_scan: str
    next_calendar_scan: str
    work_hours_active: bool
    quiet_hours_active: bool
    last_scan_count: dict[str, int]


_PROACTIVE_SCAN_INSTRUCTIONS = (
    "You are a policy-governed proactive scan coordinator. "
    "Your role is to evaluate scan eligibility and emit heartbeat-tagged scan intents."
)


class ProactiveScanAgent(CognitiveAgent):
    """Periodic policy-gated scan selector for inbox/calendar/teams."""

    agent_type = "proactive_scan"
    tier = "utility"
    instructions = _PROACTIVE_SCAN_INSTRUCTIONS

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("pool", "operations_scheduler")
        super().__init__(**kwargs)

    async def perceive(self, intent: dict[str, Any] | None = None) -> IntentMessage:
        """Build a heartbeat-tagged proactive_scan intent with allowed scan types."""
        schedule: DutySchedule | None = getattr(self._runtime, "duty_schedule", None)
        scan_types = ["inbox", "calendar", "teams"]
        if schedule is None:
            return IntentMessage(
                intent="proactive_scan",
                params={
                    "scan_types": [],
                    "tagged_as": "heartbeat",
                    "suppressed_reasons": {kind: "policy_unavailable" for kind in scan_types},
                },
            )

        now = datetime.now()
        allowed: list[str] = []
        suppressed: dict[str, str] = {}
        for scan_type in scan_types:
            if schedule.should_scan(scan_type, now):
                allowed.append(scan_type)
            else:
                suppressed[scan_type] = schedule.reason_code(scan_type, now)

        return IntentMessage(
            intent="proactive_scan",
            params={
                "scan_types": allowed,
                "tagged_as": "heartbeat",
                "suppressed_reasons": suppressed,
            },
        )


def _install_root() -> Path:
    """AD-1025b: the ProbOS install/repo root. ``src/probos/proactive.py`` ->
    ``parents[2]`` (probos->src->root). Mirrors ``__main__.py``'s ``project_root``
    and ``piper_backend._probos_root`` (the bundled ``tools/`` anchor). NEVER the
    CWD."""
    return Path(__file__).resolve().parents[2]


class DailyBriefingScheduler:
    """Daily briefing trigger with once-per-day persistence and dismiss support."""

    def __init__(
        self,
        *,
        duty_schedule: DutySchedule,
        runtime: Any | None = None,
        state_path: Path | None = None,
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._duty_schedule = duty_schedule
        self._runtime = runtime
        self._state_path = state_path or (_install_root() / "data" / "briefing_state.json")
        self._now_fn = now_fn or datetime.now

    async def trigger_briefing_if_time(self) -> bool:
        """Trigger a briefing once per day after briefing-time threshold."""
        now = self._now_fn()
        if not self._duty_schedule.work_hours.is_active(now):
            return False

        state = self._load_state()
        day_key = now.date().isoformat()
        if day_key in state.get("dismissed_days", []):
            return False
        if state.get("last_triggered_day") == day_key:
            return False
        if not self._is_briefing_time_reached(now):
            return False

        last_reminder_ts = float(state.get("last_reminder_ts", 0.0))
        reminder_gap = now.timestamp() - last_reminder_ts
        if reminder_gap < float(self._duty_schedule.briefing_reminder_throttle_sec):
            return False

        state["last_triggered_day"] = day_key
        state["last_reminder_ts"] = now.timestamp()
        self._save_state(state)

        rt = self._runtime
        if rt is not None and hasattr(rt, "emit_event"):
            try:
                rt.emit_event(
                    EventType.TASK_SCHEDULED,
                    {
                        "task_kind": "daily_briefing",
                        "scheduled_at": now.timestamp(),
                        "source": "ad-752",
                    },
                )
            except Exception:
                logger.warning(
                    "AD-752: daily briefing emit failed; briefing state persisted and will retry naturally",
                    exc_info=True,
                )
        return True

    def dismiss_for_today(self) -> None:
        """Persist explicit captain dismissal for the current local day."""
        now = self._now_fn()
        state = self._load_state()
        day_key = now.date().isoformat()
        dismissed_days = list(state.get("dismissed_days", []))
        if day_key not in dismissed_days:
            dismissed_days.append(day_key)
        state["dismissed_days"] = dismissed_days[-30:]
        self._save_state(state)

    def _is_briefing_time_reached(self, dt: datetime) -> bool:
        hour, minute = _parse_hhmm(self._duty_schedule.daily_briefing_time)
        return (dt.hour, dt.minute) >= (hour, minute)

    def _load_state(self) -> dict[str, Any]:
        if not self._state_path.exists():
            return {}
        try:
            return json.loads(self._state_path.read_text(encoding="utf-8"))
        except Exception:
            logger.warning(
                "AD-752: briefing state unreadable at %s; resetting state to empty",
                self._state_path,
                exc_info=True,
            )
            return {}

    def _save_state(self, state: dict[str, Any]) -> None:
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        self._state_path.write_text(
            json.dumps(state, ensure_ascii=True, sort_keys=True, indent=2),
            encoding="utf-8",
        )


def build_proactive_status_snapshot(runtime: Any) -> ProactiveStatusSnapshot:
    """Build status payload for Ward Room proactive visibility endpoint."""
    duty_schedule: DutySchedule | None = getattr(runtime, "duty_schedule", None)
    now = datetime.now()
    default_counts = {"inbox": 0, "calendar": 0, "teams": 0}
    counts = dict(getattr(runtime, "proactive_last_scan_count", default_counts) or default_counts)

    if duty_schedule is None:
        return ProactiveStatusSnapshot(
            next_inbox_scan=now.isoformat(),
            next_calendar_scan=now.isoformat(),
            work_hours_active=False,
            quiet_hours_active=False,
            last_scan_count=counts,
        )

    next_inbox = duty_schedule.next_scan_window("inbox", now)
    next_calendar = duty_schedule.next_scan_window("calendar", now)
    return ProactiveStatusSnapshot(
        next_inbox_scan=next_inbox.isoformat(),
        next_calendar_scan=next_calendar.isoformat(),
        work_hours_active=duty_schedule.work_hours.is_active(now),
        quiet_hours_active=duty_schedule.quiet_hours.is_active(now),
        last_scan_count=counts,
    )


def _distinct_post_authors(posts: list) -> set[str]:
    """AD-1079: walk the nested Ward Room post tree, collecting distinct author
    ids (the count of crew actively contributing to a thread)."""
    authors: set[str] = set()
    stack = list(posts or [])
    while stack:
        p = stack.pop()
        if not isinstance(p, dict):
            continue
        aid = p.get("author_id")
        if aid:
            authors.add(str(aid))
        kids = p.get("children")
        if kids:
            stack.extend(kids)
    return authors


def should_suggest_escalation(
    distinct_crew: int, post_count: int, *, min_crew: int, min_posts: int,
) -> bool:
    """AD-1079: a Ward Room thread is a group-chat candidate when several
    distinct crew have sustained a multi-post exchange. Pure + conservative —
    both floors must clear, and never below 2 (a room needs >=2 crew)."""
    return distinct_crew >= max(2, min_crew) and post_count >= max(2, min_posts)


class ProactiveCognitiveLoop:
    """Periodic idle-think cycle for crew agents.

    Every ``interval`` seconds, iterates crew agents sequentially.
    For each agent with sufficient trust (Lieutenant+), gathers recent
    context (episodic memory, bridge alerts, system events) and sends
    a ``proactive_think`` intent. If the agent's LLM produces a meaningful
    response (not ``[NO_RESPONSE]``), creates a Ward Room thread in the
    agent's department channel.

    Follows the InitiativeEngine pattern: asyncio.create_task, fail-open,
    CancelledError propagation.
    """

    # BF-039: Cold-start episode dampening — 3x cooldown for this window
    COLD_START_WINDOW_SECONDS = 600  # 10 minutes

    # AD-1228: class default -- seven suites build this loop via ``__new__`` or
    # ``MagicMock(spec=...)`` (H-12), so the attribute must exist without __init__.
    _standing_interests: "StandingInterestService | None" = None

    def __init__(
        self,
        *,
        interval: float = 120.0,
        cooldown: float = 300.0,
        on_event: Callable[[dict], Any] | None = None,
    ) -> None:
        self._interval = interval
        self._cooldown = cooldown
        self._on_event = on_event
        self._last_proactive: dict[str, float] = {}  # agent_id -> monotonic timestamp
        self._agent_cooldowns: dict[str, float] = {}  # agent_id -> override cooldown (seconds)
        self._cooldown_reasons: dict[str, str] = {}  # agent_id -> reason text (AD-505)
        self._knowledge_store: KnowledgeStore | None = None  # AD-415: Set by runtime for persistence
        self._task: asyncio.Task | None = None
        self._runtime: ProbOSRuntime | None = None  # Set via set_runtime()
        self._started_at: float = time.monotonic()  # BF-039: cold-start reference
        self._config: ProactiveCognitiveConfig | None = None   # Set via set_config()
        self._duty_tracker: DutyScheduleTracker | None = None
        self._circuit_breaker = CognitiveCircuitBreaker()
        self._budget_exhausted: dict[str, float] = {}  # AD-617b: agent_id -> exhaustion timestamp
        self._notified_dm_threads: set[str] = set()  # BF-082: dedup guard
        self._dm_send_cooldowns: dict[str, float] = {}  # BF-163: per-agent DM send rate limit
        self._reply_cooldowns: dict[str, float] = {}  # BF-171: per-agent per-channel reply cooldown
        self._last_dm_body: dict[str, str] = {}  # AD-614: self-similarity gate
        self._notified_dm_threads_reset: float = time.monotonic()  # hourly reset
        self._dm_response_counts: dict[str, list[float]] = {}  # BF-257: agent_id -> [timestamps]
        self._dm_pair_counts: dict[str, list[float]] = {}      # BF-257: "a_id:b_id" -> [timestamps]
        self._pending_notebook_reads: dict[str, str] = {}  # AD-504: agent_id -> topic_slug
        # AD-1077: agent_id -> one-shot self-note delivered on the next proactive
        # cycle when a [GROUP_CHAT] attempt is suppressed (operant feedback so the
        # behavior does not extinguish on a silent failure).
        self._gc_coaching: dict[str, str] = {}
        self._standing_interests = None  # AD-1228: set_standing_interests()
        self._source_readings = SourceReadings()  # AD-1453 (#2316): empty until an answer with ages or receipts on
        self._belief_shadow: "BeliefShadowRecorder | None" = None  # AD-1426: set_belief_shadow()
        self._divergence_conflicts: "DivergenceConflicts | None" = None  # AD-1427 S2a: set_divergence_conflicts()
        self._llm_failure_count: int = 0  # BF-069: consecutive proactive failures
        self._llm_status: str = "operational"  # AD-576: "operational" | "degraded" | "offline"
        self._llm_offline_since: float = 0.0   # AD-576: monotonic timestamp of first failure
        self._orientation_service: Any = None  # AD-567g: Late-bound
        self._novelty_gate: "NoveltyGate | None" = None  # AD-493: Set via set_novelty_gate()
        self._trait_adaptive_enabled: bool = True  # AD-494: trait-adaptive circuit breaker
        self._qualification_config = None  # AD-595e: late-bound
        self._billet_registry = None         # AD-595e: late-bound
        # AD-572d-i: interruptible-wait — replaces bare ``asyncio.sleep`` in
        # ``_think_loop`` so external triggers (DM arrival, Captain message,
        # high-priority intent) can wake the loop early. ``_wakeup`` is set
        # by callers via ``trigger_wakeup()``; the think loop awaits
        # ``wait_for(_wakeup.wait(), interval)`` and clears the event each cycle.
        self._wakeup: asyncio.Event | None = None

    def set_orientation_service(self, svc: Any) -> None:
        """AD-567g / BF-113: Set orientation service (public setter for LoD)."""
        self._orientation_service = svc

    def set_novelty_gate(self, gate: "NoveltyGate") -> None:
        """AD-493: Set novelty gate (public setter for LoD)."""
        self._novelty_gate = gate

    def set_standing_interests(self, service: "StandingInterestService | None") -> None:
        """AD-1228: attach the notice source (None detaches). Public setter (LoD)."""
        self._standing_interests = service

    def set_belief_shadow(self, recorder: "BeliefShadowRecorder | None") -> None:
        """AD-1426: attach the belief-revision shadow recorder (None detaches). Public setter (LoD)."""
        self._belief_shadow = recorder

    def set_divergence_conflicts(self, holder: "DivergenceConflicts | None") -> None:
        """AD-1427 S2a: attach the holder of AD-554 divergences in working memory (None detaches). Public setter (LoD)."""
        self._divergence_conflicts = holder

    #: AD-1438 (#2311): the counter of posts marked read but never shown; None (the default) counts nothing.
    _ward_room_read_shadow: WardRoomReadShadow | None = None

    def set_ward_room_read_shadow(self, shadow: WardRoomReadShadow | None) -> None:
        """AD-1438: attach the read counter (None detaches). Public setter (LoD)."""
        self._ward_room_read_shadow = shadow

    #: BF-1174 (#2312): read each channel from the saved position; False (the default) keeps the reads of one cooldown.
    _from_saved_position: bool = False
    #: BF-1174: the context key that carries a ReadUpTo from the gather to the think; it never reaches the agent.
    _READ_UP_TO = "_ward_room_read_up_to"

    def set_read_from_saved_position(self, enabled: bool) -> None:
        """BF-1174: turn the read from the saved position on or off. Public setter (LoD)."""
        self._from_saved_position = enabled

    #: AD-1454 (#2325): writes a receipt of what each think was given; None (the default) writes none.
    _perception_receipts: PerceptionReceipts | None = None

    def set_perception_receipts(self, receipts: PerceptionReceipts | None) -> None:
        """AD-1454: attach the writer of perception receipts (None detaches). Public setter (LoD)."""
        self._perception_receipts = receipts

    @property
    def _notes_readings(self) -> bool:
        """AD-1454: the gather notes when each source was read, for the line of a failed one (AD-1453) or a receipt."""
        return self._context_ages or self._perception_receipts is not None

    #: AD-1444 (#2316): give each gathered item its age and note a source that could not be read; False adds neither.
    _context_ages: bool = False

    def set_context_ages(self, enabled: bool) -> None:
        """AD-1444: turn the ages and the lines for a failed source on or off. Public setter (LoD)."""
        self._context_ages = enabled

    #: AD-1453 (#2316): tells how long the ship ran since an item was made; None (the default) leaves that out.
    _vessel_clock: VesselClock | None = None

    def set_vessel_clock(self, clock: VesselClock | None) -> None:
        """AD-1453: attach the ship's vessel clock (None detaches). Public setter (LoD)."""
        self._vessel_clock = clock

    async def _gather_unread_ward_room(
        self, context: dict[str, Any], agent: Any, channels: tuple[tuple[Any, str, int], ...], own: set[str], router: Any,
    ) -> None:
        """BF-1174 (#2312): show each channel's newest unread items and say how many more there are.

        ``channels`` holds (channel or None, the label an item carries, the most items shown). Nothing is saved here:
        the context gets a ``ReadUpTo``, which the think saves once it has answered. An item made in this very clock
        tick is not read, so none can appear later behind the position. A channel the agent does not belong to is read
        one cooldown back. At most the newest ``MAX_WINDOW_ITEMS`` of a channel are read; past that the notice says so.
        """
        ward_room = self._runtime.ward_room
        saved = await ward_room.get_last_seen(agent.id)
        now = time.time()
        window = self._agent_cooldowns.get(agent.id, self._default_cooldown)
        activity: list[dict[str, Any]] = []
        notices: list[str] = []
        positions: dict[str, float] = {}
        left_out: set[str] = set()
        not_waiting: set[str] = set()
        floors: dict[str, tuple[float, str]] = {}
        for channel, label, limit in channels:
            if channel is None:
                continue
            after = saved.get(channel.id, now - window)
            items = await ward_room.list_items_between(agent.id, channel.id, after, math.nextafter(now, 0.0))
            if not items:
                continue
            waiting = awaiting_items(items, agent_id=agent.id, own=own, router=router)
            not_waiting.update({item["post_id"] for item in items} - {item["post_id"] for item in waiting})
            chosen = waiting[-limit:]
            wanted = {item["post_id"] for item in chosen}
            shown: set[str] = set()
            if chosen:
                since = math.nextafter(chosen[0]["created_at"], 0.0)  # that read starts after ``since``: keep the oldest
                for item in await ward_room.get_recent_activity(channel.id, since=since, limit=MAX_WINDOW_ITEMS):
                    if item["post_id"] not in wanted:
                        continue
                    text = activity_text(item)
                    if item.get("thread_mode") == "inform":
                        text = f"{text}\n{NO_REPLY_NEEDED}"
                    activity.append({
                        "type": item["type"], "author": item["author"], "body": text,
                        **({"channel": label} if label else {}), "net_score": item["net_score"],
                        "post_id": item["post_id"], "thread_id": item["thread_id"], "created_at": item["created_at"],
                    })
                    shown.add(item["post_id"])
                if not shown:
                    continue  # every chosen post is gone from the second read: pass nothing this time
            rest = [item for item in waiting if item["post_id"] not in shown]
            in_part = len(items) >= MAX_WINDOW_ITEMS  # older items may stand behind a full list; the agent is told so
            if in_part:
                floors[channel.id] = (items[0]["created_at"], items[0]["post_id"])
            if rest or in_part:
                left_out.update(item["post_id"] for item in rest)
                oldest = items[0] if in_part else rest[0]
                age = format_duration(now - oldest["created_at"])
                notices.append(left_out_notice(len(rest), channel.name, age, in_part=in_part))
            positions[channel.id] = items[-1]["created_at"]
        if activity:
            context["ward_room_activity"] = activity
        if notices:
            context["ward_room_left_out"] = notices
        context[self._READ_UP_TO] = ReadUpTo(positions, frozenset(left_out), frozenset(not_waiting), floors)

    async def _save_read_positions(self, agent_id: str, read: ReadUpTo) -> None:
        """BF-1174 (#2312): move the agent's positions to what this think accounted for. A failure is logged, and the
        channel's posts are then shown again."""
        for channel_id, up_to in read.positions.items():
            try:
                await self._runtime.ward_room.update_last_seen(agent_id, channel_id, up_to=up_to)
            except Exception:
                logger.warning(
                    "BF-1174: the read position of %s in channel %s was not saved; its posts are shown again",
                    agent_id, channel_id, exc_info=True,
                )

    def _own_names(self, agent: Any) -> set[str]:
        """The names ``agent`` posts under, as ``_gather_context`` builds them (BF-032)."""
        names = {agent.id, agent.agent_type}
        registry = getattr(self._runtime, "callsign_registry", None)
        callsign = registry.get_callsign(agent.agent_type) if registry else ""
        return names | {callsign} if callsign else names

    @staticmethod
    def _was_answered(result: Any) -> bool:
        """AD-1438 (#2311): the agent answered this think; [NO_RESPONSE] is an answer, a think it shed (AD-672) is not."""
        shed = (getattr(result, "metadata", None) or {}).get(SHED_METADATA_KEY) is True
        return bool(result and result.success and result.result) and not shed

    async def _write_receipt(
        self, agent_id: str, readings: dict[Any, Any], context_parts: dict[str, Any], read: ReadUpTo | None, result: Any,
        added: AddedSources | None,
    ) -> dict[str, Any] | None:
        """AD-1454 (#2325): write the receipt of one think; returns the columns that its other rows share.

        None while receipts are off, and for a think whose gather read none of the sources.
        """
        if self._perception_receipts is None or not readings:
            return None
        return await self._perception_receipts.record(
            agent_id, readings=readings, context_parts=context_parts, read=read,
            outcome=READ_THOUGHT if self._was_answered(result) else READ_FAILED,
            cycle_id=result_cycle_id(result), added=added,
        )

    async def _record_think(
        self, agent: Any, marks: dict[str, float] | None, readings: dict[Any, Any], context_parts: dict[str, Any],
        read: ReadUpTo | None, result: Any, added: AddedSources | None,
    ) -> None:
        """AD-1454 (#2325): the records of a think that has ended: its receipt, then the counter's rows (AD-1438)."""
        receipt = await self._write_receipt(agent.id, readings, context_parts, read, result, added)
        if marks is not None:  # AD-1438: a think without an answer showed nothing
            await self._settle_ward_room_reads(
                agent, marks, READ_THOUGHT if self._was_answered(result) else READ_FAILED, context_parts,
                read=read, receipt=receipt,
            )

    async def _settle_ward_room_reads(
        self, agent: Any, marks: dict[str, float], outcome: str, context_parts: dict[str, Any],
        *, read: ReadUpTo | None = None, receipt: dict[str, Any] | None = None,
    ) -> None:
        """AD-1438: hand the counter what this think showed: the context's posts, or none when no answer came.

        ``read`` is what the gather read (BF-1174, #2312). It counts for nothing without an answer: the agent was then
        told of no post that was left out.
        """
        activity = context_parts.get("ward_room_activity", []) if outcome == READ_THOUGHT else []
        told = read if read is not None and outcome == READ_THOUGHT else ReadUpTo()
        await self._ward_room_read_shadow.settle(
            agent.id, marks, outcome=outcome, own=lambda: self._own_names(agent),
            shown={item["post_id"] for item in activity if item.get("post_id")},
            router=getattr(self._runtime, "ward_room_router", None),
            left_out=told.left_out, not_waiting=told.not_waiting, floors=told.floors,
            receipt=receipt,  # AD-1454 (#2325): None while receipts are off, and for a think that was skipped
        )

    def set_qualification_config(self, config: Any) -> None:
        """AD-595e: Set qualification enforcement config."""
        self._qualification_config = config

    def set_billet_registry(self, registry: Any) -> None:
        """AD-595e: Set billet registry for qualification checks."""
        self._billet_registry = registry

    def _ensure_agent_traits_registered(self, agent: Any) -> None:
        """AD-494: Lazily register personality traits with circuit breaker.

        Called once per agent on first proactive think. Loads seed profile
        and extracts Big Five scores. Log-and-degrade on any failure.
        """
        if not getattr(self, '_trait_adaptive_enabled', True):
            return
        agent_id = agent.id
        if self._circuit_breaker.has_agent_traits(agent_id):
            return
        try:
            from probos.crew_profile import PersonalityTraits, load_seed_profile
            profile = load_seed_profile(agent.agent_type)
            if profile and "personality" in profile:
                traits = PersonalityTraits.from_dict(profile["personality"])
                self._circuit_breaker.set_agent_traits(
                    agent_id,
                    openness=traits.openness,
                    conscientiousness=traits.conscientiousness,
                    extraversion=traits.extraversion,
                    agreeableness=traits.agreeableness,
                    neuroticism=traits.neuroticism,
                )
                logger.debug(
                    "AD-494: Registered trait thresholds for %s (%s)",
                    getattr(agent, 'callsign', agent.agent_type),
                    agent.agent_type,
                )
        except Exception:
            logger.debug("AD-494: Failed to load traits for %s, using defaults", agent_id, exc_info=True)

    async def _check_duty_qualification(self, agent: Any, duty: Any) -> bool:
        """AD-595e: Qualification gate for proactive duty dispatch.

        Returns True if agent is qualified (or gate is disabled/degraded),
        False if blocked. Shadow mode logs but returns True.
        """
        if not self._qualification_config:
            return True
        if not getattr(self._qualification_config, 'enforcement_enabled', False):
            return True
        if not self._billet_registry:
            return True

        try:
            standing = await self._billet_registry.get_qualification_standing(
                agent.agent_type, agent_id=agent.id,
            )
            if standing.get("qualified", True):
                return True

            log_only = getattr(self._qualification_config, 'enforcement_log_only', True)
            payload = {
                "gate": "duty_dispatch",
                "agent_id": agent.id,
                "agent_type": agent.agent_type,
                "callsign": getattr(agent, 'callsign', agent.agent_type),
                "duty_id": getattr(duty, 'duty_id', ''),
                "missing": standing.get("missing", []),
                "log_only": log_only,
            }
            if self._on_event:
                self._on_event({
                    "type": EventType.QUALIFICATION_GATE_BLOCKED.value,
                    "data": payload,
                })

            if log_only:
                logger.info(
                    "AD-595e: Duty gate (shadow): %s missing %s for duty %s",
                    agent.agent_type, standing.get("missing", []),
                    getattr(duty, 'duty_id', ''),
                )
                return True  # Shadow — allow
            else:
                logger.warning(
                    "AD-595e: Duty gate BLOCKED: %s missing %s for duty %s",
                    agent.agent_type, standing.get("missing", []),
                    getattr(duty, 'duty_id', ''),
                )
                return False  # Blocked
        except Exception:
            logger.debug("AD-595e: Duty qualification gate error — allowing", exc_info=True)
            return True

    def set_runtime(self, runtime: ProbOSRuntime) -> None:
        """Wire the runtime reference (provides registry, trust, WR, memory, etc.)."""
        self._runtime = runtime

    def set_config(self, config: ProactiveCognitiveConfig, cb_config: Any = None, trait_config: Any = None) -> None:
        """Store ProactiveCognitiveConfig for trust signal weights (AD-414)."""
        self._config = config
        if cb_config:
            from probos.cognitive.circuit_breaker import CognitiveCircuitBreaker
            self._circuit_breaker = CognitiveCircuitBreaker(config=cb_config)
        # AD-494: Store trait-adaptive enabled flag
        if trait_config is not None:
            self._trait_adaptive_enabled = getattr(trait_config, 'enabled', True)

    @property
    def circuit_breaker(self) -> CognitiveCircuitBreaker:
        """Expose circuit breaker for runtime wiring and API access."""
        return self._circuit_breaker

    async def _is_over_token_budget(self, agent_id: str) -> bool:
        """AD-617b: Check if agent has exceeded hourly token budget.

        Returns True if over budget, False otherwise.
        Fail-closed: if the journal query fails, returns False (allow the think).
        Uses a 60-second cache per agent to avoid hammering the journal DB.
        """
        rt = self._runtime
        if not rt:
            return False

        # Check config
        rate_config = getattr(getattr(rt, 'config', None), 'llm_rate', None)
        if not rate_config:
            return False
        hourly_cap = getattr(rate_config, 'per_agent_hourly_token_cap', 0)
        if hourly_cap <= 0:
            return False  # Disabled

        # Cache check: don't query journal every proactive cycle
        last_exhaustion = self._budget_exhausted.get(agent_id, 0.0)
        if last_exhaustion > 0 and time.monotonic() - last_exhaustion < 60.0:
            return True  # Still in exhaustion window

        # Query journal for hourly usage
        journal = getattr(rt, 'cognitive_journal', None)
        if not journal:
            return False

        since = time.time() - 3600.0  # 1 hour sliding window
        tokens_used = await journal.get_token_usage_since(agent_id, since)

        if tokens_used >= hourly_cap:
            self._budget_exhausted[agent_id] = time.monotonic()
            logger.info(
                "AD-617b: %s over token budget (%d/%d tokens in last hour)",
                agent_id[:8], tokens_used, hourly_cap,
            )
            # Emit event for Counselor awareness (fire-and-forget)
            if self._on_event:
                try:
                    await self._on_event({
                        "type": "token_budget_exhausted",
                        "agent_id": agent_id,
                        "tokens_used": tokens_used,
                        "hourly_cap": hourly_cap,
                        "data": {
                            "agent_id": agent_id,
                            "tokens_used": tokens_used,
                            "hourly_cap": hourly_cap,
                        },
                    })
                except Exception:
                    logger.debug("Budget exhaustion event emission failed", exc_info=True)
            return True

        # Clear exhaustion if recovered (new hour, tokens aged out)
        if agent_id in self._budget_exhausted:
            del self._budget_exhausted[agent_id]
        return False

    @property
    def _default_cooldown(self) -> float:
        return self._cooldown

    def set_cycle_interval(self, seconds: float) -> None:
        """AD-468: public setter for the proactive cycle interval (clamped 10-3600s)."""
        self._interval = max(10.0, min(3600.0, float(seconds)))

    def set_cooldown(self, seconds: float) -> None:
        """AD-468: public setter for the global proactive cooldown default (clamped 60-86400s)."""
        self._cooldown = max(60.0, min(86400.0, float(seconds)))

    def set_duty_schedule(self, config: DutyScheduleConfig | None) -> None:
        """Initialize duty schedule tracker from DutyScheduleConfig."""
        if config and config.enabled and config.schedules:
            self._duty_tracker = DutyScheduleTracker(config.schedules)
            logger.info("Duty schedule loaded: %d agent types configured",
                         len(config.schedules))
        else:
            self._duty_tracker = None

    @property
    def duty_tracker(self) -> DutyScheduleTracker | None:
        """AD-891: Public read accessor for the duty schedule tracker.

        The proactive loop owns the tracker for execution scheduling; this is the
        single public handle other subsystems (e.g. the ACM personnel lens) use to
        read the configured schedule, so no caller reaches the private
        ``_duty_tracker`` directly (Law of Demeter). ``None`` when duty scheduling
        is disabled.
        """
        return self._duty_tracker

    def get_agent_cooldown(self, agent_id: str) -> float:
        """Get effective cooldown for an agent (override or global default)."""
        return self._agent_cooldowns.get(agent_id, self._cooldown)

    def get_cooldown_reason(self, agent_id: str) -> str:
        """Return the reason for a cooldown override, or empty string."""
        return self._cooldown_reasons.get(agent_id, "")

    def clear_counselor_cooldown(self, agent_id: str) -> None:
        """Remove a Counselor-set cooldown override, restoring the default."""
        if agent_id in self._agent_cooldowns:
            del self._agent_cooldowns[agent_id]
        if agent_id in self._cooldown_reasons:
            del self._cooldown_reasons[agent_id]
        self._persist_cooldowns()

    def set_agent_cooldown(self, agent_id: str, cooldown: float, reason: str = "") -> None:
        """Set per-agent proactive cooldown override. Clamp to [60, 1800]."""
        cooldown = max(60.0, min(1800.0, cooldown))
        self._agent_cooldowns[agent_id] = cooldown
        if reason:
            self._cooldown_reasons[agent_id] = reason
        elif agent_id in self._cooldown_reasons:
            del self._cooldown_reasons[agent_id]
        # AD-415: Write-through to KnowledgeStore
        self._persist_cooldowns()

    def _persist_cooldowns(self) -> None:
        """AD-415: Fire-and-forget persistence of cooldown overrides."""
        if not self._knowledge_store:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._knowledge_store.store_cooldowns(self._agent_cooldowns.copy()))
        except RuntimeError:
            pass  # No event loop — skip persistence (e.g., during shutdown)

    async def restore_cooldowns(self) -> None:
        """AD-415: Restore per-agent cooldowns from KnowledgeStore on boot."""
        if not self._knowledge_store:
            return
        try:
            saved = await self._knowledge_store.load_cooldowns()
            if saved:
                for agent_id, cooldown in saved.items():
                    # Apply same clamping as set_agent_cooldown
                    self._agent_cooldowns[agent_id] = max(60.0, min(1800.0, cooldown))
        except Exception:
            logger.info("Failed to restore proactive cooldowns — agents may be temporarily over-active", exc_info=True)

    async def start(self) -> None:
        """Start the periodic think loop."""
        if self._task is not None:
            return
        self._task = asyncio.create_task(self._think_loop())

    async def stop(self) -> None:
        """Stop the think loop."""
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _think_loop(self) -> None:
        """Main loop: iterate agents every interval seconds.

        AD-572d-i: replaces ``asyncio.sleep`` with ``_interruptible_sleep``
        so callers can wake the loop early via ``trigger_wakeup()``.
        """
        while True:
            try:
                await self._run_cycle()
                await self._interruptible_sleep(self._interval)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("ProactiveCognitiveLoop cycle failed (fail-open)")
                # BF-211: Sleep inside try/except so the loop survives
                # non-cancellation errors during sleep.
                await self._interruptible_sleep(self._interval)

    async def _interruptible_sleep(self, seconds: float) -> None:
        """AD-572d-i: sleep that returns early when ``trigger_wakeup`` fires.

        Lazily initializes the wakeup event on first call (must happen on
        the running loop, not in __init__). Clears the event after each
        wake so the next cycle starts fresh.
        """
        # AD-572d-i: defensive getattr — some tests construct via __new__
        # bypassing __init__, so the attribute may not exist yet.
        wakeup = getattr(self, "_wakeup", None)
        if wakeup is None:
            wakeup = asyncio.Event()
            self._wakeup = wakeup
        try:
            await asyncio.wait_for(wakeup.wait(), timeout=seconds)
            # Wakeup fired — clear so the next cycle starts blank.
            wakeup.clear()
        except asyncio.TimeoutError:
            # Normal path: full interval elapsed.
            pass

    def trigger_wakeup(self) -> None:
        """AD-572d-i: signal the think loop to wake from its current sleep.

        Safe to call from any thread/coroutine; idempotent within a
        single sleep window.
        """
        wakeup = getattr(self, "_wakeup", None)
        if wakeup is not None:
            wakeup.set()

    async def _run_cycle(self) -> None:
        """One think cycle: iterate all crew agents with AD-636 stagger."""
        rt = self._runtime
        if not rt or not rt.ward_room:
            return

        # AD-636: Count eligible agents for stagger calculation
        eligible_agents: list[Any] = []
        _stops = getattr(rt, "agent_stops", None)  # AD-1343: the Captain's stop
        _admission = getattr(rt, "admission_service", None)  # AD-1346 M3c: the shadow decision, read from the runtime as the stop is
        for agent in rt.registry.all():
            if not is_crew_agent(agent, rt.ontology):
                continue
            if not agent.is_alive:
                continue
            # AD-1343: a stopped agent is offered no proactive work, duty or BF-156 DM sweep.
            _stopped = active_stop(_stops, agent.id, SEAM_PROACTIVE)
            # AD-1346 M3c: the shadow decision beside the check, with what the check did; it blocks nothing.
            shadow_at(_admission, presented_id=agent.id, work_kind="proactive_cycle", seam=SEAM_PROACTIVE, origin="system", origin_id="proactive_cycle", refused=_stopped is not None)
            if _stopped is not None:
                continue
            eligible_agents.append(agent)

        # AD-636: Calculate stagger delay
        stagger_delay = 0.0
        _proactive_config = getattr(getattr(rt, 'config', None), 'proactive_cognitive', None)
        _stagger_enabled = getattr(_proactive_config, 'stagger_enabled', True) if _proactive_config else True
        _min_stagger = getattr(_proactive_config, 'min_stagger_seconds', 5.0) if _proactive_config else 5.0
        if _stagger_enabled and len(eligible_agents) > 1:
            stagger_delay = max(_min_stagger, self._interval / len(eligible_agents))
            # Don't let total stagger time exceed interval
            if stagger_delay * len(eligible_agents) > self._interval:
                stagger_delay = self._interval / len(eligible_agents)

        agents_dispatched = 0
        for agent in eligible_agents:
            # BF-156: Unread DM check BEFORE agency gating.
            # DM delivery is communication reliability, not proactive agency.
            # Ensigns should still receive their DMs.
            await self._check_unread_dms(agent, rt)

            # Agency gating: Ensigns don't think proactively
            trust_score = rt.trust_network.get_score(agent.id)
            rank = Rank.from_trust(trust_score)
            if not can_think_proactively(rank):
                continue

            # Cooldown: skip if agent posted proactively recently
            last = self._last_proactive.get(agent.id, 0.0)
            cooldown = self.get_agent_cooldown(agent.id)
            # BF-039: Cold-start dampening — 3x cooldown for first N minutes
            if time.monotonic() - self._started_at < self.COLD_START_WINDOW_SECONDS:
                cooldown *= 3
            # BF-909: a never-recorded agent (last == 0.0) must pass: monotonic() is small on a machine that booted recently.
            if last > 0 and time.monotonic() - last < cooldown:
                continue

            # AD-494: Ensure agent personality traits are registered with circuit breaker
            self._ensure_agent_traits_registered(agent)

            # AD-488: Circuit breaker gate — skip agents in cognitive cooldown
            if not self._circuit_breaker.should_allow_think(agent.id):
                breaker_status = self._circuit_breaker.get_status(agent.id)
                logger.debug(
                    "AD-488: %s circuit breaker OPEN (trip #%d, cooldown %.0fs remaining)",
                    getattr(agent, 'callsign', agent.agent_type),
                    breaker_status['trip_count'],
                    breaker_status['cooldown_seconds'] - (time.monotonic() - breaker_status['tripped_at']),
                )
                continue

            # AD-617b: Per-agent token budget gate — skip proactive if over budget
            if await self._is_over_token_budget(agent.id):
                logger.debug(
                    "AD-617b: %s proactive think skipped (token budget exhausted)",
                    getattr(agent, 'callsign', agent.agent_type),
                )
                continue

            # AD-442: Check probationary → active transition
            if rt.acm and rt.trust_network:
                try:
                    _onb = getattr(getattr(rt, 'config', None), 'onboarding', None)
                    _act_thresh = float(getattr(_onb, 'activation_trust_threshold', 0.65)) if _onb else 0.65
                    _tscore = rt.trust_network.get_score(agent.id)
                    if isinstance(_tscore, (int, float)) and _tscore >= _act_thresh:
                        activated = await rt.acm.check_activation(agent.id, _tscore, _act_thresh)
                        if activated:
                            logger.info("AD-442: %s activated (trust=%.2f)", getattr(agent, 'callsign', agent.id), _tscore)
                except Exception:
                    logger.debug("ACM activation check failed for agent", exc_info=True)

            try:
                await self._think_for_agent(agent, rank, trust_score)
            except Exception:
                # BF-023: Track the failure so confidence reflects reality.
                # Without this, LLM exceptions leave confidence frozen and
                # agents stay permanently degraded with no recovery path.
                agent.update_confidence(False)
                logger.debug(
                    "Proactive think failed for %s (confidence=%.3f)",
                    agent.agent_type,
                    agent.confidence,
                    exc_info=True,
                )

            # AD-636: Stagger delay between agents to distribute LLM load
            agents_dispatched += 1
            if stagger_delay > 0 and agents_dispatched < len(eligible_agents):
                await asyncio.sleep(stagger_delay)

    async def _check_unread_dms(self, agent: Any, rt: Any) -> None:
        """Check for and route unread DMs for an agent."""
        if not rt.ward_room or not rt.ward_room_router:
            return

        # Hourly reset of dedup set to allow re-notification of stale DMs
        if time.monotonic() - self._notified_dm_threads_reset > 3600:
            self._notified_dm_threads.clear()
            self._notified_dm_threads_reset = time.monotonic()

        try:
            # BF-164: pass exchange limit so query excludes capped threads
            dm_limit = getattr(rt.config.ward_room, 'dm_exchange_limit', 6)
            unread_dms = await rt.ward_room.get_unread_dms(
                agent.id, limit=2, exchange_limit=dm_limit,
            )
            if not unread_dms:
                return

            routed = 0
            for dm in unread_dms:
                tid = dm["thread_id"]
                if tid in self._notified_dm_threads:
                    continue

                # BF-1048 (#2119): the notice is from the unread post's author (the thread's last post that is not a
                # System notice, or the thread when it has none). dm["author_id"] is the thread's author, which is this
                # agent when it opened the thread itself.
                unread_author_id = dm["last_author_id"]
                unread_author_callsign = dm["last_author_callsign"]

                # BF-257: DM response budget check -- skip Captain DMs.
                # v1: callsign-based check (case-insensitive). The Captain's
                # callsign is canonical at "Captain" per AD-499 ShipNamingPolicy
                # and BF-244 ontology callsign sync. If a future AD introduces a
                # canonical captain DID or `is_captain(rt, author_id)` helper,
                # this check should switch to identity-based.
                # BF-1048 (#2119): or by the author id the router treats as the Captain's (ward_room_router.py
                # route_event), so a Captain post with no callsign, as an API client can post, is exempt as well.
                author_callsign = (unread_author_callsign or "").strip().lower()
                if author_callsign != "captain" and unread_author_id != "captain":
                    wr_config = getattr(
                        getattr(rt, 'config', None), 'ward_room', None,
                    )
                    if wr_config:
                        reason = self._dm_response_budget_exceeded(
                            agent.id, unread_author_id, wr_config,
                        )
                        if reason:
                            logger.info(
                                "BF-257: %s DM response to @%s throttled (%s)",
                                getattr(agent, 'callsign', agent.agent_type),
                                unread_author_callsign or unread_author_id,
                                reason,
                            )
                            # Don't add to _notified_dm_threads -- allow retry
                            # after window expires.
                            continue

                self._notified_dm_threads.add(tid)

                # BF-257: Record this DM response in budget trackers.
                now = time.monotonic()
                self._dm_response_counts.setdefault(agent.id, []).append(now)
                # Canonical pair key -- A->B and B->A share the same counter.
                pair_key = ":".join(sorted([agent.id, unread_author_id]))
                self._dm_pair_counts.setdefault(pair_key, []).append(now)

                # Route through existing notification pipeline
                event_data = {
                    "thread_id": tid,
                    "channel_id": dm["channel_id"],
                    "author_id": unread_author_id,
                    "author_callsign": unread_author_callsign,
                    "title": dm["title"],
                    "body": dm["body"],
                }
                # AD-1393 S1b (#1973): the unread post, so the cycle this notice starts records it as its trigger; a
                # thread with no post yet is its own trigger. The event stays thread-created, so a reply nests under nothing.
                if dm.get("last_post_id"):
                    event_data["post_id"] = dm["last_post_id"]
                # AD-575c: flag DMs whose forwarded body mentions this agent
                # (e.g. "Captain said about you: @<callsign>"). Read-only
                # check; preserves upstream content.
                agent_callsign = (getattr(agent, "callsign", "") or "").strip()
                if agent_callsign:
                    body_text = dm.get("body") or ""
                    needle = f"@{agent_callsign}".lower()
                    if needle in body_text.lower():
                        event_data["self_referenced"] = True
                await rt.ward_room_router.route_event(
                    "ward_room_thread_created", event_data,
                )
                routed += 1
            if routed:
                logger.info(
                    "BF-082: %s has %d unread DMs, notified",
                    getattr(agent, 'callsign', agent.agent_type),
                    routed,
                )
        except Exception as exc:
            logger.warning(
                "BF-082: Unread DM check failed for %s: %s",
                agent.agent_type, exc,
            )

    def _dm_response_budget_exceeded(
        self, agent_id: str, partner_id: str, config: "WardRoomConfig",
    ) -> str | None:
        """BF-257: Check if agent has exceeded DM response budget.

        Returns a reason string if budget is exceeded, None if allowed.
        Uses a sliding window -- expired timestamps are pruned on each call.
        Synchronous: pure in-memory check (no I/O).
        """
        now = time.monotonic()
        window = config.dm_response_window_seconds
        cutoff = now - window

        # Layer 1: Per-agent global DM response budget
        budget = config.dm_response_budget
        agent_times = self._dm_response_counts.get(agent_id, [])
        agent_times = [t for t in agent_times if t > cutoff]
        self._dm_response_counts[agent_id] = agent_times
        if len(agent_times) >= budget:
            return f"agent_budget ({len(agent_times)}/{budget} in {window:.0f}s)"

        # Layer 2: Per-pair exchange budget (bidirectional key)
        pair_budget = config.dm_pair_exchange_budget
        pair_key = ":".join(sorted([agent_id, partner_id]))
        pair_times = self._dm_pair_counts.get(pair_key, [])
        pair_times = [t for t in pair_times if t > cutoff]
        self._dm_pair_counts[pair_key] = pair_times
        if len(pair_times) >= pair_budget:
            return f"pair_budget ({len(pair_times)}/{pair_budget} in {window:.0f}s)"

        return None

    async def _think_for_agent(self, agent: Any, rank: Rank, trust_score: float) -> None:
        """Gather context, send proactive_think intent, post result if meaningful.

        AD-419: If a duty is due, send a duty-specific prompt. If no duty is due,
        send a free-form think prompt that requires justification.
        """
        rt = self._runtime
        # AD-1438 (#2311): the saved read positions before the gather moves them; None (the counter is off) settles nothing.
        _shadow = self._ward_room_read_shadow
        _marks = await _shadow.positions(agent.id) if _shadow is not None else None
        # AD-1458 (#2316): before the gather, so that a post which lands meanwhile counts as newer. None: not checked.
        _context_read_at = context_read_now(getattr(rt, "claim_currency", None))
        # AD-1459 (#2325): what is added to the three sources, for the receipt; None while receipts are off.
        _added = AddedSources(time.time()) if self._perception_receipts is not None else None
        with noting_added(_added):  # the orders
            context_parts = await self._gather_context(agent, trust_score)
        # BF-1174 (#2312): how far that read reached; saved below, once the think has answered.
        _read = context_parts.pop(self._READ_UP_TO, None) if self._from_saved_position else None
        # AD-1453 (#2316): when each source was read; kept below, once the think has answered.
        _readings = context_parts.pop(READINGS_KEY, {}) if self._notes_readings else {}
        if self._notes_readings and not self._context_ages:
            context_parts.pop(NOT_READ_KEY, None)  # AD-1454: noted for the receipt; only the ages tell the agent

        # AD-419: Check duty schedule
        duty = None
        if self._duty_tracker:
            due_duties = self._duty_tracker.get_due_duties(agent.agent_type)
            if due_duties:
                duty = due_duties[0]  # Highest priority
            else:
                # BF-021 refined: No duty due — allow free-form thinks but at
                # reduced frequency (3x cooldown). Agents stay alive between
                # duty cycles instead of going completely dark.
                # BF-025: Guard with last > 0 so first-ever think always passes.
                # time.monotonic() on fresh CI runners can be < idle_cooldown.
                last = self._last_proactive.get(agent.id, 0.0)
                idle_cooldown = self.get_agent_cooldown(agent.id) * 3
                if last > 0 and time.monotonic() - last < idle_cooldown:
                    if _marks is not None:  # AD-1438
                        await self._settle_ward_room_reads(agent, _marks, READ_SKIPPED, context_parts)
                    return

        # AD-595e: Qualification gate for duty dispatch
        if duty and not await self._check_duty_qualification(agent, duty):
            if _marks is not None:  # AD-1438
                await self._settle_ward_room_reads(agent, _marks, READ_SKIPPED, context_parts)
            return

        # AD-502: Inject post count for temporal awareness
        try:
            rt = self._runtime
            if rt and hasattr(rt, 'ward_room') and rt.ward_room:
                one_hour_ago = time.time() - 3600
                cooldown_ts = rt._ward_room_cooldowns.get(agent.id, 0)
                # Count as 1 if posted within the last hour, 0 otherwise
                # This is a rough proxy — exact count would require WR query
                agent._recent_post_count = 1 if cooldown_ts > one_hour_ago else 0
            else:
                agent._recent_post_count = 0
        except Exception:
            logger.debug("Recent post count tracking failed", exc_info=True)

        standing_taken = await self._inject_standing_interest_notices(agent.id, context_parts)
        standing_settled = not standing_taken
        result = None  # AD-1438: read in the finally below, also when the think raised
        try:
            intent = IntentMessage(
                intent="proactive_think",
                params={
                    "context_parts": context_parts,
                    "trust_score": format_trust(trust_score),
                    "agency_level": agency_from_rank(rank).value,
                    "rank": rank.value,  # AD-437: for action space awareness
                    "agent_type": agent.agent_type,
                    "duty": {
                        "duty_id": duty.duty_id,
                        "description": duty.description,
                    } if duty else None,
                },
                target_agent_id=agent.id,
            )
            # AD-1393 S3a (#1973): the shadow attention policy's decision on this think (duty or free time); it awaits
            # nothing and its result is not read, so the think below is the same with the shadow on or off.
            observe_attention(getattr(rt, "crew_attention_shadow", None), intent, seam=ATTENTION_SEAM_PROACTIVE)

            # AD-576b: tight in-cycle retry on transient LLM errors before
            # incrementing the failure counter. Two attempts at [0.5, 1.5]s
            # backoff; counter increments only after both fail.
            _BACKOFFS_SECONDS = (0.5, 1.5)
            _LLM_ERROR_KEYWORDS = (
                "llm", "timeout", "connection", "unreachable",
                "rate limit", "api error", "httpx", "openai",
            )
            with noting_added(_added):  # the notices, and what the agent adds itself
                note_added("notices", len(standing_taken))
                result = await agent.handle_intent(intent)
            for _backoff in _BACKOFFS_SECONDS:
                if result and result.success and result.result:
                    break
                _is_transient = (
                    not result
                    or (result and hasattr(result, 'error') and result.error and
                        any(kw in str(result.error).lower() for kw in _LLM_ERROR_KEYWORDS))
                )
                if not _is_transient:
                    break
                await asyncio.sleep(_backoff)
                with noting_added(_added):  # the same think, asked again
                    result = await agent.handle_intent(intent)

            # AD-1453 (#2316): kept before the next await, so that a think that is cancelled there keeps what it had.
            if _readings and self._was_answered(result):  # a think without an answer had no reading
                self._source_readings.keep(agent.id, _readings)
            standing_settled = await self._settle_standing_interest_notices(agent.id, standing_taken, result)
            if _read is not None and self._was_answered(result):  # BF-1174: [NO_RESPONSE] is an answer, a shed think is not
                await self._save_read_positions(agent.id, _read)
        finally:
            # AD-1228 (A-6): a think that raised, or whose settle did not finish, returns its notices.
            if not standing_settled:
                self._standing_interests.restore_notices(agent.id, standing_taken)
            _records = self._record_think(agent, _marks, _readings, context_parts, _read, result, _added)
            if self._perception_receipts is None:
                await _records
            else:  # AD-1454 (#2325): a stop of this loop waits here until the receipt and the counts are written
                await await_result_task(asyncio.create_task(_records, name="ad1454-think-records"))
        # AD-1360 (#1828): the think's cycle has ended; what this method posts for it below runs with the cycle's id
        # bound again (cycle_scope), so the Ward Room records each post's episode against that cycle.
        _cycle_id = result_cycle_id(result)
        if not result or not result.success or not result.result:
            # BF-228: Only count actual LLM errors toward LLM failure status,
            # not empty responses or chain-level issues.
            is_llm_error = (
                not result
                or (result and hasattr(result, 'error') and result.error and
                    any(kw in str(result.error).lower() for kw in _LLM_ERROR_KEYWORDS))
            )
            if is_llm_error:
                self._llm_failure_count += 1
                # AD-576: Update LLM status state machine
                await self._update_llm_status(failure=True)
            # BF-069: Log failure details for visibility
            error_detail = ""
            if result and hasattr(result, 'error') and result.error:
                error_detail = str(result.error)
            elif result and not result.success:
                error_detail = "agent returned unsuccessful result"
            if error_detail:
                logger.warning(
                    "BF-069: Proactive think failed for %s: %s (consecutive failures: %d)",
                    agent.agent_type, error_detail, self._llm_failure_count,
                )
            await settle_intended_actions(
                self._runtime, agent, intent.id, getattr(result, "metadata", None), [],
                "think_failed" if not (result and result.success) else "no_output",
            )
            return

        response_text = str(result.result).strip()
        # BF-199: Extract text from leaked chain JSON
        from probos.utils.text_sanitize import sanitize_ward_room_text
        response_text = sanitize_ward_room_text(response_text)
        # BF-934: a withdrawn observation that still carries a valid block is not silence. BF-976 (#1807): a [WITHDRAWN] line outside those blocks withdraws the
        # observation as [NO_RESPONSE] does, with or without the token, so that its reason is recorded and not posted; inside one it is that block's own text.
        _withdrawal = withdrawal_outside_blocks(response_text)
        _silenced = "[NO_RESPONSE]" in response_text or _withdrawal is not None
        if not response_text or (_silenced and not carries_actionable_block(response_text)):
            # Record duty execution even if agent had nothing to report
            if duty and self._duty_tracker:
                self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)
            # AD-414: Optional trust signal for disciplined silence
            if self._config:
                no_response_weight = self._config.trust_no_response_weight
                if no_response_weight > 0:
                    try:
                        self._runtime.trust_network.record_outcome(
                            agent.id,
                            success=True,
                            weight=no_response_weight,
                            intent_type="proactive_no_response",
                            source="proactive_silence",
                        )
                    except RuntimeError as exc:
                        if str(exc) != "trust_write_in_progress":
                            raise
                        logger.warning(
                            "AD-1130: Proactive silence trust observation skipped "
                            "for agent=%s because a durable trust write is in "
                            "progress; duty and episode accounting continue",
                            agent.id,
                        )
            # AD-430a: Store no-response as episodic memory (prevents redundant re-analysis)
            if hasattr(rt, 'episodic_memory') and rt.episodic_memory:
                try:
                    from probos.types import AnchorFrame, Episode, MemorySource
                    callsign = ""
                    if hasattr(rt, 'callsign_registry'):
                        callsign = rt.callsign_registry.get_callsign(agent.agent_type)

                    # AD-567a: Resolve department for anchor
                    _dept = ""
                    try:
                        _ont = getattr(rt, 'ontology', None)
                        if _ont:
                            _dept = _ont.get_agent_department(agent.agent_type) or ""
                        if not _dept:
                            from probos.cognitive.standing_orders import get_department as _get_dept
                            _dept = _get_dept(agent.agent_type) or ""
                    except Exception:
                        pass

                    episode = Episode(
                        user_input=f"[Proactive thought — no response] {callsign or agent.agent_type}: reviewed context, nothing to report",
                        timestamp=time.time(),
                        agent_ids=[getattr(agent, 'sovereign_id', None) or agent.id],
                        outcomes=[{
                            "intent": "proactive_think",
                            "success": True,
                            "response": "[NO_RESPONSE]",
                            "duty_id": duty.duty_id if duty else None,
                            "agent_type": agent.agent_type,
                        }],
                        reflection=f"{callsign or agent.agent_type} reviewed context but had nothing to report.",
                        source=MemorySource.DIRECT,
                        correlation_id=_cycle_id,  # AD-1360 S2b (#1828): the think's cycle (should_store rejects this shape)
                        anchors=AnchorFrame(
                            channel="duty_report",
                            duty_cycle_id=duty.duty_id if duty else "",
                            department=_dept,
                            trigger_type="duty_cycle" if duty else "proactive_think",
                            watch_section=derive_watch_section(),
                            event_log_window=await self._event_log_window(rt),  # BF-925 (#1655): no-response episode
                        ),
                    )
                    from probos.cognitive.episodic import EpisodicMemory
                    if EpisodicMemory.should_store(episode):
                        await rt.episodic_memory.store(episode)
                except Exception:
                    logger.debug("Failed to store no-response episode for %s", agent.agent_type, exc_info=True)
            # AD-488: Record no-response as event (rapid no-responses can also indicate loops)
            self._circuit_breaker.record_event(agent.id, "no_response", "")
            await settle_intended_actions(
                self._runtime, agent, intent.id, getattr(result, "metadata", None), [],
                "withdrawn" if _withdrawal is not None else "no_response", withdrawal=_withdrawal,
            )
            return

        _withdrawn = _silenced  # BF-934: true only when the output carries a valid block (the gate above); see below. BF-976: or a [WITHDRAWN] line

        # BF-172: Suppress raw JSON intent payloads leaking from LLM mode-confusion
        stripped = response_text.lstrip()
        if stripped.startswith("{") and '"intents"' in stripped[:200]:
            logger.warning(
                "BF-172: Suppressed raw intent JSON from %s (%d chars)",
                agent.agent_type, len(response_text),
            )
            if duty and self._duty_tracker:
                self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)
            await settle_intended_actions(self._runtime, agent, intent.id, getattr(result, "metadata", None), [], "raw_intent_json")
            return

        # AD-437: Extract and process structured actions from proactive response. BF-934: before the similarity (BF-032) and novelty
        # (AD-493) gates, which judge the observation that is left, as the Ward Room pipeline's order already does: a block attached
        # to a repeated observation is carried out, and the repeat is still not posted.
        # AD-1360: a reply, thread or DM a block posts is the cycle's. AD-1458: a reply answers what the gather read.
        with cycle_scope(_cycle_id), context_read_scope(_context_read_at):
            cleaned_text, actions_taken = await self._extract_and_execute_actions(
                agent, response_text
            )
        if cleaned_text != response_text:
            response_text = cleaned_text
        if _withdrawn:
            response_text = ""  # BF-934: the withdrawal covers the observation, so only the blocks were carried out; nothing is left to post

        # BF-215: Guard against empty text after tag stripping (BF-203/BF-174)
        if not response_text.strip():
            logger.debug(
                "BF-215: Suppressed empty post from %s after action extraction",
                agent.agent_type,
            )
            if duty and self._duty_tracker:
                self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)
            _settle_reason = "withdrawn" if _withdrawal is not None else ("no_response" if _withdrawn else "empty_after_extraction")
            await settle_intended_actions(self._runtime, agent, intent.id, getattr(result, "metadata", None), actions_taken, _settle_reason, withdrawal=_withdrawal)
            return

        # BF-032: Skip if too similar to agent's recent posts
        if await self._is_similar_to_recent_posts(agent, response_text):
            logger.debug(
                "BF-032: Suppressed similar proactive post from %s",
                agent.agent_type,
            )
            # Still record duty execution if applicable
            if duty and self._duty_tracker:
                self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)
            await settle_intended_actions(self._runtime, agent, intent.id, getattr(result, "metadata", None), actions_taken, "similar_to_recent_post")
            return

        # AD-493: Semantic novelty gate — suppress rehashed observations
        if getattr(self, '_novelty_gate', None):
            try:
                verdict = self._novelty_gate.check(agent.id, response_text)
                if not verdict.is_novel:
                    logger.info(
                        "AD-493: Suppressed rehashed observation from %s (sim=%.3f, matched='%s')",
                        agent.agent_type, verdict.similarity, verdict.matched_preview[:60],
                    )
                    if duty and self._duty_tracker:
                        self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)
                    await settle_intended_actions(self._runtime, agent, intent.id, getattr(result, "metadata", None), actions_taken, "not_novel")
                    return
            except Exception:
                logger.debug("AD-493: Novelty gate check failed, allowing post", exc_info=True)

        # AD-573: Record proactive observation to working memory
        try:
            wm = getattr(agent, 'working_memory', None)
            if wm and response_text and "[NO_RESPONSE]" not in response_text:
                wm.record_observation(
                    response_text[:200],
                    source="proactive",
                )
        except Exception:
            logger.debug("AD-573: Working memory observation record failed", exc_info=True)

        # Post to Ward Room — find agent's department channel
        with cycle_scope(_cycle_id):  # AD-1360: the observation's thread is the cycle's
            _posted = await self._post_to_ward_room(agent, response_text)
        if _posted:  # BF-934: True once a thread was created
            actions_taken.append({"type": "ward_room_post"})
        await settle_intended_actions(self._runtime, agent, intent.id, getattr(result, "metadata", None), actions_taken, "not_posted")
        self._last_proactive[agent.id] = time.monotonic()
        # BF-228: Decay failure count instead of hard reset — prevents flap cycles.
        # One success reduces count by 1; requires sustained success to reach operational.
        if self._llm_failure_count > 0:
            self._llm_failure_count -= 1

        # AD-576: Update LLM status on recovery
        if self._llm_status != "operational":
            await self._update_llm_status(failure=False)

        # AD-488: Record cognitive event and check for rumination
        self._circuit_breaker.record_event(
            agent.id,
            "proactive_think",
            response_text[:500] if response_text else "",
            infrastructure_degraded=(self._llm_status != "operational"),  # AD-576
        )
        # AD-488: Record Ward Room post as cognitive event
        self._circuit_breaker.record_event(
            agent.id,
            "ward_room_post",
            response_text[:500] if response_text else "",
            infrastructure_degraded=(self._llm_status != "operational"),  # AD-576
        )
        if self._circuit_breaker.check_and_trip(agent.id):
            # Breaker tripped — fire bridge alert for Counselor awareness
            if self._on_event:
                callsign = getattr(agent, 'callsign', agent.agent_type)
                self._on_event({
                    "type": EventType.BRIDGE_ALERT.value,
                    "source": "circuit_breaker",
                    "severity": "warning",
                    "title": f"Circuit Breaker: {callsign}",
                    "detail": (
                        f"{callsign}'s cognitive circuit breaker has activated "
                        f"(trip #{self._circuit_breaker.get_status(agent.id)['trip_count']}). "
                        "Repetitive thought patterns detected. "
                        "Forced cooldown applied — not punishment, health protection."
                    ),
                })
            # AD-503/AD-495: Emit circuit_breaker_trip event for Counselor subscription
            if self._on_event:
                breaker_status = self._circuit_breaker.get_status(agent.id)
                self._on_event({
                    "type": EventType.CIRCUIT_BREAKER_TRIP.value,
                    "data": {
                        "agent_id": agent.id,
                        "agent_type": agent.agent_type,
                        "callsign": getattr(agent, "callsign", ""),
                        "trip_count": breaker_status.get("trip_count", 1),
                        "cooldown_seconds": breaker_status.get("cooldown_seconds", 900.0),
                        "trip_reason": breaker_status.get("trip_reason", "unknown"),
                        "zone": breaker_status.get("zone", "red"),  # AD-506a
                    },
                })
        else:
            # AD-506a: Check zone and emit concern if amber (not tripped)
            zone = self._circuit_breaker.get_zone(agent.id)
            if zone == "amber" and self._on_event:
                status = self._circuit_breaker.get_status(agent.id)
                self._on_event({
                    "type": EventType.SELF_MONITORING_CONCERN.value,
                    "data": {
                        "agent_id": agent.id,
                        "agent_callsign": getattr(agent, "callsign", ""),
                        "zone": "amber",
                        "similarity_ratio": status.get("similarity_ratio", 0.0),
                        "velocity_ratio": status.get("velocity_ratio", 0.0),
                        "infrastructure_correlated": self._llm_status != "operational",  # AD-576
                    },
                })

        # AD-506b: Emit zone recovery event
        transition = self._circuit_breaker.get_last_zone_transition(agent.id)
        if transition and self._on_event:
            old_zone, new_zone = transition
            # Recovery = zone improved (lower severity)
            zone_order = {"green": 0, "amber": 1, "red": 2, "critical": 3}
            if zone_order.get(new_zone, 0) < zone_order.get(old_zone, 0):
                self._on_event({
                    "type": EventType.ZONE_RECOVERY.value,
                    "data": {
                        "agent_id": agent.id,
                        "agent_callsign": getattr(agent, "callsign", ""),
                        "old_zone": old_zone,
                        "new_zone": new_zone,
                    },
                })

        # AD-414: Emit attenuated trust signal for successful proactive think
        if self._config:
            trust_weight = self._config.trust_reward_weight
            if duty:
                trust_weight += self._config.trust_duty_bonus  # Duty completion bonus
            if trust_weight > 0:
                try:
                    self._runtime.trust_network.record_outcome(
                        agent.id,
                        success=True,
                        weight=trust_weight,
                        source="proactive_think",
                        intent_type="proactive_think",
                    )
                except RuntimeError as exc:
                    if str(exc) != "trust_write_in_progress":
                        raise
                    logger.warning(
                        "AD-1130: Proactive post trust observation skipped for "
                        "agent=%s because a durable trust write is in progress; "
                        "the post, duty, and episode accounting remain complete",
                        agent.id,
                    )

        # Record duty execution after successful post
        if duty and self._duty_tracker:
            self._duty_tracker.record_execution(agent.agent_type, duty.duty_id)

        # AD-430a: Store proactive thought as episodic memory
        # BF-039: Skip if posted to Ward Room — WR creates its own episode,
        # storing here too would be a duplicate.
        wr_available = hasattr(rt, 'ward_room') and rt.ward_room
        if not wr_available and hasattr(rt, 'episodic_memory') and rt.episodic_memory:
            try:
                from probos.types import AnchorFrame, Episode
                callsign = ""
                if hasattr(rt, 'callsign_registry'):
                    callsign = rt.callsign_registry.get_callsign(agent.agent_type)
                thought_summary = response_text[:200]

                # AD-567a: Resolve department for anchor
                _dept = ""
                try:
                    _ont = getattr(rt, 'ontology', None)
                    if _ont:
                        _dept = _ont.get_agent_department(agent.agent_type) or ""
                    if not _dept:
                        from probos.cognitive.standing_orders import get_department as _get_dept
                        _dept = _get_dept(agent.agent_type) or ""
                except Exception:
                    pass

                # AD-577: Use earliest WR source timestamp if available
                _wr_activity = context.get("ward_room_activity", [])
                _earliest_source_ts = min(
                    (a.get("created_at", 0.0) for a in _wr_activity if a.get("created_at", 0.0) > 0),
                    default=0.0,
                )

                # AD-663: Provenance - identify observed WR content
                _wr_origin = ""
                _wr_version = ""
                if _wr_activity:
                    _first_post_id = _wr_activity[0].get("post_id", "") if _wr_activity else ""
                    if _first_post_id:
                        _wr_origin = f"wr-post:{_first_post_id}"
                    _post_ids = sorted(
                        a.get("post_id", "") for a in _wr_activity if a.get("post_id")
                    )
                    if _post_ids:
                        _wr_version = hashlib.sha256(
                            "|".join(_post_ids).encode("utf-8")
                        ).hexdigest()[:16]

                episode = Episode(
                    user_input=f"[Proactive thought] {callsign or agent.agent_type}: {thought_summary}",
                    timestamp=time.time(),
                    agent_ids=[getattr(agent, 'sovereign_id', None) or agent.id],
                    outcomes=[{
                        "intent": "proactive_think",
                        "success": True,
                        "response": response_text[:500],
                        "duty_id": duty.duty_id if duty else None,
                        "agent_type": agent.agent_type,
                    }],
                    reflection=f"{callsign or agent.agent_type} observed: {thought_summary}",
                    source=MemorySource.DIRECT,
                    correlation_id=_cycle_id,  # AD-1360 S2b (#1828): the think's cycle (branch unreachable, DECISIONS S2b)
                    anchors=AnchorFrame(
                        channel="duty_report",
                        duty_cycle_id=duty.duty_id if duty else "",
                        department=_dept,
                        trigger_type="duty_cycle" if duty else "proactive_think",
                        watch_section=derive_watch_section(),
                        event_log_window=await self._event_log_window(rt),  # BF-925 (#1655): thought episode
                        source_timestamp=_earliest_source_ts,  # AD-577
                        # AD-663: Provenance
                        source_origin_id=_wr_origin,
                        artifact_version=_wr_version,
                    ),
                )
                from probos.cognitive.episodic import EpisodicMemory
                if EpisodicMemory.should_store(episode):
                    await rt.episodic_memory.store(episode)
            except Exception:
                logger.debug("Failed to store proactive thought episode for %s", agent.agent_type, exc_info=True)

        if self._on_event:
            self._on_event({
                "type": EventType.PROACTIVE_THOUGHT.value,
                "data": {
                    "agent_id": agent.id,
                    "agent_type": agent.agent_type,
                    "response_length": len(response_text),
                    "duty_id": duty.duty_id if duty else None,
                },
            })

        logger.info(
            "Proactive thought from %s (%s): %d chars%s",
            agent.agent_type, rank.value, len(response_text),
            f" [duty: {duty.duty_id}]" if duty else " [free-form]",
        )

    # BF-925 (#1655): the window an episode anchor counts, and whether a failed read has warned.
    _EVENT_LOG_WINDOW_SECONDS = 60.0
    _event_log_window_warned = False

    async def _event_log_window(self, rt: Any) -> float:
        """BF-925 (#1655): events the ship's EventLog recorded in the last 60 s, for an episode anchor.

        EventLog never had the ``recent`` both anchor sites guarded on, so every anchor recorded 0.0.
        The value is held out of anchor-confidence scoring until it is measured (#1523). A failed
        read records 0.0, the value every anchor had before; the first failure per loop warns.
        """
        try:
            return float(await rt.event_log.count_since(time.time() - self._EVENT_LOG_WINDOW_SECONDS))
        except Exception:
            if not self._event_log_window_warned:
                self._event_log_window_warned = True
                logger.warning("BF-925 (#1655): EventLog window read failed; episode anchors record 0.0 (later failures log at DEBUG)", exc_info=True)
            else:
                logger.debug("BF-925: EventLog window read failed again", exc_info=True)
            return 0.0

    async def _gather_context(self, agent: Any, trust_score: float) -> dict:
        """Gather recent context for the agent's proactive review."""
        rt = self._runtime
        context: dict[str, Any] = {}

        # AD-502: Temporal context for agent prompt
        if hasattr(rt, '_start_time_wall'):
            context["system_start_time"] = rt._start_time_wall
        if hasattr(rt, '_lifecycle_state'):
            context["lifecycle_state"] = rt._lifecycle_state
        if hasattr(rt, '_stasis_duration'):
            context["stasis_duration"] = rt._stasis_duration

        # BF-034: Cold-start context note for agents
        # AD-567g: Orientation subsumes this note when available
        # BF-941: no trust number (AD-640 starts bridge and chief roles above the generic
        # prior) and no "reset" (a first install is a new crew too)
        _has_orientation = bool(getattr(agent, '_orientation_rendered', None))
        if not _has_orientation and hasattr(rt, 'is_cold_start') and rt.is_cold_start:
            context["system_note"] = (
                "SYSTEM NOTE: This is a fresh start: this crew has no previous session record "
                "and no stored episodes. Trust starts at each role's initial level; this is "
                "normal initialization, not a demotion. Build trust through demonstrated competence. "
                "You have no prior episodic memories — do not reference or invent past experiences."
            )

        # AD-1077: deliver a one-shot group-chat suppression coaching note (only
        # when not cold-starting, which keeps its own note above).
        self._inject_pending_coaching(getattr(agent, "id", ""), context)

        # AD-572b: Captain engagement signals into proactive context
        engagement_provider = getattr(rt, "captain_engagement_provider", None)
        if engagement_provider is not None and hasattr(engagement_provider, "snapshot"):
            try:
                context["captain_engagement"] = engagement_provider.snapshot()
            except Exception:
                logger.debug("AD-572b: captain engagement snapshot failed", exc_info=True)

            # AD-572c: ward room activity summary (per-channel aggregation)
            if hasattr(engagement_provider, "wardroom_activity_summary"):
                try:
                    summary = await engagement_provider.wardroom_activity_summary()
                    if isinstance(context.get("captain_engagement"), dict):
                        context["captain_engagement"]["wardroom_activity_summary"] = summary
                except Exception:
                    logger.debug(
                        "AD-572c: wardroom_activity_summary failed", exc_info=True,
                    )

            # AD-572e: Task awareness in Captain DM context
            if hasattr(engagement_provider, "task_awareness"):
                try:
                    task_summary = await engagement_provider.task_awareness(agent.id)
                    if isinstance(context.get("captain_engagement"), dict):
                        context["captain_engagement"]["task_awareness"] = task_summary
                except Exception:
                    logger.debug(
                        "AD-572e: task_awareness injection failed", exc_info=True,
                    )

        # AD-567g: Proactive orientation supplement (diminishing)
        if getattr(self, '_orientation_service', None) and self._config:
            try:
                _ocfg = getattr(rt, 'config', None)
                if _ocfg and getattr(_ocfg, 'orientation', None) and _ocfg.orientation.proactive_supplement:
                    _birth = getattr(agent, '_birth_timestamp', None)
                    _age = (time.time() - _birth) if _birth else float('inf')
                    if _age < _ocfg.orientation.orientation_window_seconds:
                        # BF-923 (#1652): the agent's own count; recall() takes no agent_id, so it was always 0.
                        _ep_count = await count_agent_episodes(getattr(rt, 'episodic_memory', None), agent)
                        _ctx = self._orientation_service.build_orientation(
                            agent,
                            lifecycle_state=getattr(rt, '_lifecycle_state', 'restart'),
                            episodic_memory_count=_ep_count,
                            trust_score=trust_score,
                        )
                        _ctx = OrientationContext(
                            **{
                                **{f.name: getattr(_ctx, f.name) for f in _ctx.__dataclass_fields__.values()},
                                'agent_age_seconds': _age,
                            }
                        )
                        _supp = self._orientation_service.render_proactive_orientation(_ctx)
                        if _supp:
                            context["orientation_supplement"] = _supp
            except Exception:
                logger.debug("AD-567g: proactive supplement failed", exc_info=True)

        # 1. Recent episodic memories (sovereign — only this agent's experiences)
        if hasattr(rt, 'episodic_memory') and rt.episodic_memory:
            try:
                _agent_mem_id = getattr(agent, 'sovereign_id', None) or agent.id  # AD-441

                # AD-567b: Use salience-weighted recall with dynamic query
                em = rt.episodic_memory
                episodes = []

                # AD-620: Resolve recall tier from rank + billet clearance
                from probos.earned_agency import effective_recall_tier, resolve_billet_clearance, resolve_active_grants, RecallTier
                from probos.cognitive.episodic import resolve_recall_tier_params
                _rank = getattr(agent, 'rank', None)
                if self._config is not None and self._config.recall_rank == "live":  # BF-1210 (#2165)
                    _rank = Rank.from_trust(trust_score)  # as CognitiveAgent._recall_relevant_memories has it (BF-263)
                _billet_clearance = resolve_billet_clearance(
                    getattr(agent, 'agent_type', ''),
                    getattr(rt, 'ontology', None),
                )
                # AD-622: Include active grants in tier resolution
                _active_grants = resolve_active_grants(
                    getattr(agent, 'sovereign_id', None) or agent.id,
                    getattr(rt, 'clearance_grant_store', None),
                )
                _recall_tier = effective_recall_tier(_rank, _billet_clearance, _active_grants)
                mem_cfg = None
                if hasattr(rt, 'config') and hasattr(rt.config, 'memory'):
                    mem_cfg = rt.config.memory
                _tier_cfg = getattr(mem_cfg, 'recall_tiers', None) if mem_cfg else None
                _tier_params = resolve_recall_tier_params(_recall_tier.value, _tier_cfg)

                # AD-568a: Classify retrieval strategy
                from probos.cognitive.source_governance import (
                    classify_retrieval_strategy, RetrievalStrategy,
                    compute_adaptive_budget, compute_source_framing,
                )
                _episode_count = 0
                if hasattr(em, 'count_for_agent'):
                    try:
                        _episode_count = await em.count_for_agent(_agent_mem_id)
                    except Exception:
                        _episode_count = 1
                # AD-568d: Thread confabulation rate from Counselor profile
                _confab_rate = 0.0
                try:
                    if rt and hasattr(rt, 'registry'):
                        _counselor_agents = rt.registry.get_by_pool("counselor")
                        if _counselor_agents:
                            _counselor = _counselor_agents[0]
                            if hasattr(_counselor, 'get_profile'):
                                _profile = _counselor.get_profile(agent.id)
                                if _profile:
                                    _confab_rate = getattr(_profile, 'confabulation_rate', 0.0)
                except Exception:
                    pass  # Non-critical — default 0.0

                _retrieval_strategy = classify_retrieval_strategy(
                    "proactive_think",
                    episodic_count=_episode_count,
                    recent_confabulation_rate=_confab_rate,  # AD-568d
                )

                scored_results = []
                _anchor_episodes = None  # AD-570c
                if _retrieval_strategy == RetrievalStrategy.NONE:
                    logger.debug("AD-568a: Skipping episodic recall for proactive (strategy=NONE)")
                    episodes = []
                else:
                    # AD-568a DEEP: Expand params (unlikely for proactive_think, but handled)
                    if _retrieval_strategy == RetrievalStrategy.DEEP:
                        _tier_params = dict(_tier_params)
                        _tier_params["k"] = int(_tier_params.get("k", 5) * 1.5)
                        _tier_params["context_budget"] = int(_tier_params.get("context_budget", 4000) * 1.5)
                        _tier_params["anchor_confidence_gate"] = max(
                            0.0, _tier_params.get("anchor_confidence_gate", 0.3) - 0.1
                        )

                    if hasattr(em, 'recall_weighted') and _tier_params.get("use_salience_weights", True):
                        # Derive query from agent context instead of hardcoded "recent activity"
                        _duty_type = ""
                        query = f"{agent.agent_type} {_duty_type} recent duty observations".strip()

                        # AD-570c: Try anchor-indexed recall for proactive queries
                        _anchor_episodes = None
                        try:
                            from probos.cognitive.source_governance import parse_anchor_query
                            known_callsigns = []
                            if hasattr(rt, 'callsign_registry'):
                                try:
                                    _all = rt.callsign_registry.all_callsigns()
                                    known_callsigns = list(_all.values()) if isinstance(_all, dict) else list(_all)
                                except Exception:
                                    pass
                            _anchor_q = parse_anchor_query(query, known_callsigns=known_callsigns)
                            if _anchor_q.has_anchor_signal and hasattr(em, 'recall_by_anchor'):
                                _anchor_results = await em.recall_by_anchor(
                                    department=_anchor_q.department,
                                    trigger_agent=_anchor_q.trigger_agent,
                                    participants=_anchor_q.participants if _anchor_q.participants else None,
                                    time_range=_anchor_q.time_range,
                                    semantic_query=_anchor_q.semantic_query,
                                    agent_id=_agent_mem_id,
                                    limit=10,
                                )
                                if _anchor_results and isinstance(_anchor_results, list) and len(_anchor_results) > 0:
                                    _anchor_episodes = _anchor_results
                                    logger.debug("AD-570c: Proactive anchor recall returned %d episodes", len(_anchor_results))
                        except Exception:
                            logger.debug("AD-570c: Proactive anchor recall failed", exc_info=True)

                        trust_net = getattr(rt, 'trust_network', None)
                        heb_router = getattr(rt, 'hebbian_router', None)

                        scored_results = await em.recall_weighted(
                            _agent_mem_id, query,
                            trust_network=trust_net,
                            hebbian_router=heb_router,
                            intent_type="proactive_think",
                            k=_tier_params.get("k", 5),
                            context_budget=_tier_params.get("context_budget", 4000),
                            weights=getattr(mem_cfg, 'recall_weights', None) if mem_cfg else None,
                            anchor_confidence_gate=_tier_params.get("anchor_confidence_gate", 0.3),
                            composite_score_floor=_tier_params.get("composite_score_floor", 0.0),
                            max_recall_episodes=_tier_params.get("max_recall_episodes", 0),
                            recall_quality_floor=_tier_params.get("recall_quality_floor", 0.0),
                        )
                        episodes = [rs.episode for rs in scored_results]
                    else:
                        # BASIC tier: vector similarity only
                        episodes = await em.recall_for_agent(
                            _agent_mem_id, "recent activity", k=_tier_params.get("k", 3)
                        )

                    # AD-568b: Adaptive budget scaling
                    if scored_results and _retrieval_strategy != RetrievalStrategy.NONE:
                        _budget_adj = compute_adaptive_budget(
                            _tier_params.get("context_budget", 4000),
                            recall_scores=scored_results,
                            episode_count=_episode_count,
                            strategy=_retrieval_strategy,
                        )
                        if _budget_adj.scale_factor != 1.0:
                            logger.debug(
                                "AD-568b: Proactive budget adjusted %d→%d (%s)",
                                _budget_adj.original_budget, _budget_adj.adjusted_budget,
                                _budget_adj.reason,
                            )
                            _adjusted_episodes = []
                            _budget_used = 0
                            for rs in scored_results:
                                _ep_len = len(rs.episode.user_input) if hasattr(rs.episode, 'user_input') else 0
                                if _budget_used + _ep_len > _budget_adj.adjusted_budget and _adjusted_episodes:
                                    break
                                _adjusted_episodes.append(rs)
                                _budget_used += _ep_len
                            scored_results = _adjusted_episodes
                            episodes = [rs.episode for rs in scored_results]

                    # Fallback to old recall path
                    if not episodes:
                        episodes = await em.recall_for_agent(
                            _agent_mem_id, "recent activity", k=_tier_params.get("k", 5)
                        )
                    if not episodes and hasattr(em, 'recent_for_agent'):
                        episodes = await em.recent_for_agent(_agent_mem_id, k=_tier_params.get("k", 5))

                    # AD-570c: Merge anchor recall into proactive context
                    if _anchor_episodes:
                        _seen = {getattr(ep, 'id', id(ep)) for ep in _anchor_episodes}
                        for ep in episodes:
                            if getattr(ep, 'id', id(ep)) not in _seen:
                                _anchor_episodes.append(ep)
                                _seen.add(getattr(ep, 'id', id(ep)))
                        episodes = _anchor_episodes

                # AD-568c: Source framing for proactive path
                _framing = None
                if scored_results:
                    _scores = [getattr(rs, 'composite_score', 0.0) for rs in scored_results]
                    _confs = [getattr(rs, 'anchor_confidence', 0.0) for rs in scored_results]
                    _framing = compute_source_framing(
                        mean_anchor_confidence=sum(_confs) / len(_confs) if _confs else 0.0,
                        recall_count=len(scored_results),
                        mean_recall_score=sum(_scores) / len(_scores) if _scores else 0.0,
                        strategy=_retrieval_strategy,
                    )
                elif _retrieval_strategy == RetrievalStrategy.NONE:
                    _framing = compute_source_framing(strategy=RetrievalStrategy.NONE)
                if _framing:
                    context["_source_framing"] = _framing

                if episodes:
                    # AD-502: Include relative timestamps on recalled memories
                    include_ts = True
                    if hasattr(rt, 'config') and hasattr(rt.config, 'temporal'):
                        include_ts = rt.config.temporal.include_episode_timestamps

                    memory_list = []
                    # AD-1427 S2b3 (#2075): the citation, as CognitiveAgent._recall_relevant_memories sets it
                    # (retraction_rule.py, "Citable episodes"); otherwise no key is added.
                    from probos.cognitive.retraction_rule import EPISODE_CITATION_KEY, citations_shown, episode_citation

                    _belief = getattr(getattr(rt, "config", None), "belief_revision", None)
                    _cite = citations_shown(_belief)
                    _cite_captain = getattr(_belief, "captain_counts_as_source", None) is True
                    _cite_ids = (agent.id, _agent_mem_id)
                    for ep in episodes:
                        mem = {
                            "input": (ep.user_input[:500] + " [trimmed]") if ep.user_input and len(ep.user_input) > 500 else (ep.user_input or ""),
                            "reflection": (ep.reflection[:500] + " [trimmed]") if ep.reflection and len(ep.reflection) > 500 else (ep.reflection or ""),
                            "source": getattr(ep, 'source', 'direct'),
                            "verified": False,  # AD-567b: proactive path parity
                        }
                        if include_ts and ep.timestamp > 0:
                            mem["age"] = format_duration(time.time() - ep.timestamp)
                        # AD-567b: Anchor context for formatting
                        anchors = getattr(ep, 'anchors', None)
                        if isinstance(anchors, AnchorFrame):
                            mem["anchor_channel"] = anchors.channel or ""
                            mem["anchor_department"] = anchors.department or ""
                            mem["anchor_participants"] = ", ".join(anchors.participants) if anchors.participants else ""
                            mem["anchor_trigger"] = anchors.trigger_type or ""
                        # BF-1020 S3 (#1931): a memory of the agent's own Ward Room post or thread names the record,
                        # and says when the 500 characters of input shown here leave part of it out.
                        source_line = episode_source_notice(ep, 500)
                        if source_line:
                            mem[MEMORY_SOURCE_KEY] = source_line
                        if _cite:
                            _citation = episode_citation(ep, _cite_ids, captain_counts=_cite_captain)
                            if _citation:
                                mem[EPISODE_CITATION_KEY] = _citation
                        memory_list.append(mem)

                    context["recent_memories"] = memory_list
            except Exception:
                logger.debug("Episodic recall failed for %s", agent.id, exc_info=True)

        # AD-657: Surface diagnostic exemplars for any consolidated dream pattern that matches recent activity
        try:
            store = getattr(rt, 'procedure_store', None)
            em_for_exemplars = getattr(rt, 'episodic_memory', None)
            if store and em_for_exemplars:
                query = f"{agent.agent_type} recent duty observations".strip()
                matches = await store.find_matching(
                    query, n_results=1, exclude_negative=True,
                )
                if matches and matches[0].get("score", 0.0) >= 0.5:
                    proc_id = matches[0]["id"]
                    procedure = await store.get(proc_id)
                    if procedure and procedure.trace_exemplars:
                        # AD-1293 (#1200): these exemplars become
                        # ``recalled_procedure_exemplars`` in the agent's prompt,
                        # so this rehydration is EVIDENCE, not history.
                        exemplar_eps = await em_for_exemplars.get_by_ids(
                            procedure.trace_exemplars[:3],
                            for_evidence=True,
                        )
                        if exemplar_eps:
                            now = time.time()
                            exemplars_payload = []
                            for ep in exemplar_eps:
                                ui = ep.user_input or ""
                                rf = ep.reflection or ""
                                exemplars_payload.append({
                                    "input": (ui[:300] + " [trimmed]") if len(ui) > 300 else ui,
                                    "reflection": (rf[:300] + " [trimmed]") if len(rf) > 300 else rf,
                                    "importance": ep.importance,
                                    "age": format_duration(now - ep.timestamp) if ep.timestamp > 0 else "",
                                })
                            context["recalled_procedure_exemplars"] = {
                                "procedure_name": procedure.name,
                                "procedure_id": procedure.id,
                                "exemplars": exemplars_payload,
                            }
        except Exception:
            logger.debug(
                "AD-657: trace-exemplar recall failed for %s", agent.id, exc_info=True,
            )

        # AD-462d: Social Memory — check for open memory queries to respond to
        if hasattr(rt, '_social_memory_service') and rt._social_memory_service:
            try:
                since = time.time() - 3600  # Last hour
                responses = await rt._social_memory_service.check_and_respond_to_queries(
                    agent_id=getattr(agent, 'sovereign_id', None) or agent.id,
                    agent_callsign=getattr(agent, 'callsign', '') or '',
                    since=since,
                    max_queries=2,
                )
                if responses:
                    context["memory_query_responses"] = responses
            except Exception:
                logger.debug("AD-462d: Social memory check failed", exc_info=True)

        # AD-1453 (#2316): one time for the three sources below, taken before the first of them is read.
        _read_at = time.time() if self._notes_readings else 0.0
        _labelled = self._perception_receipts is not None  # AD-1459 (#2325): a label is for a receipt only

        # 2. Recent bridge alerts
        if hasattr(rt, 'bridge_alerts') and rt.bridge_alerts:
            try:
                alerts = rt.bridge_alerts.get_recent_alerts(limit=5)
                if alerts:
                    context["recent_alerts"] = [
                        {
                            "severity": a.severity.value,
                            "title": a.title,
                            "source": a.source,
                        }
                        for a in alerts
                    ]
                    if self._context_ages:  # AD-1444: the alerts' ages
                        add_ages(
                            context["recent_alerts"], [a.timestamp for a in alerts], time.time(),
                            clock=self._vessel_clock,  # AD-1453: for the alerts
                        )
                if self._notes_readings:  # AD-1453: the alerts were read
                    self._source_readings.note(
                        context, agent.id, "alerts", _read_at, failed=False,
                        ids=[a.id for a in alerts] if _labelled else None,  # AD-1459
                    )
            except Exception:
                logger.debug("Bridge alerts fetch failed", exc_info=True)
                if self._notes_readings:  # AD-1444: the alerts were not read
                    self._source_readings.note(context, agent.id, "alerts", _read_at, failed=True)

        # AD-440: Active chain-of-command orders for this agent
        order_mgr = getattr(rt, "order_manager", None)
        if order_mgr is not None:
            try:
                pending = order_mgr.list_active_for_agent(agent.id)
                if pending:
                    lines = ["ACTIVE ORDERS (act on these in priority order):"]
                    for o in pending:
                        lines.append(f"  - [{o.id}] from {o.from_post_id}: {o.directive}")
                    context["active_orders"] = "\n".join(lines)
                    note_added("orders", len(pending))  # AD-1459: nothing while receipts are off
            except Exception:
                logger.debug("AD-440: order context injection failed", exc_info=True)

        # 3. Recent system events
        if hasattr(rt, 'event_log') and rt.event_log:
            try:
                # AD-1453: a log that is not open answers with no events, which would count as a good reading.
                if self._notes_readings and not rt.event_log.is_open:
                    raise RuntimeError("the event log is not open")
                # AD-1195: durable routed rows are forensic records, not recent system activity.
                events = await rt.event_log.query(limit=10, exclude_category=ROUTED_CATEGORY)
                if events:
                    context["recent_events"] = [
                        {
                            "category": e.get("category", ""),
                            "event": e.get("event", ""),
                            "agent_type": e.get("agent_type", ""),
                        }
                        for e in events[:10]
                    ]
                    if self._context_ages:  # AD-1444: the events' ages
                        add_ages(
                            context["recent_events"], [e.get("timestamp") for e in events[:10]], time.time(),
                            clock=self._vessel_clock,  # AD-1453: for the events
                        )
                if self._notes_readings:  # AD-1453: the events were read
                    self._source_readings.note(
                        context, agent.id, "events", _read_at, failed=False,
                        ids=[e.get("id") for e in events[:10]] if _labelled else None,  # AD-1459
                    )
            except Exception:
                logger.debug("Event log query failed", exc_info=True)
                if self._notes_readings:  # AD-1444: the events were not read
                    self._source_readings.note(context, agent.id, "events", _read_at, failed=True)

        # 4. Recent Ward Room activity in agent's department (AD-413)
        if hasattr(rt, 'ward_room') and rt.ward_room:
            try:
                from probos.cognitive.standing_orders import get_department
                # AD-429e: Prefer ontology, fall back to legacy dict
                ont = getattr(rt, 'ontology', None)
                dept = (ont.get_agent_department(agent.agent_type) if ont else None) or get_department(agent.agent_type)

                # BF-032: Build self-ID set for filtering own posts
                callsign = ""
                if hasattr(rt, 'callsign_registry'):
                    callsign = rt.callsign_registry.get_callsign(agent.agent_type)
                self_ids = {agent.id, agent.agent_type}
                if callsign:
                    self_ids.add(callsign)

                # BF-198: Skip threads agent already responded to via router
                wr_router = getattr(rt, 'ward_room_router', None)

                if dept:
                    channels = await rt.ward_room.list_channels()
                    dept_channel = None
                    all_hands_ch = None
                    for ch in channels:
                        if ch.channel_type == "department" and ch.department == dept:
                            dept_channel = ch
                        elif ch.name == "All Hands":
                            all_hands_ch = ch

                    # Look back one cooldown window (what happened since last think)
                    cooldown = self._agent_cooldowns.get(agent.id, self._default_cooldown)
                    since = time.time() - cooldown

                    if self._from_saved_position:  # BF-1174 (#2312): instead of the three reads below, which find no channel
                        recreation = next((c for c in channels if c.name == "Recreation"), None)
                        await self._gather_unread_ward_room(
                            context, agent,
                            ((dept_channel, "", 5), (all_hands_ch, "All Hands", 3), (recreation, "Recreation", 2)),
                            self_ids, wr_router,
                        )
                        dept_channel, all_hands_ch, channels = None, None, []

                    if dept_channel:
                        activity = await rt.ward_room.get_recent_activity(
                            dept_channel.id, since=since, limit=5
                        )
                        if activity:
                            context["ward_room_activity"] = [
                                {
                                    "type": a["type"],
                                    "author": a["author"],
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(a),
                                    "net_score": a.get("net_score", 0),       # AD-426
                                    "post_id": a.get("post_id", a.get("id", "")),  # AD-426
                                    "thread_id": a.get("thread_id", ""),  # AD-437
                                    "created_at": a.get("created_at", 0.0),  # AD-577
                                }
                                for a in activity
                                if (a.get("author_id", "") or a.get("author", "")) not in self_ids  # BF-032
                                and not (wr_router and wr_router.has_agent_responded(agent.id, a.get("thread_id", "")))  # BF-198
                            ]
                            # AD-425: Mark channel as seen after consuming activity
                            try:
                                await rt.ward_room.update_last_seen(agent.id, dept_channel.id)
                            except Exception:
                                logger.debug("update_last_seen failed", exc_info=True)

                    # AD-425: Also include recent All Hands activity (ship-wide)
                    if all_hands_ch and (not dept_channel or all_hands_ch.id != dept_channel.id):
                        all_hands_activity = await rt.ward_room.get_recent_activity(
                            all_hands_ch.id, since=since, limit=3
                        )
                        # Filter: only DISCUSS threads (INFORM already consumed, ACTION is targeted)
                        all_hands_filtered = [
                            a for a in all_hands_activity
                            if a.get("thread_mode") != "inform"
                        ]
                        if all_hands_filtered:
                            if "ward_room_activity" not in context:
                                context["ward_room_activity"] = []
                            context["ward_room_activity"].extend([
                                {
                                    "type": item["type"],
                                    "author": item.get("author", "unknown"),
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(item),
                                    "channel": "All Hands",
                                    "net_score": item.get("net_score", 0),       # AD-426
                                    "post_id": item.get("post_id", item.get("id", "")),  # AD-426
                                    "thread_id": item.get("thread_id", ""),  # AD-437
                                    "created_at": item.get("created_at", 0.0),  # AD-577
                                }
                                for item in all_hands_filtered[:3]
                                if (item.get("author_id", "") or item.get("author", "")) not in self_ids  # BF-032
                                and not (wr_router and wr_router.has_agent_responded(agent.id, item.get("thread_id", "")))  # BF-198
                            ])
                        # BF-226: Always mark All Hands as seen after checking,
                        # even when no new non-inform activity exists. Otherwise
                        # last_seen stays at crew creation time and unread count
                        # grows unboundedly.
                        try:
                            await rt.ward_room.update_last_seen(agent.id, all_hands_ch.id)
                        except Exception:
                            logger.debug("update_last_seen failed", exc_info=True)

                    # AD-526a: Recreation channel activity
                    rec_ch = next((c for c in channels if c.name == "Recreation"), None)
                    if rec_ch:
                        rec_items = await rt.ward_room.get_recent_activity(
                            rec_ch.id, limit=2, since=since
                        )
                        rec_filtered = [
                            item for item in rec_items
                            if (item.get("author_id", "") or item.get("author", "")) not in self_ids
                            and not (wr_router and wr_router.has_agent_responded(agent.id, item.get("thread_id", "")))  # BF-198
                        ]
                        if rec_filtered:
                            if "ward_room_activity" not in context:
                                context["ward_room_activity"] = []
                            context["ward_room_activity"].extend([
                                {
                                    "type": item["type"],
                                    "author": item.get("author", "unknown"),
                                    # BF-224: title and body for threads. BF-1020 S1 (#1931): a cut item ends with its notice.
                                    "body": activity_text(item),
                                    "channel": "Recreation",
                                    "net_score": item.get("net_score", 0),
                                    "post_id": item.get("post_id", item.get("id", "")),
                                    "thread_id": item.get("thread_id", ""),
                                    "created_at": item.get("created_at", 0.0),  # AD-577
                                }
                                for item in rec_filtered[:2]
                            ])
                        # BF-226: Always mark Recreation as seen after checking.
                        try:
                            await rt.ward_room.update_last_seen(agent.id, rec_ch.id)
                        except Exception:
                            logger.debug("update_last_seen failed", exc_info=True)

                    if self._notes_readings:  # AD-1453: the Ward Room was read; an agent without a department reads none
                        self._source_readings.note(
                            context, agent.id, "ward_room", _read_at, failed=False,
                            ids=[item["post_id"] for item in context.get("ward_room_activity", ())]
                            if _labelled else None,  # AD-1459
                        )
            except Exception:
                logger.debug("Ward Room context fetch failed for %s", agent.id, exc_info=True)
                if self._notes_readings:  # AD-1444: the Ward Room was not read in full
                    self._source_readings.note(context, agent.id, "ward_room", _read_at, failed=True)

        # AD-577: Sort ward_room_activity by source timestamp and assign sequence indices
        if context.get("ward_room_activity"):
            context["ward_room_activity"].sort(key=lambda a: a.get("created_at", 0.0))
            for idx, item in enumerate(context["ward_room_activity"], start=1):
                item["sequence_index"] = idx
            if self._context_ages:  # AD-1444: the posts' ages
                wr_items = context["ward_room_activity"]
                add_ages(
                    wr_items, [item.get("created_at") for item in wr_items], time.time(),
                    clock=self._vessel_clock,  # AD-1453: for the posts
                )

        # BF-110: Inject active game state so agent can see the board and know it's their turn
        rec_svc = getattr(rt, 'recreation_service', None)
        if rec_svc:
            try:
                callsign = ""
                if hasattr(rt, 'callsign_registry'):
                    callsign = rt.callsign_registry.get_callsign(agent.agent_type)
                if callsign:
                    game = rec_svc.get_game_by_player(callsign)  # AD-572: DRY
                    if game:
                        state = game.get("state", {})
                        players = [game.get("challenger", ""), game.get("opponent", "")]
                        board = rec_svc.render_board(game["game_id"])
                        valid_moves = rec_svc.get_valid_moves(game["game_id"])
                        is_my_turn = state.get("current_player") == callsign
                        context["active_game"] = {
                            "game_id": game["game_id"],
                            "game_type": game.get("game_type", ""),
                            "opponent": next((p for p in players if p != callsign), ""),
                            "is_my_turn": is_my_turn,
                            "board": board,
                            "valid_moves": valid_moves,
                            "moves_count": game.get("moves_count", 0),
                        }
            except Exception:
                logger.debug("BF-110: Game context injection failed for %s", agent.id, exc_info=True)

        # AD-573: Sync active game to working memory
        if "active_game" in context:
            try:
                wm = getattr(agent, 'working_memory', None)
                if wm:
                    ag = context["active_game"]
                    from probos.cognitive.agent_working_memory import ActiveEngagement
                    game_id = ag["game_id"]
                    if not wm.get_engagement(game_id):
                        wm.add_engagement(ActiveEngagement(
                            engagement_type="game",
                            engagement_id=game_id,
                            summary=f"Playing {ag.get('game_type', 'game')} against {ag.get('opponent', '?')}",
                            state={
                                "game_type": ag.get("game_type", ""),
                                "opponent": ag.get("opponent", ""),
                                "is_my_turn": ag.get("is_my_turn", False),
                                "render": ag.get("board", ""),
                            },
                        ))
                    else:
                        wm.update_engagement(game_id, state={
                            "is_my_turn": ag.get("is_my_turn", False),
                            "render": ag.get("board", ""),
                        })
            except Exception:
                logger.debug("AD-573: Working memory game sync failed for %s", agent.id, exc_info=True)

        # 5. Ontology context (AD-429a) — formal identity grounding
        if hasattr(rt, 'ontology') and rt.ontology:
            try:
                crew_ctx = rt.ontology.get_crew_context(agent.agent_type)
                if crew_ctx:
                    context["ontology"] = crew_ctx
            except Exception:
                logger.debug("Ontology context fetch failed for %s", agent.id, exc_info=True)

        # 6. Skill profile context (AD-429b) + AD-428b v1 development goals
        if hasattr(rt, 'skill_service') and rt.skill_service:
            try:
                profile = await rt.skill_service.get_profile(agent.id)
                if profile:
                    skill_summary = []
                    for record in profile.all_skills:
                        skill_summary.append(f"{record.skill_id}: level {record.proficiency.value} ({record.proficiency.name})")
                    if skill_summary:
                        context["skill_profile"] = skill_summary
            except Exception:
                logger.debug("Skill profile fetch failed for %s", agent.id, exc_info=True)
            # AD-428b v1: development goals (separate try so a goal-fetch
            # failure doesn't suppress skill_profile, and vice versa).
            try:
                goals = await rt.skill_service.get_development_goals(agent.id)
                if goals:
                    context["development_goals"] = goals
            except Exception:
                logger.debug(
                    "AD-428b: development_goals fetch failed for %s",
                    agent.id, exc_info=True,
                )

        # AD-630: Subordinate communication stats for Chiefs
        if hasattr(rt, 'ontology') and rt.ontology:
            try:
                subordinate_types = rt.ontology.get_subordinate_agent_types(
                    agent.agent_type
                )
                # BF-925 (#1655): the live attributes. ``ward_room_service`` and ``agent_pool`` exist on no
                # runtime, so no Chief ever saw these stats.
                if subordinate_types and rt.ward_room is not None:
                    sub_stats: dict = {}
                    since = getattr(rt, '_start_time_wall', None)
                    live = [a for a in rt.registry.all() if a.is_alive]
                    for sub_type in subordinate_types:
                        sub_agent = next((a for a in live if a.agent_type == sub_type), None)
                        if sub_agent:
                            # BF-925: posts and credibility carry the author's agent.id (every Ward Room
                            # write passes it), so the sovereign id read before counted no posts.
                            stats = await rt.ward_room.get_agent_comm_stats(sub_agent.id, since=since)
                            if stats.get("posts_total", 0) >= 3:
                                callsign = sub_agent.callsign or sub_type
                                sub_stats[callsign] = stats
                    if sub_stats:
                        context["subordinate_stats"] = sub_stats
            except Exception:
                logger.debug("AD-630: Subordinate stats fetch failed for %s", agent.id, exc_info=True)

        # AD-635f: Clinical telemetry summary for clinical agents (Chapel, Echo)
        try:
            from probos.cognitive.clinical_telemetry import CLINICAL_ROLES
            _clinical_service = getattr(rt, "clinical_telemetry", None)
            if (
                _clinical_service is not None
                and getattr(agent, "agent_type", "") in CLINICAL_ROLES
            ):
                _clin: dict[str, Any] = {}

                # Dreams (most recent N)
                try:
                    _dreams = await _clinical_service.query_dream_history(
                        requester_agent_id=agent.id,
                        limit=_DREAM_RECENT_LIMIT,
                    )
                    if _dreams:
                        _latest = _dreams[0] if isinstance(_dreams, list) else None
                        _clin["dreams"] = {
                            "count": len(_dreams),
                            "latest_ts": (_latest or {}).get("ts"),
                        }
                except Exception:
                    logger.debug(
                        "AD-635f: dream summary fetch failed for %s", agent.id,
                        exc_info=True,
                    )

                # Chain traces (self-targeted)
                try:
                    _traces = await _clinical_service.query_agent_chain_traces(
                        requester_agent_id=agent.id,
                        target_agent_id=agent.id,
                        limit=_CHAIN_TRACE_RECENT_LIMIT,
                    )
                    if _traces:
                        _latest = _traces[0] if isinstance(_traces, list) else None
                        _clin["chain_traces"] = {
                            "count": len(_traces),
                            "latest_ts": (_latest or {}).get("ts"),
                            "latest_outcome": (_latest or {}).get("outcome"),
                        }
                except Exception:
                    logger.debug(
                        "AD-635f: chain trace summary fetch failed for %s", agent.id,
                        exc_info=True,
                    )

                # Circuit breakers (fleet-wide)
                try:
                    _breakers = await _clinical_service.query_circuit_breaker_history(
                        requester_agent_id=agent.id,
                        target_agent_id=None,
                        limit=_BREAKER_RECENT_LIMIT,
                    )
                    if _breakers:
                        _recent: list[dict[str, Any]] = []
                        for row in _breakers[:_BREAKER_RECENT_LIMIT]:
                            if not isinstance(row, dict):
                                continue
                            _recent.append({
                                "agent": row.get("agent_id") or row.get("target_agent_id"),
                                "from": row.get("from_zone") or row.get("from"),
                                "to": row.get("to_zone") or row.get("to"),
                                "ts": row.get("ts"),
                            })
                        _clin["breakers"] = {
                            "count": len(_breakers),
                            "recent_transitions": _recent,
                        }
                except Exception:
                    logger.debug(
                        "AD-635f: breaker summary fetch failed for %s", agent.id,
                        exc_info=True,
                    )

                if _clin:
                    context["clinical_telemetry"] = _clin
        except Exception:
            logger.debug(
                "AD-635f: clinical telemetry injection failed for %s", agent.id,
                exc_info=True,
            )

        # AD-504: Self-monitoring context
        try:
            callsign = ""
            if hasattr(rt, 'callsign_registry'):
                callsign = rt.callsign_registry.get_callsign(agent.agent_type)
            self_monitoring = await self._build_self_monitoring_context(agent, callsign, rt)
            if self_monitoring:
                context["self_monitoring"] = self_monitoring
        except Exception:
            logger.debug("Self-monitoring context failed for %s", agent.id, exc_info=True)

        # AD-588: Introspective telemetry for proactive path
        try:
            _telemetry_svc = getattr(rt, '_introspective_telemetry', None)
            if _telemetry_svc:
                # BF-907: the slot id; the memory domain resolves the sovereign id itself.
                _snapshot = await _telemetry_svc.get_full_snapshot(agent.id)
                _rendered = _telemetry_svc.render_telemetry_context(_snapshot)
                if _rendered:
                    context["introspective_telemetry"] = _rendered
        except Exception:
            logger.debug("AD-588: telemetry context assembly failed", exc_info=True)

        # AD-576: Infrastructure awareness context
        if self._llm_status != "operational":
            context["infrastructure_status"] = {
                "llm_status": self._llm_status,
                "consecutive_failures": self._llm_failure_count,
                "message": (
                    "The ship's communications array (LLM backend) is currently"
                    f" {self._llm_status}. If you receive an empty or degraded"
                    " response, this is an infrastructure issue — not a reflection"
                    " of your cognitive state. Do not self-diagnose based on empty"
                    " cycles during this period."
                ),
            }

        # AD-471: Night Orders context for conn-holder
        if hasattr(rt, 'conn_manager') and rt.conn_manager and rt.conn_manager.is_active:
            conn_state = rt.conn_manager.state
            if conn_state.holder_agent_id == agent.id:
                # This agent holds the conn — inject Night Orders
                night_ctx: dict[str, Any] = {
                    "role": "You currently hold the conn (temporary command authority).",
                    "conn_scope": {
                        "can_approve_builds": conn_state.can_approve_builds,
                        "can_change_alert_yellow": conn_state.can_change_alert_yellow,
                        "can_issue_orders": conn_state.can_issue_orders,
                    },
                }
                if hasattr(rt, '_night_orders_mgr') and rt._night_orders_mgr and rt._night_orders_mgr.active:
                    orders = rt._night_orders_mgr.orders
                    night_ctx["night_orders"] = {
                        "template": orders.template or "custom",
                        "instructions": orders.instructions,
                        "alert_boundary": orders.alert_boundary,
                        "escalation_triggers": orders.escalation_triggers,
                        "remaining_hours": round(max(0, orders.expires_at - time.time()) / 3600, 1),
                    }
                context["conn_authority"] = night_ctx

        # BF-1069 (#2143 I1): no skill list here. The block that stood here unpacked
        # two names from get_descriptions, which returns three, so it never set its
        # key; the prompt's skill list comes from compose_instructions (standing_orders).
        return context

    async def _build_self_monitoring_context(
        self,
        agent: Any,
        callsign: str,
        rt: Any,
    ) -> dict[str, Any]:
        """AD-504: Build self-monitoring context for agent self-regulation.

        Returns dict with keys: recent_posts, self_similarity, notebook_index,
        notebook_content, memory_state. All values are optional/nullable.
        Earned Agency tier controls verbosity.
        """
        result: dict[str, Any] = {}
        trust_score = rt.trust_network.get_score(agent.id) if hasattr(rt, 'trust_network') and rt.trust_network else 0.5
        rank = Rank.from_trust(trust_score)
        agency = agency_from_rank(rank)

        # Tier-based feature gating
        TIER_CONFIG = {
            AgencyLevel.REACTIVE: {"posts": 0, "notebooks": False, "similarity": False},
            AgencyLevel.SUGGESTIVE: {"posts": 3, "notebooks": False, "similarity": True},
            AgencyLevel.AUTONOMOUS: {"posts": 5, "notebooks": True, "similarity": True},
            AgencyLevel.UNRESTRICTED: {"posts": 5, "notebooks": True, "similarity": True},
        }
        tier = TIER_CONFIG.get(agency, TIER_CONFIG[AgencyLevel.SUGGESTIVE])

        # --- AD-506a: Cognitive zone awareness (before tier gating) ---
        if hasattr(self, '_circuit_breaker'):
            zone = self._circuit_breaker.get_zone(agent.id)
            # BF-161: Always include zone (including green) so working memory
            # stays current and telemetry doesn't show UNKNOWN.
            result["cognitive_zone"] = zone
            if zone == "amber":
                result["zone_note"] = (
                    "Your recent posts show increasing similarity to each other. "
                    "This is a natural signal to pause and consider: do you have "
                    "genuinely new information to contribute, or are you circling "
                    "the same ground? If unsure, try [NO_RESPONSE] or write to "
                    "your notebook instead."
                )
            elif zone == "red":
                result["zone_note"] = (
                    "Your cognitive circuit breaker has activated. This is health "
                    "protection, not punishment. The Counselor has been notified. "
                    "Focus on a different aspect of operations or respond with "
                    "[NO_RESPONSE] until you have a genuinely fresh perspective."
                )
            elif zone == "critical":
                result["zone_note"] = (
                    "Critical cognitive state — repeated pattern loops detected. "
                    "The Captain has been notified. Extended mandatory cooldown is "
                    "in effect. When you return, deliberately choose a completely "
                    "different topic. Your previous train of thought needs rest."
                )

        if tier["posts"] == 0:
            return result

        # --- (1) Recent output window ---
        try:
            if hasattr(rt, 'ward_room') and rt.ward_room:
                since = time.time() - 3600  # Last hour
                limit = tier["posts"]
                posts = await rt.ward_room.get_posts_by_author(callsign, limit=limit, since=since)
                if posts:
                    result["recent_posts"] = [
                        {
                            "body": p["body"][:SELF_POST_PREVIEW_CHARS],
                            "age": format_duration(time.time() - p["created_at"]),
                            # BF-1020 S1 (#1931): "" for a whole post; names no id. Kept out of "body", which the similarity below reads.
                            "cut_notice": preview_cut_notice(p["body"][:SELF_POST_PREVIEW_CHARS], len(p["body"])),
                        }
                        for p in posts
                    ]
        except Exception:
            logger.debug("Self-monitoring: failed to get recent posts for %s", callsign, exc_info=True)

        # --- (2) Self-similarity score ---
        if tier["similarity"]:
            try:
                posts_for_sim = result.get("recent_posts", [])
                if len(posts_for_sim) >= 2:
                    from probos.cognitive.similarity import jaccard_similarity, text_to_words
                    word_sets = [text_to_words(p["body"]) for p in posts_for_sim]
                    total_sim = 0.0
                    pair_count = 0
                    for j in range(len(word_sets)):
                        for k in range(j + 1, len(word_sets)):
                            total_sim += jaccard_similarity(word_sets[j], word_sets[k])
                            pair_count += 1
                    if pair_count > 0:
                        result["self_similarity"] = round(total_sim / pair_count, 2)
                        # AD-903: record into the self-similarity history ring
                        # for the Counselor clinical trend surface. Guarded —
                        # an absent ring degrades silently; inside the existing
                        # try/except so any failure stays non-fatal.
                        hist = getattr(rt, "self_similarity_history", None)
                        if hist is not None:
                            hist.record(agent.id, result["self_similarity"])
            except Exception:
                logger.debug("Self-monitoring: similarity calc failed for %s", callsign, exc_info=True)

        # --- (4) Dynamic cooldown ("take a breath") ---
        sim = result.get("self_similarity", 0.0)
        if sim >= 0.5:
            current_cooldown = self.get_agent_cooldown(agent.id)
            new_cooldown = min(current_cooldown * 1.5, 1800)
            if new_cooldown > current_cooldown:
                self.set_agent_cooldown(agent.id, new_cooldown)
                result["cooldown_increased"] = True

        # AD-505: Include cooldown reason if set
        reason = self.get_cooldown_reason(agent.id)
        if reason:
            result["cooldown_reason"] = reason

        # AD-573: Sync cognitive state to working memory
        try:
            wm = getattr(agent, 'working_memory', None)
            if wm:
                updates: dict = {}
                if "cognitive_zone" in result:
                    updates["zone"] = result["cognitive_zone"]
                if "cooldown_reason" in result:
                    updates["cooldown_reason"] = result["cooldown_reason"]
                if updates:
                    wm.update_cognitive_state(**updates)
        except Exception:
            logger.debug("AD-573: Working memory cognitive state sync failed", exc_info=True)

        # --- (7) Memory state awareness ---
        try:
            if hasattr(rt, 'episodic_memory') and rt.episodic_memory:
                episode_count = await rt.episodic_memory.count_for_agent(
                    getattr(agent, 'sovereign_id', agent.id)
                )
                lifecycle = getattr(rt, '_lifecycle_state', 'first_boot')
                uptime = time.time() - getattr(rt, '_start_time_wall', time.time())
                result["memory_state"] = {
                    "episode_count": episode_count,
                    "lifecycle": lifecycle,
                    "uptime_hours": round(uptime / 3600, 1),
                }
        except Exception:
            logger.debug("Self-monitoring: memory state failed for %s", callsign, exc_info=True)

        # --- (8) Notebook continuity ---
        # AD-567f: Cascade context delivered via Bridge Alerts + Counselor, not self-monitoring.
        # Verification context available as a tool agents invoke, not default injection.
        if tier["notebooks"]:
            # BF-950 Amendment 1: bound before the listing, so the read-back below
            # still runs when the index or repetition enrichment raises.
            entries: list[dict] = []
            reader_dept = read_skill_standing(  # BF-1076 (#2143 J7): the ontology's department, read once; "" if none
                ontology=getattr(rt, "ontology", None), trust_network=None, agent_type=agent.agent_type, agent_id=agent.id)[0] or ""
            try:
                if hasattr(rt, '_records_store') and rt._records_store:
                    entries = await rt._records_store.list_entries(
                        f"notebooks/{callsign}",
                        author=callsign,
                    )
                    if entries:
                        # AD-550: Enhanced index with content previews + recency
                        # BF-950 Amendment 1: ordered by record_write_time, which reads every
                        # shape of ``updated`` (the store's text, a hand-written YAML date) as
                        # one type; the raw sort raised on a date beside text. An entry with no
                        # parseable write time sorts last, as an empty ``updated`` did.
                        sorted_entries = sorted(
                            entries,
                            key=lambda e: record_write_time(e.get("frontmatter")) or 0.0,
                            reverse=True,
                        )
                        now_ts = time.time()

                        # Entry/topic counts
                        result["notebook_summary"] = {
                            "total_entries": len(entries),
                            # BF-950 Amendment 2: counted by the topic the index shows.
                            "total_topics": len(set(_notebook_index_topic(e) for e in entries)),
                        }

                        top5 = sorted_entries[:5]
                        enriched_index = []
                        for e in top5:
                            fm = e.get("frontmatter", {})
                            topic = _notebook_index_topic(e)
                            updated_str = fm.get("updated", "")

                            # Human-readable recency
                            recency = ""
                            if updated_str:
                                try:
                                    entry_ts = datetime.fromisoformat(updated_str).timestamp()
                                    delta_s = now_ts - entry_ts
                                    if delta_s < 3600:
                                        recency = f"{int(delta_s / 60)}m ago"
                                    elif delta_s < 86400:
                                        recency = f"{int(delta_s / 3600)}h ago"
                                    else:
                                        recency = f"{int(delta_s / 86400)}d ago"
                                except (ValueError, TypeError):
                                    pass

                            # Content preview (first 150 chars)
                            preview = ""
                            try:
                                entry_data = await rt._records_store.read_entry(
                                    e["path"],
                                    reader_id=callsign,
                                    reader_department=reader_dept,
                                )
                                if entry_data and entry_data.get("content"):
                                    preview = entry_data["content"][:150].replace("\n", " ").strip()
                            except Exception:
                                pass

                            enriched_index.append({
                                "topic": topic,
                                "updated": updated_str,
                                "recency": recency,
                                "preview": preview,
                                "revision": fm.get("revision", 1),  # AD-552
                            })

                        result["notebook_index"] = enriched_index

                        # AD-552: Repetition warnings for high-revision topics
                        _rep_thresh = 3
                        _rep_window_h = 48.0
                        if hasattr(rt, 'config') and hasattr(rt.config, 'records'):
                            _rep_thresh = getattr(rt.config.records, 'notebook_repetition_threshold_count', 3)
                            _rep_window_h = getattr(rt.config.records, 'notebook_repetition_window_hours', 48.0)
                        warnings = []
                        for ei in enriched_index:
                            rev = ei.get("revision", 1)
                            # BF-950 Amendment 1: only an int revision is counted; a hand-written
                            # text revision raised here. Amendment 2: the store creates every
                            # revision as an int but carries an existing one forward as +1, so a
                            # fractional history an operator started (3.5, 4.5) is not counted (L18).
                            if type(rev) is int and rev >= _rep_thresh and ei.get("updated"):
                                try:
                                    _ei_ts = datetime.fromisoformat(ei["updated"]).timestamp()
                                    if (now_ts - _ei_ts) < (_rep_window_h * 3600):
                                        warnings.append(
                                            f"You've written about {ei['topic']} {rev} times recently. "
                                            f"Review your existing entry before writing again."
                                        )
                                except (ValueError, TypeError):
                                    pass
                        if warnings:
                            result["notebook_repetition_warnings"] = warnings
            except Exception:
                logger.debug("Self-monitoring: notebook query failed for %s", callsign, exc_info=True)

            # Semantic pull: the agent's own notebook entries that contain its
            # department name (frontmatter included). BF-949: the walk is confined
            # to the agent's notebook directory and reads as the agent, so it sees
            # only entries under that directory, and of those only what it may read.
            # BF-950 Amendment 1: its own error boundary, so an index or repetition
            # failure on one entry no longer skips the read-back. It still runs only
            # when the listing above returned entries.
            try:
                if reader_dept and entries:
                    search_results = await rt._records_store.search(
                        reader_dept,
                        scope="ship",
                        reader_id=callsign,
                        reader_department=reader_dept,
                        directory=f"notebooks/{callsign}",
                    )
                    if search_results:
                        top = search_results[0]
                        # BF-950: dated, as the index line beside it is.
                        result["notebook_content"] = _notebook_read_back(
                            # BF-1015 S2 round 1: one ".md" off the end, so the topic is the file's own name and
                            # a [READ_NOTEBOOK] tag offered for it queues a read of that same file.
                            top.get("path", "").split("/")[-1].removesuffix(".md"),
                            top.get("snippet", "")[:300],
                            top.get("frontmatter"),
                            total_chars=top.get(CONTENT_CHARS_KEY),  # BF-1015 S2
                        )
            except Exception:
                logger.debug("Self-monitoring: notebook read-back failed for %s", callsign, exc_info=True)

            # --- Pending notebook reads from previous cycle ---
            pending_key = agent.id
            if pending_key in self._pending_notebook_reads:
                topic_slug = self._pending_notebook_reads.pop(pending_key)
                try:
                    if hasattr(rt, '_records_store') and rt._records_store:
                        entry = await rt._records_store.read_entry(
                            f"notebooks/{callsign}/{topic_slug}.md",
                            reader_id=callsign,
                            reader_department=reader_dept,
                        )
                        if entry:
                            body = entry.get("content", "")
                            body = body if type(body) is str else ""
                            # BF-1015 S2 (#1904): a normal entry whole; a cut past the bound is stated.
                            result["notebook_content"] = _notebook_read_back(
                                topic_slug,
                                body[:NOTEBOOK_READ_BACK_CHARS],
                                entry.get("frontmatter"),
                                total_chars=len(body),
                            )
                except Exception:
                    logger.debug("Self-monitoring: notebook read failed for %s/%s", callsign, topic_slug, exc_info=True)

        return result

    def _get_comm_gate_overrides(self, agent):
        """AD-625: Look up communication proficiency gate overrides."""
        _profiles = getattr(self._runtime, '_comm_profiles', {})
        _profile = _profiles.get(agent.id)
        if _profile is None:
            return None
        for rec in _profile.all_skills:
            if rec.skill_id == "communication":
                from probos.cognitive.comm_proficiency import get_gate_overrides
                return get_gate_overrides(rec.proficiency)
        return None

    # ------------------------------------------------------------------
    # AD-654a: Public wrappers for WardRoomPostPipeline cross-module calls
    # ------------------------------------------------------------------

    async def extract_and_execute_actions(
        self, agent: Any, text: str,
        *,
        post_budget: PostBudget | None = None,
        thread_id: str = "",
        post_id: str = "",
    ) -> tuple[str, list[dict]]:
        """Public wrapper for _extract_and_execute_actions (AD-654a; AD-1347 S2 adds the thread and post)."""
        return await self._extract_and_execute_actions(agent, text, post_budget=post_budget, thread_id=thread_id, post_id=post_id)

    async def is_similar_to_recent_posts(
        self, agent: Any, text: str, threshold: float = 0.5,
    ) -> bool:
        """Public wrapper for _is_similar_to_recent_posts (AD-654a)."""
        return await self._is_similar_to_recent_posts(agent, text, threshold)

    async def _is_similar_to_recent_posts(self, agent: Any, text: str, threshold: float = 0.5) -> bool:
        """BF-032: Check if proposed post is too similar to agent's recent Ward Room posts.

        Uses Jaccard similarity on word sets. Returns True if any recent post
        exceeds the similarity threshold.
        """
        rt = self._runtime
        if not rt or not hasattr(rt, 'ward_room') or not rt.ward_room:
            return False

        try:
            from probos.cognitive.standing_orders import get_department
            # AD-429e: Prefer ontology, fall back to legacy dict
            ont = getattr(rt, 'ontology', None)
            dept = (ont.get_agent_department(agent.agent_type) if ont else None) or get_department(agent.agent_type)
            channels = await rt.ward_room.list_channels()
            agent_posts: list[str] = []

            for ch in channels:
                try:
                    activity = await rt.ward_room.get_recent_activity(
                        ch.id, limit=10, since=None,
                    )
                    for a in activity:
                        author = a.get("author_id", "") or a.get("author", "")
                        if author == agent.id:
                            body = a.get("body", "")
                            if body:
                                agent_posts.append(body)
                except Exception:
                    logger.debug("Skipping channel", exc_info=True)
                    continue

            if not agent_posts:
                return False

            # Jaccard similarity on word sets
            new_words = set(text.lower().split())
            for post in agent_posts[:10]:  # BF-062: Check last 10 posts (was 3)
                old_words = set(post.lower().split())
                if not new_words or not old_words:
                    continue
                intersection = new_words & old_words
                union = new_words | old_words
                similarity = len(intersection) / len(union) if union else 0.0
                if similarity >= threshold:
                    return True

                # BF-197b: Containment check — if the shorter message's words
                # are mostly contained in the longer one, it's a near-duplicate
                # even when Jaccard is low (superset expansion dilutes Jaccard).
                shorter, longer = (new_words, old_words) if len(new_words) <= len(old_words) else (old_words, new_words)
                if shorter:
                    containment = len(shorter & longer) / len(shorter)
                    if containment >= 0.85:
                        return True

                # BF-062: Bigram similarity catches paraphrased near-duplicates
                new_bigrams = set(zip(text.lower().split(), text.lower().split()[1:]))
                old_bigrams = set(zip(post.lower().split(), post.lower().split()[1:]))
                if new_bigrams and old_bigrams:
                    bi_intersection = new_bigrams & old_bigrams
                    bi_union = new_bigrams | old_bigrams
                    bi_similarity = len(bi_intersection) / len(bi_union) if bi_union else 0.0
                    if bi_similarity >= threshold:
                        return True

            return False
        except Exception:
            logger.debug("Similarity check failed for %s", agent.id, exc_info=True)
            return False

    async def _post_to_ward_room(self, agent: Any, text: str) -> bool:
        """Create a Ward Room thread with the agent's proactive observation. BF-934: True when a thread was created."""
        rt = self._runtime

        # Find agent's department channel
        from probos.cognitive.standing_orders import get_department
        # AD-429e: Prefer ontology, fall back to legacy dict
        ont = getattr(rt, 'ontology', None)
        dept = (ont.get_agent_department(agent.agent_type) if ont else None) or get_department(agent.agent_type)

        channels = await rt.ward_room.list_channels()
        target_channel = None

        if dept:
            # Prefer department channel
            for ch in channels:
                if ch.channel_type == "department" and ch.department == dept:
                    target_channel = ch
                    break

        if not target_channel:
            # Fallback to All Hands (ship-wide)
            for ch in channels:
                if ch.channel_type == "ship":
                    target_channel = ch
                    break

        if not target_channel:
            logger.warning("BF-934: no channel to post the observation of %s: the observation is not posted", agent.agent_type)
            return False

        # Get callsign
        callsign = ""
        if hasattr(rt, 'callsign_registry'):
            callsign = rt.callsign_registry.get_callsign(agent.agent_type)

        # Truncate to first sentence/line for title, use full text as body
        text = _strip_bracket_markers(text)  # BF-174
        text = withhold_dm_blocks(text, agent_id=agent.id, where="observation")  # BF-874
        if not text:  # BF-874: nothing but DM blocks
            return False
        title_text = text.split('\n')[0][:100]
        if len(title_text) < len(text.split('\n')[0]):
            title_text += "..."

        _obs_thread = await rt.ward_room.create_thread(
            channel_id=target_channel.id,
            author_id=agent.id,
            title=f"[Observation] {title_text}",
            body=text,
            author_callsign=callsign or agent.agent_type,
        )
        # BF-198: Record own thread so router won't double-respond on event fan-out
        if rt.ward_room_router and _obs_thread is not None:
            _obs_tid = getattr(_obs_thread, 'id', '') or ''
            if _obs_tid:
                rt.ward_room_router.record_agent_response(agent.id, _obs_tid)

        # AD-493: Record observation fingerprint after successful posting
        if getattr(self, '_novelty_gate', None):
            try:
                self._novelty_gate.record(agent.id, text)
            except Exception:
                logger.debug("AD-493: Fingerprint recording failed", exc_info=True)
        return True

    async def _extract_and_execute_actions(
        self, agent: Any, text: str,
        *,
        post_budget: PostBudget | None = None,
        thread_id: str = "",
        post_id: str = "",
    ) -> tuple[str, list[dict]]:
        """AD-437: Extract structured actions from proactive response and execute them.

        AD-1347 S2: ``thread_id`` and ``post_id`` name the Ward Room thread and post a reply answers (the Ward Room
        pipeline passes them); a proactive thought has none. Only the agent-work tags read them.

        Currently supports:
        - [ENDORSE post_id UP/DOWN] — endorse a Ward Room post
        - [REPLY thread_id] ... [/REPLY] — reply to an existing thread

        Actions are gated by Earned Agency tier:
        - Ensign: no actions (can't think proactively anyway)
        - Lieutenant: endorse only
        - Commander+: endorse + reply

        Returns (cleaned_text, actions_executed).
        """
        rt = self._runtime
        if not rt or not rt.ward_room:
            return text, []

        # Determine agent's action permissions
        trust_score = rt.trust_network.get_score(agent.id)
        rank = Rank.from_trust(trust_score)
        actions_executed: list[dict] = []

        # AD-724-5: lift BF-120 markdown strip + log-only quality checks
        # (length floor, repetition, orphaned tags) into the shared DM sanity
        # gate. The gate itself never blocks; warnings log only. When the
        # runtime exposes no gate, apply_dm_sanity returns a no-op result
        # that preserves the input — Tier-2 log-and-degrade.
        _sanity = apply_dm_sanity(rt, agent.id, text)
        text = _sanity.cleaned_text

        # --- Endorsements (Lieutenant+) ---
        if rank.value != Rank.ENSIGN.value:
            cleaned, endorsements = rt.ward_room_router.extract_endorsements(text) if rt.ward_room_router else (text, [])
            if endorsements:
                await rt.ward_room_router.process_endorsements(endorsements, agent_id=agent.id)
                actions_executed.extend(
                    {"type": "endorse", "target": e["post_id"], "direction": e["direction"]}
                    for e in endorsements
                )
                text = cleaned

                # AD-428: Record exercise of Communication PCC
                if hasattr(rt, 'skill_service') and rt.skill_service:
                    try:
                        from probos.skill_framework import ExerciseSource

                        await rt.skill_service.record_exercise(agent.id, "communication", source=ExerciseSource.DUTY)
                    except Exception:
                        logger.debug("Skill exercise recording failed", exc_info=True)

        # --- Replies (Lieutenant+) --- BF-061
        if rank.value != Rank.ENSIGN.value:
            text, reply_actions = await self._extract_and_execute_replies(
                agent, text, post_budget=post_budget,
            )
            actions_executed.extend(reply_actions)

        # --- Direct Messages --- AD-453/AD-485
        # Read configurable minimum rank (default: ensign = everyone can DM)
        dm_min_rank_str = "ensign"
        if hasattr(rt, 'config') and hasattr(rt.config, 'communications'):
            dm_min_rank_str = rt.config.communications.dm_min_rank
        dm_min_rank = Rank[dm_min_rank_str.upper()] if dm_min_rank_str.upper() in Rank.__members__ else Rank.ENSIGN
        _RANK_ORDER_DM = [Rank.ENSIGN, Rank.LIEUTENANT, Rank.COMMANDER, Rank.SENIOR]
        dm_step_ran = _RANK_ORDER_DM.index(rank) >= _RANK_ORDER_DM.index(dm_min_rank)
        if dm_step_ran:
            _, dm_actions = await self.extract_and_execute_dms(agent, text)
            actions_executed.extend(dm_actions)
        # BF-874: fail closed here, before the BF-203 catch-all takes a tag and leaves its body. The guard
        # reads the DM step's input, not its output, so a stray [/DM] after a sent block is bounded by it.
        text = withhold_dm_blocks(text, agent_id=agent.id, where="response", dm_step_ran=dm_step_ran)

        # --- Group Chat (Commander+) --- AD-924
        gc_min_rank_str = "commander"
        if hasattr(rt, 'config') and hasattr(rt.config, 'communications'):
            gc_min_rank_str = getattr(rt.config.communications, 'group_chat_min_rank', 'commander')
        gc_min_rank = Rank[gc_min_rank_str.upper()] if gc_min_rank_str.upper() in Rank.__members__ else Rank.COMMANDER
        if _RANK_ORDER_DM.index(rank) >= _RANK_ORDER_DM.index(gc_min_rank):
            text, gc_actions = await self._extract_and_execute_group_chats(agent, text)
            actions_executed.extend(gc_actions)

        # --- Artifact output (Lieutenant+) --- AD-927
        art_min_rank_str = "lieutenant"
        if hasattr(rt, 'config') and hasattr(rt.config, 'communications'):
            art_min_rank_str = getattr(rt.config.communications, 'artifact_min_rank', 'lieutenant')
        art_min_rank = Rank[art_min_rank_str.upper()] if art_min_rank_str.upper() in Rank.__members__ else Rank.LIEUTENANT
        if _RANK_ORDER_DM.index(rank) >= _RANK_ORDER_DM.index(art_min_rank):
            text, art_actions = await self._extract_and_execute_artifacts(agent, text)
            actions_executed.extend(art_actions)

        # --- Show your work: status updates (Lieutenant+) --- AD-928
        status_min_rank_str = "lieutenant"
        if hasattr(rt, 'config') and hasattr(rt.config, 'communications'):
            status_min_rank_str = getattr(rt.config.communications, 'status_min_rank', 'lieutenant')
        status_min_rank = Rank[status_min_rank_str.upper()] if status_min_rank_str.upper() in Rank.__members__ else Rank.LIEUTENANT
        if _RANK_ORDER_DM.index(rank) >= _RANK_ORDER_DM.index(status_min_rank):
            text, status_actions = await self._extract_and_execute_statuses(agent, text)
            actions_executed.extend(status_actions)

        # --- Notebook writes (AD-434) ---
        notebook_matches = _NOTEBOOK_PATTERN.findall(text)
        for topic_slug, class_token, notebook_content in notebook_matches:
            notebook_content = notebook_content.strip()
            if not notebook_content or not self._runtime._records_store:
                continue
            try:
                callsign = getattr(agent, 'callsign', '') or agent.agent_type  # BF-218
                notebook_classification = _resolve_notebook_classification(
                    class_token, callsign=callsign, topic_slug=topic_slug,
                )
                department = ""
                if self._runtime.ontology:
                    dept = self._runtime.ontology.get_agent_department(agent.agent_type)
                    if dept:
                        department = dept.department_id if hasattr(dept, 'department_id') else str(dept)

                # AD-550: Read-before-write dedup gate
                dedup_enabled = True
                dedup_threshold = 0.8
                dedup_staleness = 72.0
                dedup_max_scan = 20
                if hasattr(self._runtime, 'config') and hasattr(self._runtime.config, 'records'):
                    rc = self._runtime.config.records
                    dedup_enabled = getattr(rc, 'notebook_dedup_enabled', True)
                    dedup_threshold = getattr(rc, 'notebook_similarity_threshold', 0.8)
                    dedup_staleness = getattr(rc, 'notebook_staleness_hours', 72.0)
                    dedup_max_scan = getattr(rc, 'notebook_max_scan_entries', 20)

                if dedup_enabled:
                    try:
                        dedup_result = await self._runtime._records_store.check_notebook_similarity(
                            callsign=callsign,
                            topic_slug=topic_slug,
                            new_content=notebook_content,
                            similarity_threshold=dedup_threshold,
                            staleness_hours=dedup_staleness,
                            max_scan_entries=dedup_max_scan,
                        )
                    except Exception:
                        logger.debug("AD-550: Dedup check failed for %s/%s, writing anyway", callsign, topic_slug, exc_info=True)
                        dedup_result = {"action": "write", "reason": "dedup_check_failed", "existing_path": None, "existing_content": None, "similarity": 0.0}

                    if dedup_result["action"] == "suppress":
                        logger.info(
                            "AD-550: Notebook write suppressed for %s/%s: %s (similarity=%.2f)",
                            callsign, topic_slug, dedup_result["reason"], dedup_result["similarity"],
                        )
                        # AD-555: Record dedup suppression for quality metrics
                        _quality_engine = getattr(self._runtime, '_notebook_quality_engine', None)
                        if _quality_engine:
                            _quality_engine.record_event("dedup_suppression")
                        actions_executed.append({
                            "type": "notebook_suppressed",
                            "topic": topic_slug,
                            "callsign": callsign,
                            "reason": dedup_result["reason"],
                        })
                        continue  # Skip this notebook block

                    # AD-552: Cumulative frequency check for self-repetition
                    rep_enabled = True
                    rep_window = 48.0
                    rep_threshold = 3
                    rep_novelty = 0.2
                    rep_suppress_count = 5
                    if hasattr(self._runtime, 'config') and hasattr(self._runtime.config, 'records'):
                        rc2 = self._runtime.config.records
                        rep_enabled = getattr(rc2, 'notebook_repetition_enabled', True)
                        rep_window = getattr(rc2, 'notebook_repetition_window_hours', 48.0)
                        rep_threshold = getattr(rc2, 'notebook_repetition_threshold_count', 3)
                        rep_novelty = getattr(rc2, 'notebook_repetition_novelty_threshold', 0.2)
                        rep_suppress_count = getattr(rc2, 'notebook_repetition_suppression_count', 5)

                    if rep_enabled:
                        try:
                            _rev = dedup_result.get("revision", 0)
                            _created_iso = dedup_result.get("created_iso")
                            if _rev >= rep_threshold and _created_iso:
                                _created_ts = datetime.fromisoformat(_created_iso).timestamp()
                                _hours_active = (time.time() - _created_ts) / 3600.0
                                if _hours_active < rep_window:
                                    _novelty = 1.0 - dedup_result.get("similarity", 0.0)
                                    _suppressed = False

                                    # Suppress: high revision + low novelty
                                    if _rev >= rep_suppress_count and _novelty < rep_novelty:
                                        _suppressed = True
                                        logger.info(
                                            "AD-552: Suppressing write — %s has written %s %d times in %.1fh with <%.0f%% novel content",
                                            callsign, topic_slug, _rev, _hours_active, rep_novelty * 100,
                                        )
                                        dedup_result["action"] = "suppress"

                                    # Emit event for detection (any revision over threshold in window)
                                    if _novelty < rep_novelty or (_rev >= rep_suppress_count and _novelty < 0.3):
                                        logger.info(
                                            "AD-552: Self-repetition detected for %s on %s (revision=%d, hours_active=%.1f, novelty=%.2f)",
                                            callsign, topic_slug, _rev, _hours_active, _novelty,
                                        )
                                        if hasattr(self._runtime, 'emit_event'):
                                            from probos.events import NotebookSelfRepetitionEvent
                                            evt = NotebookSelfRepetitionEvent(
                                                agent_id=agent.id,
                                                agent_callsign=callsign,
                                                topic_slug=topic_slug,
                                                revision=_rev,
                                                hours_active=round(_hours_active, 1),
                                                novelty=round(_novelty, 2),
                                                suppressed=_suppressed,
                                            )
                                            try:
                                                self._runtime.emit_event(evt)
                                            except Exception:
                                                logger.debug("AD-552: Event emission failed", exc_info=True)
                                        # AD-555: Record repetition alert for quality metrics
                                        _quality_engine = getattr(self._runtime, '_notebook_quality_engine', None)
                                        if _quality_engine:
                                            _quality_engine.record_event("repetition_alert", callsign=callsign)

                                    if _suppressed:
                                        actions_executed.append({
                                            "type": "notebook_suppressed",
                                            "topic": topic_slug,
                                            "callsign": callsign,
                                            "reason": "self_repetition_suppressed",
                                        })
                                        continue  # Skip this notebook block
                        except Exception:
                            logger.debug("AD-552: Frequency check failed for %s/%s", callsign, topic_slug, exc_info=True)

                # AD-553: Collect metrics snapshot and compute delta
                _nb_metrics: dict[str, Any] = {}
                _metric_capture_enabled = True
                if hasattr(self._runtime, 'config') and hasattr(self._runtime.config, 'records'):
                    _metric_capture_enabled = getattr(
                        self._runtime.config.records, 'notebook_metrics_enabled', True
                    )

                if _metric_capture_enabled:
                    try:
                        _nb_metrics = collect_notebook_metrics(self._runtime, agent.id)
                        # Baseline delta: compare with previous metrics if updating
                        if dedup_result.get("action") == "update":
                            _old_metrics = dedup_result.get("existing_metrics", {})
                            if _old_metrics and _nb_metrics:
                                _nb_metrics_delta = compute_metrics_delta(_old_metrics, _nb_metrics)
                                if _nb_metrics_delta:
                                    _nb_metrics["metrics_delta"] = _nb_metrics_delta
                    except Exception:
                        logger.debug("AD-553: Metric collection failed for %s/%s", callsign, topic_slug, exc_info=True)

                _notebook_path = await self._runtime._records_store.write_notebook(
                    callsign=callsign,
                    topic_slug=topic_slug,
                    content=notebook_content,
                    department=department,
                    tags=[topic_slug],
                    classification=notebook_classification,  # AD-1157
                    metrics=_nb_metrics if _nb_metrics else None,  # AD-553
                )
                actions_executed.append({
                    "type": "notebook_write",
                    "topic": topic_slug,
                    "callsign": callsign,
                })
                # AD-555: Record successful write for quality metrics
                _quality_engine = getattr(self._runtime, '_notebook_quality_engine', None)
                if _quality_engine:
                    _quality_engine.record_event("dedup_write")
                logger.info("Notebook entry written: %s/%s", callsign, topic_slug)

                # AD-554: Real-time cross-agent convergence/divergence detection
                _conv_enabled = True
                if hasattr(self._runtime, 'config') and hasattr(self._runtime.config, 'records'):
                    _conv_enabled = getattr(
                        self._runtime.config.records, 'realtime_convergence_enabled', True
                    )

                if _conv_enabled and department:
                    try:
                        _rc554 = getattr(self._runtime.config, 'records', None) if hasattr(self._runtime, 'config') else None
                        conv_result = await self._runtime._records_store.check_cross_agent_convergence(
                            anchor_callsign=callsign,
                            anchor_department=department,
                            anchor_topic_slug=topic_slug,
                            anchor_content=notebook_content,
                            convergence_threshold=getattr(_rc554, 'realtime_convergence_threshold', 0.5) if _rc554 else 0.5,
                            divergence_threshold=getattr(_rc554, 'realtime_divergence_threshold', 0.3) if _rc554 else 0.3,
                            staleness_hours=getattr(_rc554, 'realtime_convergence_staleness_hours', 72.0) if _rc554 else 72.0,
                            max_scan_per_agent=getattr(_rc554, 'realtime_max_scan_per_agent', 5) if _rc554 else 5,
                            min_convergence_agents=getattr(_rc554, 'realtime_min_convergence_agents', 2) if _rc554 else 2,
                            min_convergence_departments=getattr(_rc554, 'realtime_min_convergence_departments', 2) if _rc554 else 2,
                        )

                        if conv_result.get("convergence_detected"):
                            # 1. Auto-generate convergence report
                            report_path = await self._write_convergence_report(
                                conv_result, callsign, topic_slug,
                            )
                            conv_result["report_path"] = report_path or ""

                            # 2. Emit typed event
                            if hasattr(self._runtime, 'emit_event'):
                                from probos.events import ConvergenceDetectedEvent
                                evt = ConvergenceDetectedEvent(
                                    agents=conv_result["convergence_agents"],
                                    departments=conv_result["convergence_departments"],
                                    topic=conv_result.get("convergence_topic", topic_slug),
                                    coherence=conv_result.get("convergence_coherence", 0.0),
                                    source="realtime",
                                    report_path=conv_result.get("report_path", ""),
                                )
                                try:
                                    self._runtime.emit_event(evt)
                                except Exception:
                                    logger.debug("AD-554: Convergence event emission failed", exc_info=True)

                            # 3. Bridge Alert
                            await self._emit_convergence_bridge_alert(conv_result)

                            # AD-583: Wrong convergence escalation
                            if not conv_result.get("convergence_is_independent", True):
                                # Emit WrongConvergenceDetectedEvent
                                if hasattr(self._runtime, 'emit_event'):
                                    from probos.events import WrongConvergenceDetectedEvent
                                    wc_evt = WrongConvergenceDetectedEvent(
                                        agents=conv_result["convergence_agents"],
                                        departments=conv_result["convergence_departments"],
                                        topic=conv_result.get("convergence_topic", topic_slug),
                                        coherence=conv_result.get("convergence_coherence", 0.0),
                                        independence_score=conv_result.get("convergence_independence_score", 0.0),
                                        source="realtime",
                                    )
                                    try:
                                        self._runtime.emit_event(wc_evt)
                                    except Exception:
                                        logger.debug("AD-583: Wrong convergence event emission failed", exc_info=True)
                                # Bridge Alert (ALERT severity)
                                await self._emit_wrong_convergence_bridge_alert(conv_result)
                                logger.warning(
                                    "AD-583: Wrong convergence detected — %d agents, independence=%.2f",
                                    len(conv_result["convergence_agents"]),
                                    conv_result.get("convergence_independence_score", 0.0),
                                )

                            # AD-555: Record convergence for quality metrics
                            _quality_engine = getattr(self._runtime, '_notebook_quality_engine', None)
                            if _quality_engine:
                                _quality_engine.record_event(
                                    "convergence",
                                    agents=conv_result.get("convergence_agents", []),
                                )

                            logger.info(
                                "AD-554: Real-time convergence detected! %d agents from %d depts on %s",
                                len(conv_result["convergence_agents"]),
                                len(conv_result["convergence_departments"]),
                                conv_result.get("convergence_topic", topic_slug),
                            )

                        if conv_result.get("divergence_detected"):
                            # AD-1426: record the change contradict_entry would make for each divergent pair, first,
                            # so a later failure in this branch cannot drop it. Nothing is applied; the recorder
                            # raises no Exception. No recorder (belief_revision.enabled off) leaves this branch as before.
                            if self._belief_shadow is not None:
                                await self._belief_shadow.record_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                )
                            # AD-1427 S2a (#2075): hold the conflict in both agents' working memory before the alert
                            # below is checked. It catches Exception; None (the flag off) leaves this branch as before.
                            # AD-1427 S3: the report's alert_hold_key goes to the alert check below. No await runs
                            # between the two: the typed event is emitted synchronously, and the alert method checks
                            # before its first await.
                            _alert_hold_key: str | None = None
                            if self._divergence_conflicts is not None:
                                _alert_hold_key = self._divergence_conflicts.hold_from_divergence(
                                    conv_result, anchor_path=_notebook_path, anchor_holder=callsign,
                                ).alert_hold_key
                            # 1. Emit typed event
                            if hasattr(self._runtime, 'emit_event'):
                                from probos.events import DivergenceDetectedEvent
                                evt = DivergenceDetectedEvent(
                                    agents=conv_result["divergence_agents"],
                                    departments=conv_result["divergence_departments"],
                                    topic=conv_result.get("divergence_topic", topic_slug),
                                    similarity=conv_result.get("divergence_similarity", 0.0),
                                )
                                try:
                                    self._runtime.emit_event(evt)
                                except Exception:
                                    logger.debug("AD-554: Divergence event emission failed", exc_info=True)

                            # 2. Bridge Alert
                            await self._emit_divergence_bridge_alert(conv_result, held_key=_alert_hold_key)

                            # AD-555: Record divergence for quality metrics
                            _quality_engine = getattr(self._runtime, '_notebook_quality_engine', None)
                            if _quality_engine:
                                _quality_engine.record_event("divergence")

                            logger.info(
                                "AD-554: Divergence detected! %s on %s (similarity=%.2f)",
                                ", ".join(conv_result["divergence_agents"]),
                                conv_result.get("divergence_topic", topic_slug),
                                conv_result.get("divergence_similarity", 0.0),
                            )

                    except Exception:
                        logger.debug("AD-554: Cross-agent scan failed for %s/%s", callsign, topic_slug, exc_info=True)
            except Exception as e:
                logger.warning("Notebook write failed for %s: %s", topic_slug, e)

        # BF-060: Strip ALL notebook blocks from text using regex (not string replace)
        # text.replace() failed because .strip() on captured content caused whitespace mismatch
        text = _NOTEBOOK_PATTERN.sub('', text).strip()

        # AD-504: [READ_NOTEBOOK topic-slug] — queue for next cycle injection
        # BF-1015 S2: the module's pattern, which a read-back notice also checks its tag against.
        for match in _READ_NOTEBOOK_TAG_RE.finditer(text):
            topic_slug = match.group(1)
            self._pending_notebook_reads[agent.id] = topic_slug
            logger.debug("Queued notebook read for %s: %s",
                        getattr(agent, 'callsign', agent.agent_type), topic_slug)
        text = _READ_NOTEBOOK_TAG_RE.sub('', text).strip()

        # --- AD-573c: Agent-writable scratchpad NOTE action tag ---
        # Mirrors notebook_pattern shape: [NOTE tag]body[/NOTE].
        # Pipes the body through working_memory.add_scratchpad() (Combo A
        # AD-573b helper) and emits WORKING_MEMORY_NOTE_RECORDED.
        note_pattern = r'\[NOTE\s+([\w-]+)\](.*?)\[/NOTE\]'
        wm = getattr(self._runtime, "working_memory", None)
        for tag, note_body in re.findall(note_pattern, text, re.DOTALL):
            note_text = (note_body or "").strip()
            if not note_text or wm is None:
                continue
            try:
                wm.add_scratchpad(note_text)
            except Exception:
                logger.warning(
                    "AD-573c: add_scratchpad failed for %s; note dropped",
                    getattr(agent, "callsign", agent.agent_type),
                    exc_info=True,
                )
                continue
            try:
                self._runtime.emit_event(
                    EventType.WORKING_MEMORY_NOTE_RECORDED,
                    {
                        "agent_id": agent.id,
                        "tag": tag,
                        "text_len": len(note_text),
                    },
                )
            except Exception:
                logger.debug(
                    "AD-573c: WORKING_MEMORY_NOTE_RECORDED emit failed",
                    exc_info=True,
                )
        text = re.sub(note_pattern, '', text, flags=re.DOTALL).strip()

        # --- Proposals (AD-412) — all ranks ---
        proposal_pattern = PROPOSAL_PATTERN
        proposal = parse_proposal_block(text)  # BF-934: the one reading of a block, here and in the [NO_RESPONSE] gate
        _proposer = getattr(agent, 'callsign', '') or getattr(agent, 'agent_type', 'unknown')
        if proposal.extra_blocks:
            logger.warning(
                "BF-934: %d more [PROPOSAL] block(s) from %s are ignored: one proposal is filed per output",
                proposal.extra_blocks, _proposer,
            )
        if proposal.found:
            reason = proposal.problem
            if not reason:
                if not rt.ward_room_router:
                    reason = "no_router"
                else:
                    try:
                        from probos.types import IntentMessage
                        intent = IntentMessage(
                            intent="propose_improvement",
                            params={
                                "title": proposal.title,
                                "rationale": proposal.rationale,
                                "affected_systems": list(proposal.affected),
                                "priority_suggestion": proposal.priority,
                            },
                            context=f"Proactive proposal from {getattr(agent, 'agent_type', 'unknown')}",
                        )
                        posted = await rt.ward_room_router.handle_propose_improvement(intent, agent)
                        if isinstance(posted, dict) and posted.get("success") is False:
                            reason = f"router_refused: {posted.get('error', '')}"
                        else:
                            actions_executed.append({
                                "type": "proposal",
                                "title": proposal.title,
                                "priority": proposal.priority,
                            })
                            logger.debug(
                                "AD-412: Proposal extracted from %s: %s",
                                getattr(agent, 'agent_type', 'unknown'), proposal.title,
                            )
                    except Exception as exc:
                        reason = f"post_failed: {type(exc).__name__}"
                        logger.debug("AD-412: Failed to post proposal from %s", _proposer, exc_info=True)
            if reason:  # BF-934: a decision that cannot be filed is said, with the agent and why, and recorded as an entry
                logger.warning("BF-934: proposal from %s (%s) not posted: %s", _proposer, getattr(agent, 'agent_type', 'unknown'), reason)
                actions_executed.append({"type": "proposal_suppressed", "reason": reason})
        elif re.search(r'\[PROPOSAL\]', text):
            # [PROPOSAL] present but didn't match strict pattern — log for debugging
            logger.warning(
                "BF-934: Malformed [PROPOSAL] block from %s — requires newlines between tags",
                _proposer,
            )
            actions_executed.append({"type": "proposal_suppressed", "reason": "malformed_block"})

        # Strip proposal block from text regardless of submission success.
        # Uses the same strict pattern — if the regex didn't match above,
        # BF-203 catch-all below handles the orphaned [PROPOSAL] tag.
        # [/PROPOSAL] is explicitly stripped here since BF-203's regex does NOT
        # match [/UPPERCASE] closing tags.
        text = re.sub(proposal_pattern, '', text, flags=re.DOTALL).strip()
        text = re.sub(r'\[/PROPOSAL\]', '', text).strip()

        # AD-526a: Recreation actions — rank-gated via config
        rec_min_rank_str = "ensign"
        if hasattr(rt, 'config') and hasattr(rt.config, 'communications'):
            rec_min_rank_str = rt.config.communications.recreation_min_rank
        rec_min_rank = Rank[rec_min_rank_str.upper()] if rec_min_rank_str.upper() in Rank.__members__ else Rank.ENSIGN
        _RANK_ORDER_REC = [Rank.ENSIGN, Rank.LIEUTENANT, Rank.COMMANDER, Rank.SENIOR]
        if _RANK_ORDER_REC.index(rank) >= _RANK_ORDER_REC.index(rec_min_rank):
            # BF-122: Resolve callsign for this agent (was undefined — relied on
            # leaked variable from notebook loop, causing NameError when agent
            # produced [CHALLENGE] without [NOTEBOOK])
            callsign = ""
            if hasattr(rt, 'callsign_registry'):
                callsign = rt.callsign_registry.get_callsign(agent.agent_type)

            # AD-526a: [CHALLENGE @callsign game_type] — challenge another crew member to a game
            challenge_pattern = CHALLENGE_TAG_PATTERN  # BF-1073: a multi-word or apostrophe name too
            for match in re.finditer(challenge_pattern, text):
                target_callsign = match.group(1)
                game_type = match.group(2)
                try:
                    rec_svc = getattr(rt, 'recreation_service', None)
                    if rec_svc:
                        # Resolve target callsign to agent
                        target_agent = None
                        if hasattr(rt, 'callsign_registry'):
                            target_agent = rt.callsign_registry.resolve(target_callsign)
                        if not target_agent:
                            logger.debug("AD-526a: Target callsign %s not found", target_callsign)
                            continue
                        # Create game in Recreation channel thread
                        rec_ch = None
                        if rt.ward_room:
                            channels = await rt.ward_room.list_channels()
                            rec_ch = next((c for c in channels if c.name == "Recreation"), None)
                        thread_id = ""
                        if rec_ch and rt.ward_room:
                            thread = await rt.ward_room.create_thread(
                                channel_id=rec_ch.id,
                                author_id=agent.id,
                                title=f"[Challenge] {callsign} challenges {target_callsign} to {game_type}!",
                                body=f"{callsign} has challenged {target_callsign} to a game of {game_type}! Reply to accept.",
                                author_callsign=callsign,
                            )
                            thread_id = thread.id if thread else ""
                        game_info = await rec_svc.create_game(
                            game_type=game_type,
                            challenger=callsign,
                            opponent=target_callsign,
                            thread_id=thread_id,
                        )
                        actions_executed.append({
                            "action": "challenge",
                            "target": target_callsign,
                            "game_type": game_type,
                            "game_id": game_info["game_id"],
                        })
                        logger.info("AD-526a: %s challenged %s to %s (game %s)",
                                    callsign, target_callsign, game_type, game_info["game_id"])

                        # AD-573: Register game engagement in working memory
                        try:
                            wm = getattr(agent, 'working_memory', None)
                            if wm:
                                from probos.cognitive.agent_working_memory import ActiveEngagement
                                wm.add_engagement(ActiveEngagement(
                                    engagement_type="game",
                                    engagement_id=game_info["game_id"],
                                    summary=f"Playing {game_type} against {target_callsign}",
                                    state={
                                        "game_type": game_type,
                                        "opponent": target_callsign,
                                    },
                                ))
                        except Exception:
                            logger.debug("AD-573: Working memory game engagement record failed", exc_info=True)
                except Exception as e:
                    logger.warning("AD-526a: CHALLENGE failed for %s: %s", callsign, e)
            text = re.sub(challenge_pattern, '', text).strip()

            # AD-526a: [MOVE position] — make a move in an active game
            move_pattern = r'\[MOVE\s+(\S+)\]'
            for match in re.finditer(move_pattern, text):
                position = match.group(1)
                try:
                    rec_svc = getattr(rt, 'recreation_service', None)
                    if rec_svc:
                        # AD-572: DRY — use get_game_by_player()
                        player_game = rec_svc.get_game_by_player(callsign)
                        if player_game and player_game.get("state", {}).get("current_player") == callsign:
                            game_info = await rec_svc.make_move(
                                game_id=player_game["game_id"],
                                player=callsign,
                                move=position,
                            )
                            actions_executed.append({
                                "action": "game_move",
                                "game_id": player_game["game_id"],
                                "move": position,
                            })
                            # Post board update to Recreation channel
                            if rt.ward_room and player_game.get("thread_id"):
                                board = rec_svc.render_board(player_game["game_id"]) if not game_info.get("result") else ""
                                result = game_info.get("result")
                                if result:
                                    status = result.get("status", "")
                                    winner = result.get("winner", "")
                                    body = f"Game over! {'Winner: ' + winner if winner else 'Draw!'}"
                                else:
                                    _next = game_info['state']['current_player']
                                    # BF-212: @mention next player so they receive the notification
                                    body = f"```\n{board}\n```\nYour move, @{_next}"
                                # BF-237: Enforce single-post budget
                                if post_budget is not None and post_budget.spent:
                                    logger.warning(
                                        "BF-237: Suppressing additional [MOVE] board post from %s — post budget spent",
                                        agent.agent_type,
                                    )
                                else:
                                    try:
                                        await rt.ward_room.create_post(
                                            thread_id=player_game["thread_id"],
                                            author_id=agent.id,
                                            body=body,
                                            author_callsign=callsign,
                                        )
                                        # BF-237: Mark budget as spent
                                        if post_budget is not None:
                                            post_budget.spent = True
                                    except Exception:
                                        logger.debug("AD-526a: Board update post failed", exc_info=True)

                            # BF-125: Game-over WM cleanup handled by GAME_COMPLETED subscriber.
                            # In-progress state sync handled by proactive loop (line 1139-1165).
                        else:
                            logger.debug("AD-526a: No active game for %s", callsign)
                except Exception as e:
                    logger.warning("AD-526a: MOVE failed for %s: %s", callsign, e)
            text = re.sub(move_pattern, '', text).strip()

        # --- ASSIGN (AD-654d) — Lieutenant+ only ---
        assign_min_rank = Rank.LIEUTENANT
        _RANK_ORDER_ASSIGN = [Rank.ENSIGN, Rank.LIEUTENANT, Rank.COMMANDER, Rank.SENIOR]
        can_assign = _RANK_ORDER_ASSIGN.index(rank) >= _RANK_ORDER_ASSIGN.index(assign_min_rank)

        assign_pattern = r'\[ASSIGN\s+@([\w-]+)\]\s*(.*?)\s*\[/ASSIGN\]'
        if can_assign:
            for match in re.finditer(assign_pattern, text, re.DOTALL):
                target_callsign = match.group(1)
                task_description = match.group(2).strip()
                if rt.dispatcher and rt.callsign_registry:
                    resolved = rt.callsign_registry.resolve(target_callsign)
                    target_agent_id = resolved.get("agent_id") if resolved else None
                    if target_agent_id and target_agent_id != agent.id:
                        from probos.activation import task_event_for_agent
                        event = task_event_for_agent(
                            agent_id=target_agent_id,
                            source_type="agent",
                            source_id=agent.id,
                            event_type="task_assigned",
                            priority=Priority.NORMAL,
                            payload={
                                "from_agent_id": agent.id,
                                "from_callsign": getattr(agent, 'callsign', ''),
                                "task_description": task_description,
                            },
                        )
                        _res = await rt.dispatcher.dispatch(event)
                        # BF-810: a dispatch nobody accepted is not an
                        # assignment. This recorded one unconditionally.
                        if _res.accepted:
                            actions_executed.append({"type": "assign", "target": target_callsign, "task": task_description})
                            logger.info("AD-654d: %s assigned task to @%s", agent.id[:12], target_callsign)
                        else:
                            logger.warning(
                                "AD-654d: assignment from %s to @%s not accepted "
                                "(rejected=%d unroutable=%d); not recorded",
                                agent.id[:12], target_callsign,
                                _res.rejected, _res.unroutable,
                            )
        text = re.sub(assign_pattern, '', text, flags=re.DOTALL).strip()

        # --- CREW (AD-868) — Lieutenant+ only: self-originate a crew task ---
        crew_min_rank = Rank.LIEUTENANT
        can_originate_crew = (
            _RANK_ORDER_ASSIGN.index(rank)
            >= _RANK_ORDER_ASSIGN.index(crew_min_rank)
        )
        crew_pattern = r'\[CREW\]\s*(.*?)\s*\[/CREW\]'
        if can_originate_crew:
            crew_session_service = getattr(rt, "crew_session_service", None)
            for match in re.finditer(crew_pattern, text, re.DOTALL):
                goal = match.group(1).strip()
                if not goal:
                    continue
                if crew_session_service is None:
                    logger.info(
                        "AD-1128: %s emitted a [CREW] goal but unified "
                        "CrewSession ingress is not wired; no work was created",
                        agent.id[:12],
                    )
                    continue
                try:
                    result = await crew_session_service.open_or_resume(
                        principal=crew_session_service.agent_principal(agent.id),
                        goal=goal,
                        success_criteria=[
                            "Complete the stated goal with verifiable evidence.",
                        ],
                        expected_deliverable=(
                            "A verified result for the stated goal."
                        ),
                    )
                except Exception:
                    logger.warning(
                        "AD-1128: unified CrewSession admission rejected the "
                        "[CREW] goal from %s; the proactive loop continues "
                        "without alternate work creation",
                        agent.id[:12], exc_info=True,
                    )
                    continue
                actions_executed.append({
                    "type": "crew",
                    "parent_id": result.parent_id,
                    "goal": goal,
                })
                logger.info(
                    "AD-1128: %s admitted CrewSession parent=%s disposition=%s; "
                    "the AD-1127 scheduler owns execution",
                    agent.id[:12],
                    result.parent_id,
                    result.disposition,
                )
        # Ensign silently ignored (no [CREW] privilege); strip the tag regardless.
        text = re.sub(crew_pattern, '', text, flags=re.DOTALL).strip()

        # --- HANDOFF (AD-654d) — any rank ---
        handoff_pattern = r'\[HANDOFF\s+@([\w-]+)\]\s*(.*?)\s*\[/HANDOFF\]'
        for match in re.finditer(handoff_pattern, text, re.DOTALL):
            target_callsign = match.group(1)
            handoff_context = match.group(2).strip()
            if rt.dispatcher and rt.callsign_registry:
                resolved = rt.callsign_registry.resolve(target_callsign)
                target_agent_id = resolved.get("agent_id") if resolved else None
                if target_agent_id and target_agent_id != agent.id:
                    from probos.activation import task_event_for_agent
                    event = task_event_for_agent(
                        agent_id=target_agent_id,
                        source_type="agent",
                        source_id=agent.id,
                        event_type="task_handoff",
                        priority=Priority.CRITICAL,
                        payload={
                            "from_agent_id": agent.id,
                            "from_callsign": getattr(agent, 'callsign', ''),
                            "handoff_context": handoff_context,
                        },
                    )
                    _res = await rt.dispatcher.dispatch(event)
                    # BF-810: a handoff nobody accepted is not a handoff.
                    if _res.accepted:
                        actions_executed.append({"type": "handoff", "target": target_callsign, "context": handoff_context})
                        logger.info("AD-654d: %s handed off to @%s", agent.id[:12], target_callsign)
                    else:
                        logger.warning(
                            "AD-654d: handoff from %s to @%s not accepted "
                            "(rejected=%d unroutable=%d); not recorded",
                            agent.id[:12], target_callsign,
                            _res.rejected, _res.unroutable,
                        )
        text = re.sub(handoff_pattern, '', text, flags=re.DOTALL).strip()

        # --- Agent-created work (AD-1347 S2) — Lieutenant+; only while the service exists, so off is untouched ---
        # Before BF-203: each tag has a closed form and is stripped whole here. Off (no service at all) neither imports
        # nor calls the tag module (A1, F12); a runtime holding something else asks only whether it is the service.
        if getattr(rt, "agent_work", None) is not None:
            from probos.agent_work_tags import agent_work_service, apply_agent_work_tags

            if agent_work_service(rt) is not None:
                text, work_actions = await apply_agent_work_tags(
                    text, runtime=rt, actor=agent.id, rank=rank, thread_id=thread_id, post_id=post_id,
                )
                actions_executed.extend(work_actions)

        # BF-203: Strip unrecognized bracket command tags that the LLM hallucinated.
        # Known tags (REPLY, DM, ENDORSE, NOTEBOOK, READ_NOTEBOOK, CHALLENGE, MOVE,
        # PROPOSAL with closing [/PROPOSAL]) are extracted above. BF-203's regex does
        # NOT match [/UPPERCASE] closing-tag patterns, so any tag with a closing form
        # must be fully stripped by its handler above — including the closing tag.
        # Any remaining [UPPERCASE_COMMAND ...] patterns are hallucinations.
        text = re.sub(r'\[(?:[A-Z][A-Z_]+)(?:\s[^\]]{0,120})?\]', '', text).strip()

        return text, actions_executed

    async def _write_convergence_report(
        self, conv_result: dict, anchor_callsign: str, topic_slug: str,
    ) -> str | None:
        """AD-554: Auto-generate a convergence report in Ship's Records."""
        try:
            from uuid import uuid4 as _uuid4
            ts_slug = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
            uid = str(_uuid4())[:8]
            report_path = f"reports/convergence/convergence-{ts_slug}-{uid}.md"

            agents = conv_result.get("convergence_agents", [])
            departments = conv_result.get("convergence_departments", [])
            coherence = conv_result.get("convergence_coherence", 0.0)
            topic = conv_result.get("convergence_topic", topic_slug)

            # Build perspectives from match data
            perspectives = ""
            matches = conv_result.get("convergence_matches", [])
            for m in matches:
                cs = m.get("callsign", "unknown")
                dept = m.get("department", "unknown")
                path = m.get("path", "")
                # Read content for the perspective
                snippet = ""
                if path and hasattr(self._runtime, '_records_store'):
                    try:
                        entry = await self._runtime._records_store.read_entry(
                            path, reader_id="system", reader_department="",
                        )
                        if entry:
                            snippet = entry.get("content", "")[:300].strip()
                    except Exception:
                        pass
                perspectives += f"\n### {cs} ({dept})\n\n{snippet}\n"

            report_content = (
                f"## Real-Time Convergence Report\n\n"
                f"**Detected:** {datetime.utcnow().isoformat()}Z\n\n"
                f"**Source:** Real-time notebook monitor\n\n"
                f"**Topic:** {topic}\n\n"
                f"**Agents:** {', '.join(sorted(agents))}\n\n"
                f"**Departments:** {', '.join(sorted(departments))}\n\n"
                f"**Coherence:** {coherence:.3f}\n\n"
                f"## Contributing Perspectives\n{perspectives}\n"
            )

            await self._runtime._records_store.write_entry(
                author="system",
                path=report_path,
                content=report_content,
                message=f"AD-554: Real-time convergence report ({topic})",
                classification="ship",
                tags=["convergence", "ad-554", "realtime"],
            )
            return report_path
        except Exception:
            logger.debug("AD-554: Failed to write convergence report", exc_info=True)
            return None

    async def _emit_convergence_bridge_alert(self, conv_result: dict) -> None:
        """AD-554: Create and deliver a convergence BridgeAlert."""
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        alerts = rt.bridge_alerts.check_realtime_convergence(conv_result)
        for alert in alerts:
            try:
                await rt.ward_room_router.deliver_bridge_alert(alert)
            except Exception:
                logger.debug("AD-554: Bridge alert delivery failed", exc_info=True)

    async def _emit_wrong_convergence_bridge_alert(self, conv_result: dict) -> None:
        """AD-583: Create and deliver a wrong convergence BridgeAlert."""
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        alerts = rt.bridge_alerts.check_wrong_convergence(conv_result)
        for alert in alerts:
            try:
                await rt.ward_room_router.deliver_bridge_alert(alert)
            except Exception:
                logger.debug("AD-583: Wrong convergence alert delivery failed", exc_info=True)

    async def _emit_divergence_bridge_alert(self, conv_result: dict, *, held_key: str | None = None) -> None:
        """AD-554: Create and deliver a divergence BridgeAlert.

        AD-1427 S3 (#2075): a ``held_key`` that is not None goes to ``check_divergence``; with None the call passes
        ``conv_result`` alone, as the base does.

        BF-1017 S3 (#1909): ``post_bridge_alert`` returns a thread id, the empty string (no readable id) or None.
        ``record_divergence_post`` gets that value, or None for an ``Exception``. #2089 A4: a ``CancelledError`` also
        reports None, which removes the raise's in-flight entry and puts back the record it replaced, and then
        propagates. The cancelled post may be stored (its commit can complete before the cancellation arrives); the
        next raise of the key then posts the advisory a second time, as after a failed post (BF-1009's rule).
        """
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        if held_key is None:
            alerts = rt.bridge_alerts.check_divergence(conv_result)
        else:
            alerts = rt.bridge_alerts.check_divergence(conv_result, held_key=held_key)
        for alert in alerts:
            thread_id: str | None = None
            try:
                thread_id = await rt.ward_room_router.post_bridge_alert(alert)
            except asyncio.CancelledError:  # #2089 A4: report the post as not made, then let the cancellation through
                rt.bridge_alerts.record_divergence_post(alert, None)
                raise
            except Exception:  # BF-1017 S3: log and degrade; record_divergence_post then gets None (D6)
                logger.warning("AD-554: Divergence bridge alert delivery failed", exc_info=True)
            rt.bridge_alerts.record_divergence_post(alert, thread_id)

    async def _resolve_thread_id(self, thread_id: str) -> str | None:
        """BF-061: Resolve a full or partial thread ID to an actual thread ID."""
        rt = self._runtime
        # Try exact match first
        thread = await rt.ward_room.get_thread(thread_id)
        if thread:
            return thread_id
        # Try prefix match on recent threads across channels
        if len(thread_id) < 36:
            channels = await rt.ward_room.list_channels()
            for ch in channels:
                try:
                    # BF-1016 (#1907): 0.0, not None. The query is "created_at > since", which matches no row when since is NULL.
                    activity = await rt.ward_room.get_recent_activity(ch.id, limit=20, since=0.0)
                    for item in activity:
                        tid = item.get("thread_id", "") or item.get("id", "")
                        if tid and tid.startswith(thread_id):
                            return tid
                except Exception:
                    logger.debug("Skipping channel", exc_info=True)
                    continue
        return None

    async def _extract_and_execute_replies(
        self, agent: Any, text: str,
        *,
        post_budget: PostBudget | None = None,
    ) -> tuple[str, list[dict]]:
        """AD-437: Extract [REPLY thread_id]...[/REPLY] blocks and post as replies.

        Allows Lieutenant+ agents to reply to existing threads instead of
        always creating new threads for every observation.
        """
        import re
        rt = self._runtime
        actions: list[dict] = []

        # BF-061: More flexible pattern — optional thread: prefix, no mandatory newline
        pattern = re.compile(
            r'\[REPLY\s+(?:thread:?\s*)?(\S+)\]\s*(.*?)\s*\[/REPLY\]',
            re.DOTALL | re.IGNORECASE,
        )

        for match in pattern.finditer(text):
            thread_id = match.group(1)
            # AD-1443 (#2320): the source tag comes off before anything below reads the reply.
            reply_body, source = take_source(match.group(2).strip())
            if not reply_body:
                continue

            try:
                # BF-061: Resolve thread ID (may be partial or prefixed)
                resolved_id = await self._resolve_thread_id(thread_id)
                if not resolved_id:
                    logger.debug("AD-437: Reply target thread %s not found", thread_id)
                    continue
                thread_id = resolved_id
                thread = await rt.ward_room.get_thread(thread_id)

                # Check thread isn't locked
                thread_data = thread.get("thread", thread)
                if thread_data.get("locked"):
                    logger.debug("AD-437: Reply target thread %s is locked", thread_id)
                    continue

                # BF-105: Self-similarity guard for replies (mirrors BF-032 for new threads)
                if await self._is_similar_to_recent_posts(agent, reply_body):
                    logger.debug(
                        "BF-105: Suppressed similar reply from %s to thread %s",
                        agent.agent_type, thread_id[:8],
                    )
                    continue

                # BF-171 + AD-625: Per-agent per-channel reply cooldown (proficiency-modulated)
                channel_id = thread_data.get("channel_id", "")
                if channel_id:
                    _reply_cd = 120  # Default (Competent tier)
                    _overrides = self._get_comm_gate_overrides(agent)
                    if _overrides is not None:
                        _reply_cd = _overrides.reply_cooldown_seconds
                    cooldown_key = f"{agent.id}:{channel_id}"
                    last_reply = self._reply_cooldowns.get(cooldown_key, 0.0)
                    if last_reply > 0 and (time.monotonic() - last_reply) < _reply_cd:
                        logger.debug(
                            "BF-171: Reply cooldown for %s in channel %s (%.0fs remaining)",
                            agent.agent_type, channel_id[:8],
                            _reply_cd - (time.monotonic() - last_reply),
                        )
                        continue

                # BF-201: Thread post cap — proactive path
                wr_router = getattr(rt, 'ward_room_router', None)
                if wr_router and thread_id:
                    try:
                        _td = await rt.ward_room.get_thread(thread_id)
                        if _td:
                            _max = getattr(rt.config.ward_room, 'max_thread_posts', 50)
                            if len(_td.get("posts", [])) >= _max:
                                logger.debug("BF-201: Thread %s at post cap, skipping proactive reply", thread_id[:8])
                                continue
                    except Exception:
                        pass  # Safe default: allow reply

                # Get callsign
                callsign = ""
                if hasattr(rt, 'callsign_registry'):
                    callsign = rt.callsign_registry.get_callsign(agent.agent_type)

                # BF-121: Extract CHALLENGE/MOVE from reply body before posting.
                # Agents wrap structured commands inside [REPLY] blocks when
                # responding to threads. Without this, commands are posted as
                # text but never parsed — the REPLY block is stripped from
                # `text` before the command regexes run.
                reply_body, reply_cmd_actions = await self._extract_commands_from_reply(
                    agent, reply_body, callsign,
                )
                # AD-724-5: run reply body through the shared sanity gate so
                # WR replies get the same orphaned-tag / repetition /
                # length-floor visibility as DM one-shots.
                _reply_sanity = apply_dm_sanity(rt, agent.id, reply_body)
                reply_body = _reply_sanity.cleaned_text
                reply_body = _strip_bracket_markers(reply_body)  # BF-174
                reply_body = withhold_dm_blocks(reply_body, agent_id=agent.id, where="thread reply")  # BF-874
                if not reply_body:
                    continue

                # BF-934: BF-105's check above reads no posts (L2); the thread fetched here is the evidence. A reply that says, word for word, what the agent's newest post in
                # this thread says is not posted again. The check judges the text about to be posted, so it sits after the commands the reply carried (BF-121: a repeated
                # reply can still bring a new CHALLENGE or MOVE) and after the cleaning above, and before BF-237's budget, which a skipped repeat does not spend.
                if repeats_own_reply(thread, agent.id, reply_body):
                    logger.debug(
                        "BF-934: Suppressed repeated reply from %s to thread %s",
                        agent.agent_type, thread_id[:8],
                    )
                    continue

                # BF-237: Enforce single-post budget per pipeline invocation.
                # Check BEFORE create_post so the second [REPLY] match in
                # a multi-REPLY LLM response is suppressed, not posted.
                if post_budget is not None and post_budget.spent:
                    logger.warning(
                        "BF-237: Suppressing additional [REPLY] from %s — post budget spent",
                        agent.agent_type,
                    )
                    continue

                origin = await rt.ward_room.readable_origin(agent.id, source) if source else None
                unsourced = (
                    "AD-1443: a reply by %s to thread %s names a source it cannot read; it is posted without one"
                )
                if source and origin is None:  # AD-1443: the reply is worth more than its tag, so it is posted
                    logger.info(unsourced, agent.id, thread_id[:8])
                # AD-1458 (#2316): did the thread get newer posts since the context was read? Counted, in shadow.
                await reply_currency_at(
                    getattr(rt, "claim_currency", None), thread_id=thread_id, agent_id=agent.id,
                    sovereign_id=getattr(agent, "sovereign_id", None) or agent.id,
                )
                try:
                    await rt.ward_room.create_post(
                        thread_id=thread_id,
                        author_id=agent.id,
                        body=reply_body,
                        **({"origin_ref": origin} if origin else {}),
                        author_callsign=callsign or agent.agent_type,
                    )
                except ValueError as refused:
                    # AD-1443: create_post asks again, and the source can be gone by then. Only that refusal is
                    # answered with a post without it; any other failure is the reply's own.
                    if str(refused) != ORIGIN_REFUSED:
                        raise
                    logger.info(unsourced, agent.id, thread_id[:8])
                    await rt.ward_room.create_post(
                        thread_id=thread_id,
                        author_id=agent.id,
                        body=reply_body,
                        author_callsign=callsign or agent.agent_type,
                    )
                # BF-237: Mark budget as spent after successful post
                if post_budget is not None:
                    post_budget.spent = True
                # BF-198: Record reply so router won't double-respond
                if rt.ward_room_router:
                    rt.ward_room_router.record_agent_response(agent.id, thread_id)
                # AD-638: Track post for boot camp graduation
                if hasattr(rt, 'boot_camp') and rt.boot_camp and rt.boot_camp.is_enrolled(agent.id):
                    try:
                        _ch_type = ""
                        if channel_id:
                            try:
                                _ch_obj = await rt.ward_room.get_channel(channel_id)
                                _ch_type = getattr(_ch_obj, 'channel_type', '')
                            except Exception:
                                pass
                        await rt.boot_camp.on_agent_post(agent.id, _ch_type)
                    except Exception:
                        logger.debug("AD-638: Boot camp post tracking failed", exc_info=True)
                # BF-171: Record reply timestamp for channel cooldown
                if channel_id:
                    self._reply_cooldowns[f"{agent.id}:{channel_id}"] = time.monotonic()
                actions.append({
                    "type": "reply",
                    "thread_id": thread_id,
                    "length": len(reply_body),
                })
                actions.extend(reply_cmd_actions)
                # AD-1079: a sustained multi-crew Ward Room exchange is a
                # candidate for a dedicated room — hint a Commander+ participant
                # (default-OFF). Reuses the thread fetched above.
                self._maybe_suggest_escalation(agent, thread)
                logger.debug(
                    "AD-437: %s replied to thread %s (%d chars)",
                    agent.agent_type, thread_id, len(reply_body),
                )
            except Exception:
                logger.debug(
                    "AD-437: Reply to thread %s failed for %s",
                    thread_id, agent.agent_type, exc_info=True,
                )

        # Strip all [REPLY]...[/REPLY] blocks from text
        cleaned = pattern.sub('', text).strip()
        return cleaned, actions

    async def _extract_commands_from_reply(
        self, agent: Any, reply_body: str, callsign: str,
    ) -> tuple[str, list[dict]]:
        """BF-121: Extract CHALLENGE/MOVE structured commands from reply body.

        When agents wrap their output in [REPLY] blocks, structured commands
        inside the reply are posted as text but never parsed — the reply
        extraction strips them from the main text before command regexes run.
        This extracts and executes commands from the reply body, returning
        the cleaned body text and any actions taken.
        """
        rt = self._runtime
        actions: list[dict] = []

        # BF-120: Strip markdown from reply body too
        reply_body = re.sub(r'[`*]{1,3}\[', '[', reply_body)
        reply_body = re.sub(r'\][`*]{1,3}', ']', reply_body)

        # --- CHALLENGE ---
        challenge_pattern = CHALLENGE_TAG_PATTERN  # BF-1073: a multi-word or apostrophe name too
        for match in re.finditer(challenge_pattern, reply_body):
            target_callsign = match.group(1)
            game_type = match.group(2)
            try:
                rec_svc = getattr(rt, 'recreation_service', None)
                if not rec_svc:
                    continue
                target_agent = None
                if hasattr(rt, 'callsign_registry'):
                    target_agent = rt.callsign_registry.resolve(target_callsign)
                if not target_agent:
                    logger.debug("BF-121: Target callsign %s not found in reply", target_callsign)
                    continue
                # Create Recreation channel thread
                rec_ch = None
                if rt.ward_room:
                    channels = await rt.ward_room.list_channels()
                    rec_ch = next((c for c in channels if c.name == "Recreation"), None)
                thread_id = ""
                if rec_ch and rt.ward_room:
                    thread = await rt.ward_room.create_thread(
                        channel_id=rec_ch.id,
                        author_id=agent.id,
                        title=f"[Challenge] {callsign} challenges {target_callsign} to {game_type}!",
                        body=f"{callsign} has challenged {target_callsign} to a game of {game_type}! Reply to accept.",
                        author_callsign=callsign,
                    )
                    thread_id = thread.id if thread else ""
                game_info = await rec_svc.create_game(
                    game_type=game_type,
                    challenger=callsign,
                    opponent=target_callsign,
                    thread_id=thread_id,
                )
                actions.append({
                    "action": "challenge",
                    "target": target_callsign,
                    "game_type": game_type,
                    "game_id": game_info["game_id"],
                })
                logger.info("BF-121: %s challenged %s to %s via reply (game %s)",
                            callsign, target_callsign, game_type, game_info["game_id"])

                # Register game engagement in working memory
                try:
                    wm = getattr(agent, 'working_memory', None)
                    if wm:
                        from probos.cognitive.agent_working_memory import ActiveEngagement
                        wm.add_engagement(ActiveEngagement(
                            engagement_type="game",
                            engagement_id=game_info["game_id"],
                            summary=f"Playing {game_type} against {target_callsign}",
                            state={
                                "game_type": game_type,
                                "opponent": target_callsign,
                            },
                        ))
                except Exception:
                    logger.debug("BF-121: Working memory game engagement failed", exc_info=True)
            except Exception as e:
                logger.warning("BF-121: CHALLENGE in reply failed for %s: %s", callsign, e)
        reply_body = re.sub(challenge_pattern, '', reply_body).strip()

        # --- MOVE ---
        move_pattern = r'\[MOVE\s+(\S+)\]'
        for match in re.finditer(move_pattern, reply_body):
            position = match.group(1)
            try:
                rec_svc = getattr(rt, 'recreation_service', None)
                if rec_svc:
                    player_game = rec_svc.get_game_by_player(callsign)
                    if player_game and player_game.get("state", {}).get("current_player") == callsign:
                        game_info = await rec_svc.make_move(
                            game_id=player_game["game_id"],
                            player=callsign,
                            move=position,
                        )
                        actions.append({
                            "action": "move",
                            "position": position,
                            "game_id": player_game["game_id"],
                        })
                        logger.info("BF-121: %s played move %s via reply (game %s)",
                                    callsign, position, player_game["game_id"])
            except Exception as e:
                logger.warning("BF-121: MOVE in reply failed for %s: %s", callsign, e)
        reply_body = re.sub(move_pattern, '', reply_body).strip()

        return reply_body, actions

    async def extract_and_execute_notebooks(
        self, agent: Any, text: str,
    ) -> tuple[str, list[dict]]:
        """AD-911: Extract ``[NOTEBOOK slug]...[/NOTEBOOK]`` blocks from an
        agent reply, persist each to the records store (with the AD-550
        read-before-write dedup gate), and strip the markers from the text.

        Mirrors :meth:`extract_and_execute_dms` so the DM one-shot pipeline
        (``reply_pipeline.step_4i_notebook_parse``) can persist a
        Captain-requested note that the proactive path already handles via
        :meth:`extract_and_execute_actions`. This is a lean writer for
        explicit, low-frequency Captain requests; the proactive path keeps
        its fuller AD-552/553/554/555 anti-flooding telemetry stack (which
        targets autonomous repetitive writes, not explicit requests).

        Tier-2 honest-degrade: a missing records store leaves the text
        untouched; a per-block write failure drops that block and continues.
        Markers are stripped from the Captain-visible reply regardless of
        write outcome so a raw block never leaks.
        """
        actions: list[dict] = []
        if not text or "[NOTEBOOK" not in text:
            return text, actions
        records_store = getattr(self._runtime, "_records_store", None)
        if records_store is None:
            return text, actions

        for topic_slug, class_token, notebook_content in (
            _NOTEBOOK_PATTERN.findall(text)
        ):
            notebook_content = notebook_content.strip()
            if not notebook_content:
                continue
            try:
                callsign = getattr(agent, "callsign", "") or agent.agent_type
                notebook_classification = _resolve_notebook_classification(
                    class_token, callsign=callsign, topic_slug=topic_slug,
                )
                department = ""
                if getattr(self._runtime, "ontology", None):
                    dept = self._runtime.ontology.get_agent_department(
                        agent.agent_type,
                    )
                    if dept:
                        department = (
                            dept.department_id
                            if hasattr(dept, "department_id")
                            else str(dept)
                        )

                # AD-550: read-before-write dedup gate (best-effort).
                dedup_enabled = True
                dedup_threshold = 0.8
                dedup_staleness = 72.0
                dedup_max_scan = 20
                rc = getattr(
                    getattr(self._runtime, "config", None), "records", None,
                )
                if rc is not None:
                    dedup_enabled = getattr(rc, "notebook_dedup_enabled", True)
                    dedup_threshold = getattr(
                        rc, "notebook_similarity_threshold", 0.8,
                    )
                    dedup_staleness = getattr(
                        rc, "notebook_staleness_hours", 72.0,
                    )
                    dedup_max_scan = getattr(
                        rc, "notebook_max_scan_entries", 20,
                    )

                if dedup_enabled:
                    try:
                        dedup_result = await records_store.check_notebook_similarity(
                            callsign=callsign,
                            topic_slug=topic_slug,
                            new_content=notebook_content,
                            similarity_threshold=dedup_threshold,
                            staleness_hours=dedup_staleness,
                            max_scan_entries=dedup_max_scan,
                        )
                    except Exception:
                        logger.debug(
                            "AD-911: dedup check failed for %s/%s; writing "
                            "anyway", callsign, topic_slug, exc_info=True,
                        )
                        dedup_result = {"action": "write"}
                    if dedup_result.get("action") == "suppress":
                        logger.info(
                            "AD-911: notebook write suppressed for %s/%s (%s)",
                            callsign, topic_slug,
                            dedup_result.get("reason", ""),
                        )
                        actions.append({
                            "type": "notebook_suppressed",
                            "topic": topic_slug,
                            "callsign": callsign,
                        })
                        continue

                await records_store.write_notebook(
                    callsign=callsign,
                    topic_slug=topic_slug,
                    content=notebook_content,
                    department=department,
                    tags=[topic_slug],
                    classification=notebook_classification,  # AD-1157
                )
                actions.append({
                    "type": "notebook_write",
                    "topic": topic_slug,
                    "callsign": callsign,
                })
                logger.info(
                    "AD-911: notebook entry written: %s/%s",
                    callsign, topic_slug,
                )
            except Exception:
                logger.warning(
                    "AD-911: notebook write failed for topic=%s agent=%s",
                    topic_slug, getattr(agent, "agent_id", "?"),
                    exc_info=True,
                )

        cleaned = _NOTEBOOK_PATTERN.sub("", text).strip()
        return cleaned, actions

    async def _extract_and_execute_group_chats(
        self, agent: Any, text: str,
    ) -> tuple[str, list[dict]]:
        """AD-924: Extract [GROUP_CHAT ...] blocks and open ad-hoc group chats.

        Dispatches to the already-wired AgentGroupChatService (AD-918). The
        service owns the per-agent cooldown + sliding-window cap, so the
        create-storm guard applies here unchanged. Rank-gating (Commander+) is
        applied by the caller, mirroring the DM gate. The matched tag is
        stripped from the returned text regardless of outcome.
        """
        rt = self._runtime
        svc = getattr(rt, "agent_group_chat", None)
        actions: list[dict] = []
        if svc is None:
            return text, actions
        for m in _GROUP_CHAT_PATTERN.finditer(text):
            title = (m.group(1) or "").strip()
            raw_parts = m.group(2) or ""
            body = (m.group(3) or "").strip()
            parts = [p.lstrip("@").strip() for p in re.split(r"[,\s]+", raw_parts) if p.strip()]
            try:
                result = svc.create_group_chat(
                    creator_id=agent.id,
                    title=title,
                    participants=parts,
                    first_message=body or None,
                )
            except Exception:
                logger.warning(
                    "AD-924: group chat create raised for %s",
                    getattr(agent, "id", "?"), exc_info=True,
                )
                continue
            if result.ok and result.thread is not None:
                actions.append({
                    "type": "group_chat",
                    "thread_id": result.thread.id,
                    "title": title,
                    "participants": result.participants_added,
                })
                logger.info(
                    "AD-924: %s opened group chat %s (%d participants)",
                    getattr(agent, "callsign", None) or agent.agent_type,
                    result.thread.id, len(result.participants_added),
                )
                # AD-970: agent-initiated kickoff. When the agent opened the room
                # WITH a first message, fan that opening out to the other
                # participants so they can respond — the agent-initiated analogue
                # of a Captain turn (the opening is role="agent", so the AD-914
                # role=="captain" fan-out never fires). Bounded by the SAME AD-935
                # backstops (cap / convergence / [NO_RESPONSE] / max_agent_rounds).
                # Gated OFF by default (agent_initiated_kickoff_enabled). Tier-2:
                # any failure logs and leaves the room as a quiet AD-918 create.
                if body:
                    await self._kickoff_group_chat(result.thread.id, agent.id, body)
            else:
                actions.append({"type": "group_chat_suppressed", "reason": result.error})
                self._record_group_chat_coaching(
                    getattr(agent, "id", ""), result.error, title,
                )
                logger.debug(
                    "AD-924: group chat suppressed for %s: %s",
                    getattr(agent, "id", "?"), result.error,
                )
        text = _GROUP_CHAT_PATTERN.sub("", text)
        return text, actions

    def _record_group_chat_coaching(self, agent_id: str, reason: str, title: str) -> None:
        """AD-1077: stash a one-shot self-note so a SUPPRESSED [GROUP_CHAT] is fed
        back to the agent on its next proactive cycle instead of vanishing
        silently. The agent can then correct the input (a real callsign, a
        different cadence) rather than the action producing nothing and the
        behavior extinguishing."""
        if not agent_id:
            return
        title = (title or "the room").strip() or "the room"
        notes = {
            "no_participant_resolved": (
                "SYSTEM NOTE: Your last attempt to open a group chat "
                f'("{title}") was not created because no named crewmate resolved '
                "to a real peer. Name participants by their exact callsign in the "
                'tag header, e.g. [GROUP_CHAT title="..." @Reed, @Forge]. The '
                "title names the work; the @-list names the crew."
            ),
            "rate_limited": (
                "SYSTEM NOTE: You have opened several group chats recently, so the "
                "next was rate-limited. Continue the work in an existing room "
                "rather than opening another."
            ),
            "empty_title": (
                "SYSTEM NOTE: Your last [GROUP_CHAT] had no title and was not "
                "created. Give the room a short title describing the work."
            ),
        }
        note = notes.get(reason)
        if note:
            self._gc_coaching[agent_id] = note

    def _inject_pending_coaching(self, agent_id: str, context: dict) -> None:
        """AD-1077: deliver a pending group-chat coaching note (if any) into the
        situational ``system_note`` slot for this cycle, one-shot. Never clobbers
        a cold-start note already set this cycle."""
        if not agent_id or context.get("system_note"):
            return
        note = self._gc_coaching.pop(agent_id, None)
        if note:
            context["system_note"] = note

    async def _inject_standing_interest_notices(self, agent_id: str, context: dict) -> tuple:
        """AD-1228: append this agent's fired standing-interest notices to ``system_note``.

        Returns the notices taken, so ``_settle_standing_interest_notices`` can
        retire them once the think reaches the model or put them back when it
        does not. ``()`` when there is no service, no agent id, or no notice.
        """
        service = self._standing_interests
        if service is None or not agent_id:
            return ()
        taken, text = await service.take_notices(agent_id)
        if not taken:
            return ()
        existing = context.get("system_note")
        context["system_note"] = f"{existing}\n\n{text}" if existing else text
        return taken

    async def _settle_standing_interest_notices(self, agent_id: str, taken: tuple, result: Any) -> bool:
        """AD-1228: settle the notices a think carried; False tells the caller's ``finally`` to restore them.

        A reply consumes them. A bare ``[NO_RESPONSE]`` -- a deliberate silence or an AD-672
        shed, which look the same -- counts toward the service's silent cap (A-6). Any
        other outcome returns them.
        """
        if not taken:
            return True
        delivered = result is not None and result.success is True
        reply = result.result.strip() if delivered and isinstance(result.result, str) else ""
        silent = reply == "[NO_RESPONSE]"
        delivered = bool(reply) and not silent
        try:
            await self._standing_interests.settle(agent_id, taken, delivered=delivered, silent=silent)
        except Exception:
            logger.warning(
                "AD-1228: settling %d standing interest notice(s) for %s failed; the think's own "
                "outcome stands and the notices go back to the queue",
                len(taken), agent_id, exc_info=True,
            )
            return False
        return True

    def _record_escalation_suggestion(self, agent_id: str, title: str) -> None:
        """AD-1079: queue a one-shot Ward-Room->room escalation hint. Never
        overwrites a pending suppression coaching note (AD-1077 is higher
        priority — the agent just failed to open a room)."""
        if not agent_id or agent_id in self._gc_coaching:
            return
        title = (title or "this thread").strip() or "this thread"
        self._gc_coaching[agent_id] = (
            f'SYSTEM NOTE: The Ward Room discussion "{title}" has several crew '
            "coordinating closely. If this has become focused work that needs a "
            "dedicated space, consider opening a group chat: "
            '[GROUP_CHAT title="..." @Callsign, @Callsign].'
        )

    def _maybe_suggest_escalation(self, agent: Any, thread: Any) -> None:
        """AD-1079: hint a Commander+ participant to convene a room when a Ward
        Room thread has become a sustained multi-crew exchange (the 'social
        spark' the original agent-created rooms had). Default-OFF; one-shot;
        delivered next cycle via the AD-1077 note slot; only to an agent who can
        actually convene (>= group_chat_min_rank)."""
        rt = self._runtime
        cfg = getattr(getattr(rt, "config", None), "group_chat", None)
        if not getattr(cfg, "escalation_suggestion_enabled", False):
            return
        if not isinstance(thread, dict):
            return
        try:
            rank = Rank.from_trust(rt.trust_network.get_score(agent.id))
            comms = getattr(rt.config, "communications", None)
            gc_min_rank_str = getattr(comms, "group_chat_min_rank", "commander")
            gc_min_rank = (
                Rank[gc_min_rank_str.upper()]
                if gc_min_rank_str.upper() in Rank.__members__
                else Rank.COMMANDER
            )
            order = [Rank.ENSIGN, Rank.LIEUTENANT, Rank.COMMANDER, Rank.SENIOR]
            if order.index(rank) < order.index(gc_min_rank):
                return
            post_count = int(thread.get("total_post_count", 0) or 0)
            authors = _distinct_post_authors(thread.get("posts", []))
            title = str((thread.get("thread", {}) or {}).get("title", "") or "this thread")
        except Exception:
            logger.debug("AD-1079: escalation evaluation failed", exc_info=True)
            return
        min_crew = int(getattr(cfg, "escalation_min_crew", 3))
        min_posts = int(getattr(cfg, "escalation_min_posts", 6))
        if should_suggest_escalation(
            len(authors), post_count, min_crew=min_crew, min_posts=min_posts,
        ):
            self._record_escalation_suggestion(agent.id, title)

    async def _kickoff_group_chat(
        self, thread_id: str, opener_id: str, opening_body: str,
    ) -> None:
        """AD-970: fan an agent's opening message out to the other participants of
        a freshly-created group chat, so an agent-initiated room starts a real
        conversation instead of sitting silent until the Captain posts.

        Reuses ``group_chat_fanout`` (roster + history + bounded cascade +
        persistence + episodes) with ``opener_id`` so the opener is excluded from
        round 0 (it just spoke). Gated on
        ``config.group_chat.agent_initiated_kickoff_enabled`` (ships OFF). Tier-2
        honest-degrade: a missing flag/store/opening-message or any fan-out
        failure leaves the room as a quiet AD-918 create (never raises into the
        proactive turn)."""
        rt = self._runtime
        cfg = getattr(getattr(rt, "config", None), "group_chat", None)
        if not getattr(cfg, "agent_initiated_kickoff_enabled", False):
            return
        try:
            store = getattr(rt, "chat_thread_store", None)
            if store is None:
                return
            # The opening message was just persisted by create_group_chat;
            # list_messages is ASC so the oldest (limit-tail) is the opening.
            msgs = store.list_messages(thread_id, limit=1000)
            opening = msgs[-1] if msgs else None
            if opening is None:
                return
            from probos.routers.thread_fanout import group_chat_fanout
            await group_chat_fanout(
                rt, thread_id,
                captain_body=opening_body, captain_msg=opening,
                opener_id=opener_id,
            )
        except Exception:
            logger.warning(
                "AD-970: kickoff fan-out failed for thread=%s opener=%s; room "
                "stays a quiet create", thread_id, opener_id, exc_info=True,
            )

    def _resolve_agent_task_room(self, agent_id: str):
        """AD-927: resolve the task room this agent should write an artifact into.

        A proactive turn carries no inherent thread. The faithful, minimal
        binding (builds on AD-925) is participation-based: the most-recently
        active non-archived thread that (a) has a ``task_id`` and (b) lists
        this agent as a participant. ``list_threads`` is already ordered
        ``last_active_at DESC``, so the first match is the right room.

        Returns the ``ChatThread`` or ``None`` (no resolvable task room ->
        the caller honest-degrades). AD-927a is the forward marker for a
        richer binding off the agent's current in-flight work item, which is
        not cleanly available in the proactive context today.
        """
        store = getattr(self._runtime, "chat_thread_store", None)
        if store is None:
            return None
        try:
            threads = store.list_threads(include_archived=False, limit=50)
        except Exception:
            logger.warning(
                "AD-927: list_threads failed resolving task room for %s",
                agent_id, exc_info=True,
            )
            return None
        for t in threads:
            if t.task_id is not None and agent_id in t.participants:
                return t
        return None

    async def _extract_and_execute_artifacts(
        self, agent: Any, text: str,
    ) -> tuple[str, list[dict]]:
        """AD-927: Extract [ARTIFACT name="..."]body[/ARTIFACT] blocks and write
        each as a versioned artifact into the agent's task room (AD-925).

        Mirrors the AD-924 group-chat extractor: rank-gated by the caller,
        returns (cleaned_text, actions), strips the tag regardless of outcome.
        The body is text/markdown written to the content-addressable
        AttachmentStore (origin="agent_artifact", AD-797) then registered in
        ArtifactStore keyed to the room's thread_id, so it surfaces in the
        existing ArtifactDrawer. Honest-degrade (suppressed, no crash) when
        there is no resolvable task room, the body is empty/oversized, the
        per-turn cap is hit, or a store is unavailable.
        """
        import hashlib

        rt = self._runtime
        artifact_store = getattr(rt, "artifact_store", None)
        attachment_store = getattr(rt, "attachment_store", None)
        actions: list[dict] = []
        if artifact_store is None or attachment_store is None:
            return text, actions  # misconfigured runtime — leave text untouched (mirror GROUP_CHAT svc-None)

        # Anti-flood config (Tier-2 defaults if config absent).
        max_per_turn = 3
        max_bytes = 262144
        comms = getattr(getattr(rt, "config", None), "communications", None)
        if comms is not None:
            max_per_turn = getattr(comms, "artifact_max_per_turn", 3)
            max_bytes = getattr(comms, "artifact_max_bytes", 262144)

        room = self._resolve_agent_task_room(agent.id)
        produced = 0
        for m in _ARTIFACT_PATTERN.finditer(text):
            name = (m.group(1) or "").strip()
            body = (m.group(2) or "").strip()
            if not name or not body:
                actions.append({"type": "artifact_suppressed", "reason": "empty"})
                continue
            if room is None:
                actions.append({"type": "artifact_suppressed", "reason": "no_task_room"})
                continue
            blob = body.encode("utf-8")
            if len(blob) > max_bytes:
                actions.append({"type": "artifact_suppressed", "reason": "too_large", "name": name})
                continue
            if produced >= max_per_turn:
                actions.append({"type": "artifact_suppressed", "reason": "rate_limited", "name": name})
                continue
            content_hash = hashlib.sha256(blob).hexdigest()
            try:
                await attachment_store.write(
                    content_hash, blob, "text/markdown", origin="agent_artifact",
                )
                artifact = artifact_store.add_version(
                    thread_id=room.id,
                    name=name,
                    content_hash=content_hash,
                    mime="text/markdown",
                    size_bytes=len(blob),
                    created_by=agent.id,
                )
            except Exception:
                logger.warning(
                    "AD-927: artifact write failed for %s (name=%r)",
                    getattr(agent, "id", "?"), name, exc_info=True,
                )
                actions.append({"type": "artifact_suppressed", "reason": "write_failed", "name": name})
                continue
            produced += 1
            actions.append({
                "type": "artifact",
                "thread_id": room.id,
                "name": name,
                "version": artifact.version,
                "artifact_id": artifact.id,
            })
            logger.info(
                "AD-927: %s wrote artifact %r v%d into task room %s",
                getattr(agent, "callsign", None) or agent.agent_type,
                name, artifact.version, room.id,
            )

        text = _ARTIFACT_PATTERN.sub("", text)
        return text, actions

    async def _extract_and_execute_statuses(
        self, agent: Any, text: str,
    ) -> tuple[str, list[dict]]:
        """AD-928: Extract [STATUS]...[/STATUS] (and [STATUS final]...) blocks and
        post each as a status message into the agent's task room (AD-925).

        Mirrors the AD-927 artifact extractor: rank-gated by the caller, returns
        (cleaned_text, actions), strips the tag regardless of outcome. Each block
        is posted to the room thread via ChatThreadStore.append_message with
        metadata.kind="status" (and metadata.status_final=True for the final
        result), so the room transcript can render it as activity. Honest-degrade
        (suppressed, no crash) when there is no resolvable task room, the body is
        empty/oversized, the per-turn cap is hit, the store is unavailable, or the
        post fails. v1 is MESSAGE-ONLY: the work item is NOT transitioned (AD-928a).
        """
        rt = self._runtime
        store = getattr(rt, "chat_thread_store", None)
        actions: list[dict] = []
        if store is None:
            return text, actions  # misconfigured runtime — leave text untouched (mirror GROUP_CHAT svc-None)

        # Anti-flood config (Tier-2 defaults if config absent).
        max_per_turn = 3
        max_bytes = 4096
        comms = getattr(getattr(rt, "config", None), "communications", None)
        if comms is not None:
            max_per_turn = getattr(comms, "status_max_per_turn", 3)
            max_bytes = getattr(comms, "status_max_bytes", 4096)

        room = self._resolve_agent_task_room(agent.id)
        produced = 0
        for m in _STATUS_PATTERN.finditer(text):
            is_final = bool(m.group(1))
            body = (m.group(2) or "").strip()
            if not body:
                actions.append({"type": "status_suppressed", "reason": "empty"})
                continue
            if room is None:
                actions.append({"type": "status_suppressed", "reason": "no_task_room"})
                continue
            if len(body.encode("utf-8")) > max_bytes:
                actions.append({"type": "status_suppressed", "reason": "too_large", "final": is_final})
                continue
            if produced >= max_per_turn:
                actions.append({"type": "status_suppressed", "reason": "rate_limited", "final": is_final})
                continue
            metadata: dict = {"kind": "status"}
            if is_final:
                metadata["status_final"] = True
            try:
                msg = store.append_message(
                    room.id,
                    author_id=agent.id,
                    role="agent",
                    body=body,
                    metadata=metadata,
                )
            except Exception:
                logger.warning(
                    "AD-928: status post failed for %s (final=%s)",
                    getattr(agent, "id", "?"), is_final, exc_info=True,
                )
                actions.append({"type": "status_suppressed", "reason": "post_failed", "final": is_final})
                continue
            if msg is None:
                actions.append({"type": "status_suppressed", "reason": "post_failed", "final": is_final})
                continue
            produced += 1
            actions.append({
                "type": "status",
                "thread_id": room.id,
                "final": is_final,
                "message_id": msg.id,
            })
            logger.info(
                "AD-928: %s posted %sstatus into task room %s",
                getattr(agent, "callsign", None) or agent.agent_type,
                "FINAL " if is_final else "", room.id,
            )

        text = _STATUS_PATTERN.sub("", text)
        return text, actions

    async def extract_and_execute_dms(
        self, agent: Any, text: str,
    ) -> tuple[str, list[dict]]:
        """AD-453: Extract [DM @callsign]...[/DM] blocks and send as DMs."""
        rt = self._runtime
        actions: list[dict] = []
        sender_label = getattr(agent, 'callsign', '') or agent.agent_type

        # AD-612 / BF-874: the two tiers are the module patterns, which read a multi-word callsign.
        pattern = _DM_CLOSED_PATTERN
        unclosed_pattern = _DM_UNCLOSED_PATTERN

        # Collect all DM matches (closed first, then unclosed from remaining text)
        all_dm_matches: list[tuple[str, str]] = []  # (callsign, body)
        for match in pattern.finditer(text):
            all_dm_matches.append((match.group(1), match.group(2).strip()))
        remaining_after_closed = pattern.sub('', text)
        for match in unclosed_pattern.finditer(remaining_after_closed):
            all_dm_matches.append((match.group(1), match.group(2).strip()))

        for target_callsign, dm_body in all_dm_matches:
            target_callsign = target_callsign.strip()  # BF-874: "[DM @Troi ]" and "[DM @ Troi]"
            if not dm_body:
                continue

            # BF-163: Per-agent per-target DM send cooldown (60s).
            # Prevents DM flood loops where Agent A DMs Agent B, B responds,
            # A gets notified, A DMs again — overwhelming the LLM proxy.
            dm_pair_key = f"{agent.id}:{target_callsign.lower()}"
            now = time.monotonic()
            last_dm_send = self._dm_send_cooldowns.get(dm_pair_key, 0.0)
            # BF-909: a never-recorded pair (last_dm_send == 0.0) must pass: monotonic() is small on a machine that booted recently.
            if last_dm_send > 0 and now - last_dm_send < 60.0:
                logger.debug(
                    "BF-163: %s DM to a callsign of %s characters throttled (%.0fs remaining)",
                    getattr(agent, 'callsign', agent.agent_type),
                    len(target_callsign),  # BF-874: never the tag text (BF-163)
                    60.0 - (now - last_dm_send),
                )
                continue
            self._dm_send_cooldowns[dm_pair_key] = now

            # AD-614: Self-similarity gate — suppress near-duplicate DMs.
            from probos.cognitive.similarity import jaccard_similarity
            last_body = self._last_dm_body.get(dm_pair_key, "")
            if last_body:
                sim = jaccard_similarity(
                    set(dm_body.lower().split()),
                    set(last_body.lower().split()),
                )
                if sim >= 0.6:
                    logger.debug(
                        "AD-614: %s DM to a callsign of %s characters suppressed (similarity %.2f)",
                        getattr(agent, 'callsign', agent.agent_type),
                        len(target_callsign),  # BF-874: never the tag text (AD-614)
                        sim,
                    )
                    continue
            self._last_dm_body[dm_pair_key] = dm_body

            # AD-485: Special case — DM to Captain
            if target_callsign.lower() == "captain":
                try:
                    sender_callsign = ""
                    if hasattr(rt, 'callsign_registry'):
                        sender_callsign = rt.callsign_registry.get_callsign(agent.agent_type)

                    captain_channel_name = f"dm-captain-{agent.id[:8]}"
                    dm_channel = None
                    channels = await rt.ward_room.list_channels()
                    for ch in channels:
                        if ch.name == captain_channel_name and ch.channel_type == "dm":
                            dm_channel = ch
                            break
                    if not dm_channel:
                        dm_channel = await rt.ward_room.create_channel(
                            name=captain_channel_name,
                            description=f"DM: {sender_callsign or agent.agent_type} → Captain",
                            channel_type="dm",
                            created_by=agent.id,
                        )

                    await rt.ward_room.create_thread(
                        channel_id=dm_channel.id,
                        author_id=agent.id,
                        title=f"[DM to Captain from @{sender_callsign or agent.agent_type}]",
                        body=dm_body,
                        author_callsign=sender_callsign or agent.agent_type,
                    )

                    actions.append({"type": "dm", "target_callsign": "captain", "target_agent_id": "captain"})
                    logger.info("AD-485: %s sent DM to Captain", sender_callsign or agent.agent_type)
                except Exception as e:
                    logger.warning("AD-485: DM to Captain failed: %s", e)
                continue

            # Resolve callsign to agent_type
            target_agent_type = None
            if hasattr(rt, 'callsign_registry'):
                resolved = rt.callsign_registry.resolve(target_callsign)
                if resolved:
                    target_agent_type = resolved.get("agent_type")
            if not target_agent_type:
                logger.warning("BF-874: %s's DM was not sent: no crew member has the %d-character callsign it names; its text is not posted", sender_label, len(target_callsign))
                continue

            # Don't DM yourself
            if target_agent_type == agent.agent_type or target_agent_type == agent.id:
                continue

            # Resolve target's full agent ID
            target_full_id = None
            for a in rt.registry.all():
                if a.agent_type == target_agent_type:
                    target_full_id = a.id
                    break
            if not target_full_id:
                logger.warning("BF-874: %s's DM was not sent: no %s is aboard; its text is not posted", sender_label, target_agent_type)
                continue

            try:
                sender_callsign = ""
                if hasattr(rt, 'callsign_registry'):
                    sender_callsign = rt.callsign_registry.get_callsign(agent.agent_type)

                dm_channel = await rt.ward_room.get_or_create_dm_channel(
                    agent.id, target_full_id,
                    callsign_a=sender_callsign or agent.agent_type,
                    callsign_b=target_callsign,
                )

                await rt.ward_room.create_thread(
                    channel_id=dm_channel.id,
                    author_id=agent.id,
                    title=f"[DM to @{target_callsign}]",
                    body=dm_body,
                    author_callsign=sender_callsign or agent.agent_type,
                )

                actions.append({
                    "type": "dm",
                    "target_callsign": target_callsign,
                    "target_agent_id": target_full_id,
                })
                logger.info("AD-453: %s sent DM to @%s", sender_callsign or agent.agent_type, target_callsign)

                # AD-1270 (#1324): a crew DM counts toward AD-638 graduation. Bookkeeping only:
                # a failure is logged and the DM stands (the boot-camp timeout bounds the miss).
                _boot_camp = getattr(rt, "boot_camp", None)
                if _boot_camp is not None:
                    try:
                        await _boot_camp.on_agent_dm(agent.id)
                    except Exception:
                        logger.debug("AD-1270: boot-camp DM tracking failed for %s", sender_label, exc_info=True)

                # Record Hebbian social connection
                if hasattr(rt, 'hebbian_router') and rt.hebbian_router:
                    from probos.mesh.routing import REL_SOCIAL
                    rt.hebbian_router.record_interaction(
                        source=agent.id, target=target_full_id,
                        success=True, rel_type=REL_SOCIAL,
                    )
                    rt.emit_event(EventType.HEBBIAN_UPDATE, {
                        "source": agent.id, "target": target_full_id,
                        "weight": format_trust(rt.hebbian_router.get_weight(agent.id, target_full_id)),
                        "rel_type": "social",
                    })
            except Exception as e:
                logger.warning("AD-453: DM to @%s failed: %s", target_callsign, e)

        # AD-612: Strip all matched DM blocks from public text
        cleaned = pattern.sub('', text).strip()
        cleaned = unclosed_pattern.sub('', cleaned).strip()
        return cleaned, actions

    # ------------------------------------------------------------------
    # AD-514: Public API
    # ------------------------------------------------------------------

    def set_knowledge_store(self, store) -> None:
        """Inject knowledge store for cooldown persistence."""
        self._knowledge_store = store

    def get_cooldowns(self) -> dict:
        """Return a copy of per-agent cooldown data for persistence."""
        return dict(self._agent_cooldowns)

    @property
    def llm_failure_count(self) -> int:
        """BF-069: Number of consecutive proactive loop failures."""
        return self._llm_failure_count

    async def _update_llm_status(self, failure: bool) -> None:
        """AD-576: Update LLM status state machine and emit events on transitions.

        State transitions (BF-228: hysteresis — require 3+ failures before degraded):
            operational -> degraded (failure_count >= 3, matches _UNREACHABLE_THRESHOLD)
            degraded -> offline (failure_count >= 6, sustained degradation)
            any non-operational -> operational (failure_count reaches 0 via decay)
        """
        old_status = self._llm_status

        if failure:
            if self._llm_failure_count >= 6:
                new_status = "offline"
            elif self._llm_failure_count >= 3:
                new_status = "degraded"
            else:
                new_status = old_status  # BF-228: stay in current state below threshold
            if self._llm_offline_since == 0.0 and new_status != "operational":
                self._llm_offline_since = time.monotonic()
        else:
            new_status = "operational" if self._llm_failure_count == 0 else old_status
            # Don't reset _llm_offline_since yet — bridge alert needs it for downtime calc

        if old_status == new_status:
            return

        self._llm_status = new_status

        # Emit typed event on transition
        if self._on_event:
            from probos.events import LlmHealthChangedEvent
            downtime = (time.monotonic() - self._llm_offline_since) if self._llm_offline_since else 0.0
            # BF-240: Get max consecutive_successes across tiers from the LLM client
            cs = 0
            if hasattr(self, "_llm_client") and self._llm_client:
                try:
                    health = self._llm_client.get_health_status()
                    cs = max(
                        t.get("consecutive_successes", 0)
                        for t in health.get("tiers", {}).values()
                    ) if health.get("tiers") else 0
                except Exception:
                    pass  # Log-and-degrade: event still emits with cs=0
            try:
                event = LlmHealthChangedEvent(
                    old_status=old_status,
                    new_status=new_status,
                    consecutive_failures=self._llm_failure_count,
                    consecutive_successes=cs,  # BF-240
                    downtime_seconds=downtime if new_status == "operational" else 0.0,
                )
                self._on_event(event.to_dict())
            except Exception:
                logger.debug("AD-576: LLM health event emission failed", exc_info=True)

        # Emit Bridge Alerts on transition
        await self._emit_llm_status_bridge_alert(old_status, new_status)

        # Now safe to reset offline_since after alert delivery
        if not failure:
            self._llm_offline_since = 0.0

    async def _emit_llm_status_bridge_alert(self, old_status: str, new_status: str) -> None:
        """AD-576: Emit Bridge Alert on LLM status transitions."""
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        from probos.bridge_alerts import AlertSeverity, BridgeAlert

        downtime_str = ""
        if new_status == "operational" and self._llm_offline_since:
            elapsed = time.monotonic() - self._llm_offline_since
            minutes = int(elapsed // 60)
            seconds = int(elapsed % 60)
            downtime_str = f" ({minutes}m {seconds}s total downtime)" if minutes else f" ({seconds}s total downtime)"

        alert_map = {
            "offline": BridgeAlert(
                id=f"llm_status_{int(time.time())}",
                severity=AlertSeverity.ALERT,
                source="proactive_loop",
                alert_type="llm_offline",
                title="Communications Array Offline",
                detail=(
                    "The LLM backend is unreachable. All crew cognitive functions are"
                    " suspended. Proactive cycles will continue but produce no output"
                    " until the array is restored. This is an infrastructure issue —"
                    " not a crew performance concern."
                ),
                department=None,
                dedup_key="llm_offline",
            ),
            "degraded": BridgeAlert(
                id=f"llm_status_{int(time.time())}",
                severity=AlertSeverity.ADVISORY,
                source="proactive_loop",
                alert_type="llm_degraded",
                title="Communications Array Degraded",
                detail=(
                    "The LLM backend is experiencing intermittent connectivity."
                    f" {self._llm_failure_count} consecutive failures."
                    " Crew cognition may be temporarily impaired."
                    " This is an infrastructure issue — not a crew performance concern."
                ),
                department=None,
                dedup_key="llm_degraded",
            ),
            "operational": BridgeAlert(
                id=f"llm_status_{int(time.time())}",
                severity=AlertSeverity.INFO,
                source="proactive_loop",
                alert_type="llm_restored",
                title="Communications Array Restored",
                detail=(
                    "LLM backend connectivity has been re-established."
                    " All crew cognitive functions resuming normal operations."
                    + downtime_str
                ),
                department=None,
                dedup_key="llm_restored",
            ),
        }

        alert = alert_map.get(new_status)
        if not alert:
            return

        try:
            await rt.ward_room_router.deliver_bridge_alert(alert)
        except Exception:
            logger.debug("AD-576: LLM status bridge alert delivery failed", exc_info=True)
