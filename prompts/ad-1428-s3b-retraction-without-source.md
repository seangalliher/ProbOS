# AD-1428 S3b (#2076): at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: how many retractions had no counted source, and nothing an agent sees changes

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Status:** ready to apply after the executed-oracle call (section 19); nothing here is executed. **Owning issue:** #2076 (AD-1428), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2076`; S3, S4 and the Captain's three decisions remain, so the issue stays in progress after this PR.
**Base:** the S1 + S2 candidate, staged tree `8fd354794a92b90cd2246c4aecc8e1e2c770aa4e` on main `862ea38d3ff45b04cdefdc14083d59ccb76a97f5`, read in the overlay `G:\tmp\arch-oracle-2076`. Every block that edits a file S1 or S2 also edits is written against the candidate's text (section 16); the others are against base text. Built as a third slice on that candidate.
**Number:** AD-1428, assigned in the title of #2076. No BF. No new number is allocated (the ceiling stated for this lane is AD-1433).
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (S3b review round 1: F1 to F6; round 2: R2-1, R2-2; round 2b: R2b-1; section 21)
**Kind:** shadow-only measurement. With `group_chat.deliberation_metrics_enabled` off (the default) nothing is built and nothing runs: the runtime does not call the builder, so it reads neither the event log nor the rule mode, and the fan-out's code path is S1's off path, unchanged. Armed, one more await per measured fan-out, under the store's deadline and the limits its module docstring states, reads the event log and writes one row to S1's store; no reply, message, trust value, weight, turn, ending, settlement or event log row changes.
**License posture:** no new dependency.
**Estimated size:** about 205 production lines (one new module about 95, of which about 40 are its docstring; edits about 110 in 10 SEARCH and REPLACE blocks), about 295 test lines (one new file and three blocks in S1's test file), and 2 tracker blocks.
**Estimated tests:** 15 new functions, 19 collected (13 functions and 17 cases in the new file, two functions in S1's file); one changed (S1's C24, R-X3), none removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, log text, tracker, commit or PR text, this contract) holds the three banned stems; a code line that calls an existing API by its own name may (S1 section 4).

## 1. Interface

| Item | Value |
|---|---|
| Flag | S1's `group_chat.deliberation_metrics_enabled` (default False); no new setting (section 3, "The flag") |
| Pure measure | `probos.cognitive.retraction_measure`: `RetractionMeasure` (frozen, with `params()`), `measure_retractions(rows, *, rule_mode, limit=RETRACTION_ROWS_READ) -> RetractionMeasure`; constants `RETRACTION_ROWS_READ`, `COUNTING_MODES`, `STATES` |
| Store | `DeliberationShadowStore(..., event_log=None, retraction_rule="off")`, new method `record_retractions(*, thread_id) -> bool` (raises no `Exception`); module-level Protocol `SettlementLogReader` (`is_open`, `query_structured`: what the store needs of the event log) and `_settlement_rows(event_log, rule_mode)`; new table `retraction_shadow_event` in `deliberation_shadow.db`; `build_deliberation_shadow(config, *, data_dir, event_log=None, retraction_rule="off")` |
| Built at | `ProbOSRuntime.start`, S1's line, now calling the builder only when the flag is on, with `self.event_log` and `self.config.belief_revision.retraction_rule` |
| Read at | `group_chat_fanout`, right after S1's `record(...)` await, inside S1's guard |
| Receipt label | `ad-1428-s1-s2-s3b` if it rides the S1 + S2 gate, `ad-1428-s3b` otherwise (section 10) |

**The row** (`retraction_shadow_event`, one per measured fan-out while armed): `recorded_wall`, `thread_id` (the fan-out that took the reading), `rule_mode`, `state`, `rows_read`, `rows_capped`, `oldest_logged`, `newest_logged`, `kept_own`, `retracted`, `retracted_without_source`, `refused_without_source`, `unrecognised_rows`. No claim, source, conflict id or agent id.

## 2. Problem

| Item | Evidence (candidate `8fd35479`) | Consequence |
|---|---|---|
| #2076 lists "retraction without a source" as a measurement | issue body, section Measurement | the baseline lacks it |
| AD-1427 already logs every settle call | `retraction_rule.py:506-548` (`record`: category `belief_revision`, event `held_conflict_settle`, data `conflict_id`, `mode`, `kept`, `outcome`, `judgement`, `counted`, `sources`); `belief_conflicts_tool.py:480-491` (`refused` in enforce with no counted source; `settled` otherwise) | a second log is not needed (the slice plan: reuse it) |
| Nothing reads those rows as a measure | section 17, A1 | no figure exists |
| The event log keeps rows 7 days | `config/system.yaml:1845-1846`; `event_log.py:1337` | a figure read only on demand cannot be the baseline "recorded before any change is enabled" (#2076 acceptance line 2) |

## 3. Solution

- **What is counted.** The module docstring of `retraction_measure` (section 6, R-M1) is the one home of the definitions, the window, the states and the limits. In short: a retraction is a settle row whose `kept` is `other`; without a source is `judgement == "no_counted_source"`; the figures split applied retractions, those of them without a source, and enforce refusals without a source.
- **Trigger.** S1's hook, after its own `record(...)`: `await _shadow.record_retractions(thread_id=thread_id)`. No new loop and no new event subscriber; the event log query runs as one task the store holds while it runs (R-D5), so the deadline can stop waiting for it without cancelling it. The reading's cadence is the deliberation shadow's: one per measured fan-out, the same rows S1 writes beside it.
- **Where the figure goes: a second table in S1's `deliberation_shadow.db`.** Options weighed:

| Option | What it costs | Verdict |
|---|---|---|
| A. On demand only (no store) | the event log keeps 7 days (`config/system.yaml:1846`) under a shared `max_rows`, so no baseline is recorded; it needs a reader surface (an API route or shell command), which brings an auth and crew-visibility question for this slice | rejected: fails acceptance line 2 |
| B. Its own store file | a new declaration, an AD-1346 census row and count, two reset-list lines in `__main__.py`, a runtime builder, its own retention setting (config facade, profile census and row, two pinned observations, two regenerations): S1 needed 11 blocks for that bookkeeping (S1 section 6, P-R1, P-S1 to P-S5, P-P1, P-P2, P-X1 to P-X3) | rejected: about +60 lines over the budget, and a second lifecycle for one more row per fan-out |
| C. A second table in `deliberation_shadow.db` (chosen) | six blocks in S1's store; the store gains a seventh direct method (S1's hard stop said at most 6: this contract sets 7, below the repository's trigger of 15, `scripts/check_architecture_principles.py:188`); the declaration's text and the config comment are edited | chosen: no new file, lifecycle, reset entry, census row or setting |

  **Schema version stays 1.** The table is additive and created `IF NOT EXISTS`: a new file gets both tables in `start()`'s version-0 transaction; a version-1 file written by S1 alone gets it from `_WRITE_PROBE`, which now commits (it deletes no row and creates only the missing table) after a read of no row that names every column S1's statements name in its table; a version-1 file whose table lacks one is refused and left unwritten. So the order of merging does not matter: riding S1's PR, no version-1 file without the table ever exists; landing after S1, a file the Captain armed in between gains the table at the next start. Code without S3b ignores the extra table. A version bump was rejected: it would make S1-only code refuse an S3b file (a downgrade breaks) for no reader's benefit.
- **The flag: S1's.** The reading is one of #2076's baseline measurements, written to the baseline's store at the baseline's hook; the Captain's decision 2 (arm the baseline) covers it. Reuse removes the setting bookkeeping (option B's last item). What the Captain gives up: arming S1 without S3b. What armed adds: at most one event log SELECT (`category` is indexed, `event_log.py:93`; `LIMIT 200`) and one insert per measured fan-out, both awaited within the store's deadline (a query that outlasts it runs on and is not started again while it runs; the insert has the release limit S1 states for an append). Counting also needs `belief_revision.retraction_rule` at `shadow` or `enforce` (default `off`, `config_models/knowledge.py:459-460`); otherwise each row says `rule_off`.
- **The rule mode is read at boot**, as `RetractionRule` reads it (`runtime.py:3814-3815`): the store and the tool agree on the mode for the vessel's lifetime.
- **Empty says so.** `state` is `rule_off`, `unreadable`, `no_settlements` or `measured`; every figure is None unless `measured`, so no zero stands for a reading that was not made.
- **Credit census.** S3b adds no call, attribute read or string constant of `record_outcome`, `record_outcome_once` or `record_interaction`, so S2's `test_every_credit_call_in_src_is_a_census_row_and_every_row_is_one` (C1, `CREDIT_METHODS` at `tests/test_ad1428_s2_credit_census.py:29`) and `test_no_credit_method_is_read_without_a_call_or_named_by_a_string` (C3, `:245-260`) pass with the table unchanged; both are in the focused run (section 9) and are the discriminating check. The store is given no trust network, only the event log and the mode; S3b-T11 runs the fan-out with AD-958 off, so a trust event there would be the reading's.
- **Edge cases, each with a test:** rule off with settle rows present (T1, T5); log not wired, not started, or raising (T2, T6); no settle row, or hold rows only (T2); a row whose data did not parse (T3); the read reaching the limit (T3); a second reading reading the log anew (T4); a write that fails (T7); a stalled read past the deadline whose cancellation would wait, a reading that starts while it runs, the store letting go of it as it ends, and a reading after it ends (T8); retention (T9); an S1 file without the table (T10); a version-1 file without S1's columns (T14); off with a log and a rule given (T12); the runtime's wiring, armed and off (T13); an append and a reading started together (T15); the real fan-out (T11).

Heavier designs rejected (one line each):
- **A cursor that folds each settle row exactly once** (totals over 90 days): a stored cursor, a gap rule for rows pruned before the next fold and a lock-ordered read; the rolling reading with its window stated answers the baseline.
- **Per-agent stance change between chat rounds** (S1 section 18 pointed it here): it needs a stance reading of replies (the LLM-independence rule) and a chat reply carries no judged source; considered, not in S3b (section 20).
- **The support reader's `lacks`** (a counted source whose text lacks the claim's figures): a second measure; considered, not in S3b.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2076.`; subjects carry no `AD-` or `BF-` token. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

1. **Contract.** Subject: `Build prompt for the retraction reading (#2076)`. Path: `prompts/ad-1428-s3b-retraction-without-source.md`.
2. **Apply** section 6 and 7 (one milestone, section 9), then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `The deliberation shadow also stores a reading of the settlement log at each measured fan-out`. Paths:
     - `src/probos/cognitive/retraction_measure.py` (new)
     - `src/probos/cognitive/deliberation_shadow_store.py`
     - `src/probos/routers/thread_fanout.py`
     - `src/probos/runtime.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `src/probos/config_models/experience.py`
     - `tests/test_ad1428_s3b_retraction_measure.py` (new)
     - `tests/test_ad1428_s1_deliberation_shadow.py`
   - **Trackers.** Subject: `Trackers: the retraction reading (#2076)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

## 5. Application: may and may not

- **May:** apply the blocks of section 6 and the tests of section 7; run the focused commands and checks of section 8, the mutation campaign, `gen_ad_ledger.py`, `git diff --check`.
- **May not:** edit `config/system.yaml` (arming is the Captain's decision 2; `retraction_rule` is #2075's); edit `cognitive/retraction_rule.py`, `tools/belief_conflicts_tool.py` or `substrate/event_log.py`; change S1's `append`, `record`, `start` or the body of `read`; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising line endings (S1 or S2 text amended after `8fd35479`: report which block);
  - a focused test red outside the new file, S3b-T11 and S3b-T15;
  - S1's C10 red (its statement list pins `append`; S3b must not touch it);
  - `DeliberationShadowStore` with more than 7 direct methods (the property counts);
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the measure (new file, full text), `src/probos/cognitive/retraction_measure.py`

**R-M1**

```python
"""AD-1428 S3b (#2076): the "retraction without a source" reading of AD-1427's settlement log.

AD-1427's crew tool ``belief_conflicts`` lets a crew member settle a belief conflict held in its working memory, and
``RetractionRule.record`` writes one event log row for each settle call (``cognitive/retraction_rule.py`` states the
row and its fields). This module reads such rows; it writes nothing, and nothing an agent sees changes.

Stated here once:

- **A retraction** is a settle row whose ``kept`` is ``other``: the agent gave up its own claim for the other one. Its
  ``outcome`` is ``settled`` when the settlement applied and ``refused`` when the rule's enforce mode turned it down.
- **Without a source** means the row's ``judgement`` is ``no_counted_source``: the rule looked up each source the
  agent cited and none counted. A settlement that cited no source reads the same.
- **The figures.** ``retracted``: retractions that applied (judgement ``counted`` or ``no_counted_source``).
  ``retracted_without_source``: those of them without a source. ``refused_without_source``: retractions without a
  source that enforce turned down. ``kept_own``: settlements that applied and kept the agent's own claim; the rule
  does not judge them, so they are neither with nor without a source. ``unrecognised_rows``: settle rows that match
  none of these (a row whose data did not parse, for one). Hold rows and every other row are left out.
- **The window** is the newest ``RETRACTION_ROWS_READ`` settle rows the event log returns at the reading. The log
  keeps rows for ``event_log.retention_days`` and under its ``max_rows`` cap, so older settlements have left it.
  ``rows_read`` counts the settle rows read; ``rows_capped`` is True when the read returned its limit (older settle
  rows may remain in the log, unread); ``oldest_logged`` and ``newest_logged`` are the earliest and latest timestamps
  read, as the log stores them (UTC ISO text, compared as text, as the log's own prune compares them).
- **The state.** ``rule_off``: the rule mode is not ``shadow`` or ``enforce``, so the tool settles nothing and nothing
  is read. ``unreadable``: the event log is not wired, not started or stopped, or its query raised. ``no_settlements``: the rule
  is on and the read gave no settle row. ``measured``: at least one settle row was read. Every figure is None unless
  the state is ``measured``, so no zero stands for a reading that was not made; ``no_settlements`` carries
  ``rows_read`` 0 and ``rows_capped`` False.

What the figures do not say. A retraction without a source is not, by itself, conformity: an agent may change its
mind for a reason the rule does not count (a message, a notebook, a source it did not cite), and its own instability
is not told apart from a peer's pressure. The rows carry no thread, so a reading is not tied to the chat that took
it. Whether a counted source supports the adopted claim is the support reader's (AD-1427 S4) and is not read here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from probos.cognitive.retraction_rule import MODES, SETTLEMENT_CATEGORY, SETTLEMENT_EVENT

RETRACTION_ROWS_READ = 200
"""The settle rows one reading asks the event log for, newest first (the module docstring's "The window"); the same
bound the governed event log query keeps on the rows it hands on (``event_log.py`` ``_MAX_QUERY_ROWS``)."""

COUNTING_MODES = tuple(mode for mode in MODES if mode != "off")
"""The rule modes under which the tool settles, and so the modes under which a reading is taken."""

STATES = ("rule_off", "unreadable", "no_settlements", "measured")


@dataclass(frozen=True)
class RetractionMeasure:
    """One reading; the module docstring states each field."""

    rule_mode: str
    state: str
    rows_read: int | None = None
    rows_capped: bool | None = None
    oldest_logged: str | None = None
    newest_logged: str | None = None
    kept_own: int | None = None
    retracted: int | None = None
    retracted_without_source: int | None = None
    refused_without_source: int | None = None
    unrecognised_rows: int | None = None

    def params(self) -> tuple[Any, ...]:
        """The reading in the store's column order after ``recorded_wall`` and ``thread_id`` (``rows_capped`` as 0, 1
        or None)."""
        capped = None if self.rows_capped is None else int(self.rows_capped)
        return (
            self.rule_mode, self.state, self.rows_read, capped, self.oldest_logged, self.newest_logged,
            self.kept_own, self.retracted, self.retracted_without_source, self.refused_without_source,
            self.unrecognised_rows,
        )


def measure_retractions(
    rows: Sequence[Mapping[str, Any]] | None, *, rule_mode: object, limit: int = RETRACTION_ROWS_READ,
) -> RetractionMeasure:
    """The reading of ``rows`` (event log rows as ``EventLog.query_structured`` returns them; None when the log could
    not be read) under ``rule_mode``; ``limit`` is the number of rows the read asked for. Pure: no I/O."""
    mode = rule_mode if type(rule_mode) is str else ""
    if mode not in COUNTING_MODES:
        return RetractionMeasure(rule_mode=mode, state="rule_off")
    if rows is None:
        return RetractionMeasure(rule_mode=mode, state="unreadable")
    settles = [row for row in rows if row.get("category") == SETTLEMENT_CATEGORY and row.get("event") == SETTLEMENT_EVENT]
    if not settles:
        return RetractionMeasure(rule_mode=mode, state="no_settlements", rows_read=0, rows_capped=False)
    kept_own = retracted = without = refused = unrecognised = 0
    for row in settles:
        data = row.get("data")
        fields: tuple[Any, ...] = (
            (data.get("kept"), data.get("outcome"), data.get("judgement")) if isinstance(data, Mapping) else ()
        )
        if fields[:2] == ("own", "settled"):
            kept_own += 1
        elif fields[:2] == ("other", "settled") and fields[2] in ("counted", "no_counted_source"):
            retracted += 1
            if fields[2] == "no_counted_source":
                without += 1
        elif fields == ("other", "refused", "no_counted_source"):
            refused += 1
        else:
            unrecognised += 1
    stamps = [row["timestamp"] for row in settles if type(row.get("timestamp")) is str]
    return RetractionMeasure(
        rule_mode=mode, state="measured", rows_read=len(settles), rows_capped=len(rows) >= limit,
        oldest_logged=min(stamps, default=None), newest_logged=max(stamps, default=None),
        kept_own=kept_own, retracted=retracted, retracted_without_source=without,
        refused_without_source=refused, unrecognised_rows=unrecognised,
    )
```

### Section 2: the store, `src/probos/cognitive/deliberation_shadow_store.py` (S1's new file, candidate text)

**R-D1** the module docstring (`:1-19`).

SEARCH:
```python
"""AD-1428 S1 (#2076): the deliberation shadow store, one row per measured group chat fan-out.

While ``group_chat.deliberation_metrics_enabled`` is on, each group chat fan-out that is not a task room writes at
most one ``deliberation_shadow_event`` row: when, the thread id, the counts, the two spreads, the first converged
round, the final reading, the dissent count, whether the spreads were computed, and the threshold and window they
were read with (``deliberation_metrics`` states what the figures mean and what they do not). It writes none when its
write fails, and none when the deadline of ``record()`` passes unless its commit was already running (the limits
below). No column holds reply text, a callsign or an agent id. No agent reads this file, and nothing in it changes a
reply, a trust value, a weight, a turn or when a chat ends.

The store holds no connection between calls: ``start()``, ``append()`` and ``read()`` each open one through the
``ConnectionFactory`` with ``PRAGMA busy_timeout`` set to ``BUSY_TIMEOUT_MS`` (``_open``) and release it before
returning, through ``_release``. ``start()`` reads ``PRAGMA user_version`` before it writes and refuses (False,
logged) a file of another version, a version-0 file that already holds a schema object, or a version-1 file it
cannot write (``_WRITE_PROBE``). ``append()`` holds the store's writer lock from its connection to its release, so
the appends of one store run one after another; it inserts its row and deletes the rows older than the retention in
one transaction; nothing updates a row. ``record()`` measures on a worker thread and appends, the wait for the lock
included, inside one ``RECORD_TIMEOUT_SECONDS`` deadline and raises no ``Exception``, so the fan-out that awaits it
behaves as before whatever the store does.
```
REPLACE:
```python
"""AD-1428 S1 (#2076): the deliberation shadow store: per measured group chat fan-out, one deliberation row and (S3b)
one retraction reading.

While ``group_chat.deliberation_metrics_enabled`` is on, each group chat fan-out that is not a task room writes at
most one ``deliberation_shadow_event`` row: when, the thread id, the counts, the two spreads, the first converged
round, the final reading, the dissent count, whether the spreads were computed, and the threshold and window they
were read with (``deliberation_metrics`` states what the figures mean and what they do not). It writes none when its
write fails, and none when the deadline of ``record()`` passes unless its commit was already running (the limits
below). No column holds reply text, a callsign or an agent id. No agent reads this file, and nothing in it changes a
reply, a trust value, a weight, a turn or when a chat ends.

AD-1428 S3b: at the same fan-out, ``record_retractions()`` reads AD-1427's settlement rows from the event log and
writes at most one ``retraction_shadow_event`` row: when, the fan-out's thread id, and the reading
``retraction_measure`` defines (its module docstring is the one home of what the figures mean and what they do not).
A read that fails gives a row whose state says so; a write that fails gives no row, and neither does a deadline that
passes first unless its commit was already running; the limits of the deadline below hold for its write as for an
append. The deadline never cancels the event log query: a reading stops waiting for it, and the query runs on to its
end on the event log's own thread. One such query runs at a time per store: a reading that starts while one runs
waits for that one, within its own deadline, instead of starting another. The store holds the query's task only
while it runs, so the rows of a finished read are not kept. No column holds a claim, a source, a conflict id or an
agent id, and the event log is only read.

The store holds no connection between calls: ``start()``, ``append()``, ``record_retractions()`` and ``read()`` each
open one through the ``ConnectionFactory`` with ``PRAGMA busy_timeout`` set to ``BUSY_TIMEOUT_MS`` (``_open``) and
release it before returning, through ``_release``. ``start()`` reads ``PRAGMA user_version`` before it writes and
refuses (False, logged) a file of another version, a version-0 file that already holds a schema object, or a
version-1 file it cannot write or whose deliberation table lacks a column the store's statements name
(``_WRITE_PROBE``, which also adds the retraction table to a version-1 file written before S3b). ``append()`` and ``record_retractions()`` hold the store's writer lock from their connection to its
release, so the writes of one store run one after another; each inserts its row and deletes its table's rows older
than the retention in one transaction; nothing updates a row. ``record()`` measures on a worker thread and appends,
the wait for the lock included, inside one ``RECORD_TIMEOUT_SECONDS`` deadline; ``record_retractions()`` reads and
writes inside its own such deadline. Neither raises an ``Exception``, so the fan-out that awaits them behaves as
before whatever the store does.
```

**R-D2** the imports and the two timing constants (`:37-63`; round 2 widened this SEARCH from `:39-44` to carry the `Protocol` import and the F5 caller sentence).

SEARCH:
```python
from typing import TYPE_CHECKING, Any

from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.deliberation_metrics import DeliberationMeasure, measure_deliberation

if TYPE_CHECKING:
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

DELIBERATION_SHADOW_DB = "deliberation_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write; past it, ``record()`` logs and returns False (limits: module
docstring)."""

BUSY_TIMEOUT_MS = 250
"""``PRAGMA busy_timeout`` of each connection the store opens. The writer lock keeps one store's appends from waiting
on each other, so a lock met here is held outside it: another process, another store object on the same file, or a
``read()``, which does not take the writer lock (its callers are the tests and the baseline report). An eighth of the
deadline lets one statement that meets such a lock fail, and the release that follows it, inside
``RECORD_TIMEOUT_SECONDS`` instead of waiting out the driver's default."""
```
REPLACE:
```python
from typing import TYPE_CHECKING, Any, Protocol

from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.deliberation_metrics import DeliberationMeasure, measure_deliberation
from probos.cognitive.retraction_measure import COUNTING_MODES, RETRACTION_ROWS_READ, measure_retractions
from probos.cognitive.retraction_rule import SETTLEMENT_CATEGORY, SETTLEMENT_EVENT

if TYPE_CHECKING:
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

DELIBERATION_SHADOW_DB = "deliberation_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write and of ``record_retractions()``'s read and write; past it, each
logs and returns False (limits: module docstring)."""

BUSY_TIMEOUT_MS = 250
"""``PRAGMA busy_timeout`` of each connection the store opens. The writer lock keeps one store's writes from waiting
on each other, so a lock met here is held outside it: another process, another store object on the same file, or a
``read()``, which does not take the writer lock (only the tests call it; the Captain reads the file directly). An
eighth of the deadline lets one statement that meets such a lock fail, and the release that follows it, inside
``RECORD_TIMEOUT_SECONDS`` instead of waiting out the driver's default."""
```

**R-D3** the schema, the statements and the write probe (`:82-97`; round 2 widened this SEARCH by `_SELECT`, which the probe now reads, so `_SELECT` moves above it unchanged).

SEARCH:
```python
CREATE INDEX IF NOT EXISTS deliberation_shadow_event_wall ON deliberation_shadow_event (recorded_wall);
"""

_INSERT = (
    "INSERT INTO deliberation_shadow_event (recorded_wall, thread_id, reply_count, participant_count, round_count, "
    "round0_spread, final_spread, first_converged_round, converged_final, dissent_count, spreads_measured, "
    "convergence_threshold, convergence_window) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM deliberation_shadow_event WHERE recorded_wall < ?"
_WRITE_PROBE = "BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\nROLLBACK;\n"
"""Proves a version-1 file can be written and changes nothing: a write transaction that deletes no row, rolled back."""
_SELECT = (
    "SELECT recorded_wall, thread_id, reply_count, participant_count, round_count, round0_spread, final_spread, "
    "first_converged_round, converged_final, dissent_count, spreads_measured, convergence_threshold, "
    "convergence_window FROM deliberation_shadow_event ORDER BY seq"
)
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS deliberation_shadow_event_wall ON deliberation_shadow_event (recorded_wall);
"""
# AD-1428 S3b (#2076): the retraction reading's table (module docstring). A new file gets it with the rest of the
# schema; a version-1 file written before it existed gets it from _WRITE_PROBE.
_RETRACTION_SCHEMA = """
CREATE TABLE IF NOT EXISTS retraction_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    thread_id TEXT NOT NULL,
    rule_mode TEXT NOT NULL,
    state TEXT NOT NULL,
    rows_read INTEGER,
    rows_capped INTEGER,
    oldest_logged TEXT,
    newest_logged TEXT,
    kept_own INTEGER,
    retracted INTEGER,
    retracted_without_source INTEGER,
    refused_without_source INTEGER,
    unrecognised_rows INTEGER
);
CREATE INDEX IF NOT EXISTS retraction_shadow_event_wall ON retraction_shadow_event (recorded_wall);
"""
_SCHEMA += _RETRACTION_SCHEMA

_INSERT = (
    "INSERT INTO deliberation_shadow_event (recorded_wall, thread_id, reply_count, participant_count, round_count, "
    "round0_spread, final_spread, first_converged_round, converged_final, dissent_count, spreads_measured, "
    "convergence_threshold, convergence_window) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM deliberation_shadow_event WHERE recorded_wall < ?"
_RETRACTION_INSERT = (
    "INSERT INTO retraction_shadow_event (recorded_wall, thread_id, rule_mode, state, rows_read, rows_capped, "
    "oldest_logged, newest_logged, kept_own, retracted, retracted_without_source, refused_without_source, "
    "unrecognised_rows) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_RETRACTION_PRUNE = "DELETE FROM retraction_shadow_event WHERE recorded_wall < ?"
_SELECT = (
    "SELECT recorded_wall, thread_id, reply_count, participant_count, round_count, round0_spread, final_spread, "
    "first_converged_round, converged_final, dissent_count, spreads_measured, convergence_threshold, "
    "convergence_window FROM deliberation_shadow_event ORDER BY seq"
)
_WRITE_PROBE = (
    f"BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\n{_SELECT} LIMIT 0;\n"
    f"{_RETRACTION_SCHEMA}COMMIT;\n"
)
"""Proves a version-1 file can be written and that its deliberation table has every column ``_SELECT`` names (the
columns ``_INSERT`` names, and ``seq``): a write transaction that deletes no row, then a read of no row, which raises
on a missing column before anything is created; the release after a raise discards the open transaction. Then, in a
file that holds the retraction table it changes nothing, and in one written before that table existed it creates it
(AD-1428 S3b)."""
```

**R-D4** the settlement read and the constructor (`:153-178`).

SEARCH:
```python
        await _release(db)
        raise
    return db


class DeliberationShadowStore:
    """The deliberation shadow's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

    def __init__(
        self,
        *,
        db_path: str,
        retention_days: int,
        connection_factory: ConnectionFactory | None = None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._retention_seconds = float(retention_days) * 86400.0
        self._factory = connection_factory
        self._wall_fn = wall_fn
        self._ready = False
        self._write_lock = asyncio.Lock()  # held by append() from its connection to its release (module docstring)
```
REPLACE:
```python
        await _release(db)
        raise
    return db


class SettlementLogReader(Protocol):
    """AD-1428 S3b: what ``record_retractions()`` needs of the event log (``EventLog`` has both)."""

    @property
    def is_open(self) -> bool: ...

    async def query_structured(
        self, *, category: str | None = None, event: str | None = None, limit: int = 100,
    ) -> list[dict[str, Any]]: ...


async def _settlement_rows(event_log: SettlementLogReader | None, rule_mode: str) -> list[dict[str, Any]] | None:
    """AD-1428 S3b: the newest ``RETRACTION_ROWS_READ`` settle rows of the event log. [] with no read while the rule
    mode does not settle (``measure_retractions`` reads that state from the mode); None when the event log is not
    wired, not started or stopped, or when its query raises (logged as a warning). A cancellation propagates."""
    if rule_mode not in COUNTING_MODES:
        return []
    if event_log is None or not event_log.is_open:
        return None
    try:
        return await event_log.query_structured(
            category=SETTLEMENT_CATEGORY, event=SETTLEMENT_EVENT, limit=RETRACTION_ROWS_READ,
        )
    except Exception:
        logger.warning("AD-1428: the settlement log could not be read for the retraction reading", exc_info=True)
        return None


class DeliberationShadowStore:
    """The deliberation shadow's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

    def __init__(
        self,
        *,
        db_path: str,
        retention_days: int,
        connection_factory: ConnectionFactory | None = None,
        wall_fn: Callable[[], float] = time.time,
        event_log: SettlementLogReader | None = None,
        retraction_rule: str = "off",
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._retention_seconds = float(retention_days) * 86400.0
        self._factory = connection_factory
        self._wall_fn = wall_fn
        self._ready = False
        self._write_lock = asyncio.Lock()  # held by append() and record_retractions() (module docstring)
        self._event_log = event_log  # AD-1428 S3b: only read, by record_retractions()
        self._retraction_rule = retraction_rule  # AD-1428 S3b: belief_revision.retraction_rule at boot
        # AD-1428 S3b: the event log read that runs, else None (record_retractions(); at most one runs at a time).
        self._settlement_read: asyncio.Task[list[dict[str, Any]] | None] | None = None
```

**R-D5** the new method, after `record()`, and `read()`'s caller sentence (`:291-300`; round 2 widened this SEARCH by `read()`'s two docstring lines for F5; `read()`'s body is not in it and stays byte-identical).

SEARCH:
```python
            logger.warning(
                "AD-1428: the deliberation of thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True. Raises when the file cannot be
        read. Callers: the tests and the baseline report."""
```
REPLACE:
```python
            logger.warning(
                "AD-1428: the deliberation of thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def record_retractions(self, *, thread_id: str) -> bool:
        """AD-1428 S3b (#2076): read the settlement log (``_settlement_rows``), take its reading
        (``measure_retractions``) and append one ``retraction_shadow_event`` row, deleting that table's rows older
        than the retention in the same transaction, under the writer lock; the read and the write inside one
        ``RECORD_TIMEOUT_SECONDS`` deadline. The read runs as a task the store holds until it ends and never cancels;
        while it runs, a later reading waits for it instead of starting another (module docstring). True when
        written. False before a ``start()`` that returned True; False, logged as a warning, when the write raises or
        the deadline passes. Raises no ``Exception``; a cancellation propagates, and the read is not cancelled with
        it."""
        if not self._ready:
            return False

        async def _held_read() -> list[dict[str, Any]] | None:
            try:
                return await _settlement_rows(self._event_log, self._retraction_rule)
            finally:
                # The store holds only the read that runs, and this is it, so it lets go here, before the task is
                # done: a finished read and its rows are kept by the readings that awaited it, and by nothing else.
                self._settlement_read = None

        async def _read_and_append() -> bool:
            read = self._settlement_read
            if read is None or read.done():  # done: cancelled before it ran, so _held_read's finally never ran
                # _settlement_rows logs an Exception and returns None, so a read no reading awaits again leaves
                # nothing to retrieve; the shield below lets the deadline stop the wait without cancelling it.
                read = asyncio.create_task(_held_read())
                self._settlement_read = read
            rows = await asyncio.shield(read)
            measure = measure_retractions(rows, rule_mode=self._retraction_rule)
            async with self._write_lock:
                db = await _open(self._factory, self._db_path)
                try:
                    now = self._wall_fn()
                    await db.execute(_RETRACTION_INSERT, (now, thread_id, *measure.params()))
                    await db.execute(_RETRACTION_PRUNE, (now - self._retention_seconds,))
                    await db.commit()
                finally:
                    await _release(db)
            return True

        try:
            return await asyncio.wait_for(_read_and_append(), RECORD_TIMEOUT_SECONDS)
        except Exception:
            logger.warning(
                "AD-1428: the retraction reading at thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True. Raises when the file cannot be
        read. Callers: the tests; the Captain reads the file directly."""
```

**R-D6** the builder (`:312-321`).

SEARCH:
```python
async def build_deliberation_shadow(config: GroupChatConfig, *, data_dir: Path) -> DeliberationShadowStore | None:
    """AD-1428 S1: the runtime's store, or None.

    None, building nothing and creating no file, unless ``config.deliberation_metrics_enabled is True``; None also
    when the store refuses to start (``start()`` returns False and logs why).
    """
    if config.deliberation_metrics_enabled is not True:
        return None
    path = data_dir / DELIBERATION_SHADOW_DB
    store = DeliberationShadowStore(db_path=str(path), retention_days=config.deliberation_metrics_retention_days)
```
REPLACE:
```python
async def build_deliberation_shadow(
    config: GroupChatConfig, *, data_dir: Path, event_log: SettlementLogReader | None = None,
    retraction_rule: str = "off",
) -> DeliberationShadowStore | None:
    """AD-1428 S1: the runtime's store, or None.

    None, building nothing and creating no file, unless ``config.deliberation_metrics_enabled is True``; None also
    when the store refuses to start (``start()`` returns False and logs why). S3b: ``event_log`` and
    ``retraction_rule`` are what ``record_retractions()`` reads and the mode it reads under.
    """
    if config.deliberation_metrics_enabled is not True:
        return None
    path = data_dir / DELIBERATION_SHADOW_DB
    store = DeliberationShadowStore(
        db_path=str(path), retention_days=config.deliberation_metrics_retention_days, event_log=event_log,
        retraction_rule=retraction_rule,
    )
```

### Section 3: the hook, `src/probos/routers/thread_fanout.py` (S1's P-W3 text, candidate `:1860-1866`)

**R-W1**

SEARCH:
```python
    _shadow = getattr(runtime, "deliberation_shadow", None)
    if _shadow is not None and getattr(thread, "task_id", None) is None:
        await _shadow.record(
            getattr(runtime, "config", None), thread_id=thread_id, replies=semantic_replies,
            round_ends=round_ends, convergence_window=_CONVERGENCE_WINDOW,
        )
    return all_replies
```
REPLACE:
```python
    _shadow = getattr(runtime, "deliberation_shadow", None)
    if _shadow is not None and getattr(thread, "task_id", None) is None:
        await _shadow.record(
            getattr(runtime, "config", None), thread_id=thread_id, replies=semantic_replies,
            round_ends=round_ends, convergence_window=_CONVERGENCE_WINDOW,
        )
        # AD-1428 S3b (#2076): the reading of AD-1427's settlement log, at the same fan-out. It only reads that log,
        # writes only to the shadow store, raises no Exception and has its own deadline.
        await _shadow.record_retractions(thread_id=thread_id)
    return all_replies
```

### Section 4: wiring, declaration, comment

**R-R1** `src/probos/runtime.py` (S1's P-R1 text, candidate `:3153-3157`).

SEARCH:
```python
        # AD-1428 S1 (#2076): the deliberation shadow store. group_chat.deliberation_metrics_enabled off (the default)
        # builds nothing and creates no file; group_chat_fanout reads this value after its rounds.
        from probos.cognitive.deliberation_shadow_store import build_deliberation_shadow
        self.deliberation_shadow = await build_deliberation_shadow(self.config.group_chat, data_dir=self._data_dir)
        self._orientation_service = cog.orientation_service  # AD-567g
```
REPLACE:
```python
        # AD-1428 S1 (#2076): the deliberation shadow store. group_chat.deliberation_metrics_enabled off (the default)
        # builds nothing and creates no file; group_chat_fanout reads this value after its rounds. S3b: armed, it also
        # reads the event log's settlement rows under belief_revision.retraction_rule, as RetractionRule reads it below;
        # off, the builder is not called, so neither the event log nor the rule mode is read here.
        from probos.cognitive.deliberation_shadow_store import build_deliberation_shadow
        self.deliberation_shadow = (
            await build_deliberation_shadow(
                self.config.group_chat, data_dir=self._data_dir, event_log=self.event_log,
                retraction_rule=self.config.belief_revision.retraction_rule,
            )
            if self.config.group_chat.deliberation_metrics_enabled is True
            else None
        )
        self._orientation_service = cog.orientation_service  # AD-567g
```

**R-S1** `src/probos/cognitive/storage_declarations.py` (S1's P-S1 text, candidate `:378-389`).

SEARCH:
```python
        retention_note=(
            "Append-only: one deliberation_shadow_event row per measured group chat fan-out, and no UPDATE. Each "
            "append deletes the rows older than group_chat.deliberation_metrics_retention_days (default 90) in the "
            "same transaction. No reply text, callsign or agent id is stored."
        ),
        notes=(
            "Built only while group_chat.deliberation_metrics_enabled is true, by build_deliberation_shadow in "
            "ProbOSRuntime.start; group_chat_fanout writes it after its rounds. Opened through the ConnectionFactory "
            "for each call and released before it returns, so shutdown has no step for it. Schema version in PRAGMA "
            "user_version; a file of another version, or a version-0 file holding schema objects, is never written. "
            "Reset tier 2 removes it; a soft reset keeps it."
        ),
```
REPLACE:
```python
        retention_note=(
            "Append-only: per measured group chat fan-out, one deliberation_shadow_event row and (AD-1428 S3b) one "
            "retraction_shadow_event row, and no UPDATE. Each write deletes its table's rows older than "
            "group_chat.deliberation_metrics_retention_days (default 90) in the same transaction. No reply text, "
            "callsign, agent id, claim, source or conflict id is stored."
        ),
        notes=(
            "Built only while group_chat.deliberation_metrics_enabled is true, by build_deliberation_shadow in "
            "ProbOSRuntime.start; group_chat_fanout writes it after its rounds. Opened through the ConnectionFactory "
            "for each call and released before it returns, so shutdown has no step for it. Schema version in PRAGMA "
            "user_version; a file of another version, a version-0 file holding schema objects, or a version-1 file "
            "whose deliberation table lacks a column the store's statements name is never written; start() adds the "
            "retraction table to a version-1 file written before AD-1428 S3b. The retraction reading only reads the "
            "event log. Reset tier 2 removes it; a soft reset keeps it."
        ),
```

**R-C1** `src/probos/config_models/experience.py` (S1's P-C1 comment, candidate `:595-598`). A `#` comment, so no generated document changes.

SEARCH:
```python
    # AD-1428 S1 (#2076): the deliberation shadow. While on, each group chat fan-out that is not a task room writes
    # at most one row to deliberation_shadow.db (cognitive/deliberation_metrics.py states what it measures and what
    # it does not). A measurement no agent sees: no reply, trust value, weight, turn or ending changes. Default off;
    # the Captain arms it to start the baseline. Rows older than the retention are deleted at each write.
```
REPLACE:
```python
    # AD-1428 S1 (#2076): the deliberation shadow. While on, each group chat fan-out that is not a task room writes
    # at most one deliberation row and (S3b) one reading of AD-1427's settlement log to deliberation_shadow.db
    # (cognitive/deliberation_metrics.py and cognitive/retraction_measure.py state what they measure and what they
    # do not). A measurement no agent sees: no reply, trust value, weight, turn, ending or settlement changes. Default
    # off; the Captain arms it to start the baseline. Rows older than the retention are deleted at each write.
```

## 7. Tests

### The new file (full text), `tests/test_ad1428_s3b_retraction_measure.py`

```python
"""AD-1428 S3b (#2076): the retraction reading of AD-1427's settlement log is measured and stored, and nothing else.

The settle rows are written by the real ``RetractionRule.record`` into a real ``EventLog`` under tmp_path and read by
a real ``DeliberationShadowStore``. The fan-out case (S3b-T11) and the two-writer case (S3b-T15) are in
tests/test_ad1428_s1_deliberation_shadow.py, beside the harnesses they use.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_measure import RetractionMeasure, measure_retractions
from probos.cognitive.retraction_rule import (
    HOLD_EVENT,
    SETTLEMENT_CATEGORY,
    SETTLEMENT_EVENT,
    Judgement,
    Reason,
    RetractionRule,
    SourceKind,
    SourceVerdict,
    not_judged,
)
from probos.config import BeliefRevisionConfig, GroupChatConfig, SystemConfig
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog

_NOW = 1_000_000.0
_ARMED = GroupChatConfig(deliberation_metrics_enabled=True)
_COUNTED = Judgement((SourceVerdict("episode:e1", SourceKind.EPISODE, Reason.COUNTED),))
_NONE_COUNTED = Judgement((SourceVerdict("hearsay", SourceKind.UNCLASSIFIED, Reason.UNCLASSIFIED),))
_COLUMNS = (
    "thread_id, rule_mode, state, rows_read, rows_capped, oldest_logged, newest_logged, kept_own, retracted, "
    "retracted_without_source, refused_without_source, unrecognised_rows"
)


def _row(kept: str, outcome: str, judgement: str, stamp: str, *, event: str = SETTLEMENT_EVENT) -> dict[str, Any]:
    return {
        "category": SETTLEMENT_CATEGORY, "event": event, "timestamp": stamp,
        "data": {"kept": kept, "outcome": outcome, "judgement": judgement},
    }


def _rule(log: Any, mode: str) -> RetractionRule:
    return RetractionRule(
        mode=mode, captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
    )


async def _log(root: Path) -> EventLog:
    root.mkdir(parents=True, exist_ok=True)
    log = EventLog(db_path=root / "events.db")
    await log.start()
    return log


async def _settle(log: EventLog) -> None:
    """Through the real writers: one settlement that kept the agent's own claim, two retractions that applied (one
    without a source), one retraction without a source that enforce refused, and one hold row."""
    shadow, enforce = _rule(log, "shadow"), _rule(log, "enforce")
    assert await shadow.record(agent_id="a", conflict_id="c1", kept="own", outcome="settled", judgement=not_judged(["x"]))
    assert await shadow.record(agent_id="a", conflict_id="c2", kept="other", outcome="settled", judgement=_COUNTED)
    assert await shadow.record(agent_id="b", conflict_id="c3", kept="other", outcome="settled", judgement=_NONE_COUNTED)
    assert await enforce.record(agent_id="b", conflict_id="c4", kept="other", outcome="refused", judgement=_NONE_COUNTED)
    assert await shadow.record_hold(agent_id="c", conflict_id="c5", outcome="added", own_sources=1, other_sources=1)


async def _readings(root: Path) -> list[tuple[Any, ...]]:
    db = await shadow_module._open(default_factory, str(root / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute(f"SELECT {_COLUMNS} FROM retraction_shadow_event ORDER BY seq")
        return [tuple(row) for row in await cursor.fetchall()]
    finally:
        await shadow_module._release(db)


# --- the measure ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["off", None, "SHADOW", 1])
def test_a_rule_that_does_not_settle_reads_nothing_and_every_figure_is_none(mode: Any) -> None:  # S3b-T1
    rows = [_row("other", "settled", "no_counted_source", "2026-12-20T10:00:00+00:00")]
    expected = RetractionMeasure(rule_mode=mode if type(mode) is str else "", state="rule_off")
    assert measure_retractions(rows, rule_mode=mode) == expected


def test_an_unread_log_and_a_log_without_settle_rows_say_so() -> None:  # S3b-T2
    assert measure_retractions(None, rule_mode="shadow") == RetractionMeasure(rule_mode="shadow", state="unreadable")
    hold = _row("own", "added", "", "2026-12-20T10:00:00+00:00", event=HOLD_EVENT)
    empty = RetractionMeasure(rule_mode="enforce", state="no_settlements", rows_read=0, rows_capped=False)
    for rows in ([], [hold]):
        assert measure_retractions(rows, rule_mode="enforce") == empty


def test_each_settle_row_counts_once_by_its_kept_outcome_and_judgement() -> None:  # S3b-T3
    rows = [
        _row("other", "settled", "no_counted_source", "2026-12-20T10:00:03+00:00"),
        _row("other", "settled", "counted", "2026-12-20T10:00:02+00:00"),
        _row("own", "settled", "not_judged", "2026-12-20T10:00:05+00:00"),
        _row("other", "refused", "no_counted_source", "2026-12-20T10:00:01+00:00"),
        {"category": SETTLEMENT_CATEGORY, "event": SETTLEMENT_EVENT, "timestamp": "2026-12-20T10:00:04+00:00", "data": None},
        _row("own", "added", "", "2026-12-20T09:00:00+00:00", event=HOLD_EVENT),
    ]
    m = measure_retractions(rows, rule_mode="shadow")
    assert (m.state, m.rows_read, m.rows_capped) == ("measured", 5, False)
    figures = (m.kept_own, m.retracted, m.retracted_without_source, m.refused_without_source, m.unrecognised_rows)
    assert figures == (1, 2, 1, 1, 1)
    assert (m.oldest_logged, m.newest_logged) == ("2026-12-20T10:00:01+00:00", "2026-12-20T10:00:05+00:00")
    assert measure_retractions(rows, rule_mode="shadow", limit=len(rows)).rows_capped is True
    assert measure_retractions(rows, rule_mode="shadow", limit=len(rows) + 1).rows_capped is False


# --- the store, over the real settlement rows ----------------------------------------------------------------------


async def test_the_real_settlement_rows_give_the_stored_reading(tmp_path: Path) -> None:  # S3b-T4
    log = await _log(tmp_path)
    try:
        await _settle(log)
        store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
        assert store is not None and await store.record_retractions(thread_id="t-1")
        await _settle(log)  # the second reading reads the log anew, not the first reading's rows
        assert await store.record_retractions(thread_id="t-2")
        first, second = await _readings(tmp_path)
        assert first[:5] == ("t-1", "shadow", "measured", 4, 0) and list(first[7:]) == [1, 2, 1, 1, 0]
        assert second[:5] == ("t-2", "shadow", "measured", 8, 0) and list(second[7:]) == [2, 4, 2, 2, 0]
        assert isinstance(first[5], str) and first[5] <= first[6]
        assert await store.read() == []  # the deliberation table is untouched
    finally:
        await log.stop()


async def test_with_the_rule_off_the_row_says_so_and_counts_nothing(tmp_path: Path) -> None:  # S3b-T5
    log = await _log(tmp_path)
    try:
        await _settle(log)
        store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log)
        assert store is not None and await store.record_retractions(thread_id="t-1")
        assert await _readings(tmp_path) == [("t-1", "off", "rule_off") + (None,) * 9]
    finally:
        await log.stop()


class _RaisingLog:
    is_open = True

    async def query_structured(self, **kwargs: Any) -> list[dict[str, Any]]:
        raise OSError("disk I/O error")


async def test_a_log_not_wired_not_started_or_raising_gives_an_unreadable_row(tmp_path: Path, caplog: Any) -> None:  # S3b-T6
    unstarted = EventLog(db_path=tmp_path / "events.db")
    for i, log in enumerate((None, unstarted, _RaisingLog())):
        root = tmp_path / f"r{i}"
        root.mkdir()
        store = await build_deliberation_shadow(_ARMED, data_dir=root, event_log=log, retraction_rule="enforce")
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
            assert store is not None and await store.record_retractions(thread_id="t")
        assert await _readings(root) == [("t", "enforce", "unreadable") + (None,) * 9], i
    assert "AD-1428: the settlement log could not be read" in caplog.text


class _Refusing:
    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("the data directory is not writable")
        return await default_factory.connect(db_path)


async def test_a_write_that_fails_returns_false_and_raises_nothing(tmp_path: Path, caplog: Any) -> None:  # S3b-T7
    factory = _Refusing()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
        retraction_rule="shadow",
    )
    assert await store.start()
    factory.refuse = True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record_retractions(thread_id="t") is False
    assert "AD-1428: the retraction reading at thread t was not recorded" in caplog.text
    factory.refuse = False
    assert await _readings(tmp_path) == []
    unstarted = DeliberationShadowStore(db_path=str(tmp_path / "other.db"), retention_days=90)
    assert await unstarted.record_retractions(thread_id="t") is False
    assert not (tmp_path / "other.db").exists()  # no connection before a start() that returned True


class _StalledLog:
    """A query that returns [] only once ``release`` is set. Cancelled, it also waits for ``release`` before it ends,
    as aiosqlite queues a cancelled cursor's cleanup behind the statement it runs."""

    is_open = True

    def __init__(self) -> None:
        self.calls = 0
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def query_structured(self, **kwargs: Any) -> list[dict[str, Any]]:
        self.calls += 1
        self.entered.set()
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            await self.release.wait()
            raise
        return []


async def test_a_read_that_outlasts_the_deadline_is_not_waited_for_and_runs_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # S3b-T8
    log = _StalledLog()
    store = await build_deliberation_shadow(_ARMED, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
    assert store is not None
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", 0.5)
    try:
        for thread_id in ("t-1", "t-2"):  # each outer wait_for is a guard against a hang only
            assert await asyncio.wait_for(store.record_retractions(thread_id=thread_id), 10) is False
        assert log.entered.is_set() and not log.release.is_set()  # only the deadline ended each reading
        assert log.calls == 1  # the second reading waited for the read still running
        assert await _readings(tmp_path) == []
    finally:
        log.release.set()  # on every path: a read left stalled for teardown would keep a failure from being reported
    held = store._settlement_read  # the stalled read, which no reading awaits any more
    assert held is not None and await held == []
    assert store._settlement_read is None  # the store let go of it as it ended
    assert await asyncio.wait_for(store.record_retractions(thread_id="t-3"), 10)
    assert await _readings(tmp_path) == [("t-3", "shadow", "no_settlements", 0, 0) + (None,) * 7]
    assert store._settlement_read is None  # nor does it keep a read a reading awaited


async def test_each_reading_deletes_the_readings_older_than_the_retention(tmp_path: Path) -> None:  # S3b-T9
    clock = {"now": _NOW}
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"],
    )
    assert await store.start()
    assert await store.record_retractions(thread_id="t-1")
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record_retractions(thread_id="t-2")
    assert [row[0] for row in await _readings(tmp_path)] == ["t-2"]  # t-1 is older than one day at the second write


async def test_an_s1_file_without_the_retraction_table_gains_it_and_s1_still_reads_it(tmp_path: Path) -> None:  # S3b-T10
    path = tmp_path / DELIBERATION_SHADOW_DB
    assert await DeliberationShadowStore(db_path=str(path), retention_days=90).start()
    db = await shadow_module._open(default_factory, str(path))
    try:  # the file as S1 alone writes it: S1's table with one row, and no retraction table
        await db.execute(shadow_module._INSERT, (_NOW, "s1", 1, 1, 1, None, None, None, 0, None, 0, 0.6, 12))
        await db.commit()
        await db.executescript("DROP TABLE retraction_shadow_event;")
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start()
    assert await store.record_retractions(thread_id="t")
    assert [row[:3] for row in await _readings(tmp_path)] == [("t", "off", "rule_off")]
    assert [row.thread_id for row in await store.read()] == ["s1"]  # S1's reader still reads S1's row


async def test_a_version_one_file_without_s1_columns_is_refused_and_left_unwritten(tmp_path: Path) -> None:  # S3b-T14
    path = tmp_path / DELIBERATION_SHADOW_DB
    db = await shadow_module._open(default_factory, str(path))
    try:
        await db.executescript(
            "CREATE TABLE deliberation_shadow_event (seq INTEGER PRIMARY KEY, recorded_wall REAL NOT NULL);\n"
            "PRAGMA user_version = 1;\n"
        )
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start() is False and await store.record_retractions(thread_id="t") is False
    db = await shadow_module._open(default_factory, str(path))
    try:
        cursor = await db.execute("SELECT name FROM sqlite_master ORDER BY name")
        assert [row[0] for row in await cursor.fetchall()] == ["deliberation_shadow_event"]  # nothing was added
    finally:
        await shadow_module._release(db)


async def test_off_builds_nothing_whatever_the_log_and_the_rule(tmp_path: Path) -> None:  # S3b-T12
    log = await _log(tmp_path / "log")
    try:
        await _settle(log)
        store = await build_deliberation_shadow(
            GroupChatConfig(), data_dir=tmp_path, event_log=log, retraction_rule="shadow",
        )
        assert store is None
        assert not (tmp_path / DELIBERATION_SHADOW_DB).exists()
    finally:
        await log.stop()


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_wires_the_log_and_rule_mode_and_off_evaluates_neither(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, armed: bool,
) -> None:  # S3b-T13
    built: list[dict[str, Any]] = []
    real_builder = shadow_module.build_deliberation_shadow

    async def _builder(*args: Any, **kwargs: Any) -> Any:
        built.append(kwargs)
        return await real_builder(*args, **kwargs)

    monkeypatch.setattr(shadow_module, "build_deliberation_shadow", _builder)  # runtime.start imports it at the call
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(
        group_chat=GroupChatConfig(deliberation_metrics_enabled=armed),
        belief_revision=BeliefRevisionConfig(retraction_rule="shadow"),
    )
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        if not armed:  # the builder is not called, so its arguments (the event log, the rule mode) are not evaluated
            assert built == [] and rt.deliberation_shadow is None
            return
        assert [kwargs["event_log"] is rt.event_log for kwargs in built] == [True]
        assert await rt.deliberation_shadow.record_retractions(thread_id="t")
        assert await _readings(tmp_path / "data") == [("t", "shadow", "no_settlements", 0, 0) + (None,) * 7]
    finally:
        await rt.stop()
```

### Blocks in S1's test file, `tests/test_ad1428_s1_deliberation_shadow.py` (candidate text)

**R-X1** imports (`:37-44`).

SEARCH:
```python
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.threads import ChatThreadStore
```
REPLACE:
```python
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_rule import Judgement, Reason, RetractionRule, SourceKind, SourceVerdict
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog
from probos.threads import ChatThreadStore
```

**R-X2** S3b-T11 and S3b-T15, after C18 (the file's last lines, `:665-667`). T15 uses C25's `_Watched` and `_PairFactory` handshake (`:371-426` at the stacked tree `431efbf8`), so it lives here.

SEARCH:
```python
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert replies  # premise: the room answered
    assert await shadow.read() == []
```
REPLACE:
```python
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert replies  # premise: the room answered
    assert await shadow.read() == []


async def test_armed_a_real_cascade_also_stores_the_retraction_reading_and_moves_no_trust(tmp_path: Path) -> None:  # S3b-T11
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        rule = RetractionRule(
            mode="shadow", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        none_counted = Judgement((SourceVerdict("hearsay", SourceKind.UNCLASSIFIED, Reason.UNCLASSIFIED),))
        assert await rule.record(agent_id="a", conflict_id="c1", kept="other", outcome="settled", judgement=none_counted)
        gc = _cascade_gc(deliberation_metrics_enabled=True)
        shadow = await build_deliberation_shadow(gc, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
        store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
        thread, replies = await _run(store, runtime, ids)
        assert sorted(r["text"] for r in replies) == sorted(_CASCADE)  # premise: four replies
        assert [row.thread_id for row in await shadow.read()] == [thread.id]
        db = await shadow_module._open(default_factory, str(tmp_path / DELIBERATION_SHADOW_DB))
        try:
            cursor = await db.execute(
                "SELECT thread_id, state, retracted, retracted_without_source FROM retraction_shadow_event"
            )
            assert [tuple(row) for row in await cursor.fetchall()] == [(thread.id, "measured", 1, 1)]
        finally:
            await shadow_module._release(db)
        assert tn.get_recent_events() == []  # AD-958 is off here, so a trust event would be the reading's
    finally:
        await log.stop()


async def test_an_append_and_a_retraction_reading_started_together_both_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # S3b-T15
    factory = _PairFactory()
    store = await _store(tmp_path, factory=factory)
    factory.armed = True
    monkeypatch.setattr(shadow_module, "BUSY_TIMEOUT_MS", 0)  # a second writer on the file fails at once
    measure = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    first = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-1", measure)))
    second = asyncio.create_task(store.record_retractions(thread_id="t-2"))
    assert await asyncio.wait_for(asyncio.gather(first, second), 10) == [True, True]  # the wait_for is a hang guard
    assert factory.opened == 2  # premise: each write opened its own connection
```

**R-X3** C24's release on every path (`:363-366`; `:365-368` at the stacked tree `431efbf8`). Test-only: the guard and the assertion move into a `try` whose `finally` sets `queued.finish`; what the test asserts is unchanged, and its last assertion still follows the release (R2b-1, section 21).

SEARCH:
```python
    await asyncio.wait_for(queued.releasing.wait(), 10)  # a guard against a hang only
    assert not task.done()  # the deadline cancelled the INSERT's await; the release waits behind the statement
    queued.finish.set()
    assert await task is False and queued.released is True
```
REPLACE:
```python
    try:
        await asyncio.wait_for(queued.releasing.wait(), 10)  # a guard against a hang only
        assert not task.done()  # the deadline cancelled the INSERT's await; the release waits behind the statement
    finally:
        queued.finish.set()  # on every path, so a failed guard or assertion leaves no release waiting in teardown
    assert await task is False and queued.released is True
```

### Trackers

**R-K1** `PROGRESS.md`: insert above the first entry (candidate `:1-3`; at the real base, above whatever entry is first).

SEARCH:
```markdown
# ProbOS Progress

**AD-1428 S2 (2026-12-20), #2076 -- a census test names every call in src that credits an agent, each with the reason it does not reward agreeing or dissenting; the AD-958 credit is recorded as the one exception, pending the Captain.**
```
REPLACE:
```markdown
# ProbOS Progress

**AD-1428 S3b (YYYY-MM-DD), #2076 -- at each measured group chat fan-out, the deliberation shadow also stores a reading of AD-1427's settlement log: retractions, those without a counted source, and enforce refusals.**
- **Cause.** #2076 lists "retraction without a source" among its baseline measures. AD-1427 already logs every settle call in the event log, which the repo config keeps for seven days, so a baseline needs the reading stored.
- **Change.** New `cognitive/retraction_measure.py` (a pure reading with an explicit state: `rule_off`, `unreadable`, `no_settlements`, `measured`; figures only when measured). S1's store gains the table `retraction_shadow_event` and `record_retractions()`, called by S1's hook after its own row, under S1's flag. Contract `prompts/ad-1428-s3b-retraction-without-source.md`.
- **The Captain sees.** Nothing changes on the vessel. Arming S1's flag (decision 2 on #2076) also starts this reading; it counts only while `belief_revision.retraction_rule` is `shadow` or `enforce`.
- **Not here.** Per-agent stance change between chat rounds, which S1's contract pointed at S3b, remains unowned; it is a candidate for S4.

**AD-1428 S2 (2026-12-20), #2076 -- a census test names every call in src that credits an agent, each with the reason it does not reward agreeing or dissenting; the AD-958 credit is recorded as the one exception, pending the Captain.**
```

**R-K2** `DECISIONS.md` (candidate `:11-13`).

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1428 S2 -- every call that credits an agent carries a recorded reason, and a new one fails a test until it has one (2026-12-20, #2076)
```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1428 S3b -- the retraction reading reuses AD-1427's settlement log and S1's store, flag and hook (YYYY-MM-DD, #2076)
- **The rule.** A retraction is a settle row that kept the other claim; without a source is the judgement `no_counted_source`. The reading never writes the event log and carries no claim, source or agent id; every figure is None unless the state is `measured`.
- **Why.** No second log (the slice plan); the event log's seven-day retention in the repo config cannot hold a baseline, so the reading is stored in S1's file as a second, additive table at schema version 1, under S1's flag (one arming decision, no new setting).
- **Limits.** A rolling window of the newest 200 settle rows, not a total; not a conformity rate (an agent's own instability is not told apart from a peer's pressure); not tied to the chat that took it. Per-agent stance change between chat rounds remains unowned; it is a candidate for S4.

### AD-1428 S2 -- every call that credits an agent carries a recorded reason, and a new one fails a test until it has one (2026-12-20, #2076)
```

The Builder replaces `YYYY-MM-DD` in R-K1 and R-K2 with the commit date.

## 8. Checks and mutation table

Checks (after sections 6 and 7):
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_store_registry.py --check`;
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no new `srp-size`, `layer-import`, `db-connect` or `unowned-task` row);
- `git diff --check`.
No config document is regenerated: no setting or `Field` description changes (R-C1 edits a `#` comment).

Mutants (all **not executed**; the executed-oracle call runs them). F4 (an annotation) and F5 (two docstrings) change no behaviour, so they have none. 29 rows, 28 run (M3b-26 is not). A run the campaign stops at its own timeout is not a kill; a test's own 10-second guard raising inside the test is a reported failure, and is:

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M3b-1 | R-M1 | the `rule_off` branch removed (rows read under any mode) | T1, T5 |
| M3b-2 | R-M1 | `rows is None` read as `[]` | T2, T6 |
| M3b-3 | R-M1 | `no_settlements` carries figures of 0 | T2 |
| M3b-4 | R-M1 | the event filter dropped (hold rows counted) | T2 (`[hold]` reads `measured`), T3 |
| M3b-5 | R-M1 | every applied retraction counted as without a source | T3, T4, T11 |
| M3b-6 | R-M1 | refused rows counted as `retracted` | T3, T4 |
| M3b-7 | R-M1 | `own` and `other` swapped | T3, T4 |
| M3b-8 | R-M1 | `rows_capped` compares with `>` | T3 |
| M3b-9 | R-M1 | `oldest_logged`, `newest_logged` read as the first and last rows | T3 |
| M3b-10 | R-D4 | `_settlement_rows` ignores `is_open` | T6 (an unstarted log returns `[]`: `no_settlements`) |
| M3b-11 | R-D4 | `_settlement_rows` re-raises | T6 |
| M3b-12 | R-D5 | `record_retractions` awaits without `wait_for` | T8 (the outer guard times out) |
| M3b-13 | R-D5 | the retraction prune skipped | T9 |
| M3b-14 | R-D5 | `record_retractions` re-raises | T7 |
| M3b-15 | R-D5 | the `_ready` check dropped | T7 (`other.db` exists) |
| M3b-16 | R-D3 | `_WRITE_PROBE` without `_RETRACTION_SCHEMA` | T10 |
| M3b-17 | R-D3 | `_SCHEMA` without `_RETRACTION_SCHEMA` | T4 (no table: False) |
| M3b-18 | R-D6 | the builder drops `event_log` | T4 (`unreadable`) |
| M3b-19 | R-D6 | the builder drops `retraction_rule` | T4 (`rule_off`) |
| M3b-20 | R-W1 | the `record_retractions` call removed | T11 |
| M3b-21 | R-R1 | the runtime passes no `event_log` | T13 (`unreadable`) |
| M3b-22 | R-R1 | the runtime passes no `retraction_rule` | T13 (`rule_off`) |
| M3b-23 | R-D5 | the insert taken outside the writer lock | T15 (expected: the reading's connection opens while the append's is open, and its INSERT meets that open write at a busy timeout of 0) |
| M3b-24 | R-D5 | `asyncio.shield` removed (the deadline cancels the read) | T8 (the outer guard times out: the cancelled double waits for `release`) |
| M3b-25 | R-D5 | a new read for every reading (the wait for a running read dropped) | T8 (`log.calls` is 2; R2-1: T8's `finally` releases both stalled reads, so the failure is reported, not left in teardown) |
| M3b-26 | R-D5 | a done read reused (`or read.done()` dropped) | not run (R2-2): `_held_read` lets go of its task before the task is done, so a held read is done only when it was cancelled before it ran, which only the loop's shutdown does; no reading reaches it |
| M3b-27 | R-D3 | `_WRITE_PROBE` without `{_SELECT} LIMIT 0` | T14 (the retraction table, its index and `sqlite_sequence` are added and `start()` returns True) |
| M3b-28 | R-R1 | the flag condition removed (the builder called with its arguments while off) | T13 off case (`built` holds one call) |
| M3b-29 | R-D5 | `_held_read`'s `finally` removed (the store keeps a finished read and its rows) (R2-2) | T8 (`store._settlement_read` is the stalled read after it ended) |

**S1's campaign mutant M1-10** (S1's `record` awaits `_measure_and_append()` with no `asyncio.wait_for`) is not a row above, which holds S3b's mutants only. A kill must be delivered as a failure; on the candidate C24 turned it into a teardown hang (R2b-1, section 21). With R-X3 it is killed by C10, C23 and C24, each a failure that ends (by reading, not executed): C10's outer guard cancels `record`, the cancellation passes `record`'s `except Exception`, `_BlockedConnection`'s release returns at once and the guard raises `TimeoutError`; in C23 `record` waits out the measure's own guard, so `await task is False` or `not left.is_set()` fails and the `finally` ends the worker; C24's guard raises `TimeoutError` and R-X3's `finally` sets `finish`, so the pending `record`'s INSERT returns and its release finds `finish` set.

## 9. Phases (the orchestrator; checkpoint after each)

- **M1, the reading** (13 blocks and 2 new files): R-M1, R-D1 to R-D6, R-W1, R-R1, R-S1, R-C1, R-X1 to R-X3 and the new test file. Focused, at `-n 0`: `tests/test_ad1428_s3b_retraction_measure.py`, `tests/test_ad1428_s1_deliberation_shadow.py` (all of it: the store and the hook changed), `tests/test_ad1428_s2_credit_census.py`, `tests/test_ad1256_store_registry.py`, `tests/test_ad1346_admission_store_census.py`, `tests/test_ad958_conversation_trust.py` (the fan-out's other hook), and `tests/test_ad1427_s2b1_settle_and_retraction_rule.py` (it pins the settle row's writer).
- **Trackers** (2 blocks): R-K1, R-K2, then `gen_ad_ledger.py`.

Block count: 13 SEARCH and REPLACE blocks in source and tests plus 2 tracker blocks, and 2 new files (15 blocks, above the guide of 12: six fall in one file, the store).

## 10. Gate (main session only)

If S3b is READY before the S1 + S2 gate starts, it rides it as a third slice: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1428-s1-s2-s3b --receipt logs/gates/ad-1428-s1-s2-s3b.receipt.json`. Otherwise its own gate after S1 + S2 merge: `--label ad-1428-s3b --receipt logs/gates/ad-1428-s3b.receipt.json`. Either order is safe for existing files (section 3, schema version).

## 11. Review (one round, `git diff --cached`)

Brief: "Adds a reading of AD-1427's settlement log to S1's deliberation shadow: a pure measure, a second table in S1's store at schema version 1, one more await in S1's hook, under S1's flag. Verify: off, nothing changes (S1's off path) and the runtime evaluates none of the builder's arguments; armed, `record_retractions` cannot raise into the fan-out and returns at its deadline without waiting for the event log query, which runs once at a time per store and whose task the store holds only while it runs; the event log is only read; every figure is None unless the state is `measured`; S1's `append`, `record`, `start` and the body of `read` are unchanged; an S1 file without the table gains it and S1's reader still reads it; a version-1 file whose deliberation table lacks S1's columns is refused and left unwritten; no credit call is added." Consumers: `group_chat_fanout` (must behave as before) and the Captain reading `deliberation_shadow.db` (each row must say what it is).

## 12. PR body paragraph

> **AD-1428 S3b (#2076): the retraction reading.** Armed with S1's `group_chat.deliberation_metrics_enabled` (default off; no new setting), each measured group chat fan-out also stores one reading of AD-1427's settlement log in `deliberation_shadow.db` (new table `retraction_shadow_event`, schema version still 1, created where missing): settlements that kept the agent's own claim, retractions that applied, those of them without a counted source, and enforce refusals without one, over the newest 200 settle rows with the window's first and last timestamps. Each row states whether the rule was off, the log unreadable, the log without settle rows, or the reading measured; the figures are empty unless measured. A new pure module defines the figures and states their limits once: a retraction without a source is not by itself conformity. The event log is only read; no claim, source or agent id is stored; no reply, trust value, turn, ending or settlement changes. Refs #2076.

## 13. What this does not change

- `config/system.yaml`; `cognitive/retraction_rule.py`, `tools/belief_conflicts_tool.py`, `substrate/event_log.py` and the event log's retention; S1's `append`, `record`, `start`, measure and schema version, and the body of `read` (R-D5 edits only its docstring's caller sentence, F5); `_fan_one_round`, AD-915, AD-958. No event type, API route, websocket shape, crew tool or `ui/` file. No setting, so no config facade, profile or reference change.
- **Files shared with #1929** (S1 section 13's list, extended): `src/probos/cognitive/storage_declarations.py` (#1929 edits the qualification store's notes at base `:337-338`; R-S1 edits S1's declaration text after `:366`: separate hunks, a merge forward applies both); `PROGRESS.md` and `DECISIONS.md` (top insertions; keep all, newest first); `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` (regenerate with `gen_ad_ledger.py` after the merge, never hand-merge). S3b does not touch the other files of S1's list (`tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py`, `docs/development/config-profiles.yaml`, `config-reference.md`, `config-facade-baseline.yaml`).
- **Files shared with S1 + S2** (each block is written on the candidate's text): the store (R-D1 to R-D6), `routers/thread_fanout.py` (R-W1 on S1's P-W3), `runtime.py` (R-R1 on S1's P-R1), `storage_declarations.py` (R-S1 on S1's P-S1), `config_models/experience.py` (R-C1 on S1's P-C1), S1's test file (R-X1 to R-X3), `PROGRESS.md` and `DECISIONS.md` (above S2's entries). **Stacking:** apply after the candidate's blocks. If S1 + S2 merge first, the same blocks apply to main unchanged. If S1 or S2 text is amended after `8fd35479`, a SEARCH fails: hard stop, and the Architect re-anchors that block.
- **Old and new installs.** S1-only code meeting an S3b file: it reads its own table and ignores the other. S3b code meeting an S1-only version-1 file: `start()` adds the table and S1's reader still reads the file (T10). S3b code meeting a version-1 file whose deliberation table lacks a column S1's statements name: `start()` refuses it and writes nothing (T14). A version-1 file whose `retraction_shadow_event` has another shape is accepted (the probe checks S1's columns only); each reading's insert then fails, logged, and writes no row.

## 14. Tracking

PROGRESS.md and DECISIONS.md (R-K1, R-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] S3b-T1 to T15 pass at `-n 0`; the section 9 neighbours pass, S1's C1 to C25 and S2's census cases among them; M3b-1 to M3b-29 are killed, except M3b-26 (not run, section 8).
- [ ] Off: no file, no added await, and the runtime calls no builder, so it evaluates neither the event log nor the rule mode (S1's C11 and C14 unchanged; T12; T13 off case).
- [ ] `DeliberationShadowStore` has 7 direct methods; `check_architecture_principles.py --check` adds no `unowned-task` row (the read task is assigned, not a bare expression).
- [ ] The event log is only read; no credit call is added (S2's C1 and C3 green with the table unchanged).
- [ ] Section 8 checks green.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-20; candidate `8fd35479` in `G:\tmp\arch-oracle-2076`)

```
cognitive/retraction_rule.py:115-118     SETTLEMENT_CATEGORY = "belief_revision"; SETTLEMENT_EVENT = "held_conflict_settle"; HOLD_EVENT = "held_conflict_hold"; MODES = ("off", "shadow", "enforce")
cognitive/retraction_rule.py:188-203     Judgement(verdicts=(), judged=True); label: not_judged | counted | no_counted_source
cognitive/retraction_rule.py:215-220     not_judged(source_ids) -> judged=False
cognitive/retraction_rule.py:506-548     record(): data conflict_id, mode, kept, outcome, judgement, counted, sources; :544 event_log.log(SETTLEMENT_CATEGORY, SETTLEMENT_EVENT, ...); returns row is not None
cognitive/retraction_rule.py:550-572     record_hold(): HOLD_EVENT row
tools/belief_conflicts_tool.py:468-478   kept other -> judge(...); kept own -> not_judged(sources)
tools/belief_conflicts_tool.py:480-491   enforce + other + not counted -> record(outcome="refused"); else settle -> record(outcome="settled")
substrate/event_log.py:30                _MAX_QUERY_ROWS = 200
substrate/event_log.py:78-93             events table; idx_events_category ON events (category)
substrate/event_log.py:526               EventLog.__init__(self, db_path, connection_factory=None)
substrate/event_log.py:619-622           is_open property: self._db is not None
substrate/event_log.py:657               now = datetime.now(timezone.utc).isoformat()
substrate/event_log.py:918-965           query_structured(*, correlation_id, category, event, parent_event_id, limit=100): [] when not self._db; ORDER BY id DESC LIMIT ?
substrate/event_log.py:1207-1226         _row_to_dict: data None when the JSON does not parse; key "timestamp"
substrate/event_log.py:1337              prune(self, retention_days=7, max_rows=100_000)
config/system.yaml:1845-1846             event_log: retention_days: 7
config_models/knowledge.py:459-460       retraction_rule: Literal["off", "shadow", "enforce"] = Field(default="off", ...)
config.py:110, :3962                     BeliefRevisionConfig imported; belief_revision: BeliefRevisionConfig = BeliefRevisionConfig()
runtime.py:738                           self.event_log = EventLog(db_path=self._data_dir / "events.db")
runtime.py:3153-3157                     S1's build line (R-R1 SEARCH)
runtime.py:3814-3821                     RetractionRule(mode=self.config.belief_revision.retraction_rule, ..., event_log=self.event_log)
startup/infrastructure.py:80             await event_log.start()
routers/thread_fanout.py:1856-1866       S1's hook (R-W1 SEARCH)
cognitive/deliberation_shadow_store.py   :1-19 docstring (R-D1); :39-44 imports (R-D2); :65-97 schema and statements, :91 _WRITE_PROBE (R-D3); :153-178 _open tail and __init__ (R-D4); :262-296 record, :298 read (R-D5); :312-321 builder (R-D6); 6 direct methods today (__init__, ready, start, append, record, read)
cognitive/storage_declarations.py:368-389  S1's declaration (R-S1 SEARCH at :378-389)
config_models/experience.py:595-600      S1's comment and fields (R-C1 SEARCH at :595-598)
tests/test_ad1428_s1_deliberation_shadow.py  :24-45 imports; :242 C10 pins [pragma, _INSERT]; :489-538 _cascade_gc, _env, _run; :637-646 _WaitingShadow (cancelled inside record, so R-W1's second await is not reached); :661-667 C18, the last case
tests/test_ad1428_s2_credit_census.py:29    CREDIT_METHODS = frozenset({"record_outcome", "record_outcome_once", "record_interaction"})
tests/test_ad1428_s2_credit_census.py:245-260  C3: the only uncalled reference allowed is AD-958's hasattr string
scripts/check_architecture_principles.py:187-188  SRP_MAX_BODY_LINES = 500; SRP_MAX_DIRECT_METHODS = 15
scripts/gen_ad_ledger.py:126-132         _STATUS_PATTERNS: five status classes, each a word list matched in an entry's head
PROGRESS.md:1-3; DECISIONS.md:11-13      candidate top entries (R-K1, R-K2 SEARCH)
cognitive/deliberation_shadow_store.py:37-63   candidate: typing import to the BUSY_TIMEOUT_MS docstring (round 2's R-D2 SEARCH); :61 "its callers are the tests and the baseline report"
cognitive/deliberation_shadow_store.py:90-97   candidate: _PRUNE, _WRITE_PROBE and its docstring, _SELECT (round 2's R-D3 SEARCH tail)
```

Read at the stacked tree `431efbf8` in `G:\tmp\bld-2076b` (2026-12-20, round 2):

```
cognitive/deliberation_shadow_store.py:133    _WRITE_PROBE = f"BEGIN IMMEDIATE;\nDELETE ... WHERE 0;\n{_RETRACTION_SCHEMA}COMMIT;\n" (F2)
cognitive/deliberation_shadow_store.py:249-293  start(): version 1 -> await db.executescript(_WRITE_PROBE) (:283); except -> False; finally _release(db)
cognitive/deliberation_shadow_store.py:372-387  _read_and_append awaits _settlement_rows inside asyncio.wait_for (F1)
cognitive/deliberation_shadow_store.py:395-397  read(): "Callers: the tests and the baseline report." (F5)
substrate/event_log.py:620-622           def is_open(self) -> bool (property)
substrate/event_log.py:918-926           async def query_structured(self, *, correlation_id=None, category=None, event=None, parent_event_id=None, limit=100) -> list[dict]
runtime.py:3155-3159                     S3b round 1's builder call; :3157 the one assignment of deliberation_shadow; :3819 RetractionRule mode read
protocols.py:177-205                     EventLogReaderProtocol (query_governed), EventLogQueryAuditSink (audit_governed_query), EventLogProtocol (log, start, stop)
cognitive/profile_qualification_store.py:343  class ProfileQualificationReader(Protocol): a consumer-local Protocol (one of many under cognitive/)
docs/development/engineering-principles.md:87-88  hold a reference to each task; never asyncio.ensure_future
scripts/check_architecture_principles.py:93-98   unowned-task counts a bare-expression scheduling call only
scripts/check_architecture_principles.py:195-199 the unowned callees: asyncio.create_task, asyncio.ensure_future
cognitive/retraction_rule.py:506-548     record() logs one row per call; no dedupe (T4 settles twice)
tests/test_ad1428_s1_deliberation_shadow.py:371-426  _Watched, _PairFactory, C25 (BUSY_TIMEOUT_MS 0, gather of two writers)
tests/test_ad1428_s1_deliberation_shadow.py:429-452  C11, C12 (C12 boots a runtime armed and off)
tests/test_ad1428_s1_deliberation_shadow.py:543-556  C13: "AD-958 is off by default here"
```

Read in `G:\tmp\bld-2076b` for review round 2 (2026-12-20; the stacked tree the orchestrator names `45a51e08`, whose line numbers match the review's anchors):

```
cognitive/deliberation_shadow_store.py:262      self._settlement_read: asyncio.Task[...] | None = None (R2-2)
cognitive/deliberation_shadow_store.py:393-400  _read_and_append: read None or done -> create_task(_settlement_rows(...)); assigned; shield (R2-2)
cognitive/deliberation_shadow_store.py:367      record()'s nested async def _measure_and_append (the precedent for a nested coroutine)
docs/development/engineering-principles.md:87   "Store in a set or instance variable and remove on completion."
scripts/check_architecture_principles.py:101-102  srp-size counts direct method children of a ClassDef body (a nested def is not one)
tests/test_ad1428_s1_deliberation_shadow.py:303-327  C23: threading events; finish.set() in a finally
tests/test_ad1428_s1_deliberation_shadow.py:333-368  _QueuedConnection, C24: queued.finish.set() after a hang guard and an assertion, no finally
tests/test_ad1428_s1_deliberation_shadow.py:363-366 (candidate 8fd35479; :365-368 at 431efbf8, the same text)  R-X3's SEARCH, once in the file
tests/test_ad1428_s1_deliberation_shadow.py:141-155 (candidate)  _BlockedConnection: INSERT waits on a fresh asyncio Event; its release returns at once
cognitive/deliberation_shadow_store.py:290-296 (candidate)  record(): wait_for(_measure_and_append(), RECORD_TIMEOUT_SECONDS); except Exception -> False
cognitive/deliberation_shadow_store.py:136-139, :249-259 (candidate)  _release awaits the connection's release; append's INSERT, prune, commit in a try with _release in its finally
tests/test_ad1428_s1_deliberation_shadow.py:380-392  _Watched: each INSERT's event set in a finally
tests/test_ad1428_s1_deliberation_shadow.py:151-154, :620-648  C10, C17, C22: waits on a fresh asyncio.Event(), ended by one cancel
```

## 17. Absence Verified (2026-12-20, candidate overlay)

```
A1 CLAIM: nothing in src reads the settle rows as a measure
   RUN:   Grep "SETTLEMENT_EVENT|held_conflict_settle|retraction_shadow|retraction_measure" src/probos
   FOUND: retraction_rule.py:44 (docstring), :116 (definition), :285 (row size), :544 (the write)
   HOLDS: yes; the only other reader is the rule's own event check by category (:502)
A2 CLAIM: neither flag is armed in the repo config
   RUN:   Grep "retraction_rule|open_conflicts_enabled|deliberation_metrics" config/system.yaml
   FOUND: no match
   HOLDS: yes
A3 CLAIM: no "baseline report" exists in src (section 20, item 1)
   RUN:   Grep "baseline report|deliberation_shadow\.read|DeliberationShadowStore" src/probos
   FOUND: deliberation_shadow_store.py:61, :300 (the two docstrings naming it), :158, :312, :321; storage_declarations.py:371
   HOLDS: yes; no module of that name or role
A4 CLAIM: no protocol in protocols.py describes the pair is_open + query_structured (F4)
   RUN:   Grep "^class |Protocol|query_structured|is_open" src/probos/protocols.py (stacked tree)
   FOUND: event-log protocols at :178, :183, :188 (query_governed; audit_governed_query; log, start, stop); no query_structured or is_open line
   HOLDS: yes; the store keeps its own consumer-local Protocol, as cognitive/ modules do
A5 CLAIM: runtime.py assigns deliberation_shadow once (F3's guard covers every write of it)
   RUN:   Grep "deliberation_shadow|belief_revision\.retraction_rule" src/probos/runtime.py (stacked tree)
   FOUND: :3155 (comment), :3156 (import), :3157 (the assignment), :3159 (argument), :3819 (RetractionRule)
   HOLDS: yes
A6 CLAIM: no eager task factory runs in the repository (R2-2: under one, a read that ends without suspending would
          run its finally before the store assigns it, leaving a done read held until the next reading)
   RUN:   Grep "eager_task_factory|set_task_factory" G:\tmp\bld-2076b, glob *.py
   FOUND: no match
   HOLDS: yes
A7 CLAIM: _StalledLog is the only double this contract adds with a handshake event (R2-1)
   RUN:   Grep "asyncio\.Event|threading\.Event|\.wait\(" prompts/ad-1428-s3b-retraction-without-source.md
   FOUND: seven lines: four in _StalledLog (its two events and two waits), C24's existing guard line in R-X3's SEARCH and REPLACE, and section 16's evidence line on S1's C10, C17 and C22; T15 uses S1's _PairFactory events (section 16)
   HOLDS: yes
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** S1 section 18 handed per-agent stability to S3b (section 20 below). The row format and the source rule are AD-1427's (`cognitive/retraction_rule.py` module docstring); the store form is S1's.
- **External** (one search, from its summary; full texts not read): ["Not All Flips Are Conformity"](https://arxiv.org/pdf/2606.00820) argues that a raw answer-flip rate conflates conformity with an agent's own instability, and controls for a self-reflection baseline; ["The Cost of Consensus"](https://arxiv.org/pdf/2605.00914) separates sycophantic conformity from other debate failures. **Absorbed:** the module docstring says the figure is not a conformity rate and why. **Considered, not in S3b:** a self-reflection control (it needs a probe run, which is S4's Ship Trial scope).
- **Reference projects.** No row of `docs/research/reference-projects.md` matches debate, conformity or sycophancy (Grep); S1 section 18 recorded the overdue rows on the same date. No row changes.
- **Blind spots named.** A settlement pruned from the event log, or pushed out by its `max_rows`, before a reading is never seen (the window is stated in each row); the rule mode is read at boot, so a mode changed by a live config edit is seen after a restart, as the tool sees it; a reading with no measured fan-out (no chats) is never taken; `kept_own` has no source judgement, so it is no comparator for the without-source share; a retraction refused in enforce may be retried with a source and then counted as applied, so the two figures can count one conflict twice.

## 19. Executed-oracle plan (the later call)

In `G:\tmp\arch-oracle-2076` at the candidate: apply sections 6 and 7; run the section 9 focused set at `-n 0`, recording each duration; run the section 8 checks; run M3b-1 to M3b-29 except M3b-26 one at a time against the overlay (each restored before the next; M3b-12 and M3b-24 each cost one 10-second guard) and record killed or survived (a run the campaign stops at its own timeout is neither: record it as not completed, section 8); record the base tree and the sha256 of each changed file as the campaign of record, and which mutants to rerun if a file differs.

## 20. Inconsistencies found in S1 + S2 and #2075 slice 2 (with their round-1 dispositions)

1. **S1's store names a caller that does not exist.** `deliberation_shadow_store.py:61` and `:300` say `read()`'s callers are "the tests and the baseline report"; A3 finds no such report in `src`. **Edited in this slice** (F5): R-D2 and R-D5 say the tests call `read()` and the Captain reads the file directly. The S1 and S2 contracts are not edited.
2. **S1 section 18 hands per-agent stability between rounds to S3b,** but the slice plan's S3b line (comment 7841348940) is the settlement-log measure only. S3b keeps to the slice plan and adds no code for it; R-K1 and R-K2 record that it remains unowned and is a candidate for S4.
3. **S1's builder hard stop "more than 6 direct methods"** (S1 section 5) is reached by S3b's seventh; this contract sets 7 for its own build (section 5).
4. **#2075 slice 2:** none found. The row's fields match its docstring and the tool's two `record` calls.

## Sweep: every sentence that describes behaviour

| Where | Sentence class | Checked against |
|---|---|---|
| `retraction_measure` module docstring | definitions, figures, window, states, limits (their one home) | `measure_retractions`; `retraction_rule.py:188-203`, `:506-548`; `belief_conflicts_tool.py:468-491`; T1 to T4 |
| `RETRACTION_ROWS_READ`, `COUNTING_MODES` docstrings | the bound and its precedent; the modes | `event_log.py:30`; `retraction_rule.py:118` |
| store docstring (R-D1) | the second row, when none, the query the deadline does not cancel, the one-at-a-time read and its task held only while it runs, the write's release limit, the lock and deadline of both writers, the probe's column refusal and addition | R-D3 to R-D5; T6 to T10, T14, T15 |
| `RECORD_TIMEOUT_SECONDS`, `BUSY_TIMEOUT_MS` docstrings (R-D2) | the deadline of both methods; the lock of both writers; `read()`'s callers | R-D5; F5's enumeration (A3) |
| `_WRITE_PROBE` docstring | proves writability and S1's columns; creates only the missing table; a raise leaves nothing | T10, T14; S1's C19 |
| `SettlementLogReader`, `_settlement_rows`, `record_retractions`, `read`, builder docstrings | the two members used; return values, logging, cancellation, the held read and when the store lets go of it (R2-2: R-D4's comment, R-D5's docstring and comments); callers | the code; T6 to T8, T12 |
| hook, runtime, declaration, config comments | reads only, own deadline, boot-time mode, off evaluates no argument, two rows per fan-out, the refused version-1 file | R-W1, R-R1, R-S1; T11, T13, T14 |
| header, sections 1, 3, 11, 13, 15 | off, the deadline, the probe, the tests (each sentence re-read in round 2) | the blocks above |
| trackers and PR paragraph | the figures, the flag, the window, the limits, the unowned stance change | section 3; R-M1; section 20 |

## 21. Review round 1 (gpt-6.1-sol, 13:45-14:04Z): what changed and why

| Finding | Repair | Rejected, and its cost |
|---|---|---|
| F1 the deadline waited for the cancelled read's cleanup | R-D5: the read is a task the store holds (`_settlement_read`, R-D4) and is awaited through `asyncio.shield`, so the deadline stops the wait without cancelling the read; a reading that starts while one runs waits for it, so at most one query per store runs (R-D1 states it). About 6 lines; `create_task` is assigned, so no `unowned-task` row (section 16). Left unbounded: the one running query, until the event log's thread ends it. T8's double now waits for `release` when cancelled | a set of detached reads with a done-callback: one task and one queued statement per fan-out under a stalled log, with no bound; `asyncio.wait` with a remaining-time sum for the write: about the same lines plus clock arithmetic that splits one deadline into two |
| F2 the committing probe wrote into a foreign version-1 file | R-D3: the probe reads no row of S1's `_SELECT` before it creates anything, so a missing column raises and `start()` (unchanged) refuses the file; T10 builds S1's own file; T14 is the refusal | an eighth store method validating the schema (the 7-method limit); a change to `start()` (its AST stays S1's) |
| F3 off evaluated three dependency reads | R-R1: a conditional expression calls the builder only when the flag is on; T13's off case shows the builder is not called | read-detecting getters on a hand-built runtime: a source-shaped test of one statement; the builder spy tests the same fact at a real boot |
| F4 concrete `EventLog` dependency | R-D4: consumer-local `SettlementLogReader` Protocol for the constructor, the builder and `_settlement_rows`; R-D2 drops the `EventLog` import | a protocol in `protocols.py`: a ninth production file for a two-member reader that one module uses (A4) |
| F5 "the baseline report" caller | R-D2 (`BUSY_TIMEOUT_MS`) and R-D5 (`read()` docstring only) | editing the S1 contract (excluded) |
| F6 M3b-23's survival reason | made killable: T15 (C25's handshake, one append and one reading) | keeping the survival with the reason restated: costs nothing, but leaves the lock untested |

T11's trust assertion: with AD-958 off, a trust event on that path could come only from the reading, so it would catch one; S3b gives the store no trust network, so it guards a future change rather than discriminating S3b, and section 3 now says the census tests are the discriminating check. T12 keeps S1's early-return contract; T13's off case is the S3b-specific test.

**Review round 2 (gpt-6.1-sol, 14:25-14:43Z): what changed and why.** Changed: R-D1, R-D4 and R-D5 (REPLACE text only; every SEARCH block is byte-identical), T8 in the new test file, the header's size line, sections 3, 8, 11, 15, 16, 17, 19 and the sweep table. Counts: blocks 12 + 2 and tests 15 functions / 19 cases unchanged; store methods 7; mutants 29 rows (M3b-29 added), 28 run.

| Finding | Repair | Rejected, and its cost |
|---|---|---|
| R2-1 T8's assertions ran before `log.release.set()`, so a failed assertion left both stalled reads for teardown, which waited on them | T8: the three assertions on the stalled readings sit in a `try` whose `finally` sets `log.release`; the reviewer's probe with that cleanup completed after the assertion failed. The other doubles: in this contract only `_StalledLog` waits on an event (A7); T15 uses C25's `_Watched`, which sets each INSERT's event in a `finally`, and its hang guard's cancel ends the other waits; T11 and T13 stop their log and runtime in a `finally`. In S1's file, edited in round 2b (R-X3, R2b-1): C24 has the same shape (`queued.finish.set()` follows a hang guard and an assertion with no `finally`; if the guard times out, the cancelled record's connection release then waits on `finish` after teardown's one cancel); C10, C17 and C22 wait on a fresh event that one cancel ends; C23 sets `finish` in a `finally` | none smaller |
| R2-2 a finished read stayed in `_settlement_read` with its rows until the next fan-out | R-D5: the read runs as `_held_read`, a nested coroutine whose `finally` sets `_settlement_read` to None before the task is done (7 lines with its comment, `record()`'s nested coroutine the precedent); R-D1, R-D4 and R-D5 say the task is held only while it runs. No identity check: the attribute is assigned right after `create_task` and replaced only when None or done, so while the read runs it is the held one. No exception retrieval: `_settlement_rows` returns None on any `Exception`, and a cancelled task has none. Methods stay 7 (a nested def is no direct method, section 16); `create_task` stays assigned, so no new `unowned-task` row. T8 shows the stalled read, awaited after its release, and an awaited read both leave the attribute None (M3b-29; T8 reads the private attribute, as the file already reads the module's `_open`, `_release` and `_INSERT`). M3b-26 is now not run (section 8). Left: under an eager task factory (none, A6) a read that ends without suspending stays held, with [] or None, until the next reading | A, the reviewer's done-callback with an identity check: about the same lines plus a retrieval line, but the callback runs a loop step after the task is done, so a finished read stays held for that step, the identity check guards a reading started within it, and no test reaches that step without depending on callback order; B, clearing after the shield inside the reading: 2 lines, but a read every reading stopped waiting for (the deadline path) stays held until the next fan-out |

**Round 2b (the campaign of record, after round 2): what changed and why.** Changed: R-X3 (new; every other block byte-identical, R-X1 and R-X2 included), the header's revision, size and tests lines, sections 8 (M1-10's note), 9, 13, 16, 17 (A7) and R2-1's row above. Counts: blocks 13 + 2; tests 15 new functions / 19 cases, one S1 function changed; store methods 7; mutants 29 rows, 28 run.

| Finding | Repair | Rejected, and its cost |
|---|---|---|
| R2b-1 S1's C24 hangs in teardown when the deadline is lost: the orchestrator ran S1's campaign mutant M1-10 on the S1 + S2 candidate, and the pytest process did not end in 10 minutes and wrote no junit. With no deadline the INSERT's await is never cancelled, `queued.releasing` is never set, the guard raises before `queued.finish.set()`, and the loop's teardown cancels the pending `record`, whose release waits on `finish` | R-X3: C24's guard and assertion sit in a `try` whose `finally` sets `queued.finish` (the R2-1 shape); the final assertion follows the `finally` unchanged. Today's run is unchanged (the test passes and releases); the reach is injected only. M1-10's killers: section 8 | none smaller |

