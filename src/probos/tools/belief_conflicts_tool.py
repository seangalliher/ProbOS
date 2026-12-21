"""AD-1427 S2b1, S2b2 (#2075): ``belief_conflicts``, the crew tool for belief conflicts held in a working memory.

Three actions on the working memory (AD-1427 S1) of the calling agent, which is ``context["agent_id"]``, set by
``ToolRegistry.check_and_invoke`` (``tools/registry.py:495-501``). The parameters name no agent; the tool reads the
working memory of that agent alone, and no event log row.

- ``hold`` (S2b2) hands ``HeldConflicts.hold`` the agent's own claim and the other claim, each with the source ids
  the agent gives, as given: no source is judged. Both claims carry the label ``unknown``: the agent names none.
  ``topic`` and each claim must be text that encodes as UTF-8 (strict: no surrogate code point) of at most
  ``MAX_TOPIC_CHARS`` and ``MAX_VALUE_CHARS`` characters once its whitespace runs are collapsed (refused past that,
  not cut), the two claims must differ casefolded, and each source must be printable. The store decides a repeat and
  its limit (S1's module docstring: "Identity", "Unchanged", "Capacity"); at the limit the tool refuses and the store
  is unchanged. ``RetractionRule.record_hold`` writes one row for each hold call the store answers.
- ``list`` (S2b2) answers ``list_text`` of the held entries, oldest first, or of the one held entry ``conflict_id``
  names (checked for type, blankness, length and printability, as ``settle`` checks it; an id that names no held
  entry is ``NOT_HELD``). Each text and source id is shown as a JSON string, so no value reads as the answer's
  structure, and a source id is shown whole or counted as not shown, never cut. It writes no row. There is no paging:
  ids of one entry that do not fit in ``MAX_LIST_CHARS`` are counted, not listed (at S1's bounds, 16 ids of 256
  characters on each side, not all 32 fit); an agent can still cite an id it gave (#2200, F5).
- ``settle`` (S2b1) settles a held entry in favour of the agent's own claim or the other claim, citing sources.
  Whether adopting the other claim needs a counted source, how each source is judged and what is logged are the
  retraction rule's: the module docstring of ``cognitive/retraction_rule.py`` states the conditions. Each cited
  source must be printable, as a hold's sources must (BF-1100); a refusal shows each source as a JSON string.

A parameter of another action is refused, not ignored. ``hold`` and ``settle`` change that working memory, so a call
whose ``context["permission"]`` (the effective permission the registry stamps, ``registry.py:500``) is not write or
full is refused before any working memory is read, whatever the executor offered; ``list`` needs read, write or full.
The retraction rule's mode governs ``settle`` alone. ``register_belief_conflicts_tool`` registers the tool while
``belief_revision.open_conflicts_enabled`` is true.
"""

from __future__ import annotations

import json
import logging
import time
from typing import TYPE_CHECKING, Any

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.open_conflicts import (
    MAX_CONFLICT_ID_CHARS,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    MAX_TOPIC_CHARS,
    MAX_VALUE_CHARS,
    ClaimSide,
    ConflictClaim,
    ConflictState,
    HoldOutcome,
    conflict_id as conflict_id_of,
)
from probos.cognitive.retraction_rule import Judgement, RetractionRule, not_judged
from probos.tools.protocol import ToolPermission, ToolResult, ToolType, refuse_undeclared_params
from probos.types import MemorySource

if TYPE_CHECKING:
    from collections.abc import Sequence

    from probos.cognitive.open_conflicts import OpenConflict
    from probos.substrate.registry import AgentRegistry
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "belief_conflicts"
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "write", "lieutenant": "write", "commander": "write", "senior_officer": "write"}
MAX_LIST_CHARS = 6_000  # list_text: the whole answer, the line that counts the entries not shown included
_SHOWN_SOURCE_CHARS = 64  # a source as a refusal shows it
_LIST_TOPIC, _LIST_VALUE, _LIST_SETTLES_BY = 64, 120, 64  # list_text cuts each past this length; a source id is never cut
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})
_READ_GRANTS = _WRITE_GRANTS | {ToolPermission.READ.value}
_ACTION_PARAMS: dict[str, tuple[str, ...]] = {
    "hold": ("action", "topic", "own_claim", "other_claim", "own_sources", "other_sources"),
    "list": ("action", "conflict_id"),
    "settle": ("action", "conflict_id", "kept", "sources"),
}
_NO_LABEL = MemorySource.UNKNOWN.value  # a held claim's label: the agent names none

# tools/protocol.py:95-103: "<tool id>_invalid:" marks the caller's input error, "<tool id> refused: " the policy's answer.
UNKNOWN_PARAMETER = (
    f"{TOOL_ID}_invalid: this tool takes action, topic, own_claim, other_claim, own_sources, other_sources, "
    "conflict_id, kept and sources; remove any other parameter."
)
INVALID_ACTION = f"{TOOL_ID}_invalid: action must be hold, list or settle."
INVALID_TOPIC = f"{TOOL_ID}_invalid: topic must be text of 1 to {MAX_TOPIC_CHARS} characters."
INVALID_CLAIM = (
    f"{TOOL_ID}_invalid: own_claim and other_claim must each be text of 1 to {MAX_VALUE_CHARS} characters, "
    "and must differ."
)
INVALID_HOLD_SOURCES = (
    f"{TOOL_ID}_invalid: own_sources and other_sources must each be a list of at most {MAX_SOURCE_IDS} printable "
    f"strings of at most {MAX_SOURCE_ID_CHARS} characters each."
)
INVALID_ID = (
    f"{TOOL_ID}_invalid: conflict_id must be the id shown in brackets in your held belief conflicts "
    f"(1 to {MAX_CONFLICT_ID_CHARS} characters)."
)
INVALID_KEPT = f"{TOOL_ID}_invalid: kept must be own (keep your claim) or other (adopt the other claim)."
INVALID_SOURCES = (
    f"{TOOL_ID}_invalid: sources must be a list of at most {MAX_SOURCE_IDS} printable strings of at most "
    f"{MAX_SOURCE_ID_CHARS} characters each."
)
NOT_HELD = f"{TOOL_ID}_invalid: no conflict with that id is held in your working memory."
SETTLE_OFF = f"{TOOL_ID} refused: settling is not available while belief_revision.retraction_rule is off."
NO_COUNTED_SOURCE = (
    f"{TOOL_ID} refused: adopting the other claim needs at least one source that counts; the conflict stays held."
)
NO_WRITE = f"{TOOL_ID} refused: settling changes your working memory, and this call does not carry write access to this tool."
NO_HOLD_WRITE = f"{TOOL_ID} refused: holding changes your working memory, and this call does not carry write access to this tool."
NO_READ = f"{TOOL_ID} refused: listing reads your working memory, and this call does not carry read access to this tool."
STORE_FULL = (
    f"{TOOL_ID} refused: your working memory holds as many belief conflicts as it can and none of them is settled; "
    "settle one, then hold this again."
)
NO_AGENT = f"{TOOL_ID} could not run: the call named no agent, so no working memory could be read."
NO_MEMORY = f"{TOOL_ID} could not run: no working memory that can hold belief conflicts was found for you."
UNAVAILABLE = (
    f"{TOOL_ID} could not run: judging the sources failed (the error is in the vessel log); the conflict is as it was."
)
HOLD_FAILED = f"{TOOL_ID} could not run: the conflict could not be held (the error is in the vessel log); nothing changed."
LOG_NOT_WRITTEN = "The settlement row was not written to the event log; the entry keeps the sources."
HOLD_LOG_NOT_WRITTEN = "The hold row was not written to the event log; the hold stands."
REFUSAL_NOT_LOGGED = "The refusal was not written to the event log."
NONE_HELD = "No belief conflict is held in your working memory."
LIST_HEADER = (
    "Belief conflicts held in your working memory, oldest first. Texts are JSON strings; cite a source as written in "
    "its list."
)
_HELD = {
    HoldOutcome.ADDED: "Holding [{cid}]: both claims are kept in your working memory as a held belief conflict.",
    HoldOutcome.UNCHANGED: "[{cid}] is already held with these two claims; nothing changed.",
    HoldOutcome.UPDATED: "[{cid}] was already held for this topic and these sources; its two claims are now the ones given.",
    HoldOutcome.RENEWED: "[{cid}] had been settled; it is held again with the claims given.",
}


def _elapsed(started: float) -> float:
    return (time.monotonic() - started) * 1000.0


def _sources(value: object) -> tuple[str, ...] | None:
    """Distinct stripped sources in the order given, blanks left out; None past the bounds or for a non-str."""
    if type(value) is not list or len(value) > MAX_SOURCE_IDS:
        return None
    found: list[str] = []
    for item in value:
        if type(item) is not str:
            return None
        text = item.strip()
        if len(text) > MAX_SOURCE_ID_CHARS:
            return None
        if text and text not in found:
            found.append(text)
    return tuple(found)


def _printable(sources: tuple[str, ...] | None) -> tuple[str, ...] | None:
    """``sources`` when every one is printable (no line break or other control character); None otherwise."""
    if sources is None or not all(source.isprintable() for source in sources):
        return None
    return sources


def _encodes(text: str) -> bool:
    """Whether ``text`` encodes as UTF-8 (strict), as a request body to a model must: False for a surrogate code point."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _said(value: object, limit: int) -> str | None:
    """``value`` with its whitespace runs collapsed to one space, as S1 stores text; None for a non-str, an empty text,
    one longer than ``limit`` or one that does not encode as UTF-8 (``_encodes``)."""
    if type(value) is not str:
        return None
    text = " ".join(value.split())
    return text if text and len(text) <= limit and _encodes(text) else None


def _conflict_id_given(value: object) -> str | None:
    """A ``conflict_id`` parameter stripped, as ``HeldConflicts.get`` reads it; None for a non-str, a blank id, one
    longer than ``MAX_CONFLICT_ID_CHARS`` or one holding a character that is not printable (a line break, NUL, escape
    or surrogate), so ``list`` and ``settle`` refuse it before any working memory is read (BF-1100, #2200)."""
    if type(value) is not str:
        return None
    text = value.strip()
    return text if text and len(text) <= MAX_CONFLICT_ID_CHARS and text.isprintable() else None


def _caller(context: object) -> str | None:
    agent_id = context.get("agent_id") if type(context) is dict else None
    return agent_id if type(agent_id) is str and agent_id else None


def _working_memory(agent: object) -> AgentWorkingMemory | None:
    memory = getattr(agent, "working_memory", None)
    return memory if isinstance(memory, AgentWorkingMemory) else None


def _other_action_params(action: str, given: list[str]) -> str:
    return f"{TOOL_ID}_invalid: action {action} takes {', '.join(_ACTION_PARAMS[action])}; remove {', '.join(given)}."


def _shown(judgement: Judgement) -> str:
    """The refusal's line of sources. Each source is a JSON string (``_cut``: past ``_SHOWN_SOURCE_CHARS`` characters
    its first ones quoted, then ``...`` after the last quote), so a "; " or " -> " inside a source stays inside its
    quotes (BF-1100, #2200)."""
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{_cut(verdict.source_id, _SHOWN_SOURCE_CHARS)} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."


def _quoted(text: str) -> str:
    """``text`` as a JSON string with every character that is not printable escaped too, so a list line holds printable
    characters alone and each text ends at its last quote. For the text ``hold`` stores (topic and claims
    whitespace-normalized and encoding as UTF-8, sources printable), ``json.loads`` returns ``text``. Text written
    straight into S1 outside that domain (a surrogate code point, from S2a or a direct store call) is escaped as any
    character that is not printable is; S1's ``render`` shows it as ``?`` (BF-1100)."""
    return "".join(
        char if char.isprintable() else json.dumps(char)[1:-1] for char in json.dumps(text, ensure_ascii=False)
    )


def _cut(text: str, limit: int) -> str:
    """``text`` quoted whole, or past ``limit`` characters its first ``limit - 3`` quoted, then ``...`` after the last
    quote (a text's own ``...`` stays inside the quotes)."""
    return _quoted(text) if len(text) <= limit else _quoted(text[: limit - 3]) + "..."


def _sources_line(source_ids: tuple[str, ...], shown: int) -> str:
    """The first ``shown`` source ids, each whole, as a JSON list, then `` +N not shown`` when ``N`` are left out."""
    left = len(source_ids) - shown
    listed = "[" + ", ".join(_quoted(source_id) for source_id in source_ids[:shown]) + "]"
    return listed + (f" +{left} not shown" if left else "")


def _entry_block(entry: OpenConflict, own: int = 0, other: int = 0) -> str:
    settles_by = _cut(entry.settles_by, _LIST_SETTLES_BY) if entry.settles_by else "not named"
    return "\n".join((
        f"[{entry.conflict_id}] {_cut(entry.topic, _LIST_TOPIC)}: yours {_cut(entry.own.value, _LIST_VALUE)} "
        f"vs other {_cut(entry.other.value, _LIST_VALUE)}; settles by: {settles_by}",
        f"  your sources: {_sources_line(entry.own.source_ids, own)}",
        f"  other sources: {_sources_line(entry.other.source_ids, other)}",
    ))


def _more_held(count: int) -> str:
    return f"+{count} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."


def list_text(entries: Sequence[OpenConflict]) -> str:
    """The ``list`` answer, at most ``MAX_LIST_CHARS`` characters in all. ``NONE_HELD`` for no entry; otherwise
    ``LIST_HEADER``, then one block of three lines per entry in the order given: its id in brackets, then topic, both
    claims and ``settles_by`` (``not named`` when empty), each a JSON string cut past its length with ``...`` after its
    last quote; then each claim's source ids as a JSON list, `` +N not shown`` after it for the ones left out. Every
    character that is not printable is escaped, so no text breaks a line or reads as structure. Ids come before
    sources: blocks that show no source are admitted in order while they fit, keeping room for a last line that counts
    the entries not shown. The room left then shows source ids in entry order, each whole or not at all, measured as
    encoded. A source id is never cut, so one shown can be cited as it is written."""
    if not entries:
        return NONE_HELD
    bare = [len(_entry_block(entry)) for entry in entries]
    shown, size = len(entries), len(LIST_HEADER) + sum(1 + length for length in bare)
    if size > MAX_LIST_CHARS:
        room = MAX_LIST_CHARS - 1 - len(_more_held(len(entries)))  # the last line at its longest
        shown, size = 0, len(LIST_HEADER)
        while shown < len(entries) and size + 1 + bare[shown] <= room:
            shown, size = shown + 1, size + 1 + bare[shown]
        size += 1 + len(_more_held(len(entries) - shown))
    spare = MAX_LIST_CHARS - size
    lines = [LIST_HEADER]
    for entry in entries[:shown]:
        counts: list[int] = []
        for source_ids in (entry.own.source_ids, entry.other.source_ids):
            lengths = [len(_sources_line(source_ids, k)) for k in range(len(source_ids) + 1)]
            counts.append(max(k for k, length in enumerate(lengths) if length - lengths[0] <= spare))
            spare -= lengths[counts[-1]] - lengths[0]
        lines.append(_entry_block(entry, *counts))
    if shown < len(entries):
        lines.append(_more_held(len(entries) - shown))
    return "\n".join(lines)


def _source_list() -> dict[str, Any]:
    return {"type": "array", "maxItems": MAX_SOURCE_IDS, "items": {"type": "string", "maxLength": MAX_SOURCE_ID_CHARS}}


class BeliefConflictsTool:
    """AD-1427 S2b1, S2b2: hold, list and settle held belief conflicts (module docstring). Satisfies the AD-423a
    ``Tool`` protocol structurally. ``agents`` is the runtime's agent registry; ``rule`` the retraction rule built from
    config, which judges settlements and writes the settlement and hold rows."""

    def __init__(self, *, agents: AgentRegistry, rule: RetractionRule) -> None:
        self._agents = agents
        self._rule = rule

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Belief Conflicts"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        messages = (
            "a direct message or correction labelled as the Captain's counts; any other direct message"
            if self._rule.captain_counts else "a direct message, one labelled as the Captain's included"
        )
        text = (
            "Hold, list or settle belief conflicts in your own working memory. action list shows the ones you hold, "
            "each with its id in brackets and its sources (up to three also show under 'Held belief conflicts'); with conflict_id, only that one. "
            "action hold keeps two contradicting claims as a held conflict: topic; own_claim and other_claim; "
            "own_sources and other_sources, written as for settle. Holding judges no source. action settle: "
            "conflict_id: that id. kept: own keeps your claim, other adopts the other "
            f"claim. sources: at most {MAX_SOURCE_IDS}, each written episode:<id of one of your episodes>, "
            "record:<Ship's Records path> or event:<event log row id>. Who sent a correction is not a source: "
            f"{messages}, a Ward Room post, a chat message or a crew notebook entry does not count. A source that does "
            "not exist or is not yours to read does not count, and whether a source supports the claim is not judged."
        )
        if self._rule.mode == "enforce":
            return text + (
                " Adopting the other claim needs at least one source that counts, or the conflict stays held; "
                "keeping your own claim needs none."
            )
        if self._rule.mode == "shadow":
            return text + " The settlement applies, and how each source was judged is recorded with it."
        return text + " Settling is not available at present."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["action"],
            "properties": {
                "action": {"type": "string", "enum": ["hold", "list", "settle"]},
                "topic": {"type": "string", "minLength": 1, "maxLength": MAX_TOPIC_CHARS},
                "own_claim": {"type": "string", "minLength": 1, "maxLength": MAX_VALUE_CHARS},
                "other_claim": {"type": "string", "minLength": 1, "maxLength": MAX_VALUE_CHARS},
                "own_sources": _source_list(),
                "other_sources": _source_list(),
                "conflict_id": {
                    "type": "string", "minLength": 1, "maxLength": MAX_CONFLICT_ID_CHARS,
                    "description": "The id in brackets of a conflict held in your working memory.",
                },
                "kept": {"type": "string", "enum": ["own", "other"]},
                "sources": {
                    "type": "array", "maxItems": MAX_SOURCE_IDS,
                    "items": {"type": "string", "maxLength": MAX_SOURCE_ID_CHARS},
                    "description": "Each source as episode:<id>, record:<path> or event:<row id>.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string", "description": "hold and settle: one or two lines; list: the held conflicts."}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One call. Each refusal returns before the working memory changes; the input checks and the agent and
        permission checks (and, for settle, the off mode) return before any working memory is read."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return ToolResult(error=UNKNOWN_PARAMETER, duration_ms=_elapsed(started))
        raw = params if type(params) is dict else {}
        action = raw.get("action")
        if type(action) is not str or action not in _ACTION_PARAMS:
            return ToolResult(error=INVALID_ACTION, duration_ms=_elapsed(started))
        given = sorted(key for key in raw if key not in _ACTION_PARAMS[action])
        if given:
            return ToolResult(error=_other_action_params(action, given), duration_ms=_elapsed(started))
        if action == "hold":
            return await self._hold(raw, context, started)
        if action == "list":
            return await self._list(raw, context, started)
        return await self._settle(raw, context, started)

    async def _hold(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b2: hold both claims (the module docstring's ``hold``)."""
        topic = _said(raw.get("topic"), MAX_TOPIC_CHARS)
        if topic is None:
            return ToolResult(error=INVALID_TOPIC, duration_ms=_elapsed(started))
        own_value = _said(raw.get("own_claim"), MAX_VALUE_CHARS)
        other_value = _said(raw.get("other_claim"), MAX_VALUE_CHARS)
        if own_value is None or other_value is None or own_value.casefold() == other_value.casefold():
            return ToolResult(error=INVALID_CLAIM, duration_ms=_elapsed(started))
        own_sources = _printable(_sources(raw.get("own_sources", [])))
        other_sources = _printable(_sources(raw.get("other_sources", [])))
        if own_sources is None or other_sources is None:
            return ToolResult(error=INVALID_HOLD_SOURCES, duration_ms=_elapsed(started))
        agent_id = _caller(context)
        if agent_id is None:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _WRITE_GRANTS:
            return ToolResult(error=NO_HOLD_WRITE, duration_ms=_elapsed(started))
        memory = _working_memory(self._agents.get(agent_id))
        if memory is None:
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        try:
            own = ConflictClaim(own_value, _NO_LABEL, own_sources)
            other = ConflictClaim(other_value, _NO_LABEL, other_sources)
            result = memory.held_conflicts.hold(agent_id, topic, own, other)
            cid = (
                result.entry.conflict_id if result.entry is not None
                else conflict_id_of(agent_id, topic, own_sources, other_sources)
            )
        except ValueError:
            logger.warning("AD-1427: a hold by %s was not stored", agent_id[:64], exc_info=True)
            return ToolResult(error=HOLD_FAILED, duration_ms=_elapsed(started))
        logged = await self._rule.record_hold(
            agent_id=agent_id, conflict_id=cid, outcome=result.outcome.value,
            own_sources=len(own_sources), other_sources=len(other_sources),
        )
        if result.outcome is HoldOutcome.FULL:
            lines = [STORE_FULL] + ([] if logged else [REFUSAL_NOT_LOGGED])
            return ToolResult(error="\n".join(lines), duration_ms=_elapsed(started))
        lines = [_HELD[result.outcome].format(cid=cid)] + ([] if logged else [HOLD_LOG_NOT_WRITTEN])
        return ToolResult(
            output="\n".join(lines),
            duration_ms=_elapsed(started),
            metadata={"conflict_id": cid, "outcome": result.outcome.value},
        )

    async def _list(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b2: the held entries of the calling agent, or the held entry ``conflict_id`` names (``list_text``)."""
        requested = raw.get("conflict_id")
        if "conflict_id" in raw and _conflict_id_given(requested) is None:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        agent_id = _caller(context)
        if agent_id is None:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _READ_GRANTS:
            return ToolResult(error=NO_READ, duration_ms=_elapsed(started))
        memory = _working_memory(self._agents.get(agent_id))
        if memory is None:
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        if requested is None:
            held = memory.held_conflicts.held()
        else:
            entry = memory.held_conflicts.get(requested)
            if entry is None or entry.state is not ConflictState.HELD:
                return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
            held = [entry]
        return ToolResult(output=list_text(held), duration_ms=_elapsed(started), metadata={"held": len(held)})

    async def _settle(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b1: one settle call (the module docstring's ``settle``), unchanged in S2b2 but for its place."""
        requested = raw.get("conflict_id")
        if _conflict_id_given(requested) is None:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        kept = raw.get("kept")
        if type(kept) is not str or kept not in ("own", "other"):
            return ToolResult(error=INVALID_KEPT, duration_ms=_elapsed(started))
        sources = _printable(_sources(raw.get("sources", [])))  # BF-1100: printable, as a hold's sources are
        if sources is None:
            return ToolResult(error=INVALID_SOURCES, duration_ms=_elapsed(started))
        agent_id = context.get("agent_id") if type(context) is dict else None
        if type(agent_id) is not str or not agent_id:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _WRITE_GRANTS:
            return ToolResult(error=NO_WRITE, duration_ms=_elapsed(started))
        if self._rule.mode == "off":
            return ToolResult(error=SETTLE_OFF, duration_ms=_elapsed(started))
        agent = self._agents.get(agent_id)
        memory = getattr(agent, "working_memory", None)
        if not isinstance(memory, AgentWorkingMemory):
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        entry = memory.held_conflicts.get(requested)
        if entry is None or entry.state is not ConflictState.HELD:
            return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
        side = ClaimSide(kept)
        if side is ClaimSide.OTHER:
            try:
                judgement = await self._rule.judge(
                    agent_id, (agent_id, getattr(agent, "sovereign_id", None) or agent_id), sources,
                )
            except Exception:
                logger.warning("AD-1427: the sources of a settlement by %s were not judged", agent_id[:64], exc_info=True)
                return ToolResult(error=UNAVAILABLE, duration_ms=_elapsed(started))
        else:
            judgement = not_judged(sources)
        cid = entry.conflict_id
        if self._rule.mode == "enforce" and side is ClaimSide.OTHER and not judgement.counted:
            logged = await self._rule.record(
                agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="refused", judgement=judgement,
            )
            lines = [NO_COUNTED_SOURCE, _shown(judgement)] + ([] if logged else [REFUSAL_NOT_LOGGED])
            return ToolResult(error="\n".join(lines), duration_ms=_elapsed(started))
        if memory.held_conflicts.settle(cid, kept=side, source_ids=sources) is None:
            return ToolResult(error=NOT_HELD, duration_ms=_elapsed(started))
        logged = await self._rule.record(
            agent_id=agent_id, conflict_id=cid, kept=side.value, outcome="settled", judgement=judgement,
            claim=entry.other.value,  # AD-1427 S4: the support reader (retraction_rule's docstring)
        )
        claim = "your claim" if side is ClaimSide.OWN else "the other claim"
        lines = [f"Settled [{cid}] in favour of {claim}; sources recorded with it: {len(sources)}."]
        if not logged:
            lines.append(LOG_NOT_WRITTEN)
        return ToolResult(
            output="\n".join(lines),
            duration_ms=_elapsed(started),
            metadata={"conflict_id": cid, "kept": side.value, "sources": len(sources)},
        )


def register_belief_conflicts_tool(
    tool_registry: ToolRegistry | None,
    *,
    enabled: bool,
    agents: AgentRegistry | None,
    rule: RetractionRule | None,
) -> bool:
    """AD-1427 S2b1: register ``belief_conflicts``. False, registering nothing, when ``enabled`` is not True (the
    runtime passes ``belief_revision.open_conflicts_enabled``), ``tool_registry``, ``agents`` or ``rule`` is None, or
    the registry already holds ``TOOL_ID``; True otherwise. The scope is ``DEPARTMENTS`` with write for every rank in
    ``RANK_PERMISSIONS``."""
    if enabled is not True or tool_registry is None or agents is None or rule is None:
        return False
    if tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        BeliefConflictsTool(agents=agents, rule=rule),
        provider="belief_revision",
        tags=[TOOL_ID, "belief_revision"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    logger.info("AD-1427: %s registered for the six crew departments (retraction rule %s)", TOOL_ID, rule.mode)
    return True
