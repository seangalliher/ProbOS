# AD-1456: a change of a history without an answer fails the build

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, after the first build by script (S-2.4 ended the first generator with an error; sections 3, 5, 13 and 14 have what was compared), and after review round 1 (two reasons that hung on a setting are filed, S-5.3 and S-10.1; S-2.14, S-3.3, S-3.6, S-3.10, S-3.11, S-3.14, S-3.17, T-1 and the new T-5), and after review round 2 (where a field ends, S-3.3, S-3.14 and T-1; what the filed items say of a trace, 2.2 and 9a; R7 and R8 of 9a), and after review round 3 and the brake (a long line with open brackets, S-3.3, with two cases of T-1 and with M15, M30 and M35; what a log and the bus keep, 2.2 and 9a; R8 of 9a)
**Status:** drafted by reading. I ran no test and no script of the scan: expected results and red cases come from reading. The orchestrator built the text of review round 3 on AD-1455's candidate r3 with its 64 edit blocks. This text has 64 too; S-3.3 and T-1 are changed, and it was not built. Section 4 is the orchestrator's to run. **Owning issue:** #2327. **This change ends it:** it is the last of four slices.
**Dependencies:** AD-1448 and AD-1450 (merged), AD-1451, AD-1452 and AD-1455 (candidates when this was read; all three must be under it). **Read at:** the review tree of AD-1455's candidate r1, commit `28e4e9056926dbd980e5aa3c33e64abae44297cc`, tree `15629e83aed03e17eabc7846d050f518cbc55453` (section 13). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid and names a line of that tree.
**Number:** AD-1456 (section 14).
**Kind:** one slice. Three changed scripts, the model and six changed declaration modules, one changed baseline, four changed and one new test file, one generated document. No setting, dependency, table, query or trigger. **Size:** 64 edit blocks, 2 tracker blocks, 1 new file (25 test functions, 68 cases).

Design: holds: an answer stands beside the kind it is about, in the registry that AD-1256 already keeps. It counts statements, so that it cannot cover one more, and a loss stays visible as a loss instead of becoming a reason.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

With AD-1455 in the base every table has a kind, and the trace scan lists what does not fit: 27 statements that change a history, 3 drops of a table that no code creates, and 1 update whose table is in a variable. Nothing fails on any of them, because `SHADOW` is True. Three limits of the scan (R6 to R8 of AD-1452 on #2333) would let a change pass unseen once it does.

Three "Done when" lines of #2327 are open: each finding is filed or declared and then the check gates the build; a new table without an entry fails; an undeclared `UPDATE` or `DELETE` fails.

## 2. Decisions

### 2.1 What an answer is

`declared_changes` on a store declaration: `(table, verb, place, statements, reason)`.

- **`place` is `module:where`**, as the report writes the two: `probos.cognitive.journal:CognitiveJournal.prune`. A change can stand in another module than the table.
- **`statements` is how many the place holds.** My plan for this slice had four fields. Without a count, a second `DELETE` in a function that has an answer would pass, and the fifth "Done when" line would be true only for new places.
- **An answer that fits no change is a finding too** ("records that do not match the code"): a wrong count, another place, or a change that needs none. So an answer goes when its statement goes.
- **Who may answer.** A change of a history is answered by the store that has the table. If two stores have a table of that name as a history and the statement stands in a third module, both have to. A change of a table that no code creates, or whose table is in a variable, can be answered by any store.
- **A store on the baseline** puts its answers in its row of `store-baseline.yaml`, under `changes`, with the same five names. `--update-baseline` keeps them. A row that has the field has to have a list there: an empty one says nothing, and `null`, `false`, `0`, `{}` and `""` are refused like each other malformed answer.

### 2.2 Two sorts of answer, and the rule that parts them

**An answer that begins with `Filed in #N: ` names a loss that is on record and not repaired.** Each other answer is a reason. The third "Done when" line allows both. The report counts the filed ones in a row of their own, so the gate does not turn a loss into an approval. If two stores answer for one statement and one of the answers is filed, the statement counts as filed.

The rule: **a removal is meant to be there only if the code leaves something that says that rows went, or if the store already says in writing what the loss costs and that is nothing.** Otherwise it is filed, whoever asked for the removal. The issue says it: an erase leaves a marker and no content, and a prune and a gap leave one too. **A trace that a setting, a missing file or a failed write can take away is not enough:** the rows then go without one.

**A trace is here a row or a file in the ship's data.** Two things are none. A line in the log: `CognitiveJournal.prune` writes one with a count if rows went, and the background loop of the Ward Room one with its counts if threads went; a pass over the API writes none of its counts there. An event: one to the open screens is gone with them. One that reached a stream of the bus stays on its server for a limited time, whether the ship is connected or not, until a limit of the stream or a new stream in its place removes it; and a publish can fail. "Nothing" and "no trace" below are meant in this sense.

| Table | Place (statements) | What the code leaves | Answer |
|---|---|---|---|
| `archive` | `ArchiveStore.erase_entry` (1) | a marker in `archive_erasures`, same transaction, first | reason |
| `chat_thread_messages` | `ChatThreadStore.purge_thread` (1) | a tombstone, same transaction, first | reason |
| `episode_access_log` | `cleanup_old_accesses` (1), `delete_episode_accesses` (1) | nothing by age; the declaration says that losing the table "destroys nothing" | reason |
| `events` | `EventLog._delete_head` (1) | the truncation anchor (BF-942), same transaction, first | reason |
| `post_earlier_bodies` | `trigger mod_actions_erase_takes_the_text` (1) | the row in `mod_actions` that fires it, in the same statement | reason |
| `journal`, `chain_traces`, `causal_templates`, `cycle_causes`, `cycle_posts`, `ward_room_reads` | `CognitiveJournal.prune` (2 each) | nothing, and the store says that the journal is the record | **filed**: R5 of AD-1452 |
| `artifacts` | `ArtifactStore.delete` (1) | nothing | **filed**: R1 of section 9a |
| `booking_timestamps`, `booking_journals` | `WorkItemStore.delete_work_item` (1 each) | nothing in a store; an event on the live socket | **filed**: R2 |
| `chat_thread_messages` | `ChatThreadStore.delete_thread` (1), `ProjectStore.delete_project` (1) | nothing; the code calls it "no trace" | **filed**: R3 |
| `events`, `journal` | `EventLog.wipe` (1), `CognitiveJournal.wipe` (1) | nothing: the first takes the anchor too | **filed**: R4 |
| `archive_access` | `EpisodeArchive.erase` (1) | nothing of its own; a row in the eviction audit comes first, unless `eviction_audit_enabled` is off or the write fails | **filed**: R5 |
| `post_earlier_bodies` | `trigger posts_delete_takes_earlier_bodies` (1) | the row in `mod_actions` for an erase; for a retention pass the archive file, unless `archive_enabled` is off | **filed**: R6 |

**27 statements in 21 places: 6 with a reason and 21 filed.** That is more filed than declared, and it is the honest result: 19 of these removals leave no trace today, and 2 leave one only while a setting is on.

**The three drops** each remove the old copy of a table after its rows were copied, in one transaction or savepoint: a reason each. **The one table in a variable** is `threads` or `posts`, by the line above the statement, and both are current states: a reason, and T-1 holds the two facts.

### 2.3 What fails the build from the merge on, and for whom

| Where | What runs | What it refuses |
|---|---|---|
| The broad gate of each lane, **before** pytest | a new preflight step `store-traces`: `check_store_traces.py --check` | a finding without an answer; source that cannot be read; a report that is out of date |
| The same preflight, step `store-registry` | as before, and now the form of records and answers | a malformed record or answer, in a declaration or a row |
| CI, for each pull request | the full suite, and in it T-1's `test_the_committed_tree_passes` | the same findings |

**For another lane's pull request:**

- **A new table:** a kind, in its declaration (AD-1455; a blank fails both steps).
- **A new `UPDATE`, `DELETE`, `REPLACE`, upsert or `DROP` on a history:** an answer, or a trace instead of the change. An `UPDATE` also makes AD-1455's tests fail: such a table is no history.
- **A change of a current state or a working record:** no answer. Only the report is out of date, as it is since AD-1448; that failed in pytest and now fails in the first minutes.
- **A table name in a variable:** an answer, or the name written out.

**Why a preflight step, when CI would do.** CI runs no script of the gate, and the gate's pytest would find it after most of an hour. AD-1448 kept the scan out of the preflight because it failed nothing. That reason is gone.

### 2.4 How the switch is shown safe before it is in force

1. **The counts come out of the run itself.** `PY scripts/check_store_traces.py` prints five counts, whatever the switch says. All five must be 0 on C1. With the switch off it exits 1 if one is not.
2. **The planted trees show that it can fail.** Six small trees, one finding each, exit 1 with the switch as it is committed (T-1: `test_an_unanswered_finding_fails_the_build`), and one without a finding exits 0. M1 turns the switch back and those cases go red.
3. **A file that this slice does not touch shows it on the real tree:** M24 makes one `INSERT` of a history an `INSERT OR REPLACE`, and `test_the_committed_tree_passes` fails.
4. **Before the gate, on the merged tree, and again if the base moves:** both generators with `--check`. An item in the same batch that adds SQL can change a count.
5. **After the merge,** the orchestrator writes to the other lane (#2173): merge main and run `PY scripts/check_store_traces.py --check` before the next merge. A pull request whose CI ran before this merge would not see the check.

**The switch cannot be turned back by accident:** a test holds `SHADOW` at False, and another that the gate has the step.

### 2.5 R6 to R8, repaired first

| Limit | Repair | Case |
|---|---|---|
| **R6:** a gap with a comment sign in it was cut off as a comment | a gap is one of the parts that are looked for together, so whichever begins first holds the other, and the name in `%(name)s` takes a quoted text or a name in brackets whole. One inside a quoted text is marked there, so it ends there: the second pass over the whole text, which could reach from one quoted brace to the next, is gone. `%` with two dashes after it is no gap: `5 % -- text` stays a comment. A field of `.format` ends where Python's parser ends it, see below | 3 gaps, 4 comments that hold what looks like a gap, 4 quoted texts or names, 3 fields with a brace or a bracket of their own, and 1 name with an open bracket |
| **R7:** a part of a declaration that is no literal was dropped | both readers name it in `unread`: a name or a call in any field, an attribute where no enum belongs, and a member of `DECLARATION_MODULES` that is no text | 3, each exit 2 |
| **R8:** a tracked file that is missing, and the statements of a `.sql` file | a missing file, and a `.sql` file that cannot be read or is in no package, are named in `unread`, at the read for its tables and at the one for its statements; the statements of a `.sql` file are read like those of a string | 5 |

**Where a field ends (review round 2).** The parser of `str.format` has two rules, and the pattern has a part for each. In the name, `[` takes everything up to the next `]`, a brace and a quote too: `{m['}']}` is one field. After `:` or `!` a bracket is a sign like others and only braces count: `{a:[>3}` ends at its first `}`. One rule for both parts fails on one of the two: counting braces everywhere loses the first (the candidate of round 2), and taking brackets whole everywhere loses the second, and with it the statements up to a later `]`. Cases `brace-in-index`, `bracket-in-spec` and `braces-in-spec`; M33 and M34 put one rule in both places. A `{` whose name has a `[` and no `]` after it on the line is no field: Python refuses it too, unless the `]` stands on a later line, which is the line break below. The pattern does not go back to a shorter field then.

**Where a name in `%(name)s` stops to look for brackets (review round 3).** At the first `[` without a `]` after it on its line: no later `[` of that line has one either, so from there on the name takes only texts in quotes whole. By reading, that gives another gap than the candidate of round 3 only if a quoted text then carries the name over a line break and a name in brackets follows; such a placeholder has a line break inside it, the first form below.

**What stays:** a gap with a line break inside it is not read as one, nor is a field with braces more than two deep after its `:`, nor is a `%(name)s` with a parenthesis in the name. One whose name holds one quote or one `[` is not, if the sign that ends such a text follows in the string, and a field inside a quoted text that holds the same quote once ends that text early: both can take the next statement along (R8 of section 9a). The report names all four. `5 %(a--b) c` is read as a gap, though SQLite would see a division and a comment: the two look alike. R7 and R8 leave no known rest in the report's list.

**The registry check keeps its result for these,** because it does not look at `unread`. One thing is stricter: a `table_records` that is no literal now fails it, by the mirrored rules.

### 2.6 One testable change

The pieces do not work apart: the switch needs the answers, the answers need the field and its checks, and the limits come first by the rule of slice 3. Of the 64 edit blocks 38 are in the two checks, 8 in the model, 10 are the answers, 1 is the head of the baseline, 1 is the gate's step, and 6 are in existing tests.

### 2.7 Rejected, each heavier or weaker than this slice needs

- Repairing the 21 filed removals here: seven designs for markers, each with its bytes and its retention, and a change of what the ship does.
- One read of each `.sql` file for both its tables and its statements: a field of the index and more blocks, for a file that `src/` does not have. Both reads now name what they lose.
- A sixth field for the sort of answer: the first words of the reason say it, in one place for both files.
- A rule in the scan that `Filed in #N` names an open issue: the build would then need the network.
- Two literal statements in `endorse` instead of the variable: it changes ship code for the sake of the scan.
- A mark of the language on each string, set where the scan sees `.format` or `%`, and `string.Formatter().parse` for the fields: a constant that is formatted under its name elsewhere, as `_POSTS_SQL` in `src/probos/ward_room/threads.py`, would still need the guess, so there would be two readings instead of one. It is the repair to weigh for R8 of section 9a.
- A name in `%(name)s` that takes nothing in brackets whole, which would end form (a) of R8: it hides a change that the base reads, the `DELETE` in `SELECT 5 %([a) b'c]); DELETE FROM entries; SELECT 'x'` (case `brackets-after-percent`).
- Removing `SHADOW`: two test files use it to ask both questions.
- A refusing trigger on each history: it needs a migration for each store, and is no part of "Done when". Considered, deferred.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-10, D-1, T-1 to T-5 and the generated report, subject `AD-1456: a change of a history without an answer fails the build (#2327)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2327.`

**Generated documents of C1, in this order after the blocks are applied and the new file is staged:**

1. `PY scripts/check_store_registry.py --update-baseline`. **It should change nothing after D-1:** the renderer writes the head (S-2.18), the kinds and the `changes` (S-2.16, S-2.17) that D-1 writes. A diff other than line ends is a hard stop.
2. `PY scripts/check_store_traces.py --write`, which has to exit 0, then stage the report. **It changes.** By reading, and compared with the report of the first build:
   - the line under the introduction says that findings fail the check;
   - the counts, in this order: 78 modules, 189 tables, 189 with a kind, 27, 3 and 1 changes, 21 filed, and five rows of 0. The base has eight rows: the one of the variable moves up, the ones without a kind and of records move down, and four are new (the filed ones, and three "without an answer");
   - the two tables of changes and the one of the variable gain the column "Answer", which begins with "Filed in #2333" in 15 of the 21 rows of histories; **no row of them comes or goes**;
   - the sentence above "Changes of a history", and the list of what is not seen (S-3.14, S-3.15): the line on a gap has new words, and the two on lost source and on `.sql` files go, so twelve lines stay of fourteen;
   - "Tables with a kind" stays as it is, because no kind, basis or statement changes.

**What this slice shares with the contracts under it.** Each of these SEARCH texts stands only after the named block is applied. **All other blocks anchor on text that neither AD-1452 nor AD-1455 edits.**

| Block here | Text | Block that writes it |
|---|---|---|
| S-2.16 | `kinds = baseline_kinds(previous)` | AD-1455, S-1.5 |
| S-2.17 | the `tables` of a rendered row | AD-1455, S-1.6 |
| S-2.18 | the last line of the head of the baseline | AD-1455, S-1.7 |
| S-3.2 | the comment above `SHADOW` | AD-1455, S-2.2 |
| S-3.8 | the last line of `_take_baseline` | AD-1455, S-2.4 |
| D-1.1, D-1.2, D-1.3 | the head, and the kinds of `artifacts` and `nature_clearances` | AD-1455, D-1 |
| S-2.3 | the comment on `unread` | AD-1452, S-1.1 |
| S-3.3, S-3.5, S-3.9, S-3.10, S-3.14, S-3.15 | the patterns, the call of the reader, the loop over statements, `_plain`, `_covered` and `_readings`, the list of what is not seen | AD-1452, its S-2 |
| T-5.1 | the docstring of `test_the_committed_tree_is_read_whole` | AD-1452, its new test file |

The records that AD-1455 adds are not touched: each `declared_changes` goes in above `table_records`, on the text of the note before it. Of AD-1451, `src/probos/storage_declarations.py` is the one source file that both touch, in another store. **Build order: AD-1451, AD-1452, AD-1455, this.**

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a count above 0 in the run of section 2.4; a case that differs from section 5; an existing test, other than those of T-2 to T-5, that needs a change to pass; a change of a history that is not in section 2.2; any run that would touch the vessel's live data.

### S-1: `src/probos/storage/declarations.py` (8 blocks)

S-1.1, who reads the two fields (`:29`).

SEARCH:
```python
AD-1448 (#2327): ``table_records`` has one reader, and it is no part of the ship.
``scripts/check_store_traces.py`` compares the kinds with the SQL of the source
and writes a report.
```
REPLACE:
```python
AD-1448 and AD-1456 (#2327): ``table_records`` and ``declared_changes`` have two
readers, and neither is a part of the ship. ``scripts/check_store_registry.py``
checks their form. ``scripts/check_store_traces.py`` compares them with the SQL
of the source, and a change of a history without an answer fails the build.
```

S-1.2, the public names (`:60`).

SEARCH:
```python
    "BACKUP_DISPOSITIONS",
    "RECORD_KINDS",
```
REPLACE:
```python
    "BACKUP_DISPOSITIONS",
    "CHANGE_VERBS",
    "RECORD_KINDS",
```

S-1.3, the verbs (`:114`).

SEARCH:
```python
    {"history", "current-state", "working-record"}
)
```
REPLACE:
```python
    {"history", "current-state", "working-record"}
)

#: AD-1456 (#2327): how a statement can change a table, as ``scripts/check_store_traces.py`` names it.
CHANGE_VERBS: Final[frozenset[str]] = frozenset(
    {"delete", "drop", "replace", "update", "upsert"}
)
```

S-1.4, what the field says (`:140`).

SEARCH:
```python
    script can read them without an import. Empty means not yet declared.
```
REPLACE:
```python
    script can read them without an import. Empty means not yet declared.

    ``declared_changes`` answers for statements that change a history, a table
    that no code creates, or a table whose name is in a variable (written with
    ``{}``): ``(table, verb, place, statements, reason)``, with a verb of
    ``CHANGE_VERBS``, a place as ``module:Class.method`` and the number of
    statements there (AD-1456). A reason that begins with ``Filed in #N: ``
    names a loss that is on record and not repaired.
```

S-1.5, the field (`:157`).

SEARCH:
```python
    table_records: tuple[tuple[str, str, str], ...] = ()
```
REPLACE:
```python
    table_records: tuple[tuple[str, str, str], ...] = ()
    declared_changes: tuple[tuple[str, str, str, int, str], ...] = ()
```

S-1.6, the mapping (`:181`).

SEARCH:
```python
            payload["table_records"] = [list(record) for record in self.table_records]
```
REPLACE:
```python
            payload["table_records"] = [list(record) for record in self.table_records]
        if self.declared_changes:
            payload["declared_changes"] = [list(change) for change in self.declared_changes]
```

S-1.7, the rules (before `declaration_errors`, `:224`).

SEARCH:
```python
def declaration_errors(declaration: StoreDeclaration) -> tuple[str, ...]:
```
REPLACE:
```python
def _declared_change_problems(where: str, changes: object) -> list[str]:
    """AD-1456: every schema problem with a declaration's ``declared_changes``."""
    if not isinstance(changes, tuple):
        return [f"{where}: 'declared_changes' must be a tuple of (table, verb, place, statements, reason)"]
    problems: list[str] = []
    answered: set[tuple[str, str, str]] = set()
    for change in changes:
        if (
            not isinstance(change, tuple)
            or len(change) != 5
            or any(not isinstance(text, str) or not text.strip() for text in (*change[:3], change[4]))
            or type(change[3]) is not int
            or change[3] < 1
        ):
            problems.append(
                f"{where}: declared change {change!r} must be a table, a verb, a place, a count from 1 and a reason"
            )
            continue
        table, verb, place, _statements, _reason = change
        if verb not in CHANGE_VERBS:
            problems.append(f"{where}: table {table!r} has the verb {verb!r}, not one of {sorted(CHANGE_VERBS)}")
        if not all(part.strip() for part in place.partition(":")):
            problems.append(f"{where}: table {table!r} has the place {place!r}, not one as module:Class.method")
        key = (table, verb, place)
        if key in answered:
            problems.append(f"{where}: table {table!r} has two answers for {verb} in {place}")
        answered.add(key)
    return problems


def declaration_errors(declaration: StoreDeclaration) -> tuple[str, ...]:
```

S-1.8, where they are asked (`:309`).

SEARCH:
```python
    problems.extend(_table_record_problems(where, declaration.table_records))
```
REPLACE:
```python
    problems.extend(_table_record_problems(where, declaration.table_records))
    problems.extend(_declared_change_problems(where, declaration.declared_changes))
```

### S-2: `scripts/check_store_registry.py` (18 blocks)

S-2.1, the rule in the module's words (`:34`).

SEARCH:
```python
    non-blank test and ship unreviewed.
```
REPLACE:
```python
    non-blank test and ship unreviewed. An entry of ``table_records`` or of
    ``declared_changes`` has to have its form too; an answer that stands under
    ``changes`` in a row of the baseline reports as ``baseline-schema``
    (AD-1456).
```

S-2.2, the kinds and the verbs (`:239-241`).

SEARCH:
```python
    {"execute", "executescript", "executemany"}
)
```
REPLACE:
```python
    {"execute", "executescript", "executemany"}
)

#: AD-1456 (#2327): the kinds and the verbs of ``probos.storage.declarations``,
#: which is not imported here. Tests hold them equal.
RECORD_KINDS: tuple[str, ...] = ("history", "current-state", "working-record")
CHANGE_VERBS: tuple[str, ...] = ("delete", "drop", "replace", "update", "upsert")

#: The names that an answer has in a row of the baseline, in the order in which
#: a declaration writes them.
_CHANGE_FIELDS: tuple[str, ...] = ("table", "verb", "place", "statements", "reason")

#: The fields of a declaration that hold a member of an enum.
_ENUM_FIELDS: frozenset[str] = frozenset({"criticality", "retention"})
```

S-2.3, what `unread` holds now (`:290-291`).

SEARCH:
```python
    #: tree that has one (AD-1452). A tracked file that is missing from the disk
    #: is not listed.
```
REPLACE:
```python
    #: tree that has one (AD-1452). Since AD-1456 a tracked file that is missing
    #: from the disk and a part of a declaration that is no literal are here too.
```

S-2.4, a tracked file that is missing (`:357`).

SEARCH:
```python
        candidates = sorted(path for path in tracked if path.is_file())
```
REPLACE:
```python
        candidates = sorted(path for path in tracked if path.is_file())
        index.unread.extend(
            f"{path.as_posix()}: tracked, and not on the disk" for path in tracked if not path.is_file()
        )
```

The list is extended in place: `SymbolIndex` is a frozen dataclass, and `+=` on one of its fields raises `FrozenInstanceError`, with an empty list on the right side too.

S-2.5, a reader of `.sql` files that says what it lost (`:551`).

SEARCH:
```python
def detect_sql_file_stores(src_root: Path) -> dict[str, tuple[str, ...]]:
```
REPLACE:
```python
def read_sql_files(src_root: Path, unread: list[str] | None = None) -> list[tuple[str, str, str]]:
    """The package, the name and the text of each tracked ``.sql`` file (AD-1456).

    One that is lost to a caller is named in ``unread`` with its reason.
    """
    if not src_root.is_dir():
        return []
    lost = [] if unread is None else unread
    tracked = _tracked_files(src_root, "*.sql")
    found: list[tuple[str, str, str]] = []
    for sql_file in sorted(src_root.rglob("*.sql") if tracked is None else tracked):
        package = _sql_owner_package(sql_file, src_root)
        if package is None:
            lost.append(f"{sql_file.as_posix()}: it is in no package")
            continue
        try:
            text = sql_file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError) as exc:
            lost.append(f"{sql_file.as_posix()}: {exc}")
            continue
        found.append((package, sql_file.name, text))
    return found


def detect_sql_file_stores(
    src_root: Path, unread: list[str] | None = None
) -> dict[str, tuple[str, ...]]:
```

S-2.6, the tables come from that reader (`:561-577`).

SEARCH:
```python
    if not src_root.is_dir():
        return {}
    tracked = _tracked_files(src_root, "*.sql")
    candidates = sorted(src_root.rglob("*.sql")) if tracked is None else sorted(tracked)

    found: dict[str, set[str]] = {}
    for sql_file in candidates:
        if not sql_file.is_file():
            continue
        package = _sql_owner_package(sql_file, src_root)
        if package is None:
            continue
        try:
            text = sql_file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        tables = set(_TABLE_NAME_RE.findall(text))
```
REPLACE:
```python
    found: dict[str, set[str]] = {}
    for package, _name, text in read_sql_files(src_root, unread):
        tables = set(_TABLE_NAME_RE.findall(text))
```

S-2.7, the index remembers a lost one (`:603`).

SEARCH:
```python
        for package, tables in detect_sql_file_stores(index.src_root).items():
```
REPLACE:
```python
        for package, tables in detect_sql_file_stores(index.src_root, index.unread).items():
```

S-2.8, the list of declaration modules (`:611-612`).

SEARCH:
```python
def read_declaration_modules(src_root: Path) -> tuple[tuple[str, ...], list[str]]:
    """Read ``DECLARATION_MODULES`` from the store registry by AST."""
```
REPLACE:
```python
def read_declaration_modules(
    src_root: Path, unread: list[str] | None = None
) -> tuple[tuple[str, ...], list[str]]:
    """Read ``DECLARATION_MODULES`` from the store registry by AST.

    A member that is no text is left out, and named in ``unread`` (AD-1456).
    """
```

S-2.9, a member that is no text (`:644-646`).

SEARCH:
```python
            if isinstance(element, ast.Constant) and isinstance(element.value, str):
                names.append(element.value)
        return tuple(names), []
```
REPLACE:
```python
            if isinstance(element, ast.Constant) and isinstance(element.value, str):
                names.append(element.value)
            elif unread is not None:
                unread.append(
                    f"{registry.as_posix()}: a member of DECLARATION_MODULES is no text: {ast.unparse(element)}"
                )
        return tuple(names), []
```

S-2.10, what `_literal` loses (before `read_vocabulary`, `:667`).

SEARCH:
```python
def read_vocabulary(src_root: Path) -> tuple[dict[str, dict[str, str]], list[str]]:
```
REPLACE:
```python
def _is_lost(field_name: str, node: ast.expr) -> bool:
    """Whether :func:`_literal` loses what ``node`` says (AD-1456).

    A name and a call give None, and an attribute gives the marker of an enum,
    which says nothing in a field that holds none.
    """
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return field_name not in _ENUM_FIELDS
    return _literal(node) is None and not isinstance(node, ast.Constant)


def read_vocabulary(src_root: Path) -> tuple[dict[str, dict[str, str]], list[str]]:
```

S-2.11, a field that is no literal (`:787`).

SEARCH:
```python
                    fields[keyword.arg] = _literal(keyword.value)
```
REPLACE:
```python
                    if _is_lost(keyword.arg, keyword.value):
                        index.unread.append(
                            f"{module_name}:{element.lineno}: {keyword.arg} is no literal: {ast.unparse(keyword.value)}"
                        )
                    fields[keyword.arg] = _literal(keyword.value)
```

S-2.12, the rules of a record and of an answer (before `declaration_schema_errors`, `:832`).

SEARCH:
```python
def declaration_schema_errors(
    declaration: dict[str, Any], vocabulary: dict[str, dict[str, str]]
) -> list[str]:
```
REPLACE:
```python
def record_errors(records: object) -> list[str]:
    """What is wrong with the ``table_records`` of one store (AD-1448, mirrored by AD-1456)."""
    if not isinstance(records, tuple):
        return ["'table_records' must be a literal tuple of (table, kind, basis)"]
    problems: list[str] = []
    tables: set[str] = set()
    for record in records:
        if (
            not isinstance(record, tuple)
            or len(record) != 3
            or any(not isinstance(text, str) or not text.strip() for text in record)
        ):
            problems.append(f"table record {record!r} must be three texts that are not blank")
            continue
        table, kind, _basis = record
        if kind not in RECORD_KINDS:
            problems.append(f"table {table!r} has the kind {kind!r}, not one of {sorted(RECORD_KINDS)}")
        if table in tables:
            problems.append(f"table {table!r} is declared twice")
        tables.add(table)
    return problems


def change_errors(changes: Any) -> list[str]:
    """What is wrong with the answers of one store, in a declaration or in a row of the baseline (AD-1456).

    Each is ``(table, verb, place, statements, reason)``. Whether one fits a
    statement is for ``check_store_traces.py``, which reads the statements.
    """
    if not isinstance(changes, tuple):
        return ["the declared changes must be a literal list of (table, verb, place, statements, reason)"]
    problems: list[str] = []
    seen: set[tuple[Any, ...]] = set()
    for change in changes:
        if (
            not isinstance(change, tuple)
            or len(change) != len(_CHANGE_FIELDS)
            or any(not isinstance(text, str) or not text.strip() for text in (*change[:3], change[4]))
            or type(change[3]) is not int
            or change[3] < 1
        ):
            problems.append(f"declared change {change!r} must have a {', a '.join(_CHANGE_FIELDS)}, with a count from 1")
            continue
        table, verb, place = change[:3]
        if verb not in CHANGE_VERBS:
            problems.append(f"table {table!r} has the verb {verb!r}, not one of {sorted(CHANGE_VERBS)}")
        if not all(part.strip() for part in place.partition(":")):
            problems.append(f"table {table!r} has the place {place!r}, not one as module:Class.method")
        if change[:3] in seen:
            problems.append(f"table {table!r} has two answers for {verb} in {place}")
        seen.add(change[:3])
    return problems


def declaration_schema_errors(
    declaration: dict[str, Any], vocabulary: dict[str, dict[str, str]]
) -> list[str]:
```

S-2.13, where a declaration is asked (`:936-940`).

SEARCH:
```python
                    f"{companion!r} cannot also be its own companion schema "
                    "module."
                )
    return problems
```
REPLACE:
```python
                    f"{companion!r} cannot also be its own companion schema "
                    "module."
                )
    problems.extend(
        f"[declaration-schema] {origin} {where}: {problem}"
        for problem in (
            *record_errors(declaration.get("table_records", ())),
            *change_errors(declaration.get("declared_changes", ())),
        )
    )
    return problems
```

S-2.14, the answers in the baseline (before `load_baseline`, `:961`).

SEARCH:
```python
def load_baseline(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
```
REPLACE:
```python
def _row_changes(document: dict[str, Any]) -> dict[str, Any]:
    """What each row of the baseline has under ``changes``, as it stands there, by module (AD-1456).

    A row without the field is left out. One that has it is not, whatever stands there.
    """
    rows = document.get("undeclared_stores")
    return {
        row["module"]: row["changes"]
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict) and isinstance(row.get("module"), str) and "changes" in row
    }


def baseline_changes(document: dict[str, Any]) -> dict[str, Any]:
    """The answers of each row in the form of a declaration, by module (AD-1456).

    One of another shape stays as it is, and :func:`change_errors` refuses it.
    """
    return {
        module: tuple(
            tuple(change[name] for name in _CHANGE_FIELDS)
            if isinstance(change, dict) and set(change) == set(_CHANGE_FIELDS) else change
            for change in changes
        ) if isinstance(changes, list) else changes
        for module, changes in _row_changes(document).items()
    }


def load_baseline(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
```

S-2.15, where the baseline is asked (`:1279`).

SEARCH:
```python
        errors.extend(row_errors)
```
REPLACE:
```python
        errors.extend(row_errors)
        errors.extend(
            f"[baseline-schema] {baseline_path.name}[{module}]: {problem}"
            for module, changes in baseline_changes(document).items()
            for problem in change_errors(changes)
        )
```

S-2.16, the renderer takes them (`:1328`).

SEARCH:
```python
    kinds = baseline_kinds(previous)
```
REPLACE:
```python
    kinds = baseline_kinds(previous)
    changes = _row_changes(previous)  # AD-1456: a row keeps its answers; the scan reports one that fits no statement
```

S-2.17, and writes them (`:1344`).

SEARCH:
```python
                "tables": {table: kinds.get((module, table)) or "" for table in detected[module]},
```
REPLACE:
```python
                "tables": {table: kinds.get((module, table)) or "" for table in detected[module]},
                **({"changes": changes[module]} if module in changes else {}),
```

S-2.18, the head of the file (`:1362`).

SEARCH:
```python
        "# change it, then write the kind here.\n"
```
REPLACE:
```python
        "# change it, then write the kind here.\n"
        "#\n"
        "# A row answers under changes for each statement that removes rows of a\n"
        "# history of its module (AD-1456): table, verb, place, statements, reason.\n"
```

### S-3: `scripts/check_store_traces.py` (20 blocks)

S-3.1, what a run does (`:11-12`).

SEARCH:
```python
**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.
```
REPLACE:
```python
**A finding ends every run with 1** (AD-1456), and so does a report that no longer matches the tree with ``--check``,
which is how the gate's preflight runs it. A change of a history, of a table that no code creates or of one whose name
is in a variable is no finding when its store answers for it: in ``declared_changes`` of its declaration, or under
``changes`` in its row of the baseline. An answer that begins with ``Filed in #N: `` names a loss that is on record.
```

S-3.2, the switch (`:54-55`).

SEARCH:
```python
#: While True, findings are reported and fail nothing. Slice 4 of #2327 sets it to False.
SHADOW = True
```
REPLACE:
```python
#: While True, findings are reported and fail nothing. AD-1456 turned it off, and a test holds it there.
SHADOW = False
```

S-3.3, a gap is a part like a quoted text and a comment (`:65-72`).

SEARCH:
```python
#: Quoted texts and names, and both sorts of comment. Whichever begins first holds the other, as in SQL.
_QUOTED = r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]\n]*\]"
_COMMENT = r"--[^\n]*|/\*.*?(?:\*/|\Z)"
_PARTS = re.compile(_QUOTED + "|" + _COMMENT, re.DOTALL)
#: A gap: a field of ``.format``, with others inside it or not, or a form of ``%``. Comments are taken out before.
_FIELD = r"\{[^{}\n]*(?:\{[^{}\n]*\}[^{}\n]*)*\}"
_PERCENT = r"%(?:\([^()\n]*\))?[#0 +.*\d-]*[A-Za-z]"
_HOLE = re.compile(_FIELD + "|" + _PERCENT)
```
REPLACE:
```python
#: Quoted texts and names, and both sorts of comment.
_TEXT = r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`"
_QUOTED = _TEXT + r"|\[[^\]\n]*\]"
_COMMENT = r"--[^\n]*|/\*.*?(?:\*/|\Z)"
#: A gap is a field of ``.format`` or a form of ``%``. A field ends where the parser of ``str.format`` ends it: in the
#: name, ``[`` takes all up to the next ``]``, a brace too; after ``:`` or ``!`` only braces count, here two deep.
#: ``{{x}}`` is a gap as well: a text can be filled in twice.
_INNER = r"\{[^{}\n]*+\}"
_FIELD_NAME = r"(?:\[[^\]\n]*+\]|[^\[{}:!\n]|" + _INNER + r")*+"
_FIELD_SPEC = r"(?:[^{}\n]|\{(?:[^{}\n]|" + _INNER + r")*+\})*+"
_FIELD = r"\{" + _FIELD_NAME + r"(?:[:!]" + _FIELD_SPEC + r")?\}"
#: The name in ``%(name)s`` takes quoted texts whole, and names in brackets up to the first ``[`` that has no ``]`` on
#: its line. To look again from each later ``[`` of that line finds none and makes a long line slow. Two dashes after
#: ``%`` are no part of the gap, but the comment after a division.
_PERCENT = (
    r"%(?:\((?:" + _QUOTED + r"|[^()\[\n])*+(?:\[(?:" + _TEXT + r"|[^()\n])*+)?\))?"
    r"(?:[#0 +.*\d]|-(?!-))*[A-Za-z]"
)
_HOLE = re.compile(_FIELD + "|" + _PERCENT)
#: Of a gap, a quoted text and a comment, whichever begins first holds the others, so that a comment sign inside a gap
#: opens no comment (AD-1456).
_PARTS = re.compile(_HOLE.pattern + "|" + _QUOTED + "|" + _COMMENT, re.DOTALL)
#: How the answer begins that names a loss on record.
_FILED = re.compile(r"Filed in #\d+: \S")
```

S-3.4, the answers of a scan (`:129`).

SEARCH:
```python
    mismatches: list[str] = field(default_factory=list)
```
REPLACE:
```python
    #: What each store says of changes, as it is written there, and then each answer that fits, by store and change.
    asked: list[tuple[str, Any]] = field(default_factory=list)
    answers: dict[tuple[str, Change], str] = field(default_factory=dict)
    mismatches: list[str] = field(default_factory=list)
```

S-3.5, a lost member is heard (`:157`).

SEARCH:
```python
    names, registry_problems = registry.read_declaration_modules(src_root)
```
REPLACE:
```python
    names, registry_problems = registry.read_declaration_modules(src_root, index.unread)
```

S-3.6, `.sql` files, and the answers after all statements (`:168-169`).

SEARCH:
```python
    found.changes.sort()
    found.unseen.sort()
```
REPLACE:
```python
    for package, name, text in registry.read_sql_files(src_root, found.unread):
        _read_text(found, package, name, text)
    found.changes.sort()
    found.unseen.sort()
    for store, answers in found.asked:
        _take_answers(found, registry, store, answers)
```

`found.unread` is a list of its own by then, so what this read loses goes there. A file that both reads lose is named twice, and the run ends with 2 either way.

S-3.7, what a declaration says (`:178`).

SEARCH:
```python
    found.owners.update(dict.fromkeys(modules, store))
```
REPLACE:
```python
    found.owners.update(dict.fromkeys(modules, store))
    found.asked.append((store, declaration.get("declared_changes", ())))
```

S-3.8, and what a row says (`:221`).

SEARCH:
```python
            found.records[(module, table)] = record
```
REPLACE:
```python
            found.records[(module, table)] = record
    found.asked += registry.baseline_changes(document).items()
```

S-3.9, the answers are compared, and a text is read wherever it comes from (`:224-233`).

SEARCH:
```python
def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        for statement, words, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(words)
                if match is not None:
                    change = Change(_named(statement, match), verb, module, place)
                    (found.unseen if "{}" in change.table else found.changes).append(change)
                    break
```
REPLACE:
```python
def _take_answers(found: Scan, registry: ModuleType, store: str, answers: Any) -> None:
    """Take what ``store`` says of changes, and note each answer that fits none (AD-1456).

    An answer is for as many statements as it names, so that one more in the same place has none.
    """
    problems = registry.change_errors(answers)
    found.mismatches += [f"{store}: {problem}" for problem in problems]
    if problems:
        return  # then none of its answers counts
    counted = Counter([*found.changes, *found.unseen])
    for table, verb, place, statements, reason in answers:
        module, _, where = place.partition(":")
        change = Change(table, verb, module, where)
        if counted[change] != statements:
            found.mismatches.append(
                f"{store}: {verb} of {table} in {place} is answered for {statements} and stands there {counted[change]} "
                "times"
            )
        elif not _may_answer(found, store, change):
            found.mismatches.append(f"{store}: {verb} of {table} in {place} needs no answer of this store")
        else:
            found.answers[(store, change)] = reason


def _read_text(found: Scan, module: str, where: str, text: str) -> None:
    """Take each change that ``text`` makes."""
    for statement, words, trigger in _statements(text):
        place = f"trigger {trigger}" if trigger else where or "module level"
        for verb, pattern in _CHANGES:
            match = pattern.match(words)
            if match is not None:
                change = Change(_named(statement, match), verb, module, place)
                (found.unseen if "{}" in change.table else found.changes).append(change)
                break


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
    for where, text in _texts(tree, ""):
        _read_text(found, module, where, text)
```

S-3.10, a gap is marked where it is found, and one inside a quoted text ends there (`:292-313`; `:297-318` in candidate r3).

SEARCH:
```python
    """One space for a comment. A quoted text stays as it is, apart from the words beside it."""
    text = part[0]
    return " " if text.startswith(("--", "/*")) else f" {text} "


def _covered(part: re.Match[str]) -> str:
    """What ``_plain`` gives, with an ``x`` for each sign between the quotes."""
    text = _plain(part)
    return text if text == " " else f"{text[:2]}{'x' * (len(text) - 4)}{text[-2:]}"


def _readings(sql: str) -> tuple[str, str]:
    """``sql`` without comments and with ``{}`` for each gap, and the same with the quoted texts covered.

    Both have one length, so a place in one is that place in the other. Words are looked for in the covered one, where
    a quoted text cannot pass for a word of the statement; names are read from the other.
    """
    text, cover = _PARTS.sub(_plain, sql), _PARTS.sub(_covered, sql)
    for gap in reversed(list(_HOLE.finditer(text))):  # from the end, so that the places before it stay true
        text = text[:gap.start()] + "{}" + text[gap.end():]
        cover = cover[:gap.start()] + "{}" + cover[gap.end():]
    return text, cover
```
REPLACE:
```python
    """One space for a comment and ``{}`` for a gap. A quoted text keeps its words, apart from those beside it.

    A gap inside it is marked here, so that none reaches from one quoted text into the next.
    """
    text = part[0]
    if text[0] in "{%":
        return "{}"
    return " " if text.startswith(("--", "/*")) else " " + _HOLE.sub("{}", text) + " "


def _covered(part: re.Match[str]) -> str:
    """What ``_plain`` gives, with an ``x`` for each sign between the quotes."""
    text = _plain(part)
    return text if text in (" ", "{}") else f"{text[:2]}{'x' * (len(text) - 4)}{text[-2:]}"


def _readings(sql: str) -> tuple[str, str]:
    """``sql`` without comments and with ``{}`` for each gap, and the same with the quoted texts covered.

    Both have one length, so a place in one is that place in the other. Words are looked for in the covered one, where
    a quoted text cannot pass for a word of the statement; names are read from the other.
    """
    return _PARTS.sub(_plain, sql), _PARTS.sub(_covered, sql)
```

S-3.11, who has to answer, and what fails a run (`:375-382`).

SEARCH:
```python
def findings(found: Scan) -> dict[str, int]:
    """How many findings each class has. These are what fails a run once ``SHADOW`` is False."""
    return {
        "tables without a kind": len(bare_tables(found)),
        "changes of a history": len(history_changes(found)),
        "changes of a table that no code creates": len(orphan_changes(found)),
        "records that do not match the code": len(found.mismatches),
    }
```
REPLACE:
```python
def _asked_stores(found: Scan, change: Change) -> set[str]:
    """The stores that have the table of ``change`` as a history: each of them has to answer."""
    return {
        found.owners[home]
        for home in _homes(found, change)
        if found.records.get((home, change.table), (UNDECLARED, ""))[0] == HISTORY
    }


def _may_answer(found: Scan, store: str, change: Change) -> bool:
    """A history is its store's to answer for. A table that no code creates, or that is in a variable, is anyone's."""
    return store in _asked_stores(found, change) if _homes(found, change) else True


def _answered(found: Scan, change: Change) -> bool:
    given = {store for store, about in found.answers if about == change}
    asked = _asked_stores(found, change)
    return asked <= given if asked else bool(given)


def unanswered(found: Scan, changes: list[Change]) -> list[Change]:
    """Those of ``changes`` for which a store that has to answer does not."""
    return [change for change in changes if not _answered(found, change)]


def _asking(found: Scan) -> list[Change]:
    """Each change that needs an answer, once for each statement."""
    return [*history_changes(found), *orphan_changes(found), *found.unseen]


def losses(found: Scan) -> int:
    """How many statements have an answer that names a loss on record.

    One is enough, also where another store that has to answer gives a reason for the same statement.
    """
    filed = {change for (_, change), reason in found.answers.items() if _FILED.match(reason)}
    return sum(change in filed for change in _asking(found))


def findings(found: Scan) -> dict[str, int]:
    """How many findings each class has. ``_complaints`` has a line for each place of them, and fails the run."""
    return {
        "tables without a kind": len(bare_tables(found)),
        "changes of a history without an answer": len(unanswered(found, history_changes(found))),
        "changes of a table that no code creates without an answer": len(unanswered(found, orphan_changes(found))),
        "changes whose table is in a variable without an answer": len(unanswered(found, found.unseen)),
        "records that do not match the code": len(found.mismatches),
    }


def _complaints(found: Scan) -> list[str]:
    """What each finding is and what it needs, for the one who reads the failed run."""
    return [
        *(
            f"NO KIND: {module} creates {table}. Say what it is in table_records of its store, or in its row of "
            "store-baseline.yaml"
            for module, table in bare_tables(found)
        ),
        *(
            f"NO ANSWER: {change.verb} of {change.table} in {change.module}:{change.where}, {count} statement(s). Leave "
            "a trace instead, or answer in declared_changes of its store or under changes in its row of "
            "store-baseline.yaml"
            for change, count in sorted(Counter(unanswered(found, _asking(found))).items())
        ),
        *(f"NO MATCH: {line}" for line in found.mismatches),
    ]
```

S-3.12, a row shows its answer (`:398-402`).

SEARCH:
```python
def _counted(changes: list[Change]) -> list[tuple[object, ...]]:
    return [
        (change.table, change.verb, change.module, change.where, count)
        for change, count in sorted(Counter(changes).items())
    ]
```
REPLACE:
```python
#: The head of each table of changes.
_ANSWERED = ("Table", "Change", "Module", "Where", "Statements", "Answer")


def _counted(found: Scan, changes: list[Change]) -> list[tuple[object, ...]]:
    return [
        (change.table, change.verb, change.module, change.where, count, _answer(found, change))
        for change, count in sorted(Counter(changes).items())
    ]


def _answer(found: Scan, change: Change) -> str:
    given = sorted({reason for (_, about), reason in found.answers.items() if about == change})
    return " ".join(given) if _answered(found, change) else "**none**"
```

S-3.13, the table in a variable (`:418`).

SEARCH:
```python
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(found.unseen)),
```
REPLACE:
```python
        *_table(_ANSWERED, _counted(found, found.unseen)),
```

S-3.14, what stays of R6 (`:430-431`).

SEARCH:
```python
        "- a statement that is filled in by a field with `--` or `/*` in it, as `%(a--b)s` or `{day:%Y--%m}`: from "
        "there on it is read as a comment, unless the sign stands in square brackets;",
```
REPLACE:
```python
        "- a statement with one of these placeholders in it, and what follows it in the same string: one with a line "
        "break in it, a field with braces more than two deep after its `:`, `%(name)s` with a parenthesis, or with an "
        "unpaired quote or `[`, in the name, and a field inside quotes that holds the same quote unpaired;",
```

S-3.15, what R7 and R8 took off the list (`:437-442`).

SEARCH:
```python
        "- source that is lost without a refusal: a tracked file that is missing from the disk, and a member of "
        "`DECLARATION_MODULES` or a field of a declaration that is no literal (such a `table_records` shows as a "
        "record that does not match);",
        "- the statements of a `.sql` file: only the tables that it creates are known, and nothing of one that cannot "
        "be read;",
        "- a constant string that stands alone as a statement: nothing receives it, except a docstring through "
```
REPLACE:
```python
        "- a constant string that stands alone as a statement: nothing receives it, except a docstring through "
```

S-3.16, the counts (`:479-480`).

SEARCH:
```python
                *findings(found).items(),
                ("changes whose table is in a variable", len(found.unseen)),
```
REPLACE:
```python
                ("changes of a history", len(history_changes(found))),
                ("changes of a table that no code creates", len(orphan_changes(found))),
                ("changes whose table is in a variable", len(found.unseen)),
                ("of these, filed as a loss", losses(found)),
                *findings(found).items(),
```

S-3.17, the answers of the histories (`:485-487`).

SEARCH:
```python
        "Each needs an answer: a removal that is meant to be there, or a repair.",
        "",
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(history_changes(found))),
```
REPLACE:
```python
        "Each needs an answer of its store: why it is meant to be there, or `Filed in #N` for a loss that is on record "
        "and not repaired. An answer approves no loss. It stands in `declared_changes` of the store's declaration, or "
        "under `changes` in its row of `store-baseline.yaml`, and is for the number of statements that it names. A "
        "statement with one filed answer counts as filed, also where another store gives a reason for it.",
        "",
        *_table(_ANSWERED, _counted(found, history_changes(found))),
```

S-3.18, and of the other tables (`:490`).

SEARCH:
```python
        *_table(("Table", "Change", "Module", "Where", "Statements"), _counted(orphan_changes(found))),
```
REPLACE:
```python
        *_table(_ANSWERED, _counted(found, orphan_changes(found))),
```

S-3.19, the help text (`:532`).

SEARCH:
```python
    parser = argparse.ArgumentParser(description="Report what changes a table in place (shadow)")
```
REPLACE:
```python
    parser = argparse.ArgumentParser(description="Report what changes a history, and fail on a change without an answer")
```

S-3.20, the exit code (`:554-560`).

SEARCH:
```python
    if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):
        print(f"STALE: {report} is out of date. Run: python scripts/check_store_traces.py --write", file=sys.stderr)
        return 1
    if any(counts.values()) and not SHADOW:
        print("store traces: a finding has no answer; see the report", file=sys.stderr)
        return 1
    return 0
```
REPLACE:
```python
    failed = [] if SHADOW else _complaints(found)
    if args.check and (not report.is_file() or report.read_text(encoding="utf-8") != text):
        failed.append(f"STALE: {report} is out of date. Run: python scripts/check_store_traces.py --write")
    for line in failed:
        print(line, file=sys.stderr)
    return 1 if failed else 0
```

### S-4: `scripts/run_test_gate.py` (1 block)

S-4.1, the step of the preflight (`:1350-1352`).

SEARCH:
```python
            "store-registry",
            [python, "-P", "scripts/check_store_registry.py", "--check"],
        ),
```
REPLACE:
```python
            "store-registry",
            [python, "-P", "scripts/check_store_registry.py", "--check"],
        ),
        PhaseSpec(
            "store-traces",  # AD-1456 (#2327)
            [python, "-P", "scripts/check_store_traces.py", "--check"],
        ),
```

### S-5: `src/probos/cognitive/storage_declarations.py` (3 blocks)

S-5.1, `cognitive.activation-tracker` (`:44-45`).

SEARCH:
```python
            "backup decision in AD-1265 by bytes."
        ),
```
REPLACE:
```python
            "backup decision in AD-1265 by bytes."
        ),
        declared_changes=(
            (
                "episode_access_log", "delete",
                "probos.cognitive.activation_tracker:ActivationTracker.cleanup_old_accesses", 1,
                "Rows past the age limit of this store go, and no marker stays. Bounded on purpose: the field "
                "reconstruction says that losing the table destroys nothing.",
            ),
            (
                "episode_access_log", "delete",
                "probos.cognitive.activation_tracker:ActivationTracker.delete_episode_accesses", 1,
                "The accesses of an episode go when it is evicted or erased, and stale ones when it is restored. What "
                "the field reconstruction says of the table holds for them too.",
            ),
        ),
```

S-5.2, `cognitive.journal` (`:100-101`).

SEARCH:
```python
            "no upstream to replay it from."
        ),
```
REPLACE:
```python
            "no upstream to replay it from."
        ),
        declared_changes=(
            (
                "journal", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "chain_traces", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "causal_templates", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "cycle_causes", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "cycle_posts", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "ward_room_reads", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "journal", "delete", "probos.cognitive.journal:CognitiveJournal.wipe", 1,
                "Filed in #2333: AD-1456 R4, no marker stays.",
            ),
        ),
```

S-5.3, `cognitive.episode-archive` (`:402-403`).

SEARCH:
```python
            "does. Never read by default recall."
        ),
```
REPLACE:
```python
            "does. Never read by default recall."
        ),
        declared_changes=(
            (
                "archive_access", "delete", "probos.cognitive.episode_archive:EpisodeArchive.erase", 1,
                "Filed in #2333: AD-1456 R5, a marker is not certain.",
            ),
        ),
```

### S-6: `src/probos/storage_declarations.py` (1 block)

S-6.1, `workforce.work-items` (`:63`). The two drops are of its companion module.

SEARCH:
```python
        companion_schema_modules=("probos.economic_calibration",),
```
REPLACE:
```python
        companion_schema_modules=("probos.economic_calibration",),
        declared_changes=(
            (
                "booking_timestamps", "delete", "probos.workforce:WorkItemStore.delete_work_item", 1,
                "Filed in #2333: AD-1456 R2, no marker stays.",
            ),
            (
                "booking_journals", "delete", "probos.workforce:WorkItemStore.delete_work_item", 1,
                "Filed in #2333: AD-1456 R2, no marker stays.",
            ),
            (
                "completion_value_resolutions_legacy", "drop",
                "probos.economic_calibration:_CompletionCalibrationMigrator._migrate_value_resolutions", 1,
                "A migration. Each row was copied to the new layout before, in the same savepoint.",
            ),
            (
                "completion_calibration_spends_legacy", "drop",
                "probos.economic_calibration:_CompletionCalibrationMigrator._migrate_spends", 1,
                "A migration. The rows were copied to the new layout before, in the same savepoint.",
            ),
        ),
```

### S-7: `src/probos/execution/storage_declarations.py` (1 block)

S-7.1, `execution.protected-authority` (`:25-26`).

SEARCH:
```python
            "and transitions are governance evidence."
        ),
```
REPLACE:
```python
            "and transitions are governance evidence."
        ),
        declared_changes=(
            (
                "authority_meta_v1", "drop", "probos.execution.authority:_WitnessSchema._migrate_v1_to_v2", 1,
                "A migration. Its row was copied to the new layout before, in the same transaction.",
            ),
        ),
```

### S-8: `src/probos/substrate/storage_declarations.py` (1 block)

S-8.1, `substrate.event-log` (`:34-35`).

SEARCH:
```python
            "new log start again at 1."
        ),
```
REPLACE:
```python
            "new log start again at 1."
        ),
        declared_changes=(
            (
                "events", "delete", "probos.substrate.event_log:EventLog._delete_head", 1,
                "The retention pass. The same transaction writes the truncation anchor first (BF-942): the last row "
                "that goes. Only the last pass is kept there.",
            ),
            (
                "events", "delete", "probos.substrate.event_log:EventLog.wipe", 1,
                "Filed in #2333: AD-1456 R4, no marker stays.",
            ),
        ),
```

### S-9: `src/probos/threads/storage_declarations.py` (1 block)

S-9.1, `threads.chat-threads` (`:32-33`).

SEARCH:
```python
            "that depends on these being two files with two locks."
        ),
```
REPLACE:
```python
            "that depends on these being two files with two locks."
        ),
        declared_changes=(
            (
                "chat_thread_messages", "delete", "probos.threads:ChatThreadStore.purge_thread", 1,
                "The retention pass. The same transaction writes a tombstone first (AD-986d), without the messages.",
            ),
            (
                "chat_thread_messages", "delete", "probos.threads:ChatThreadStore.delete_thread", 1,
                "Filed in #2333: AD-1456 R3, no marker stays.",
            ),
            (
                "chat_thread_messages", "delete", "probos.threads:ProjectStore.delete_project", 1,
                "Filed in #2333: AD-1456 R3, no marker stays.",
            ),
        ),
```

### S-10: `src/probos/ward_room/storage_declarations.py` (1 block)

S-10.1, `ward-room.threads` (`:41`).

SEARCH:
```python
        companion_schema_modules=("probos.ward_room.models",),
```
REPLACE:
```python
        companion_schema_modules=("probos.ward_room.models",),
        declared_changes=(
            (
                "post_earlier_bodies", "delete",
                "probos.ward_room.models:trigger posts_delete_takes_earlier_bodies", 1,
                "Filed in #2333: AD-1456 R6, a marker is not certain.",
            ),
            (
                "post_earlier_bodies", "delete", "probos.ward_room.models:trigger mod_actions_erase_takes_the_text", 1,
                "The Captain's erase (AD-754), which comes first. The row in mod_actions that fires it stays.",
            ),
            (
                "{}", "update", "probos.ward_room.messages:MessageStore.endorse", 1,
                "The table is threads or posts, and both are current states.",
            ),
        ),
```

### D-1: `docs/development/store-baseline.yaml` (3 blocks)

What the generator renders after S-2, in three places.

D-1.1, the head.

SEARCH:
```yaml
# change it, then write the kind here.
```
REPLACE:
```yaml
# change it, then write the kind here.
#
# A row answers under changes for each statement that removes rows of a
# history of its module (AD-1456): table, verb, place, statements, reason.
```

D-1.2, `probos.artifacts`.

SEARCH:
```yaml
    artifacts: history with removals
```
REPLACE:
```yaml
    artifacts: history with removals
  changes:
  - table: artifacts
    verb: delete
    place: probos.artifacts:ArtifactStore.delete
    statements: 1
    reason: 'Filed in #2333: AD-1456 R1, no marker stays.'
```

D-1.3, `probos.knowledge.archive_store`.

SEARCH:
```yaml
    nature_clearances: history
```
REPLACE:
```yaml
    nature_clearances: history
  changes:
  - table: archive
    verb: delete
    place: probos.knowledge.archive_store:ArchiveStore.erase_entry
    statements: 1
    reason: An erase by the Captain (AD-754). The same transaction writes a marker without content to archive_erasures first.
```

### T-1: new file `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py`

It takes the small tree and the readers of AD-1448's test file, as AD-1452's and AD-1455's do.

```python
"""AD-1456 (#2327): a change of a history needs an answer, and one without fails the build.

The small trees are those of AD-1448's tests. Nothing here turns the switch, and nothing opens a database.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from probos.storage import declarations as model
from tests.test_ad1448_store_trace_report import (
    _BASELINE,
    DELETE,
    READ,
    SCHEMA,
    _build,
    _declaration,
    _module,
    _real,
    _records,
    _script,
    _traces,
)

_ROOT = Path(__file__).absolute().parent.parent
_PLACE = "probos.logbook:Logbook.change"
_REASON = "Rows past their age go."
_ANSWER = ("entries", "delete", _PLACE, 1, _REASON)
_STRAYS = SCHEMA.replace("entries", "strays")
_STRAY_CHANGE = {
    "table": "strays", "verb": "delete", "place": "probos.stray:Logbook.change", "statements": 1, "reason": _REASON,
}


def _answers(changes: Any, kind: str = "history") -> str:
    """The records of the small store with ``changes`` as its answers, as the text of its declaration."""
    return f"{_records(kind)},\n        declared_changes={changes!r}"


def _run(src: Path, *mode: str) -> int:
    return _traces().main([*mode, "--src-root", str(src), "--report", str(src.parent / "report.md")])


def _registry(src: Path, mode: str = "--check") -> int:
    script = _script("check_store_registry")
    return script.main([mode, "--src-root", str(src), "--baseline", str(_baseline_path(src))])


def _baseline_path(src: Path) -> Path:
    return src.parent / "docs" / "development" / "store-baseline.yaml"


def _write_baseline(src: Path, *rows: dict[str, Any]) -> None:
    path = _baseline_path(src)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {**yaml.safe_load(_BASELINE), "undeclared_stores": list(rows)}
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")


# -- What fails the build ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "plan", "said"),
    [
        pytest.param(DELETE, {}, "NO ANSWER: delete of entries in probos.logbook:Logbook.change", id="delete"),
        pytest.param(
            "db.execute('UPDATE entries SET body = 1')", {},
            "NO ANSWER: update of entries in probos.logbook:Logbook.change", id="update",
        ),
        pytest.param(
            READ, {"more": {"stray.py": _module(READ, _STRAYS)}}, "NO KIND: probos.stray creates strays", id="new-table",
        ),
        pytest.param("db.execute('DELETE FROM ' + table)", {}, "NO ANSWER: delete of {} in", id="table-in-a-variable"),
        pytest.param("db.execute('DROP TABLE entries_old')", {}, "NO ANSWER: drop of entries_old in", id="no-such-table"),
        pytest.param(
            READ, {"records": "(('entries', 'history', 'why'), ('pages', 'history', 'why'))"},
            "NO MATCH: layer.logbook: no code of this store creates pages", id="record-that-does-not-match",
        ),
    ],
)
def test_an_unanswered_finding_fails_the_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, plan: dict[str, Any], said: str,
) -> None:
    """With the switch as it is committed, in each mode."""
    src = _build(tmp_path, body, **plan)
    for mode in (["--write"], ["--check"], []):
        capsys.readouterr()
        assert _run(src, *mode) == 1
        assert said in capsys.readouterr().err


def test_a_tree_without_findings_passes(tmp_path: Path) -> None:
    src = _build(tmp_path)
    assert [_run(src, "--write"), _run(src, "--check"), _run(src)] == [0, 0, 0]


# -- What an answer does -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "table", "verb"),
    [
        pytest.param(DELETE, "entries", "delete", id="history"),
        pytest.param("db.execute('DROP TABLE entries_old')", "entries_old", "drop", id="no-such-table"),
        pytest.param("db.execute('DELETE FROM ' + table)", "{}", "delete", id="table-in-a-variable"),
    ],
)
def test_an_answer_lets_a_change_stand(tmp_path: Path, body: str, table: str, verb: str) -> None:
    src = _build(tmp_path, body, records=_answers(((table, verb, _PLACE, 1, _REASON),)))
    assert _run(src, "--write") == 0
    row = f"\n| {table} | {verb} | probos.logbook | Logbook.change | 1 | {_REASON} |\n"
    assert row in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_a_filed_loss_is_counted_as_one(tmp_path: Path) -> None:
    """It passes, and the report does not count it as a change with a reason."""
    counts = []
    for name, reason in (("reason", _REASON), ("filed", "Filed in #2333: no marker stays.")):
        src = _build(tmp_path / name, DELETE, records=_answers(((*_ANSWER[:4], reason),)))
        assert _run(src, "--write") == 0
        report = (tmp_path / name / "report.md").read_text(encoding="utf-8")
        counts.append(re.findall(r"\| of these, filed as a loss \| (\d+) \|", report))
    assert counts == [["0"], ["1"]]


def test_a_change_with_answers_of_both_sorts_counts_as_filed(tmp_path: Path) -> None:
    """Two stores have to answer for one statement: one gives a reason, and the other names a loss."""
    place = "probos.route:Logbook.change"
    src = _build(
        tmp_path, records=_answers((("entries", "delete", place, 1, _REASON),)),
        more={"stray.py": _module(READ), "route.py": _module(DELETE, schema="SELECT 1;")},
    )
    filed = {**_STRAY_CHANGE, "table": "entries", "place": place, "reason": "Filed in #2333: no marker stays."}
    _write_baseline(src, {"module": "probos.stray", "tables": {"entries": "history"}, "changes": [filed]})
    assert _run(src, "--write") == 0
    assert "\n| of these, filed as a loss | 1 |\n" in (tmp_path / "report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("body", "answer", "kind"),
    [
        pytest.param(DELETE, ("entries", "delete", _PLACE, 2, _REASON), "history", id="too-many"),
        pytest.param(f"{DELETE}; {DELETE}", _ANSWER, "history", id="one-more"),
        pytest.param(DELETE, ("entries", "delete", "probos.logbook:Logbook.wipe", 1, _REASON), "history", id="place"),
        pytest.param(DELETE, ("entries", "update", _PLACE, 1, _REASON), "history", id="verb"),
        pytest.param(DELETE, ("pages", "delete", _PLACE, 1, _REASON), "history", id="table"),
        pytest.param(DELETE, _ANSWER, "current-state", id="needs-none"),
    ],
)
def test_an_answer_that_fits_no_change_fails_too(tmp_path: Path, body: str, answer: Any, kind: str) -> None:
    src = _build(tmp_path, body, records=_answers((answer,), kind))
    assert _run(src) == 1
    found = _traces().scan(src)
    assert len(found.mismatches) == 1
    assert found.answers == {}


def test_each_store_that_a_change_may_mean_has_to_answer(tmp_path: Path) -> None:
    """A module that creates no table deletes from one that two stores have as a history."""
    place = "probos.route:Logbook.change"
    src = _build(
        tmp_path, records=_answers((("entries", "delete", place, 1, _REASON),)),
        more={"stray.py": _module(READ), "route.py": _module(DELETE, schema="SELECT 1;")},
    )
    row = {"module": "probos.stray", "tables": {"entries": "history"}}
    _write_baseline(src, row)
    assert _run(src) == 1
    _write_baseline(src, {**row, "changes": [{**_STRAY_CHANGE, "table": "entries", "place": place}]})
    assert _run(src) == 0


def test_a_row_of_the_baseline_answers_for_its_store(tmp_path: Path) -> None:
    """And ``--update-baseline`` keeps the answer."""
    src = _build(tmp_path, more={"stray.py": _module(DELETE.replace("entries", "strays"), _STRAYS)})
    row = {
        "module": "probos.stray", "tables": {"strays": "history with removals"}, "changes": [_STRAY_CHANGE],
    }
    _write_baseline(src, row)
    assert _run(src) == 0
    assert _registry(src) == 0
    assert _registry(src, "--update-baseline") == 0
    assert yaml.safe_load(_baseline_path(src).read_text(encoding="utf-8"))["undeclared_stores"] == [row]


# -- The form of a record and of an answer -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((_ANSWER[:4],), id="four-fields"),
        pytest.param(((*_ANSWER[:4], " "),), id="blank-reason"),
        pytest.param((("entries", "erase", _PLACE, 1, _REASON),), id="unknown-verb"),
        pytest.param((("entries", "delete", "Logbook.change", 1, _REASON),), id="no-module"),
        pytest.param((("entries", "delete", _PLACE, 0, _REASON),), id="zero"),
        pytest.param((("entries", "delete", _PLACE, True, _REASON),), id="no-number"),
        pytest.param((_ANSWER, _ANSWER), id="twice"),
    ],
)
def test_each_reader_refuses_a_malformed_answer(tmp_path: Path, changes: Any) -> None:
    """The model, the registry step and the scan."""
    assert len(model.declaration_errors(_declaration(declared_changes=changes))) == 1
    assert len(_script("check_store_registry").change_errors(changes)) == 1
    src = _build(tmp_path, DELETE, records=_answers(changes))
    _write_baseline(src)
    assert _registry(src) == 1
    assert _run(src) == 1


@pytest.mark.parametrize("fault", ["no-reason", "unknown-verb"])
def test_a_malformed_answer_in_the_baseline_fails_the_registry_step(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], fault: str,
) -> None:
    change = dict(_STRAY_CHANGE)
    if fault == "no-reason":
        del change["reason"]
    else:
        change["verb"] = "erase"
    src = _build(tmp_path, more={"stray.py": _module(DELETE.replace("entries", "strays"), _STRAYS)})
    _write_baseline(
        src, {"module": "probos.stray", "tables": {"strays": "history with removals"}, "changes": [change]},
    )
    assert _registry(src) == 1
    assert "[baseline-schema] store-baseline.yaml[probos.stray]: " in capsys.readouterr().err


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        pytest.param(None, 1, id="null"),
        pytest.param(False, 1, id="false"),
        pytest.param(0, 1, id="zero"),
        pytest.param({}, 1, id="mapping"),
        pytest.param("", 1, id="text"),
        pytest.param([], 0, id="empty-list"),
    ],
)
def test_what_a_row_has_under_changes_is_a_list(tmp_path: Path, changes: Any, code: int) -> None:
    """No statement of this tree needs an answer, so that no other finding stands in for this one."""
    src = _build(tmp_path, more={"stray.py": _module(READ, _STRAYS)})
    row = {"module": "probos.stray", "tables": {"strays": "history"}, "changes": changes}
    _write_baseline(src, row)
    assert _run(src) == code
    assert _registry(src) == code
    assert _registry(src, "--update-baseline") == 0  # which hides nothing: what stood there stands there still
    assert yaml.safe_load(_baseline_path(src).read_text(encoding="utf-8"))["undeclared_stores"] == [row]


@pytest.mark.parametrize(
    "records",
    [
        pytest.param("entries", id="not-a-tuple"),
        pytest.param((("entries", "history"),), id="two-fields"),
        pytest.param((("entries", "for-ever", "why"),), id="unknown-kind"),
        pytest.param((("entries", "history", "why"), ("entries", "current-state", "why")), id="twice"),
    ],
)
def test_the_registry_step_refuses_a_malformed_record(tmp_path: Path, records: Any) -> None:
    """The rules of the model (AD-1448), which the registry's script did not have."""
    assert len(_script("check_store_registry").record_errors(records)) == 1
    assert len(model.declaration_errors(_declaration(table_records=records))) == 1
    src = _build(tmp_path, records=repr(records))
    _write_baseline(src)
    assert _registry(src) == 1


def test_the_scripts_and_the_model_know_the_same_kinds_and_verbs() -> None:
    registry = _script("check_store_registry")
    assert set(registry.RECORD_KINDS) == model.RECORD_KINDS
    assert set(registry.CHANGE_VERBS) == model.CHANGE_VERBS
    assert {verb for verb, _ in _traces()._CHANGES} == model.CHANGE_VERBS


# -- The three limits of AD-1452 ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute('DELETE FROM %(a--b)s' % {'a--b': table})", id="percent"),
        pytest.param("db.execute('DELETE FROM %(a/*b)s' % {'a/*b': table})", id="percent-and-slash"),
        pytest.param("db.execute('DELETE FROM {day:%Y--%m}'.format(day=table))", id="format"),
    ],
)
def test_a_gap_that_holds_a_comment_sign_is_listed(tmp_path: Path, body: str) -> None:
    """R6: the statement was cut off at the sign, and was then neither a change nor unseen."""
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]


@pytest.mark.parametrize(
    ("sql", "changes"),
    [
        pytest.param("/* { */ DELETE FROM entries /* } */", 1, id="brace-to-brace"),
        pytest.param("-- {a\nDELETE FROM entries -- }", 1, id="open-brace"),
        pytest.param("/* 5 % */ DELETE FROM entries", 1, id="percent"),
        pytest.param("SELECT 5 % -- b; DELETE FROM entries\n", 0, id="division"),
    ],
)
def test_a_comment_holds_what_looks_like_a_gap(tmp_path: Path, sql: str, changes: int) -> None:
    found = _traces().scan(_build(tmp_path, f"db.execute({sql!r})"))
    assert len(found.changes) == changes
    assert found.unseen == []


@pytest.mark.parametrize(
    ("sql", "changed", "unseen"),
    [
        pytest.param("SELECT '{'; DELETE FROM entries; SELECT '}'", ["entries"], [], id="two-braces"),
        pytest.param('DELETE FROM "%s"', [], ["{}"], id="gap-in-quotes"),
        pytest.param("SELECT 5 %('a) b'); DELETE FROM entries; SELECT 'x'", ["entries"], [], id="quotes-after-percent"),
        pytest.param(
            "SELECT 5 %([a) b'c]); DELETE FROM entries; SELECT 'x'", ["entries"], [], id="brackets-after-percent",
        ),
        pytest.param("DELETE FROM %(a[)s", [], ["{}"], id="open-bracket-in-name"),
        pytest.param("SELECT {m['}']}; DELETE FROM entries; SELECT 'x'", ["entries"], [], id="brace-in-index"),
        pytest.param("SELECT {a:[>3}; DELETE FROM entries; SELECT [b]", ["entries"], [], id="bracket-in-spec"),
        pytest.param("DELETE FROM {a:{b[{}]}}", [], ["{}"], id="braces-in-spec"),
    ],
)
def test_no_gap_reaches_over_the_end_of_a_quoted_text(
    tmp_path: Path, sql: str, changed: list[str], unseen: list[str],
) -> None:
    """One inside such a text ends there, and a division by one is none. A field ends where Python ends it."""
    found = _traces().scan(_build(tmp_path, f"db.execute({sql!r})"))
    assert [change.table for change in found.changes] == changed
    assert [change.table for change in found.unseen] == unseen


@pytest.mark.parametrize(
    ("records", "more", "said"),
    [
        pytest.param("RECORDS", {}, "table_records is no literal: RECORDS", id="name"),
        pytest.param("kinds.ALL", {}, "table_records is no literal: kinds.ALL", id="attribute"),
        pytest.param(
            None, {"storage/registry.py": 'DECLARATION_MODULES = ("probos.storage_declarations", MORE)\n'},
            "a member of DECLARATION_MODULES is no text: MORE", id="member",
        ),
    ],
)
def test_a_declaration_that_is_no_literal_ends_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], records: str | None, more: dict[str, str], said: str,
) -> None:
    """R7."""
    src = _build(tmp_path, records=records, more=more)
    assert _run(src, "--write") == 2
    assert said in capsys.readouterr().err
    assert not (tmp_path / "report.md").exists()


def test_a_tracked_file_that_is_missing_ends_the_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """R8, in a small git tree: outside one the files of the disk are all there is to know."""
    src = _build(tmp_path, more={"stray.py": "LIMIT = 1\n"})
    for command in (["init", "-q"], ["add", "."]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True, capture_output=True)
    assert _run(src) == 0  # premise
    (src / "probos" / "stray.py").unlink()
    assert _run(src) == 2
    assert "stray.py: tracked, and not on the disk" in capsys.readouterr().err


def test_a_statement_of_a_sql_file_is_read(tmp_path: Path) -> None:
    traces = _traces()
    src = _build(tmp_path, more={"purge.sql": "-- each year\nDELETE FROM entries;\n"})
    assert traces.history_changes(traces.scan(src)) == [traces.Change("entries", "delete", "probos", "purge.sql")]
    assert _run(src) == 1


@pytest.mark.parametrize(
    ("name", "content", "said"),
    [
        pytest.param("probos/purge.sql", b"-- \xff\nDELETE FROM entries;", "purge.sql: ", id="not-utf-8"),
        pytest.param("purge.sql", b"DELETE FROM entries;", "purge.sql: it is in no package", id="no-package"),
    ],
)
def test_a_sql_file_that_is_lost_ends_the_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, content: bytes, said: str,
) -> None:
    src = _build(tmp_path)
    (src / name).write_bytes(content)
    assert _run(src) == 2
    assert said in capsys.readouterr().err


def test_a_sql_file_that_only_the_second_read_loses_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    """The first read is for the tables of the file, and the second for its statements."""
    src = _build(tmp_path, more={"purge.sql": "DELETE FROM entries;\n"})
    read_text = Path.read_text
    reads: list[Path] = []

    def read(path: Path, *args: Any, **kwargs: Any) -> str:
        if path.name == "purge.sql":
            reads.append(path)
            if len(reads) == 2:
                raise OSError("it went between the two")
        return read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert _run(src, "--write") == 2
    assert "purge.sql: it went between the two" in capsys.readouterr().err
    assert not (tmp_path / "report.md").exists()


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_tree_passes() -> None:
    """What the gate asks of each change from now on. What to do stands in the lines that the run prints."""
    traces = _traces()
    assert traces.SHADOW is False
    assert traces.main([]) == 0


def test_the_gate_runs_the_scan() -> None:
    gate = (_ROOT / "scripts" / "run_test_gate.py").read_text(encoding="utf-8")
    assert '[python, "-P", "scripts/check_store_traces.py", "--check"]' in gate


def test_the_losses_on_record_are_these() -> None:
    """One that is repaired leaves this list, and one with a new table or function has to come in.

    The module and the verb are not compared (#2333, AD-1456 R7).
    """
    filed = {
        (change.table, change.where): reason
        for (_, change), reason in _real().answers.items() if _traces()._FILED.match(reason)
    }
    pruned = ("journal", "chain_traces", "causal_templates", "cycle_causes", "cycle_posts", "ward_room_reads")
    without = {
        **{(table, "CognitiveJournal.prune"): "AD-1452 R5" for table in pruned},
        ("artifacts", "ArtifactStore.delete"): "AD-1456 R1",
        ("booking_timestamps", "WorkItemStore.delete_work_item"): "AD-1456 R2",
        ("booking_journals", "WorkItemStore.delete_work_item"): "AD-1456 R2",
        ("chat_thread_messages", "ChatThreadStore.delete_thread"): "AD-1456 R3",
        ("chat_thread_messages", "ProjectStore.delete_project"): "AD-1456 R3",
        ("events", "EventLog.wipe"): "AD-1456 R4",
        ("journal", "CognitiveJournal.wipe"): "AD-1456 R4",
    }
    at_times = {  # a marker that a setting or a failed write can take away
        ("archive_access", "EpisodeArchive.erase"): "AD-1456 R5",
        ("post_earlier_bodies", "trigger posts_delete_takes_earlier_bodies"): "AD-1456 R6",
    }
    assert filed == {
        **{place: f"Filed in #2333: {item}, no marker stays." for place, item in without.items()},
        **{place: f"Filed in #2333: {item}, a marker is not certain." for place, item in at_times.items()},
    }


def test_the_table_in_a_variable_is_one_of_two_current_states() -> None:
    """What the answer for it says: if the line changes, somebody reads the answer again."""
    found = _real()
    assert _traces().unanswered(found, found.unseen) == []
    assert [(change.table, change.where) for change in found.unseen] == [("{}", "MessageStore.endorse")]
    source = (_ROOT / "src" / "probos" / "ward_room" / "messages.py").read_text(encoding="utf-8")
    assert '        table = "threads" if target_type == "thread" else "posts"\n' in source
    kinds = {table: kind for (_, table), (kind, _) in found.records.items()}
    assert (kinds["threads"], kinds["posts"]) == ("current-state", "current-state")
```

### T-2: `tests/test_ad1448_store_trace_report.py` (2 blocks)

T-2.1, the switch has to be turned on first (`:310`).

SEARCH:
```python
    assert run() == [0, 0]
```
REPLACE:
```python
    monkeypatch.setattr(traces, "SHADOW", True)  # AD-1456: it is off in the committed script
    assert run() == [0, 0]
```

T-2.2, a stale report in a tree without a finding, so that the exit codes are about the report (`:319`).

SEARCH:
```python
    where = ["--src-root", str(_build(tmp_path, DELETE)), "--report", str(report)]
```
REPLACE:
```python
    where = ["--src-root", str(_build(tmp_path)), "--report", str(report)]
```

### T-3: `tests/test_ad1256_store_registry.py` (1 block)

T-3.1, the two readers are compared for the new field too (`:948`).

SEARCH:
```python
            if key == "table_records":  # AD-1448
```
REPLACE:
```python
            if key in {"table_records", "declared_changes"}:  # AD-1448, AD-1456
```

### T-4: `tests/test_run_test_gate.py` (2 blocks)

T-4.1, the list of the steps (`:298-299`).

SEARCH:
```python
        "store-registry",
        "compile",
```
REPLACE:
```python
        "store-registry",
        "store-traces",
        "compile",
```

T-4.2, its script (`:307`).

SEARCH:
```python
    assert "scripts/check_store_registry.py" in flattened
```
REPLACE:
```python
    assert "scripts/check_store_registry.py" in flattened
    assert "scripts/check_store_traces.py" in flattened
```

### T-5: `tests/test_ad1452_store_trace_reading.py` (1 block)

T-5.1, a docstring that S-3.6 makes untrue (`:289`). Both assertions under it stay.

SEARCH:
```python
    """As far as the scan can tell. It reads no statement of a ``.sql`` file, so there is to be none."""
```
REPLACE:
```python
    """As far as the scan can tell. It reads a ``.sql`` file too (AD-1456), and ``src/`` has none."""
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1456 (YYYY-MM-DD), #2327 -- a change of a history without an answer fails the build.** Slice 4, the last; #2327 ends.
- **What fails from now on.** A new table without a kind, and a statement that changes a history, a table that no code creates or a table whose name is in a variable, when its store does not answer for it. The gate asks before pytest (`store-traces`), and CI in the suite.
- **What an answer is.** `declared_changes` in the declaration of the store, or `changes` in its row of `docs/development/store-baseline.yaml`: the table, the verb, the place, the number of statements and a reason.
- **What is not excused.** Of the 27 removals from histories 19 leave no trace in the ship's data, and 2 leave one only while a setting is on. Their answers say "Filed in #2333" and the report counts them apart; the other 6 have a reason.
- **The scan.** A gap with a comment sign in it, a statement between two quoted braces, a declaration that is no literal, a tracked file that is missing and the statements of a `.sql` file no longer pass unseen.
- **Shown by.** `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1456 -- a change of a history needs an answer, and a loss is filed and not excused (YYYY-MM-DD, #2327)

**Decision.** The trace scan fails the build. A statement that changes a history needs an answer of the store that has it, in `declared_changes` or in the store's row of the baseline. The scan is a step of the gate's preflight, before pytest.

**An answer is for a number of statements.** Without it, one more `DELETE` in a function that has an answer would pass.

**Two sorts of answer.** A reason, if the code leaves something that says that rows went, or if the store says in writing that the loss costs nothing. Otherwise `Filed in #N`, whoever asked for the removal: the erase comes first (AD-754), and it leaves a marker. A trace that a setting or a failed write can take away is no reason. Filed ones are counted apart.

**An answer that fits no statement fails too,** so that it goes with its statement.

**Rejected.** Repairing the filed removals in the same slice: each needs a design for its marker. A count of open issues in the build, which would need the network.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1456_a_change_of_a_history_needs_an_answer.py -n 0 -q -rf` | 58 failed, 10 passed (section 5) |
| R2 (**the switch**) | C1 | `PY scripts/check_store_traces.py` | exit 0, and the line with five counts, each 0 |
| R3 | C1 | the command of R1 | 68 passed |
| R4 | C1 | `tests/test_ad1448_store_trace_report.py`, `tests/test_ad1452_store_trace_reading.py`, `tests/test_ad1455_each_table_has_a_kind.py`, `tests/test_ad1256_store_registry.py` and `tests/test_run_test_gate.py`, `-n 0 -q` | all pass |
| R5 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R6 | C1 | `PY -P scripts/check_store_registry.py --check`, and `PY -P scripts/check_store_traces.py --check` with its time | exit 0 twice; the registry's line as on the base; the seconds go in the pull request |
| R7 | C1 | `PY scripts/check_store_registry.py --update-baseline`, then `git diff --stat` of the baseline | no change |
| R8 | C1 | G1 to G5 of section 7 | all pass |
| R9 (**again before the gate**) | the merged tree that the gate gets | both commands of R6 | exit 0 twice |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 6 + 5 + 6 + 2 + 8 + 2 + 6 + 4 + 1 + 3 + 3 + 3 + 5 + 4 = 58):

- **`assert 0 == 1`, 6 cases:** `test_an_unanswered_finding_fails_the_build`. The base reports and passes.
- **The row without an answer, 3 cases, and the count that is not there, 2:** `test_an_answer_lets_a_change_stand`, `test_a_filed_loss_is_counted_as_one`, `test_a_change_with_answers_of_both_sorts_counts_as_filed`.
- **`assert 0 == 1`, 6 cases:** `test_an_answer_that_fits_no_change_fails_too`.
- **`assert 0 == 1`, 1 case, and the lost `changes`, 1:** `test_each_store_that_a_change_may_mean_has_to_answer`, `test_a_row_of_the_baseline_answers_for_its_store`.
- **`TypeError` for the keyword `declared_changes`, 8 cases:** `test_each_reader_refuses_a_malformed_answer`.
- **`assert 0 == 1`, 2 cases:** `test_a_malformed_answer_in_the_baseline_fails_the_registry_step`.
- **`assert 0 == 1`, 5 cases, and the lost `changes`, 1 (`empty-list`):** `test_what_a_row_has_under_changes_is_a_list`.
- **`AttributeError`, no `record_errors`, 4 cases:** `test_the_registry_step_refuses_a_malformed_record`.
- **`AttributeError`, no `RECORD_KINDS`, 1 case:** `test_the_scripts_and_the_model_know_the_same_kinds_and_verbs`.
- **An empty list of unseen changes, 3 cases:** `test_a_gap_that_holds_a_comment_sign_is_listed`.
- **An empty list of changes, 2 cases (`two-braces`, `bracket-in-spec`), and one of unseen changes, 1 (`braces-in-spec`):** `test_no_gap_reaches_over_the_end_of_a_quoted_text`.
- **`assert 0 == 2`, 3 cases:** `test_a_declaration_that_is_no_literal_ends_the_run`.
- **`assert 0 == 2` after the premise, 1; an empty list, 1; `assert 0 == 2`, 3:** the four tests of R8.
- **The committed tree, 4 cases:** `SHADOW` is True; no step in the gate; no `answers`; no `unanswered`.

**The ten that pass on the base** are `test_a_tree_without_findings_passes`, the four cases of `test_a_comment_holds_what_looks_like_a_gap`, and `gap-in-quotes`, `quotes-after-percent`, `brackets-after-percent`, `open-bracket-in-name` and `brace-in-index` of `test_no_gap_reaches_over_the_end_of_a_quoted_text`. They hold what the repair of R6 and the switch could break; M16, M29, M33 and M35 show one each, and M30 two. `brace-in-index` failed on the candidate of review round 2 (the orchestrator's probe).

A first failure other than the one named here, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

**The orchestrator reads the report's diff before the review,** against the list in section 3.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_an_unanswered_finding_fails_the_build` (`delete`, `update`, `new-table`, `table-in-a-variable`, `no-such-table`, `record-that-does-not-match`) | 6 | **red** | **the fourth and the fifth "Done when" line**; each class of finding, exit 1 in each mode, and the line that says what to do |
| `test_a_tree_without_findings_passes` | 1 | green | exit 0 in each mode |
| `test_an_answer_lets_a_change_stand` (`history`, `no-such-table`, `table-in-a-variable`) | 3 | **red** | exit 0, and the reason in the report |
| `test_a_filed_loss_is_counted_as_one` | 1 | **red** | a loss is not shown as a reason |
| `test_a_change_with_answers_of_both_sorts_counts_as_filed` | 1 | **red** | one filed answer is enough for the count |
| `test_an_answer_that_fits_no_change_fails_too` (`too-many`, `one-more`, `place`, `verb`, `table`, `needs-none`) | 6 | **red** | an answer covers what it names and no more |
| `test_each_store_that_a_change_may_mean_has_to_answer` | 1 | **red** | one store cannot answer for another |
| `test_a_row_of_the_baseline_answers_for_its_store` | 1 | **red** | `changes` in a row, for the scan, the registry and the generator |
| `test_each_reader_refuses_a_malformed_answer` (`not-a-tuple`, `four-fields`, `blank-reason`, `unknown-verb`, `no-module`, `zero`, `no-number`, `twice`) | 8 | **red** | the model and the two scripts have the same rules |
| `test_a_malformed_answer_in_the_baseline_fails_the_registry_step` (`no-reason`, `unknown-verb`) | 2 | **red** | the same in a row |
| `test_what_a_row_has_under_changes_is_a_list` (`null`, `false`, `zero`, `mapping`, `text`, `empty-list`) | 6 | **red** | a field that is there is checked, whatever it holds: by the scan and the registry, and the generator keeps it |
| `test_the_registry_step_refuses_a_malformed_record` (`not-a-tuple`, `two-fields`, `unknown-kind`, `twice`) | 4 | **red** | the record rules are mirrored |
| `test_the_scripts_and_the_model_know_the_same_kinds_and_verbs` | 1 | **red** | no drift between the three |
| `test_a_gap_that_holds_a_comment_sign_is_listed` (`percent`, `percent-and-slash`, `format`) | 3 | **red** | R6 |
| `test_a_comment_holds_what_looks_like_a_gap` (`brace-to-brace`, `open-brace`, `percent`, `division`) | 4 | green | the repair of R6 loses no statement of these four and makes none |
| `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`two-braces`, `gap-in-quotes`, `quotes-after-percent`, `brackets-after-percent`, `open-bracket-in-name`, `brace-in-index`, `bracket-in-spec`, `braces-in-spec`) | 8 | `two-braces`, `bracket-in-spec` and `braces-in-spec` **red**, 5 green | a statement between two quoted braces is read, a gap in a quoted name is still seen, a division by a quoted text or by a name in brackets is none, a `%(name)s` with an open bracket in the name is still seen, and a field with a brace in its index, a bracket after its `:` or braces two deep there ends where Python ends it |
| `test_a_declaration_that_is_no_literal_ends_the_run` (`name`, `attribute`, `member`) | 3 | **red** | R7 |
| `test_a_tracked_file_that_is_missing_ends_the_run` | 1 | **red** | R8 |
| `test_a_statement_of_a_sql_file_is_read` | 1 | **red** | R8 |
| `test_a_sql_file_that_is_lost_ends_the_run` (`not-utf-8`, `no-package`) | 2 | **red** | R8 |
| `test_a_sql_file_that_only_the_second_read_loses_ends_the_run` | 1 | **red** | R8, at the read for the statements |
| `test_the_committed_tree_passes` | 1 | **red** | **the third "Done when" line**: the switch is off and `main([])` is 0 |
| `test_the_gate_runs_the_scan` | 1 | **red** | the preflight step |
| `test_the_losses_on_record_are_these` | 1 | **red** | which tables and functions have a filed answer, and the item of each; not the module or the verb (R7 of section 9a) |
| `test_the_table_in_a_variable_is_one_of_two_current_states` | 1 | **red** | the two facts in that answer |

Twenty-five functions, 68 cases: 58 red and 10 green on the base.

**Existing tests that change (found by the searches of section 14):**

| File | Test | Why |
|---|---|---|
| `tests/test_ad1448_store_trace_report.py` | `test_findings_do_not_fail_the_run_until_the_switch_is_turned` | its first half needs the switch on |
| the same | `test_a_stale_report_fails_only_when_asked` | its tree had a finding, which fails now; the test is about the report |
| `tests/test_ad1256_store_registry.py` | `test_the_ast_and_import_paths_agree_on_every_declaration` | compares each key of each declaration: the new one is a list there and a tuple here |
| `tests/test_run_test_gate.py` | `test_preflight_contains_import_origin_generated_and_compile_checks` | the exact list of the steps |
| `tests/test_ad1452_store_trace_reading.py` | `test_the_committed_tree_is_read_whole` | its docstring only: it said that the scan reads no statement of a `.sql` file |

**Checked and left:**

- **The three whole comparisons of a declaration** (AD-1196 `identity.key-binding`, AD-1197 `federation.envelope-replay`, AD-1206 `fault.issue-filings`): none of the three gets an answer, and an empty field is not in the mapping (S-1.6). The same for `test_declaration_without_companion_preserves_exact_mapping` (AD-1256).
- **The whole baseline:** `test_update_baseline_is_byte_identical_on_the_committed_tree` and `test_check_passes_on_the_committed_tree` (AD-1256) pass with D-1 and are what holds it.
- **The whole report:** `test_the_committed_report_is_current` (AD-1448) passes only with the new one. Its rows in the small trees are compared up to the number of statements, and the new column comes after that.
- AD-1448's tests of `findings` ask for any or for the class of the records, whose name stays. AD-1452's `_refusals` sets the switch both ways. AD-1455's two uses of `main` of the scan expect 2.
- `test_preflight_wires_the_store_registry_phase` (AD-1256) and the facade's order test (AD-1270e1) compare places of steps whose order stays. The gate's other tests put their own steps in.
- AD-1256's tests of `.sql` files ask for the same mapping, which S-2.6 gives.
- AD-1452's ten cases of a gap and its quoted names keep their results with S-3.10: each gap of theirs stands outside quotes, or whole in one quoted name (`quoted-gap`). Six of them are fields, and each was traced through the new S-3.3: `{name!s}`, `{name:>8}`, `{name:{rest}}`, `{name[0]}`, `{tables[--]}` and `"{name!s}"` are one gap as before. `{name}` of AD-1448 too, and its and AD-1452's other statements have no `{`. The forms of `%` among them have no bracket and no quote in a name. AD-1455's tests feed no statement with a gap.

**What is not tested:** that an item of #2333 exists for each filed answer, which the orchestrator writes; that a reason is true, which section 13 rests on reading; the four placeholders that the report names as not read; the time of the step (R6 measures it) and of a long line (section 13 has readings of one host, and no bound).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `scripts/check_store_traces.py` | `SHADOW = False` | `SHADOW = True` | `test_an_unanswered_finding_fails_the_build`, `test_an_answer_that_fits_no_change_fails_too`, `test_each_store_that_a_change_may_mean_has_to_answer`, `test_each_reader_refuses_a_malformed_answer`, `test_what_a_row_has_under_changes_is_a_list` (`null`, `false`, `zero`, `mapping`, `text`), `test_a_statement_of_a_sql_file_is_read`, `test_the_committed_tree_passes` |
| M2 | `scripts/check_store_traces.py` | `if counted[change] != statements:` | `if counted[change] < 1:` | `test_an_answer_that_fits_no_change_fails_too` (`too-many`, `one-more`) |
| M3 | `scripts/check_store_traces.py` | `elif not _may_answer(found, store, change):` | `elif False:` | `test_an_answer_that_fits_no_change_fails_too` (`needs-none`) |
| M4 | `scripts/check_store_traces.py` | `return asked <= given if asked else bool(given)` | `return bool(given)` | `test_each_store_that_a_change_may_mean_has_to_answer` |
| M5 | `scripts/check_store_traces.py` | `*orphan_changes(found), *found.unseen]` | `*orphan_changes(found)]` | `test_an_unanswered_finding_fails_the_build` (`table-in-a-variable`) |
| M6 | `scripts/check_store_traces.py` | `return [*history_changes(found), *orphan_changes(found),` | `return [*history_changes(found),` | `test_an_unanswered_finding_fails_the_build` (`no-such-table`) |
| M7 | `scripts/check_store_traces.py` | `if _FILED.match(reason)}` | `if False}` | `test_a_filed_loss_is_counted_as_one`, `test_a_change_with_answers_of_both_sorts_counts_as_filed` |
| M8 | `scripts/check_store_registry.py` | `or change[3] < 1` | `or change[3] < 0` | `test_each_reader_refuses_a_malformed_answer` (`zero`) |
| M9 | `scripts/check_store_registry.py` | `if verb not in CHANGE_VERBS:` | `if False:` | `test_each_reader_refuses_a_malformed_answer` (`unknown-verb`), `test_a_malformed_answer_in_the_baseline_fails_the_registry_step` (`unknown-verb`) |
| M10 | `scripts/check_store_registry.py` | `if change[:3] in seen:` | `if False:` | `test_each_reader_refuses_a_malformed_answer` (`twice`) |
| M11 | `src/probos/storage/declarations.py` | `if key in answered:` | `if False:` | `test_each_reader_refuses_a_malformed_answer` (`twice`) |
| M12 | `scripts/check_store_registry.py` | `for module, changes in baseline_changes(document).items()` | `for module, changes in {}.items()` | `test_a_malformed_answer_in_the_baseline_fails_the_registry_step`, `test_what_a_row_has_under_changes_is_a_list` (`null`, `false`, `zero`, `mapping`, `text`) |
| M13 | `scripts/check_store_registry.py` | `**({"changes": changes[module]} if module in changes else {}),` | `**{},` | `test_a_row_of_the_baseline_answers_for_its_store`, `test_what_a_row_has_under_changes_is_a_list` |
| M14 | `scripts/check_store_registry.py` | `if kind not in RECORD_KINDS:` | `if False:` | `test_the_registry_step_refuses_a_malformed_record` (`unknown-kind`) |
| M15 | `scripts/check_store_traces.py` | `_PARTS = re.compile(_HOLE.pattern` | `_PARTS = re.compile(r"(?!)"` | `test_a_gap_that_holds_a_comment_sign_is_listed`, `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`open-bracket-in-name`, `bracket-in-spec`, `braces-in-spec`) |
| M16 | `scripts/check_store_traces.py` | `-(?!-))*[A-Za-z]"` | `-)*[A-Za-z]"` | `test_a_comment_holds_what_looks_like_a_gap` (`division`) |
| M17 | `scripts/check_store_registry.py` | `return field_name not in _ENUM_FIELDS` | `return False` | `test_a_declaration_that_is_no_literal_ends_the_run` (`attribute`) |
| M18 | `scripts/check_store_registry.py` | `if _is_lost(keyword.arg, keyword.value):` | `if False:` | `test_a_declaration_that_is_no_literal_ends_the_run` (`name`, `attribute`) |
| M19 | `scripts/check_store_registry.py` | `elif unread is not None:` | `elif False:` | `test_a_declaration_that_is_no_literal_ends_the_run` (`member`) |
| M20 | `scripts/check_store_registry.py` | `for path in tracked if not path.is_file()` | `for path in [] if not path.is_file()` | `test_a_tracked_file_that_is_missing_ends_the_run` |
| M21 | `scripts/check_store_traces.py` | `for package, name, text in registry` | `for package, name, text in () and registry` | `test_a_statement_of_a_sql_file_is_read`, `test_a_sql_file_that_only_the_second_read_loses_ends_the_run` |
| M22 | `scripts/check_store_registry.py` | `lost.append(f"{sql_file.as_posix()}: {exc}")` | `pass` | `test_a_sql_file_that_is_lost_ends_the_run` (`not-utf-8`), `test_a_sql_file_that_only_the_second_read_loses_ends_the_run` |
| M23 | `scripts/check_store_registry.py` | `lost.append(f"{sql_file.as_posix()}: it is in no package")` | `pass` | `test_a_sql_file_that_is_lost_ends_the_run` (`no-package`) |
| M24 | `src/probos/cognitive/clinical_audit_store.py` | `"INSERT INTO clinical_audit "` | `"INSERT OR REPLACE INTO clinical_audit "` | `test_the_committed_tree_passes` |
| M25 | `docs/development/store-baseline.yaml` | `reason: 'Filed in #2333: AD-1456 R1, no marker stays.'` | `reason: 'No marker stays.'` | `test_the_losses_on_record_are_these` |
| M26 | `scripts/run_test_gate.py` | `"scripts/check_store_traces.py", "--check"],` | `"scripts/check_store_traces.py"],` | `test_the_gate_runs_the_scan` |
| M27 | `src/probos/ward_room/storage_declarations.py` | `"{}", "update", "probos.ward_room.messages:` | `"{}", "delete", "probos.ward_room.messages:` | `test_the_committed_tree_passes`, `test_the_table_in_a_variable_is_one_of_two_current_states` |
| M28 | `scripts/check_store_traces.py` | `return _PARTS.sub(_plain, sql), _PARTS.sub(_covered, sql)` | `return _HOLE.sub("{}", _PARTS.sub(_plain, sql)), _HOLE.sub("{}", _PARTS.sub(_covered, sql))` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`two-braces`) |
| M29 | `scripts/check_store_traces.py` | `_HOLE.sub("{}", text)` | `text` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`gap-in-quotes`) |
| M30 | `scripts/check_store_traces.py` | `" + _QUOTED + r"` | `(?!)` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`quotes-after-percent`, `brackets-after-percent`) |
| M31 | `scripts/check_store_registry.py` | `and "changes" in row` | `and row.get("changes")` | `test_what_a_row_has_under_changes_is_a_list` |
| M32 | `scripts/check_store_traces.py` | `registry.read_sql_files(src_root, found.unread)` | `registry.read_sql_files(src_root)` | `test_a_sql_file_that_only_the_second_read_loses_ends_the_run` |
| M33 | `scripts/check_store_traces.py` | `+ _FIELD_NAME +` | `+ _FIELD_SPEC +` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`brace-in-index`) |
| M34 | `scripts/check_store_traces.py` | `+ _FIELD_SPEC +` | `+ _FIELD_NAME +` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`bracket-in-spec`, `braces-in-spec`) |
| M35 | `scripts/check_store_traces.py` | `(?:\[(?:" + _TEXT` | `(?:(?!)(?:" + _TEXT` | `test_no_gap_reaches_over_the_end_of_a_quoted_text` (`open-bracket-in-name`) |
| control | `scripts/check_store_traces.py` | `"""Take each change that ``text`` makes."""` | `"""Take every change that ``text`` makes."""` | `none` |

Thirty-five mutants and the control; no two share an Old text (M5 and M6 overlap in one line, and so do M21 and M32; M33 and M34 stand in one line, and so do M30 and M35; each runs alone). In M15 the new pattern matches nothing, so a gap outside quotes is no part any more. M28 brings the second pass back: the text loses the statement and its covered copy does not, so the case ends with an `IndexError` in `_named`. **M24 is the one that shows what the gate buys:** it changes a file that this slice does not touch. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the three scripts, the model, the baseline, the six declaration modules, `src/probos/cognitive/clinical_audit_store.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the registry | `test_ad1456_a_change_of_a_history_needs_an_answer`, `test_ad1455_each_table_has_a_kind`, `test_ad1452_store_trace_reading`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry` |
| G2 the tests that read a declaration or the baseline | `test_ad1192_owned_steps_store`, `test_ad1196_did_key_binding`, `test_ad1197_envelope_wiring`, `test_ad1206_issue_filing_store`, `test_ad1287_profile_qualification_store`, `test_ad1299_s1b_repair_evidence_store`, `test_ad1315_protected_execution_authority`, `test_ad1325_boundaries`, `test_ad1326_procedure_ledger`, `test_ad1328_s2b_seam_and_wiring`, `test_ad1340_s1_restore_reset`, `test_ad1346_admission_shadow_boot`, `test_ad1346_admission_shadow_store`, `test_ad1451_continuity_checks`, `test_bf906_acm_commissioning` |
| G3 the gate's script and its steps | `test_run_test_gate`, `test_ad1391_selected_gate`, `test_ad1391_serial_pass`, `test_ad1391_gate_balance_serial`, `test_ad1391_s3b_r2_collection`, `test_ad1391_s3b_r3_collection_records`, `test_ad1391_s5_standing_orders`, `test_ad1391_map_capture`, `test_ad1391_nightly_status`, `test_ad1391_nightly_gate`, `test_ad1391_nightly_launcher`, `test_ad1391_nightly_bisect`, `test_gate_timing`, `test_bf1006_gate_worker_exit_log`, `test_bf1030_process_timing_marker`, `test_ad1270f_impact_selector`, `test_ad1270f_gen_file_durations`, `test_ad1270f_duration_scheduler`, `test_ad1270e1_config_facade`, `test_ad1299_s1a_repair_candidate`, `test_ad1299_s1b_evidence_completion`, `test_ad1328_s1_command_parse_repair`, `test_standing_orders_layout`, `test_wave_close_precheck`, `test_ad1265_backup_coverage`, `test_ad1195_eventlog_pair_freeze` |
| G4 the tests that read a changed file as text or as a tree | `test_ad1287_slot_qualification`, `test_ad1374_s2b_session_trace`, `test_ad1346_admission_service`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_file_write_census` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** By name and by path, Grep over `tests/` of the tree of the header, listing files: (a) `storage_declarations`, `store-baseline`, `store-trace-report`, `STORE_DECLARATIONS`, `load_default_store_registry`, `check_store_registry`, `check_store_traces`, `storage.declarations`, `storage/declarations`, `StoreDeclaration`: 22 files, all in G1 to G4; (b) `run_test_gate`: 26 test files, 24 of them in G3, one in G1 and one in G5, and two files of the folder with the shared test helpers, which are no tests. The last two of G3, the rest of G4, and G5 are those of AD-1455's groups.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the report is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) Each of the 6 reasons is true of its statement and its callers, and leaves what it says, whatever the settings are; none excuses a removal without a trace, except the two of the activation log, whose store says what a loss costs. (b) Each of the 21 filed statements has its item: R5 of AD-1452, or R1 to R6 of section 9a. (c) Each of the 3 drops comes after the copy, in one transaction or savepoint. (d) No way is left to add a statement that changes a history, in a form that the scan reads (the last section of the report lists those that it does not), with each check still passing: not in a place that has an answer, not in another module, not under a name of two stores. (e) `_complaints` is empty exactly when each count of `findings` is 0. (f) The repair of R6 loses no row of the committed tree's changes, and a gap that begins inside a quoted text ends there. A field that Python accepts, outside quotes, on one line and with braces at most two deep after its `:`, is one gap from its `{` to its `}`. Nothing is claimed for the four placeholders that the report names (section 2.5), or for a brace outside quotes that is no field, which SQL does not have. (g) The registry step has the same result for each tree with well-formed declarations, and for source that is only in `unread`. (h) D-1 is what the generator renders. (i) The new step writes nothing and is before `compile`. (j) No other test compares a whole declaration, baseline, report or list of steps that this slice changes. (k) In `src/` only the model and `declared_changes` change, and no code of `src/` reads either. (l) The switch has no other reader than the script and the tests.

## 8. Pull request paragraph

> **A change of a history without an answer fails the build.** Issue #2327 asks that nothing on the ship changes without a trace, by construction. The tables had their kinds, and a scan listed what did not fit; it failed nothing.
>
> Now a statement that removes or rewrites rows of a history needs an answer of the store that has the table: the place, the number of statements and a reason, in the store's declaration or in its row of `store-baseline.yaml`. The same goes for a table that no code creates and for one whose name is in a variable. An answer that fits no statement fails too, so that it goes with its statement.
>
> **An answer excuses no loss.** Of the 27 removals from histories 6 have a reason, because the code leaves a marker whatever the settings are, or the store says that the loss costs nothing. Of the other 21, 19 leave no trace in the ship's data and 2 leave one only while a setting is on. Their answers say so and name the item on #2333, and the report counts them apart.
>
> **What this means for your pull request.** The gate runs the scan before pytest, and CI runs it in the suite. A new table needs a kind. A new `UPDATE` or `DELETE` on a history needs an answer, or a trace instead. A change of a current state needs neither. If you change SQL or a declaration, run `python scripts/check_store_traces.py --write`. The failed run prints what is missing and where it goes. **If your branch was tested before this merge, merge main and run the scan with `--check` first.**
>
> Three limits of the scan are repaired: a placeholder with a comment sign in it, a declaration that is no literal or a tracked file that is missing, and the statements of a `.sql` file. A statement between two quoted braces is no longer missed. A placeholder with a line break in it still is, and so are three rarer forms, such as `%(name)s` with an unpaired `[` in the name; the report lists what the scan is known not to see. Five older tests change: two for the switch, one for the new field, one for the list of steps, and one in its docstring only. The new step takes [read from R6] seconds.
>
> Nothing changes while the ship runs.
>
> AD-1456, the last slice of #2327.

The orchestrator adds GitHub's own keyword line, so that the merge ends #2327.

## 9. The ending comment for the owning issue (after the merge; fill the brackets from the runs)

> **Merged by pull request [number], merge commit [commit] (AD-1456). This issue is done.** Four slices: AD-1448, AD-1452, AD-1455 and this one.
>
> **Against "Done when":**
>
> 1. **Every table in production code has a kind.** [read from R2] tables without one of [read from the report]. AD-1455: `test_every_table_has_a_kind`.
> 2. **The check ran in shadow, and its first report was posted.** The comment of slice 1 above.
> 3. **Each finding is filed or declared, and the check gates the build.** All five counts are 0 (`test_the_committed_tree_passes`). The gate runs the scan as a step before pytest (`test_the_gate_runs_the_scan`), and CI in the suite.
> 4. **A new table without an entry fails.** `test_an_unanswered_finding_fails_the_build`, case `new-table`.
> 5. **An undeclared `UPDATE` or `DELETE` fails.** The same test, cases `update` and `delete`; one more in a place that has an answer fails in `test_an_answer_that_fits_no_change_fails_too`, case `one-more`.
>
> **What the answers say.** 27 statements remove rows of a history. 6 have a reason. **The other 21 are on #2333.** 19 leave no trace in the ship's data: the retention of the journal (12), the deletion of an artifact (1), of a work item with its bookings (2), of a chat thread and of a project with its threads (2), and two functions that empty the event log and the journal (2). 2 leave one only while a setting is on: the lookups of an erased episode, and the earlier texts of a post that goes with its thread. The gate lets them stand because they are on record, not because they are right. Each says "Filed" in the report until it is repaired.
>
> **What the scan cannot see** is the last section of `docs/development/store-trace-report.md`: a statement whose verb is in a variable, one that is put together in steps, one with a placeholder of four rare forms (a line break in it, or an unpaired quote or bracket, among them), rows that a whole file takes with it, and stores that are no SQLite table.
>
> **Not done here, from the design notes of this issue:** the commit helper (note 3) and a marker for each removal (note 4). The first has no user yet; the second is the seven items on #2333 (R5 of AD-1452, R1 to R6 of AD-1456). Triggers that refuse a change while the ship runs exist for ten tables, as before.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Before the merge, not after:** nine answers name R1 to R6 of this block. R5 of AD-1452 has to stand there too.

**Why these are recorded and not repaired here.** R1 to R6 each need a marker: where it stands, what it may say after an erase, how long it is kept. R7 is about a test and R8 about the scan; only an injected fault reaches either. None is a regression, and none is a security defect. **In the same edit** the orchestrator ticks R6, R7 and R8 of AD-1452 and R1 and R2 of AD-1448 with this merge commit, and adds to R1 of AD-1448: "what stays is in the last section of the trace report".

```markdown
## From AD-1456 (#2327, a change of a history without an answer fails the build)

When one of R1 to R6 is repaired, its `Filed in #2333` in the declaration or the baseline becomes the reason, and it leaves the list in `test_the_losses_on_record_are_these`. A trace is here a row or a file in the ship's data; a line in the log and an event are none.

- [ ] **R1, P3, ordinary reach, by reading only: deleting an artifact leaves no trace.** `ArtifactStore.delete` in `src/probos/artifacts/__init__.py` (search `DELETE FROM artifacts`) removes the row, and nothing else is written. Reach: the DELETE route of `src/probos/routers/artifacts.py`. A later version can name the one that it supersedes, and that id then points at nothing. Smallest repair: one row in the same transaction, with the id, the time and who asked, and no title or content. Case: delete one; assert the marker, and none for an id that is not there.
- [ ] **R2, P3, ordinary reach, by reading only: deleting a work item takes the times and journals of its bookings along.** `delete_work_item` in `src/probos/workforce.py` (search `DELETE FROM booking_timestamps` and `DELETE FROM booking_journals`) removes both histories with the item. The route sends `work_item_deleted` to the open screens, which is no record. Reach: the DELETE route of `src/probos/routers/workforce.py`. #2327 and `docs/development/ship-ledger.md` name this one. Smallest repair: keep both histories and delete the item only, or write one row in the same transaction with the item's id, the time and the number of bookings. Case: an item with two bookings; assert what stays.
- [ ] **R3, P3, ordinary reach, by reading only: a chat thread that the Captain deletes leaves no tombstone, and neither does a project with its threads.** `delete_thread` and `delete_project` with `cascade` in `src/probos/threads/__init__.py` (search `DELETE FROM chat_thread_messages`). The retention path beside them writes a tombstone first (`purge_thread`), and its docstring calls the other one "a deliberate Captain removal, no trace". A participant who remembers the room is not told that it is gone. Reach: the DELETE routes of `src/probos/routers/threads.py` and `projects.py`. Smallest repair: both write the same tombstone. Its title and participants are content that an erase may have to leave out, so decide that first (AD-754). Case: delete a thread, and a project with two; assert three tombstones.
- [ ] **R4, P3, injected only today, by reading only: the two functions that empty a store leave no marker.** `EventLog.wipe` in `src/probos/substrate/event_log.py` removes the events and the truncation anchor, and `CognitiveJournal.wipe` in `src/probos/cognitive/journal.py` the journal. Reach: no code of `src/` calls either; tests do. The docstring of the second says that the reset uses it, and the reset deletes the file. Smallest repair: remove both functions with their tests, or write a marker row. Case: a search of `src/` finds no such function; or wipe, and assert the marker.
- [ ] **R5, P3, ordinary reach with a setting off or after a failed write, by reading only: the record of who looked up an archived episode can go without a trace.** `EpisodeArchive.erase` in `src/probos/cognitive/episode_archive.py` (search `DELETE FROM archive_access`) deletes those rows and writes nothing. Its caller `_erase_ids` in `src/probos/cognitive/episodic.py` writes to the eviction audit first, but only if there is one (`eviction_audit_enabled` in `src/probos/config.py`, on by default) and goes on if that write fails (search `Eviction audit failed`). An id that is in neither store gets no audit row at all. Reach: the Captain's erase (AD-754). Smallest repair: one row in the transaction of `erase`, with the time and the number of rows; decide first whether the episode's id may stay, as it does in the audit. Case: erase an episode that was looked up, with the audit off; assert the marker and no content.
- [ ] **R6, P3, ordinary reach with a setting off, by reading only: a retention pass of the Ward Room can take posts and their earlier texts without a trace.** The trigger `posts_delete_takes_earlier_bodies` in `src/probos/ward_room/models.py` deletes the earlier texts with the post. `_prune_batch` in `src/probos/ward_room/threads.py` writes the archive file first, unless `archive_enabled` (`src/probos/config_models/crew.py`, on by default) is off: then `_archive_file` gives None and the delete follows. What else says something of such a pass is not certain. The event `WARD_ROOM_PRUNED` has the ids of the threads and the number of posts, but it is not written to `events.db` (it is in `GRANDFATHERED` of `src/probos/event_persistence.py`). With NATS connected and JetStream on, it goes to the stream `WARDROOM`, which is set to one hour and 10,000 messages and is made anew at each such start (`src/probos/startup/nats.py`); a publish can fail, and without NATS no stream gets it. The background loop logs the counts of a pass if threads went (`_log_prune`); a pass over the API returns them and does not log them. The table `prune_state` has the time of the last pass and not what went. An erase is no part of this: its row in `mod_actions` stays. Smallest repair: one row for each thread that a pass deletes, with its id, the time and the number of posts and earlier texts, in the same commit, whether or not a file is written. Case: a pass with `archive_enabled` off over a thread with an edited post; assert the row.
- [ ] **R7, P3, injected only today, by reading only: the list of the losses does not tell two modules or two verbs apart.** `test_the_losses_on_record_are_these` in `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py` keys each filed answer by `(change.table, change.where)`. A filed answer for a statement in another module, with a table and a function name that are in the list and the same reason, leaves the test green. Reach: no two filed answers share the pair today. The scan itself compares the whole `Change`, so such a statement still needs its own answer. Smallest repair: key by `change` itself, and write the module and the verb in the list. Case: two filed answers that differ in the module only; assert two entries.
- [ ] **R8, P3, injected only today, older than AD-1456: a placeholder that holds one unpaired quote or bracket can hide the statements after it from the trace scan.** `_PERCENT`, `_QUOTED` and `_PARTS` in `scripts/check_store_traces.py` read Python's placeholders and SQL in one pass, and the scan does not know which of the two a string is. Three forms. (a) Found by a differential probe: `SELECT %(a[)s; DELETE FROM entries WHERE k = [a b]` gives no change, because the name takes `[` up to the later `]`. (b) By reading: the same with one quote, `%(it's)s` and a later quote. (c) By reading: a field inside a quoted text that holds the same quote once, as `'{m[']}'` with a later quote. A name with a pair, as `%(a[0])s`, is read. Reach: no line of `src/` has one (searches in section 14 of the contract). Smallest repair, for all three: a mark of the language where the scan sees `.format` or `%`. Case: each form with a statement after it; assert the change.
```

## 10. Acceptance criteria

**The issue's "Done when" lines:**

- [ ] **Every table in production code appears with a kind, with a test.** AD-1455.
- [ ] **The check runs in shadow and its first report is posted.** AD-1448.
- [ ] **Each finding is filed or declared, and then the check gates the build.** T-1: `test_the_committed_tree_passes`, `test_the_gate_runs_the_scan`; the block of section 9a stands on #2333.
- [ ] **A new table without an entry fails the build.** T-1: `test_an_unanswered_finding_fails_the_build` (`new-table`).
- [ ] **An undeclared `UPDATE` or `DELETE` fails the build.** The same test (`update`, `delete`), and `test_an_answer_that_fits_no_change_fails_too` (`one-more`).

**This slice:**

- [ ] The five counts of R2 are 0, and again in R9 on the tree that the gate gets.
- [ ] R6 to R8 of AD-1452 are repaired for the forms of the eight tests of that part of T-1. What stays of R6 is in section 2.5 and in the report.
- [ ] The model and both scripts refuse the same malformed answers (T-1: `test_each_reader_refuses_a_malformed_answer`), the registry step the malformed records, and the scan and the registry step a `changes` that is no list (`test_what_a_row_has_under_changes_is_a_list`).
- [ ] The losses are the 15 places of `test_the_losses_on_record_are_these`, and no other removal without a trace, or with one that a setting can take away, has a reason, except the two of the activation log (read for section 13, and again by the reviewer).
- [ ] `--update-baseline` changes nothing after D-1 (R7).
- [ ] The report's diff is the one that section 3 names: no row of the changes comes or goes.
- [ ] The runs R1 to R9 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eighteen paths: this contract, three under `scripts/`, seven under `src/`, five under `tests/`, two under `docs/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request. Its own preflight shows the new step.
- [ ] After the merge the other lane has the note of section 2.4, #2327 has the comment of section 9 and is ended, and #2333 has its ticks.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 66 SEARCH/REPLACE blocks: 64 edit blocks, which is what the script's verdict shows, and 2 trackers (Q-GK1 and Q-GK2, whose SEARCH heading has words after it). The edit blocks: 39 in `scripts/` (S-2 eighteen, S-3 twenty, S-4 one), 16 in `src/` (S-1 eight, S-5 three, S-6 to S-10 one each), 3 in `docs/` (D-1), 6 in `tests/` (T-2 two, T-3 one, T-4 two, T-5 one). One new file beside this contract (T-1), which the verdict does not count as an edit block. The labels in order: S-1, S-2, S-3, S-4, S-5, S-6, S-7, S-8, S-9, S-10, D-1, T-1, T-2, T-3, T-4, T-5.

- **Paths:** eighteen in C1, four in C2, twenty-two in all. C1 is this contract; `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/run_test_gate.py`; seven under `src/probos/`: `storage/declarations.py`, `storage_declarations.py` and the file of that name in `cognitive/`, `execution/`, `substrate/`, `threads/` and `ward_room/`; `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py`, `tests/test_ad1448_store_trace_report.py`, `tests/test_ad1256_store_registry.py`, `tests/test_run_test_gate.py`, `tests/test_ad1452_store_trace_reading.py`; `docs/development/store-baseline.yaml` and `docs/development/store-trace-report.md`.
- **Generated:** in C1 the baseline by `PY scripts/check_store_registry.py --update-baseline` (**no change** after D-1, by reading S-2.16 to S-2.18), and the report by `PY scripts/check_store_traces.py --write` after the new file is staged (**it changes**, section 3). In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders 2 in the tracker blocks (`YYYY-MM-DD`, as in the contracts before).
- **Answers:** 25: 21 for the 27 statements of histories (6 reasons for 6 statements, 15 filed for 21), 3 drops, 1 table in a variable. 23 stand in declarations and 2 in the baseline.
- **Tests:** T-1 25 functions, 68 cases (58 red, 10 green on the base); four existing files change, five tests in them (one in its docstring only), no case more or less; slow 0.
- **Mutants:** 35 (M1 to M35; each anchor is one line or a part of one, and no two share an Old text), control 1. M24 is in a file that C1 does not change. No cell of the table holds an escaped sign; the backslash in the Old text of M35 is part of the code.
- **Focused groups:** 6 (G1 to G6), with 5, 15, 26, 6, 8 and 1 files.
- **Items for #2333:** 8 new (R1 to R8), and 5 ticks (R6, R7 and R8 of AD-1452, R1 and R2 of AD-1448).

**Batching:** after AD-1451, AD-1452 and AD-1455, in the same gate or a later one. An item that adds a table, or changes SQL or a declaration, goes before this one in the batch, and both generators run again after the last.

## 11. What this does not change

Any store, table, trigger, query, retention or setting; each kind and basis that exists; the modules and tables on the baseline and its review block; the registry's output for a tree that passes; the other steps of the gate and their order; what the 21 filed removals do; the erase (AD-754); criticality, retention, backup and restore as records that nothing reads; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `28e4e9056926dbd980e5aa3c33e64abae44297cc`, tree `15629e83aed03e17eabc7846d050f518cbc55453`)

Read in the work tree of AD-1455's candidate r1 (`G:\tmp\bld-ad1455a`). `git rev-parse` gave its tree, and those of what stands under it: `9face592abba4494143e0fe1adebd77ea6799612` (main) `401e887464a69797a458a9bc7e96dd2084570f6f`; `84ef15d2a405bd1fc7daf9ded492c980b60b02bc` (AD-1452) `76207e7d2a1f1d50f19d3264893e7b6b7a7b0df4`; `a6f33bd4a43b05528149567571b41049cbc006bc` (AD-1451) `f319deb86a23443cbca8773c640304d8afa79f35`. The final heads of AD-1451 and AD-1455 were not known. **The builder checks each anchor again on the final base.**

**After review round 1** the eight places that had a reason were read again in the built candidate (`G:\tmp\bld-ad1456c`, commit `19f198d2ddc8c7f76379958dd60f0a432785b38a`, on `d12e6191fbcac536f1c94d267de7e20fb6d6b559`), each with one question: can a setting, a missing file or a failed write take the trace away? For two it can, and they are filed. S-3.10 and T-5.1 were compared with the text of `d12e6191fbcac536f1c94d267de7e20fb6d6b559`.

**After review round 2** the filed items were read again in the next candidate (`G:\tmp\bld-ad1456d`, commit `05bfbd8008d91eb382b7d05dadb26ad9bbc8532a`), each with the question what a log, an event or an optional sink keeps. R1, R3 and R4: nothing is written or sent. R2: an event to the open screens only. R5: the eviction audit, as it says. R5 of AD-1452: a log line with a count (`cognitive/journal.py`: `CognitiveJournal pruned`). R6: the event, corrected (`startup/communication.py`: `wardroom.events.`; `startup/nats.py`: `"WARDROOM"`, `max_age=3600`; `ward_room/threads.py`: `Ward Room pruned`).

**After review round 3** what a log and the bus keep was read again in that round's candidate (`G:\tmp\bld-ad1456e`, commit `a0ec1b3a800ac43ddc38e347c3dd176ea57482b4`). `cognitive/journal.py`: the log line stands under `if deleted > 0:`. `ward_room/threads.py`: `_log_prune` logs the counts under `elif result["threads_pruned"] > 0:`, and only `_prune_loop` calls it; the route in `routers/wardroom_admin.py` calls `run_prune` and returns the counts (section 14). `startup/nats.py`: `"WARDROOM"`, `max_msgs=10000`, `max_age=3600`, by `recreate_stream`, which deletes the old stream first. `mesh/nats_bus.py`: `js_publish` can end with `return "dropped"`. That the server keeps a stream while the ship is not connected is from what I know of JetStream, not from this code.

**The time of a long line, and what S-3.3 reads now** (the orchestrator's runs before this text was written, with these three patterns in the candidate of round 3; one host, no bound). The line is a quoted text of n times `%([`, one `]` and n times `[`. At 3,210 characters that candidate took 2.8 seconds and this pattern 45 to 55 milliseconds; for twice the length that candidate took 5.6 to 8.6 times as long, and this pattern 3.1 to 4.5 times, up to 0.8 seconds at 12,810 characters. Both read the same changes in the 106,415 texts of `src/probos` and misread the same generated ones: 171 of 35,704 with `%(name)s`, and none of 38,157 to 40,000 in each of three other families.

**Where a field ends** was written from what I know of the parser of CPython 3.12 (`MarkupIterator_next` and `parse_field` in `Objects/stringlib/unicode_format.h`), which was not open to me here. The orchestrator's probe asks Python itself, by `str.format` on each template. By that probe the candidate of round 2 misread 506 of 29,980 templates, each with a brace in an index, and read the same changes in `src/` as AD-1455's candidate r3.

**The 21 places, each statement read with its callers** (paths under `src/probos/`; file: search string):

| Table and place | Read | What came of it |
|---|---|---|
| `archive`, `erase_entry` | `knowledge/archive_store.py`: `_ERASURE_MARKER_SQL`, then the delete, one commit; called by `__main__.py`: `archive.erase_entry(` | marker first; no marker row, no delete (`if cursor.rowcount != 1:`), and no setting: a reason |
| `archive_access`, `erase` | `cognitive/episode_archive.py`: `DELETE FROM archive_access`; one caller, `cognitive/episodic.py`: `await archive.erase(requested)`, after `disposition=DISPOSITION_ERASED` | the audit is behind `if self._eviction_audit:`, which `__main__.py` sets only with `eviction_audit_enabled`, and its failure is logged and passed over; `erase` itself writes nothing: filed, R5 |
| `episode_access_log`, by age | `cognitive/activation_tracker.py`: `DELETE FROM episode_access_log WHERE access_time`; called in `cognitive/dreaming.py` | no marker. Its declaration, whatever the settings are: `destroys nothing`. A reason by the second half of the rule |
| `episode_access_log`, by episode | the same file; called in `cognitive/episodic.py` by `_cleanup_sidecars` and `_erase_store_file`; the first is also called for a restore (`no stale row is carried into the restored episode`) | the reason names the restore too |
| `chat_thread_messages`, `purge_thread` | `threads/__init__.py`: `Tombstone first`; called by `purge_threads_older_than`, from `threads/transcript_reaper.py` | tombstone first, in one `BEGIN IMMEDIATE`, behind no setting: a reason |
| `chat_thread_messages`, `delete_thread`, `delete_project` | the same file: `a deliberate Captain removal, no trace`, `if cascade:`; the routes | nothing stays: filed |
| `events`, `_delete_head` | `substrate/event_log.py`: `INSERT OR REPLACE INTO events_truncation_anchor`, then the delete, in the transaction of `prune` | anchor first, behind no setting, and the last pass only: a reason |
| `events` and `journal`, `wipe` | the same file: `DELETE FROM events_truncation_anchor`; `cognitive/journal.py`: `async def wipe` | nothing stays: filed |
| the six tables of `prune` | `cognitive/journal.py`: two deletes each, by age and by number; the seventh, `crew_attention_shadow`, is a working record | nothing stays: R5 of AD-1452 |
| `post_earlier_bodies`, two triggers | `ward_room/models.py`: both bodies; posts go by a delete of their thread only, in `ward_room/threads.py` (`_write_archive_sync` before it, if `archive_enabled`) and in the trigger of the erase | `mod_actions_erase_takes_the_text` runs on the insert of its own marker, so the two stand or fall together: a reason. `posts_delete_takes_earlier_bodies`: with `archive_enabled` off `_archive_file` gives None and `_prune_batch` still deletes: filed, R6 |
| `artifacts`, `delete` | `artifacts/__init__.py`: one statement; `routers/artifacts.py`: `store.delete(artifact_id)` | nothing stays: filed |
| `booking_timestamps`, `booking_journals` | `workforce.py`: `async def delete_work_item`; `routers/workforce.py`: `work_item_deleted` | an event to screens only: filed |

| Claim | Evidence (file: search string) |
|---|---|
| 189 tables in 78 modules, 189 with a kind; 27, 3 and 1 changes; 0 that do not match | `docs/development/store-trace-report.md`: `## Counts`; the 21 rows under `## Changes of a history`, added up: 12 for `prune`, 15 others |
| Each drop comes after the copy, in one unit | `execution/authority.py`: `BEGIN IMMEDIATE`, `INSERT INTO authority_meta `, `DROP TABLE authority_meta_v1`; `economic_calibration.py`: `SAVEPOINT completion_calibration_migrate`, the two `DROP TABLE` |
| The table in a variable | `ward_room/messages.py`: `table = "threads" if target_type == "thread" else "posts"` |
| The gate runs the registry and not the scan; CI runs the suite and neither script | `scripts/run_test_gate.py`: `"store-registry"`; `.github/workflows/ci.yml`: `pytest tests/` |
| The preflight runs scripts with `-P`, and the scan is made for that | `scripts/check_store_traces.py`: `the gate runs scripts with` |
| R6 to R8 | the same: `_COMMENT, re.DOTALL`; `scripts/check_store_registry.py`: `return None` in `_literal`, `if path.is_file()`, `except (UnicodeDecodeError, OSError):` in `detect_sql_file_stores` |
| `unread` can be extended and not assigned | `scripts/check_store_registry.py`: `@dataclass(frozen=True)` above `class SymbolIndex:`; its neighbour uses `index.unread.append(`. `Scan` in `scripts/check_store_traces.py` is `@dataclass` and not frozen, so its `+=` are allowed |
| The new names of S-3.3 are free | Grep, `scripts/check_store_traces.py`: `_INNER`, `_FIELD_NAME`, `_FIELD_SPEC`, and `_TEXT` in the file of `d12e6191fbcac536f1c94d267de7e20fb6d6b559`: none. `_INDEX` is taken there, by `INDEXED BY` |
| A possessive repeat (`*+` in S-3.3) is allowed | `pyproject.toml`: `requires-python = ">=3.12"`; `_ONE` in `scripts/check_store_traces.py` has one already |
| A tuple with a number is a literal for the reader | `scripts/check_store_registry.py`: `ast.literal_eval(node)` |
| The renderer writes what it is given, in order | the same: `sort_keys=False` and `width=10**9` in `yaml.safe_dump` |
| No field of a committed declaration is a name or a call | Grep over the nine `storage_declarations.py`: eight spaces, a name and `=` with neither a quote, a bracket nor `Store` after it: none; f-strings and `.join`: none |
| No statement of `src/` has a comment sign inside a gap | Grep, `src/probos`: a `{` or `%(` with `--` or `/*` before its end: two hits, one text of a screen and one of a script for the browser |

## 14. Absence Verified (2027-01-01)

```
CLAIM: no code of src/ calls EventLog.wipe or CognitiveJournal.wipe
RUN:   Grep, src scripts tests, pattern: \.wipe\b|def wipe
FOUND: the two definitions; six test files
HOLDS: yes

CLAIM: nothing in the ship reads declared_changes or the model's checks
RUN:   Grep, src scripts docs config .github ui/src, pattern: storage_declarations|check_store_registry|check_store_traces|
       StoreDeclaration
FOUND: the nine declaration modules, storage/declarations.py, storage/registry.py, a comment in
       profile_qualification_store.py, the three scripts, and documents
HOLDS: yes; AD-1256 has a test that nothing under src/ imports the registry

CLAIM: three whole comparisons of a real declaration, and no other test that the new field turns red but AD-1256's
RUN:   Grep, tests, pattern: declaration\w*\.to_dict\(\)|\.to_dict\(\) ==; and the loop over expected.items() in AD-1256
FOUND: AD-1196, AD-1197, AD-1206; two in AD-1256 over a declaration of its own; the loop, which T-3 changes; the other
       hits are threads, work items, profiles and reports
HOLDS: yes, by reading; G1 and G2 run all of these files

CLAIM: one test holds the exact list of the gate's steps
RUN:   Grep, tests docs scripts .github, pattern: store-registry|_preflight_specs|config-profiles|seam-contracts
FOUND: test_run_test_gate.py (the list); order tests in AD-1256 and AD-1270e1; the others replace the steps
HOLDS: yes

CLAIM: no caller of the two readers and of detect_sql_file_stores breaks on a new argument with a default
RUN:   Grep, scripts tests, pattern: read_declaration_modules\(|read_declarations\(|detect_sql_file_stores
FOUND: the two scripts, and AD-1256 with one argument
HOLDS: yes

CLAIM: no other line of the two checks assigns to a field of a frozen dataclass, or to a tuple or a frozenset
RUN:   Grep over the two scripts as first built (on AD-1455's candidate r3), patterns: frozen=True; an assignment or an
       augmented assignment whose target has a dot or a bracket, or del
FOUND: two frozen classes, SymbolIndex and Change; 27 lines: 22 whose target is an item of a list, a dict or a Counter,
       and 5 whose target is a field: four of Scan, which is not frozen, and the one of S-2.4
HOLDS: yes, with S-2.4 as it stands now

CLAIM: src/ holds no .sql file
RUN:   git ls-tree -r --name-only refs/tmp/ad1455-review-r1 -- src, count of names that end in .sql
FOUND: 0
HOLDS: yes; a test of AD-1452 holds it

CLAIM: no statement of src/ deletes a row of a marker that a reason names, except EventLog.wipe, which is filed
RUN:   Grep, src/probos, pattern: DELETE FROM (posts|threads|archive_erasures|mod_actions|chat_thread_tombstones); and
       events_truncation_anchor in event_log.py
FOUND: deletes of posts and threads in ward_room (models.py, threads.py); of the three markers none; the anchor in wipe
HOLDS: yes, for statements that are written out

CLAIM: no test names a piece of the scan that S-3.3 and S-3.10 change
RUN:   Grep, tests, files test_ad14*.py, pattern: _HOLE|_readings|_plain\b|_covered|_PARTS|_PERCENT|_FIELD\b
FOUND: helpers of their own with such names in AD-1426, AD-1428, AD-1440 and AD-1445; none of the scan
HOLDS: yes, for those files

CLAIM: no one line of src/ has a quoted brace before the words of a change and a brace after them
RUN:   Grep, src/probos, pattern: a quote, a brace, a quote, then DELETE FROM, UPDATE, DROP TABLE, REPLACE INTO or INSERT,
       then a brace
FOUND: none
HOLDS: for one line of source; a text that is joined from several lines is for the run to show (R2, and the report)

CLAIM: no line of src/ has a placeholder of R8
RUN:   Grep, src/probos, *.py: %( and a name with a quote, a backtick or a [ in it, then ) and the letter of a form; a word
       of SQL, then on the same line a field whose index has a quote in it
FOUND: none; one line of an f-string in cognitive/code_reviewer.py, whose gaps are {} before the scan reads them
HOLDS: for one line of source, as above. That the scan reads the same changes as before this slice does not show it: the
       base misreads these forms too

CLAIM: a retention pass of the Ward Room over the API logs none of its counts
RUN:   Grep, src/probos, pattern: run_prune|_log_prune; and ward_room/threads.py and ward_room/service.py, pattern: logger\.
FOUND: run_prune is called by the route through service.py, and by _prune_loop; _log_prune by _prune_loop only. In threads.py
       no logger call stands between prune_old_threads and _prune_loop; the three of service.py are about the database and a
       refused reply
HOLDS: yes, for these files; what gets the event later was not searched

CLAIM: the six losses are not on #2333 yet
RUN:   gh issue view 2333, body; patterns: delete_thread|delete_work_item|booking_timestamps|\.wipe|ArtifactStore (first draft);
       archive_access|posts_delete_takes|eviction_audit_enabled|archive_enabled|ArtifactStore|booking_timestamps|AD-1452
       (after review round 1)
FOUND: none, both times
HOLDS: yes, in the body as it was read; AD-1452's section, with R5, was not there yet either

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py; git log --all --grep=AD-1456
FOUND: CEILING AD-1455, NEXT AD-1456; no commit
HOLDS: yes
```

**Not verified:** I ran nothing. That PyYAML renders D-1 byte for byte as it stands here was a reading (a text with `: ` or ` #` gets single quotes, one without stays plain); in the orchestrator's run on AD-1455's candidate r2 the generator changed nothing, and R7 and AD-1256's test decide on the final tree. That "Tables with a kind" stays as it is was compared by the number of its rows without a change or with deletions only (92 before and after), not row by row. The time of the new step is not measured. That a browser of the other lane's open pull requests would find none that adds a change of a history was not looked at; section 2.4 covers it.

**Existing names that hold one of the letter groups this contract avoids:** `CaptureFixture` (pytest's type, in T-1) and `test_wave_close_precheck` (a test file, in G3), and no other.

## 15. Prior Art and Blind Spots

**Inside.** AD-1256 (the registry and its baseline), AD-1448, AD-1452 and AD-1455 (the kinds and the scan), BF-942 (the anchor that a prune leaves), AD-986d (the tombstone), AD-1341 (the marker of an erase without content), and `docs/development/ship-ledger.md` (which names the bookings). The three markers are the patterns for R1 to R6.

**Outside.** No web search was made: this is a check over this repository's own source.

**Blind spots, and what was decided:**

- **An answer can become a stamp.** A developer can write any reason, and no test reads it. It stands in a declaration or the baseline, so a diff shows it; the reviewer reads the reason.
- **"Filed" can become a way out.** A filed answer with a table or a function that is not in the list fails `test_the_losses_on_record_are_these` until somebody adds it, so it is seen in the diff of a test. One that differs in the module or the verb only is not (R7 of section 9a).
- **One pass reads two languages.** The scan looks for Python's placeholders and for SQL's quotes and comments together, in a text that does not say which it is. The base note, review round 2 and the orchestrator's probe each found an edge there. The pattern for a field now has both rules of Python's parser; what the missing mark of the language leaves is R8. None of these forms is in `src/`. If one more wrong reading is found in this pattern, the answer is another scope or another design, not a further repair of the pattern (the brake after review round 3).
- **A current state can lose what a history would keep.** Calling a table a current state needs no answer for its deletions. AD-1455's comment says that the kind approves nothing; considered, deferred to the items R1 to R4 of AD-1452.
- **A moved function needs its answer moved.** The failed run names the old answer and the new place, one line each.
- **Two pull requests can each pass and fail together.** One adds a history and the other deletes from it. The next gate finds it; the nightly does too.
