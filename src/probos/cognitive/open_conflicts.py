"""AD-1427 S1 (#2075): held belief conflicts, kept in an agent's working memory.

An agent that meets a claim contradicting one it holds can keep both claims, each with its
sources, until the conflict is settled. ``HeldConflicts`` is the store of one agent's
``AgentWorkingMemory``: ``hold`` stores an entry or refreshes it, ``settle`` marks one settled
and ``held`` lists the unsettled ones. This slice judges no source: it stores each claim's
source ids and its ``MemorySource`` label as given. Which correction may settle an entry is the
caller's decision (AD-1427 S2). ``AgentWorkingMemory.render_context`` shows the held entries
while the memory's ``show_held_conflicts`` attribute is true; it is false unless a caller sets it.

The conditions, stated here once:

- **Identity.** ``conflict_id`` is the first 12 hex digits of the SHA-256 of the JSON list
  ``[agent id, topic casefolded, sorted distinct source ids of both claims]``. The agent id and
  the topic have their whitespace runs collapsed to one space; a source id is stripped at its
  ends only. Swapping the ids between the two claims gives the same id.
- **Unchanged.** ``hold`` of an id that is held with the same two claim values returns
  ``HoldOutcome.UNCHANGED`` and changes nothing.
- **Capacity.** The store keeps at most ``max_entries`` entries (default ``MAX_ENTRIES``). At that
  count, ``hold`` of a new id removes the entry settled longest ago; when no entry is settled it
  stores nothing and returns ``HoldOutcome.FULL``.
- **Leaving.** ``settle`` ends a held entry. ``from_records`` keeps a held record at any age and a
  settled one while its settled age is under the threshold it is given; it skips a record it
  cannot read whole, a repeated id and any record past ``max_entries``.
- **Rendering.** ``render`` shows at most ``MAX_RENDERED`` held entries, oldest ``opened_at``
  first, each line cut to ``MAX_LINE_CHARS`` characters, then one "+N more held" line. A character
  that does not encode as UTF-8 (a surrogate code point, which S2a can store from a records name
  written outside ProbOS) is shown as ``?``, so the text always encodes for a request body (BF-1100).
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from probos.substrate.vessel_clock import active_age

if TYPE_CHECKING:
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)

MAX_ENTRIES = 20
MAX_RENDERED = 3
MAX_LINE_CHARS = 240
MAX_TOPIC_CHARS = 200
MAX_VALUE_CHARS = 300
MAX_SETTLES_BY_CHARS = 200
MAX_LABEL_CHARS = 32
MAX_AGENT_ID_CHARS = 256
MAX_SOURCE_IDS = 16
MAX_SOURCE_ID_CHARS = 256
MAX_DIVERGENCE_KEY_CHARS = 512
MAX_CONFLICT_ID_CHARS = 64
_MAX_RAW_SOURCE_IDS = 64  # items accepted from one iterable; reading one more refuses it: a generator need not end
_RENDER_TOPIC = 32
_RENDER_VALUE = 32
_RENDER_LABEL = 12
_RENDER_SETTLES_BY = 32
HEADER = "Held belief conflicts (both claims kept until one is settled):"


class ConflictState(StrEnum):
    HELD = "held"
    SETTLED = "settled"


class ClaimSide(StrEnum):
    OWN = "own"
    OTHER = "other"


class HoldOutcome(StrEnum):
    ADDED = "added"
    UNCHANGED = "unchanged"
    UPDATED = "updated"
    RENEWED = "renewed"  # the id was settled; a new held entry replaces it
    FULL = "full"


def _text(value: object, name: str, *, limit: int, required: bool) -> str:
    """Whitespace runs collapsed to one space, cut to ``limit``. ValueError for a non-str or a required empty."""
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a str, not {type(value).__name__}")
    text = " ".join(value.split())
    if required and not text:
        raise ValueError(f"{name} is empty")
    return text[:limit]


def _agent(value: object) -> str:
    text = _text(value, "agent_id", limit=MAX_AGENT_ID_CHARS + 1, required=True)
    if len(text) > MAX_AGENT_ID_CHARS:
        raise ValueError(f"agent_id is longer than {MAX_AGENT_ID_CHARS} characters")
    return text


def _label(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError(f"source_label must be a str, not {type(value).__name__}")
    text = " ".join(value.split()).lower()
    if len(text) > MAX_LABEL_CHARS:
        raise ValueError(f"source_label is longer than {MAX_LABEL_CHARS} characters")
    return text or "unknown"


def _source_ids(value: object, name: str) -> tuple[str, ...]:
    """Distinct stripped ids in first-seen order; an empty id is left out. ValueError past the bounds."""
    if isinstance(value, str) or not isinstance(value, Iterable):
        raise ValueError(f"{name} must be an iterable of str, not {type(value).__name__}")
    ids: list[str] = []
    for index, item in enumerate(value):
        if index >= _MAX_RAW_SOURCE_IDS:
            raise ValueError(f"{name} holds more than {_MAX_RAW_SOURCE_IDS} items")
        if not isinstance(item, str):
            raise ValueError(f"{name} holds a {type(item).__name__}, not a str")
        text = item.strip()
        if len(text) > MAX_SOURCE_ID_CHARS:
            raise ValueError(f"a source id in {name} is longer than {MAX_SOURCE_ID_CHARS} characters")
        if text and text not in ids:
            ids.append(text)
    if len(ids) > MAX_SOURCE_IDS:
        raise ValueError(f"{name} holds more than {MAX_SOURCE_IDS} distinct ids")
    return tuple(ids)


def _optional_key(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"divergence_key must be a str, not {type(value).__name__}")
    text = value.strip()
    if len(text) > MAX_DIVERGENCE_KEY_CHARS:
        raise ValueError(f"divergence_key is longer than {MAX_DIVERGENCE_KEY_CHARS} characters")
    return text or None


def _timestamp(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("a timestamp must be a finite number")
    return float(value)


def conflict_id(
    agent_id: str, topic: str, own_source_ids: Iterable[str], other_source_ids: Iterable[str],
) -> str:
    """The id the module docstring's "Identity" states. ValueError for an empty agent id or topic."""
    agent = _agent(agent_id)
    topic_text = _text(topic, "topic", limit=MAX_TOPIC_CHARS, required=True)
    ids = sorted(set(_source_ids(own_source_ids, "own_source_ids")) | set(_source_ids(other_source_ids, "other_source_ids")))
    payload = json.dumps([agent, topic_text.casefold(), ids], separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


@dataclass(frozen=True)
class ConflictClaim:
    """One side of a conflict: its value, its ``MemorySource`` label as given (empty reads "unknown"), its source ids."""

    value: str
    source_label: str = "unknown"
    source_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "value", _text(self.value, "value", limit=MAX_VALUE_CHARS, required=True))
        object.__setattr__(self, "source_label", _label(self.source_label))
        object.__setattr__(self, "source_ids", _source_ids(self.source_ids, "source_ids"))

    def to_record(self) -> dict[str, Any]:
        return {"value": self.value, "source_label": self.source_label, "source_ids": list(self.source_ids)}

    @classmethod
    def from_record(cls, raw: object) -> ConflictClaim:
        """A claim from its stored form. KeyError for a missing field; ValueError for a non-mapping, a
        ``source_ids`` that is not a list, or a value the constructor refuses."""
        if not isinstance(raw, dict):
            raise ValueError("a claim record must be a mapping")
        if not isinstance(raw["source_ids"], list):
            raise ValueError("a claim record's source_ids must be a list")
        return cls(raw["value"], raw["source_label"], raw["source_ids"])


@dataclass(frozen=True)
class OpenConflict:
    """One conflict entry: ``HELD`` until ``HeldConflicts.settle`` sets the settlement fields."""

    conflict_id: str
    topic: str
    own: ConflictClaim
    other: ConflictClaim
    settles_by: str
    opened_at: float
    divergence_key: str | None = None
    state: ConflictState = ConflictState.HELD
    settled_at: float | None = None
    kept: ClaimSide | None = None
    settled_source_ids: tuple[str, ...] = ()

    def to_record(self) -> dict[str, Any]:
        return {
            "conflict_id": self.conflict_id,
            "topic": self.topic,
            "own": self.own.to_record(),
            "other": self.other.to_record(),
            "settles_by": self.settles_by,
            "opened_at": self.opened_at,
            "divergence_key": self.divergence_key,
            "state": self.state.value,
            "settled_at": self.settled_at,
            "kept": None if self.kept is None else self.kept.value,
            "settled_source_ids": list(self.settled_source_ids),
        }


@dataclass(frozen=True)
class HoldResult:
    """What ``hold`` did, and the entry as stored (None for ``FULL``)."""

    outcome: HoldOutcome
    entry: OpenConflict | None


def _entry_from_record(raw: object) -> OpenConflict | None:
    """A stored record as an entry, or None when a field is missing or fails a check below."""
    if not isinstance(raw, dict):
        return None
    try:
        cid = raw["conflict_id"]
        if not isinstance(cid, str) or not cid.strip() or len(cid) > MAX_CONFLICT_ID_CHARS:
            return None
        if not cid.strip().isprintable():  # BF-1113 (#2200): a line break or a surrogate; list_text writes the id as is
            return None
        state = ConflictState(raw["state"])
        settled_at = None if raw["settled_at"] is None else _timestamp(raw["settled_at"])
        kept = None if raw["kept"] is None else ClaimSide(raw["kept"])
        settled_ids = raw["settled_source_ids"]
        if not isinstance(settled_ids, list):
            return None
        if state is ConflictState.HELD and (settled_at is not None or kept is not None or settled_ids):
            return None
        if state is ConflictState.SETTLED and (settled_at is None or kept is None):
            return None
        return OpenConflict(
            conflict_id=cid.strip(),
            topic=_text(raw["topic"], "topic", limit=MAX_TOPIC_CHARS, required=True),
            own=ConflictClaim.from_record(raw["own"]),
            other=ConflictClaim.from_record(raw["other"]),
            settles_by=_text(raw["settles_by"], "settles_by", limit=MAX_SETTLES_BY_CHARS, required=False),
            opened_at=_timestamp(raw["opened_at"]),
            divergence_key=_optional_key(raw["divergence_key"]),
            state=state,
            settled_at=settled_at,
            kept=kept,
            settled_source_ids=_source_ids(settled_ids, "settled_source_ids"),
        )
    except (KeyError, TypeError, ValueError, OverflowError):  # OverflowError: an int timestamp too large for a float
        return None


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _render_line(entry: OpenConflict, age_seconds: float, format_age: Callable[[float], str]) -> str:
    own, other = entry.own, entry.other
    line = (
        f"  - [{entry.conflict_id}] {_cut(entry.topic, _RENDER_TOPIC)}: "
        f'yours "{_cut(own.value, _RENDER_VALUE)}" ({_cut(own.source_label, _RENDER_LABEL)}, {len(own.source_ids)} src)'
        f' vs "{_cut(other.value, _RENDER_VALUE)}" ({_cut(other.source_label, _RENDER_LABEL)}, {len(other.source_ids)} src);'
        f" settles by: {_cut(entry.settles_by or 'not named', _RENDER_SETTLES_BY)} (held {format_age(age_seconds)})"
    )
    # BF-1100 (#2200): a character that does not encode (a surrogate) reads "?"; the identity on any other line.
    return line[:MAX_LINE_CHARS].encode("utf-8", "replace").decode("utf-8")


class HeldConflicts:
    """The conflict entries of one agent's working memory; the module docstring states the conditions."""

    def __init__(self, *, max_entries: int = MAX_ENTRIES) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries < 1:
            raise ValueError("max_entries must be an int of at least 1")
        self._max_entries = max_entries
        self._entries: dict[str, OpenConflict] = {}

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, conflict_id: str) -> OpenConflict | None:
        """The entry with this id, held or settled; None when there is none or the id is not a str."""
        if not isinstance(conflict_id, str):
            return None
        return self._entries.get(conflict_id.strip())

    def held(self) -> list[OpenConflict]:
        """The held entries, oldest ``opened_at`` first, as a new list."""
        return sorted(
            (entry for entry in self._entries.values() if entry.state is ConflictState.HELD),
            key=lambda entry: entry.opened_at,
        )

    def hold(
        self,
        agent_id: str,
        topic: str,
        own: ConflictClaim,
        other: ConflictClaim,
        *,
        settles_by: str = "",
        divergence_key: str | None = None,
    ) -> HoldResult:
        """Hold both claims: the module docstring's "Identity", "Unchanged" and "Capacity".

        ``UPDATED`` replaces the two claims of a held id and keeps its ``opened_at``; an empty
        ``settles_by`` or ``divergence_key`` keeps the stored one. ValueError for a bad input,
        and nothing is stored then.
        """
        if not isinstance(own, ConflictClaim) or not isinstance(other, ConflictClaim):
            raise ValueError("own and other must be ConflictClaim instances")
        cid = conflict_id(agent_id, topic, own.source_ids, other.source_ids)
        topic_text = _text(topic, "topic", limit=MAX_TOPIC_CHARS, required=True)
        settles = _text(settles_by, "settles_by", limit=MAX_SETTLES_BY_CHARS, required=False)
        key = _optional_key(divergence_key)
        existing = self._entries.get(cid)
        if existing is not None and existing.state is ConflictState.HELD:
            if existing.own.value == own.value and existing.other.value == other.value:
                return HoldResult(HoldOutcome.UNCHANGED, existing)
            updated = replace(
                existing, own=own, other=other,
                settles_by=settles or existing.settles_by, divergence_key=key or existing.divergence_key,
            )
            self._entries[cid] = updated
            return HoldResult(HoldOutcome.UPDATED, updated)
        entry = OpenConflict(
            conflict_id=cid, topic=topic_text, own=own, other=other,
            settles_by=settles, opened_at=time.time(), divergence_key=key,
        )
        if existing is not None:
            del self._entries[cid]
            self._entries[cid] = entry
            return HoldResult(HoldOutcome.RENEWED, entry)
        if len(self._entries) >= self._max_entries:
            settled = [item for item in self._entries.values() if item.state is ConflictState.SETTLED]
            if not settled:
                logger.info("AD-1427: %d held conflicts is the store's limit; %s was not added", len(self._entries), cid)
                return HoldResult(HoldOutcome.FULL, None)
            del self._entries[min(settled, key=lambda item: item.settled_at or 0.0).conflict_id]
        self._entries[cid] = entry
        return HoldResult(HoldOutcome.ADDED, entry)

    def settle(
        self, conflict_id: str, *, kept: ClaimSide | str, source_ids: Iterable[str] = (),
    ) -> OpenConflict | None:
        """Mark a held entry settled in favour of ``kept`` with the sources given; this judges none of them.

        Returns the settled entry, or None when no held entry has this id. ValueError for a
        ``kept`` other than ``own`` or ``other``, or for bad ``source_ids``; nothing changes then.
        """
        try:
            side = ClaimSide(kept)
        except (TypeError, ValueError):
            raise ValueError("kept must be 'own' or 'other'") from None
        ids = _source_ids(source_ids, "source_ids")
        entry = self.get(conflict_id)
        if entry is None or entry.state is not ConflictState.HELD:
            return None
        settled = replace(
            entry, state=ConflictState.SETTLED, settled_at=time.time(), kept=side, settled_source_ids=ids,
        )
        self._entries[entry.conflict_id] = settled
        return settled

    def render(self, *, clock: VesselClock | None, now: float, format_age: Callable[[float], str]) -> str:
        """The held entries for the prompt (the module docstring's "Rendering"); "" when none is held.

        An entry's age is vessel-active time with ``clock`` (BF-1018), wall time without one.
        """
        held = self.held()
        if not held:
            return ""
        lines = [HEADER]
        lines.extend(
            _render_line(entry, max(0.0, active_age(clock, entry.opened_at, now)), format_age)
            for entry in held[:MAX_RENDERED]
        )
        if len(held) > MAX_RENDERED:
            lines.append(f"  + {len(held) - MAX_RENDERED} more held")
        return "\n".join(lines)

    def to_records(self) -> list[dict[str, Any]]:
        """Every entry, held and settled, in store order, as JSON-ready mappings."""
        return [entry.to_record() for entry in self._entries.values()]

    @classmethod
    def from_records(
        cls,
        records: object,
        *,
        settled_max_age_seconds: float,
        age: Callable[[float], float],
        max_entries: int = MAX_ENTRIES,
    ) -> HeldConflicts:
        """A store from ``to_records`` output: the module docstring's "Leaving".

        ``age`` gives a timestamp's age; the AD-573 restore passes its own, which is vessel-active
        time when it has a clock (BF-1018). One warning gives the counts of skipped records. A
        ``records`` that is not a list restores nothing, with a warning.
        """
        store = cls(max_entries=max_entries)
        if not isinstance(records, list):
            logger.warning("AD-1427: stored held conflicts are a %s, not a list; none restored", type(records).__name__)
            return store
        unreadable = repeated = over = 0
        for raw in records:
            entry = _entry_from_record(raw)
            if entry is None:
                unreadable += 1
                continue
            if entry.state is ConflictState.SETTLED and entry.settled_at is not None and age(entry.settled_at) >= settled_max_age_seconds:
                continue
            if entry.conflict_id in store._entries:
                repeated += 1
                continue
            if len(store._entries) >= max_entries:
                over += 1
                continue
            store._entries[entry.conflict_id] = entry
        if unreadable or repeated or over:
            logger.warning(
                "AD-1427: restore skipped %d unreadable, %d repeated and %d over-limit held-conflict records",
                unreadable, repeated, over,
            )
        return store
