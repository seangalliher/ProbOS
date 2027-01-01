# AD-1448: each table says whether it is a history, and a shadow scan reports what changes one

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, after review rounds 1 and 2
**Status:** drafted by reading. I ran no test and no script: line numbers, expected results and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2327. **This change does not end it:** it is slice 1, the shadow step (the issue's design item 5). Slice 2 ends it (section 10a).
**Dependencies:** AD-1445, AD-1446, AD-1447 and BF-1196, whose merges must be in the base. **Read at:** commit `96d0e4dfeefdbd8199ae7590bef3bc7c7d93de45`, tree `3762ee2a8be4c74921f042205e2ccefc8e44488e`. **The builder records the tree id of the base it finds first.** That base is allowed if every existing path of C1 is the same there as at the commit above and each SEARCH matches once; the trackers and the generated documents are rebuilt on the base that is found. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1448, given by the orchestrator (AD-1447 is the highest one drafted; section 14).
**Kind:** one slice. Five changed source files (one of them by the words of a SQL comment), one new script, one new test file, one changed test file, two generated documents. No new setting, no dependency, no table, no query. **Size:** 12 edit blocks in `src/`, 1 in `tests/`, 2 tracker blocks, 2 new files (the script, and 21 test functions with 44 cases).

Design: holds: the kinds are one more field of the declarations that AD-1256 already has, and the scan is a script of its own that no gate step runs, so nothing that the ship or the registry check does today can change; the findings of review rounds 1 and 2 touch words, two tests of T-1 and bounds that were not listed, and none of these choices.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The rule that history is appended and never rewritten (`docs/development/deterministic-ship.md`, invariant 4) is applied by review. No table says whether it is a history, so no check can tell a loss of history from an ordinary update. The registry of AD-1256 records a store's owner, criticality and retention, and nothing about its tables.

## 2. Decisions

### 2.1 The data model: one field on the store declaration

`StoreDeclaration` gets `table_records`, a tuple of `(table, kind, basis)`. The kind is one of three:

| Kind | Means | The basis says |
|---|---|---|
| `history` | rows are appended and not rewritten | what removes rows, if anything does |
| `current-state` | rows are updated in place | the history it comes from, or "No history" and what is lost |
| `working-record` | disposable | why it may go |

**Why on the table and not on the store.** One file holds more than one kind: `ward_room.db` holds `mod_actions` (a history) beside `memberships` (updated in place).

**Why plain tuples.** The checker reads declarations without importing them, and its reader takes literals only (`scripts/check_store_registry.py`, `def _literal`). A tuple of texts needs no change there; a small class would.

**"No history" is a legal basis for a current state.** The issue asks for the history to be named. Where there is none, the declaration has to say so in words, and the report shows the words. That is a declared answer and not an excuse: section 10a lists them for the Captain. **It means that no table keeps a history.** An event of the same change may still be emitted (thread and vote events are), held for a time by JetStream, or kept in an archive.

**A basis speaks of SQL statements.** `probos reset` deletes whole database files: tier 1 `events.db`, tier 2 `cognitive_journal.db`, tier 3 `ward_room.db` after a copy to `archives/`. So a basis may say that no SQL statement removes a row, and not that nothing does. The report says both things above its list of kinds.

### 2.2 What is declared now

The five that the Captain's comment names are in three stores, and each of those stores is declared whole, 20 tables. A store that is half declared would need a second pass over the same code.

| Store | Tables | Change to its declaration |
|---|---|---|
| `ward_room.db` (threads, posts, memberships) | 9 | the schema module `probos.ward_room.models` becomes its companion, which takes it off the baseline |
| `events.db` (events) | 2 | a new declaration; the store was on the baseline |
| `cognitive_journal.db` (the journal) | 9 | the kinds only |

The chat threads (`probos.threads`) are another store and are not in the epic's list. They are slice 2's.

### 2.3 The batch's own tables and triggers

| Table | Kind | Why |
|---|---|---|
| `mod_actions` | history | each erase adds one row with ids, a time and a set reason; no SQL statement changes or removes one, and a full reset deletes the database |
| `post_earlier_bodies` | history | a trigger adds a row at each edit; the SQL statements that remove rows are two triggers, with their post and by the Captain's erase |
| `posts`, `threads` | current state | edited, counted and erased in place |
| `prune_state` | current state | one row, overwritten at each pass |

An erase leaves a marker and no content: the Captain's right to erase (AD-754) comes before the history. The scan still reports the two triggers that delete from `post_earlier_bodies`, because it reports what happens and does not judge it. Slice 2 records them as allowed.

### 2.4 The check, in shadow

`scripts/check_store_traces.py` is a script of its own. It reads the declarations and the tables through the functions of `check_store_registry.py`, so "a table" and "a declaration" mean there what they mean in the registry. It reports four classes:

1. a table without a kind (its store may be declared or not);
2. a change of a table declared as a history: `UPDATE`, `DELETE`, `REPLACE`, an upsert, `DROP TABLE`;
3. a change of a table that no code creates;
4. a record that does not match the code (an unknown kind, a blank basis, a table that its store does not create).

**How it finds a statement.** It walks the syntax tree and reads the strings of `src/` where they are written, whether or not they are passed to `execute`; a constant string that stands alone as a statement, as a docstring does, is not read. So SQL in a named constant or in a local name is read too. A string is split at `;`, `--` comments are dropped, and a statement counts only if the text begins with its verb. Section 2.5 has the bounds. An f-string, a `+`, a `%` or a `.format` is read with a placeholder in each gap. The statements inside a trigger's body are read as changes by that trigger.

**Two things differ from what the request expected.**

- **It is not inside `check_store_registry.py`.** The registry check runs in the gate's preflight; a second script leaves that step's file, exit code and time as they are.
- **Slice 1 can fail one test.** `test_the_committed_report_is_current` fails when a change of SQL or of a declaration left the report out of date, as the ledger's and the settings reference's tests do. The cure is one command, which the message names. Findings fail nothing. The report holds no line numbers, so that moved code does not make it stale.

**The switch for slice 2 is one line:** `SHADOW = True` becomes `False`. Then a run with a finding exits 1 (T-1: `test_findings_do_not_fail_the_run_until_the_switch_is_turned`).

### 2.5 What the scan cannot see

The report prints this list with the counts that the scan can take. The cases as read:

| Shape | In this tree | Search |
|---|---|---|
| The table is in a variable | 1: `f"UPDATE {table} SET net_score ..."` in `ward_room/messages.py`, which changes `posts` or `threads` | `(UPDATE\|DELETE FROM\|INTO\|TABLE)` followed by `{` or by the end of the string |
| The text has gaps, but not in the table's place: read | 13 `UPDATE` or `DELETE` (12 f-strings, and one `+` in `ward_room/threads.py`) | the list of all `UPDATE`, `DELETE FROM` lines |
| The statement is handed over in a name or by an expression | 261 calls in 91 modules in the report of candidate r1, some of them not of a database; the count that holds is read from R2. A string of this source is read where it stands | `.execute(`, `.executemany(`, `.executescript(` followed by a name |
| A `.sql` file, or SQL read from a file | none (`test_the_real_tree_has_no_tracked_sql_files` holds the first) | section 14 |
| A change written after `WITH` | none; three `WITH` queries, all reads | `WITH name AS` |
| A removal by a foreign key (`ON DELETE CASCADE`) | none | `ON DELETE` |
| A whole file that is deleted or replaced | `probos reset`: 2 files in tier 1 (`events.db` is one), 19 in tier 2, 2 databases in tier 3; a restore | `RESET_TIERS` in `__main__.py` |
| Stores that are no SQLite table | ChromaDB (12 calls of `delete`, `update` or `upsert` on a collection in 3 files), JSON and JSONL files | `collection.(delete\|update\|upsert)(` |
| Scripts and tools outside `src/` | not read | by design |
| A `/* */` comment before or between the first words of a statement: only `--` comments are dropped | none | `/*`: each hit is a glob, a path, prose or JavaScript |
| A `--` inside a quoted text hides the rest of its line; a `;` inside one parts an `INSERT` from its `DO UPDATE` | none found | a quoted text with `--` or `;` beside SQL words or after `=`, `,` or `(` |
| The table is filled in by `%(name)s` or by another form than `%s`, or by a `.format` field with a conversion, a format or an index | none | `FROM`, `UPDATE`, `INTO` or `TABLE` followed by `%(`, by `%` and a letter that is not `s`, or by `{name` and one of `!`, `:`, `[` |
| `INSERT OR IGNORE`, `OR ABORT`, `OR FAIL` or `OR ROLLBACK` that ends in `DO UPDATE` | none | the four, and `DO UPDATE` before the next `;`, over lines |
| An `UPDATE` whose `SET` does not follow the table's name at once: after an alias, `INDEXED BY name`, `NOT INDEXED`, a database in front, or a quoted name with a space or another sign | none | `UPDATE name AS`, `INDEXED BY`, `NOT INDEXED`, `UPDATE name.name SET`, `UPDATE` and a quote |
| The first change in the body of a trigger whose name is quoted | none | `CREATE TRIGGER` followed by a quote |
| A change put together from parts of words, in a module that holds none of `UPDATE`, `DELETE`, `REPLACE`, `DROP` and `execute` | none found | the halves of the verbs as strings of their own |
| A constant string that stands alone as a statement | nothing receives it, except a docstring through `__doc__` | not searched |

The last eight rows come from the two review rounds, or from the check of their lists against the script. They are written down here and in the report; section 9a has the repair (R1).

**A database in front of the table misleads the other changes.** In `DELETE FROM main.entries`, and in the same form of a `REPLACE`, an upsert or a `DROP TABLE`, the scan takes `main` for the table. The change then shows as one of a table that no code creates, or, if some module creates a table with the database's name, as a change of that table. `src/` holds no such statement today (search: each verb followed by `name.name`).

It also cannot say whether a statement is ever run, or whether a removal leaves a marker. It does not say when a source file could not be read (section 9a, R2). `ALTER TABLE` is not looked at: it adds or renames and removes no row.

**False findings are possible in one direction.** A sentence in a string that begins with the words of a statement (for example "Delete from the list") is taken for one. It then shows in the report, where a reader sees it. The list of tables has a case of the same sort: the registry's reader takes `CREATE TABLE` in a SQL comment for a table, and candidate r1 listed a table named `and`. S-6 rewords that comment, and T-1 holds that this one row does not come back (`test_no_table_named_and_is_listed_for_workforce`). Another comment of that sort would show as a new row of the report, for a reader to see; no other table name is refused.

### 2.6 The comparison with a trigger (the Captain's note)

SQLite can refuse a change itself: `CREATE TRIGGER x_no_update BEFORE UPDATE ON x BEGIN SELECT RAISE(ABORT, '...'); END;`, and the same for `DELETE`. **The ship has this already on ten tables in three stores:** 30 such triggers in `cognitive/elastic_team_store.py`, `cognitive/profile_qualification_store.py` and `cognitive/repair_evidence_store.py`. The batch's Ward Room triggers are another sort: they carry a removal through and refuse nothing.

| | The scan | A trigger |
|---|---|---|
| Sees SQL built from parts, and another program that opens the file | no | yes |
| Sees a `DROP TABLE`, or a file that is deleted | the first | no |
| Acts | before the merge | while the ship runs, as an exception in the writer |
| `REPLACE` | yes | only with a third trigger, before the insert, as those stores have; by default SQLite fires no delete trigger for it |
| Cost | the scan's time | three triggers for each table, and a way through for retention and the erase |

**The last cell is the hard part.** Events, the journal and the earlier bodies are pruned on purpose, so a plain refusal would stop their retention. Slice 2 decides one question: from which histories no SQL statement removes a row (a reset of the whole file is no obstacle, because no trigger sees it). For those a trigger is cheap, and the ten tables above show the form. A trigger with a way through for retention is a later slice, if the report shows a need. None is built here.

### 2.7 Rejected, each heavier than this slice needs

- A second manifest: the issue rules it out.
- The kinds in `store-baseline.yaml` for stores that are not declared: the baseline is a list that has to shrink.
- A new report-only rule inside the registry check: it would add the scan to each preflight now, for findings that stop nothing.
- A SQL parser: a dependency, for statements that five patterns name.
- Teaching the registry's reader to skip SQL comments: it changes what the gate's step reads, for one comment.
- Line numbers in the report: each moved line would make it stale.
- The issue's "one commit helper" (design item 3): none of the "Done when" lines asks for it.

### 2.8 Why it is one slice

Slice 2 declares what this report lists, so it cannot be written before the report is read.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-6, T-1, T-2 and the two generated documents, subject `AD-1448: each table says whether it is a history, and a shadow scan reports what changes one (#2327)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2327.`

**Generated documents, after the blocks of C1 (two), in this order:** `PY scripts/check_store_registry.py --update-baseline`, then `PY scripts/check_store_traces.py --write`. Expected:

- **`docs/development/store-baseline.yaml`:** 15 lines go and none comes: the row `probos.substrate.event_log` (4 lines) and the row `probos.ward_room.models` (11 lines). Anything else in this diff is a stop.
- **`docs/development/store-trace-report.md`:** a new file. Its numbers by reading: 187 tables in 77 modules; 20 with a kind and 167 without; 17 changes of a history in 11 rows; 3 changes of a table that no code creates (`authority_meta_v1`, `completion_value_resolutions_legacy`, `completion_calibration_spends_legacy`, each the old copy of a table that a migration drops); 0 records that do not match; 1 table in a variable; 277 lines. (Candidate r1 had 188 tables, 168 without a kind and 269 lines, with the comment that S-6 rewords.) **The run decides.** A number that differs goes to the Architect with the report and is not a stop, except one: a record that does not match the code.

No other generated document moves: no setting, route, event type or class of `src/` is added.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than the block of T-2, that needs a change to pass; any run that would touch the vessel's live data.

### S-1: `src/probos/storage/declarations.py` (8 blocks)

S-1.1, what reads the new field (base `:27`).

SEARCH:
```python
byte-level behaviour is unchanged by this module's existence.
```
REPLACE:
```python
byte-level behaviour is unchanged by this module's existence.

AD-1448 (#2327): ``table_records`` has one reader, and it is no part of the ship.
``scripts/check_store_traces.py`` compares the kinds with the SQL of the source
and writes a report.
```

S-1.2, the public name (base `:56`).

SEARCH:
```python
    "BACKUP_DISPOSITIONS",
```
REPLACE:
```python
    "BACKUP_DISPOSITIONS",
    "RECORD_KINDS",
```

S-1.3, the three kinds (base `:105`).

SEARCH:
```python
#: Sentinel ``lifecycle_owner`` meaning "nothing calls start()/stop()".
```
REPLACE:
```python
#: AD-1448 (#2327): what a table is. ``history`` is appended and not rewritten; its basis says what removes rows.
#: ``current-state`` is updated in place; its basis names the history it comes from, or says that there is none.
#: ``working-record`` is disposable; its basis says why.
RECORD_KINDS: Final[frozenset[str]] = frozenset(
    {"history", "current-state", "working-record"}
)

#: Sentinel ``lifecycle_owner`` meaning "nothing calls start()/stop()".
```

S-1.4, the class's own words (base `:124`).

SEARCH:
```python
    the canonical path, connection, transaction, or lifecycle.
```
REPLACE:
```python
    the canonical path, connection, transaction, or lifecycle.

    ``table_records`` says what each table of the store is: ``(table, kind,
    basis)``, with a kind of ``RECORD_KINDS`` (AD-1448). Plain texts, so that a
    script can read them without an import. Empty means not yet declared.
```

S-1.5, the field (base `:140`).

SEARCH:
```python
    companion_schema_modules: tuple[str, ...] = ()
```
REPLACE:
```python
    companion_schema_modules: tuple[str, ...] = ()
    table_records: tuple[tuple[str, str, str], ...] = ()
```

S-1.6, the mapping (base `:161`). A declaration without kinds keeps its mapping (`test_declaration_without_companion_preserves_exact_mapping`).

SEARCH:
```python
                self.companion_schema_modules
            )
        return payload
```
REPLACE:
```python
                self.companion_schema_modules
            )
        if self.table_records:
            payload["table_records"] = [list(record) for record in self.table_records]
        return payload
```

S-1.7, the check of one record (base `:182`).

SEARCH:
```python
def declaration_errors(declaration: StoreDeclaration) -> tuple[str, ...]:
```
REPLACE:
```python
def _table_record_problems(where: str, records: object) -> list[str]:
    """AD-1448: every schema problem with a declaration's ``table_records``."""
    if not isinstance(records, tuple):
        return [f"{where}: 'table_records' must be a tuple of (table, kind, basis)"]
    problems: list[str] = []
    seen: set[str] = set()
    for record in records:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or any(not isinstance(text, str) or not text.strip() for text in record)
        ):
            problems.append(f"{where}: table record {record!r} must be three texts that are not blank")
            continue
        table, kind, _basis = record
        if kind not in RECORD_KINDS:
            problems.append(f"{where}: table {table!r} has the kind {kind!r}, not one of {sorted(RECORD_KINDS)}")
        if table in seen:
            problems.append(f"{where}: table {table!r} is declared twice")
        seen.add(table)
    return problems


def declaration_errors(declaration: StoreDeclaration) -> tuple[str, ...]:
```

S-1.8, its call (base `:267`).

SEARCH:
```python
    return tuple(problems)
```
REPLACE:
```python
    problems.extend(_table_record_problems(where, declaration.table_records))
    return tuple(problems)
```

### S-2: `src/probos/ward_room/storage_declarations.py` (1 block)

Base: the end of the one declaration.

SEARCH:
```python
            "in this slice measures or prunes them."
        ),
```
REPLACE:
```python
            "in this slice measures or prunes them."
        ),
        companion_schema_modules=("probos.ward_room.models",),
        table_records=(
            ("channels", "current-state", "No history: a channel is archived in place."),
            (
                "threads",
                "current-state",
                "No history of its flags and counters. Title and body are written once. A retention pass can archive a "
                "thread before it goes; an erase leaves a row in mod_actions and no text.",
            ),
            (
                "posts",
                "current-state",
                "From post_earlier_bodies for an earlier text. An erase blanks the post and leaves a row in "
                "mod_actions, without content (AD-754).",
            ),
            (
                "endorsements",
                "current-state",
                "No history: a vote is changed or withdrawn in place, and goes with its thread.",
            ),
            (
                "memberships",
                "current-state",
                "No history: role and last_seen are set in place, and leaving a channel removes the row "
                "(#2312, #2325).",
            ),
            (
                "credibility",
                "current-state",
                "From posts and endorsements for the totals. No history of the restrictions.",
            ),
            (
                "prune_state",
                "current-state",
                "No history: one row with the time of the last completed retention pass.",
            ),
            (
                "post_earlier_bodies",
                "history",
                "A trigger adds a row at each edit. Rows go with their post, and by the Captain's erase, which comes "
                "first (AD-754).",
            ),
            (
                "mod_actions",
                "history",
                "One row for each erase: ids, a time and a set reason, no text. No SQL statement changes or removes "
                "one; a full reset (tier 3) copies the database to archives/ and deletes it.",
            ),
        ),
```

### S-3: `src/probos/substrate/storage_declarations.py` (1 block)

Base `:16`. `boot_infrastructure` starts the log without a guard (`await event_log.start()`), so the ship does not start without it: `REQUIRED`. The field is a record and nothing reads it.

SEARCH:
```python
    StoreDeclaration(
        id="substrate.vessel-clock",
```
REPLACE:
```python
    StoreDeclaration(
        id="substrate.event-log",
        title="Event log",
        owner_module="probos.substrate.event_log",
        owner_symbol="EventLog",
        canonical_path="events.db",
        criticality=StoreCriticality.REQUIRED,
        lifecycle_owner="probos.startup.infrastructure.boot_infrastructure",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "event_log.retention_days (default 7, in days the ship ran) and "
            "event_log.max_rows (default 100,000), by EventLog.prune about "
            "once an hour while the ship runs."
        ),
        notes=(
            "Reset tier 1 (a soft reset) removes the file, and the ids of the "
            "new log start again at 1."
        ),
        table_records=(
            (
                "events",
                "history",
                "One row for each event, in a hash chain. The retention pass removes the oldest rows and leaves the "
                "truncation anchor (BF-942); wipe() empties the log.",
            ),
            (
                "events_truncation_anchor",
                "current-state",
                "From events: the last row that the last retention pass removed. Each pass overwrites the one before, "
                "so earlier passes have no history here.",
            ),
        ),
    ),
    StoreDeclaration(
        id="substrate.vessel-clock",
```

### S-4: `src/probos/cognitive/storage_declarations.py` (1 block)

Base: the end of the declaration `cognitive.journal`.

SEARCH:
```python
            "no upstream to replay it from."
        ),
```
REPLACE:
```python
            "no upstream to replay it from."
        ),
        table_records=(
            (
                "journal",
                "history",
                "One row for each model call. The retention pass removes old rows and leaves no marker; wipe() empties "
                "the table.",
            ),
            ("chain_traces", "history", "One row for each chain step. The retention pass leaves no marker."),
            ("causal_templates", "history", "One row for each template. The retention pass leaves no marker."),
            (
                "optimization_proposals",
                "current-state",
                "From optimization_decisions for what the watchdog decided. Otherwise no history: a proposal is "
                "replaced whole as it is decided, applied or reverted.",
            ),
            (
                "optimization_decisions",
                "history",
                "One row for each watchdog observation. No SQL statement changes or removes one; a reset of tier 2 "
                "or 3 deletes the database.",
            ),
            ("cycle_causes", "history", "One row for each cycle. The retention pass leaves no marker."),
            ("cycle_posts", "history", "One row for each post of a cycle. The retention pass leaves no marker."),
            (
                "crew_attention_shadow",
                "working-record",
                "A shadow measurement (AD-1393). It decides nothing and can be measured again.",
            ),
            ("ward_room_reads", "history", "One row for each read. The retention pass leaves no marker."),
        ),
```

### S-5: new file `scripts/check_store_traces.py`

```python
#!/usr/bin/env python
"""Report what changes a table in place, beside what each table is declared to be (AD-1448, #2327).

The principle is that nothing on the ship changes without a trace. A store declaration (AD-1256) says with
``table_records`` whether a table is a ``history``, a ``current-state`` or a ``working-record``. This script compares
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.

**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.

Usage::

    python scripts/check_store_traces.py            # the counts
    python scripts/check_store_traces.py --write    # write the report
    python scripts/check_store_traces.py --check    # exit 1 when the report is out of date (writes nothing)

How a statement is found
------------------------
Each string of the source is read where it is written, passed to ``execute`` or not: as a constant, an f-string, a
``+``, a ``%`` or a ``.format``, with a placeholder in each gap. A constant that stands alone as a statement, as a
docstring does, is not read. A string is split at ``;`` without its ``--`` comments, and a statement counts when the
text begins with its verb. A trigger's body is read as changes that the trigger makes. What this misses is printed in
the report, by ``_unseen_lines``.

The tables and the declarations come from ``check_store_registry.py``, so the two scripts cannot disagree on what a
table is. ``probos`` is not imported, for the reasons that script gives.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import re
import sys
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

_ROOT = Path(__file__).absolute().parent.parent
_SRC = _ROOT / "src"
REPORT = _ROOT / "docs" / "development" / "store-trace-report.md"

#: While True, findings are reported and fail nothing. Slice 2 of #2327 sets it to False.
SHADOW = True

HISTORY = "history"
#: The same three as ``probos.storage.declarations.RECORD_KINDS``; a test holds the two equal.
RECORD_KINDS = (HISTORY, "current-state", "working-record")
UNDECLARED = "undeclared"

_DECLARATION_MODULE = "storage_declarations"
_EXECUTE = frozenset({"execute", "executemany", "executescript"})

#: A module without any of these words holds no change and no call that could make one.
_WORDS = re.compile(r"UPDATE|DELETE|REPLACE|DROP|execute", re.IGNORECASE)
_COMMENT = re.compile(r"--[^\n]*")
_HOLE = re.compile(r"\{[A-Za-z0-9_.]*\}")
_LEAD = re.compile(r"^(?:\s|\{\})+")
_TRIGGER = re.compile(
    r"CREATE\s+(?:TEMP\s+|TEMPORARY\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>\w+).*?\bBEGIN\b",
    re.IGNORECASE | re.DOTALL,
)
_NAME = r"[\"'`\[]?(?P<table>(?:\{\}|[A-Za-z0-9_])+)"
_CHANGES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("delete", re.compile(r"DELETE\s+FROM\s+" + _NAME, re.IGNORECASE)),
    ("update", re.compile(r"UPDATE\s+(?:OR\s+[A-Za-z]+\s+)?" + _NAME + r"[\"'`\]]?\s+SET\b", re.IGNORECASE)),
    ("replace", re.compile(r"(?:INSERT\s+OR\s+)?REPLACE\s+INTO\s+" + _NAME, re.IGNORECASE)),
    ("upsert", re.compile(r"INSERT\s+INTO\s+" + _NAME + r".*?\bDO\s+UPDATE\b", re.IGNORECASE | re.DOTALL)),
    ("drop", re.compile(r"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?" + _NAME, re.IGNORECASE)),
)


@dataclass(frozen=True, order=True)
class Change:
    """One statement that changes or removes rows, and where it is written."""

    table: str
    verb: str
    module: str
    where: str


@dataclass
class Scan:
    """What the source holds and what the declarations say."""

    stores: dict[str, tuple[str, ...]]
    owners: dict[str, str] = field(default_factory=dict)
    records: dict[tuple[str, str], tuple[str, str]] = field(default_factory=dict)
    changes: list[Change] = field(default_factory=list)
    unseen: list[Change] = field(default_factory=list)
    handed_over: Counter[str] = field(default_factory=Counter)
    mismatches: list[str] = field(default_factory=list)


# -- Reading ----------------------------------------------------------------------------------------------------------


def _registry_checker() -> ModuleType:
    """``check_store_registry.py`` by its path: the gate runs scripts with ``-P``, so a plain import finds nothing."""
    name = "_store_registry_of_traces"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, _ROOT / "scripts" / "check_store_registry.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # before it runs: its dataclasses look their module up here
        spec.loader.exec_module(module)
    return sys.modules[name]


def scan(src_root: Path) -> Scan:
    """Read the declarations and every module under ``src_root``. What the registry check refuses is left to it."""
    registry = _registry_checker()
    index = registry.build_symbol_index(src_root)
    found = Scan(stores=registry.detect_stores(index))
    names, _ = registry.read_declaration_modules(src_root)
    declarations, _ = registry.read_declarations(names, index, src_root)
    for declaration in declarations:
        _take_records(found, declaration)
    for module, source in index.sources.items():
        if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE and _WORDS.search(source):
            _read_module(found, module, ast.parse(source))
    found.changes.sort()
    found.unseen.sort()
    return found


def _take_records(found: Scan, declaration: dict[str, Any]) -> None:
    """Take the kinds of one declaration, and note each record that does not match the code."""
    store = str(declaration.get("id"))
    companions = declaration.get("companion_schema_modules", ())
    modules = [str(declaration.get("owner_module")), *(companions if isinstance(companions, tuple) else ())]
    found.owners.update(dict.fromkeys(modules, store))
    records = declaration.get("table_records", ())
    if not isinstance(records, tuple):
        found.mismatches.append(f"{store}: table_records is not a literal tuple")
        return
    for record in records:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or any(not isinstance(text, str) or not text.strip() for text in record)
        ):
            found.mismatches.append(f"{store}: {record!r} is not three texts that are not blank")
            continue
        table, kind, basis = record
        homes = [module for module in modules if table in found.stores.get(module, ())]
        if kind not in RECORD_KINDS:
            found.mismatches.append(f"{store}: {table} has the unknown kind {kind!r}")
        elif not homes:
            found.mismatches.append(f"{store}: no code of this store creates {table}")
        elif (homes[0], table) in found.records:
            found.mismatches.append(f"{store}: {table} is declared twice")
        else:
            found.records.update({(home, table): (kind, basis) for home in homes})


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        for statement, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(statement)
                if match is not None:
                    change = Change(match["table"], verb, module, place)
                    (found.unseen if "{}" in change.table else found.changes).append(change)
                    break
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _EXECUTE:
            if node.args and _render(node.args[0], []) is None:
                found.handed_over[module] += 1


def _texts(node: ast.AST, where: str) -> Iterator[tuple[str, str]]:
    """Each string under ``node`` once, whole, with the class and function that hold it. No lone constant."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):
            continue
        holes: list[ast.AST] = []
        text = _render(child, holes)
        if text is not None:
            yield where, text
            for hole in holes:
                yield from _texts(hole, where)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield from _texts(child, f"{where}.{child.name}" if where else child.name)
        else:
            yield from _texts(child, where)


def _render(node: ast.AST, holes: list[ast.AST]) -> str | None:
    """The text of a string expression with ``{}`` for each part that is no text, or None when none of it is text.

    The parts that became ``{}`` are added to ``holes``, so that a string inside one of them is read as well.
    """
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for piece in node.values:
            text = _render(piece, holes)
            if text is None:
                holes.append(piece)
            parts.append("{}" if text is None else text)
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        sides = [(side, _render(side, holes)) for side in (node.left, node.right)]
        if all(text is None for _, text in sides):
            return None
        holes.extend(side for side, text in sides if text is None)
        return "".join("{}" if text is None else text for _, text in sides)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        text = _render(node.left, holes)
        if text is None:
            return None
        holes.append(node.right)
        return text.replace("%s", "{}")
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        text = _render(node.func.value, holes)
        if text is not None:
            holes.extend([*node.args, *(keyword.value for keyword in node.keywords)])
        return text
    return None


def _statements(sql: str) -> Iterator[tuple[str, str]]:
    """Each statement of ``sql`` from its first word on, with the name of the trigger whose body holds it, or ''."""
    trigger = ""
    for part in _HOLE.sub("{}", _COMMENT.sub(" ", sql)).split(";"):
        statement = _LEAD.sub("", part)
        opened = _TRIGGER.match(statement)
        if opened is not None:
            trigger = opened["name"]
            statement = _LEAD.sub("", statement[opened.end():])
        elif statement.strip().upper() == "END":
            trigger = ""
        yield statement, trigger


# -- Comparing --------------------------------------------------------------------------------------------------------


def _homes(found: Scan, change: Change) -> list[str]:
    """The modules whose table ``change`` means: its own if that one creates the table, else each that does."""
    homes = [module for module, tables in found.stores.items() if change.table in tables]
    return [change.module] if change.module in homes else homes


def kinds_of(found: Scan, change: Change) -> set[str]:
    """The kinds of the table that ``change`` means; empty when no code creates it."""
    return {found.records.get((home, change.table), (UNDECLARED, ""))[0] for home in _homes(found, change)}


def history_changes(found: Scan) -> list[Change]:
    """Changes of a table declared as a history."""
    return [change for change in found.changes if HISTORY in kinds_of(found, change)]


def orphan_changes(found: Scan) -> list[Change]:
    """Changes of a table that no code creates."""
    return [change for change in found.changes if not kinds_of(found, change)]


def bare_tables(found: Scan) -> list[tuple[str, str]]:
    """``(module, table)`` of each table without a kind."""
    return sorted(
        (module, table)
        for module, tables in found.stores.items()
        for table in tables
        if (module, table) not in found.records
    )


def findings(found: Scan) -> dict[str, int]:
    """How many findings each class has. These are what fails a run once ``SHADOW`` is False."""
    return {
        "tables without a kind": len(bare_tables(found)),
        "changes of a history": len(history_changes(found)),
        "changes of a table that no code creates": len(orphan_changes(found)),
        "records that do not match the code": len(found.mismatches),
    }


# -- The report -------------------------------------------------------------------------------------------------------


def _row(*cells: object) -> str:
    return "| " + " | ".join(str(cell).replace("|", "\\|") for cell in cells) + " |"


def _table(header: tuple[str, ...], rows: list[tuple[object, ...]]) -> list[str]:
    if not rows:
        return ["None.", ""]
    return [_row(*header), "|" + "---|" * len(header), *(_row(*row) for row in rows), ""]


def _counted(changes: list[Change]) -> list[tuple[object, ...]]:
    return [
        (change.table, change.verb, change.module, change.where, count)
        for change, count in sorted(Counter(changes).items())
    ]


def _verbs(found: Scan, module: str, table: str) -> str:
    verbs = Counter(
        change.verb for change in found.changes if change.table == table and module in _homes(found, change)
    )
    return ", ".join(f"{verb} {count}" for verb, count in sorted(verbs.items())) or "none"


def _unseen_lines(found: Scan) -> list[str]:
    """What this scan misses, with the counts it can take."""
    return [
        f"**The table is in a variable: {len(found.unseen)}.** Each of these changes some table, and the scan does not "
        "know which.",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(found.unseen)),
        f"**The statement is handed over in a name or by an expression: {found.handed_over.total()} calls of execute, "
        f"executemany or executescript, in {len(found.handed_over)} modules.** Some are no database calls. A statement "
        "that is a string of this source is read where it is written, so it is in the tables above. One that comes "
        "from a file, a database or a person is not.",
        "",
        "**Not counted, and not seen:**",
        "",
        "- a statement whose verb is in a variable, whose words are joined from a list, or that follows WITH;",
        "- an UPDATE whose SET does not follow the table's name at once: after an alias, INDEXED BY, NOT INDEXED, a "
        "database in front, or a quoted name with a space or another sign;",
        "- the table of any other change that names its database in front: the scan takes the database for the table, "
        "so the change shows for a table that no code creates, or for one that has the database's name;",
        "- a statement with a `/* */` comment before or between its first words; the rest of a line after a `--` "
        "inside a quoted text; a DO UPDATE after a `;` inside one;",
        "- a table that is filled in by `%(name)s` or another form than `%s`, or by a `.format` field with a "
        "conversion, a format or an index;",
        "- an INSERT OR IGNORE, OR ABORT, OR FAIL or OR ROLLBACK that ends in DO UPDATE;",
        "- the first change in the body of a trigger whose name is quoted;",
        "- a change put together from parts of words, in a module that holds none of UPDATE, DELETE, REPLACE, DROP and "
        "execute;",
        "- a constant string that stands alone as a statement: nothing receives it, except a docstring through "
        "`__doc__`;",
        "- rows that a foreign key removes;",
        "- a file that is deleted or replaced as a whole, as `probos reset` and a restore do;",
        "- scripts and tools outside `src/`;",
        "- stores that are no SQLite table: JSON and JSONL files, and ChromaDB.",
        "",
        "ALTER TABLE is not looked at. The scan does not know whether a statement is ever run, nor whether a removal "
        "leaves a marker. A sentence in a string that begins with the words of a statement is taken for one.",
        "",
    ]


def render(found: Scan) -> str:
    """The report as ASCII text. No line numbers and no date, so that only a change of its subject changes it."""
    tables = sum(len(names) for names in found.stores.values())
    declared = sorted((table, module, *record) for (module, table), record in found.records.items())
    lines = [
        "# Store trace report",
        "",
        "Generated by `python scripts/check_store_traces.py --write` (AD-1448, #2327). Do not edit it by hand.",
        "",
        "Each table of the ship is to be declared as one of three kinds, with `table_records` in the "
        "`storage_declarations.py` beside its owner: a `history` is appended and not rewritten, a `current-state` is "
        "updated in place, a `working-record` is disposable.",
        "",
        "**This is a shadow report: its findings fail nothing.**" if SHADOW else "**Its findings fail the check.**",
        "",
        "## Counts",
        "",
        *_table(
            ("What", "Count"),
            [
                ("modules that create a table", len(found.stores)),
                ("tables", tables),
                ("tables with a kind", len(declared)),
                *findings(found).items(),
                ("changes whose table is in a variable", len(found.unseen)),
            ],
        ),
        "## Changes of a history",
        "",
        "Each needs an answer: a removal that is meant to be there, or a repair.",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(history_changes(found))),
        "## Changes of a table that no code creates",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(orphan_changes(found))),
        "## Records that do not match the code",
        "",
        *([f"- {line}" for line in found.mismatches] or ["None."]),
        "",
        "## Tables with a kind",
        "",
        "A basis speaks of SQL statements: `probos reset` can delete the whole file, and a restore can replace it. "
        "\"No history\" means that no table keeps one; an event of the same change may be emitted, or archived "
        "elsewhere.",
        "",
        *_table(
            ("Table", "Kind", "Store", "Changes in code", "Basis"),
            [
                (table, kind, found.owners[module], _verbs(found, module, table), basis)
                for table, module, kind, basis in declared
            ],
        ),
        "## Tables without a kind",
        "",
        *_table(
            ("Table", "Module", "Store", "Changes in code"),
            [
                (table, module, found.owners.get(module, "not declared"), _verbs(found, module, table))
                for module, table in bare_tables(found)
            ],
        ),
        "## What this report cannot see",
        "",
        *_unseen_lines(found),
    ]
    text = "\n".join(lines).rstrip("\n") + "\n"
    return text.encode("ascii", "backslashreplace").decode("ascii")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report what changes a table in place (shadow)")
    parser.add_argument("--write", action="store_true", help="write the report")
    parser.add_argument("--check", action="store_true", help="exit 1 when the report is out of date (writes nothing)")
    parser.add_argument("--src-root", metavar="PATH", default=str(_SRC))
    parser.add_argument("--report", metavar="PATH", default=str(REPORT))
    args = parser.parse_args(argv)

    report = Path(args.report)
    found = scan(Path(args.src_root))
    text = render(found)
    counts = findings(found)
    if args.write:
        report.write_text(text, encoding="ascii", newline="\n")
    print("store traces: " + ", ".join(f"{count} {name}" for name, count in counts.items()))
    if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):
        print(f"STALE: {report} is out of date. Run: python scripts/check_store_traces.py --write", file=sys.stderr)
        return 1
    if any(counts.values()) and not SHADOW:
        print("store traces: a finding has no answer; see the report", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### S-6: `src/probos/workforce.py` (1 block)

One line of a SQL comment inside `_SCHEMA` (base `:1422`). The registry's reader looks for `CREATE TABLE` and a word, and takes the `and` of this comment for a table. The next line of the comment stays, and the sentence still reads. SQLite keeps the comment in the stored text of a new database's `work_items`; an existing database keeps the old words. The search found two tests that compare that text, `test_ad1347_s1_agent_work` and `test_distribution`. Each compares one new database with itself, before and after an action, and neither holds the old words or an older copy of the schema, so both stay compatible with the reworded comment, by reading (section 14).

SEARCH:
```python
    -- AD-1176: appended last so a fresh CREATE TABLE and the ALTER TABLE
```
REPLACE:
```python
    -- AD-1176: appended last so a fresh table and the ALTER TABLE
```

### T-1: new file `tests/test_ad1448_store_trace_report.py`

```python
"""AD-1448 (#2327): each table says whether it is a history, and a shadow scan reports what changes one.

The scan is asked about small trees that hold one planted statement each, and about the committed tree. Nothing here
opens a database.
"""

from __future__ import annotations

import functools
import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

from probos.storage import declarations as model

_ROOT = Path(__file__).absolute().parent.parent
_SRC = _ROOT / "src"

SCHEMA = "CREATE TABLE IF NOT EXISTS entries (id INTEGER PRIMARY KEY, body TEXT);"
DELETE = "db.execute('DELETE FROM entries')"
READ = "db.execute('SELECT body FROM entries')"

_DECLARATION = """\
STORE_DECLARATIONS = (
    StoreDeclaration(
        id="layer.logbook",
        title="Logbook",
        owner_module="probos.logbook",
        owner_symbol="Logbook",
        canonical_path="logbook.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="unowned",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        table_records={records},
    ),
)
"""

_BASELINE = """\
schema_version: 1
baseline_id: test
tracking_issue: 1302
review:
  owner: AD-1448
  rationale: a small tree
  review_by: when it is empty
undeclared_stores: []
"""


@functools.lru_cache(maxsize=None)
def _script(name: str) -> types.ModuleType:
    """A script by its path: ``scripts/`` is no package, and its dataclasses look their module up by name."""
    spec = importlib.util.spec_from_file_location(f"ad1448_{name}", _ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _traces() -> types.ModuleType:
    return _script("check_store_traces")


@functools.lru_cache(maxsize=None)
def _real() -> Any:
    """The committed tree, read once for all tests of this file."""
    return _traces().scan(_SRC)


def _records(kind: str = "history") -> str:
    return repr((("entries", kind, "one row for each entry"),))


def _module(body: str, schema: str = SCHEMA) -> str:
    return (
        f'_SCHEMA = """\n{schema}\n"""\n\n\n'
        "class Logbook:\n"
        "    def change(self, db, table, rest):\n"
        f"        {body}\n"
    )


def _build(
    root: Path, body: str = READ, *, records: str | None = None, schema: str = SCHEMA, more: dict[str, str] | None = None,
) -> Path:
    """A small ``src``: one declared store, ``probos.logbook``, with ``body`` as its one method."""
    package = root / "src" / "probos"
    (package / "storage").mkdir(parents=True)
    sources = {
        "__init__.py": "",
        "storage/__init__.py": "",
        "storage/declarations.py": (_SRC / "probos" / "storage" / "declarations.py").read_text(encoding="utf-8"),
        "storage/registry.py": 'DECLARATION_MODULES = ("probos.storage_declarations",)\n',
        "storage_declarations.py": _DECLARATION.format(records=_records() if records is None else records),
        "logbook.py": _module(body, schema),
        **(more or {}),
    }
    for name, source in sources.items():
        (package / name).write_text(source, encoding="utf-8")
    return root / "src"


def _declaration(**more: Any) -> model.StoreDeclaration:
    return model.StoreDeclaration(
        id="layer.logbook",
        title="Logbook",
        owner_module="probos.logbook",
        owner_symbol="Logbook",
        canonical_path="logbook.db",
        criticality=model.StoreCriticality.OPTIONAL,
        lifecycle_owner=model.UNOWNED_LIFECYCLE,
        retention=model.StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        **more,
    )


# -- The declaration ---------------------------------------------------------------------------------------------------


def test_a_declaration_carries_its_table_records() -> None:
    declared = _declaration(table_records=(("entries", "history", "why"), ("totals", "current-state", "No history.")))
    assert model.declaration_errors(declared) == ()
    assert declared.to_dict()["table_records"] == [
        ["entries", "history", "why"], ["totals", "current-state", "No history."],
    ]
    assert "table_records" not in _declaration().to_dict()


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((("entries", "history"),), id="two-fields"),
        pytest.param(((" ", "history", "why"),), id="blank-table"),
        pytest.param((("entries", "history", ""),), id="blank-basis"),
        pytest.param((("entries", "for-ever", "why"),), id="unknown-kind"),
        pytest.param((("entries", "history", "why"), ("entries", "current-state", "why")), id="twice"),
    ],
)
def test_the_model_refuses_a_bad_record(records: Any) -> None:
    problems = model.declaration_errors(_declaration(table_records=records))
    assert len(problems) == 1
    assert "table" in problems[0]


# -- What the scan reads -----------------------------------------------------------------------------------------------


def test_the_scan_reads_the_kind_of_a_table(tmp_path: Path) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path))
    assert found.records == {("probos.logbook", "entries"): ("history", "one row for each entry")}
    assert found.mismatches == []
    assert set(traces.RECORD_KINDS) == model.RECORD_KINDS


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("'entries'", id="not-a-tuple"),
        pytest.param("(('entries', 'history'),)", id="two-fields"),
        pytest.param("(('entries', 'history', ' '),)", id="blank-basis"),
        pytest.param("(('entries', 'for-ever', 'why'),)", id="unknown-kind"),
        pytest.param("(('pages', 'history', 'why'),)", id="no-such-table"),
        pytest.param("(('entries', 'history', 'why'), ('entries', 'working-record', 'why'))", id="twice"),
    ],
)
def test_the_scan_reports_a_bad_record(tmp_path: Path, records: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, records=records))
    assert len(found.mismatches) == 1
    assert traces.findings(found)["records that do not match the code"] == 1
    assert found.mismatches[0] in traces.render(found)


def test_a_table_without_a_kind_is_reported(tmp_path: Path) -> None:
    """In a store that is declared without kinds, and in a module that no declaration names."""
    traces = _traces()
    stray = _module(DELETE.replace("entries", "strays"), SCHEMA.replace("entries", "strays"))
    found = traces.scan(_build(tmp_path, records="()", more={"stray.py": stray}))
    assert traces.bare_tables(found) == [("probos.logbook", "entries"), ("probos.stray", "strays")]
    text = traces.render(found)
    assert "| entries | probos.logbook | layer.logbook | none |" in text
    assert "| strays | probos.stray | not declared | delete 1 |" in text


@pytest.mark.parametrize(
    ("body", "verb"),
    [
        pytest.param("db.execute('UPDATE entries SET body = ? WHERE id = ?', (1, 2))", "update", id="update"),
        pytest.param(DELETE, "delete", id="delete"),
        pytest.param("db.execute('INSERT OR REPLACE INTO entries (id) VALUES (1)')", "replace", id="replace"),
        pytest.param(
            "db.execute('INSERT INTO entries (id) VALUES (1) ON CONFLICT(id) DO UPDATE SET body = 1')", "upsert",
            id="upsert",
        ),
        pytest.param("db.execute('DROP TABLE IF EXISTS entries')", "drop", id="drop"),
        pytest.param("db.execute(f'UPDATE entries SET {rest} WHERE id = 1')", "update", id="f-string"),
        pytest.param("db.execute('DELETE FROM entries WHERE ' + rest)", "delete", id="joined"),
        pytest.param("sql = 'delete from entries'; db.execute(sql)", "delete", id="named-lower-case"),
    ],
)
def test_a_change_of_a_history_is_reported(tmp_path: Path, body: str, verb: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert traces.history_changes(found) == [traces.Change("entries", verb, "probos.logbook", "Logbook.change")]
    assert f"| entries | {verb} | probos.logbook | Logbook.change | 1 |" in traces.render(found)


@pytest.mark.parametrize("kind", ["current-state", "working-record"])
@pytest.mark.parametrize("body", [DELETE, "db.execute('UPDATE entries SET body = 1')"], ids=["delete", "update"])
def test_the_same_change_of_another_kind_is_not_reported(tmp_path: Path, body: str, kind: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body, records=_records(kind)))
    assert len(found.changes) == 1  # premise: the statement was read
    assert not any(traces.findings(found).values())


def test_reads_comments_and_prose_are_no_changes(tmp_path: Path) -> None:
    body = (
        "'''DELETE FROM entries'''\n"
        "        db.execute('SELECT body FROM entries')\n"
        "        db.execute('INSERT INTO entries (id) VALUES (1)')\n"
        "        return 'an UPDATE entries SET is not made here'"
    )
    found = _traces().scan(_build(tmp_path, body, schema="-- kept; DELETE FROM entries; is not used\n" + SCHEMA))
    assert found.changes == []
    assert found.unseen == []


def test_a_trigger_is_read_as_the_changes_it_makes(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\n"
        "CREATE TRIGGER IF NOT EXISTS entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.id > 0\n"
        "BEGIN\n"
        "    UPDATE entries SET body = '';\n"
        "    DELETE FROM entries WHERE id = OLD.id;\n"
        "END;\n"
        "DROP TABLE entries;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert [(change.verb, change.where) for change in traces.history_changes(found)] == [
        ("delete", "trigger entries_go"), ("drop", "module level"), ("update", "trigger entries_go"),
    ]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute(f'DELETE FROM {table} WHERE id = 1')", id="f-string"),
        pytest.param("db.execute('DELETE FROM ' + table)", id="joined"),
        pytest.param("db.execute('DELETE FROM %s' % table)", id="percent"),
        pytest.param("db.execute('DELETE FROM {name}'.format(name=table))", id="format"),
    ],
)
def test_a_table_in_a_variable_is_listed_as_unseen(tmp_path: Path, body: str) -> None:
    """Listed, and not passed over as if the store were clean."""
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]
    unseen = traces.render(found).partition("## What this report cannot see")[2]
    assert "The table is in a variable: 1." in unseen
    assert "| {} | delete | probos.logbook | Logbook.change | 1 |" in unseen


def test_a_table_name_of_two_stores_is_read_in_its_own_module(tmp_path: Path) -> None:
    """A module that creates the table means its own; one that creates none may mean the history."""
    traces = _traces()
    found = traces.scan(
        _build(tmp_path, more={"other.py": _module(DELETE), "route.py": _module(DELETE, schema="SELECT 1;")})
    )
    assert len(found.changes) == 2  # premise
    assert [change.module for change in traces.history_changes(found)] == ["probos.route"]


def test_a_change_of_a_table_that_no_code_creates_is_reported(tmp_path: Path) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, "db.execute('DROP TABLE entries_old')"))
    assert [change.table for change in traces.orphan_changes(found)] == ["entries_old"]
    assert traces.history_changes(found) == []


# -- The run -----------------------------------------------------------------------------------------------------------


def test_findings_do_not_fail_the_run_until_the_switch_is_turned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    traces = _traces()
    trees = [_build(tmp_path / "found", DELETE), _build(tmp_path / "none")]

    def run() -> list[int]:
        return [
            traces.main(["--write", "--src-root", str(src), "--report", str(src.parent / "report.md")]) for src in trees
        ]

    assert run() == [0, 0]
    assert "| changes of a history | 1 |" in (tmp_path / "found" / "report.md").read_text(encoding="utf-8")
    monkeypatch.setattr(traces, "SHADOW", False)
    assert run() == [1, 0]


def test_a_stale_report_fails_only_when_asked(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    traces = _traces()
    report = tmp_path / "report.md"
    where = ["--src-root", str(_build(tmp_path, DELETE)), "--report", str(report)]
    assert traces.main(["--check", *where]) == 1  # none yet
    assert not report.exists()
    assert traces.main(["--write", *where]) == 0
    assert traces.main(["--check", *where]) == 0
    report.write_text(report.read_text(encoding="utf-8") + "more\n", encoding="utf-8")
    capsys.readouterr()
    assert traces.main(where) == 0
    assert traces.main(["--check", *where]) == 1
    assert "check_store_traces.py --write" in capsys.readouterr().err


def test_the_report_is_stable_and_ascii(tmp_path: Path) -> None:
    traces = _traces()
    report = tmp_path / "report.md"
    records = "(('entries', 'history', 'caf\u00e9 | bar'),)"
    args = ["--write", "--src-root", str(_build(tmp_path, records=records)), "--report", str(report)]
    written = []
    for _ in range(2):
        assert traces.main(args) == 0
        written.append(report.read_bytes())
    assert written[0] == written[1]
    assert written[0].isascii()
    assert b"\r" not in written[0]
    assert rb"caf\xe9 \| bar" in written[0]


def test_the_registry_check_passes_a_tree_with_findings(tmp_path: Path) -> None:
    """The step of the gate reads the same declarations. Kinds and changes alter nothing there."""
    baseline = tmp_path / "baseline.yaml"
    baseline.write_text(_BASELINE, encoding="utf-8")
    src = _build(tmp_path, DELETE)
    assert _script("check_store_registry").main(["--check", "--src-root", str(src), "--baseline", str(baseline)]) == 0


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_report_is_current() -> None:
    traces = _traces()
    assert traces.REPORT == _ROOT / "docs" / "development" / "store-trace-report.md"
    assert traces.REPORT.read_text(encoding="utf-8") == traces.render(_real()), (
        "docs/development/store-trace-report.md is out of date: a table, a declaration or a statement changed. "
        "Run: python scripts/check_store_traces.py --write"
    )


def test_the_epics_tables_are_declared() -> None:
    """Events, threads, posts, memberships and the journal, each with the other tables of its store."""
    history, current, working = "history", "current-state", "working-record"
    found = _real()
    assert found.mismatches == []
    kinds = {table: kind for (_, table), (kind, _) in found.records.items()}
    expected = {
        "events": history,
        "events_truncation_anchor": current,
        "channels": current,
        "threads": current,
        "posts": current,
        "endorsements": current,
        "memberships": current,
        "credibility": current,
        "prune_state": current,
        "post_earlier_bodies": history,
        "mod_actions": history,
        "journal": history,
        "chain_traces": history,
        "causal_templates": history,
        "optimization_proposals": current,
        "optimization_decisions": history,
        "cycle_causes": history,
        "cycle_posts": history,
        "crew_attention_shadow": working,
        "ward_room_reads": history,
    }
    assert {table: kinds.get(table) for table in expected} == expected


def test_the_committed_tree_shows_its_known_cases() -> None:
    """Removals that are known to be there are found, and none for two tables whose basis says that there is none."""
    traces = _traces()
    found = _real()
    changed = {(change.table, change.verb, change.where) for change in traces.history_changes(found)}
    assert changed >= {
        ("events", "delete", "EventLog._delete_head"),
        ("events", "delete", "EventLog.wipe"),
        ("journal", "delete", "CognitiveJournal.wipe"),
        ("post_earlier_bodies", "delete", "trigger posts_delete_takes_earlier_bodies"),
        ("post_earlier_bodies", "delete", "trigger mod_actions_erase_takes_the_text"),
    }
    assert {"mod_actions", "optimization_decisions"} & {change.table for change in found.changes} == set()


def test_every_table_of_the_registry_is_in_the_report() -> None:
    text = _traces().render(_real())
    registry = _script("check_store_registry")
    stores = registry.detect_stores(registry.build_symbol_index(_SRC))
    tables = {table for names in stores.values() for table in names}
    assert len(tables) > 100  # premise
    assert [table for table in sorted(tables) if f"\n| {table} | " not in text] == []


def test_no_table_named_and_is_listed_for_workforce() -> None:
    """The registry's reader took a comment in the schema of ``work_items`` for a table. Only that row is refused."""
    assert "and" not in _real().stores.get("probos.workforce", ()), (
        "a SQL comment of probos.workforce says CREATE TABLE and then the word `and`: reword the comment"
    )
```

### T-2: `tests/test_ad1256_store_registry.py` (1 block)

`test_the_ast_and_import_paths_agree_on_every_declaration` compares what the checker reads with what an import gives. The new field gets its own comparison, as the companions have (base `:946-947`). Without this block the test fails on C1, because the one side is tuples and the other lists.

SEARCH:
```python
                assert row.get(key) == tuple(value), f"{row['id']}.{key}"
                continue
```
REPLACE:
```python
                assert row.get(key) == tuple(value), f"{row['id']}.{key}"
                continue
            if key == "table_records":  # AD-1448
                assert row.get(key) == tuple(tuple(record) for record in value), f"{row['id']}.{key}"
                continue
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1448 (YYYY-MM-DD), #2327 -- each table says whether it is a history, and a shadow scan reports what changes one.** Slice 1; #2327 stays open for slice 2.
- **Why.** History is to be appended and not rewritten, and no table said whether it is one, so no check could tell a loss from an ordinary update.
- **Change.** A store declaration (AD-1256) has a new field, `table_records`: a table, its kind (`history`, `current-state`, `working-record`) and the basis. The Ward Room, the event log and the cognitive journal are declared, 20 tables; two stores leave the baseline. A SQL comment in `workforce.py` is reworded, because the registry's reader took a word of it for a table.
- **The report.** `scripts/check_store_traces.py` compares the kinds with the SQL of `src/` and writes `docs/development/store-trace-report.md`: tables without a kind, changes of a history, and what the scan cannot see.
- **Shadow.** A finding fails nothing, and no step of the gate runs the script. One test fails when the report is out of date; `python scripts/check_store_traces.py --write` renews it.
- **Shown by.** `tests/test_ad1448_store_trace_report.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1448 -- the kind of a record belongs to the table, and the check reports before it refuses (YYYY-MM-DD, #2327)

**Decision.** Each table is declared as a history, a current state or a working record, in the store declaration of AD-1256. The kind is on the table, because one file holds more than one. There is no second manifest.

**A current state without a history says so.** Its basis names the history it comes from, or begins with "No history": no table keeps one, though an event may have been emitted. That makes the gap visible; it does not excuse it. A basis speaks of SQL statements; a reset deletes the whole file all the same.

**Shadow first.** The scan is a script of its own, so the registry step of the gate keeps its exit code and its time. `SHADOW = False` turns its findings into a failure, once each has an answer.

**An erase is a change of a history and is meant to be there.** It leaves a marker and no content (AD-754). The scan reports it like any other.

**Rejected.** Kinds in the baseline; a rule inside the registry check now; a SQL parser; triggers that refuse a change, before it is known which histories are never pruned.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1448_store_trace_report.py -n 0 -q -rf` | 43 failed, 1 passed (section 5) |
| R2 | C1 | the same, then `PY scripts/check_store_traces.py` (the counts) | 44 passed; exit 0 |
| R3 | C1 | `tests/test_ad1256_store_registry.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |
| R6 | C1 | `PY -P scripts/check_store_registry.py --check` | exit 0; its line says 32 declarations, 77 store modules, 44 undeclared, 44 baselined |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 7 + 36 = 43):

- **`TypeError`, `StoreDeclaration` has no `table_records`, 7 cases:** `test_a_declaration_carries_its_table_records` and the six of `test_the_model_refuses_a_bad_record`.
- **`FileNotFoundError`, no `scripts/check_store_traces.py`, 36 cases:** every other red case.

These show that the field and the script are missing. That the scan reads what it should is shown by the mutants. A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

**The orchestrator reads the report of R2 before the gate** and compares its counts with section 3.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_declaration_carries_its_table_records` | 1 | **red** | the field, its mapping, and no key without it |
| `test_the_model_refuses_a_bad_record` (`not-a-tuple`, `two-fields`, `blank-table`, `blank-basis`, `unknown-kind`, `twice`) | 6 | **red** | the schema of a record |
| `test_the_scan_reads_the_kind_of_a_table` | 1 | **red** | the kind is read from a declaration; the two lists of kinds are equal |
| `test_the_scan_reports_a_bad_record` (`not-a-tuple`, `two-fields`, `blank-basis`, `unknown-kind`, `no-such-table`, `twice`) | 6 | **red** | a record that does not match is a finding |
| `test_a_table_without_a_kind_is_reported` | 1 | **red** | a planted table in no declaration, and a declared store without kinds |
| `test_a_change_of_a_history_is_reported` (`update`, `delete`, `replace`, `upsert`, `drop`, `f-string`, `joined`, `named-lower-case`) | 8 | **red** | each verb and each shape |
| `test_the_same_change_of_another_kind_is_not_reported` | 4 | **red** | a current state and a working record |
| `test_reads_comments_and_prose_are_no_changes` | 1 | **red** | no false finding from these |
| `test_a_trigger_is_read_as_the_changes_it_makes` | 1 | **red** | trigger bodies, and where one ends |
| `test_a_table_in_a_variable_is_listed_as_unseen` (`f-string`, `joined`, `percent`, `format`) | 4 | **red** | built SQL is listed and not passed over |
| `test_a_table_name_of_two_stores_is_read_in_its_own_module` | 1 | **red** | one name in two files |
| `test_a_change_of_a_table_that_no_code_creates_is_reported` | 1 | **red** | the third class |
| `test_findings_do_not_fail_the_run_until_the_switch_is_turned` | 1 | **red** | shadow exits 0 with findings; the switch works |
| `test_a_stale_report_fails_only_when_asked` | 1 | **red** | `--check` and its message |
| `test_the_report_is_stable_and_ascii` | 1 | **red** | the same bytes twice |
| `test_the_registry_check_passes_a_tree_with_findings` | 1 | green | the gate's step reads the new field and does not change |
| `test_the_committed_report_is_current` | 1 | **red** | the generated file |
| `test_the_epics_tables_are_declared` | 1 | **red** | S-2 to S-4 |
| `test_the_committed_tree_shows_its_known_cases` | 1 | **red** | the scan finds the removals that are known to be there, and no statement that changes the two histories whose bases say so. It asks for no gap to stay: a repair of the table in a variable needs the report's command and no change here |
| `test_every_table_of_the_registry_is_in_the_report` | 1 | **red** | no table is dropped from the listing |
| `test_no_table_named_and_is_listed_for_workforce` | 1 | **red** | the row that the comment of S-6 made, `and` in `probos.workforce`, is not listed. It judges no other name and no other module; `and` is a keyword of SQLite, so no table has that name without quotes. On the base it fails for the missing script, so M21 is what shows that it sees the comment |

Twenty-one functions, 44 cases: 43 red and 1 green on the base.

**Existing tests.** One changes, T-2. Two pass only with the new baseline: `test_check_passes_on_the_committed_tree` and `test_update_baseline_is_byte_identical_on_the_committed_tree`. `test_no_production_module_imports_the_store_registry` still holds: no module of `src/` reads a kind.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line. In the Red column a test without a case list means all its cases. **A mutant of the script, of a declaration or of S-6's comment can also redden `test_the_committed_report_is_current`, because the report changes; that is expected and is not named in the column.** A mutant counts as killed only by a test that the column names. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `scripts/check_store_traces.py` | `if kind not in RECORD_KINDS:` | `if False:` | `test_the_scan_reports_a_bad_record` (`unknown-kind`) |
| M2 | `scripts/check_store_traces.py` | `elif not homes:` | `elif False:` | `test_the_scan_reports_a_bad_record` (`no-such-table`) |
| M3 | `scripts/check_store_traces.py` | `return [change for change in found.changes if HISTORY in kinds_of(found, change)]` | `return []` | `test_a_change_of_a_history_is_reported`, `test_a_trigger_is_read_as_the_changes_it_makes`, `test_a_table_name_of_two_stores_is_read_in_its_own_module`, `test_findings_do_not_fail_the_run_until_the_switch_is_turned`, `test_the_committed_tree_shows_its_known_cases` |
| M4 | `scripts/check_store_traces.py` | `return [change for change in found.changes if HISTORY in kinds_of(found, change)]` | `return [change for change in found.changes if kinds_of(found, change)]` | `test_the_same_change_of_another_kind_is_not_reported`, `test_a_table_name_of_two_stores_is_read_in_its_own_module` |
| M5 | `scripts/check_store_traces.py` | `return [change for change in found.changes if not kinds_of(found, change)]` | `return []` | `test_a_change_of_a_table_that_no_code_creates_is_reported` |
| M6 | `scripts/check_store_traces.py` | `for part in _HOLE.sub("{}", _COMMENT.sub(" ", sql)).split(";"):` | `for part in _HOLE.sub("{}", sql).split(";"):` | `test_reads_comments_and_prose_are_no_changes`, `test_the_committed_tree_shows_its_known_cases` |
| M7 | `scripts/check_store_traces.py` | `for part in _HOLE.sub("{}", _COMMENT.sub(" ", sql)).split(";"):` | `for part in _COMMENT.sub(" ", sql).split(";"):` | `test_a_table_in_a_variable_is_listed_as_unseen` (`format`) |
| M8 | `scripts/check_store_traces.py` | `if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):` | `if False:` | `test_reads_comments_and_prose_are_no_changes` |
| M9 | `scripts/check_store_traces.py` | `elif statement.strip().upper() == "END":` | `elif False:` | `test_a_trigger_is_read_as_the_changes_it_makes` |
| M10 | `scripts/check_store_traces.py` | `(found.unseen if "{}" in change.table else found.changes).append(change)` | `found.changes.append(change)` | `test_a_table_in_a_variable_is_listed_as_unseen` |
| M11 | `scripts/check_store_traces.py` | `return [change.module] if change.module in homes else homes` | `return homes` | `test_a_table_name_of_two_stores_is_read_in_its_own_module` |
| M12 | `scripts/check_store_traces.py` | `if any(counts.values()) and not SHADOW:` | `if any(counts.values()):` | `test_findings_do_not_fail_the_run_until_the_switch_is_turned`, `test_a_stale_report_fails_only_when_asked` |
| M13 | `scripts/check_store_traces.py` | `if any(counts.values()) and not SHADOW:` | `if False:` | `test_findings_do_not_fail_the_run_until_the_switch_is_turned` |
| M14 | `scripts/check_store_traces.py` | `if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):` | `if args.check and not report.is_file():` | `test_a_stale_report_fails_only_when_asked` |
| M15 | `scripts/check_store_traces.py` | `if (module, table) not in found.records` | `if module not in found.owners` | `test_a_table_without_a_kind_is_reported`, `test_every_table_of_the_registry_is_in_the_report` |
| M16 | `scripts/check_store_traces.py` | `return text.encode("ascii", "backslashreplace").decode("ascii")` | `return text` | `test_the_report_is_stable_and_ascii` |
| M17 | `src/probos/storage/declarations.py` | `problems.extend(_table_record_problems(where, declaration.table_records))` | `pass` | `test_the_model_refuses_a_bad_record` |
| M18 | `src/probos/storage/declarations.py` | `payload["table_records"] = [list(record) for record in self.table_records]` | `pass` | `test_a_declaration_carries_its_table_records` |
| M19 | `src/probos/ward_room/storage_declarations.py` | `companion_schema_modules=("probos.ward_room.models",),` | `companion_schema_modules=(),` | `test_the_epics_tables_are_declared`, `test_the_committed_tree_shows_its_known_cases` |
| M20 | `scripts/check_store_traces.py` | `("replace", re.compile(r"(?:INSERT\s+OR\s+)?REPLACE\s+INTO\s+" + _NAME, re.IGNORECASE)),` | `("replace", re.compile(r"REPLACE\s+INTO\s+" + _NAME, re.IGNORECASE)),` | `test_a_change_of_a_history_is_reported` (`replace`) |
| M21 | `src/probos/workforce.py` | `-- AD-1176: appended last so a fresh table and the ALTER TABLE` | `-- AD-1176: appended last so a fresh CREATE TABLE and the ALTER TABLE` | `test_no_table_named_and_is_listed_for_workforce` |
| control | `scripts/check_store_traces.py` | `"""Changes of a table declared as a history."""` | `"""The changes of a table declared as a history."""` | `none` |

Twenty-one mutants and the control (M3 and M4 share an anchor, and so do M6 and M7, and M12 and M13). The Red column is a reading: a mutant that also reddens another case, apart from the one named above the table, is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the script, the five source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the registry | `test_ad1448_store_trace_report`, `test_ad1256_store_registry` |
| G2 the tests that read a declaration or the baseline | `test_ad1192_owned_steps_store`, `test_ad1196_did_key_binding`, `test_ad1197_envelope_wiring`, `test_ad1206_issue_filing_store`, `test_ad1287_profile_qualification_store`, `test_ad1299_s1b_repair_evidence_store`, `test_ad1315_protected_execution_authority`, `test_ad1325_boundaries`, `test_ad1326_procedure_ledger`, `test_ad1328_s2b_seam_and_wiring`, `test_ad1340_s1_restore_reset`, `test_ad1346_admission_shadow_boot`, `test_ad1346_admission_shadow_store`, `test_bf906_acm_commissioning` |
| G3 the gate's steps and the databases it names | `test_run_test_gate`, `test_ad1265_backup_coverage`, `test_ad1195_eventlog_pair_freeze` |
| G4 the tests that read a changed file as text or as a tree | `test_ad1287_slot_qualification`, `test_ad1374_s2b_session_trace`, `test_ad1346_admission_service`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_file_write_census`; for S-6: `test_ad1329_run_evidence` (runs the schema text), `test_ad1347_s1_agent_work` (compares the stored schema of one database before and after), `test_ad1195_durable_producers` (parses `workforce.py`) |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers, all in `tests/`.** (1) By name: `STORE_DECLARATIONS`, `load_default_store_registry`, `storage.declarations`, `check_store_registry`. (2) By path: `storage_declarations`, `storage/declarations`, `store-baseline`, `scripts/check_store_registry.py`. It ran in the drafting worktree, which is older than the tip; `git diff --stat` shows that `test_ad1256_store_registry.py` is the same in both. (3) For S-6, in the tree of candidate r1: `workforce.py`, `_SCHEMA`, `sqlite_master`, `sqlite_schema` and `iterdump`. `test_distribution`, which compares the whole dump of one database before and after, is left to the broad gate. Many more tests open a `WorkItemStore`, and many more tests read all of `src/`; the broad gate runs them.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, stop and report which.

**Reviewer's checklist (properties to verify).** (a) No module of `src/` reads `table_records`, apart from its own model. (b) `scripts/run_test_gate.py` and `scripts/check_store_registry.py` are not in the diff. (c) With `SHADOW` True no finding changes an exit code. (d) Each declared kind and basis is true of the code: look for a history that is rewritten, and for a "no history" that has one. (e) The report says what it cannot see, and no text says that an empty list means a clean store. (f) The baseline loses two rows and gains none. (g) No text says that the erase is a fault. **From review round 1:** (h) S-6 changes one SQL comment and no statement, and the report lists no table `and` for `probos.workforce`. (i) The two bases that say "No SQL statement changes or removes one" are true of the code and name the reset that deletes the database; no other basis denies a removal. (j) Each of the last eight rows of section 2.5 is in the list that the report prints. (k) No test asks for a gap to stay: two explicit statements in place of the table in a variable redden `test_the_committed_report_is_current` and no other test of T-1. **From review round 2:** (l) No test of T-1 refuses a table for its name, apart from `and` in `probos.workforce`: a new table `statements` with a kind and a renewed report passes. (m) The report and R1 name `INDEXED BY` and `NOT INDEXED`, and say that a database in front can lead to a table that exists. (n) The contract names the two tests that compare the stored schema text, and says why they stay compatible.

## 8. Pull request paragraph

> **Each table says whether it is a history, and a shadow scan reports what changes one.** The rule that history is appended and not rewritten was applied by review only: no table said whether it is a history.
>
> A store declaration now has `table_records`: for each table its kind (`history`, `current-state` or `working-record`) and the basis for it. The Ward Room, the event log and the cognitive journal are declared, 20 tables. The other stores are not, and nothing fails for it.
>
> `scripts/check_store_traces.py` compares the kinds with the SQL in `src/` and writes `docs/development/store-trace-report.md`. The report lists the tables without a kind, each statement that changes a history, and what the scan cannot see, such as a statement whose table is in a variable.
>
> A kind's basis speaks of SQL statements: a reset still deletes whole database files. One SQL comment in `workforce.py` is reworded, because the registry's reader took a word of it for a table.
>
> This is a shadow step. Findings fail nothing, and the gate's preflight does not run the script. One new test fails when the report is out of date, and its message names the command that renews it. Nothing changes while the ship runs.
>
> AD-1448. Refs #2327.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> Merged by pull request [number], merge commit [commit]. **Slice 1 is in: the kinds and the shadow report.** This issue stays open for slice 2.
>
> **Built.** A store declaration of AD-1256 can now say what each of its tables is: a history, a current state or a working record. The Ward Room, the event log and the cognitive journal are declared, 20 tables. A scan compares the kinds with the SQL of the source.
>
> **The first report** is `docs/development/store-trace-report.md`. Its counts:
>
> - tables: [read from R2], of which [read from R2] have a kind and [read from R2] have none;
> - statements that change a history: [read from R2]. By reading they are the retention passes of the event log and the journal, two functions that empty a table, and the two triggers that take a post's earlier texts with the post or at an erase;
> - statements that change a table which no code creates: [read from R2];
> - statements whose table is in a variable, which the scan cannot place: [read from R2].
>
> **What the scan cannot see** is the last section of the report. A trigger would catch SQL that is built from parts while the ship runs; ten tables in three stores have such triggers already. Slice 2 decides which other histories get one.
>
> **What slice 2 does.** It declares the other tables, gives each finding an answer, and then lets the check fail the build. Nothing fails today.
>
> **For the Captain, before slice 2 ends:** some tables are updated in place and no table keeps a history of them: memberships, votes, channel archiving, thread flags and restrictions. The report names them. Is that accepted for each, or is a history wanted?

The orchestrator posts this with the counts and the path, and not with the listing.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** R1 and R2 are findings 3 and 4 of review round 1; round 2 added the index words and the database in front to R1(c). Each takes an injected fault or a form of SQL that `src/` does not hold today, neither is a regression, and nothing fails on the scan while it is in shadow. Slice 2 of #2327 needs both before its check can gate (section 10a).

```markdown
## From AD-1448 (#2327, each table says whether it is a history, and a shadow scan reports what changes one)

- [ ] **R1, P2, injected-only, by reading only: some forms of SQL change a history and the scan does not see them.** All in `scripts/check_store_traces.py`. (a) `_statements` (search `_COMMENT.sub(" ", sql)`) drops `--` comments only, and does not know quoted texts: a `/* */` comment before or between the first words hides the statement, a `--` in a quoted text hides the rest of its line, and a `;` in one parts an INSERT from its DO UPDATE. (b) `_render` (search `text.replace("%s", "{}")`) and `_HOLE` (search `_HOLE = re.compile`): a table that is filled in by `%(name)s`, by another form than `%s`, or by a `.format` field with a conversion, a format or an index is neither read nor listed as unseen. (c) `_CHANGES` (search `("upsert", re.compile`, `("update", re.compile`): INSERT OR IGNORE, OR ABORT, OR FAIL or OR ROLLBACK with DO UPDATE; and an UPDATE whose SET does not follow the table's name at once (an alias, `INDEXED BY name`, `NOT INDEXED`, a database in front, or a quoted name with a space or another sign), which is neither a change nor listed as unseen. In the other changes a database in front is taken for the table (search `_NAME = r`), and `_homes` (search `def _homes`) looks for a table of that name: the change shows for a table that no code creates, or for the wrong table when one has the database's name. (d) `_TRIGGER` (search `_TRIGGER = re.compile`): the first change in the body of a trigger whose name is quoted. (e) `scan` (search `_WORDS.search(source)`): a change put together from parts of words, in a module that holds none of the words. Reach: somebody writes one of these forms; by search none is in `src/` today, and the report names each form listed here. Smallest repair: one pass over the text that knows quoted texts, takes out both sorts of comment and hides a `;` inside a quoted text; Python's own forms of `%` and of `string.Formatter().parse` for the gaps; in `_CHANGES` the conflict words of the INSERT, an optional alias and both index words of the UPDATE, and in `_NAME` an optional database that is not taken for the table and a quoted name read to its end quote; a quoted name in `_TRIGGER`; `_WORDS` asked of the strings as read and not of the source. No parser is needed. That a constant string which stands alone as a statement is not read needs no repair: nothing receives it, except a docstring through `__doc__`. Cases: one planted statement for each form in `test_a_change_of_a_history_is_reported` or `test_a_table_in_a_variable_is_listed_as_unseen`, `INDEXED BY` and `NOT INDEXED` each its own; the same forms in a current state, which stay unreported; and a DELETE with a database in front beside a table that has the database's name.
- [ ] **R2, P2, injected-only, by reading only: source that cannot be read looks like a tree without findings.** `scan` (`scripts/check_store_traces.py`, search `names, _ = registry.read_declaration_modules`) throws away the error lists of both declaration readers. `build_symbol_index` (`scripts/check_store_registry.py`, search `if not src_root.is_dir():`) gives an empty index for a folder that does not exist, and passes over a file that does not parse or cannot be read (search `except (SyntaxError, UnicodeDecodeError, OSError):`). The run then counts nothing and exits 0, and `--write` writes a report of zero tables. Reach: a wrong `--src-root`, or a damaged file. On the committed tree `test_the_committed_report_is_current` fails for a file that is lost in this way, as long as nobody renews the report. **It has to be repaired before the check of slice 2 (#2327) can gate anything: an unread tree would pass.** Smallest repair: `main` refuses a source root that is no folder or holds no module; `scan` keeps the errors of both readers and the files that were passed over; `render` prints them; and `main` ends with 2 when there is one, whatever `SHADOW` says, and writes no report. Cases: a source root that does not exist, a registry file that is missing, a declaration that does not parse and a module that does not parse; assert exit 2, the reason in the output and an unchanged report, with `SHADOW` True and False.
```

## 10. Acceptance criteria

**The issue's "Done when" lines:**

- [ ] **Every table appears with a kind, with a test.** In part: 20 of the tables (T-1: `test_the_epics_tables_are_declared`). The others are listed (`test_every_table_of_the_registry_is_in_the_report`). The rest is slice 2.
- [ ] **The check runs in shadow and its first report is posted on this issue.** Met by this slice and the comment of section 9.
- [ ] **Each finding is filed or declared, and then the check gates the build.** Slice 2.
- [ ] **A new table without an entry fails the build.** Slice 2. Today a new store without a declaration fails (AD-1256), and a new table makes the report stale.
- [ ] **An undeclared `UPDATE` or `DELETE` fails the build.** Slice 2.

**This slice:**

- [ ] Findings fail nothing (T-1: `test_findings_do_not_fail_the_run_until_the_switch_is_turned`).
- [ ] The registry step of the gate is unchanged (R6; `scripts/run_test_gate.py` and `scripts/check_store_registry.py` are not in the diff).
- [ ] The runs R1 to R6 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eleven paths: this contract, five under `src/`, one under `scripts/`, two under `tests/`, two under `docs/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2327 has the comment of section 9 and stays open; #2333 has the block of section 9a.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 15 SEARCH/REPLACE blocks: 12 in `src/` (S-1 eight, S-2 one, S-3 one, S-4 one, S-6 one), 0 in `docs/`, 1 in `tests/` (T-2) and 2 trackers (Q-GK1, Q-GK2). Two new files beside this contract (S-5, T-1). Paths: eleven in C1 (this contract, five under `src/`, one under `scripts/`, two under `tests/`, two under `docs/`), four in C2, fifteen in all. Generated files in C1: two (`docs/development/store-baseline.yaml`, `docs/development/store-trace-report.md`). Date placeholders 2 in the tracker blocks. T-1 21 functions, 44 cases (43 red, 1 green on the base); mutants 21 (M1 to M21; every anchor is one line; M3 and M4 share one, M6 and M7 share one, M12 and M13 share one), control 1, slow 0. Focused groups 6 (G1 to G6), with 2, 14, 3, 9, 8 and 1 files. Items for #2333: 2 (R1, R2).

**Batching:** it can share a gate with an item that does not touch its files. An item that adds or changes SQL in the same batch runs `--write` again after it.

## 10a. What slice 2 needs

**Its size by reading:** 167 tables. 91 are in 29 stores that have a declaration, and need the kinds only. 76 are in 44 modules that are on the baseline, and need a declaration first, each with an owner, a retention and a backup disposition that somebody has to read. All of it goes into the nine declaration modules and the baseline.

| Finding class | How it is settled |
|---|---|
| A table without a kind | declared, with a basis that is true of the code |
| A change of a history that is meant to be there (a retention pass, an erase, a reset) | recorded beside the kind, by table, verb and place. This needs one more field on the declaration, for example `declared_changes`, and the scan subtracts it |
| A change of a history that is a loss | filed: one follow-up for the wave, each finding its own checklist item; the umbrella is #2333 |
| A change of a table that no code creates | recorded in the same way as the old copy that a migration drops |
| A table in a variable | the code names its two tables in two statements, or the place is recorded with both. Either way the report is renewed, and no test of T-1 changes |
| A record that does not match | corrected; there should be none |

**Order.** First the stores whose tables refuse changes by trigger (ten tables: surely histories). Then those with a declaration. Then the baseline, by layer: identity and trust before the small grant and cron tables. **Before the check can gate anything, R2 of section 9a must be repaired:** today a tree that cannot be read gives zero findings and exit 0, and would pass. R1 comes with it, so that the gate sees the forms that the report now only names. `SHADOW = False` comes last, when the four counts are zero. Then also the mirror of the new schema rule in `declaration_schema_errors`.

**It decides from the report:** whether the 44 new declarations fit its gate or make a slice of their own; whether a removal without a marker (six tables of the journal, by reading) is recorded or filed; and which histories from which no SQL statement removes a row get a refusing trigger.

**The Captain decides** whether "No history" is accepted for a table that is updated in place. Until then slice 2 declares it as it is and files it.

## 11. What this does not change

Any store, table, trigger, query or retention (S-6 changes the words of a SQL comment); the erase and the finder of #2359; the baseline rows of the other 44 modules; the steps of the gate and what the registry check refuses; criticality, retention, backup and restore as records that nothing reads; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `96d0e4dfeefdbd8199ae7590bef3bc7c7d93de45`, tree `3762ee2a8be4c74921f042205e2ccefc8e44488e`)

Every file that a block changes was read with `git show` at that commit. A search over all of `src/probos` or `tests` ran in the older worktree (`106281711`); `git diff` from there to the tip, searched for SQL, shows what differs: five tables (`trust_counted_episodes`, `trust_counting_start`, `trust_history`, `prune_state`, `post_earlier_bodies`), the Ward Room's triggers and its retention deletes.

| Claim | Evidence (file: search string) |
|---|---|
| What a declaration is, and that nothing of the ship reads it | `storage/declarations.py`: `class StoreDeclaration`, `Nothing consumes these fields`; `tests/test_ad1256_store_registry.py`: `test_no_production_module_imports_the_store_registry` |
| The checker reads literals only, and ignores a field it does not know | `scripts/check_store_registry.py`: `def _literal`, `fields[keyword.arg] = _literal(keyword.value)`; `declaration_schema_errors` names each field it asks |
| What a table is | the same file: `_TABLE_NAME_RE`, `def _tables_from_tree`, `def detect_stores` |
| A companion must create a table and may be claimed once | the same file: `contains no "`, `declaration-duplicate-module-claim` |
| 31 declarations in nine modules; 46 rows in the baseline | search for `id="` in `**/storage_declarations.py`; `docs/development/store-baseline.yaml` |
| 187 tables in 77 modules | search for `CREATE ... TABLE` in `src/probos` (182 statements that are no comment or prose), and the five tables above. 46 baseline rows hold 87 of them; 31 declared modules hold 100 |
| The Ward Room's schema module is on the baseline although the store is declared | the baseline: `probos.ward_room.models`; `ward_room/storage_declarations.py`: `owner_module="probos.ward_room.threads"`, a module without a `CREATE TABLE` |
| The Ward Room's tables and triggers | `ward_room/models.py`: `_SCHEMA = """`; `threads_delete_takes_posts_and_votes`, `posts_edit_keeps_the_earlier_body`, `posts_delete_takes_earlier_bodies`, `mod_actions_erase_takes_the_text` |
| An erase writes one row in `mod_actions` and no text | `ward_room/erase.py`: `INSERT INTO mod_actions`, `never a text or a hash of one` |
| Which fields of a thread change in place | `ward_room/threads.py`: `allowed = {"locked", "thread_mode", "max_responders", "pinned"}`, `SET archived = 1`; `ward_room/messages.py`: `reply_count = reply_count + 1`, `UPDATE {table} SET net_score` |
| Memberships, votes and restrictions change in place | `ward_room/messages.py`: `UPDATE memberships SET last_seen`, `DELETE FROM memberships`, `DELETE FROM endorsements`, `UPDATE credibility SET restrictions` |
| A retention pass archives the earlier bodies with their thread | `ward_room/threads.py`: `_EARLIER_BODIES_SQL`, `setdefault("earlier_bodies", [])`; the archive is optional (`archive_path: str \| None`) |
| The event log's removals and its anchor | `substrate/event_log.py`: `async def _delete_head`, `INSERT OR REPLACE INTO events_truncation_anchor`, `async def wipe` |
| The event log's bounds, and that the start has no guard | `config_models/core.py`: `class EventLogConfig`; `startup/infrastructure.py`: `await event_log.start()` |
| The journal's tables and removals | `cognitive/journal.py`: nine `CREATE TABLE`; `async def wipe` deletes from `journal` only; `async def prune` deletes from `journal`, `chain_traces`, `cycle_posts`, `causal_templates`, `cycle_causes`, `crew_attention_shadow` and `ward_room_reads`, twice each |
| A proposal is replaced, a decision is added | the same file: `INSERT OR REPLACE INTO optimization_proposals`; `INSERT-only (no upsert)` |
| The registry step, and that a script's folder is not importable there | `scripts/run_test_gate.py`: `"store-registry"`, `[python, "-P", "scripts/check_store_registry.py", "--check"]` |
| A soft reset deletes the event log's file; tier 2 the journal's; tier 3 the Ward Room's, after a copy | `__main__.py`: `RESET_TIERS`, `"archive_first": ["ward_room.db"]`, `for t in range(1, tier + 1):`, `shutil.copy2(str(fpath), str(archive_path))`, `fpath.unlink()` |
| The registry's reader takes a word of a SQL comment for a table | `scripts/check_store_registry.py`: `_TABLE_NAME_RE`, `tables.update(_TABLE_NAME_RE.findall(statement))`; `workforce.py`: the SEARCH of S-6, once at the base; the report of candidate r1: the row of `and` |
| The bounds of the scan that review rounds 1 and 2 named | S-5: `_COMMENT`, `_WORDS`, `_HOLE`, `_TRIGGER`, `_NAME`, `_CHANGES`, `def _homes`, `text.replace("%s", "{}")`, `isinstance(child, ast.Expr)` |
| 30 refusing triggers in three files | search for `RAISE(ABORT` in `src/probos`: 12, 12 and 6, on 4, 4 and 2 tables |

**Against the consult `dnext4`:** its 31 declarations in 9 files and 46 stores hold. It sized the work by stores; by tables it is 187. Its text search counted comments and log words as statements.

## 14. Absence Verified (2027-01-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No record kind exists | `storage/declarations.py` and the nine declaration modules read at the tip, for `kind` and `record` | none of either as a field | yes |
| No table name is created by two modules | the list of all `CREATE TABLE` statements, read for a repeated name | none; the scan handles the case all the same | yes, by reading |
| No SQL file, and no SQL that is read from a file | `test_the_real_tree_has_no_tracked_sql_files`; the list of all calls of `execute*` whose first argument is a name | each `executescript` takes a schema constant or a text built around one | yes, by reading the names |
| No foreign key removes rows | search in `src/probos` for `ON DELETE`, `ON UPDATE CASCADE` | three sentences and a log text | yes |
| No change follows `WITH` | search for `WITH name AS` | three reads: `cognitive/journal.py`, `cognitive/run_evidence.py`, `ward_room/threads.py` | yes |
| No code but the erase writes `mod_actions`, and none changes it | search for `INTO mod_actions`, and the list of all `UPDATE` and `DELETE` | `ward_room/erase.py` only (the older worktree has none) | yes |
| No test counts the baseline's rows or the declarations exactly | search in `tests` for `undeclared_stores`, `declarations())`, `owner_modules()` | `>= 8` twice; a lookup of one module | yes |
| No comparison that the search found holds the old words of S-6's comment, or sets this database beside an older copy of its schema. **Comparisons of the stored text of `work_items` do exist: two** | in the trees of candidates r1 and r2, search for `_SCHEMA` in `workforce.py` and `tests`; for `sqlite_master`, `sqlite_schema` and `iterdump` in `src`, `tests` and `scripts`; for `appended last so a fresh` in the whole tree without `prompts` | the schema goes to `executescript` (`workforce.py`, `test_ad1329_run_evidence`). `test_ad1347_s1_agent_work`: `def _schema` reads type, name and `sql` of every object, and `test_the_opener_builds_nothing_while_off_or_without_its_collaborators` compares them before and after two calls of the opener. `test_distribution`: `test_owned_steps_null_required_binding_rejected_before_effects` compares `iterdump()`, schema and rows, before and after a refused request. In both the store makes the database in `tmp_path`, so both sides hold the new words. The other readers of a stored text that the search found ask for other tables or indexes, or read another database. The comment's words stand in `workforce.py` only | yes, by reading: compatible, and not absent |
| `src/` holds none of the forms of R1 | the searches of the last eight rows of section 2.5, in `src/probos` of candidate r1; those of the `UPDATE` row and of a database in front again in candidate r2 | none in SQL (`indexed by` and `not indexed` stand in two sentences of `knowledge/semantic.py`) | yes, except for the quoted texts and the parts of words, where the search is a sample of forms |
| No SQL statement changes `optimization_decisions` | search for the name in `src/probos` | one `INSERT INTO`, two `SELECT`, the schema | yes |
| `events.db` is no declared path yet | the `canonical_path` lines of the nine modules | none | yes |
| The number is free | `git log --all --oneline --grep=AD-1448`; the files `prompts/ad-144*` | no hit; the highest is AD-1447 | yes; issue titles were enumerated by the orchestrator |

**Not verified:** I ran nothing, so every count of the report is a reading. `git grep` was denied. How long the scan takes is not measured: it reads the tree once as the registry check does, and then parses again the modules that hold SQL words. No step of the gate pays for it; the tests of T-1 do, for two readings of the whole tree (`_real`, and one in `test_every_table_of_the_registry_is_in_the_report`). Whether another test lists the files of `scripts/` was searched by name only.

**Existing names that hold one of the letter groups this contract avoids:** `CaptureFixture` (pytest's type, in T-1), and no other.

## 15. Prior Art and Blind Spots

**Inside.** AD-1256 (the registry this extends), BF-942 (the anchor that a prune leaves), the seam manifest of AD-1270b (a check over a list), and the three stores with refusing triggers. No note of `docs/research/` was searched for this slice: the question is settled by the code.

**Outside.** No web search was made. The change is a check over this repository's own declarations. The one outside fact used is SQLite's: with its default settings a `REPLACE` fires no delete trigger.

**Blind spots found.** (1) The truncation anchor of the event log keeps the last pass only, so "a prune leaves a marker" holds for one prune. (2) The journal's retention leaves none. (3) A soft reset removes the whole event log, which no scan of SQL can show. (4) Restrictions of a crew member are set and lifted without a record. These are for slice 2 to record or file, not for this slice.
