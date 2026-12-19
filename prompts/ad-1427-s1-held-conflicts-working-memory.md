# AD-1427 S1 (#2075): an agent's working memory can hold a belief conflict, both claims with their sources, until it is settled

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (Revision 2: review round 1)

**Status:** drafted; **oracle executed** (section 18): every block applied once, 64 new cases green, the focused command 605 passed, 42 of 42 mutants killed (M1 to M31 at Revision 0; M12, M19, M22, M31 rerun and M32 to M42 new at Revision 2). What the oracle could not run is listed in section 18, "Not run here". Built from this contract; Revision 1 (section 18, end) refreshed the prose for the moved base, with no change to any code, test or tracker block. Revision 2 (section 18, end) repairs the five findings of review round 1 in Sections 1 and 3 and the counts in Section 4. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2075`. **Dependencies:** none. BF-1043 slice 2 (#2072) is merged at the built base; S1 neither imports nor needs it. **Base:** base at drafting: `59093b6a7c6f1b1650fbcc3e12258cf6bde9d8a9`; built on origin/main `88e0deaaaf6ee1176e75f6edea07212108cd82c3`, whose changes to the files S1 touches are none: `agent_working_memory.py` is identical at both (the same blob, `2a9b1113`), and the two new files do not exist at either. **Size:** new module 433 lines, `agent_working_memory.py` +30, new test file 536 lines (17 functions, 64 cases). Above the 600-line guide: section 3, "Size".

---

## 0. What the design consult decided (comment 7832751423), cited and not re-decided

- Four slices, each off by default. S1 is the working-memory entry, its methods, its rendering, its persistence and its exemption from the stale prune. S2 adds the crew tool, the runtime opener from an AD-554 divergence, the retraction rule (shadow or enforce) and the settlement log. S3 adds the alert hold in `check_divergence`. S4 adds settlement by record or reader and a crash-safe freeze.
- A conflict id is a hash of the agent, the topic and the sorted source ids of both claims. "Unchanged" means the same id and the same claim values. A conflict the runtime opens also carries the AD-554 divergence key (S2).
- S1 stores source ids and the `MemorySource` label of each claim and judges nothing.
- Acceptance line 1 of #2075 is this slice's: "an agent shown a contradicting figure with a source can hold both and is shown the entry next cycle (a test)". The test opens the entry through the methods, because S2 adds the openers.

**Refinements this contract makes, each with its evidence (the Architect's, inside the envelope):**

- **R1. No config field in S1. The flag `belief_revision.open_conflicts_enabled` arrives in S2, with the first code that creates an entry.** S1 gives the working memory a switch, `show_held_conflicts`, false by default. S2 adds the config field and sets the switch. Evidence:
  - Nothing in S1 creates an entry in a running vessel (section 16, A1). A config field in S1 would gate nothing: arming it would change no path, which is the inert-field shape BF-926 removed (`config_models/cognition.py:291-305`: "Inert: no production code reads this field").
  - `check_config_profiles.py:233` requires an `evidence_to_promote` for every default-false boolean. In S1 there is nothing to promote.
  - Without the field, S1 leaves four preflight inputs unchanged: the config reference, the facade baseline, the facade count test (`test_ad1270e1_config_facade.py:1601`, 1917) and the profiles manifest.
  - Nothing is weakened. The switch keeps S1 off by default, and the comment's "each slice behind a flag that is off by default" holds.
- **R2. A new module, `cognitive/open_conflicts.py`, not more methods on `AgentWorkingMemory`.** That class is already frozen past both SRP review triggers (`architecture-baseline.yaml:356-360`: `srp-size`, triggers `lines`, `methods`; `check_architecture_principles.py:187-188`). The working memory gains one property, one constructor keyword and three hooks: render, freeze and restore.
- **R3. Names.** The entry's states are `held` and `settled`. The working-memory key is `held_conflicts`. "Open" is used in code identifiers only (the class `OpenConflict` and the module name). The PR and tracker text name neither the state "open" nor the flag (rule b).
- **R4. How an entry leaves in S1.** `settle` ends a held entry. A settled entry leaves at the capacity rule or at the restore's stale prune. A held entry has no expiry. In S1, no production code calls `settle` (A1).

## 1. Interface (named first): what S2 and S3 call, so their contracts need no change to S1

| Caller (later slice) | Call | Returns | Errors |
|---|---|---|---|
| S2 tool, S2 runtime opener | `wm.held_conflicts.hold(agent_id, topic, own: ConflictClaim, other: ConflictClaim, *, settles_by="", divergence_key=None)` | `HoldResult(outcome: HoldOutcome, entry: OpenConflict \| None)`; outcome `added`, `unchanged`, `updated`, `renewed` or `full` (entry None) | `ValueError` for a bad input; nothing is stored |
| S2 claim construction | `ConflictClaim(value, source_label="unknown", source_ids=())` | a frozen claim, normalised | `ValueError` |
| S2 retraction rule (after it judges the sources) | `wm.held_conflicts.settle(conflict_id, *, kept: ClaimSide \| "own" \| "other", source_ids=())` | the settled `OpenConflict`, or None when no held entry has the id | `ValueError` for `kept` or `source_ids` |
| S2 settlement log | `wm.held_conflicts.get(conflict_id)`, `wm.held_conflicts.held()` | `OpenConflict \| None`; `list[OpenConflict]` (held, oldest first) | none |
| A caller that needs an id without storing | `conflict_id(agent_id, topic, own_source_ids, other_source_ids)` | 12 hex digits | `ValueError` |
| S3 alert hold (replaced by S3's contract, `prompts/ad-1427-s3-alert-hold-for-held-conflicts.md`) | none of S1's names: S3 reads S2a's per-scan report, `HeldReport.alert_hold_key` (from `divergence_key`, `unchanged`, `refused` and `past_limit`), which S2a builds from `hold`'s outcomes; S3 reads no entry field (S2a decision B) | | |
| S2 wiring of the flag | `AgentWorkingMemory(show_held_conflicts=...)` or `wm.show_held_conflicts = ...` | | |

S2 has to set the switch in two places, and should prove both with a test of the real path. These are guidance for S2's contract, not S1 decisions:

- A new agent's memory is built at `cognitive_agent.py:1571` with no config. `AgentOnboardingService.wire_agent` (`agent_onboarding.py:183`) runs for every spawned agent, including respawns, and is a candidate place.
- The stasis restore at `finalize.py:6826-6840` replaces each restored crew agent's memory, and `from_dict` builds it with the default (false).

## 2. Problem

An agent has no structure in which to keep "I believe A (source a); B (source b) contradicts it; not settled; this would settle it". #2075 documents what that cost on 2026-11-28: five crew retracted correct figures when an unsourced correction appeared in the Captain's name. `AgentWorkingMemory` (`cognitive/agent_working_memory.py:289`) renders actions, reasoning, conversations, observations, conclusions, state and events (`:760-855`), and none of them is a pair of claims. Its freeze (`to_dict`, `:928`) and restore (`from_dict`, `:1001`) drop every entry older than the stale threshold (`:1022-1033`; 24 h, `config_models/cognition.py:299`), so an entry that must last until settled would be lost at the first long stasis.

## 3. Solution (the decision; its conditions are stated here and in the module docstring only)

- **The store.** `cognitive/open_conflicts.py` holds the frozen dataclasses `ConflictClaim` and `OpenConflict`, the StrEnums `ConflictState`, `ClaimSide` and `HoldOutcome`, `HoldResult`, `conflict_id()`, and `HeldConflicts`, the store of one agent's working memory.
- **Its conditions** (identity, unchanged, capacity, leaving, rendering) are stated once, in the module docstring of `open_conflicts.py`. Trackers and PR text point to it.
- **Bounds** (the module constants): 20 stored entries; 3 rendered; a rendered line cut at 240 characters; topic 200 characters stored; a value 300; settles-by 200; a label 32; agent id 256; 16 distinct source ids per claim, each up to 256 characters; at most 64 items accepted from one iterable (reading a 65th refuses it, so up to 65 reads); a divergence key 512; a stored id 64. The agent id, the topic, a value, settles-by and a label have their whitespace runs collapsed; a source id and a divergence key are stripped at their ends only.
- **Rendering.** While `show_held_conflicts` is true, `render_context` adds one section at priority 1, after the active engagements: the header, up to 3 held entries (oldest first) and a "+N more held" line. Measured (P2): worst-case inputs give 195 tokens at 3 entries and 199 at 100. Typical inputs give 146 and 150. Each line's age is vessel-active time when the memory has the clock (BF-1018, `active_age`, `vessel_clock.py:335-345`).
- **Persistence.** `to_dict` adds the key `held_conflicts` when the store has an entry, whatever the switch is. With none, the dict is the base's, byte for byte (C2, C3). `from_dict` restores through `HeldConflicts.from_records` with its own age function (`agent_working_memory.py:1019-1020`). A held record is kept at any age; a settled one ages out at the stale threshold in vessel-active time.
- **Stored data.** No migration is needed: a blob written before this change has no key and restores as before (C2). The restore skips a record and counts it in one warning when (C6): a field `to_record` writes is missing from the record or from either claim; a claim's `source_ids` or the record's `settled_source_ids` is not a list; the state is unknown; a held record has a settled time, a kept side or a settled source id; a settled record lacks its settled time or kept side; a timestamp is not a finite number (an int too large for a float included); the id is not a str, is blank or is over 64 characters; or a field fails its constructor's check. Stored entries that are not a list restore nothing, with a warning (C7). A field the reader can normalise (a long topic, value or settles-by is cut; a label is lowered) is normalised, not skipped, and a key `to_record` does not write is ignored.
- **An older build** reading a blob that holds the key ignores it, because its `from_dict` reads only the keys it knows (`:1035-1085`). The held entries are then lost at that boot. This is accepted, not mitigated: rolling back loses the entries.
- **Switch off (the default).** Stored entries are kept and frozen. They are not rendered. With the switch off, `render_context`, `render_buffers`, `to_dict` (while no entry is held), `from_dict` (for an old blob) and the prune give the base's output (C2, C3; P1 measured the base).
- **Not salience or metabolism entries.** `iter_salience_entries` (`:376-395`) and `get_buffers` (`:623-631`) do not include held entries, so AD-668 and AD-670 neither score nor forget them (C4).
- **Size.** 999 lines in all. 536 of them are the test file, a third of which is base literals and planted records. The contract gives every line as full text or SEARCH/REPLACE, so the build is one milestone. Where to cut if it must be smaller: move the restore-validation cases (C6, C7; about 80 lines) to S4, which owns the crash-safe freeze. Not recommended: S1 is the first writer of the key, and a reader that trusts it is the persisted-data risk of rule j.

**Rejected:**
- A config field in S1 (R1).
- Methods on `AgentWorkingMemory` itself (R2).
- Evicting a held entry at capacity: a held conflict would vanish without being settled (the memory no-delete decision). `FULL` refuses instead.
- Expiring held entries after N days: S4's settlement paths own aging decisions.
- A migration of stored blobs: the key is optional.
- Validating the label against `MemorySource`: the label stays a free string, so the store is independent of the enum and of S1's batch-mates. At the built base the enum has `UNKNOWN = "unknown"` (`types.py:524`, added by BF-1043 slice 2); S1 deliberately does not use it or `normalize_episode_source`, and its own empty-label text `"unknown"` is a literal in `open_conflicts.py`.
- A whole-section token check at render time: the per-field caps and the line cut bound the section, as measured.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the held belief conflicts in working memory`. Path: `prompts/ad-1427-s1-held-conflicts-working-memory.md`.
2. **Apply** section 6, Sections 1 to 3, then run section 7.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `An agent's working memory can hold a belief conflict until it is settled, shown while its switch is on`. Paths (3): `src/probos/cognitive/open_conflicts.py` (new), `src/probos/cognitive/agent_working_memory.py`, `tests/test_ad1427_s1_held_conflicts.py` (new).
   - **Trackers.** Text: `Trackers: held belief conflicts in working memory`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after Section 4, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case, as a word. New source and test text avoids the three substrings; the oracle's grep of both new files found none (section 18). The test file uses no `pytest.fixture` decorator and no `LogCaptureFixture` annotation (`caplog: Any`).

## 5. Application: may and may not

- **May:** apply the blocks of section 6; run the focused command, the preflight, the mutation reruns of section 7 if a file differs, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `config_models/`, `config.py`, `docs/development/config-*.{md,yaml}`, `ui/`, `startup/`, `shutdown.py`, `cognitive_agent.py`, `types.py`, `bridge_alerts.py`, `working_memory_store.py`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not run the broad gate except as section 9 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once;
  - a focused test red outside the new file;
  - a red preflight check;
  - `test_every_wall_age_line_under_src_probos_has_a_census_row_and_every_row_a_line` red (it would mean a new line matches the stasis census patterns, `test_ad1375_s1a_conclusions_and_census.py:28-32`);
  - a new file other than its fenced block;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the store (`src/probos/cognitive/open_conflicts.py`, new file, full text, 433 lines)

```python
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
  first, each line cut to ``MAX_LINE_CHARS`` characters, then one "+N more held" line.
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
    return line[:MAX_LINE_CHARS]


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
```

### Section 2: the working memory (`src/probos/cognitive/agent_working_memory.py`, 7 blocks)

**2a** (import; `:26-27`). SEARCH:

```python
from probos.cognitive.salience_filter import BackgroundStream, SalienceFilter
from probos.substrate.vessel_clock import active_age
```

REPLACE:

```python
from probos.cognitive.open_conflicts import HeldConflicts
from probos.cognitive.salience_filter import BackgroundStream, SalienceFilter
from probos.substrate.vessel_clock import active_age
```

**2b** (constructor; `:317-320`). SEARCH:

```python
        clock: VesselClock | None = None,
    ) -> None:
        self._token_budget = token_budget
        self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time
```

REPLACE:

```python
        clock: VesselClock | None = None,
        show_held_conflicts: bool = False,
    ) -> None:
        self._token_budget = token_budget
        self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time
        # AD-1427 S1 (#2075): held belief conflicts; render_context shows them while show_held_conflicts is true
        self._held_conflicts = HeldConflicts()
        self.show_held_conflicts = show_held_conflicts
```

**2c** (the property; after `buffer_names`, `:371-374`). SEARCH:

```python
    @property
    def buffer_names(self) -> list[str]:
        """AD-667: List available buffer names."""
        return list(self._named_buffers.keys())
```

REPLACE:

```python
    @property
    def buffer_names(self) -> list[str]:
        """AD-667: List available buffer names."""
        return list(self._named_buffers.keys())

    @property
    def held_conflicts(self) -> HeldConflicts:
        """AD-1427 S1 (#2075): this agent's held belief conflicts; open_conflicts.py states the conditions."""
        return self._held_conflicts
```

**2d** (render; `:776-778`; the comment keeps the base's em dash). SEARCH:

```python
        # Priority 1 (highest): Active engagements — always include
        for eng in self._active_engagements.values():
            sections.append((1, eng.render()))
```

REPLACE:

```python
        # Priority 1 (highest): Active engagements — always include
        for eng in self._active_engagements.values():
            sections.append((1, eng.render()))

        # AD-1427 S1 (#2075): held belief conflicts, while show_held_conflicts is true (false by default)
        if self.show_held_conflicts:
            conflict_text = self._held_conflicts.render(
                clock=self._clock, now=time.time(), format_age=self._format_age,
            )
            if conflict_text:
                sections.append((1, conflict_text))
```

**2e** (freeze, head; `:928-930`). SEARCH:

```python
    def to_dict(self) -> dict[str, Any]:
        """Serialize working memory state for persistence."""
        return {
```

REPLACE:

```python
    def to_dict(self) -> dict[str, Any]:
        """Serialize working memory state for persistence.

        AD-1427 S1 (#2075): the key ``held_conflicts`` is added when the store has an entry, held
        or settled, whatever ``show_held_conflicts`` is; with none the dict has the base's keys.
        """
        state: dict[str, Any] = {
```

**2f** (freeze, tail; `:996-1000`). SEARCH:

```python
                for name, buffer in self._named_buffers.items()
            },
        }

    @classmethod
```

REPLACE:

```python
                for name, buffer in self._named_buffers.items()
            },
        }
        if len(self._held_conflicts):
            state["held_conflicts"] = self._held_conflicts.to_records()
        return state

    @classmethod
```

**2g** (restore; `:1087-1088`). SEARCH:

```python
        # Add stasis awareness marker
        wm._recent_events.append(WorkingMemoryEntry(
```

REPLACE:

```python
        # AD-1427 S1 (#2075): a held conflict is kept at any age; a settled one ages out like an entry
        wm._held_conflicts = HeldConflicts.from_records(
            data.get("held_conflicts", []),
            settled_max_age_seconds=stale_threshold_seconds,
            age=_age,
        )

        # Add stasis awareness marker
        wm._recent_events.append(WorkingMemoryEntry(
```

### Section 3: the tests (`tests/test_ad1427_s1_held_conflicts.py`, new file, full text, 536 lines)

The literals `BASE_RENDER`, `BASE_DICT_JSON`, `BASE_KEYS`, `BASE_FRESH_JSON` and the id `38657ca4a176` were measured at the base by probe P1 (section 18). They pin rule k.

```python
"""AD-1427 S1 (#2075): held belief conflicts in an agent's working memory.

An agent shown a contradicting claim with a source holds both and sees the entry in its next
render. A held entry is restored at any age and a settled one ages out in vessel-active time.
With ``show_held_conflicts`` false (the default), the restore, render and freeze of an old blob
equal the base's output (59093b6a), pinned below as literals measured there.
"""

from __future__ import annotations

import copy
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import open_conflicts as oc
from probos.cognitive.agent_working_memory import CHARS_PER_TOKEN, AgentWorkingMemory
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.open_conflicts import (
    ClaimSide,
    ConflictClaim,
    ConflictState,
    HeldConflicts,
    HoldOutcome,
    conflict_id,
)
from probos.cognitive.working_memory_store import WorkingMemoryStore
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from probos.substrate.vessel_clock import VesselClock
from probos.types import MemorySource

B0 = 1_800_000_000.0  # a set wall epoch, so every expected value is exact
HOUR = 3600.0
DAY = 86400.0
_LOGGER = "probos.cognitive.open_conflicts"
_DROP = object()

# A blob as the base's AD-573 freeze wrote it: no held_conflicts key.
OLD_BLOB: dict[str, Any] = {
    "recent_actions": [
        {"content": "Posted the duty report", "category": "action", "source_pathway": "proactive",
         "timestamp": B0 - 120.0, "metadata": {}, "knowledge_source": "episodic"},
    ],
    "recent_observations": [
        {"content": "Stale reading", "category": "observation", "source_pathway": "ward_room",
         "timestamp": B0 - 172800.0, "metadata": {}, "knowledge_source": "unknown"},
        {"content": "Warp core output at 97 percent", "category": "observation", "source_pathway": "ward_room",
         "timestamp": B0 - 600.0, "metadata": {}, "knowledge_source": "unknown"},
    ],
    "recent_conversations": [
        {"content": "Asked about the duration figure", "category": "conversation", "source_pathway": "dm",
         "timestamp": B0 - 30.0, "metadata": {"partner": "Ezri"}, "knowledge_source": "unknown"},
    ],
    "recent_events": [],
    "recent_reasoning": [
        {"content": "Two figures disagree", "category": "reasoning", "source_pathway": "proactive",
         "timestamp": B0 - 7200.0, "metadata": {}, "knowledge_source": "unknown"},
    ],
    "active_engagements": {},
    "cognitive_state": {"zone": "green"},
    "conclusions": [
        {"thread_id": "t-1", "conclusion_type": "observation", "summary": "Duration figures differ",
         "timestamp": B0 - 60.0, "relevance_tags": ["duration"], "correlation_id": None},
    ],
    "background_stream_count": 0,
    "named_buffers": {
        "duty": {"name": "duty", "token_budget": 600, "entries": [
            {"content": "Duty: baseline check", "category": "duty", "source_pathway": "proactive",
             "timestamp": B0 - 300.0, "metadata": {}, "knowledge_source": "unknown"},
        ]},
    },
}

# Measured at the base (probe P1 of the contract): render_context() of OLD_BLOB restored at B0.
BASE_RENDER = (
    "--- Working Memory ---\nRecent actions:\n  - (2m ago, proactive) Posted the duty report [episodic]\n\n"
    "Recent reasoning:\n  - (2.0h ago) Two figures disagree\n\n"
    "Recent conversations:\n  - (30s ago) with Ezri: Asked about the duration figure\n\n"
    "Recent observations:\n  - (10m ago) Warp core output at 97 percent\n\n"
    "--- Sibling Thread Conclusions ---\n  - [observation] (1m ago) Duration figures differ [duration]\n"
    "--- End Sibling Conclusions ---\n\nCognitive state: Cognitive zone: green\n\n"
    "Recent events:\n  - Restored from stasis \u2014 working memory reloaded\n--- End Working Memory ---"
)
# Measured at the base: to_dict() of the same memory, sort_keys, the stasis marker's timestamp masked.
BASE_DICT_JSON = (
    '{"active_engagements": {}, "background_stream_count": 0, "cognitive_state": {"zone": "green"}, '
    '"conclusions": [{"conclusion_type": "observation", "correlation_id": null, "relevance_tags": ["duration"], '
    '"summary": "Duration figures differ", "thread_id": "t-1", "timestamp": 1799999940.0}], '
    '"named_buffers": {"duty": {"entries": [{"category": "duty", "content": "Duty: baseline check", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "proactive", "timestamp": 1799999700.0}], '
    '"name": "duty", "token_budget": 600}, "engagement": {"entries": [], "name": "engagement", "token_budget": 800}, '
    '"ship": {"entries": [], "name": "ship", "token_budget": 800}, '
    '"social": {"entries": [], "name": "social", "token_budget": 800}}, '
    '"recent_actions": [{"category": "action", "content": "Posted the duty report", "knowledge_source": "episodic", '
    '"metadata": {}, "source_pathway": "proactive", "timestamp": 1799999880.0}], '
    '"recent_conversations": [{"category": "conversation", "content": "Asked about the duration figure", '
    '"knowledge_source": "unknown", "metadata": {"partner": "Ezri"}, "source_pathway": "dm", "timestamp": 1799999970.0}], '
    '"recent_events": [{"category": "event", "content": "Restored from stasis \\u2014 working memory reloaded", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "system", "timestamp": "MARKER"}], '
    '"recent_observations": [{"category": "observation", "content": "Warp core output at 97 percent", '
    '"knowledge_source": "unknown", "metadata": {}, "source_pathway": "ward_room", "timestamp": 1799999400.0}], '
    '"recent_reasoning": [{"category": "reasoning", "content": "Two figures disagree", "knowledge_source": "unknown", '
    '"metadata": {}, "source_pathway": "proactive", "timestamp": 1799992800.0}]}'
)
BASE_KEYS = [
    "recent_actions", "recent_observations", "recent_conversations", "recent_events", "recent_reasoning",
    "active_engagements", "cognitive_state", "conclusions", "background_stream_count", "named_buffers",
]
BASE_FRESH_JSON = (
    '{"active_engagements": {}, "background_stream_count": 0, "cognitive_state": {}, "conclusions": [], '
    '"named_buffers": {"duty": {"entries": [], "name": "duty", "token_budget": 600}, '
    '"engagement": {"entries": [], "name": "engagement", "token_budget": 800}, '
    '"ship": {"entries": [], "name": "ship", "token_budget": 800}, '
    '"social": {"entries": [], "name": "social", "token_budget": 800}}, '
    '"recent_actions": [], "recent_conversations": [], "recent_events": [], "recent_observations": [], '
    '"recent_reasoning": []}'
)


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _pin_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    stub = SimpleNamespace(time=lambda: wall.t)
    monkeypatch.setattr("probos.cognitive.agent_working_memory.time", stub)
    monkeypatch.setattr("probos.cognitive.open_conflicts.time", stub)


def _own(value: str = "Duration 14 days") -> ConflictClaim:
    return ConflictClaim(value, MemorySource.DIRECT, ("ep-1",))


def _other(value: str = "Duration 9 days") -> ConflictClaim:
    return ConflictClaim(value, MemorySource.SHIP_RECORDS, ("records/ops/log.md",))


def _frozen(wm: AgentWorkingMemory) -> str:
    out = wm.to_dict()
    out["recent_events"][-1]["timestamp"] = "MARKER"
    return json.dumps(out, sort_keys=True)


def _record(cid: str, state: str, *, opened_at: float, settled_at: float | None = None) -> dict[str, Any]:
    return {
        "conflict_id": cid, "topic": "Duration",
        "own": {"value": "14 days", "source_label": "direct", "source_ids": ["ep-1"]},
        "other": {"value": "9 days", "source_label": "secondhand", "source_ids": []},
        "settles_by": "", "opened_at": opened_at, "divergence_key": None, "state": state,
        "settled_at": settled_at, "kept": None if settled_at is None else "other", "settled_source_ids": [],
    }


def _broken(**changes: Any) -> dict[str, Any]:
    raw = _record("bad", "held", opened_at=B0)
    for key, value in changes.items():
        if value is _DROP:
            raw.pop(key)
        else:
            raw[key] = value
    return raw


# --- acceptance line 1 of #2075, through the cognitive cycle's working-memory render -------------------------------

def test_an_agent_shown_a_sourced_contradiction_holds_both_and_sees_the_entry_next_cycle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory(show_held_conflicts=True)
    result = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other(), settles_by="the stasis log's interval")
    assert result.outcome is HoldOutcome.ADDED and result.entry is not None
    assert result.entry.conflict_id == "38657ca4a176"  # the documented derivation, computed at the base (P1)
    assert wm.held_conflicts.held() == [result.entry]
    assert (result.entry.own.value, result.entry.other.value) == ("Duration 14 days", "Duration 9 days")
    wall.t = B0 + 90.0  # the next cycle
    agent = SimpleNamespace(_working_memory=wm)
    expected = (
        "--- Working Memory ---\n" + oc.HEADER + "\n"
        '  - [38657ca4a176] Duration: yours "Duration 14 days" (direct, 1 src) vs "Duration 9 days" '
        "(ship_records, 1 src); settles by: the stasis log's interval (held 1m)\n--- End Working Memory ---"
    )
    assert CognitiveAgent._sensorium_working_memory(agent, {}) == expected
    assert wm.render_context() == expected
    wall.t = B0 - 30.0  # a wall clock set back shows no negative age
    assert "(held 0s)" in wm.render_context()


# --- the default: every existing caller's output as at the base -----------------------------------------------------

def test_with_the_switch_off_an_old_blob_restores_renders_and_freezes_as_at_the_base(
    monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    _pin_time(monkeypatch, _Wall(B0))
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        wm = AgentWorkingMemory.from_dict(copy.deepcopy(OLD_BLOB), stale_threshold_seconds=DAY)
    assert caplog.text == ""  # no key: nothing to restore and nothing to report
    assert wm.show_held_conflicts is False and len(wm.held_conflicts) == 0
    assert wm.render_context() == BASE_RENDER
    assert wm.render_context(budget=1500) == BASE_RENDER
    assert _frozen(wm) == BASE_DICT_JSON
    held = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other())
    assert held.outcome is HoldOutcome.ADDED and held.entry is not None
    assert wm.render_context() == BASE_RENDER  # off: the entry is kept and not shown
    frozen = json.loads(_frozen(wm))
    assert frozen.pop("held_conflicts") == [held.entry.to_record()]
    assert json.dumps(frozen, sort_keys=True) == BASE_DICT_JSON
    wm.show_held_conflicts = True
    assert oc.HEADER in wm.render_context()


def test_a_fresh_memory_renders_and_freezes_as_at_the_base() -> None:
    wm = AgentWorkingMemory()
    assert wm.show_held_conflicts is False
    assert wm.render_context() == ""
    assert list(wm.to_dict()) == BASE_KEYS
    assert json.dumps(wm.to_dict(), sort_keys=True) == BASE_FRESH_JSON


def test_held_entries_are_not_salience_or_metabolism_entries() -> None:
    wm = AgentWorkingMemory()
    wm.held_conflicts.hold("agent-1", "Duration", _own(), _other())
    assert wm.iter_salience_entries() == []
    assert all(len(buffer) == 0 for buffer in wm.get_buffers().values())


# --- persistence: the freeze, the store and the stasis restore ------------------------------------------------------

async def test_a_held_entry_survives_the_freeze_the_store_and_the_restore_and_a_settled_one_ages_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory()
    kept = wm.held_conflicts.hold(
        "agent-1", "Duration", _own(), _other(), settles_by="the stasis log", divergence_key="divergence:a,b:duration",
    ).entry
    gone = wm.held_conflicts.hold("agent-1", "Crew count", ConflictClaim("12", "direct", ("ep-7",)), ConflictClaim("11")).entry
    assert kept is not None and gone is not None
    wall.t = B0 + 10.0
    assert wm.held_conflicts.settle(gone.conflict_id, kept=ClaimSide.OWN, source_ids=["ep-7"]) is not None
    store = WorkingMemoryStore(connection_factory=SQLiteConnectionFactory(), db_path=str(tmp_path / "wm.db"))
    await store.start()
    try:
        await store.save_all({"agent-1": wm.to_dict()})
        loaded = await store.load_all()
    finally:
        await store.stop()
    young = AgentWorkingMemory.from_dict(copy.deepcopy(loaded["agent-1"]), stale_threshold_seconds=DAY)
    assert young.held_conflicts.held() == [kept]
    assert young.held_conflicts.get(gone.conflict_id) == wm.held_conflicts.get(gone.conflict_id)
    wall.t = B0 + 3 * DAY  # no clock: wall age
    old = AgentWorkingMemory.from_dict(copy.deepcopy(loaded["agent-1"]), stale_threshold_seconds=DAY)
    assert old.held_conflicts.held() == [kept]
    assert old.held_conflicts.get(gone.conflict_id) is None


async def test_the_restore_keeps_held_entries_at_any_age_and_ages_settled_ones_in_vessel_active_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    stop = B0 - 3 * DAY
    clock = VesselClock(wall_fn=wall)
    interval = await clock.start(previous_shutdown_wall=stop)
    assert interval is not None and (interval.start_wall, interval.end_wall) == (stop, B0)  # premise: one stasis
    try:
        blob = {
            "held_conflicts": [
                _record("h-old", "held", opened_at=B0 - 30 * DAY),
                _record("s-old", "settled", opened_at=B0 - 30 * DAY, settled_at=stop - 2 * DAY),
                _record("s-stasis", "settled", opened_at=stop - HOUR, settled_at=stop - 300.0),
            ],
            "recent_observations": [{"content": "as old as h-old", "timestamp": B0 - 30 * DAY}],
        }
        wm = AgentWorkingMemory.from_dict(blob, stale_threshold_seconds=DAY, clock=clock)
    finally:
        await clock.stop()
    assert [entry.conflict_id for entry in wm.held_conflicts.held()] == ["h-old"]
    assert wm.held_conflicts.get("s-stasis") is not None  # 300 active seconds, though 3 days of wall time
    assert wm.held_conflicts.get("s-old") is None  # two active days
    assert len(wm.get_buffers()["observations"]) == 0  # an entry of h-old's age is pruned


@pytest.mark.parametrize("raw", [
    "not a mapping",
    _broken(state="pending"),
    _broken(state=["held"]),
    _broken(own=_DROP),
    _broken(own={"value": "", "source_label": "direct", "source_ids": []}),
    _broken(own={"value": "14 days", "source_ids": ["ep-1"]}),
    _broken(own={"value": "14 days", "source_label": "direct"}),
    _broken(own={"value": "14 days", "source_label": "direct", "source_ids": {"ep-1": 1}}),
    _broken(topic=None),
    _broken(settles_by=_DROP),
    _broken(divergence_key=_DROP),
    _broken(opened_at="yesterday"),
    _broken(opened_at=True),
    _broken(opened_at=float("nan")),
    _broken(opened_at=10**400),
    _broken(conflict_id=""),
    _broken(conflict_id=7),
    _broken(conflict_id="x" * 65),
    _broken(kept="other"),
    _broken(kept=_DROP),
    _broken(settled_at=_DROP),
    _broken(settled_source_ids=_DROP),
    _broken(settled_source_ids=["ep-9"]),
    _broken(state="settled"),
    _broken(state="settled", settled_at=B0, kept="neither"),
    _broken(state="settled", settled_at=B0, kept="other", settled_source_ids={"ep-9": 1}),
], ids=[
    "not-a-mapping", "unknown-state", "unhashable-state", "no-own", "empty-value", "claim-no-label", "claim-no-ids",
    "claim-ids-mapping", "topic-none", "no-settles-by", "no-divergence-key", "opened-text", "opened-bool", "opened-nan",
    "opened-huge-int", "id-empty", "id-int", "id-long", "held-with-kept", "no-kept", "no-settled-at", "no-settled-ids",
    "held-with-settled-ids", "settled-bare", "kept-unknown", "settled-ids-mapping",
])
def test_the_restore_skips_a_record_it_cannot_read_whole_and_keeps_the_rest(raw: Any, caplog: Any) -> None:
    good = _record("good", "held", opened_at=B0 - 40 * DAY)
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        store = HeldConflicts.from_records([raw, good], settled_max_age_seconds=DAY, age=lambda ts: B0 - ts)
    assert [entry.conflict_id for entry in store.held()] == ["good"]
    assert "1 unreadable, 0 repeated and 0 over-limit" in caplog.text


def test_the_restore_reads_a_non_list_as_nothing_keeps_the_first_of_a_repeated_id_and_stops_at_the_limit(
    caplog: Any,
) -> None:
    def restore(records: object) -> HeldConflicts:
        return HeldConflicts.from_records(records, settled_max_age_seconds=DAY, age=lambda ts: 0.0)

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        assert len(restore({"a": 1})) == 0
        assert "are a dict, not a list" in caplog.text
        store = restore([_record("a", "held", opened_at=B0), _record("a", "held", opened_at=B0 + 1)])
        entry = store.get("a")
        assert len(store) == 1 and entry is not None and entry.opened_at == B0
        assert "0 unreadable, 1 repeated and 0 over-limit" in caplog.text
        store = restore([_record(f"c{i}", "held", opened_at=B0 + i) for i in range(oc.MAX_ENTRIES + 5)])
        assert len(store) == oc.MAX_ENTRIES == 20
        assert "0 unreadable, 0 repeated and 5 over-limit" in caplog.text


# --- inputs (rule e) ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("change", "message"), [
    ({"agent_id": ""}, "agent_id is empty"),
    ({"agent_id": "   "}, "agent_id is empty"),
    ({"agent_id": None}, "agent_id must be a str"),
    ({"agent_id": 7}, "agent_id must be a str"),
    ({"agent_id": "a" * 257}, "agent_id is longer"),
    ({"topic": ""}, "topic is empty"),
    ({"topic": b"duration"}, "topic must be a str"),
    ({"own": {"value": "14 days"}}, "own and other must be ConflictClaim"),
    ({"settles_by": None}, "settles_by must be a str"),
    ({"divergence_key": 5}, "divergence_key must be a str"),
    ({"divergence_key": "k" * 513}, "divergence_key is longer"),
])
def test_hold_refuses_a_bad_input_and_stores_nothing(change: dict[str, Any], message: str) -> None:
    args: dict[str, Any] = {"agent_id": "agent-1", "topic": "Duration", "own": _own(), "other": _other(),
                            "settles_by": "", "divergence_key": None}
    args.update(change)
    store = HeldConflicts()
    with pytest.raises(ValueError, match=message):
        store.hold(args["agent_id"], args["topic"], args["own"], args["other"],
                   settles_by=args["settles_by"], divergence_key=args["divergence_key"])
    assert len(store) == 0


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"value": ""}, "value is empty"),
    ({"value": "  \n "}, "value is empty"),
    ({"value": None}, "value must be a str"),
    ({"value": "x", "source_label": 3}, "source_label must be a str"),
    ({"value": "x", "source_label": "l" * 33}, "source_label is longer"),
    ({"value": "x", "source_ids": "ep-1"}, "source_ids must be an iterable of str"),
    ({"value": "x", "source_ids": 5}, "source_ids must be an iterable of str"),
    ({"value": "x", "source_ids": ["ep-1", 2]}, "holds a int"),
    ({"value": "x", "source_ids": ["e" * 257]}, "longer than 256"),
    ({"value": "x", "source_ids": [f"ep-{i}" for i in range(17)]}, "more than 16 distinct"),
    ({"value": "x", "source_ids": ["ep-1"] * 1000}, "more than 64 items"),
])
def test_a_claim_refuses_a_bad_value_label_or_source_ids(kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        ConflictClaim(**kwargs)


def test_text_is_collapsed_and_cut_labels_are_lowered_and_an_empty_label_reads_unknown() -> None:
    claim = ConflictClaim("  14\n\tdays " + "x" * 1000, "  Direct ", [" ep-1 ", "ep-1", "", "ep-2"])
    assert claim.value.startswith("14 days x") and len(claim.value) == oc.MAX_VALUE_CHARS
    assert claim.source_label == "direct"
    assert claim.source_ids == ("ep-1", "ep-2")
    assert ConflictClaim("x", "").source_label == "unknown"
    assert ConflictClaim("x", "rumour").source_label == "rumour"  # kept as given: S1 judges no label
    label = ConflictClaim("x", MemorySource.SECONDHAND).source_label
    assert label == "secondhand" and type(label) is str


# --- identity, outcomes, the limit and settling ---------------------------------------------------------------------

def test_the_id_is_the_documented_hash_and_ignores_claim_order_topic_case_and_repeats() -> None:
    base = conflict_id("agent-1", "Duration", ["ep-1"], ["records/ops/log.md"])
    assert base == "38657ca4a176"
    assert conflict_id("agent-1", "  duration ", ["records/ops/log.md", "ep-1"], ["ep-1"]) == base
    assert conflict_id("agent-2", "Duration", ["ep-1"], ["records/ops/log.md"]) != base
    assert conflict_id("agent-1", "Duration", ["ep-1", "ep-9"], ["records/ops/log.md"]) != base
    assert conflict_id("agent-1", "Duration!", ["ep-1"], ["records/ops/log.md"]) != base


def test_hold_reports_added_unchanged_updated_and_renewed(monkeypatch: pytest.MonkeyPatch) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    store = HeldConflicts()
    first = store.hold("agent-1", "Duration", _own(), _other(), settles_by="the log")
    assert first.outcome is HoldOutcome.ADDED and first.entry is not None
    wall.t = B0 + 5.0
    again = store.hold("agent-1", "duration", _own(), _other(), settles_by="another text")
    assert again.outcome is HoldOutcome.UNCHANGED and again.entry is first.entry
    changed = store.hold("agent-1", "Duration", _own(), _other("Duration 10 days"))
    assert changed.outcome is HoldOutcome.UPDATED and changed.entry is not None
    assert (changed.entry.other.value, changed.entry.opened_at, changed.entry.settles_by) == (
        "Duration 10 days", B0, "the log",
    )
    assert len(store) == 1
    assert store.settle(first.entry.conflict_id, kept="own") is not None
    wall.t = B0 + 50.0
    renewed = store.hold("agent-1", "Duration", _own(), _other())
    assert renewed.outcome is HoldOutcome.RENEWED and renewed.entry is not None
    assert (renewed.entry.state, renewed.entry.opened_at, renewed.entry.kept) == (ConflictState.HELD, B0 + 50.0, None)


def test_at_the_limit_the_entry_settled_longest_ago_makes_room_and_all_held_refuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    for bad in (0, -1, True, 2.5):
        with pytest.raises(ValueError, match="max_entries"):
            HeldConflicts(max_entries=bad)
    store = HeldConflicts(max_entries=3)
    ids = []
    for i in range(3):
        entry = store.hold("agent-1", f"topic {i}", _own(), _other()).entry
        assert entry is not None
        ids.append(entry.conflict_id)
    full = store.hold("agent-1", "topic 3", _own(), _other())
    assert full.outcome is HoldOutcome.FULL and full.entry is None and len(store) == 3
    wall.t = B0 + 10.0
    store.settle(ids[2], kept="other")
    wall.t = B0 + 20.0
    store.settle(ids[0], kept="own")
    added = store.hold("agent-1", "topic 3", _own(), _other())
    assert added.outcome is HoldOutcome.ADDED and len(store) == 3
    assert store.get(ids[2]) is None and store.get(ids[0]) is not None  # ids[2] was settled first


def test_settle_records_the_side_and_its_sources_and_refuses_an_unknown_side(monkeypatch: pytest.MonkeyPatch) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    wm = AgentWorkingMemory(show_held_conflicts=True)
    entry = wm.held_conflicts.hold("agent-1", "Duration", _own(), _other()).entry
    assert entry is not None
    for bad in ("neither", None, 3, " own"):
        with pytest.raises(ValueError, match="kept must be"):
            wm.held_conflicts.settle(entry.conflict_id, kept=bad)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="source_ids"):
        wm.held_conflicts.settle(entry.conflict_id, kept="other", source_ids="records/ops/log.md")
    assert wm.held_conflicts.held() == [entry]  # nothing changed
    assert wm.held_conflicts.settle("no-such-id", kept="own") is None
    assert wm.held_conflicts.settle(None, kept="own") is None  # type: ignore[arg-type]
    wall.t = B0 + 30.0
    settled = wm.held_conflicts.settle(entry.conflict_id, kept=ClaimSide.OTHER, source_ids=["records/ops/log.md"])
    assert settled is not None
    assert (settled.state, settled.kept, settled.settled_at, settled.settled_source_ids) == (
        ConflictState.SETTLED, ClaimSide.OTHER, B0 + 30.0, ("records/ops/log.md",),
    )
    assert wm.held_conflicts.settle(entry.conflict_id, kept="own") is None  # settled already
    assert wm.held_conflicts.held() == []
    assert oc.HEADER not in wm.render_context()


# --- the render's bound (rules f and g) -----------------------------------------------------------------------------

@pytest.mark.parametrize(("count", "lines"), [(0, 0), (3, 3), (100, 3)])
def test_render_cost_at_zero_three_and_a_hundred_held_entries_stays_within_two_hundred_tokens(
    monkeypatch: pytest.MonkeyPatch, count: int, lines: int,
) -> None:
    wall = _Wall(B0)
    _pin_time(monkeypatch, wall)
    calls: list[int] = []
    real = oc._render_line
    monkeypatch.setattr(oc, "_render_line", lambda *args: calls.append(1) or real(*args))
    store = HeldConflicts(max_entries=100)
    long = "W" * 1000
    for i in range(count):
        wall.t = B0 + i
        own = ConflictClaim(f"{i} {long}", "l" * 32, [f"o{i}-{n}" for n in range(16)])
        other = ConflictClaim(long, "m" * 32, [f"t{i}-{n}" for n in range(16)])
        result = store.hold("a" * 256, f"{i} {long}", own, other, settles_by=long, divergence_key="k" * 512)
        assert result.outcome is HoldOutcome.ADDED
    text = store.render(clock=None, now=B0 + 3650 * DAY, format_age=AgentWorkingMemory._format_age)
    assert len(calls) == lines  # one line formatted per shown entry
    if count == 0:
        assert text == ""
        return
    rows = text.split("\n")
    assert rows[0] == oc.HEADER
    assert ["] 0 W" in rows[1], "] 1 W" in rows[2], "] 2 W" in rows[3]] == [True, True, True]  # oldest first
    assert all(len(row) <= oc.MAX_LINE_CHARS for row in rows)
    assert len(text) // CHARS_PER_TOKEN <= 200
    assert (rows[-1] == "  + 97 more held") is (count == 100)


def test_a_restored_long_id_is_cut_with_its_line() -> None:
    records = [_record(f"{i}" + "c" * 63, "held", opened_at=B0 + i) for i in range(4)]
    for raw in records:
        raw["topic"] = raw["settles_by"] = "T" * 200
        raw["own"]["value"] = raw["other"]["value"] = "V" * 300
        raw["own"]["source_label"] = raw["other"]["source_label"] = "L" * 32
    store = HeldConflicts.from_records(records, settled_max_age_seconds=DAY, age=lambda ts: 0.0)
    text = store.render(clock=None, now=B0 + 3650 * DAY, format_age=AgentWorkingMemory._format_age)
    rows = text.split("\n")
    assert len(rows) == 5 and rows[-1] == "  + 1 more held"
    assert all(len(row) <= oc.MAX_LINE_CHARS for row in rows)
    assert len(text) // CHARS_PER_TOKEN <= 200
```

Test map: C1 acceptance; C2 switch off and old blob; C3 fresh memory; C4 salience and metabolism; C5a store round trip; C5b vessel-active prune; C6 unreadable records (26); C7 non-list, repeated id, limit; C8 hold inputs (11); C9 claim inputs (11); C10 normalisation; C11 identity; C12 outcomes; C13 limit; C14 settle; C15 render cost (3); C16 long restored id.

### Section 4: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line; an entry another slice put there stays below this one). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S1 (YYYY-MM-DD), #2075 -- an agent's working memory can hold a belief conflict, both claims with their sources, until it is settled.**
- **Change.** New module `cognitive/open_conflicts.py`: `HeldConflicts` stores an agent's held conflicts (`hold`, `settle`, `held`, `get`), each with two claims, their `MemorySource` labels as given, their source ids and what would settle it; it judges no source. `AgentWorkingMemory` gains `held_conflicts` and the switch `show_held_conflicts` (false by default): while it is true, `render_context` shows up to 3 held entries, measured at most 199 tokens. The freeze adds the key `held_conflicts` when an entry exists; the stasis restore keeps a held entry at any age and drops a settled one at the stale threshold, in vessel-active time. Conditions: the module docstring of `cognitive/open_conflicts.py`. Contract `prompts/ad-1427-s1-held-conflicts-working-memory.md`.
- **The Captain sees.** Nothing: no code in the vessel creates an entry or sets the switch in this slice. The crew tool, the runtime opener and the config flag that sets the switch are slice 2 of #2075.
- Tests `tests/test_ad1427_s1_held_conflicts.py` (17 functions, 64 cases, new).

```

**P-T2** (`DECISIONS.md`, at the head of Era V; an entry another slice put there stays below this one). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S1 -- a held belief conflict lives in working memory until it is settled (YYYY-MM-DD, #2075)
- **The rule.** A conflict entry holds both claims, their sources as given and what would settle it; its id hashes the agent, the topic and the sorted source ids of both claims, and "unchanged" means the same id and the same two values. A held entry is exempt from the restore's stale prune; at the store's limit of 20 a new entry displaces the entry settled longest ago, or is refused. Conditions: the module docstring of `cognitive/open_conflicts.py`.
- **Why.** The norm the crew formed on 2026-11-28 (hold both, ask for the source) becomes structure the agent sees each cycle, on any model.
- **Rejected.** A config field in this slice (nothing creates an entry yet; slice 2 adds the flag with the first opener); evicting a held entry at the limit; validating labels against `MemorySource` (the label stays a free string, so the store does not depend on the enum).

```

## 7. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check; measured 40.20 s in the Revision 2 oracle, 605 passed; 36.20 s and 594 at Revision 0):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s1_held_conflicts.py tests/test_agent_working_memory.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1375_s1c_metabolism.py tests/test_bf1018_vessel_clock.py tests/test_ad669_conclusion_sharing.py tests/test_ad579a_pinned_knowledge.py tests/test_ad671_dream_wm_integration.py tests/test_bf127_crew_only_wm_persistence.py tests/test_bf125_working_memory_desync.py tests/test_working_memory_store.py tests/test_ad1270_working_memory_cognition.py tests/test_ad670_memory_metabolism.py tests/test_ad668_salience_filter.py tests/test_ad1030_salience.py tests/test_ad728c_render_self_check.py tests/test_bf239_ward_room_engagement_tracking.py tests/test_ad645_phase3_metacognitive.py tests/test_ad606_think_in_memory.py tests/test_ad588_telemetry_introspection.py tests/test_ad589_introspective_faithfulness.py tests/test_ad575_self_awareness.py tests/test_ad568d_cognitive_proprioception.py tests/test_ad492_cognitive_correlation_ids.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (rule i):
- the new file;
- every test file that imports `agent_working_memory` and drives its render, freeze, restore, prune or buffers (24 files; `tests/test_dreaming.py`, `test_bf907_trust_identity.py`, `test_ad700c_diagnostician_tier_routing.py`, `test_ad1208_cost_bounded_turns.py` and `test_ad1156_plan_execute_mode.py` import it for other paths and are left to the broad gate);
- the stasis census, which reads `agent_working_memory.py` by path (`test_ad1375_s1a_conclusions_and_census.py:133`) and every `src/probos` file by pattern (`:28-32`; the new lines carry no match, measured green);
- the layer test (`cognitive` may import `substrate`, `test_layer_boundaries.py:51`);
- the ledger test, for the tracker text. The oracle did not run it (no tracker text was applied there).

**Census tests that could change their count (rule i):** none. No test counts modules under `src` (a Grep for `len(...glob(...py...)) ==`, `module_count` and `MODULE_COUNT` under `tests/` found nothing). The stasis census counts matching lines per file, and the new lines match none of its three patterns: the ages go through `active_age(...)` and the restore's `_age(...)`, not `time.time() - <timestamp>`. 82 test files scan `src` with `rglob("*.py")` for their own patterns; the broad gate runs them, and the oracle ran the census and layer scans.

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1427-s1`. It runs the nine checks (`run_test_gate.py:1225-1257`). What this slice can change:

| Check | Expected |
|---|---|
| import origin | unchanged |
| config reference | unchanged: no config field (R1) |
| config profiles | unchanged: no new default-false boolean in `SystemConfig` |
| config facade | unchanged: no config model or field |
| AD ledger | green after `gen_ad_ledger.py` (Section 4 adds two entries) |
| seam contracts | unchanged: nothing under `docs/development/seams` names `working_memory`, `AgentWorkingMemory`, `from_dict` or `render_context` (section 16, A7) |
| architecture fitness | no new row. `HeldConflicts` has 9 methods and the module 433 lines, under the triggers (`check_architecture_principles.py:187-188`). `AgentWorkingMemory`'s existing row records the triggers `lines` and `methods`, not magnitudes (`architecture-baseline.yaml:356-360`). No `connect`, no `create_task` |
| store registry | unchanged: no new store. The key goes into the existing `working_memory` JSON blob (`working_memory_store.py:87`, `:120`), and `storage_declarations.py` does not name `working_memory` (A8) |
| compile | green |

**Collected cases:** new file 64 (17 functions; C6 has 26 cases, C8 11, C9 11, C15 3). Every other file unchanged.

**B1, red on base** (the new test file applied to the base source): collection fails. Executed (section 18): `ImportError: cannot import name 'open_conflicts' from 'probos.cognitive'`, 1 error at collection.

**Mutation table: the campaign of record** (section 18 ran all 31 rows on the oracle tree at base `59093b6a` plus sections 6.1 to 6.3 at Revision 0, then at Revision 2 reran M12, M19, M22 and M31 and ran M32 to M42 on the revised blocks). Each mutant replaces the anchor text in place and is restored before the next. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s1_held_conflicts.py -q -n 0 -p no:randomly --tb=no -rf`. The unmutated baseline is 64 passed. A Builder whose two source files equal sections 6.1 and 6.2 does not repeat the campaign. If either differs, rerun the rows naming that file. The file hashes could not be computed in the oracle (section 18), so the comparison is text equality with the fenced blocks.

| # | File | Anchor (unique) | Mutant | Property | Killed by (measured) |
|---|---|---|---|---|---|
| M1 | open_conflicts.py | `json.dumps([agent, topic_text.casefold(), ids]` | `topic_text` without `.casefold()` | the id casefolds the topic | C1, C11, C12 |
| M2 | open_conflicts.py | `ids = sorted(set(...own...) \| set(...other...))` | own ids only | the id covers both claims' sources | C1, C11 |
| M3 | open_conflicts.py | `if existing.own.value == own.value and existing.other.value == other.value:` | `if True:` | "unchanged" compares both values | C12 |
| M4 | open_conflicts.py | `if not settled:` | `if True:` | at the limit a settled entry makes room | C13 |
| M5 | open_conflicts.py | `del self._entries[min(settled, ...)` | `max(` | the entry settled longest ago leaves | C13 |
| M6 | open_conflicts.py | `for entry in held[:MAX_RENDERED]` | `for entry in held` | at most 3 rendered | C15[100-3], C16 |
| M7 | open_conflicts.py | `if len(held) > MAX_RENDERED:` | `if False:` | the "+N more held" line | C15[100-3], C16 |
| M8 | open_conflicts.py | `return line[:MAX_LINE_CHARS]` | `return line` | the line cut | C16 |
| M9 | open_conflicts.py | `(entry for entry in self._entries.values() if entry.state is ConflictState.HELD),` | no filter | `held()` leaves out settled entries | C5a, C5b, C14 |
| M10 | open_conflicts.py | `if entry is None or entry.state is not ConflictState.HELD:` | `if entry is None:` | a settled entry is not settled again | C14 |
| M11 | open_conflicts.py | `if entry.state is ConflictState.SETTLED and entry.settled_at is not None and age(entry.settled_at) >= settled_max_age_seconds:` | `if False:` | a settled entry ages out | C5a, C5b |
| M12 | open_conflicts.py | same line | `if age(entry.settled_at or entry.opened_at) >= settled_max_age_seconds:` | **a held entry is exempt from the prune** | C5a, C5b, C6 (all 26; rerun at Revision 2) |
| M13 | agent_working_memory.py | `if len(self._held_conflicts):` | `if True:` | **rule k: no key without an entry** | C2, C3 |
| M14 | agent_working_memory.py | `state["held_conflicts"] = self._held_conflicts.to_records()` | `pass` | the freeze writes the entries | C2, C5a |
| M15 | agent_working_memory.py | `data.get("held_conflicts", []),` | `[],` | the restore reads the entries | C5a, C5b |
| M16 | agent_working_memory.py | `age=_age,` | `age=lambda timestamp: now - timestamp,` | **vessel-active age (BF-1018)** | C5b |
| M17 | agent_working_memory.py | `if self.show_held_conflicts:` | `if True:` | **rule k: off renders the base text** | C2 |
| M18 | agent_working_memory.py | `sections.append((1, conflict_text))` | `pass` | on, the entry is rendered | C1, C2 |
| M19 | open_conflicts.py | `if state is ConflictState.HELD and (settled_at is not None or kept is not None or settled_ids):` | `if False:` | a held record with a settled field is skipped | C6[held-with-kept], C6[held-with-settled-ids] (rerun at Revision 2) |
| M20 | open_conflicts.py | `if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):` | no `bool` test | a bool is no timestamp | C6[opened-bool] |
| M21 | open_conflicts.py | `if isinstance(value, str) or not isinstance(value, Iterable):` | no `str` test | a bare str is no id list | C9[kwargs5], C14 |
| M22 | open_conflicts.py | `if index >= _MAX_RAW_SOURCE_IDS:` | `if False:` | the raw-item bound | C9[kwargs10] (rerun at Revision 2) |
| M23 | open_conflicts.py | `return text or "unknown"` | `return text` | an empty label reads unknown | C10 |
| M24 | open_conflicts.py | `if entry.conflict_id in store._entries:` | `if False:` | a repeated id keeps the first | C7 |
| M25 | open_conflicts.py | `if len(store._entries) >= max_entries:` | `if False:` | the restore's limit | C7 |
| M26 | open_conflicts.py | `if not isinstance(records, list):` | `if False:` | a non-list restores nothing, with a warning | C7 |
| M27 | open_conflicts.py | `if existing is not None:` + `del self._entries[cid]` | `if False:` | a settled id held again is `RENEWED` | C12 |
| M28 | open_conflicts.py | `settles_by=settles or existing.settles_by,` | `settles_by=settles,` | an update keeps the stored settles-by | C12 |
| M29 | open_conflicts.py | `_render_line(entry, max(0.0, active_age(...)), format_age)` | no `max(0.0, ...)` | no negative age | C1 |
| M30 | agent_working_memory.py | `self.show_held_conflicts = show_held_conflicts` | `= True` | **off by default** | C2, C3 |
| M31 | open_conflicts.py | `if state is ConflictState.SETTLED and (settled_at is None or kept is None):` | `if False:` | a settled record needs both fields | C6[settled-bare] (rerun at Revision 2) |
| M32 | open_conflicts.py | `except (KeyError, TypeError, ValueError, OverflowError):` | no `OverflowError` | **an oversized int timestamp skips one record; the restore goes on** (finding 1) | C6[opened-huge-int] |
| M33 | open_conflicts.py | `return cls(raw["value"], raw["source_label"], raw["source_ids"])` | `raw.get("source_label", "unknown")` | a claim without its label is skipped (finding 2) | C6[claim-no-label] |
| M34 | open_conflicts.py | `if not isinstance(raw["source_ids"], list):` | `if False:` | a claim's source ids must be a list (finding 2) | C6[claim-ids-mapping] |
| M35 | open_conflicts.py | the M34 line and the M33 line | `raw.get("source_ids", [])` at both reads | a claim without its source ids is skipped (finding 2) | C6[claim-no-ids] |
| M36 | open_conflicts.py | the M19 line | without `or settled_ids` | a held record with settled source ids is skipped (finding 2) | C6[held-with-settled-ids] |
| M37 | open_conflicts.py | `if not isinstance(settled_ids, list):` | `if False:` | settled source ids must be a list (finding 2) | C6[settled-ids-mapping] |
| M38 | open_conflicts.py | `settles_by=_text(raw["settles_by"],` | `raw.get("settles_by", "")` | a record without settles-by is skipped (finding 2) | C6[no-settles-by] |
| M39 | open_conflicts.py | `divergence_key=_optional_key(raw["divergence_key"]),` | `raw.get("divergence_key")` | a record without its divergence key is skipped (finding 2) | C6[no-divergence-key] |
| M40 | open_conflicts.py | `settled_at = None if raw["settled_at"] is None` | `raw.get("settled_at")` (first read) | a record without settled_at is skipped (finding 2) | C6[no-settled-at] |
| M41 | open_conflicts.py | `kept = None if raw["kept"] is None` | `raw.get("kept")` (first read) | a record without kept is skipped (finding 2) | C6[no-kept] |
| M42 | open_conflicts.py | `settled_ids = raw["settled_source_ids"]` | `raw.get("settled_source_ids", [])` | a record without settled source ids is skipped (finding 2) | C6[no-settled-ids] |

Not in the table, with the reason:
- the `isinstance(own, ConflictClaim)` guard: C8's `own`-dict case covers it, and without the guard the mutant raises `AttributeError`, not `ValueError`, so C8 would still fail;
- `_agent`'s length check and `_optional_key`'s length check: C8 has a case for each;
- `ConflictClaim.from_record`'s mapping test: C6[no-own] and C6[empty-value] exercise the reader, and a non-mapping claim raises `TypeError` or `KeyError` there without the test.

**Operation counts (rule f).** C15 counts `_render_line` calls: 0, 3 and 3 for 0, 3 and 100 held entries. `render` sorts the held entries once (`held()`); one call is O(n log n) in the store's size, which is 20 by default.

## 8. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract and any batch-mate's files. A Glob for `src/probos/cognitive/open_conflicts.py` and `tests/test_ad1427*` returns nothing. A Grep for `held_conflicts|HeldConflicts|OpenConflict|open_conflict` in `src`, `tests`, `config` and `docs/development` returns nothing (A1).
2. **Apply** Sections 1 to 3. Checkpoint: `pytest --collect-only -q tests/test_ad1427_s1_held_conflicts.py` lists 64.
3. **Focused command and preflight** (section 7).
4. **Mutation campaign** only for a source file that differs from its block (section 7).
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2. Run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 7 files (3 code and test, 4 trackers), none with more than 200 deletions.

## 9. Gate (main session only)

1. Merge main into the branch first. Then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label <batch label>` and repair each cheap failure. Then make the commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label <batch label> --receipt logs/gates/<batch label>.receipt.json`, once for the batch.
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 10. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With `show_held_conflicts` false (the constructor default, and the value `from_dict` builds), `render_context` adds no section. `to_dict` returns the base's keys and values while the store is empty. `from_dict` of a blob without the key gives the base's memory plus an empty store.
- `to_dict` writes `held_conflicts` whenever the store has an entry, whatever the switch is.
- `from_records` keeps a held record whatever its age, uses the `age` callable it is given for a settled record, and is passed the restore's `_age` (vessel-active with a clock).
- `_entry_from_record` reads every field `to_record` writes by key (none by `.get`), skips a record whose claim or settled source ids are not lists or whose held state carries a settlement field, and returns None for an int timestamp too large for a float (`OverflowError` is in its except tuple), so C6 restores the valid record after it.
- Every input refusal raises `ValueError` before the store changes: `hold`, `settle`, `ConflictClaim`.
- `HeldConflicts` removes a held entry only by `settle` (state change) and at `from_records` (unreadable, repeated or over-limit records). At the limit, `hold` removes a settled entry or returns `FULL`.
- The id is `sha256(json.dumps([agent, topic.casefold(), sorted(distinct ids of both claims)], separators=(",", ":")))[:12]` over the normalised texts. C1 and C11 pin `38657ca4a176`.
- The new code calls no store, trust, event or episodic API. It imports `probos.substrate.vessel_clock` (allowed, `test_layer_boundaries.py:51`) and nothing from `types.py`.
- Every condition stated in a docstring, comment, tracker or the PR text is the check the code makes (rule a). No "never", "only" or "cannot" without a cited line.
- The consumers that must accept the change: the AD-573 freeze (`shutdown.py:2164-2181`) and restore (`finalize.py:6807-6845`); `CognitiveAgent._sensorium_working_memory` and the three other `render_context` callers (`cognitive_agent.py:9671`, `:11178`, `:11515`, `:11710`); `DreamWMBridge.pre_dream_flush` (`dream_wm_bridge.py:39-63`, reads named keys); the agents router (`routers/agents.py:4020`, returns `to_dict`); the stasis census; the layer test.

## 11. PR body

> AD-1427 S1 (`Refs #2075`). An agent's working memory can now hold a belief conflict: both claims, each with its `MemorySource` label as given and its source ids, and what would settle it. It is kept until it is settled. New module `cognitive/open_conflicts.py` (`HeldConflicts`: `hold`, `settle`, `held`, `get`, and `conflict_id`). `AgentWorkingMemory` gains `held_conflicts` and the switch `show_held_conflicts`, false by default; while it is true, `render_context` shows up to 3 held entries, measured at most 199 tokens. The freeze adds `held_conflicts` when an entry exists. The stasis restore keeps a held entry at any age and drops a settled one at the stale threshold, in vessel-active time. A record it cannot read is skipped and counted in one warning. The conditions are in the module docstring. With the switch false, an old blob restores, renders and freezes byte for byte as at the base; the test pins the base's output as literals. This slice judges no source and creates no entry in the vessel: the crew tool, the runtime opener, the retraction rule and the config flag are slice 2. Tests: `tests/test_ad1427_s1_held_conflicts.py` (17 functions, 64 cases). Review: <rounds and outcome>. Gate: `<batch label>`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/<batch label>.receipt.json`. **The Captain sees nothing after the merge; nothing sets the switch until slice 2.**

## 12. What this does not change

- `bridge_alerts.py` and `check_divergence` (S3); `belief_shadow.py` and every AD-1426 path; the crew tools (S2).
- `config/`, `config.py`, `config_models/`: no new setting (R1). `system.yaml` untouched.
- `startup/finalize.py`, `startup/shutdown.py`, `cognitive_agent.py`: unchanged. They call `from_dict`, `to_dict` and `render_context` as before.
- `types.py`, `MemorySource` and `normalize_episode_source` (both owned by BF-1043 slice 2, already on main at the built base).
- `working_memory_store.py`: same table and JSON blob.
- `ui/`. A Grep for `held_conflicts` there found nothing; the agents router's `to_dict` passthrough shows the key only when an entry exists, and nothing in the vessel creates one in S1.
- What #2076 (AD-1428) claims: not touched. Its body was not in this call's inputs; section 18, "Not verified".

## 13. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated, not edited by hand).
- `docs/development/roadmap.md`: no row (no BF).
- #2075: after S1 merges, the orchestrator ticks S1 on the slicing comment's checklist. Acceptance line 1 is met by C1. Lines 2 and 3 wait for S2 and S3, and line 4 waits for the Captain's decision on moving it to #1123.

## 14. Acceptance criteria

- The 64 new cases pass and every focused file stays green.
- **#2075 acceptance line 1:** an agent shown a contradicting figure with a source holds both, and the entry is in its next render through `CognitiveAgent._sensorium_working_memory` (C1; M18 killed).
- **Rule k:** with the switch false, the old blob's render and freeze equal the base's literals, and a fresh memory's freeze equals the base's (C2, C3; M13, M17, M30 killed).
- **Rule j:** a held entry survives the real store and the restore at any age; a settled one ages out in vessel-active time; an unreadable record is skipped and counted, and the valid record after it is restored (C5a, C5b, C6, C7; M11, M12, M15, M16, M19, M31 to M42 killed).
- **Rule g:** the render is at most 200 tokens at 0, 3 and 100 held entries with worst-case fields (C15, C16; M6 to M8 killed).
- The preflight is green with no config, facade or profile change.
- M1 to M42 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, origin/main `59093b6a`)

Revision 2 changes only S1's own new files (Sections 1 and 3) and the counts in Section 4; no base line cited below moved. The consumer it protects: the AD-573 restore loop calls `from_dict` for each agent inside one catch (Grep of `finalize.py` in this worktree: `6811: try:`, `6817: for agent in runtime.registry.all():`, `6826: restored_wm = AgentWorkingMemory.from_dict(`, `6844: except Exception:`), so a reader exception would end the loop; M32 pins that an oversized int no longer raises.

Re-checked 2026-12-18 at the built base `88e0deaaa` (Revision 1): `git diff --stat 59093b6a 88e0deaaa` lists 13 files, none of them `agent_working_memory.py`, `open_conflicts.py` or the S1 test file; `git ls-tree` gives the same blob `2a9b1113` for `agent_working_memory.py` at both; the `MemorySource` lines below; both tracker anchors (`# ProbOS Progress` + blank line, line 1 of `PROGRESS.md`; the Era V heading + blank line, line 11 of `DECISIONS.md`) still present. The other files cited in this section (`shutdown.py`, `finalize.py`, `cognitive_agent.py`, `dream_wm_bridge.py`, `routers/agents.py`, `working_memory_store.py`, config, `vessel_clock.py`) are not in that diff, so their line numbers hold.

```
grep -n "^class AgentWorkingMemory\|token_budget: int = 3000\|clock: VesselClock | None = None," src/probos/cognitive/agent_working_memory.py
  289: class AgentWorkingMemory:
  303:         token_budget: int = 3000,
  317:         clock: VesselClock | None = None,
  319:         self._token_budget = token_budget
  320:         self._clock = clock  # AD-1375: the runtime's vessel clock; None reads wall time
grep -n "def buffer_names\|def iter_salience_entries\|def get_buffers\|def render_context\|Active engagements\|def _format_age\|def to_dict\|def from_dict\|def _age\|Add stasis awareness marker\|^CHARS_PER_TOKEN" src/probos/cognitive/agent_working_memory.py
  37: CHARS_PER_TOKEN = 4
  372: def buffer_names(self) -> list[str]:
  376: def iter_salience_entries(self) -> list[WorkingMemoryEntry]:
  623: def get_buffers(self) -> dict[str, deque[WorkingMemoryEntry]]:   (five deques, :625-631)
  760: def render_context(self, *, budget: int | None = None) -> str:
  776: # Priority 1 (highest): Active engagements — always include
  919: def _format_age(seconds: float) -> str:
  928: def to_dict(self) -> dict[str, Any]:
  996: for name, buffer in self._named_buffers.items()   (the one occurrence)
  1001: def from_dict(   (stale_threshold_seconds :1005, clock :1006, cls(clock=clock) :1017)
  1019: def _age(timestamp: float) -> float:
  1087: # Add stasis awareness marker
grep -n "AgentWorkingMemory(\|AgentWorkingMemory.from_dict\|\.to_dict()\|render_context(" src/
  cognitive/cognitive_agent.py:1571: self._working_memory = AgentWorkingMemory()
  cognitive/cognitive_agent.py:9671: return wm.render_context(budget=1500) or ""   (_sensorium_working_memory, :9661)
  cognitive/cognitive_agent.py:11178, :11515: wm_context = _wm.render_context() if _wm else ""
  cognitive/cognitive_agent.py:11710: wm_context = _wm.render_context(budget=1500) if _wm else ""
  startup/finalize.py:6826: restored_wm = AgentWorkingMemory.from_dict(   (:6808 stasis_recovery; :6829 clock=runtime.vessel_clock; :6840 agent._working_memory = restored_wm)
  startup/shutdown.py:2176: states[agent.id] = wm.to_dict()   (:2164 not rollback; :2178 save_all)
  cognitive/dream_wm_bridge.py:39: snapshot = wm.to_dict()   (:40-63 reads five named keys)
  routers/agents.py:4020: return {"agent_id": agent_id, "working_memory": wm.to_dict()}
grep -n "json.dumps(state)\|json.loads(row\[1\])" src/probos/cognitive/working_memory_store.py
  87: (agent_id, json.dumps(state), time.time()),
  120: result[row[0]] = json.loads(row[1])
grep -n "stale_threshold_hours\|class WorkingMemoryConfig" src/probos/config_models/cognition.py
  290: class WorkingMemoryConfig(BaseModel):   (:291-305 "Inert: no production code reads this field")
  299: stale_threshold_hours: float = Field(default=24.0, ...)
grep -n "class BeliefRevisionConfig\|enabled: bool\|shadow_retention_days" src/probos/config_models/knowledge.py
  424: class BeliefRevisionConfig(BaseModel):   (:427 enabled; :440 shadow_retention_days)
grep -n "belief_revision:" src/probos/config.py
  3962: belief_revision: BeliefRevisionConfig = BeliefRevisionConfig()  # AD-1426 (default OFF)
grep -n "evidence_to_promote" scripts/check_config_profiles.py
  233: if not str(row.get("evidence_to_promote") or "").strip():
grep -n "field_definitions" tests/test_ad1270e1_config_facade.py
  1601: assert counts["field_definitions"] == 1917
grep -n "class MemorySource" -A 6 src/probos/types.py
  517-523: DIRECT, SECONDHAND, SHIP_RECORDS, BRIEFING, REFLECTION   (no UNKNOWN at `59093b6a`)
git show 88e0deaaa:src/probos/types.py | grep -n "class MemorySource\|UNKNOWN = \|def normalize_episode_source"
  517: class MemorySource(str, Enum):   524: UNKNOWN = "unknown"   790: def normalize_episode_source(   (at the built base; S1 imports neither)
grep -n "^def active_age\|def active_elapsed" src/probos/substrate/vessel_clock.py
  335: def active_age(clock: VesselClock | None, since_wall: float, now_wall: float) -> float:
  167: def active_elapsed(self, since_wall: float, now_wall: float | None = None) -> float:
grep -n "agent_working_memory" docs/development/stasis-census.md docs/development/architecture-baseline.yaml
  stasis-census.md:29-36   (8 rows; the new lines add no matching line)
  architecture-baseline.yaml:357: key: probos.cognitive.agent_working_memory::AgentWorkingMemory   (:358-360 triggers lines, methods)
grep -n "SRP_MAX_BODY_LINES\|SRP_MAX_DIRECT_METHODS" scripts/check_architecture_principles.py
  187: SRP_MAX_BODY_LINES = 500
  188: SRP_MAX_DIRECT_METHODS = 15
grep -n "_PATTERNS = \|def test_every_wall_age_line" tests/test_ad1375_s1a_conclusions_and_census.py
  28: _PATTERNS = (
  131: def test_every_wall_age_line_under_src_probos_has_a_census_row_and_every_row_a_line() -> None:
grep -n "\"cognitive\": {" tests/test_layer_boundaries.py
  51: "cognitive": {"knowledge", "substrate", "mesh"},
grep -n "PhaseSpec(" scripts/run_test_gate.py
  1226-1257: import-origin, config-reference, config-profiles, config-facade, ad-ledger, seam-contracts, architecture-fitness, store-registry, compile
grep -n "_STATUS_PATTERNS" -A 6 scripts/gen_ad_ledger.py
  126-132: RETIRED|ABANDONED|WITHDRAWN, SUPERSEDED, DEFERRED|POSTPONED, CLOSED|SHIPPED|STAGED|LANDED, OPEN
grep -n "async def wire_agent" src/probos/agent_onboarding.py
  183: async def wire_agent(self, agent: Any) -> None:
grep -n "WorkingMemoryStore(connection_factory=SQLiteConnectionFactory()" tests/test_ad1270_working_memory_cognition.py
  797: store = WorkingMemoryStore(connection_factory=SQLiteConnectionFactory(), db_path=db_path)
grep -n "asyncio_mode" pyproject.toml
  181: asyncio_mode = "auto"
```

## 16. Absence Verified (2026-12-18 at `59093b6a`)

```
A1 CLAIM: nothing in the vessel creates a held conflict or sets the switch in S1 (no name exists at the base)
   RUN:   Grep "held_conflicts|HeldConflicts|OpenConflict|open_conflict" in {src,tests,config,docs/development}/**
   FOUND: no matches
   HOLDS: yes. After the build, the names appear in open_conflicts.py, agent_working_memory.py and the new test only; S1 adds no caller of hold or settle and no setter call of show_held_conflicts outside its tests.
A2 CLAIM: the callers of to_dict are the freeze, the dream bridge and the agents router
   RUN:   Grep "working_memory\.to_dict|wm\.to_dict|\.to_dict\(\).*working|working_memory_store\.(save|freeze)" in src
   FOUND: dream_wm_bridge.py:39, routers/agents.py:4020, shutdown.py:2176, shutdown.py:2178 (save_all), orientation.py:193 (prose)
   HOLDS: yes
A3 CLAIM: from_dict has one production caller
   RUN:   Grep "AgentWorkingMemory\(|AgentWorkingMemory\.from_dict|working_memory\.to_dict|\.render_context\(" in src
   FOUND: cognitive_agent.py:1571 (constructor), :9671, :11178, :11515, :11710 (render), finalize.py:6826 (from_dict)
   HOLDS: yes
A4 CLAIM: an agent's working memory is assigned at construction and at the restore
   RUN:   Grep "\._working_memory = " in src
   FOUND: cognitive_agent.py:1571, finalize.py:6840, dream_adapter.py:115 (DreamAdapter's own attribute)
   HOLDS: yes
A5 CLAIM: no test reads agent_working_memory.py by path except the stasis census
   RUN:   Grep "agent_working_memory\.py|getsource\(AgentWorkingMemory|inspect\.getsource\(.*(render_context|to_dict|from_dict)" in tests
   FOUND: test_ad1375_s1a_conclusions_and_census.py:133; tests/fixtures/file_durations.json:954 (a timing table)
   HOLDS: yes
A6 CLAIM: no test counts the modules under src
   RUN:   Grep "len\(.*(rglob|glob)\(.*\.py.*\)\) ==|module_count|MODULE_COUNT" in tests
   FOUND: no matches
   HOLDS: yes
A7 CLAIM: no seam contract names the touched symbols
   RUN:   Grep "working_memory|AgentWorkingMemory|from_dict|render_context" in docs/development/seams
   FOUND: no matches
   HOLDS: yes
A8 CLAIM: the store declarations do not describe the working-memory blob
   RUN:   Grep "working_memory" in src/probos/cognitive/storage_declarations.py
   FOUND: no matches
   HOLDS: yes
A9 CLAIM: the metabolism and the salience scorer see no held entry
   RUN:   Read agent_working_memory.py:376-395 and :623-631
   FOUND: iter_salience_entries extends five deques and the named buffers; get_buffers returns five deques
   HOLDS: yes (C4 executes it)
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

- **Internal.** `docs/research/crew-belief-consistency.md` §11 rank 2 (`:426-433`) is the source of this design: claim A (source a), claim B (source b), status, what would settle it; shown each cycle; no re-alert; retraction by citing a source. Adopted as is for S1's part. §5 (`:182`) "hold an open conflict explicitly rather than silently picking one side". Adopted: `FULL` refuses rather than evicting a held entry. §7 (`:265`) generalises to several explanations. Considered, deferred: S1 holds two claims, and a multi-claim entry is a later design.
- **Truth maintenance (ATMS, de Kleer 1986).** An ATMS keeps several mutually contradictory contexts at once and records inconsistent assumption sets as nogoods ([AAAI-88 Forbus, "Focusing the ATMS"](https://qrg.northwestern.edu/papers/Files/QRG_Dist_Files/QRG_1988/Forbus_1988_Focusing_the_ATMS.pdf); [Extending the ATMS](https://www.academia.edu/121049762/Extending_the_ATMS)). Adapted: a held entry is a two-context nogood kept explicitly, with its sources as the justifications. Rejected: label propagation over a dependency network, a claims-ledger scale design that is rank 3 of the research doc.
- **Mem0's update path.** Mem0's older pipeline let an LLM choose ADD, UPDATE, DELETE or NONE per fact; write-ups report that it deleted context-specific facts, and V3's extraction is reported as ADD-only ([dev.to write-up](https://dev.to/mukesh_13/mem0-auto-resolves-memory-conflicts-for-you-until-it-silently-deletes-one-you-still-need-4f4m); [mem0 issue 4956](https://github.com/mem0ai/mem0/issues/4956)). Blog sources, not official docs. Adopted as a design reference: no automatic deletion of a held claim. Settling records which side was kept and the sources given, and keeps both values in the entry.
- **reference-projects.md.** Letta (MemGPT) was last reviewed 2026-10-17 with a 180-day interval: not overdue on 2026-12-18. No memory-system row is overdue, and no row was updated.
- **Blind spots named:**
  1. A downgrade loses held entries (section 3, "An older build").
  2. A crash loses them, as it does all working memory (BF-1047; the crash-safe freeze is S4).
  3. An agent respawned mid-run gets a new memory with the switch false (S2's wiring; section 1).
  4. Two agents' entries about one divergence have different ids, because the agent is in the hash. S3 matches an alert by neither the id nor the stored `divergence_key`: it reads the report of the scan that raised the alert (S2a decision B; S3's contract).
  5. "Unchanged" ignores a changed label or settles-by text with the same values (the decided definition; C12 pins it).
  6. The age shown is from `opened_at`. An `UPDATED` entry keeps its first age.
  7. Prompt injection through a claim's value: values are cut to 32 characters in the render, and S2's tool must treat crew-supplied text as data.

## 18. Oracle (executed results, 2026-12-18)

Oracle tree `G:\tmp\arch-oracle-2075s1`, detached at `59093b6a` per the orchestrator (the bridge denies `git -C`, so the commit was not re-read; every SEARCH matched the base text, which is consistent with it). Probe directory `G:\tmp\arch-probe-2075s1`. Interpreter `d:/ProbOS/.venv/Scripts/pytest.exe` with `-o pythonpath=G:/tmp/arch-oracle-2075s1/src -o addopts= -n 0 -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2075s1`, one process at a time. B1's traceback shows the oracle's `src` was the one imported.

- **P1 (the base, before applying).** `test_probe_base.py` restored `OLD_BLOB` at `B0` with `time` pinned. It printed `render_context()`, `render_context(budget=1500)` (identical), the key order, `to_dict` with the marker masked, a fresh memory's `to_dict` and render (`""`), and the id `38657ca4a176` for `["agent-1","duration",["ep-1","records/ops/log.md"]]`. Those are the literals of section 6.3, copied from its output. 1 passed in 0.04 s.
- **B1.** The new test file against the base source: `ImportError: cannot import name 'open_conflicts' from 'probos.cognitive'`, 1 error at collection.
- **Application.** Section 6.1 was written as the new file. The seven blocks of section 6.2 were applied with an exact-match edit that refuses a SEARCH found zero times or more than once; each applied once. Section 6.3 was written as the new file. `open_conflicts.py` has 426 lines and the test file 524 (Grep line counts). A Grep for `fix|clos|resolv` (case-insensitive) in both new files found none.
- **New tests.** 53 passed in 1.76 s.
- **Focused command** (the 25 files of section 7 without `test_ad1184_ad_ledger.py`; no tracker text was applied): 594 passed, 3 warnings (from `test_bf1018_vessel_clock.py`, base behaviour) in 36.20 s. The slowest items were the stasis census (6.24 s) and the layer test (2.54 s), both green.
- **P2 (render cost, rule g).** `test_probe_measure.py` measured render chars, tokens, the longest line and the blob size for 0, 3 and 100 held entries:
  - typical fields: 0 / 584 / 601 chars, 0 / 146 / 150 tokens, longest line 173, blob 2 / 1,293 / 43,384 bytes;
  - worst-case fields: 0 / 782 / 799 chars, 0 / 195 / 199 tokens, longest line 239, blob 2 / 6,456 / 218,080 bytes.
- **P3 (blob size at the default limit).** 25 typical holds kept 20 (the other 5 returned `FULL`). The whole `to_dict` is 9,173 bytes against 503 for a fresh memory. 20 worst-case entries make it 43,883 bytes.
- **P4 (prune mix).** 5 held records opened 10 to 50 days ago and 5 settled records settled 0, 0.5, 1.0, 1.5 and 2.0 days ago, with a 1-day threshold on wall age: kept `h0` to `h4`, `s0` and `s1`. The 1.0-day record is dropped (`>=`).
- **Mutation campaign of record.** M1 to M31 each applied alone and restored before the next; 31 of 31 KILLED, by the tests named in section 7. After the last restore: 53 passed.
- **Not run here** (the bridge denies `python.exe` other than `scripts/ad_ceiling.py`, `git -C`, `git diff --no-index`, `wc` on paths outside the worktree, and hashing). The orchestrator runs:
  1. the preflight `run_test_gate.py --preflight-only` (expected per the section 7 table);
  2. `gen_ad_ledger.py` and `--check` after the tracker blocks;
  3. `tests/test_ad1184_ad_ledger.py`;
  4. the sha256 of the two source files, and a byte comparison of each oracle file with its fenced block. This call checked only that the line counts agree (section 6.1's fenced block spans contract lines 101-528, 426 code lines between the fences; section 6.3's spans 684-1209, 524 code lines; the oracle files have 426 and 524) and that the definition counts agree (57 `def`/`class` heads in the two files; 62 in the contract, of which 5 come from section 6.2's SEARCH/REPLACE blocks);
  5. the broad gate.
- **Not verified:**
  - the content of `prompts/bf-1043-s2-episode-without-source-and-federation-sender.md`: it was not in this tree at drafting, and a Glob over `D:\ProbOS-worktrees` timed out (it is on main at the built base; Revision 1). Its shared files are inferred from the brief: `types.py` and the episode-source path. They do not overlap S1's three code files, but both slices write `PROGRESS.md`, `DECISIONS.md` and the ledger pair;
  - #2076's body (not among this call's inputs);
  - the oracle's commit, read from the orchestrator's statement.

**Order with BF-1043 slice 2.** It merged first (PR #2193, `88e0deaaa`). There is no code overlap and no import between them. Its entries sit under the same two tracker anchors, which it kept, so S1's SEARCH blocks still match and S1's entries land above its entries. Regenerate the ledger pair once after S1's tracker blocks.

No correction was needed after the oracle run.

**Revision 1: base moved (2026-12-18, prose only).** BF-1043 slice 2 merged; S1 was built on `88e0deaaa`. No code, SEARCH/REPLACE, test or tracker block changed. Changed sentences:
- header **Status**, **Dependencies**, **Base**, and the **Revised by** line: state the built base and that `agent_working_memory.py` is the same blob at both commits (`git ls-tree` at each; `git diff --exit-code` on S1's three files is empty);
- section 3, "Rejected", the `MemorySource` bullet: it said the enum has no `unknown` and BF-1043 slice 2 "adds" it; at the built base `UNKNOWN` exists (`types.py:524`), and the bullet now states the free-string choice and that S1 does not use the member;
- section 12, the `types.py` bullet: BF-1043 slice 2 is on main, not pending;
- section 15: a re-check line for the built base and the new-base `MemorySource` grep beside the old one;
- section 18, "Not verified", the BF-1043 prompt bullet: "is not in this tree" becomes "was not, at drafting";
- section 18, the batch-order paragraph: BF-1043 slice 2 merged first, so it is an order, not a batch.
Revision call 2 changed two more items: the P-T2 REPLACE block's "Rejected" clause now reads "validating labels against `MemorySource` (the label stays a free string, so the store does not depend on the enum)" instead of "before BF-1043 slice 2 adds its unknown member", and section 18's measured fence spans are now 101-528 and 684-1209 (grep of the fence lines), replacing 101-526 and 684-1207.

**Revision 2 oracle (executed 2026-12-18, same tree and flags, one process at a time).** The Revision 0 results above hold for the blocks they ran. Their counts (53 cases, 594 passed, 426 and 524 lines, 31 mutants) are superseded by these:
- **Red before the repair.** Section 6.3's revised block applied over the round-1 module: 11 failed, 53 passed. The 11 are exactly the new C6 cases. `opened-huge-int` failed with `OverflowError: int too large to convert to float` raised at `open_conflicts.py:144`; nine restored the bad record as held (`['good', 'bad'] == ['good']`); and `settled-ids-mapping` restored it as settled and failed on the missing warning.
- **Application.** Both revised blocks were applied to the oracle with exact-match edits. The oracle files have 433 and 536 lines (Grep line counts), equal to the code lines between the fences (contract lines 103-535 and 693-1228, as of this revision). A case-insensitive Grep for `fix|clos|resolv` in both files found none. A Grep for `_CHARS_PER_TOKEN` finds nothing in either file.
- **New tests.** 64 passed in 1.14 s.
- **Focused command** (the same 25 files; the ledger test still not run): 605 passed, 3 warnings (the same three, from `test_bf1018_vessel_clock.py`), in 40.20 s. The process exited after its summary.
- **Mutants.** Rerun: M12 was killed by C5a, C5b and all 26 C6 cases (28 failed); M19 by C6[held-with-kept] and C6[held-with-settled-ids]; M22 by C9[kwargs10]; and M31 by C6[settled-bare]. New: M32 to M42 were each killed by exactly the one C6 case section 7 names (1 failed, 63 passed each). After the last restore, a Grep for `if False`, `.get("<record or claim field>"` and `settled_at or entry.opened_at` in the module found none.
- **Not run here** (unchanged): the preflight, `gen_ad_ledger.py`, `test_ad1184_ad_ledger.py`, the sha256 of the files, and the broad gate. The other Revision 0 mutants (M1 to M11, M13 to M18, M20, M21, M23 to M30) were not rerun. Their anchor lines are unchanged. The test changes are C6's new and amended cases and C15's deleted equality assertion, which compared two constants and read no line those mutants change.

**Revision 2: review round 1 (2026-12-18).** Five findings were raised by `gpt-6.1-sol` and confirmed by the orchestrator's probe. Findings 1 and 2 are repaired now; this was decided by the Architect. Finding 1 lets one record end every later agent's restore. Finding 2 broke a promise in section 3. Both are small reader changes inside a delta already open for findings 3 to 5.
1. **F1 (P2, oversized int timestamp).** Section 6.1, `_entry_from_record`'s handler: `except (KeyError, TypeError, ValueError)` becomes `except (KeyError, TypeError, ValueError, OverflowError)`, with a comment. Test: C6[opened-huge-int]. Mutant: M32.
2. **F2 (P2, stored form not checked).**
   - `ConflictClaim.from_record` reads `source_label` and `source_ids` by key instead of `.get` with defaults, refuses a `source_ids` that is not a list, and gains a docstring.
   - `_entry_from_record` reads `settled_at`, `kept`, `settles_by`, `divergence_key` and `settled_source_ids` by key. It skips a non-list `settled_source_ids` and a held record with settled source ids, and its docstring says "fails a check below" instead of "not in its stored form".
   - Tests: ten new C6 cases. `empty-value` now carries a full claim, so it still exercises the empty value rather than a missing key. Mutants: M33 to M42.
   - Section 3, "Stored data": the sentence "A record this code would not write is skipped" was wider than the code. It now lists the checks, says a normalisable field is normalised, and says an extra key is ignored. Sections 10 and 14 gain the reader property.
3. **F3 (P3, docstring wider than the code).** The module docstring's "Identity" now says the agent id and topic are collapsed and a source id is stripped only. Section 3's bounds bullet gains which texts are collapsed and which are stripped. No code change.
4. **F4 (P3, 64 versus 65 reads).** The comment on `_MAX_RAW_SOURCE_IDS` now reads "items accepted from one iterable; reading one more refuses it". Section 3 now says "64 items accepted ... (reading a 65th refuses it, so up to 65 reads)". The refusal itself is unchanged.
5. **F5 (P3, size).** The `_CHARS_PER_TOKEN = 4` line is deleted from section 6.1, and C15's `assert oc._CHARS_PER_TOKEN == CHARS_PER_TOKEN` from section 6.3. The rendered-length checks with the consumer's `CHARS_PER_TOKEN` stay.

Counts changed: the module goes from 426 to 433 lines and the tests from 524 to 536. Cases go from 53 to 64 (17 functions; C6 from 15 to 26), and mutants from 31 to 42. These counts appear in the header, sections 3, 6, 7, 8, 11 and 14, and P-T1's test line. Section 2's blocks and P-T2 are unchanged. Persisted-form validation beyond these checks (for example exact-key or extra-key refusal) stays with S4.

**Revision 3: review round 2 (2026-12-18).** One P3 finding (documentation only, confirmed by the orchestrator with an AST count and `pytest --collect-only`): the test file holds 17 test functions, as it did before Revision 2, and six places said 16. The five places of this file and P-T1's test line (so `PROGRESS.md`) now say 17. The 64 cases and the per-function case counts (C6 26, C8 11, C9 11, C15 3) were re-counted by collection and hold. No code, test or block other than P-T1's test line changed.
