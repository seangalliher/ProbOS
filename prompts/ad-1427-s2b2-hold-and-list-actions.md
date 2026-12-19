# AD-1427 S2b2 (#2075): a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18

**Status:** drafted; **Oracle: executed 2026-12-18** in `G:\tmp\arch-oracle-2075s2b2` (a clean checkout of `2dab537d8`, tree `28809b7ff`), section 18 items 1 to 9; results in sections 18 and 19, corrections in section 19's Revision notes O1 to O7. The drafting call ran no test; every count below is now an executed result unless it says *estimated*. **Owning issue:** #2075 (AD-1427), a slice of epic #2073 (AD-1425); the PR says `Refs #2075`. **Dependencies:** the batch S1 + S2a + S2b1 of #2075 (head `2dab537d8fa8157289dee8793872bead8a4119a6`, tree `28809b7ff23e3154cde02165c6921a1a6ea84325`), merged into main first. This slice edits S2b1's two modules and S2b1's test file as code on main, not as amendments to their contracts. **Base:** that head (or main after the batch merges, whose tree is the same). **Size (measured by the oracle):** one rewritten module (`tools/belief_conflicts_tool.py`, 255 to 462 lines), 23 added lines in `cognitive/retraction_rule.py`, three one-line test edits and one two-line census edit, and a new test file of 437 lines (16 functions, 52 cases). About 730 changed lines (*estimated* from the line counts; the diff keeps about 200 of the tool's base lines), over the 600-line guide by the test file; kept as one Builder milestone (section 19, O6). **No new AD or BF number:** AD-1427 is allocated (#2075). **No new config field, EventType or store.**

---

## 0. What is decided already, cited and not re-decided

- The slicing comment 7832751423 on #2075 and the decisions record 7850425501 ("2b2 (the tool's hold and list actions)"); S2b1 section 0, R1: S2b2 is "the tool's `hold` action (an agent holds a correction it meets, the 2026-11-28 scenario) and its `list` action (every held entry with its sources, past S1's three rendered lines), and a way for the agent to name the episode of a message it received as `episode:<id>`".
- S1: `HeldConflicts.hold` stores both claims as given and judges no source (`open_conflicts.py:6-7`); identity is agent + topic + source ids, not the claim values (`:13-16`, `:149-157`); a repeat with the same values is `UNCHANGED` (`:17-18`, `:326-327`); at the store's limit with no settled entry `hold` returns `FULL` and stores nothing (`:19-21`, `:342-346`).
- S2b1: the rule judges only the sources cited when the other claim is adopted (`retraction_rule.py:4-7`, `:11-14`); it never reads a claim's label (Absence A4). An event source whose row has category `belief_revision` reads `settlement_row` (`:345`). The tool is registered while `belief_revision.open_conflicts_enabled` is true (`belief_conflicts_tool.py:243-253`) and offered at WRITE to the six crew departments (`agentic_dispatch.py`, S2b1 P-D2).
- No EventType is added, so there is no Section 0 of event types.

**Refinements this contract makes (the Architect's, inside the envelope):**

- **R1. S2b2 is cut in two; this contract is S2b2 = the actions `hold` and `list`.** The episode-id visibility is **slice 2b3**, named here and not drafted. Why the cut, from the census:
  - Showing an id touches two recall builders, `cognitive_agent.py:12495-12547` (`_recall_relevant_memories`) and `proactive.py:2229-2250` (the proactive path), and the one renderer `_format_memory_section` (`cognitive_agent.py:10825-10889`), which five prompt paths call (`:6457`, `:6684`, `:11227`, `:11568`, `:11777`). Each needs a flag-off byte-equal test through the real renderer, and the AD-979d peer path (`:12794-12815`) must be left out (another agent's episode reads `not_found` and is not the agent's to cite). With hold and list that is well over the 600-line guide.
  - S3 changes `proactive.py` in the same batch window (S3 section 6, Section 3), so 2b3 would share a file with S3; S2b2 as cut shares only the tracker files with S3 (section 3, "The batch").
  - **The cut is safe:** acceptance line 1 of #2075 ("an agent shown a contradicting figure with a source can hold both and is shown the entry next cycle") needs no episode id, because a hold judges no source (S1 `:6-7`); the agent states the source as it has it. Acceptance line 2 is S2b1's and is met through `record:` sources (S2b1 section 19, item f). What 2b3 adds is the ability to cite `episode:<id>`, which also makes `captain_counts_as_source` effective (S2b1 section 19, limit ii).
- **R2. `hold` judges nothing and writes one event log row.** A hold is the agent's own working-memory note, not a belief change; the rule judges at settle time (S2b1). The row exists so the Captain can read a trial: the executor's own tool rows name the tool and the parameter *names* only (`executor.py:1148-1154`: `tool_id`, `parameter_names`), so without a row a hold, a list and a settle look alike in the log. The row is in the settlement category, so a hold row cited as an event source reads `settlement_row` and does not count (`retraction_rule.py:345`; T14). The writer is `RetractionRule.record_hold`, beside `record`, so one module owns every write to that category (the single event-emission owner rule) and the tool needs no new constructor argument, the runtime block (`runtime.py:3798-3818`) is unchanged.
- **R3. Both claims of a crew hold carry the label `unknown`.** The rule never reads a label (A4); `render` shows it (`open_conflicts.py:270-271`). Agent-given labels were considered: two parameters with a six-value enum cost an estimated 80 tokens on every offered turn (description and schema) for a value nothing judges. The render shows "N src" beside the label, so the agent still sees that it cited a source.
- **R4. `list` needs read; `hold` and `settle` need write.** `list` changes nothing. The precedent is `standing_interest`, whose `list` skips the write check (`standing_interest_tool.py:158-159`); this tool asks read, write or full for `list`, so `observe` and `none` are refused. The executor's offer stays at WRITE (S2b1 P-D2), so an agent with read alone is not offered the tool; `list` at read is reachable through `ToolRegistry.check_and_invoke` (which stamps the held permission, `registry.py:500`) and `ToolContext.invoke`.
- **R5. A parameter of another action is refused, not ignored** (AD-1179's reason, `protocol.py:199-203`): `hold` with `sources` would otherwise store an entry without the sources the agent meant to give.
- **R6. Over-long text is refused, not cut.** S1 cuts a topic at 200 and a value at 300 characters (`open_conflicts.py:93`, `:169`, `:321`). The tool refuses past those bounds instead, so what the agent wrote is what is held. A source with a line break or other control character is refused (`str.isprintable`), so `list` lines stay one entry per block.

## 1. Interface (named first)

| Caller | Call | Returns | Errors |
|---|---|---|---|
| crew agent (LLM) | `belief_conflicts` `{"action": "hold", "topic", "own_claim", "other_claim", "own_sources"?, "other_sources"?}` | one line per outcome (`_HELD`), plus `HOLD_LOG_NOT_WRITTEN` when the row failed; `metadata = {"conflict_id", "outcome"}` | `INVALID_TOPIC`, `INVALID_CLAIM`, `INVALID_HOLD_SOURCES`, wrong-action parameters, `NO_AGENT`, `NO_HOLD_WRITE`, `NO_MEMORY`, `STORE_FULL`, `HOLD_FAILED` |
| crew agent (LLM) | `belief_conflicts` `{"action": "list"}` | `list_text(held)`; `metadata = {"held": n}` | wrong-action parameters, `NO_AGENT`, `NO_READ`, `NO_MEMORY` |
| crew agent (LLM) | `belief_conflicts` `{"action": "settle", ...}` | S2b1's, unchanged | S2b1's, plus wrong-action parameters |
| any | `list_text(entries: Sequence[OpenConflict]) -> str` | the list answer | none |
| the tool | `await rule.record_hold(*, agent_id, conflict_id, outcome, own_sources: int, other_sources: int) -> bool` | True when the EventLog returned a row id | catches `Exception`, logs WARNING, False |
| readers of the log | category `SETTLEMENT_CATEGORY` (`"belief_revision"`), event `HOLD_EVENT` (`"held_conflict_hold"`) | data keys `conflict_id`, `outcome`, `own_sources`, `other_sources`; detail `hold <outcome> <own>/<other>` | |
| S3 | nothing new: S3 reads S2a's `HeldReport` (S3 section 1) | | |
| S4 | may call `record_hold` or `list_text`; needs neither | | |

**What S2b2 needs from S1, S2a or S2b1 that they do not give: nothing that requires amending their contracts.** It uses S1's public `HeldConflicts.hold`, `held`, `conflict_id`, `ConflictClaim`, `HoldOutcome`, `OpenConflict` and the constants `MAX_TOPIC_CHARS`, `MAX_VALUE_CHARS`, `MAX_SOURCE_IDS`, `MAX_SOURCE_ID_CHARS` (`open_conflicts.py:48-59`). It adds `HOLD_EVENT` and `record_hold` to S2b1's `retraction_rule.py` and three actions' dispatch to S2b1's tool module, in this slice's own pull request.

## 2. Problem

After the batch, an agent's working memory holds the conflict of each AD-554 notebook divergence it is part of (S2a), and the agent can settle it (S2b1). The agent cannot hold a conflict it meets itself (the 2026-11-28 scenario: a crew member is told a contradicting figure with a source), which is acceptance line 1's "can hold both"; and it sees at most three held entries, each with source counts and no source text (`open_conflicts.py:49`, `:266-274`), so it cannot copy a held source into a settle call.

## 3. Solution (the decision; its conditions are stated in the two module docstrings only)

- **`hold`.** The tool builds two `ConflictClaim`s (label `unknown`, R3) from `own_claim`, `other_claim` and the optional `own_sources` and `other_sources` as given, and calls `memory.held_conflicts.hold(agent_id, topic, own, other)` on the calling agent's working memory. `settles_by` is left empty (rendered "not named"). The outcome is the store's: added, unchanged, updated, renewed, or full (refused; the store is unchanged). One row per call the store answers (R2). The retraction rule's mode does not gate `hold`.
- **`list`.** `list_text(memory.held_conflicts.held())`: a header, then one block of three lines per held entry, oldest first (id, topic cut at 64, both claims cut at 120, `settles_by` cut at 64; each claim's source ids, each cut at 128 and marked `...` when cut), added while the text stays within `MAX_LIST_CHARS` (6,000); then one line counting the rest. No row.
- **`settle`.** S2b1's body, moved into `_settle` unchanged.
- **Dispatch.** `refuse_undeclared_params`; then `action` must be `hold`, `list` or `settle`; then a parameter of another action is refused (R5); then the action's own checks. Each refusal returns before the working memory changes; input, agent and permission checks return before any working memory is read.
- **Bounds and counts (rule f).** A hold reads the agent registry once, calls `hold` once and writes one row; it calls no `judge`, no episodic, records or event-chain lookup (T9). A list reads the registry once and `held()` once and writes no row (T9). Input bounds: topic 200, each claim 300, at most 16 sources per claim of at most 256 characters (S1's constants). The store holds at most 20 entries (`MAX_ENTRIES`, `open_conflicts.py:48`; `AgentWorkingMemory` builds it with the default, `agent_working_memory.py:324`). The list is measured at four times that (80 entries at every bound, T10): its first block at the longest is 4,610 characters (measured; 4,670 with the header), so one block always fits under 6,000; 80 such entries list in 4,732 characters.
- **Token cost (measured by the oracle, probes a and b).** The description grows from at most 801 characters (S2b1) to at most 1,060 (265.0 tokens at `len / 4`; 938 to 1,060 over the six mode and Captain combinations); S2b1's pin moves from 260 to 280. The input schema grows by five properties to 925 characters of `json.dumps` (pinned at 1,000 in T15). Both are sent on each turn the tool is offered, so armed crew turns cost the description's 259 more characters (about 65 tokens) plus the schema's growth over S2b1's (S2b1's schema length was not measured; the whole new schema is about 231 tokens). A list answer costs nothing until an agent asks; a typical entry is about 200 characters, the bound 6,000 (about 1,500 tokens).
- **Every flag off (rule k).** `open_conflicts_enabled` false: the tool is not registered (`belief_conflicts_tool.py:243-244`), so no caller reaches either action, and no file of any recall path, of the runtime, of the dispatch offer or of config is in this slice's diff (section 4's path list). The flag-off behaviour of every existing caller is the batch's, proven by S2b1's T13 (`test_the_executor_offers_the_tool_once_registered_and_hands_its_answer_on`, its `before` turn) and its runtime test (`test_the_runtime_registers_the_tool_before_phase_8_only_when_armed[off]`), both in the focused command.
- **Persisted data (rule j).** No new stored format. A crew hold is an S1 entry in the AD-573 blob (`agent_working_memory.py:1021-1022`, `:1113-1114`), restored like a divergence entry (T1 restores it). Hold rows are EventLog rows of a new event in an existing category; an older build shows them in `/log` and its rule reads one cited as an event as `settlement_row` (category check, `retraction_rule.py:345`).
- **Wiring (rule d).** No attach point is added: the tool is built and registered where S2b1 registers it (`runtime.py:3798-3818`, after the event log, records store and tool registry; S2b1 section 3, "Registration"), and the rule it already holds carries the event log. The runtime test of S2b1 (armed) proves the object graph; T1 proves the executor reaches `hold` on the registered tool.
- **Privacy (rule n, AD-567f).** The agent is `context["agent_id"]`; no parameter names an agent; `list` reads that agent's working memory alone (`self._agents.get(agent_id)`). The hold row carries the agent id (column), the conflict id (a 12-hex hash), the outcome and two counts: no claim value, topic or source text, because agents granted `event_log_query` read rows (S2b1 R3) and every agent's proactive context lists the category and event of the newest rows (`proactive.py:2337-2349`, cited in S2b1 R3).

**Rejected (one line each):**
- Episode-id visibility in this slice: over the size guide; its recall renderers need their own byte-equal proof (R1, slice 2b3).
- Agent-given labels: an estimated 80 tokens per offered turn for a value nothing judges (R3).
- A hold judged like a settlement: a hold changes no belief; S1 and S2b1 put judgement at settle.
- A new constructor argument (event log) for the tool: it would change the runtime block; the rule already holds the log (R2).
- Silent cutting of an over-long topic or claim: refused instead (R6).
- A `conflict_id` filter on `list`: one block always fits, and the store's limit is 20; not needed.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions (the tool module is rewritten whole: expect about 255 deletions there, which is the one expected file over 200; report the number). Every commit body ends with `Refs #2075.`. Subjects follow `#2075: <text> (Refs #2075)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for holding and listing held belief conflicts`. Path: `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
2. **Apply** section 6, Sections 1 to 5; run section 7's focused command.
3. **Review** (section 10).
4. **Commits.**
   - **Code.** Text: `A crew member holds a contradicting claim and lists its held belief conflicts through the crew tool`. Paths (5):
     - `src/probos/tools/belief_conflicts_tool.py`
     - `src/probos/cognitive/retraction_rule.py`
     - `tests/test_ad1427_s2b2_hold_and_list_actions.py` (new)
     - `tests/test_ad1427_s2b1_settle_and_retraction_rule.py`
     - `tests/test_ad1195_eventlog_pair_freeze.py`
   - **Trackers.** Text: `Trackers: holding and listing held belief conflicts`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 9), then the PR (section 11).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any ledger status word as a word in any case (open, closed, staged, deferred, retired, superseded, landed, shipped, postponed, withdrawn, abandoned; write "pending"). The flag name `open_conflicts_enabled` may appear (`_` is a word character). New source and test text avoids the three substrings (no "prefix", "suffix", "fixture", "close", "resolve", "disclose"); the test file uses no `pytest.fixture` decorator.

## 5. Application: may and may not

- **May:** apply the blocks of section 6; run the focused command, the preflight, `gen_ad_ledger.py` (then `--check`), `git diff --check`, and the mutation reruns of section 7 if a file differs from the campaign of record.
- **May not:** edit `config/system.yaml`, `ui/`, `runtime.py`, `agentic_dispatch.py`, any `config_models/` file, `open_conflicts.py`, `divergence_conflicts.py`, `agent_working_memory.py`, `cognitive_agent.py`, `proactive.py`, `event_log.py`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`. Do not arm a flag. Do not run the broad gate except as section 9 says.
- **Hard stops (to the Architect):** a SEARCH that does not match exactly once; a focused test red outside the new file; a red preflight check; a mutant marked killed that survives; the description test or T15 over its pin (report the measured length; the pin is the Architect's to move).

## 6. Implementation

### Section 1: the hold row (`src/probos/cognitive/retraction_rule.py`, 4 blocks; this tree's text)

**P-RR1** (`:39`). SEARCH:

```python
- **An event** counts when an EventLog row has that id and the row is not a settlement row (``settlement_row``).
```

REPLACE:

```python
- **An event** counts when an EventLog row has that id and the row's category is not ``SETTLEMENT_CATEGORY``: a
  settlement row and a hold row (below) read ``settlement_row``.
```

**P-RR2** (`:47-53`). SEARCH:

```python
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **Readers of the row.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: this row and the executor's ``tool_started`` and ``tool_invoked`` rows of
  any tool call alike. This module does not change that reader.
"""
```

REPLACE:

```python
  source keeps its kind and reason. It carries no claim value and no topic. A row that cannot be written is logged
  at WARNING and the outcome stands.
- **The hold row** (AD-1427 S2b2; the same category, event ``HOLD_EVENT``). ``record_hold`` writes it for each
  hold call of the tool that ``HeldConflicts.hold`` answers, whatever the mode: the agent id, the conflict id, the
  outcome ``hold`` returned and the number of source ids of each claim. It carries no claim value, no topic and no
  source text. A row that cannot be written is logged at WARNING and the hold stands.
- **Readers of the rows.** AD-541's recall cross-check (``CognitiveAgent._recall_relevant_memories``) marks a
  recalled episode verified when the agent's newest EventLog row other than an ``intended_actions`` row lies within
  120 s of it, whatever that row records: a settlement or hold row and the executor's ``tool_started`` and
  ``tool_invoked`` rows of any tool call alike. This module does not change that reader.
"""
```

**P-RR3** (`:77-78`). SEARCH:

```python
SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
```

REPLACE:

```python
SETTLEMENT_CATEGORY = "belief_revision"
SETTLEMENT_EVENT = "held_conflict_settle"
HOLD_EVENT = "held_conflict_hold"  # AD-1427 S2b2: the hold row (module docstring)
```

**P-RR4** (`:371-374`). SEARCH:

```python
        except Exception:
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None
```

REPLACE:

```python
        except Exception:
            logger.warning("AD-1427: the settlement row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None

    async def record_hold(
        self, *, agent_id: str, conflict_id: str, outcome: str, own_sources: int, other_sources: int,
    ) -> bool:
        """Write the hold row (the module docstring's "The hold row"). True when the EventLog returned a row id."""
        if self._event_log is None:
            return False
        data = {"conflict_id": conflict_id, "outcome": outcome, "own_sources": own_sources, "other_sources": other_sources}
        try:
            row = await self._event_log.log(
                SETTLEMENT_CATEGORY, HOLD_EVENT, agent_id,
                detail=f"hold {outcome} {own_sources}/{other_sources}", data=data,
            )
        except Exception:
            logger.warning("AD-1427: the hold row for %s was not written", conflict_id[:64], exc_info=True)
            return False
        return row is not None
```

### Section 2: the tool (`src/probos/tools/belief_conflicts_tool.py`, whole file replaced; full text)

`_settle` is S2b1's `invoke` body from `requested = raw.get("conflict_id")` to the final `return ToolResult(...)` (`:175-229`), unchanged but for its place (review property 1). Every other line not marked new here is S2b1's.

```python
"""AD-1427 S2b1, S2b2 (#2075): ``belief_conflicts``, the crew tool for belief conflicts held in a working memory.

Three actions on the working memory (AD-1427 S1) of the calling agent, which is ``context["agent_id"]``, set by
``ToolRegistry.check_and_invoke`` (``tools/registry.py:495-501``). The parameters name no agent; the tool reads the
working memory of that agent alone, and no event log row.

- ``hold`` (S2b2) hands ``HeldConflicts.hold`` the agent's own claim and the other claim, each with the source ids
  the agent gives, as given: no source is judged. Both claims carry the label ``unknown``: the agent names none.
  ``topic`` and each claim must be text of at most ``MAX_TOPIC_CHARS`` and ``MAX_VALUE_CHARS`` characters once its
  whitespace runs are collapsed (refused past that, not cut), the two claims must differ casefolded, and each source
  must be printable. The store decides a repeat and its limit (S1's module docstring: "Identity", "Unchanged",
  "Capacity"); at the limit the tool refuses and the store is unchanged. ``RetractionRule.record_hold`` writes one
  row for each hold call the store answers.
- ``list`` (S2b2) answers ``list_text`` of the held entries, oldest first. It writes no row.
- ``settle`` (S2b1) settles a held entry in favour of the agent's own claim or the other claim, citing sources.
  Whether adopting the other claim needs a counted source, how each source is judged and what is logged are the
  retraction rule's: the module docstring of ``cognitive/retraction_rule.py`` states the conditions.

A parameter of another action is refused, not ignored. ``hold`` and ``settle`` change that working memory, so a call
whose ``context["permission"]`` (the effective permission the registry stamps, ``registry.py:500``) is not write or
full is refused before any working memory is read, whatever the executor offered; ``list`` needs read, write or full.
The retraction rule's mode governs ``settle`` alone. ``register_belief_conflicts_tool`` registers the tool while
``belief_revision.open_conflicts_enabled`` is true.
"""

from __future__ import annotations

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
MAX_LIST_CHARS = 6_000  # list_text: the header and the blocks shown; one more line counts the rest
_SHOWN_SOURCE_CHARS = 64  # a source as a refusal shows it
_LIST_TOPIC, _LIST_VALUE, _LIST_SETTLES_BY, _LIST_SOURCE = 64, 120, 64, 128  # characters list_text shows of each
_WRITE_GRANTS = frozenset({ToolPermission.WRITE.value, ToolPermission.FULL.value})
_READ_GRANTS = _WRITE_GRANTS | {ToolPermission.READ.value}
_ACTION_PARAMS: dict[str, tuple[str, ...]] = {
    "hold": ("action", "topic", "own_claim", "other_claim", "own_sources", "other_sources"),
    "list": ("action",),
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
    f"{TOOL_ID}_invalid: sources must be a list of at most {MAX_SOURCE_IDS} strings of at most "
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
LIST_HEADER = "Belief conflicts held in your working memory, oldest first:"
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


def _said(value: object, limit: int) -> str | None:
    """``value`` with its whitespace runs collapsed to one space, as S1 stores text; None for a non-str, an empty text
    or one longer than ``limit``."""
    if type(value) is not str:
        return None
    text = " ".join(value.split())
    return text if text and len(text) <= limit else None


def _caller(context: object) -> str | None:
    agent_id = context.get("agent_id") if type(context) is dict else None
    return agent_id if type(agent_id) is str and agent_id else None


def _working_memory(agent: object) -> AgentWorkingMemory | None:
    memory = getattr(agent, "working_memory", None)
    return memory if isinstance(memory, AgentWorkingMemory) else None


def _other_action_params(action: str, given: list[str]) -> str:
    return f"{TOOL_ID}_invalid: action {action} takes {', '.join(_ACTION_PARAMS[action])}; remove {', '.join(given)}."


def _shown(judgement: Judgement) -> str:
    if not judgement.verdicts:
        return "Sources: none given."
    return "Sources: " + "; ".join(
        f"{verdict.source_id[:_SHOWN_SOURCE_CHARS]} -> {verdict.reason.value}" for verdict in judgement.verdicts
    ) + "."


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _listed(source_ids: tuple[str, ...]) -> str:
    return "; ".join(_clip(source_id, _LIST_SOURCE) for source_id in source_ids) or "none"


def _entry_block(entry: OpenConflict) -> str:
    settles_by = _clip(entry.settles_by, _LIST_SETTLES_BY) or "not named"
    return "\n".join((
        f"[{entry.conflict_id}] {_clip(entry.topic, _LIST_TOPIC)}: yours \"{_clip(entry.own.value, _LIST_VALUE)}\" "
        f"vs other \"{_clip(entry.other.value, _LIST_VALUE)}\"; settles by: {settles_by}",
        f"  your sources: {_listed(entry.own.source_ids)}",
        f"  other sources: {_listed(entry.other.source_ids)}",
    ))


def list_text(entries: Sequence[OpenConflict]) -> str:
    """The ``list`` answer. ``NONE_HELD`` for no entry; otherwise ``LIST_HEADER``, then one block of three lines per
    entry in the order given (its id in brackets, topic, both claims and ``settles_by``; then each claim's source ids,
    each cut to 128 characters and ended by ``...`` when cut). Blocks are added while the text stays within
    ``MAX_LIST_CHARS``; then one line counts the entries not shown. At S1's bounds the longest block fits whole under
    that limit (the list test measures it)."""
    if not entries:
        return NONE_HELD
    text = LIST_HEADER
    for index, entry in enumerate(entries):
        block = _entry_block(entry)
        if len(text) + 1 + len(block) > MAX_LIST_CHARS:
            return f"{text}\n+{len(entries) - index} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."
        text = f"{text}\n{block}"
    return text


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
            "each with its id in brackets and its sources (up to three also show under 'Held belief conflicts'). "
            "action hold keeps two contradicting claims as a held conflict: topic; own_claim and other_claim; "
            "own_sources and other_sources, written as for settle. Holding judges no source. action settle: "
            "conflict_id: that id. kept: own keeps your claim, other adopts the other "
            f"claim. sources: at most {MAX_SOURCE_IDS}, each written episode:<id of one of your episodes>, "
            "record:<Ship's Records path> or event:<event log row id>. Who sent a correction is not a source: "
            f"{messages}, a Ward Room post, a chat message or a crew notebook entry does not count. A source that does "
            "not exist or is not yours to read does not count, and whether a source supports the claim is not checked."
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
            return await self._list(context, started)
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

    async def _list(self, context: Any, started: float) -> ToolResult:
        """S2b2: the held entries of the calling agent (``list_text``)."""
        agent_id = _caller(context)
        if agent_id is None:
            return ToolResult(error=NO_AGENT, duration_ms=_elapsed(started))
        if context.get("permission") not in _READ_GRANTS:
            return ToolResult(error=NO_READ, duration_ms=_elapsed(started))
        memory = _working_memory(self._agents.get(agent_id))
        if memory is None:
            return ToolResult(error=NO_MEMORY, duration_ms=_elapsed(started))
        held = memory.held_conflicts.held()
        return ToolResult(output=list_text(held), duration_ms=_elapsed(started), metadata={"held": len(held)})

    async def _settle(self, raw: dict[str, Any], context: Any, started: float) -> ToolResult:
        """S2b1: one settle call (the module docstring's ``settle``), unchanged in S2b2 but for its place."""
        requested = raw.get("conflict_id")
        if type(requested) is not str or not requested.strip() or len(requested.strip()) > MAX_CONFLICT_ID_CHARS:
            return ToolResult(error=INVALID_ID, duration_ms=_elapsed(started))
        kept = raw.get("kept")
        if type(kept) is not str or kept not in ("own", "other"):
            return ToolResult(error=INVALID_KEPT, duration_ms=_elapsed(started))
        sources = _sources(raw.get("sources", []))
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
```

The repository has no ruff configuration (no `[tool.ruff]` in `pyproject.toml`, no `ruff.toml`, no ruff in `.pre-commit-config.yaml`, `.github/workflows/` or the gate), so ruff runs its default rules, which do not include import sorting: `conflict_id as conflict_id_of` stays where the block puts it (section 19, O5). Do not split it into a second import of the same module.

### Section 3: S2b1's test file (`tests/test_ad1427_s2b1_settle_and_retraction_rule.py`, 3 blocks; each keeps its line count, so S3's citation of this file's line 180 stays valid)

**P-X1** (`:403`). SEARCH:

```python
    (_settle("abc", action="hold"), INVALID_ACTION),
```

REPLACE:

```python
    (_settle("abc", action="Settle"), INVALID_ACTION),  # AD-1427 S2b2: "hold" is an action now; a case variant is not
```

**P-X2** (`:425`). SEARCH:

```python
        "extra", "empty", "hold", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
```

REPLACE:

```python
        "extra", "empty", "action-case", "action-list", "no-id", "id-none", "id-blank", "id-int", "id-65", "no-kept",
```

**P-X3** (`:777`, `:787`; two lines in one block). SEARCH:

```python
def test_the_description_states_the_mode_and_costs_at_most_260_tokens(mode: str, captain: bool) -> None:
```

REPLACE:

```python
def test_the_description_states_the_mode_and_costs_at_most_280_tokens(mode: str, captain: bool) -> None:
```

and SEARCH:

```python
    assert len(text) / 4 <= 260  # agent_working_memory.CHARS_PER_TOKEN
```

REPLACE:

```python
    assert len(text) / 4 <= 280  # agent_working_memory.CHARS_PER_TOKEN; AD-1427 S2b2 adds hold and list (265 measured)
```

### Section 4: the EventLog pair census (`tests/test_ad1195_eventlog_pair_freeze.py`, 1 block; `:95-97`)

**P-E1.** SEARCH:

```python
    # AD-1427 S2b1 (#2075): a belief-conflict settlement or refusal, through SETTLEMENT_CATEGORY and SETTLEMENT_EVENT.
    # Best effort: the settled entry in the agent's working memory keeps its sources.
    ('belief_revision', 'held_conflict_settle'),
```

REPLACE:

```python
    # AD-1427 S2b2 (#2075): a crew member's hold of a belief conflict, through SETTLEMENT_CATEGORY and HOLD_EVENT.
    # Best effort: the held entry in the agent's working memory is authoritative.
    ('belief_revision', 'held_conflict_hold'),
    # AD-1427 S2b1 (#2075): a belief-conflict settlement or refusal, through SETTLEMENT_CATEGORY and SETTLEMENT_EVENT.
    # Best effort: the settled entry in the agent's working memory keeps its sources.
    ('belief_revision', 'held_conflict_settle'),
```

The census resolves `HOLD_EVENT` because it is a module-level name bound once to a string literal (the file's docstring, `:12-13`); the write is `self._event_log.log(...)`, a receiver the census counts (`:40-42`).

### Section 5: the tests (`tests/test_ad1427_s2b2_hold_and_list_actions.py`, new file, full text)

Length of the longest list block (T10's premise; hand-derived, then measured by the oracle's probe c with the same result): line 1 = 1 + 12 + 2 + 64 + 9 + 120 + 12 + 120 + 15 + 64 = 419; line 2 = 16 + 16 x 128 + 15 x 2 = 2,094; line 3 = 2,095; block = 419 + 1 + 2,094 + 1 + 2,095 = 4,610. With the 59-character header: 4,670, so exactly one block fits under 6,000 and the second does not.

```python
"""AD-1427 S2b2 (#2075): the hold and list actions of the crew tool belief_conflicts.

Acceptance line 1 of #2075 through the agentic executor; the store's outcomes; the inputs; the permission of each
action; the operation counts; the list's bound at four times the store's size; the hold row and its failure; a hold,
list and settle chain across the retraction rule on real stores.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.action_accounting import CATEGORY as INTENDED_ACTIONS_CATEGORY
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.open_conflicts import (
    MAX_ENTRIES,
    MAX_SOURCE_ID_CHARS,
    MAX_SOURCE_IDS,
    ConflictClaim,
    ConflictState,
    OpenConflict,
    conflict_id,
)
from probos.cognitive.retraction_rule import HOLD_EVENT, SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, RetractionRule
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.protocols import EventLogQuerySpec
from probos.substrate.event_log import EventLog
from probos.tools.belief_conflicts_tool import (
    HOLD_FAILED,
    HOLD_LOG_NOT_WRITTEN,
    INVALID_ACTION,
    INVALID_CLAIM,
    INVALID_HOLD_SOURCES,
    INVALID_TOPIC,
    LIST_HEADER,
    MAX_LIST_CHARS,
    NO_AGENT,
    NO_HOLD_WRITE,
    NO_MEMORY,
    NO_READ,
    NONE_HELD,
    REFUSAL_NOT_LOGGED,
    STORE_FULL,
    TOOL_ID,
    UNKNOWN_PARAMETER,
    BeliefConflictsTool,
    list_text,
    register_belief_conflicts_tool,
)
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import is_caller_input_error
from probos.tools.registry import ToolRegistry
from probos.types import LLMResponse
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_ad1427_s2b1_settle_and_retraction_rule import BONES, CTX, MANUAL, PEER, _bare, _stores, _turn

READ_CTX = {"agent_id": BONES, "permission": "read"}
HOLD_TAKES = "action, topic, own_claim, other_claim, own_sources, other_sources"


def _hold(topic: Any = "coolant flow", own: Any = "42 litres a minute", other: Any = "38 litres a minute", **sources: Any) -> dict[str, Any]:
    """A hold call; ``own_sources`` and ``other_sources`` pass as given."""
    return {"action": "hold", "topic": topic, "own_claim": own, "other_claim": other, **sources}


def _tool(rule: RetractionRule) -> tuple[BeliefConflictsTool, AgentWorkingMemory, MagicMock]:
    """A tool over one agent (BONES) with an empty working memory that shows held conflicts."""
    memory = AgentWorkingMemory(show_held_conflicts=True)
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(id=BONES, sovereign_id="", working_memory=memory)
    return BeliefConflictsTool(agents=agents, rule=rule), memory, agents


@asynccontextmanager
async def _logged(tmp_path: Path) -> AsyncIterator[tuple[EventLog, RetractionRule]]:
    """A real EventLog and a rule (mode off) that writes to it."""
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        yield log, RetractionRule(
            mode="off", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
    finally:
        await log.stop()


# --- acceptance line 1 of #2075, through the agentic executor -----------------------------------------------------


class _HoldLLM:
    """One hold call (a contradicting figure with its source, the 2026-11-28 scenario), then a final answer."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments=_hold(other_sources=[f"record:{MANUAL}"]), id="hold-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="held", tokens_used=1, content_blocks=[TextBlock(text="held")])


async def test_an_agent_holds_a_contradicting_figure_with_its_source_and_is_shown_it_next_cycle(tmp_path: Path) -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _stores(tmp_path) as s:
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("off"))
            llm = _HoldLLM()
            outcome = await _turn(llm, runtime, BONES, "medical")
            memory = s.bones.working_memory
            (entry,) = memory.held_conflicts.held()
            shown = memory.render_context()
            restored = AgentWorkingMemory.from_dict(memory.to_dict()).held_conflicts.get(entry.conflict_id)
            rows = await s.log.query(category=SETTLEMENT_CATEGORY)
    finally:
        await permissions.stop()
    cid = entry.conflict_id
    offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
    assert offered[TOOL_ID].startswith("Hold, list or settle")
    assert offered[TOOL_ID].endswith("Settling is not available at present.")  # holding is not gated by the mode
    assert f"Holding [{cid}]" in llm.requests[1].prompt
    assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"
    assert (entry.topic, entry.own.value, entry.other.value) == ("coolant flow", "42 litres a minute", "38 litres a minute")
    assert (entry.own.source_ids, entry.other.source_ids) == ((), (f"record:{MANUAL}",))
    assert (entry.own.source_label, entry.other.source_label, entry.divergence_key) == ("unknown", "unknown", None)
    assert "Held belief conflicts" in shown and f"[{cid}] coolant flow" in shown  # what the next cycle's context shows
    assert restored is not None and restored.state is ConflictState.HELD
    assert restored.other.source_ids == (f"record:{MANUAL}",)  # through the AD-573 freeze and restore
    (row,) = rows
    assert (row["event"], row["agent_id"], row["detail"]) == (HOLD_EVENT, BONES, "hold added 0/1")
    assert row["data"] == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}


# --- list, and the store's outcomes ---------------------------------------------------------------------------------


async def test_list_shows_each_held_entry_with_its_sources_past_the_three_the_context_shows() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    for n in range(5):
        result = await tool.invoke(_hold(topic=f"coolant loop {n}", other_sources=[f"record:manuals/loop-{n}.md"]), CTX)
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN  # premise: this rule has no event log
    listed = await tool.invoke({"action": "list"}, READ_CTX)
    held = memory.held_conflicts.held()
    lines = listed.output.splitlines()
    assert lines[0] == LIST_HEADER and len(lines) == 1 + 3 * 5 and listed.metadata == {"held": 5}
    assert lines[1:4] == [
        f'[{held[0].conflict_id}] coolant loop 0: yours "42 litres a minute" vs other "38 litres a minute"; settles by: not named',
        "  your sources: none",
        "  other sources: record:manuals/loop-0.md",
    ]
    assert [line[1:13] for line in lines[1::3]] == [entry.conflict_id for entry in held]  # every one, oldest first
    assert "+ 2 more held" in memory.render_context()  # S1's render stops at three


async def test_holding_again_reports_what_the_store_did_and_list_shows_no_settled_entry() -> None:
    tool, memory, _agents = _tool(_bare("shadow"))
    first = await tool.invoke(_hold(), CTX)
    (entry,) = memory.held_conflicts.held()
    cid = entry.conflict_id
    again = await tool.invoke(_hold(own=" 42  litres a minute "), CTX)
    changed = await tool.invoke(_hold(other="40 litres a minute"), CTX)
    updated = memory.held_conflicts.get(cid)
    settled = await tool.invoke({"action": "settle", "conflict_id": cid, "kept": "own", "sources": []}, CTX)
    listed_after_settle = await tool.invoke({"action": "list"}, CTX)
    renewed = await tool.invoke(_hold(), CTX)
    calls = (first, again, changed, renewed)
    assert [call.output.splitlines()[0] for call in calls] == [
        f"Holding [{cid}]: both claims are kept in your working memory as a held belief conflict.",
        f"[{cid}] is already held with these two claims; nothing changed.",
        f"[{cid}] was already held for this topic and these sources; its two claims are now the ones given.",
        f"[{cid}] had been settled; it is held again with the claims given.",
    ]
    assert [call.metadata["outcome"] for call in calls] == ["added", "unchanged", "updated", "renewed"]
    assert (updated.other.value, updated.opened_at) == ("40 litres a minute", entry.opened_at)
    assert settled.output.startswith(f"Settled [{cid}] in favour of your claim")
    assert listed_after_settle.output == NONE_HELD
    assert memory.held_conflicts.get(cid).state is ConflictState.HELD and len(memory.held_conflicts) == 1


async def test_a_full_store_refuses_the_hold_changes_nothing_and_logs_the_refusal(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        for n in range(MAX_ENTRIES):
            assert (await tool.invoke(_hold(topic=f"loop {n}"), CTX)).metadata["outcome"] == "added"
        before = memory.held_conflicts.to_records()
        refused = await tool.invoke(_hold(topic="one more", other_sources=["record:a.md"]), CTX)
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert refused.error == STORE_FULL and is_caller_input_error(TOOL_ID, refused.error)
    assert memory.held_conflicts.to_records() == before
    assert len(rows) == MAX_ENTRIES + 1 and rows[0]["detail"] == "hold full 0/1"
    assert rows[0]["data"]["conflict_id"] == conflict_id(BONES, "one more", (), ("record:a.md",))


# --- inputs (rule e), refused before any working memory is read ----------------------------------------------------

_INPUTS = [
    pytest.param({**_hold(), "colour": 1}, UNKNOWN_PARAMETER, id="undeclared"),
    pytest.param({"action": "Hold"}, INVALID_ACTION, id="action-case"),
    pytest.param({"action": "delete"}, INVALID_ACTION, id="action-unknown"),
    pytest.param({"action": ""}, INVALID_ACTION, id="action-empty"),
    pytest.param({"action": None}, INVALID_ACTION, id="action-none"),
    pytest.param({"action": ["hold"]}, INVALID_ACTION, id="action-list"),
    pytest.param({**_hold(), "sources": ["record:x"]}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove sources.", id="hold-with-sources"),
    pytest.param({**_hold(), "kept": "own", "conflict_id": "abc"}, f"{TOOL_ID}_invalid: action hold takes {HOLD_TAKES}; remove conflict_id, kept.", id="hold-with-settle-params"),
    pytest.param({"action": "list", "topic": "t"}, f"{TOOL_ID}_invalid: action list takes action; remove topic.", id="list-with-topic"),
    pytest.param(
        {"action": "settle", "conflict_id": "abc", "kept": "own", "own_claim": "a"},
        f"{TOOL_ID}_invalid: action settle takes action, conflict_id, kept, sources; remove own_claim.", id="settle-with-claim",
    ),
    pytest.param({key: value for key, value in _hold().items() if key != "topic"}, INVALID_TOPIC, id="topic-missing"),
    pytest.param(_hold(topic=None), INVALID_TOPIC, id="topic-none"),
    pytest.param(_hold(topic=7), INVALID_TOPIC, id="topic-int"),
    pytest.param(_hold(topic=" \n\t "), INVALID_TOPIC, id="topic-blank"),
    pytest.param(_hold(topic="t" * 201), INVALID_TOPIC, id="topic-201"),
    pytest.param(_hold(own=None), INVALID_CLAIM, id="own-none"),
    pytest.param(_hold(own="   "), INVALID_CLAIM, id="own-blank"),
    pytest.param(_hold(other=42), INVALID_CLAIM, id="other-int"),
    pytest.param(_hold(other="x" * 301), INVALID_CLAIM, id="other-301"),
    pytest.param(_hold(own="Forty litres", other="forty  LITRES"), INVALID_CLAIM, id="claims-same-case"),
    pytest.param(_hold(own_sources="record:x"), INVALID_HOLD_SOURCES, id="own-sources-str"),
    pytest.param(_hold(other_sources=None), INVALID_HOLD_SOURCES, id="other-sources-none"),
    pytest.param(_hold(other_sources=[1]), INVALID_HOLD_SOURCES, id="source-int"),
    pytest.param(_hold(own_sources=["x" * 257]), INVALID_HOLD_SOURCES, id="source-257"),
    pytest.param(_hold(other_sources=[f"event:{n}" for n in range(17)]), INVALID_HOLD_SOURCES, id="17-sources"),
    pytest.param(_hold(other_sources=["record:a\nb"]), INVALID_HOLD_SOURCES, id="source-newline"),
]


@pytest.mark.parametrize(("params", "error"), _INPUTS)
async def test_a_bad_hold_or_list_input_is_refused_before_any_working_memory_is_read(params: dict[str, Any], error: str) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, CTX)
    assert result.error == error and is_caller_input_error(TOOL_ID, error) and agents.get.call_count == 0


@pytest.mark.parametrize(
    ("params", "context", "error"),
    [
        pytest.param(_hold(), READ_CTX, NO_HOLD_WRITE, id="hold-read"),
        pytest.param(_hold(), {"agent_id": BONES}, NO_HOLD_WRITE, id="hold-no-permission"),
        pytest.param(_hold(), None, NO_AGENT, id="hold-no-context"),
        pytest.param(_hold(), {"agent_id": "", "permission": "write"}, NO_AGENT, id="hold-blank-agent"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "observe"}, NO_READ, id="list-observe"),
        pytest.param({"action": "list"}, {"agent_id": BONES, "permission": "none"}, NO_READ, id="list-none"),
        pytest.param({"action": "list"}, {"agent_id": BONES}, NO_READ, id="list-no-permission"),
        pytest.param({"action": "list"}, {"agent_id": 7, "permission": "read"}, NO_AGENT, id="list-int-agent"),
    ],
)
async def test_hold_needs_write_and_list_needs_read_before_any_working_memory_is_read(
    params: dict[str, Any], context: Any, error: str,
) -> None:
    agents = MagicMock()
    result = await BeliefConflictsTool(agents=agents, rule=_bare("enforce")).invoke(params, context)
    assert result.error == error and agents.get.call_count == 0
    assert is_caller_input_error(TOOL_ID, error) is (error in (NO_HOLD_WRITE, NO_READ))


@pytest.mark.parametrize("permission", ["read", "write", "full"])
async def test_list_answers_at_read_write_and_full(permission: str) -> None:
    tool, _memory, agents = _tool(_bare("off"))
    await tool.invoke(_hold(), CTX)
    listed = await tool.invoke({"action": "list"}, {"agent_id": BONES, "permission": permission})
    assert listed.output.splitlines()[0] == LIST_HEADER and agents.get.call_count == 2


@pytest.mark.parametrize("params", [_hold(), {"action": "list"}], ids=["hold", "list"])
async def test_an_agent_without_a_working_memory_that_holds_conflicts_changes_nothing(params: dict[str, Any]) -> None:
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=None)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(params, CTX)
    assert result.error == NO_MEMORY and agents.get.call_count == 1


# --- bounds and counts (rules f, g) -------------------------------------------------------------------------------


async def test_a_hold_judges_nothing_reads_one_agent_and_writes_one_row_and_a_list_writes_none(tmp_path: Path) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, _memory, agents = _tool(rule)
        with patch.object(rule, "judge", AsyncMock()) as judge, patch.object(log, "log", wraps=log.log) as writes:
            held = await tool.invoke(_hold(own_sources=["record:a.md"], other_sources=["record:b.md", "record:c.md"]), CTX)
            hold_counts = (judge.await_count, agents.get.call_count, writes.await_count)
            listed = await tool.invoke({"action": "list"}, READ_CTX)
            list_counts = (agents.get.call_count - hold_counts[1], writes.await_count - hold_counts[2])
        rows = await log.query(category=SETTLEMENT_CATEGORY)
    assert held.error is None and listed.error is None
    assert hold_counts == (0, 1, 1) and list_counts == (1, 0)
    assert [row["detail"] for row in rows] == ["hold added 1/2"]


def _worst(n: int) -> OpenConflict:
    """An entry at every S1 bound: topic 200, values 300, settles_by 200, 16 distinct sources of 256 per claim."""
    sources = tuple(f"record:{n:03d}{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 12) for i in range(MAX_SOURCE_IDS))
    return OpenConflict(
        conflict_id=f"{n:012x}", topic="t" * 200,
        own=ConflictClaim("o" * 300, "unknown", sources), other=ConflictClaim("p" * 300, "unknown", sources[::-1]),
        settles_by="s" * 200, opened_at=float(n),
    )


def test_the_list_stops_at_its_bound_at_four_times_the_store_and_shows_the_first_entry() -> None:
    entries = [_worst(n) for n in range(4 * MAX_ENTRIES)]
    text = list_text(entries)
    lines = text.splitlines()
    shown = sum(1 for line in lines if line.startswith("["))
    assert lines[0] == LIST_HEADER and shown == 1  # the longest block fits once (section 6, Section 5)
    assert lines[-1] == f"+{len(entries) - shown} more held, not shown: this list stops at {MAX_LIST_CHARS} characters."
    assert len(text) - len(lines[-1]) - 1 <= MAX_LIST_CHARS
    listed = [part for line in lines if line.startswith("  ") for part in line.split(": ", 1)[1].split("; ")]
    assert len(listed) == 2 * MAX_SOURCE_IDS and all(len(part) == 128 and part.endswith("...") for part in listed)
    assert list_text([]) == NONE_HELD


async def test_the_largest_hold_is_accepted_whole() -> None:
    tool, memory, _agents = _tool(_bare("off"))
    sources = [f"record:{i:02d}" + "x" * (MAX_SOURCE_ID_CHARS - 9) for i in range(MAX_SOURCE_IDS)]
    result = await tool.invoke(
        _hold(topic="t" * 200, own="o" * 300, other="p" * 300, own_sources=sources, other_sources=sources[::-1]), CTX,
    )
    (entry,) = memory.held_conflicts.held()
    assert result.metadata["outcome"] == "added"
    assert (len(entry.topic), len(entry.own.value), entry.other.source_ids) == (200, 300, tuple(sources[::-1]))


# --- failure ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("full", [False, True], ids=["added", "full"])
async def test_a_hold_row_that_cannot_be_written_leaves_the_hold_and_says_only_what_holds(tmp_path: Path, full: bool) -> None:
    async with _logged(tmp_path) as (log, rule):
        tool, memory, _agents = _tool(rule)
        if full:
            for n in range(MAX_ENTRIES):
                await tool.invoke(_hold(topic=f"loop {n}"), CTX)
        with patch.object(log, "log", AsyncMock(side_effect=TimeoutError("busy"))):
            result = await tool.invoke(_hold(topic="the last"), CTX)
    if full:
        assert result.error.splitlines() == [STORE_FULL, REFUSAL_NOT_LOGGED] and len(memory.held_conflicts) == MAX_ENTRIES
    else:
        assert result.output.splitlines()[1] == HOLD_LOG_NOT_WRITTEN and len(memory.held_conflicts) == 1


async def test_a_hold_the_store_refuses_as_input_changes_nothing() -> None:
    memory = AgentWorkingMemory()
    agents = MagicMock()
    agents.get.return_value = SimpleNamespace(working_memory=memory)
    long_id = "a" * 300  # past S1's agent-id bound (open_conflicts.MAX_AGENT_ID_CHARS, 256)
    result = await BeliefConflictsTool(agents=agents, rule=_bare("off")).invoke(_hold(), {"agent_id": long_id, "permission": "write"})
    assert result.error == HOLD_FAILED and len(memory.held_conflicts) == 0


# --- the chain across the seam: hold, list, settle under the rule, on real stores (rule h) -------------------------


async def test_a_held_figure_is_listed_and_settled_on_a_counted_source_and_its_hold_row_is_no_source(tmp_path: Path) -> None:
    async with _stores(tmp_path) as s:
        divergence = s.hold()  # S2a's entry for the same agent
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("enforce"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        listed = await call({"action": "list"})
        (hold_row,) = [row for row in await s.rows() if row["event"] == HOLD_EVENT]
        on_row = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{hold_row['id']}"]})
        on_manual = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"record:{MANUAL}"]})
        events = [row["event"] for row in await s.rows()]
        mine = s.bones.working_memory.held_conflicts.get(cid)
        theirs = s.bones.working_memory.held_conflicts.get(divergence)
    assert cid != divergence
    assert f"[{divergence}] warp-core" in listed.output and f"  other sources: {PEER}" in listed.output  # S2a's path as stored
    assert f"[{cid}] coolant flow" in listed.output and f"  other sources: record:{MANUAL}" in listed.output
    assert on_row.error.splitlines()[1] == f"Sources: event:{hold_row['id']} -> settlement_row."
    assert on_manual.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."
    assert (mine.state, theirs.state) == (ConflictState.SETTLED, ConflictState.HELD)
    assert events == [HOLD_EVENT, SETTLEMENT_EVENT, SETTLEMENT_EVENT]


async def test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing(
    tmp_path: Path,
) -> None:
    async with _stores(tmp_path) as s:
        registry = ToolRegistry()
        assert register_belief_conflicts_tool(registry, enabled=True, agents=s.agents, rule=s.rule("shadow"))

        async def call(params: dict[str, Any]) -> Any:
            return await registry.check_and_invoke(BONES, TOOL_ID, params, agent_department="medical")

        held = await call(_hold(other_sources=[f"record:{MANUAL}"]))
        cid = held.metadata["conflict_id"]
        now = datetime.now(timezone.utc)
        batch = await s.log.query_governed(EventLogQuerySpec(  # what event_log_query hands an agent
            start_time=now - timedelta(hours=1), end_time=now + timedelta(minutes=1), category=SETTLEMENT_CATEGORY,
            event=HOLD_EVENT, correlation_id=None, agent_id=None, limit=10, order="oldest_first", aggregate="none"))
        # AD-541's recall cross-check reads the agent's newest row outside intended_actions (cognitive_agent.py:12527-12541)
        (newest,) = await s.log.query(agent_id=BONES, limit=1, exclude_category=INTENDED_ACTIONS_CATEGORY)
        settled = await call({"action": "settle", "conflict_id": cid, "kept": "other", "sources": [f"event:{newest['id']}"]})
        (settlement,) = [row for row in await s.rows() if row["event"] == SETTLEMENT_EVENT]
    (row,) = batch.rows
    assert (row.event, row.agent_id, row.detail, batch.truncated) == (HOLD_EVENT, BONES, "hold added 0/1", False)
    assert json.loads(json.dumps(row.data)) == {"conflict_id": cid, "outcome": "added", "own_sources": 0, "other_sources": 1}
    assert newest["event"] == HOLD_EVENT  # a hold row is read like any row of the agent (the rule's docstring)
    assert abs(datetime.fromisoformat(newest["timestamp"]).timestamp() - time.time()) < 120
    assert settled.output == f"Settled [{cid}] in favour of the other claim; sources recorded with it: 1."  # shadow applies
    assert (settlement["data"]["judgement"], settlement["data"]["counted"]) == ("no_counted_source", 0)
    assert settlement["data"]["sources"] == [[f"event:{newest['id']}", "event", "settlement_row"]]


# --- the surface an LLM agent reads --------------------------------------------------------------------------------


def test_the_schema_declares_each_action_s_parameters_and_stays_small() -> None:
    tool = BeliefConflictsTool(agents=MagicMock(), rule=_bare("enforce"))
    schema = tool.input_schema
    assert schema["required"] == ["action"] and schema["properties"]["action"]["enum"] == ["hold", "list", "settle"]
    assert set(schema["properties"]) == {
        "action", "topic", "own_claim", "other_claim", "own_sources", "other_sources", "conflict_id", "kept", "sources",
    }
    assert len(json.dumps(schema)) <= 1_000  # sent on each offered turn; 925 measured (the oracle, 2026-12-18)
    assert "Holding judges no source." in tool.description
```

**Counts (executed: `--collect-only` collected 52; the file ran 52 passed in the oracle):** 16 test functions, 52 cases (1 + 1 + 1 + 1 + 26 + 8 + 3 + 2 + 1 + 1 + 1 + 2 + 1 + 1 + 1 + 1). T16 is `test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing` (section 19, O2). Against the base `src` the file stops at collection (`ImportError: cannot import name 'HOLD_EVENT'`): red before.

### Section 6: trackers (P-T1, P-T2)

Each SEARCH is the heading and its blank line, and each REPLACE keeps it, so this entry lands above S2b1's (and above S3's if S3 is applied first: the anchors stay unique either way).

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1427 S2b2 (YYYY-MM-DD), #2075 -- a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`, behind the setting that is off.**
- **Change.** The tool `belief_conflicts` (`tools/belief_conflicts_tool.py`) gains the actions `hold` (the agent's claim and the contradicting claim, each with the sources the agent gives, held in its own working memory; no source is judged) and `list` (its held conflicts with their sources). Each hold call the store answers writes one event log row (category `belief_revision`, event `held_conflict_hold`) with the conflict id, the outcome and the number of sources of each claim; `cognitive/retraction_rule.py` gains `record_hold`, and a hold row cited as an event source reads `settlement_row`, as a settlement row does. Conditions: the module docstrings of both modules. Contract `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
- **The Captain sees.** Nothing while `belief_revision.open_conflicts_enabled` is false (the default). Armed, crew members in the six crew departments can hold and list in every retraction rule mode, and `/log belief_revision` in the shell lists hold rows, each with a detail such as "hold added 0/1", beside the settlement rows. Agents are not shown their episode ids, so `episode:` sources are pending slice 2b3.
- Tests `tests/test_ad1427_s2b2_hold_and_list_actions.py` (16 functions, 52 cases, new); pins updated in `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (an action name that is valid now; the description's bound, 260 to 280 tokens, 265 measured) and `tests/test_ad1195_eventlog_pair_freeze.py` (the new event log pair).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1427 S2b2 -- a crew member holds a contradicting claim and lists its held belief conflicts (YYYY-MM-DD, #2075)
- **Hold.** An agent holds its claim and the contradicting claim, each with the sources it gives, in its own working memory through `belief_conflicts` action `hold`. Nothing is judged at hold time: the retraction rule judges sources when the other claim is adopted (S2b1). Both claims carry the label `unknown`, because the agent names none. S1's identity, repeat and limit rules decide the outcome; at the limit the tool refuses. Conditions: the module docstring of `tools/belief_conflicts_tool.py`.
- **List.** The held conflicts with their sources, so an agent can cite them when it settles; the answer is bounded at 6,000 characters of entries. Read access is enough for list; hold and settle need write.
- **The hold row.** One event log row per hold call the store answers, in the settlement rows' category, so a hold row cited as an event source does not count. It carries counts and no claim value, topic or source text.
- **Episode ids: slice 2b3.** Agents are not shown episode ids (S2b1 section 19, item f), so `episode:` sources stay out of their reach in this slice; acceptance line 1 needs none, because a hold judges no source. Slice 2b3 shows the id of the agent's own recalled episodes behind a switch, with its token cost measured.
- **Rejected.** Agent-given source labels (an estimated 80 tokens on every offered turn for a label the rule never reads); a hold judged like a settlement; cutting an over-long topic or claim without saying so (refused instead); episode ids in recall in this slice (over the size guide; the recall renderers need their own byte-equal proof).

```

## 7. Checks and mutation table

**Rule (l): every value this slice adds or whose meaning changes, grepped in `tests/` and `src/` (2026-12-18, this tree):**

| Literal or value | Hits | Disposition |
|---|---|---|
| `"hold"` as an action of this tool | `test_ad1427_s2b1...:403` (`_settle("abc", action="hold")` expects `INVALID_ACTION`) | P-X1 changes it to a case variant; the old case moves to T5 (`hold-with-settle-params`) |
| `"list"` as an action | `{"action": "list"}` in five other tools' tests (`test_ad1213...`, `test_ad1228...` x2, `test_utility_agents.py`, `test_task_scheduler.py`, `test_note_taker_save.py`) | other tools; unaffected |
| `INVALID_ACTION`, `UNKNOWN_PARAMETER` (texts change) | `test_ad1427_s2b1...:53`, `:67`, `:401-404` (by constant); `test_ad1426_s4...`, `test_ad628i...`, `test_bf1015_s1...` import their own tools' constants | by constant: green; others unaffected |
| the description (grows) | `test_ad1427_s2b1...:777-787` (bound 260), `:704` (`endswith` enforce text) | P-X3 moves the bound to 280; `:704` unchanged and green (the mode text stays last) |
| `input_schema["required"]` (now `["action"]`) | no consumer reads `required` in `src/probos` (A5) | none |
| `held_conflict_hold`, `HOLD_EVENT`, `record_hold` | none (new) | P-E1 adds the pair |
| `belief_revision` category rows | `test_ad1427_s2b1...:177` (`s.rows()` by category), `:747` (`(row,) =` after one settle) | no S2b1 test calls `hold` through the tool, so neither sees a hold row; green |
| tool-id lists and counts (`_GATED_TOOL_IDS`, plan mode, effect tiers, agent-mode censuses) | `test_ad1156_plan_execute_mode.py:84` (`belief_conflicts` withheld) | the tool id and tool count do not change; the plan-mode withholding stays right (hold writes) |
| recall output (`[source \| verified]`) | `cognitive_agent.py:10866-10868` | not touched by this slice (no recall file in section 4) |
| *Oracle, rule (l) again (2026-12-18):* `belief_conflicts\|held_conflict_\|retraction_rule\|BeliefConflictsTool` in `tests/` outside the S2b files | `test_ad1152_agentic_correlation.py:381-383` and `test_ad1270e1_config_facade.py:1602` (config field values and counts), `test_ad1156...:84`, `test_ad1195...:97-100` | no config field changes: 1152 and 1270e1 unaffected; 1156 and 1195 ran green (209 with S1 and S2a) |
| the same literals in `src/` | `config_models/knowledge.py:454-456` (`open_conflicts_enabled`: "a crew member settles a conflict ..."), `:462-463` (`retraction_rule`: "off ... the tool settles nothing"), `retraction_rule.py:3`, `runtime.py:3798-3808`, `agentic_dispatch.py:159`, `:3733-3741` | each sentence stays true (settle is unchanged; hold and list are not gated by the mode); the config text does not name hold or list, left for 2b3, which may touch config for its switch (section 19, O7). The runtime and dispatch read only the tool id |
| a tool's description, schema or parameter names read by a census | `test_ad1179_parameter_vocabulary_guards.py`, `test_ad1205_fault_paths.py` (refuse_undeclared_params users); `test_ad1270b_architecture_fitness.py`, `test_layer_boundaries.py` (the new `probos.types` import in `tools/`) | ran green in the oracle: 310 and 66 |
| `belief_revision` alone | `test_bf952...`, `test_bf940...` x2, `test_ad1426_s1..s4`, `test_ad1391_s3b_r3...`, `test_ad1378_s0..s2` | the AD-1426 config section and its own rows; none imports the changed modules (Absence A2) or calls hold, so none sees a hold row; not run |

**Rule (i):** `test_ad1195_eventlog_pair_freeze.py` scans `src/probos` for `.log(` writes; this slice adds one write and P-E1 adds its pair. No other census test counts tools, modules or fields this slice changes: no tool, module, config field or store is added.

**Focused command** (after applying, and as the consolidated focused check on the frozen candidate; one process, `-n 0`; executed in the oracle as three runs: the new file 52 passed, S2b1's file 59 passed and 1 skipped (its symbolic-link case, `:557`, a host limit that predates this slice), the other four 209 passed; about 1.5 minutes in all):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1427_s2b2_hold_and_list_actions.py tests/test_ad1427_s2b1_settle_and_retraction_rule.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1427_s1_held_conflicts.py tests/test_ad1427_s2a_divergence_conflicts.py -n 0 -q --timeout=120
```

Why these six: the new file; the two files that import the changed modules (`Grep "belief_conflicts|BeliefConflictsTool|retraction_rule import|held_conflict_settle" tests` found three files: S2b1's, `test_ad1195`, `test_ad1156`); S1's and S2a's files, the store and the other writer this slice calls. No runtime, dispatch, config or recall file changes, so S2b1's 40-file runtime fence is not needed.

**Mutation table: the campaign of record** (2026-12-18, base tree `28809b7ff`; each mutant applied alone to the oracle tree, its killer's node id run alone, `--timeout=60`, then restored; **24 of 24 killed**, each by the killer named). Its identity is the five files of section 4 equal to this contract's blocks; the bridge denies hashing, so the orchestrator records their sha256 from `G:\tmp\arch-oracle-2075s2b2` (section 18, item 1). If the Builder's file differs: `belief_conflicts_tool.py` reruns M1 to M9, M11 to M21, M23, M24; `retraction_rule.py` reruns M10, M22; the new test file reruns all 24; the other two files rerun none.

| # | File and mutant | Killer |
|---|---|---|
| M1 | tool `_hold`: `_WRITE_GRANTS` -> `_READ_GRANTS` | T6 `[hold-read]` |
| M2 | tool `_list`: `_READ_GRANTS` -> `_WRITE_GRANTS` | T7 `[read]` |
| M3 | tool `_list`: the permission check removed | T6 `[list-observe]` |
| M4 | tool `_printable` returns `sources` unchecked | T5 `[source-newline]` |
| M5 | tool `_hold`: the casefolded-equal check removed | T5 `[claims-same-case]` |
| M6 | tool `_said`: `len(text) <= limit` -> `<` | T13 (`test_the_largest_hold_is_accepted_whole`) |
| M7 | tool `_said`: no collapse (`text = value`) | T5 `[topic-blank]` (passes the input checks and answers `NO_MEMORY` after one registry read, the test's agent being a `MagicMock`; O4) |
| M8 | tool `invoke`: the other-action check removed | T5 `[hold-with-sources]` |
| M9 | tool `_hold`: `record_hold` not called (`logged = False`) | T1, T4 |
| M10 | rule `record_hold`: `HOLD_EVENT` -> `SETTLEMENT_EVENT` | T1 (`row["event"]`), T14 (`events`) |
| M11 | tool `_hold`: FULL returns `output=` instead of `error=` | T4 |
| M12 | tool `_NO_LABEL = "direct"` | T1 |
| M13 | tool `_hold`: own and other sources swapped | T1 |
| M14 | tool `list_text`: the bound check removed | T10 |
| M15 | tool `_list`: `held()` -> every entry (`[memory.held_conflicts.get(r["conflict_id"]) for r in memory.held_conflicts.to_records()]`) | T3 (`listed_after_settle`) |
| M16 | tool `_hold`: `await self._rule.judge(agent_id, (agent_id,), other_sources)` before the hold | T9 |
| M17 | tool `_hold`: FULL's `cid = ""` | T4 |
| M18 | tool `_hold`: `HOLD_LOG_NOT_WRITTEN` never appended | T11 `[added]` |
| M19 | tool `_hold`: `except ValueError` removed | T12 (raises) |
| M20 | tool `_LIST_SOURCE = 256` | T10 |
| M21 | tool `invoke`: the `hold` and `list` branches swapped | T1, T2 |
| M22 | rule `_event_reason`: `rows[-1].get("category") == SETTLEMENT_CATEGORY` -> `rows[-1].get("event") == SETTLEMENT_EVENT` | T14 (`on_row`: a hold row would count), T16 (`counted` 1) |
| M23 | tool `list_text`: `reversed(entries)` | T2 |
| M24 | tool `_caller`: accepts `""` | T6 `[hold-blank-agent]` |

## 8. Phases (the orchestrator; checkpoint after each)

1. After the batch S1 + S2a + S2b1 merges, merge main into the branch (the base tree is `28809b7ff`).
2. Builder: section 6, Sections 1 to 5; the focused command; report counts and the measured description and schema lengths (T15, P-X3).
3. Section 6, Section 6 (trackers, the date substituted); the orchestrator runs `scripts/gen_ad_ledger.py`, then `--check`; the preflight; `git diff --check`.
4. Diff Reviewer (section 10); repair; commit (section 4).
5. Broad gate once, with S3 if batched (section 9); push; one PR (section 11).

## 9. Gate (main session only)

1. Merge main first; a base that moves after the gate invalidates it.
2. Run the focused command on the frozen candidate (with S3's focused command if batched, as one consolidated check).
3. `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label 2075-s2b2 --receipt logs/gates/2075-s2b2.receipt.json` (with S3: `--label 2075-s2b2-s3`). The preflight's nine checks: this slice changes the AD ledger (trackers, regenerated) and the compile set; it adds no config field (config reference, profiles and facade unchanged), no store (store registry unchanged), no seam (seam contracts unchanged); import origin and architecture fitness see one new import of `probos.types` in a `tools/` module that already imports `probos.cognitive` (expected green; the preflight itself is the orchestrator's, section 18; the oracle ran the architecture-fitness and layer-boundary tests: 66 passed).

## 10. Review (`git diff --cached`)

Brief the reviewer with these properties (the consumer that must accept the change is the agentic executor and the LLM agent that reads the tool's description and answers):

1. `_settle` is S2b1's `invoke` body (`:175-229` of the base) unchanged; the diff of those lines shows only the new `def` line, its docstring and the moved indentation level (none: both are method bodies at the same depth).
2. Every refusal of `hold` and `list` returns before `self._agents.get` is called, except `NO_MEMORY` (one call) and `STORE_FULL`/`HOLD_FAILED` (after the store is asked).
3. The hold row carries no text the agent wrote: the conflict id is S1's hash; the detail is the outcome and two counts.
4. A hold cannot make a source count: the hold row is in the settlement category (`retraction_rule.py:345`), and `hold` stores sources unjudged.
5. No file of the runtime, the dispatch offer, config, recall or the S1/S2a modules is in the diff.
6. Every public sentence added (both docstrings, the description, the messages, P-T1, P-T2, section 11) is no stronger than a cited line; the public-text scan finds no fix, clos or resolv substring and the tracker and PR text no ledger status word.
7. S2b1's test edits keep their line counts.

## 11. PR body

```markdown
#2075 (AD-1427 slice 2b2): a crew member holds a contradicting claim and lists its held belief conflicts through the crew tool `belief_conflicts`. Every setting stays off.

- `hold`: the agent's claim and the contradicting claim, each with the sources it gives, are held in its own working memory; no source is judged. One event log row per hold (category `belief_revision`, event `held_conflict_hold`, counts only).
- `list`: the agent's held conflicts with their sources, bounded at 6,000 characters.
- `settle` is unchanged. A hold row cited as an event source does not count.
- Conditions: the module docstrings of `tools/belief_conflicts_tool.py` and `cognitive/retraction_rule.py`. Contract: `prompts/ad-1427-s2b2-hold-and-list-actions.md`.
- Episode ids for agents are slice 2b3.

Tests: `tests/test_ad1427_s2b2_hold_and_list_actions.py` (16 functions, 52 cases); pins in the S2b1 test file and the EventLog pair census.

Refs #2075

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What this does not change

- The settle path, the retraction rule's judgement, its modes and its settlement row; the Captain field.
- Registration, the offer and its permission level, plan mode, effect tiers (the tool id is unchanged).
- Any recall path or renderer; AD-541's cross-check; the AD-1426 `corroboration_query` tool (it shows no episode id, `corroboration_tool.py:14`).
- S1's store, S2a's holder, the alert hold (S3), settlement by record or reader and the crash-safe freeze (S4), the HXI chat route's authentication (pre-existing; S2b1 packet decision 8).
- Config: no field; nothing in `config/system.yaml`; no flag armed.

## 13. Tracking

- `PROGRESS.md`, `DECISIONS.md` (Section 6); the ledger pair regenerated by `gen_ad_ledger.py`.
- #2075: after the merge the orchestrator records on the slicing comment that S2b2 is cut into S2b2 (hold and list) and 2b3 (episode ids), ticks S2b2, and records acceptance line 1 as met by T1 for a crew member's own hold.

## 14. Acceptance criteria

- An agent offered the tool holds a contradicting figure with its source through the agentic executor, and the entry is in its next render and survives the freeze and restore (T1).
- `list` shows every held entry with its sources past S1's three rendered lines, oldest first, bounded at 6,000 characters at four times the store's size (T2, T10).
- Repeats, changes, renewals and the full store behave as S1 decides, and the full store is refused unchanged (T3, T4).
- Each bad input, permission and missing memory is refused before any working memory is read (T5 to T8).
- A hold row cannot be cited as a counted source, in enforce or in shadow (T14, T16); it reads back through the governed query with counts only, and AD-541's cross-check reads it like any row of the agent (T16); a hold judges nothing (T9).
- The 52 new cases pass and every focused file stays green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-18, `2dab537d8`, tree `28809b7ff`; this worktree, detached and clean but for the read-only S3 contract copy)

```
git rev-parse HEAD HEAD^{tree}
  2dab537d8fa8157289dee8793872bead8a4119a6 / 28809b7ff23e3154cde02165c6921a1a6ea84325
read src/probos/tools/belief_conflicts_tool.py:1-255 (whole)
  37 TOOL_ID; 41 _WRITE_GRANTS; 44 UNKNOWN_PARAMETER; 45 INVALID_ACTION "action must be settle."; 74-87 _sources;
  119-139 description; 142-160 input_schema (required action, conflict_id, kept); 166-229 invoke; 232-255 register
read src/probos/cognitive/open_conflicts.py:1-433 (whole)
  48 MAX_ENTRIES = 20; 49 MAX_RENDERED = 3; 51 MAX_TOPIC_CHARS = 200; 52 MAX_VALUE_CHARS = 300; 55 MAX_AGENT_ID_CHARS = 256;
  56 MAX_SOURCE_IDS = 16; 57 MAX_SOURCE_ID_CHARS = 256; 59 MAX_CONFLICT_ID_CHARS = 64; 109 _label: "" -> "unknown";
  149-157 conflict_id (agent, topic, ids; values not hashed); 161-171 ConflictClaim; 219-224 HoldResult (entry None for FULL);
  302-349 hold (326-327 UNCHANGED, 328-333 UPDATED keeps opened_at, 338-341 RENEWED, 342-346 FULL); 373-388 render
read src/probos/cognitive/retraction_rule.py:1-235, 330-374
  39 "An event ... is not a settlement row"; 46-52 "The row" end and "Readers of the row"; 77-78 SETTLEMENT_*;
  213-230 RetractionRule.__init__ (self._event_log); 345 SETTLEMENT_ROW if rows[-1].get("category") == SETTLEMENT_CATEGORY;
  347-374 record (370 self._event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, agent_id, detail=, data=))
grep -n "async def log(" src/probos/substrate/event_log.py
  624-636: log(category, event, agent_id=None, agent_type=None, pool=None, detail=None, *, correlation_id, parent_event_id, data)
grep -n "async def query(" src/probos/substrate/event_log.py      872-879: query(category, agent_id, limit=100, *, exclude_category)
grep -n '"id": ' src/probos/substrate/event_log.py                305, 1215
read src/probos/cognitive/divergence_conflicts.py:1-189
  55 _VALUE; 82-83 _claim(... SHIP_RECORDS ..., (path,)) untagged path; 156-159 hold(..., settles_by=SETTLES_BY, divergence_key=)
grep -n "held_conflicts|show_held_conflicts|open_conflicts" src
  agent_working_memory.py:324 HeldConflicts(); 790-796 render_context section; 1021-1022 to_dict; 1113-1114 from_dict;
  runtime.py:3808 enabled=...open_conflicts_enabled; agentic_dispatch.py:3730; finalize.py:1215, 4794, 6872
read src/probos/tools/registry.py:470-501        495-500 ctx agent_id ... permission = held.value
read src/probos/tools/protocol.py:90-115, grep ToolPermission   36-40 NONE, OBSERVE, READ, WRITE, FULL; 97 _invalid:; 103 refused:
grep -n "def refuse_undeclared_params" -A25 src/probos/tools/protocol.py     196-221 (declared params; unknown keys refused)
read src/probos/tools/standing_interest_tool.py:132-166      158-159 list skips the write check
read src/probos/tools/executor.py:1140-1159                  1148-1154 tool row: agent_id, tool_id, parameter_names
read src/probos/cognitive/cognitive_agent.py:10825-10889     10866-10868 "[{source} | {verified}]" header; no id
read src/probos/cognitive/cognitive_agent.py:12440-12549     12495-12547 own-episode mem dicts: no id key
read src/probos/cognitive/cognitive_agent.py:12770-12822     12794-12815 AD-979d peer mems (secondhand, another agent's)
grep -n "recent_memories" src/probos                         cognitive_agent.py 6454, 6681, 9833, 9857, 10007, 10089, 11214, 11556, 11774, 11993, 12549, 12583; proactive.py:2252
read src/probos/proactive.py:2195-2254                       2229-2250 proactive mem dicts: no id key
grep -n "\.render_context\(" src/probos                      cognitive_agent.py 9671, 11178, 11515, 11710
grep -n "def format_refs|def _derive_ref_id|oracle_refs" src/probos   oracle_service.py:405, 968; sub_tasks/query.py:309-378, 474 only
grep -n "episode|Episode" src/probos/tools/corroboration_tool.py      14: "reads no episode text, episode id, ..."
grep -n "^class Episode|^    id: str" src/probos/types.py           693, 696: uuid4().hex (32 characters)
read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:35-225, 350-500, 649-787
  76 imports _NoToolLLM, _agentic_runtime; 78-79 BONES, CTX; 82 MANUAL; 81 PEER; 126 _bare; 146-193 _stores (rule, rows, hold);
  400-427 _REFUSED (403 action="hold"; 425 ids); 674-678 _turn; 704 endswith; 747 (row,) =; 777, 787 the 260 bound
read tests/test_ad1195_eventlog_pair_freeze.py:1-140        12-13 constant rule; 40-42 receivers; 95-97 S2b1 pair
grep -n "belief_conflicts" tests/test_ad1156_plan_execute_mode.py     84 withheld
grep "test_ad1427_s2b1" outside prompts/                    config-profiles.yaml:769 (a captain test, not renamed); PROGRESS.md:6
Glob tests/test_ad1427*                                     s1_held_conflicts, s2a_divergence_conflicts, s2b1_settle_and_retraction_rule
read D:\ProbOS-worktrees\draft-2075-s3\prompts\ad-1427-s3-alert-hold-for-held-conflicts.md:5, 18-67, headings
  files: bridge_alerts.py, divergence_conflicts.py, proactive.py, S1 contract, a new test file, PROGRESS.md, DECISIONS.md; 673 cites S2b1 test :180
read PROGRESS.md:1-6, DECISIONS.md:1-14                     anchors "# ProbOS Progress" + blank; "## Era V — Civilization (Phases 31-36)" + blank
(oracle, 2026-12-18, for T16)
grep -n "INTENDED_ACTIONS_CATEGORY" src/probos/cognitive/cognitive_agent.py   33: from probos.cognitive.action_accounting import CATEGORY as INTENDED_ACTIONS_CATEGORY
read src/probos/cognitive/cognitive_agent.py:12523-12545    event_log.query(agent_id=ep.agent_ids[0], limit=1, exclude_category=...); abs(evt_time - ep.timestamp) < 120
grep -n "async def query_governed" src/probos/substrate/event_log.py   967; protocols.py:110 class EventLogQuerySpec
read tests/test_ad1427_s2b1_settle_and_retraction_rule.py:531-541   the same EventLogQuerySpec call and row.data reading
grep -n "SETTLEMENT_ROW = |EVENT = \"event\"|no_counted_source" src/probos/cognitive/retraction_rule.py   118, 105, 150
grep "ruff" pyproject.toml .pre-commit-config.yaml .github/workflows/*.yml scripts/run_test_gate.py; Glob ruff.toml   no match
```

## 16. Absence Verified (2026-12-18 at `2dab537d8`)

```
CLAIM A1: no prompt path shows an agent its episode ids (so `episode:` stays uncitable in this slice)
RUN:   Grep "def format_refs|def _derive_ref_id|oracle_refs" src/probos; Grep '"episode_id":|"id": ep\.id|ep\.id' cognitive_agent.py;
       read the two own-episode builders (cognitive_agent.py:12495-12547, proactive.py:2229-2250) and the renderer (:10825-10889)
FOUND: format_refs is called by the oracle_refs query operation only (query.py:309-378, :474); cognitive_agent.py has no ep.id in a
       memory dict (the three hits are "verified" lines 12524, 12540, 12805); neither builder sets an id key; the renderer reads none
HOLDS: yes (agrees with S2b1 section 19, item f)

CLAIM A2: only three test files reference the tool or the rule module, so the focused command covers the tool's consumers in tests
RUN:   Grep "belief_conflicts|BeliefConflictsTool|retraction_rule import|held_conflict_settle" tests (files)
FOUND: test_ad1427_s2b1_settle_and_retraction_rule.py, test_ad1195_eventlog_pair_freeze.py, test_ad1156_plan_execute_mode.py
HOLDS: yes

CLAIM A3: no existing test expects "hold" to be refused as an action except S2b1's line 403
RUN:   Grep 'action="hold"|"action": "hold"|held_conflict_hold|INVALID_ACTION|UNKNOWN_PARAMETER' tests
FOUND: S2b1 :53, :67, :401-404 (403 is the one "hold"); the other UNKNOWN_PARAMETER hits are other tools' own constants
HOLDS: yes

CLAIM A4: the retraction rule never reads a claim's label (so `unknown` labels change no verdict)
RUN:   Grep "source_label|\.own\b|\.other\b" src/probos/cognitive/retraction_rule.py
FOUND: no match
HOLDS: yes

CLAIM A5: nothing in src reads a tool's input_schema "required" (so ["action"] changes no validation)
RUN:   Grep '\["required"\]|get\("required"|jsonschema' src/probos
FOUND: ontology/loader.py:227 (templates), executor.py:843 (a permission kwarg named required), mcp_workbench.py:30 (MCP workbench)
HOLDS: yes: none reads a native tool's schema "required"

CLAIM A6: S3 and S2b2 share no code file
RUN:   read S3's section 4 and section 6 headings (S3 contract :52-58, :68, :124, :158, :238, :268, :612)
FOUND: S3 changes bridge_alerts.py, divergence_conflicts.py, proactive.py, S1's contract, tests/test_ad1427_s3_alert_hold.py, PROGRESS.md, DECISIONS.md
HOLDS: yes: shared are PROGRESS.md, DECISIONS.md and the regenerated ledger pair
```

## 17. Prior Art and Blind Spots (date used: 2026-12-18)

**Internal.** `docs/research/crew-belief-consistency.md` (cited by S2b1 section 2: the 2026-11-28 failure) is the scenario `hold` serves. S2b1's sections 0, 17 and 19 settle the rule; S1's "Capacity" rule decides the full store.

**External (bounded: one search).** Letta (MemGPT) lets an agent edit its own core-memory blocks through tools (`core_memory_append`, `core_memory_replace`, newer `memory_replace`), each block with a character limit ([Letta memory blocks](https://docs.letta.com/guides/agents/memory-blocks), [Letta base tools](https://docs.letta.com/guides/agents/base-tools)); how it behaves at the limit was not confirmed from its docs (one low-authority tutorial says it trims). **Adopted:** the shape (the agent writes its own working memory through a tool, bounded). **Adapted:** at the bound ProbOS refuses and says so (S1's `FULL`; AD-1179's "an error is correctable, a wrong answer that looks right is not", `protocol.py:199-203`) rather than trimming. `docs/research/reference-projects.md`: Letta's row (2026-10-17, interval 180 days) is not overdue; overdue rows on 2026-12-18 (Hermes Agent, AgentSkills.io, MCP Apps) are not relevant to this slice: considered, deferred. No row update.

**Blind spots (named; each decided):**
1. **A crew hold can update S2a's entry.** Identity hashes agent, topic and source ids, not values (`open_conflicts.py:149-157`). A hold with S2a's exact topic and the two untagged notebook paths as sources replaces S2a's claim values (`UPDATED`); S2a's next scan sets them back (`UPDATED` again), and S3's hold lifts for that scan. Unlikely (agents write tagged `record:` sources, T14 shows the two entries apart) and harmless; not guarded.
2. **Agents may invent episode ids.** The description still names `episode:<id of one of your episodes>` (S2b1's text, kept) while agents are not shown ids (A1). An invented id reads `not_found` and the settlement row shows it. Slice 2b3 gives real ids.
3. **Hold rows in every agent's proactive context.** The ten newest rows' category and event are listed to every agent (`proactive.py:2337-2349`, S2b1 R3), so frequent holds take some of those ten slots; they carry no agent or data there.
4. **Repeated identical holds write a row each** (`unchanged`). Bounded by the executor's iteration limit per turn; a trial reading the rows should count distinct conflict ids.
5. **AD-541 corroboration.** A hold row corroborates a recalled episode within 120 s like any row (the rule's docstring states it); the executor's tool rows already do, so this adds no new kind. The allow-list stays a follow-up on #2075 (S2b1 section 20).
6. **`list` at read is not offered.** The offer checks WRITE (S2b1 P-D2); an agent restricted to read is not offered the tool, though `list` would answer it. Not changed: the offer is S2b1's and moving it would split one tool's offer by action.
7. **Citing one's own `tool_invoked` row as `event:`.** S2b1's rule counts any row outside the settlement category; an agent with `event_log_query` could cite the executor's row of its own call. Relevance is out of scope by design (S2b1 R5); noted for #2075's follow-up list, not this slice.

**Facts for slice 2b3 (named, not drafted):** show `episode:<id>` for the agent's own recalled episodes, in the header line next to `[source | verified]` (`cognitive_agent.py:10868`), set by the two own-episode builders (`:12495-12547`, `proactive.py:2229-2250`) and never by the AD-979d peer path (`:12794-12815`). Cost: `episode:` + 32 hex characters (`types.py:696`) = 40 characters, an estimated 10 tokens per recalled episode. Recommendation for its switch: none new if it shows ids while `open_conflicts_enabled` is true and `retraction_rule` is not off (ids serve settle alone); its own field only if the Captain wants it trialled apart. Narrower variant to weigh: ids only for episodes the rule could count (not a message, not secondhand), which also covers Captain-labelled direct messages. It must prove flag-off byte equality through `_format_memory_section` for every caller (`:6457`, `:6684`, `:11227`, `:11568`, `:11777`) and the proactive path, and it builds after S3 (S3 changes `proactive.py`).

## 18. Oracle: executed 2026-12-18 (commands, then results)

Oracle tree `G:\tmp\arch-oracle-2075s2b2` (the orchestrator makes it at `2dab537d8`, or at main after the batch merge with the same tree); probe directory `G:\tmp\arch-probe-2075s2b2`. **One pytest process at a time**; command form: `d:/ProbOS/.venv/Scripts/pytest.exe <targets> -o pythonpath=G:/tmp/arch-oracle-2075s2b2/src -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-2075s2b2 --timeout=120`, targets by absolute path. Estimated times are for this host when no gate runs.

**Results (executed 2026-12-18; each item in the order above; command form as stated, plus `-c G:/tmp/arch-oracle-2075s2b2/pyproject.toml` for the probe file outside the tree):**

1. **Applied.** P-RR1 to P-RR4, P-X1 to P-X3 and P-E1 each matched exactly once (applied with an exact-match edit that refuses a SEARCH matching zero or several times); the tool module and the new test file written from their fenced blocks. The tree's final state is S1 + S2a + S2b1 + S2b2, every S2b2 file equal to its block after O1 to O3 (S2b3 anchors on it). sha256: **not taken, the bridge denies hashing** (the orchestrator records it, below).
2. **Collection:** 52 (after O2; 51 before T16 was added).
3. **The new file:** 52 passed (about 20 s; 51 passed before O2). Red before: against the base `src` (this worktree, clean at `2dab537d8`) the file stops at collection, `ImportError: cannot import name 'HOLD_EVENT'`.
4. **S2b1's file with P-X1 to P-X3:** 59 passed, 1 skipped (`:557`, the host cannot create a symbolic link; predates this slice), 50 s.
5. **Census and neighbours:** `test_ad1195`, `test_ad1156`, S1's and S2a's files 209 passed (14 s); beyond the floor (rule l): `test_ad1270b_architecture_fitness.py` + `test_layer_boundaries.py` 66 passed; `test_ad1179_parameter_vocabulary_guards.py` + `test_ad1205_fault_paths.py` 310 passed.
6. **Probes** (`G:\tmp\arch-probe-2075s2b2\test_probe_s2b2.py`, 3 passed): (a) description 938 / 971 (off, Captain false / true), 976 / 1,009 (shadow), 1,027 / 1,060 (enforce): at most 265.0 tokens, under the 280 pin; (b) schema 925 (O1); (c) one worst entry 4,670 with the header, block 4,610 (lines 419, 2,094, 2,095), 80 worst entries 4,732 ending `+79 more held, not shown: this list stops at 6000 characters.`; (d) `query_governed` returns the hold row as event `held_conflict_hold`, detail `hold added 0/1`, data `{"conflict_id", "other_sources": 1, "outcome": "added", "own_sources": 0}`, not truncated; the AD-541 query (`agent_id`, `limit=1`, `exclude_category` intended_actions) returns it as the agent's newest row, 0.016 s old; the list answer of one entry is 200 characters.
7. **Mutation campaign of record:** 24 of 24 killed (section 7). Each killer ran alone in 1.6 to 13 s.
8. **Public-text scan:** no `fix`, `clos` or `resolv` in the two modules, the new test file or S2b1's changed lines; no ledger status word as a word in P-T1, P-T2 or section 11 (the scan's hits are in this contract's own process text: sections 4, 6 Section 4, 10, 17, 18).
9. **Final state:** after the campaign a grep for every mutant's text found none; the last runs of items 3 and 4 were on the restored files.

**The orchestrator, in the real build (the bridge denies these):**
- After the Builder: the focused command (section 7), one process.
- `Get-FileHash -Algorithm SHA256` of the five files of section 4 in the build tree and in `G:\tmp\arch-oracle-2075s2b2`; equal means the campaign of record holds, otherwise rerun the mutants section 7 names for that file.
- `ruff check` on the five files with whichever ruff the orchestrator has (none is installed in `d:/ProbOS/.venv/Scripts`, Glob `ruff*.exe`: no match; default rules, O5); `git diff --check`.
- After P-T1 and P-T2: `scripts/gen_ad_ledger.py`, then `scripts/gen_ad_ledger.py --check`; then the nine-check preflight. No test in the focused command reads `PROGRESS.md`, `DECISIONS.md`, the ledger pair, `config/system.yaml` or the profiles manifest (Grep of the six files: no match), so the focused command reports the same before and after the tracker commit; only `--check` and the preflight's ledger check read them (red until the ledger pair is regenerated, green after).
- No config regeneration: no field changes, so `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `check_config_profiles.py` are not needed.

## 19. Not verified in this call, and decisions

**Not executed by the oracle (and why):** the sha256 of the five files (the bridge denies hashing); ruff, `git diff --check`, the ledger regeneration and the preflight (the bridge denies those executables; section 18 gives the commands); the diff's exact changed-line count (`git -C` is denied; *estimated* about 730 from line counts). S2b1's schema length before this slice (not needed by any pin).

**Revision notes (the oracle's corrections; each changed block was re-run green):**
- **O1. Schema length.** Measured 925 characters, not the estimated 1,020. T15's pin moves from 1,200 to 1,000 (its comment says 925 measured); section 3's token bullet states the measured numbers.
- **O2. T16 added** (task item 3: the chain on real stores had no shadow settle, no `query_governed` read-back and no AD-541 check). `test_a_hold_row_reads_back_through_the_governed_query_and_a_shadow_settlement_on_it_counts_nothing`: a hold through the registry, its row through `query_governed` (counts only, not truncated), the AD-541 query returning it within 120 s (the documented behaviour; an allow-list is the follow-up on #2075), and a shadow settle citing it that applies with the source read `settlement_row` and `counted` 0. Four imports added (`time`, `datetime`, `INTENDED_ACTIONS_CATEGORY`, `EventLogQuerySpec`). Counts 15/51 move to 16/52 in the header, section 6 Section 5, P-T1, sections 11 and 14. It also kills M22.
- **O3. P-X3's comment** says 265 measured, not estimated.
- **O4. M7's path.** The mutant answers `NO_MEMORY` after one registry read, not `HOLD_FAILED`: killed by the same test, table text corrected.
- **O5. Import order.** The repository configures no ruff and runs none in pre-commit, CI or the gate, so ruff's defaults apply (no isort rule) and `conflict_id as conflict_id_of` stays where it is; the note after Section 2's block is replaced.
- **O6. Size.** The tool is 462 lines (estimated 390) and the new test file 437 (estimated 340), about 730 changed lines against the 600-line guide. It stays one milestone: 437 of those lines are one test file, the code diff is under 300 lines, and cutting the tests from the code would break the rule that a change and its tests land together.
- **O7. Config text (rule l, considered, not changed).** `config_models/knowledge.py:454-456` and `:462-463` describe settle only. Each sentence stays true; naming hold and list there would put a config file and the config reference regeneration in this slice. Recorded for 2b3, which may add its switch there.
- Unchanged by measurement: the description (1,060 characters, 265.0 tokens, as hand-counted), the longest list block (4,610 / 4,670), the mutation killers other than M7's path and M22's second killer.

**Needs the Captain: nothing in this slice.** No security, governance or audit control changes: hold and list act on the caller's own working memory, under the write and read permissions the registry stamps; every hold is logged; the rule and its modes are unchanged. The pending Captain decision on `captain_counts_as_source` (S2b1 section 19) is unchanged; it becomes effective in practice with slice 2b3.
