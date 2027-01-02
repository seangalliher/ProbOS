# AD-1455: every table has a kind, and the baseline of undeclared stores holds theirs

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, after review rounds 1 and 2
**Status:** drafted and revised by reading. I ran no test and no script of the scan: expected results, red cases and report counts come from reading, and what a run gave on a candidate is named as such. Section 4 is the orchestrator's to run. **Candidate r1** (`refs/tmp/ad1455-review-r1`, commit `28e4e9056926dbd980e5aa3c33e64abae44297cc`) was built from the first draft on its parent `a6f33bd4a43b05528149567571b41049cbc006bc`: AD-1451 stacked on AD-1452. AD-1451 was still in review then. **Candidate r2** (`refs/tmp/ad1455-review-r2`, commit `a0a5cb10d23c403396c6b071a5d98866681e85e7`) was built from the draft after round 1, on the same parent. **Build order: AD-1451, AD-1452, then this.** **Owning issue:** #2327. **This change does not end it:** it is slice 3 of four (section 2.1).
**Dependencies:** AD-1448 and AD-1450 (in the base of the reading), AD-1451 and AD-1452 (candidates when this was read; both must be under it). **Read at:** commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`, tree `401e887464a69797a458a9bc7e96dd2084570f6f`, and the two candidates (section 13). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid and names a line of candidate r2 of AD-1452.
**Number:** AD-1455, given by the orchestrator (AD-1454 is the highest in use; section 14). Slice 4 needs a number of its own, and none is taken here.
**Kind:** one slice. Two changed scripts, eight changed declaration modules, one comment in the module that defines the kinds, one changed baseline, three changed and one new test file, one generated document. No setting, dependency, table, query or trigger. **Size:** 46 edit blocks (one of them a whole file), 2 tracker blocks, 1 new file (14 test functions, 35 cases).

Design: holds: each table is named once, in the declaration of its store or in the baseline that the registry already keeps; the scan stays in shadow, and nothing that the ship does changes.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

With AD-1451 and AD-1452 in the base, 133 of 189 tables have no kind (AD-1452's report says 132 of 188; AD-1451 adds `crew_model_checks`). 57 of the 133 are in 23 stores that have a declaration, and 76 are in the 44 modules on the baseline of the registry, which have none.

The first "Done when" line of #2327 asks for a kind for each table. It does not ask for an owner, a retention and a backup disposition for 44 modules; that is the registry's own work, done as stores are touched (#1302).

## 2. Decisions

### 2.1 The slices of what is left of #2327

| Slice | Scope | "Done when" lines it meets | Shown by |
|---|---|---|---|
| **3, this one (AD-1455)** | A kind for each of the 133 tables; the baseline of the registry holds the kinds of the stores without a declaration | **the first, whole** | T-1: `test_every_table_has_a_kind` |
| 4 | `declared_changes` (table, verb, place, reason), and where a store on the baseline puts its own; an answer for each change of a history and for the three drops of a table that no code creates; the one table in a variable; the variable case becomes a finding class; the record rules mirrored in `declaration_schema_errors`; **before the switch, R6 to R8 of AD-1452's section 9a**; `SHADOW = False`; a test that `main([])` over the committed tree returns 0 | **the third, the fourth and the fifth. It ends the issue** | planted trees with a new table and with an undeclared `UPDATE` and `DELETE`, each exit 1, and the test over the committed tree |

The second line (the shadow report posted on the issue) is met by AD-1448. **One gate can hold both slices** if the review of slice 4 is done in time; if not, slice 3 is gated alone. They touch the same two scripts, so slice 4 is built on this one.

**Slice 4 stops if** R6 to R8 are not repaired, a count is above zero with the switch off, or a declared change would excuse a real loss of history: that loss is filed instead, which the third line allows.

### 2.2 Two changes of shape against AD-1448 and AD-1452

**The kinds of stores without a declaration go in `store-baseline.yaml`.** AD-1448 rejected that, because the baseline is a list that has to shrink. It still does: a row goes when its store is declared, kinds and all, and the registry refuses a row that stays. The file is part of the AD-1256 registry, so it is no second manifest.

**A basis is one of a few set texts.** Review round 1 of AD-1452 found two bases that said more than the code does. Prose for 133 tables would be 133 chances of the same. The texts:

| Kind | Text | What holds it |
|---|---|---|
| history | `Rows are added. No SQL statement changes or removes one.` | AD-1452's `test_a_history_says_whether_a_statement_changes_it`, in both directions; T-1 for "added" |
| history | `Rows are added and removed. No SQL statement rewrites one.` | T-1: `test_a_set_text_says_what_the_statements_do` |
| current-state | `No history is named.` | nothing to hold: it says that none is named, and can only understate |
| current-state | `From <table>.` | T-1: the table is a history of the same module. That it holds rows about these changes was read (section 13) |
| working-record | one short reason | read from the statement that removes the rows; 8 tables, 2 reasons |

"No SQL statement" means, as in AD-1452, none in `src/` in a form that the scan reads. This slice's histories do not say what one row is. The 56 bases that exist stay as they are.

My plan named one text for a history. There are two, because seven tables are appended and also lose rows.

### 2.3 How each kind was decided

| Group | Tables | Rule | Where the reader stands |
|---|---|---|---|
| A. No statement changes the table | 22, all on the baseline | history | the scan; AD-1452's test and T-1's `test_the_kind_of_a_table_agrees_with_its_statements` |
| B. A statement updates, replaces or upserts it | 87: 42 declared, 44 on the baseline, and `crew_model_checks` | current-state | the scan, by the words of the statement; for the 20 of them that only a REPLACE rewrites, their unique keys, which were read (section 13). For the seven `From`, the writers (section 13) |
| C. Statements only remove rows | 23: 14 declared, 9 on the baseline | by reading, below | the schema and each statement; T-1's `test_the_kinds_that_a_reader_decided` holds the result |
| D. Its one REPLACE has no unique key to meet, so it adds a row | 1, on the baseline: `entities_fts` | by reading, below | its schema, its one writer, and the same test |

**A REPLACE is a word and no proof.** It rewrites a row where a unique key meets the new one. In a table without such a key, as an FTS5 index is when no rowid is given, it adds one. So T-1's `test_the_kind_of_a_table_agrees_with_its_statements` is a rule about words: a table with an UPDATE, a REPLACE or an upsert is not called a history. For a table of group D it is stricter than the truth. Whoever wants such a table as a history writes a plain INSERT. That the scan does not know the keys is R2 of section 9a.

Groups C and D, by one question: what does a row say?

- **It says that something happened** (it has a time, and a later event gives another row): a history with removals. `episode_access_log`, `archive_access`, `chat_thread_messages`, `booking_journals`, `booking_timestamps`, `artifacts`, `archive`: 7.
- **It says what is the case now** (the row goes when that ends, or the whole table is written again): a current state. `assignment_members`, `procedure_lineage_parents`, `hebbian_weights`, `paired_users`, `pending_pairings`, `vision_observations`, `episode_participants`, `episode_fts`: 8.
- **It is a sample or a shadow measurement, and its own writer trims it:** a working record. `shadow_samples`, `shadow_disagreements`, `ticket_samples`, `ticket_missing_samples`, `belief_shadow_event`, `deliberation_shadow_event`, `retraction_shadow_event`, `independence_shadow_event`: 8. Only these need a reason.

**`episode_fts` is no working record.** It looks disposable, but its declaration says that nobody has shown a way to build it again. A current state claims less.

**`entities_fts` (group D) is a current state too, by what a row says and not by what its statement does.** A row is the text of one entity for the search, and its writer calls it an index (`# Update FTS index`). Today each save adds a row and the one before stays, so the index also holds texts that are no longer the case. That is a defect of the index and no record that somebody keeps: to call it a history would declare the leftovers as meant. The set text, `No history is named.`, says nothing that the code contradicts. The defect is for a BF of its own (section 9a), and no SQL changes here. **Slice 4 has nothing to answer for this table** while it is a current state.

**So a current state is defined by what the table is for.** AD-1448 wrote "updated in place" in the head of the report and in the comment above `RECORD_KINDS`. That speaks of the writer, and is not true of this table. S-2.5 and S-11.1 say "there for what is the case now" in both places.

**The sum:** 29 histories (22 and 7), 96 current states (87, 8 and 1), 8 working records: 133.

**A kind approves nothing.** As AD-1452 decided, it records what was found in the code. The seven histories with removals bring ten statements to "Changes of a history" (17 to 27). That is the intended effect: slice 4 has to answer each, and a booking's timestamps that go with their work item are named in the issue itself.

### 2.4 What the registry check does with a kind

`baseline_rows` read a list of tables. Now each table of a row maps to a text, and `baseline_record` knows four: `history`, `history with removals`, `current-state`, `current-state from <table>`. **Anything else is a `baseline-schema` error and exit 1:** a blank, an unknown text, the old list whether it holds names or not, and a row whose `tables` is null or missing. A key that stands twice in one mapping is one too. PyYAML would keep the last of the two and say nothing, so a blank or another kind before it would be lost. **So is a key that is no text, and the merge key `<<` above all:** PyYAML joins the merged mapping to its own before it looks at a key, and a key that stands twice in there would pass. The generator writes text keys only, and the file has no merge, so nothing that is in use is refused. These are the changes of what a preflight step refuses. Its other rules (two rows for one module among them), its output on success and the handling of declarations stay.

- **`working-record` is not taken in the baseline.** It needs a reason in words, and no table there is one. A store that gets one is declared.
- **`--update-baseline` keeps each kind and gives a new table a blank.** So a new table in a module of the baseline cannot pass without somebody reading its statements. The script does not guess from the scan: the registry step would then depend on the scan, and groups C and D cannot be guessed.
- **`--update-baseline` does not write over a file that the loader refuses as YAML, or whose document is no mapping.** It rendered a new one before, which would now lose each kind and the review block. It says why, leaves the file and ends with 1. A file that is not there is still made. **It goes no further:** a mapping whose rows have another shape (`undeclared_stores` or `tables` as a list) fails `--check`, and the update still writes it again, with a blank for each kind that it cannot find. The diff shows that, and the blanks fail the check.
- **`test_update_baseline_is_byte_identical_on_the_committed_tree` (AD-1256) holds the file** to what the script renders, kinds included. In spite of its name it compares text, where line ends are made the same. That the bytes are the same too is what the Builder's run of R7 on candidate r1 gave, and no test holds it.

### 2.5 What the scan does with it

`scan` looks for `docs/development/store-baseline.yaml` beside `src`, and takes the kinds of its rows. A row for a declared module, or for a table that the module does not create, is a record that does not match. A file that is no YAML or no mapping, has a key twice or one that is no text, is no UTF-8 or is refused by the disk (when it is looked for or when it is read) ends the run with 2 and writes no report, as other source that cannot be read does (AD-1452). **So does something else in its place, such as a folder:** it is there, so it is no absent file. The registry script reports a folder as `baseline-schema`. For a file that is no UTF-8 or that the disk refuses it keeps its own way: the error goes up, so its step fails with a traceback. It writes no report that could be wrong, and the gate stops either way. Two rows for one module are the registry's to refuse; the scan takes the later kind of a table. **Without the file there are no kinds from it and no refusal:** the small trees of the tests have none, and in the real tree 76 tables would show without a kind and the registry step fails.

### 2.6 Why one whole-file replacement and 23 small blocks

The baseline gets its 185 lines in one piece: nearly each row changes, and the generator renders the file, so a reader compares the text with the generator and not with 44 blocks. The declarations get one block for each store, 23 in all, because the eight modules hold long notes that do not change. Repeating them whole would hide 57 new records.

### 2.7 Rejected, each heavier than this slice needs

- Declarations for the 44 modules: an owner, a retention and a backup disposition for each, which the issue does not ask for.
- A structured record in the YAML (`kind:` and `from:` on lines of their own): three lines for what one says.
- Kinds taken from the scan at run time: a later change of a statement would then change the kind, and nobody would be asked.
- The rule that a named history belongs to the same module, in the scan: a test over the committed tree holds it, and slice 4 can move it if it is to gate.
- A new command line option for the baseline's path in the scan: the place beside `src` is known.
- Merges in the baseline, with a search for keys that stand twice in what is merged: PyYAML's order of merging would be written again here, for a form that nothing in the repository writes into this file.
- An update that checks the shape of each row before it writes: the command is also how a row in an old form is brought to the new one, and its diff is reviewed.
- `entities_fts` as a history, with a scan that reads the keys of each table: the scan, its tests and two rules of two contracts would change for one table, and the result would call the leftovers of a defect a history.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-11, D-1, T-1 to T-4 and the generated report, subject `AD-1455: every table has a kind, and the baseline of undeclared stores holds theirs (#2327)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2327.`

**Generated documents of C1, in this order after the blocks are applied and the new file is staged:**

1. `PY scripts/check_store_registry.py --update-baseline`. **It must change nothing:** D-1 is what it renders, as the runs on candidates r1 and r2 showed, and D-1 is the same here. A diff other than line ends is a hard stop.
2. `PY scripts/check_store_traces.py --write`, then stage the report. Its diff by reading, and nothing else in it is expected:
   - each of the 133 rows moves from "Tables without a kind", which then says "None.", to "Tables with a kind"; a store without a declaration is named there by its module;
   - the counts: 189 tables with a kind and 0 without; 27 changes of a history;
   - "Changes of a history" gains ten statements: two of `episode_access_log`, one of `archive_access`, three of `chat_thread_messages`, one each of `booking_journals`, `booking_timestamps`, `artifacts` and `archive`;
   - line 5, with the words for a current state and the sentence about the baseline (S-2.5), and the two paragraphs of S-2.6. Against the report of candidate r2, line 5 is the one line that differs.
   - **No row goes from the changes, and the lists of unseen ones and of tables that no code creates stay as they are.**

**What this slice shares with the two contracts under it.** Each of these SEARCH texts stands only after AD-1452's blocks are applied:

| Block here | Text | Block that writes it |
|---|---|---|
| S-2.2 | the comment above `SHADOW` | AD-1452, S-2.12 |
| S-3.4 | the first record of `cognitive.procedure-challenges` | AD-1452, S-3.5 |
| S-3.6 | the first record of `cognitive.qualification` | AD-1452, S-3.7 |
| S-4.1 | the first record of `workforce.work-items` | AD-1452, S-4.1 |
| S-4.7 | the record of `identity_mapping` | AD-1452, S-4.3 |
| S-5.1, S-5.2 | the first records of the two stores | AD-1452, S-5.1 and S-5.2 |
| S-6.1 | the record of `stasis_interval` | AD-1452, S-6 |
| S-7.1 | the record of `schema_version` | AD-1452, S-7 |

The other blocks anchor on text that neither contract edits. Of AD-1451, `src/probos/storage_declarations.py` (its S-5, two texts of `acm.agent-capital`) is the one source file that both touch, at other lines; S-4.7 also names its table `crew_model_checks`, which must exist. The report and the trackers are rebuilt.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than those of T-2 to T-4, that needs a change to pass; a baseline that the generator renders differently; a table without a kind that is not in this contract; any run that would touch the vessel's live data.

### S-1: `scripts/check_store_registry.py` (10 blocks)

S-1.1, the rule in the module's words (`:48-49`).

SEARCH:
```python
8.  ``baseline-schema`` -- the baseline document is malformed, or its
    ``review`` block has a blank ``owner``/``rationale``/``review_by``.
```
REPLACE:
```python
8.  ``baseline-schema`` -- the baseline document is malformed, or has a key
    twice or one that is no text (the merge key ``<<`` is one), its ``review``
    block has a blank ``owner``/``rationale``/``review_by``, or a table has no
    kind that ``baseline_record`` reads (AD-1455).
```

S-1.2, the kinds of a row (before `baseline_rows`, `:1001`).

SEARCH:
```python
def baseline_rows(
    document: dict[str, Any], label: str
) -> tuple[dict[str, tuple[str, ...]], list[str]]:
```
REPLACE:
```python
#: AD-1455 (#2327): what a row can say of a table, with the kind and the basis
#: that it stands for. The texts are set, so that a row claims no more than a
#: test can hold. A ``working-record`` needs a reason, and so a declaration.
_BASELINE_RECORDS: dict[str, tuple[str, str]] = {
    "history": ("history", "Rows are added. No SQL statement changes or removes one."),
    "history with removals": ("history", "Rows are added and removed. No SQL statement rewrites one."),
    "current-state": ("current-state", "No history is named."),
}
_FROM_HISTORY_RE = re.compile(r"current-state from (\w+)")


def baseline_record(text: object) -> tuple[str, str] | None:
    """The kind and the basis that ``text`` stands for, or None (AD-1455)."""
    if not isinstance(text, str):
        return None
    named = _FROM_HISTORY_RE.fullmatch(text)
    if named is not None:
        return "current-state", f"From {named[1]}."
    return _BASELINE_RECORDS.get(text)


def baseline_kinds(document: dict[str, Any]) -> dict[tuple[str, str], Any]:
    """What the baseline says of each table, as it stands there, by module and table.

    Rows of another shape are passed over: ``baseline_rows`` reports them.
    """
    kinds: dict[tuple[str, str], Any] = {}
    rows = document.get("undeclared_stores")
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and isinstance(row.get("module"), str) and isinstance(row.get("tables"), dict):
            kinds.update({(row["module"], table): kind for table, kind in row["tables"].items()})
    return kinds


def baseline_rows(
    document: dict[str, Any], label: str
) -> tuple[dict[str, tuple[str, ...]], list[str]]:
```

S-1.3, a row is checked (`:1030-1039`). Nothing stands in for a value that is empty: a list without names and a null are refused by the check of the type.

SEARCH:
```python
        tables = raw.get("tables") or []
        if not isinstance(tables, list) or any(
            not isinstance(item, str) for item in tables
        ):
            errors.append(
                f"[baseline-schema] {label}[{module}]: tables must be a list of "
                "strings"
            )
            tables = []
        rows[module] = tuple(sorted(str(item) for item in tables))
```
REPLACE:
```python
        tables = raw.get("tables")
        if not isinstance(tables, dict) or any(
            not isinstance(item, str) for item in tables
        ):
            errors.append(
                f"[baseline-schema] {label}[{module}]: tables must give each "
                "table its kind, as in `orders: history`"
            )
            tables = {}
        for table, kind in tables.items():
            if baseline_record(kind) is None:
                errors.append(
                    f"[baseline-schema] {label}[{module}]: {table} has {kind!r} "
                    "for its kind. Read the statements that change the table and "
                    f"write one of {sorted(_BASELINE_RECORDS)}, or `current-state "
                    "from <a history of this module>`. A working-record needs a "
                    "declaration, which gives its reason"
                )
        rows[module] = tuple(sorted(tables))
```

S-1.4, what the renderer promises (`:1272`).

SEARCH:
```python
    New rows carry only evidence -- the module and the tables it creates. The
```
REPLACE:
```python
    A table keeps the kind that its row gives it (AD-1455). A new one gets a
    blank, which fails ``--check``: a kind is read from the statements, and this
    script does not guess it.

    Beside that a row carries only evidence -- the module and its tables. The
```

S-1.5, the kinds that are there (`:1279`).

SEARCH:
```python
    previous = previous or {}
```
REPLACE:
```python
    previous = previous or {}
    kinds = baseline_kinds(previous)
```

S-1.6, a rendered row (`:1293`).

SEARCH:
```python
            {"module": module, "tables": list(detected[module])}
```
REPLACE:
```python
            {
                "module": module,
                "tables": {table: kinds.get((module, table)) or "" for table in detected[module]},
            }
```

S-1.7, the head of the file (`:1305`).

SEARCH:
```python
        "# Declaring a store means DELETING its row here in the same commit.\n"
```
REPLACE:
```python
        "# Declaring a store means DELETING its row here in the same commit.\n"
        "#\n"
        "# Each table has its kind (AD-1455): history, history with removals,\n"
        "# current-state, or current-state from <a history of this module>. A new\n"
        "# table gets a blank one, which fails --check: read the statements that\n"
        "# change it, then write the kind here.\n"
```

S-1.8, a loader that refuses a key given twice and one that is no text (before `load_baseline`, `:960`), and the message for a path without a file (`:964`). PyYAML's own loader ends at `mapping[key] = value`, which keeps the last, and takes a merge apart before that without a call of this method for what is merged. So the merge key is refused here, before PyYAML sees it.

SEARCH:
```python
def load_baseline(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and shape-check the baseline document."""
    if not path.is_file():
        return None, [
            f"[baseline-schema] {path.as_posix()} does not exist; generate it "
```
REPLACE:
```python
class _BaselineLoader(yaml.SafeLoader):
    """A safe loader that refuses a key given twice in one mapping (AD-1455).

    PyYAML keeps the last one and says nothing, so a blank kind before it would
    be lost. A key that is no text is refused too: behind the merge key ``<<``
    a key given twice would not be seen here.
    """

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[str] = set()
        for key, _ in node.value:
            if not isinstance(key, yaml.ScalarNode) or key.tag != self.DEFAULT_SCALAR_TAG:
                problem = "found a key that is no text, as the merge key `<<` is"
            elif key.value in seen:
                problem = f"found the key {key.value!r} twice"
            else:
                seen.add(key.value)
                continue
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping", node.start_mark, problem, key.start_mark
            )
        return super().construct_mapping(node, deep=deep)


def load_baseline(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """Load and shape-check the baseline document."""
    if not path.is_file():
        return None, [
            f"[baseline-schema] {path.as_posix()} does not exist or is no file; generate it "
```

S-1.9, the baseline is read with it (`:969`). The handler below it, for `yaml.YAMLError`, takes the new error as well.

SEARCH:
```python
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
```
REPLACE:
```python
        document = yaml.load(path.read_text(encoding="utf-8"), Loader=_BaselineLoader)
```

S-1.10, the update does not write over a file that does not parse or is no mapping (`main`, `:1370`). `load_baseline` gives no document for these two alone, when the file is there.

SEARCH:
```python
        document, _ = load_baseline(baseline_path)
```
REPLACE:
```python
        document, problems = load_baseline(baseline_path)
        if document is None and baseline_path.is_file():
            # It does not parse or is no mapping. A new one would lose each kind and the review block (AD-1455).
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            print(
                f"{baseline_path.as_posix()} was left as it is; repair it and run this again",
                file=sys.stderr,
            )
            return 1
```

### S-2: `scripts/check_store_traces.py` (6 blocks)

S-2.1, where kinds come from (`:6`).

SEARCH:
```python
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.
```
REPLACE:
```python
that with the SQL of ``src/`` and writes ``docs/development/store-trace-report.md``.

A store without a declaration has the kinds of its tables in ``docs/development/store-baseline.yaml``, in the set words
that ``baseline_record`` of ``check_store_registry.py`` reads (AD-1455). The file is looked for beside ``src``.
```

S-2.2, the slice that turns the switch (`:51`).

SEARCH:
```python
#: While True, findings are reported and fail nothing. Slice 6 of #2327 sets it to False.
```
REPLACE:
```python
#: While True, findings are reported and fail nothing. Slice 4 of #2327 sets it to False.
```

S-2.3, the call (`:156`).

SEARCH:
```python
        _take_records(found, declaration)
```
REPLACE:
```python
        _take_records(found, declaration)
    _take_baseline(found, registry, src_root)
```

S-2.4, the kinds of the baseline (before `_read_module`, `:195`). It asks whether something is at the path, and not whether that is a file: `load_baseline` refuses what is no file.

SEARCH:
```python
def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
```
REPLACE:
```python
def _take_baseline(found: Scan, registry: ModuleType, src_root: Path) -> None:
    """Take the kinds of the stores without a declaration, and note each row that does not match the code (AD-1455)."""
    path = src_root.parent / "docs" / "development" / "store-baseline.yaml"
    try:
        if not path.exists():
            return  # its tables show without a kind, and the registry check refuses the tree
        document, problems = registry.load_baseline(path)
    except (OSError, UnicodeDecodeError) as exc:
        found.unread.append(f"{path.as_posix()} cannot be read: {exc}")
        return
    if document is None:
        found.unread += problems
        return
    declared = set(found.owners)
    for (module, table), text in registry.baseline_kinds(document).items():
        record = registry.baseline_record(text)
        if record is None:
            found.mismatches.append(f"baseline of {module}: {table} has the unknown kind {text!r}")
        elif module in declared or table not in found.stores.get(module, ()):
            found.mismatches.append(f"baseline of {module}: {table} is in a declared module, or no code there creates it")
        else:
            found.owners[module] = module
            found.records[(module, table)] = record


def _read_module(found: Scan, module: str, tree: ast.Module) -> None:
```

S-2.5, the head of the report (`:434`): what a current state is for (section 2.3), and where kinds are. The line above it ends with "a `current-state` is " and stays.

SEARCH:
```python
        "updated in place, a `working-record` is disposable.",
```
REPLACE:
```python
        "there for what is the case now (however a statement writes it), a `working-record` is disposable. A store "
        "without a declaration has the kinds of its tables in `store-baseline.yaml`.",
```

S-2.6, what the set texts claim (`:462`).

SEARCH:
```python
        "## Tables with a kind",
        "",
```
REPLACE:
```python
        "## Tables with a kind",
        "",
        "Some bases are set texts. \"Rows are added\", with what the statements do to them, comes from the statements "
        "alone and does not say what one row is. \"No history is named\" does not say that there is none. \"From\" "
        "names a history of the same module that gets rows about changes of this table; it does not say that each "
        "change has one. A store without a declaration is shown by its module.",
        "",
        "Changes are counted by the words of the statement. A `replace` rewrites a row where a unique key meets the new "
        "one; in a table without such a key, as an FTS5 index can be, it adds one.",
        "",
```

### D-1: `docs/development/store-baseline.yaml` (whole-file replacement, counted as 1 block)

The head and each row are what the generator renders after S-1. The modules, the tables and the review block are as they were.

```yaml
# AD-1256 store inventory baseline: every module that creates a table
# and does not yet have a declaration. Frozen so a NEW undeclared
# store fails on day one while the pre-existing ones do not.
#
# Regenerate the row set with:
#   python scripts/check_store_registry.py --update-baseline
# A blank review.owner/rationale/review_by fails --check on purpose.
# Declaring a store means DELETING its row here in the same commit.
#
# Each table has its kind (AD-1455): history, history with removals,
# current-state, or current-state from <a history of this module>. A new
# table gets a blank one, which fails --check: read the statements that
# change it, then write the kind here.
schema_version: 1
baseline_id: ad-1256-store-inventory-v1
tracking_issue: 1302
review:
  owner: AD-1256
  rationale: Every row is a module that creates a table and predates the store registry. AD-1256 (#1302) ships the declaration layer and seeds nine declarations; declaring the remaining stores requires reading each one's retention, lifecycle owner and backup disposition, which is per-store review work rather than a mechanical edit. Freezing them here buys the property the platform-maturity program asks for -- a NEW store fails on day one -- without demanding fifty reviewed declarations in one slice. The rows carry no per-row rationale because every row means the same thing; a field that is always the same sentence stops being read.
  review_by: This file is empty, or every remaining row has a declaration.
undeclared_stores:
- module: probos.artifacts
  tables:
    artifacts: history with removals
- module: probos.assignment
  tables:
    assignment_members: current-state
    assignments: current-state
- module: probos.capability_request
  tables:
    capability_requests: current-state
- module: probos.clearance_grants
  tables:
    clearance_grants: current-state
- module: probos.cognitive.circuit_breaker_history_store
  tables:
    circuit_breaker_history: history
- module: probos.cognitive.clinical_audit_store
  tables:
    clinical_audit: history
- module: probos.cognitive.clinical_notes_store
  tables:
    clinical_notes: history
- module: probos.cognitive.counselor
  tables:
    assessments: history
    cognitive_profiles: current-state
- module: probos.cognitive.intent_grants
  tables:
    intent_access_grants: current-state
- module: probos.cognitive.participant_index
  tables:
    episode_participants: current-state
- module: probos.cognitive.procedure_store
  tables:
    procedure_lineage_parents: current-state
    procedure_records: current-state
- module: probos.cognitive.retrieval_practice
  tables:
    retrieval_schedules: current-state
- module: probos.cognitive.schema_versions
  tables:
    schema_versions: current-state
- module: probos.cognitive.self_distillation.prober
  tables:
    agent_probes: history
- module: probos.cognitive.skill_catalog
  tables:
    cognitive_skill_catalog: current-state
- module: probos.cognitive.skill_grants
  tables:
    skill_access_grants: current-state
- module: probos.cognitive.workflow_cron
  tables:
    workflow_cron_triggers: current-state
- module: probos.cognitive.working_memory_store
  tables:
    working_memory: current-state
- module: probos.consensus.trust
  tables:
    trust_counted_episodes: history
    trust_counting_start: history
    trust_history: history
    trust_key_merges: history
    trust_outcome_receipts: history
    trust_scores: current-state from trust_history
    trust_snapshots: history
- module: probos.crew_profile
  tables:
    crew_profiles: current-state
- module: probos.directive_store
  tables:
    directives: current-state
    order_flags: current-state
- module: probos.fault_report
  tables:
    fault_reports: current-state
- module: probos.federation.hebbian_map
  tables:
    federation_hebbian_weights: current-state
- module: probos.holodeck.scenarios
  tables:
    scenario_gap_links: current-state
- module: probos.holodeck.team_simulations
  tables:
    team_simulation_debriefs: current-state
    team_simulation_records: current-state
- module: probos.identity
  tables:
    asset_tags: history
    birth_certificates: history
    foreign_birth_certificates: current-state
    foreign_chains: current-state
    identity_departures: history
    identity_ledger: history
    ship_birth_certificate: history
    slot_mappings: current-state
    transfer_certificates: current-state
- module: probos.integrations.mcp_bridge.department_grants
  tables:
    department_tool_grants: current-state
- module: probos.integrations.mcp_bridge.risk
  tables:
    mcp_tool_risk: current-state
- module: probos.integrations.mcp_bridge.store
  tables:
    mcp_servers: current-state
- module: probos.knowledge.archive_store
  tables:
    archive: history with removals
    archive_erasures: history
    archive_snapshots: current-state
    archive_vetoes: history
    generations: history
    nature_clearances: history
- module: probos.knowledge.edges
  tables:
    knowledge_edges: current-state
- module: probos.knowledge.rejection_cache
  tables:
    dream_step10_rejections: current-state
- module: probos.knowledge.semantic_store
  tables:
    entities: current-state
    entities_fts: current-state
    entity_links: history
- module: probos.mesh.routing
  tables:
    hebbian_weights: current-state
- module: probos.perception.wm_store
  tables:
    vision_observations: current-state
- module: probos.persistent_tasks
  tables:
    scheduled_tasks: current-state
- module: probos.security.audit
  tables:
    audit_log: history
- module: probos.security.pairing.store
  tables:
    paired_users: current-state
    pending_pairings: current-state
- module: probos.service_profile
  tables:
    service_profiles: current-state
- module: probos.skill_framework
  tables:
    agent_development_goals: current-state
    agent_skills: current-state
    qualification_records: current-state
    skill_decay_shadow: current-state
    skill_definitions: current-state
- module: probos.skill_request
  tables:
    skill_requests: current-state
- module: probos.task_sessions
  tables:
    task_session_runs: current-state
    task_sessions: current-state
- module: probos.tools.permissions
  tables:
    tool_access_grants: current-state
- module: probos.tools.work_permits
  tables:
    work_permits: current-state
```

### S-3: `src/probos/cognitive/storage_declarations.py` (8 blocks)

S-3.1, `cognitive.activation-tracker` (`:44-45`).

SEARCH:
```python
            "backup decision in AD-1265 by bytes."
        ),
```
REPLACE:
```python
            "backup decision in AD-1265 by bytes."
        ),
        table_records=(
            ("episode_access_log", "history", "Rows are added and removed. No SQL statement rewrites one."),
        ),
```

S-3.2, `cognitive.episode-fts` (`:152-153`).

SEARCH:
```python
            "data. Promotion condition: AD-1266 demonstrates a rebuild."
        ),
```
REPLACE:
```python
            "data. Promotion condition: AD-1266 demonstrates a rebuild."
        ),
        table_records=(("episode_fts", "current-state", "No history is named."),),
```

S-3.3, `cognitive.standing-interests` (`:176-177`).

SEARCH:
```python
            "memory; resume() re-queues work-item notices after a restart."
        ),
```
REPLACE:
```python
            "memory; resume() re-queues work-item notices after a restart."
        ),
        table_records=(("standing_interests", "current-state", "No history is named."),),
```

S-3.4, `cognitive.procedure-challenges` (`:358-360`, after AD-1452's S-3.5).

SEARCH:
```python
        table_records=(
            (
                "procedure_comparisons",
```
REPLACE:
```python
        table_records=(
            ("procedure_challenges", "current-state", "No history is named."),
            (
                "procedure_comparisons",
```

S-3.5, `cognitive.episode-archive` (`:396-397`).

SEARCH:
```python
            "does. Never read by default recall."
        ),
```
REPLACE:
```python
            "does. Never read by default recall."
        ),
        table_records=(
            ("episode_archive", "current-state", "No history is named."),
            ("archive_access", "history", "Rows are added and removed. No SQL statement rewrites one."),
        ),
```

S-3.6, `cognitive.qualification` (`:465-467`, after AD-1452's S-3.7).

SEARCH:
```python
        table_records=(
            (
                "drift_check_run",
```
REPLACE:
```python
        table_records=(
            ("qualification_results", "current-state", "No history is named."),
            (
                "drift_check_run",
```

S-3.7, `cognitive.belief-shadow` (`:502-504`).

SEARCH:
```python
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
```
REPLACE:
```python
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
        table_records=(
            ("belief_shadow_event", "working-record", "A shadow measurement. A write removes the rows past their age."),
        ),
```

S-3.8, `cognitive.deliberation-shadow` (`:531-532`).

SEARCH:
```python
            "event log. Reset tier 2 removes it; a soft reset keeps it."
        ),
```
REPLACE:
```python
            "event log. Reset tier 2 removes it; a soft reset keeps it."
        ),
        table_records=(
            (
                "deliberation_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
            (
                "retraction_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
            (
                "independence_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
        ),
```

### S-4: `src/probos/storage_declarations.py` (8 blocks)

S-4.1, `workforce.work-items` (`:64-66`, after AD-1452's S-4.1). The last one is a table of the companion module.

SEARCH:
```python
        table_records=(
            (
                "owned_steps_journal",
```
REPLACE:
```python
        table_records=(
            ("work_items", "current-state", "No history is named."),
            ("bookings", "current-state", "From booking_timestamps."),
            ("booking_timestamps", "history", "Rows are added and removed. No SQL statement rewrites one."),
            ("booking_journals", "history", "Rows are added and removed. No SQL statement rewrites one."),
            ("resource_requirements", "current-state", "No history is named."),
            ("owned_steps_proposals", "current-state", "No history is named."),
            ("crew_delivery_outbox", "current-state", "No history is named."),
            ("crew_trust_outbox", "current-state", "No history is named."),
            ("promoted_report_outbox", "current-state", "No history is named."),
            ("completion_calibration_stats", "current-state", "From completion_calibration_outcomes."),
            (
                "owned_steps_journal",
```

S-4.2, `fault.issue-filings` (`:130-131`).

SEARCH:
```python
            "conditional on enabled snapshots; restore behavior is unverified."
        ),
```
REPLACE:
```python
            "conditional on enabled snapshots; restore behavior is unverified."
        ),
        table_records=(("fault_issue_filings", "current-state", "No history is named."),),
```

S-4.3, `approvals.approval-authority` (`:152-153`).

SEARCH:
```python
            "Captain-unavailable mark can be issued without an expiry."
        ),
```
REPLACE:
```python
            "Captain-unavailable mark can be issued without an expiry."
        ),
        table_records=(("approval_authority", "current-state", "No history is named."),),
```

S-4.4, `approvals.decision-pre-clearances` (`:176-177`).

SEARCH:
```python
            "no authority. Offers are in memory only."
        ),
```
REPLACE:
```python
            "no authority. Offers are in memory only."
        ),
        table_records=(("decision_pre_clearances", "current-state", "No history is named."),),
```

S-4.5, `approvals.continue-extension-permits` (`:198-199`).

SEARCH:
```python
            "is activated only by an approver other than the asking agent and spent once."
        ),
```
REPLACE:
```python
            "is activated only by an approver other than the asking agent and spent once."
        ),
        table_records=(("continue_extension_permits", "current-state", "No history is named."),),
```

S-4.6, `federation.envelope-replay` (`:269-270`).

SEARCH:
```python
            "and a sender that lost its own copy restarts at epoch 1 until it rotates its key."
        ),
```
REPLACE:
```python
            "and a sender that lost its own copy restarts at epoch 1 until it rotates its key."
        ),
        table_records=(
            ("envelope_senders", "current-state", "No history is named."),
            ("envelope_windows", "current-state", "No history is named."),
            ("envelope_send_epoch", "current-state", "No history is named."),
        ),
```

S-4.7, `acm.agent-capital` (`:302`, after AD-1452's S-4.3). The last two are tables of the companion module.

SEARCH:
```python
            ("identity_mapping", "history", "The first id of a slot stays. No SQL statement changes or removes one."),
```
REPLACE:
```python
            ("lifecycle", "current-state", "From lifecycle_transitions."),
            ("commissioning_records", "current-state", "No history is named."),
            ("crew_model_records", "current-state", "No history is named."),
            ("crew_model_checks", "current-state", "No history is named."),
            ("identity_mapping", "history", "The first id of a slot stays. No SQL statement changes or removes one."),
```

S-4.8, `agent-stop.captain-orders` (`:331-332`).

SEARCH:
```python
            "index allowing one active stop per agent. Inside the BF-758 file-read floor (the data directory)."
        ),
```
REPLACE:
```python
            "index allowing one active stop per agent. Inside the BF-758 file-read floor (the data directory)."
        ),
        table_records=(("agent_stops", "current-state", "No history is named."),),
```

### S-5: `src/probos/execution/storage_declarations.py` (2 blocks)

S-5.1, `execution.protected-authority` (`:27-29`, after AD-1452's S-5.1).

SEARCH:
```python
        table_records=(
            (
                "execution_manifests",
```
REPLACE:
```python
        table_records=(
            ("authority_meta", "current-state", "No history is named."),
            ("admission_attempts", "current-state", "No history is named."),
            ("execution_grants", "current-state", "No history is named."),
            ("effect_operations", "current-state", "From effect_transitions."),
            ("effect_attempts", "current-state", "From effect_transitions."),
            ("effect_delegation_bindings", "current-state", "No history is named."),
            (
                "execution_manifests",
```

S-5.2, `execution.command-approvals` (`:65-67`, after AD-1452's S-5.2).

SEARCH:
```python
        table_records=(
            (
                "command_approval_uses",
```
REPLACE:
```python
        table_records=(
            ("command_approvals", "current-state", "From command_approval_uses."),
            (
                "command_approval_uses",
```

### S-6: `src/probos/substrate/storage_declarations.py` (1 block)

S-6.1, `substrate.vessel-clock` (`:80`, after AD-1452's S-6).

SEARCH:
```python
            ("stasis_interval", "history", "One row for each stasis that a start inferred or an operator added. No SQL "
```
REPLACE:
```python
            ("vessel_run", "current-state", "No history is named."),
            ("vessel_alive", "current-state", "No history is named."),
            ("stasis_interval", "history", "One row for each stasis that a start inferred or an operator added. No SQL "
```

### S-7: `src/probos/admission/storage_declarations.py` (1 block)

S-7.1, `admission.shadow-decisions` (`:57-59`, after AD-1452's S-7).

SEARCH:
```python
        table_records=(
            (
                "schema_version",
```
REPLACE:
```python
        table_records=(
            ("shadow_aggregates", "current-state", "No history is named."),
            ("shadow_samples", "working-record", "A sample of telemetry. Only the newest rows are kept."),
            ("shadow_markers", "current-state", "No history is named."),
            ("shadow_parity", "current-state", "No history is named."),
            ("shadow_disagreements", "working-record", "A sample of telemetry. Only the newest rows are kept."),
            ("ticket_findings", "current-state", "No history is named."),
            ("ticket_samples", "working-record", "A sample of telemetry. Only the newest rows are kept."),
            ("ticket_missing_samples", "working-record", "A sample of telemetry. Only the newest rows are kept."),
            ("ticket_markers", "current-state", "No history is named."),
            (
                "schema_version",
```

### S-8: `src/probos/security/storage_declarations.py` (1 block)

S-8.1, `security.assistant-audit-log` (`:34-35`). Redaction writes over a row, so it is no history, whatever its name says (`docs/development/ship-ledger.md`, section 2).

SEARCH:
```python
            "execute-argument rule."
        ),
```
REPLACE:
```python
            "execute-argument rule."
        ),
        table_records=(("assistant_audit_log", "current-state", "No history is named."),),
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
        table_records=(
            ("chat_threads", "current-state", "No history is named."),
            ("chat_thread_messages", "history", "Rows are added and removed. No SQL statement rewrites one."),
            ("chat_thread_tombstones", "current-state", "No history is named."),
            ("projects", "current-state", "No history is named."),
        ),
```

### S-10: `src/probos/tools/storage_declarations.py` (1 block)

S-10.1, `tools.action-approvals` (`:41-42`).

SEARCH:
```python
            "NEW VIOLATION."
        ),
```
REPLACE:
```python
            "NEW VIOLATION."
        ),
        table_records=(("action_approvals", "current-state", "No history is named."),),
```

### S-11: `src/probos/storage/declarations.py` (1 block)

S-11.1, what the kinds are (`:111-112`), in the words of S-2.5. A comment, and no code.

SEARCH:
```python
#: ``current-state`` is updated in place; its basis names the history it comes from, or says that there is none.
#: ``working-record`` is disposable; its basis says why.
```
REPLACE:
```python
#: ``current-state`` is there for what is the case now, however it is written; its basis names the history it comes
#: from, or says that there is none or that none is named. ``working-record`` is disposable; its basis says why.
```

### T-1: new file `tests/test_ad1455_each_table_has_a_kind.py`

It takes the small tree and the readers of AD-1448's test file, as AD-1452's does.

```python
"""AD-1455 (#2327): every table has a kind, in the declaration of its store or in the baseline of the registry.

The small trees are those of AD-1448's tests, with one store that no declaration names. Nothing here opens a database.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

import pytest
import yaml

from tests.test_ad1448_store_trace_report import _BASELINE, READ, SCHEMA, _build, _module, _real, _script, _traces

_SRC = Path(__file__).absolute().parent.parent / "src"
_STRAYS = SCHEMA.replace("entries", "strays")
_STRAY = ("probos.stray", "strays")

_ADDED = ("history", "Rows are added. No SQL statement changes or removes one.")
_REMOVED = ("history", "Rows are added and removed. No SQL statement rewrites one.")
_STATE = ("current-state", "No history is named.")
_SAMPLE = ("working-record", "A sample of telemetry. Only the newest rows are kept.")
_SHADOW = ("working-record", "A shadow measurement. A write removes the rows past their age.")

#: What a reader decided: the tables that only lose rows, AD-1451's table, each history that is named, and the text
#: index ``entities_fts``, where ``INSERT OR REPLACE`` meets no unique key and adds a row.
_BY_READING: dict[str, tuple[str, str]] = {
    **dict.fromkeys(
        (
            "episode_access_log", "archive_access", "chat_thread_messages", "booking_journals", "booking_timestamps",
            "artifacts", "archive",
        ),
        _REMOVED,
    ),
    **dict.fromkeys(
        (
            "assignment_members", "procedure_lineage_parents", "hebbian_weights", "paired_users", "pending_pairings",
            "vision_observations", "episode_participants", "episode_fts", "crew_model_checks", "entities_fts",
        ),
        _STATE,
    ),
    **dict.fromkeys(("shadow_samples", "shadow_disagreements", "ticket_samples", "ticket_missing_samples"), _SAMPLE),
    **dict.fromkeys(
        (
            "belief_shadow_event", "deliberation_shadow_event", "retraction_shadow_event", "independence_shadow_event",
        ),
        _SHADOW,
    ),
    "lifecycle": ("current-state", "From lifecycle_transitions."),
    "effect_operations": ("current-state", "From effect_transitions."),
    "effect_attempts": ("current-state", "From effect_transitions."),
    "completion_calibration_stats": ("current-state", "From completion_calibration_outcomes."),
    "bookings": ("current-state", "From booking_timestamps."),
    "command_approvals": ("current-state", "From command_approval_uses."),
    "trust_scores": ("current-state", "From trust_history."),
}

#: Files that the loader gives no document for: it refuses them as YAML, or they are no mapping.
_NO_DOCUMENT = [
    pytest.param(b"{", id="no-yaml"),
    pytest.param(b"- a row", id="no-mapping"),
    pytest.param(b"review: {}\nreview: {}", id="key-twice"),
    pytest.param(b"tables: {<<: {strays: '', strays: history}}", id="merge-key"),
]


def _baseline(src: Path) -> Path:
    return src.parent / "docs" / "development" / "store-baseline.yaml"


def _tree(root: Path, tables: str, module: str = "probos.stray") -> Path:
    """A small ``src`` with a store that no declaration names, and a baseline with one row, for ``module``."""
    src = _build(root, more={"stray.py": _module(READ, _STRAYS)})
    _baseline(src).parent.mkdir(parents=True)
    row = f"undeclared_stores:\n- module: {module}\n  tables: {tables}"
    _baseline(src).write_text(_BASELINE.replace("undeclared_stores: []", row), encoding="utf-8")
    return src


def _registry(mode: str, src: Path) -> int:
    script = _script("check_store_registry")
    return script.main([mode, "--src-root", str(src), "--baseline", str(_baseline(src))])


def _verbs() -> dict[tuple[str, str], set[str]]:
    """How the statements of ``src/`` change each table, by module and table."""
    verbs: dict[tuple[str, str], set[str]] = defaultdict(set)
    for change in _real().changes:
        for home in _traces()._homes(_real(), change):
            verbs[(home, change.table)].add(change.verb)
    return verbs


# -- The baseline ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "record"),
    [
        pytest.param("history", _ADDED, id="history"),
        pytest.param("history with removals", _REMOVED, id="with-removals"),
        pytest.param("current-state", _STATE, id="current-state"),
        pytest.param("current-state from entries", ("current-state", "From entries."), id="from-a-history"),
    ],
)
def test_a_baseline_row_gives_its_table_a_kind(tmp_path: Path, text: str, record: tuple[str, str]) -> None:
    traces = _traces()
    src = _tree(tmp_path, f"{{strays: {text}}}")
    found = traces.scan(src)
    assert found.records.get(_STRAY) == record
    assert found.mismatches == []
    assert traces.bare_tables(found) == []
    assert f"\n| strays | {record[0]} | probos.stray | none | {record[1]} |\n" in traces.render(found)
    assert _registry("--check", src) == 0


@pytest.mark.parametrize(
    "tables",
    [
        pytest.param("{strays: ''}", id="blank"),
        pytest.param("{strays: }", id="null"),
        pytest.param("{strays: for-ever}", id="unknown"),
        pytest.param("{strays: working-record}", id="needs-a-reason"),
        pytest.param("{strays: current-state from}", id="no-name"),
        pytest.param("[strays]", id="old-list"),
        pytest.param("[]", id="empty-list"),
        pytest.param("null", id="null-tables"),
    ],
)
def test_a_row_without_a_kind_fails_the_registry_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], tables: str,
) -> None:
    traces = _traces()
    src = _tree(tmp_path, tables)
    assert _registry("--check", src) == 1
    said = capsys.readouterr().err
    assert "[baseline-schema]" in said
    assert "its kind" in said
    assert traces.bare_tables(traces.scan(src)) == [_STRAY]


@pytest.mark.parametrize(
    ("tables", "message"),
    [
        pytest.param("{strays: '', strays: history}", "found the key 'strays' twice", id="table"),
        pytest.param("{<<: {strays: '', strays: history}}", "found a key that is no text", id="merge-key"),
        pytest.param(
            "{strays: history}\n- module: probos.stray\n  tables: {strays: current-state}",
            "duplicate row for module 'probos.stray'",
            id="module",
        ),
    ],
)
def test_a_name_given_twice_fails_the_registry_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], tables: str, message: str,
) -> None:
    assert _registry("--check", _tree(tmp_path, tables)) == 1
    said = capsys.readouterr().err
    assert "[baseline-schema]" in said
    assert message in said


@pytest.mark.parametrize("content", _NO_DOCUMENT)
def test_the_update_leaves_a_baseline_without_a_document(tmp_path: Path, content: bytes) -> None:
    """It does not parse or is no mapping: a new file would lose the kinds and the review block."""
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).write_bytes(content)
    assert _registry("--update-baseline", src) == 1
    assert _baseline(src).read_bytes() == content


def test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank(tmp_path: Path) -> None:
    src = _tree(tmp_path, "{strays: current-state from entries}")
    two = f"{_STRAYS}\n{SCHEMA.replace('entries', 'visits')}"
    (src / "probos" / "stray.py").write_text(_module(READ, two), encoding="utf-8")
    assert _registry("--update-baseline", src) == 0
    rows = yaml.safe_load(_baseline(src).read_text(encoding="utf-8"))["undeclared_stores"]
    assert rows == [{"module": "probos.stray", "tables": {"strays": "current-state from entries", "visits": ""}}]
    assert _registry("--check", src) == 1


@pytest.mark.parametrize(
    ("tables", "module"),
    [
        pytest.param("{strays: history, pages: history}", "probos.stray", id="no-such-table"),
        pytest.param("{entries: current-state}", "probos.logbook", id="declared-module"),
    ],
)
def test_a_row_that_does_not_match_is_reported(tmp_path: Path, tables: str, module: str) -> None:
    """And a declaration wins over a row for its own table."""
    found = _traces().scan(_tree(tmp_path, tables, module))
    assert len(found.mismatches) == 1
    assert found.records[("probos.logbook", "entries")] == ("history", "one row for each entry")


@pytest.mark.parametrize("content", [*_NO_DOCUMENT, pytest.param(b"\xff", id="no-utf-8")])
def test_a_baseline_that_cannot_be_read_ends_the_run(tmp_path: Path, content: bytes) -> None:
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).write_bytes(content)
    report = tmp_path / "report.md"
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()


def test_a_folder_in_the_place_of_the_baseline_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Something is there and it is no file: the scan writes no report, and the registry check fails."""
    src = _tree(tmp_path, "{strays: history}")
    _baseline(src).unlink()
    _baseline(src).mkdir()
    report = tmp_path / "report.md"
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()
    capsys.readouterr()
    assert _registry("--check", src) == 1
    assert "store-baseline.yaml does not exist or is no file" in capsys.readouterr().err


@pytest.mark.parametrize("step", ["exists", "read_text"])
def test_a_baseline_that_the_disk_refuses_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    """When it is looked for, and when it is read. Each other file is read as before."""
    src = _tree(tmp_path, "{strays: history}")
    report = tmp_path / "report.md"
    refused, real = _baseline(src), getattr(Path, step)

    def refuses(path: Path, *args: object, **options: object) -> object:
        if path == refused:
            raise PermissionError(f"no access to {path.name}")
        return real(path, *args, **options)

    monkeypatch.setattr(Path, step, refuses)
    assert _traces().main(["--write", "--src-root", str(src), "--report", str(report)]) == 2
    assert not report.exists()


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_every_table_has_a_kind() -> None:
    """The first "Done when" line of #2327. A new table without one fails here from now on."""
    assert _traces().bare_tables(_real()) == []
    assert _real().mismatches == []


def test_the_kind_of_a_table_agrees_with_its_statements() -> None:
    """By the words of the statements: none of a history is an UPDATE, a REPLACE or an upsert, and a table without any
    change is nothing else. A REPLACE that meets no unique key only adds rows; such a table is not called a history
    either, and a reader decides what it is.
    """
    verbs = _verbs()
    kinds = {where: kind for where, (kind, _) in _real().records.items()}
    assert [where for where, kind in kinds.items() if kind == "history" and verbs[where] - {"delete"}] == []
    assert [where for where, kind in kinds.items() if kind != "history" and not verbs[where]] == []


def test_the_kinds_that_a_reader_decided() -> None:
    said = {table: record for (_, table), record in _real().records.items()}
    assert len(_BY_READING) == 32
    assert {table: said.get(table) for table in _BY_READING} == _BY_READING


def test_a_named_history_is_one_of_the_same_module() -> None:
    records = _real().records
    named = {
        (module, match[1]) for (module, _), (_, basis) in records.items() if (match := re.fullmatch(r"From (\w+)\.", basis))
    }
    assert named == {
        ("probos.acm", "lifecycle_transitions"),
        ("probos.consensus.trust", "trust_history"),
        ("probos.economic_calibration", "completion_calibration_outcomes"),
        ("probos.execution.authority", "effect_transitions"),
        ("probos.execution.command_approvals", "command_approval_uses"),
        ("probos.workforce", "booking_timestamps"),
    }
    assert {records[where][0] for where in named} == {"history"}


def test_a_set_text_says_what_the_statements_do() -> None:
    """Rows of such a history are added by some statement, and removed by one if the text says so."""
    verbs = _verbs()
    source = "\n".join(path.read_text(encoding="utf-8") for path in _SRC.rglob("*.py"))
    records = _real().records
    histories = [where for where, record in records.items() if record in (_ADDED, _REMOVED)]
    assert histories
    assert [table for _, table in histories if not re.search(rf"INTO\s+{table}\b", source)] == []
    assert [where for where in histories if records[where] == _REMOVED and verbs[where] != {"delete"}] == []
```

### T-2: `tests/test_ad1256_store_registry.py` (3 blocks)

T-2.1, a baselined `.sql` store (`:1286`).

SEARCH:
```python
    _write_baseline(baseline, rows=[{"module": "probos.vault", "tables": ["ledger"]}])
```
REPLACE:
```python
    _write_baseline(baseline, rows=[{"module": "probos.vault", "tables": {"ledger": "history"}}])
```

T-2.2, a baselined module (`:1302-1304`).

SEARCH:
```python
    _write_baseline(baseline, [{"module": "probos.old_store", "tables": ["legacy"]}])
    result = checker.check(baseline_path=baseline, src_root=src)
    assert result.errors == [], result.errors
```
REPLACE:
```python
    _write_baseline(baseline, [{"module": "probos.old_store", "tables": {"legacy": "history"}}])
    result = checker.check(baseline_path=baseline, src_root=src)
    assert result.errors == [], result.errors
```

T-2.3, a changed set of tables (`:1343-1345`). It would pass as it stands, because a row in the old form counts as one without tables; with the block it fails for the reason that it names.

SEARCH:
```python
    _write_baseline(baseline, [{"module": "probos.old_store", "tables": ["legacy"]}])
    result = checker.check(baseline_path=baseline, src_root=src)
    assert "baseline-table-drift" in _rules_fired(result.errors), result.errors
```
REPLACE:
```python
    _write_baseline(baseline, [{"module": "probos.old_store", "tables": {"legacy": "history"}}])
    result = checker.check(baseline_path=baseline, src_root=src)
    assert _rules_fired(result.errors) == {"baseline-table-drift"}, result.errors
```

### T-3: `tests/test_ad1197_envelope_wiring.py` (1 block)

T-3.1, the whole declaration of `federation.envelope-replay` (`:403-405`).

SEARCH:
```python
            "and a sender that lost its own copy restarts at epoch 1 until it rotates its key."
        ),
    }
```
REPLACE:
```python
            "and a sender that lost its own copy restarts at epoch 1 until it rotates its key."
        ),
        "table_records": [  # AD-1455
            ["envelope_senders", "current-state", "No history is named."],
            ["envelope_windows", "current-state", "No history is named."],
            ["envelope_send_epoch", "current-state", "No history is named."],
        ],
    }
```

### T-4: `tests/test_ad1206_issue_filing_store.py` (1 block)

T-4.1, the whole declaration of `fault.issue-filings` (`:575-577`).

SEARCH:
```python
            "conditional on enabled snapshots; restore behavior is unverified."
        ),
    }
```
REPLACE:
```python
            "conditional on enabled snapshots; restore behavior is unverified."
        ),
        "table_records": [["fault_issue_filings", "current-state", "No history is named."]],  # AD-1455
    }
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

**AD-1455 (YYYY-MM-DD), #2327 -- every table has a kind, and the baseline of undeclared stores holds theirs.** Slice 3 of four; #2327 stays open.
- **Why.** The issue asks for a kind for each table in production code. 133 had none, and 76 of them are in modules that have no store declaration.
- **Where.** 57 tables got theirs in the declaration of their store. The 76 got theirs in `docs/development/store-baseline.yaml`, which the store registry already keeps; a row still goes when its store is declared.
- **What a kind rests on.** A table that no statement changes is a history, and one with an UPDATE, a REPLACE or an upsert is not: a test compares both with the SQL of `src/`. The 23 tables that only lose rows, and one text index whose REPLACE adds rows, were decided by reading. The bases are set texts that claim no more.
- **Held from now on.** A table without a kind fails a test. A blank kind, a key given twice or a merge key in the baseline fails the registry step of the gate.
- **Shadow.** Findings of the trace scan still fail nothing. Ten more removals from histories are listed, and the last slice answers them.
- **Shown by.** `tests/test_ad1455_each_table_has_a_kind.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1455 -- the baseline of undeclared stores says what each of its tables is (YYYY-MM-DD, #2327)

**Decision.** A store without a declaration has the kinds of its tables in the baseline of the store registry (AD-1256). This takes back AD-1448's choice to keep kinds out of it. The baseline still shrinks: a row goes with its kinds when the store is declared. The issue asks for a kind, and not for an owner, a retention and a backup disposition of 44 modules.

**A basis is a set text.** A history says whether rows are removed, a current state names a history or says that none is named, and only a working record gives a reason in words. Tests compare the texts with the statements of `src/`. Prose that nobody can test had said more than the code does.

**A blank kind fails.** `--update-baseline` keeps the kind that a row gives and gives a new table a blank. It leaves a file that does not parse or is no mapping as it is. It does not guess, because a table that only loses rows can be any of the three, and because a REPLACE into a table without a unique key adds a row.

**A kind approves nothing.** A history that loses rows is declared as one, and each such removal is a finding for the last slice.

**A current state is there for what is the case now.** It was described as updated in place. That is a statement about the writer, and the text index whose REPLACE adds rows shows that it need not hold.

**Rejected.** Declarations for all 44 modules now; a kind taken from the scan at run time; the episodes' text index as disposable, since nobody has shown a way to build it again.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1455_each_table_has_a_kind.py -n 0 -q -rf` | 33 failed, 2 passed (section 5) |
| R2 | C1 | the same, then `PY scripts/check_store_traces.py` (the counts) | 35 passed; exit 0 |
| R3 | C1 | `tests/test_ad1448_store_trace_report.py`, `tests/test_ad1452_store_trace_reading.py`, `tests/test_ad1256_store_registry.py`, `tests/test_ad1196_did_key_binding.py`, `tests/test_ad1197_envelope_wiring.py` and `tests/test_ad1206_issue_filing_store.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |
| R6 | C1 | `PY -P scripts/check_store_registry.py --check` | exit 0, and the same line as on the base |
| R7 | C1 | `PY scripts/check_store_registry.py --update-baseline`, then `git diff --stat` of the baseline | no change |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 4 + 8 + 2 + 4 + 1 + 2 + 8 + 4 = 33, in the order below):

- **The record is None, 4 cases:** `test_a_baseline_row_gives_its_table_a_kind`.
- **The registry says nothing about a kind, 8 cases:** `test_a_row_without_a_kind_fails_the_registry_check`. Five fail at `"its kind" in said`: the base wants a list and refuses the mapping for that. `old-list` fails earlier, at the exit code, because the base takes it. `empty-list` and `null-tables` fail at `"[baseline-schema]" in said`: the base reads both as no tables and names the drift of the set.
- **The message is not there, 2 cases:** `test_a_name_given_twice_fails_the_registry_check` (`table`, `merge-key`), at `message in said`, for the same reason as the five.
- **`assert 0 == 1`, 4 cases:** `test_the_update_leaves_a_baseline_without_a_document`; the base writes the file again.
- **The rendered row is a list of two names, 1 case:** `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank`.
- **No mismatch, 2 cases:** `test_a_row_that_does_not_match_is_reported`.
- **`assert 0 == 2`, 8 cases:** the five of `test_a_baseline_that_cannot_be_read_ends_the_run`, the one of `test_a_folder_in_the_place_of_the_baseline_is_refused` and the two of `test_a_baseline_that_the_disk_refuses_ends_the_run`; the base does not look at the file.
- **The committed tree, 4 cases:** 133 bare tables in `test_every_table_has_a_kind`; None for each of the 32 in `test_the_kinds_that_a_reader_decided`; an empty set in `test_a_named_history_is_one_of_the_same_module`; an empty list in `test_a_set_text_says_what_the_statements_do`.

**The two that pass on the base** are `test_the_kind_of_a_table_agrees_with_its_statements`, for the 56 kinds that are there (M10, M14 and M23 show what it catches), and the case `module` of `test_a_name_given_twice_fails_the_registry_check`: the registry refused a second row for a module before, and no test held it.

A first failure other than the one named here, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

**The orchestrator reads the report's diff after R2 and before the review,** against the list in section 3.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_baseline_row_gives_its_table_a_kind` (`history`, `with-removals`, `current-state`, `from-a-history`) | 4 | **red** | the four texts, in the scan, the report and the registry check |
| `test_a_row_without_a_kind_fails_the_registry_check` (`blank`, `null`, `unknown`, `needs-a-reason`, `no-name`, `old-list`, `empty-list`, `null-tables`) | 8 | **red** | exit 1, with what to write; the scan shows the table without a kind |
| `test_a_name_given_twice_fails_the_registry_check` (`table`, `merge-key`, `module`) | 3 | `table` and `merge-key` **red**, `module` green | a kind that a later one hides is refused, behind a merge key too |
| `test_the_update_leaves_a_baseline_without_a_document` (`no-yaml`, `no-mapping`, `key-twice`, `merge-key`) | 4 | **red** | exit 1 and the same bytes |
| `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank` | 1 | **red** | `--update-baseline` loses no kind and makes none |
| `test_a_row_that_does_not_match_is_reported` (`no-such-table`, `declared-module`) | 2 | **red** | a row that the code does not bear out; a declaration wins |
| `test_a_baseline_that_cannot_be_read_ends_the_run` (`no-yaml`, `no-mapping`, `key-twice`, `merge-key`, `no-utf-8`) | 5 | **red** | exit 2 and no report |
| `test_a_folder_in_the_place_of_the_baseline_is_refused` | 1 | **red** | the same for a real folder at the path; the registry check says `baseline-schema` and ends with 1 |
| `test_a_baseline_that_the_disk_refuses_ends_the_run` (`exists`, `read_text`) | 2 | **red** | the same, with a fault injected for this one path |
| `test_every_table_has_a_kind` | 1 | **red** | the first "Done when" line |
| `test_the_kind_of_a_table_agrees_with_its_statements` | 1 | green | by the words of the statements, group A is a history and groups B and D are none |
| `test_the_kinds_that_a_reader_decided` | 1 | **red** | groups C and D, `crew_model_checks` and the seven `From` |
| `test_a_named_history_is_one_of_the_same_module` | 1 | **red** | what `From` names |
| `test_a_set_text_says_what_the_statements_do` | 1 | **red** | "added" and "removed" of the 29 histories; "added" by a search of the text of `src/` (R1 of section 9a) |

Fourteen functions, 35 cases: 33 red and 2 green on the base. No case holds the words of the report's line 5 (S-2.5): `test_the_committed_report_is_current` (AD-1448) holds the report to the renderer.

**Existing tests that change (found by the searches of section 14):**

| File | Test | Why |
|---|---|---|
| `tests/test_ad1256_store_registry.py` | `test_a_baselined_sql_file_store_does_not_fire`, `test_a_baselined_store_does_not_fire` | red on C1 without T-2: a list gives no kind |
| the same | `test_a_changed_table_set_on_a_baselined_store_fires` | green either way; made exact |
| `tests/test_ad1197_envelope_wiring.py` | `test_envelope_store_declaration_matches_its_owner` | compares the whole declaration; red without T-3 |
| `tests/test_ad1206_issue_filing_store.py` | `test_registered_filing_store_metadata_matches_real_journal_lifecycle` | the same; red without T-4 |

**Checked and left:**

- AD-1196's whole comparison is of `identity.key-binding`, which gains no record here: the other tables of `identity.db` are on the baseline.
- `test_update_baseline_is_byte_identical_on_the_committed_tree` and `test_check_passes_on_the_committed_tree` (AD-1256) pass with D-1 and are what holds it. `test_the_real_tree_can_fail_exists_to_declared` uses `baseline_rows` and `compare_to_baseline`, whose signatures and results are the same.
- Three tests of AD-1256 write a row for a module that is gone or declared, with a list. They ask only that `stale-baseline-row` is among the rules that fire, which looks at the module.
- `test_bf906_acm_commissioning` reads the baseline itself (`:600-604`). It asks that `undeclared_stores` is a list with rows and that none is for `probos.acm`. Both hold, and it does not look at `tables`. G2 runs it.
- `test_the_committed_report_is_current` (AD-1448) passes only with the new report. AD-1448's small trees have no baseline beside them, so their tables stay "not declared".
- AD-1452's tests over the committed tree read each record and its owner; S-2.4 gives each baselined module itself as the owner.
- The other tests that take a declaration read single fields: the owner, the path, the criticality, the notes.

**What is not tested:** that a named history holds rows about each change (the texts do not say so); that a reason of a working record is true, which was read from two kinds of `DELETE`; that each table of group B has a key that its REPLACE meets, which was read (section 13); what the registry script does with a baseline that is no UTF-8 or that the disk refuses (it raises, as before); which kind the scan takes when a module has two rows; what the update does with a mapping whose rows have another shape (it writes the file again, as before) and with a folder at the path (the write raises, and nothing is lost); a value that YAML reads as a date and that is none, such as the 30th of February (both scripts end with a traceback, the registry as before); a link at the path that leads nowhere (it counts as absent, as `Path.exists` says).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `scripts/check_store_registry.py` | `return _BASELINE_RECORDS.get(text)` | `return _BASELINE_RECORDS.get(text, ("history", ""))` | `test_a_row_without_a_kind_fails_the_registry_check` (`blank`, `unknown`, `needs-a-reason`, `no-name`), `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank` |
| M2 | `scripts/check_store_registry.py` | `if baseline_record(kind) is None:` | `if False:` | `test_a_row_without_a_kind_fails_the_registry_check` (`blank`, `null`, `unknown`, `needs-a-reason`, `no-name`), `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank` |
| M3 | `scripts/check_store_registry.py` | `kinds.get((module, table)) or ""` | `""` | `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank` |
| M4 | `scripts/check_store_registry.py` | `"history with removals": ("history",` | `"history with removals": ("current-state",` | `test_a_baseline_row_gives_its_table_a_kind` (`with-removals`), `test_the_kinds_that_a_reader_decided` |
| M5 | `scripts/check_store_registry.py` | `f"From {named[1]}."` | `"No history is named."` | `test_a_baseline_row_gives_its_table_a_kind` (`from-a-history`), `test_the_kinds_that_a_reader_decided`, `test_a_named_history_is_one_of_the_same_module` |
| M6 | `scripts/check_store_traces.py` | `elif module in declared or table not in` | `elif table not in` | `test_a_row_that_does_not_match_is_reported` (`declared-module`) |
| M7 | `scripts/check_store_traces.py` | `declared or table not in found.stores.get(module, ()):` | `declared:` | `test_a_row_that_does_not_match_is_reported` (`no-such-table`) |
| M8 | `scripts/check_store_traces.py` | `found.unread += problems` | `pass` | `test_a_baseline_that_cannot_be_read_ends_the_run` (`no-yaml`, `no-mapping`, `key-twice`, `merge-key`), `test_a_folder_in_the_place_of_the_baseline_is_refused` |
| M9 | `scripts/check_store_traces.py` | `found.owners[module] = module` | `pass` | `test_a_baseline_row_gives_its_table_a_kind` |
| M10 | `docs/development/store-baseline.yaml` | `trust_history: history` | `trust_history: current-state` | `test_the_kind_of_a_table_agrees_with_its_statements`, `test_a_named_history_is_one_of_the_same_module` |
| M11 | `docs/development/store-baseline.yaml` | `trust_scores: current-state from trust_history` | `trust_scores: current-state` | `test_the_kinds_that_a_reader_decided`, `test_a_named_history_is_one_of_the_same_module` |
| M12 | `docs/development/store-baseline.yaml` | `clinical_notes: history` | `clinical_notes: history with removals` | `test_a_set_text_says_what_the_statements_do` |
| M13 | `docs/development/store-baseline.yaml` | `order_flags: current-state` | `order_flags: ''` | `test_every_table_has_a_kind` |
| M14 | `src/probos/cognitive/clinical_audit_store.py` | `"INSERT INTO clinical_audit "` | `"INSERT OR REPLACE INTO clinical_audit "` | `test_the_kind_of_a_table_agrees_with_its_statements` |
| M15 | `src/probos/threads/storage_declarations.py` | `("chat_thread_messages", "history",` | `("chat_thread_messages", "current-state",` | `test_the_kinds_that_a_reader_decided` |
| M16 | `src/probos/execution/storage_declarations.py` | `("effect_operations", "current-state", "From effect_transitions."),` | `("effect_operations", "current-state", "From effect_attempts."),` | `test_the_kinds_that_a_reader_decided`, `test_a_named_history_is_one_of_the_same_module` |
| M17 | `src/probos/storage_declarations.py` | `("crew_model_checks", "current-state", "No history is named."),` | `# crew_model_checks` | `test_every_table_has_a_kind`, `test_the_kinds_that_a_reader_decided` |
| M18 | `scripts/check_store_traces.py` | `if not path.exists():` | `if True:` | `test_a_baseline_row_gives_its_table_a_kind`, `test_a_row_that_does_not_match_is_reported`, `test_a_baseline_that_cannot_be_read_ends_the_run`, `test_a_folder_in_the_place_of_the_baseline_is_refused`, `test_a_baseline_that_the_disk_refuses_ends_the_run`, `test_every_table_has_a_kind`, `test_the_kinds_that_a_reader_decided`, `test_a_named_history_is_one_of_the_same_module` |
| M19 | `scripts/check_store_registry.py` | `if key.value in seen:` | `if False:` | `test_a_name_given_twice_fails_the_registry_check` (`table`), `test_the_update_leaves_a_baseline_without_a_document` (`key-twice`), `test_a_baseline_that_cannot_be_read_ends_the_run` (`key-twice`) |
| M20 | `scripts/check_store_registry.py` | `tables = raw.get("tables")` | `tables = raw.get("tables") or {}` | `test_a_row_without_a_kind_fails_the_registry_check` (`empty-list`, `null-tables`) |
| M21 | `scripts/check_store_traces.py` | `except (OSError, UnicodeDecodeError) as exc:` | `except ZeroDivisionError as exc:` | `test_a_baseline_that_cannot_be_read_ends_the_run` (`no-utf-8`), `test_a_baseline_that_the_disk_refuses_ends_the_run` |
| M22 | `scripts/check_store_registry.py` | `if document is None and baseline_path.is_file():` | `if False:` | `test_the_update_leaves_a_baseline_without_a_document` |
| M23 | `docs/development/store-baseline.yaml` | `entities_fts: current-state` | `entities_fts: history` | `test_the_kind_of_a_table_agrees_with_its_statements`, `test_the_kinds_that_a_reader_decided` |
| M24 | `scripts/check_store_registry.py` | `if not isinstance(key, yaml.ScalarNode) or key.tag != self.DEFAULT_SCALAR_TAG:` | `if False:` | `test_a_name_given_twice_fails_the_registry_check` (`merge-key`), `test_the_update_leaves_a_baseline_without_a_document` (`merge-key`), `test_a_baseline_that_cannot_be_read_ends_the_run` (`merge-key`) |
| M25 | `scripts/check_store_traces.py` | `path.exists()` | `path.is_file()` | `test_a_folder_in_the_place_of_the_baseline_is_refused`, `test_a_baseline_that_the_disk_refuses_ends_the_run` (`exists`) |
| control | `scripts/check_store_traces.py` | `and note each row that does not match the code (AD-1455).` | `and note each row that the code does not match (AD-1455).` | `none` |

Twenty-five mutants and the control; no two share an Old text (M6 and M7 overlap in one line, as M18 and M25 do, and each runs alone). In M25 the case `exists` is red because the double then refuses a call that is no longer made. **M14 is the one that shows what the kinds buy:** it changes a file that this slice does not touch. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the two scripts, the baseline, the eight declaration modules, `src/probos/storage/declarations.py` (the small trees copy it), `src/probos/cognitive/clinical_audit_store.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the registry | `test_ad1455_each_table_has_a_kind`, `test_ad1452_store_trace_reading`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry` |
| G2 the tests that read a declaration or the baseline | `test_ad1192_owned_steps_store`, `test_ad1196_did_key_binding`, `test_ad1197_envelope_wiring`, `test_ad1206_issue_filing_store`, `test_ad1287_profile_qualification_store`, `test_ad1299_s1b_repair_evidence_store`, `test_ad1315_protected_execution_authority`, `test_ad1325_boundaries`, `test_ad1326_procedure_ledger`, `test_ad1328_s2b_seam_and_wiring`, `test_ad1340_s1_restore_reset`, `test_ad1346_admission_shadow_boot`, `test_ad1346_admission_shadow_store`, `test_ad1451_continuity_checks`, `test_bf906_acm_commissioning` |
| G3 the gate's steps and the databases it names | `test_run_test_gate`, `test_ad1265_backup_coverage`, `test_ad1195_eventlog_pair_freeze` |
| G4 the tests that read a changed file as text or as a tree | `test_ad1287_slot_qualification`, `test_ad1374_s2b_session_trace`, `test_ad1346_admission_service`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_file_write_census` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** By name and by path: Grep over the tests of AD-1451's candidate for `STORE_DECLARATIONS`, `load_default_store_registry`, `storage_declarations`, `check_store_registry` and `check_store_traces`, and over the base for `store-baseline`, `undeclared_stores` and `check_store_registry`. The 20 test files that it found are in G1 to G4, with AD-1452's new one from its contract. The other files of G3 and G4, and G5, are those of AD-1452's groups.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the report is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) Each of the 23 kinds of group C agrees with the table's schema and with each statement that adds or removes its rows. (b) Each of the seven `From` names a table that gets a row where the code changes the first one. (c) No text claims more than section 2.2 says. (d) The registry check refuses a blank, a null, a list and an unknown text, and its output and exit code are the same for each tree with kinds. (e) `--update-baseline` loses no kind of a table that is still there, none moves to another module, and a file that does not parse or is no mapping stays as it is (a mapping whose rows have another shape is written again, as before). (f) D-1 has the modules, tables and review block of the old file. (g) `SHADOW` is True, and `scripts/run_test_gate.py` is not in the diff. (h) The report's rows of changes are those of before and the ten that section 3 names. (i) No other test compares a whole declaration, baseline or report that this slice changes. (j) Nothing in `src/` changes but `table_records` and the comment of S-11.1. (k) A key given twice in a mapping of the baseline, and a key that is no text, the merge key among them, are refused by both scripts before a kind is read, and a second row for a module by the registry. (l) An empty list, a null and a missing `tables` are `baseline-schema` errors. (m) A baseline that is no UTF-8, or that the disk refuses when it is looked for or read, or a folder in its place, ends the scan with 2 and writes no report. (n) Neither the report nor the comment above `RECORD_KINDS` says that a current state is updated in place. (o) No text says that a REPLACE proves a rewritten row; each of the 20 tables of section 13 has a key that its REPLACE gives, and `entities_fts` has none.

## 8. Pull request paragraph

> **Every table has a kind, and the baseline of undeclared stores holds theirs.** Issue #2327 asks that each table in production code is declared as a history, a current state or a working record. 133 tables had no kind.
>
> The tables of stores with a declaration get theirs there. The 44 modules without one get theirs in `store-baseline.yaml`, the list that the store registry already keeps. A row still goes when its store is declared. `--update-baseline` keeps the kinds that the rows give and gives a new table a blank, and a blank fails the registry step of the gate. So does a table that stands twice in a row, or a merge key. A file that does not parse or is no mapping is left as it is by the update.
>
> A kind rests on the SQL: a test holds that a table with an UPDATE, a REPLACE or an upsert is not called a history, and that one which no statement changes is a history. The 23 tables that only lose rows, and one text index whose REPLACE adds rows, were decided by reading. What a declaration says beside the kind is one of a few set texts, so that it claims no more than the code shows.
>
> Seven histories also lose rows, by retention, by an erase or with the thing they belong to. The trace report lists those statements now, and the last slice has to answer each. Until then the scan stays in shadow: its findings fail nothing. Two older tests that compare a whole declaration gain the new records, and three of the registry's own tests use the new form of a row.
>
> Nothing changes while the ship runs.
>
> AD-1455, slice 3 of #2327. Refs #2327.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice 3 is merged** by pull request [number], merge commit [commit] (AD-1455). This issue stays open. **The plan is shorter than it was:** four slices and not six, because the kinds of stores without a declaration went into the registry's baseline, and no declaration had to be written for each.
>
> **The kinds.** Of [read from R2] tables, [read from R2] have a kind and [read from R2] have none. A test holds that from now on, so a new table without a kind fails the build. Where a statement decides the kind, a test compares the two; for 23 tables that only lose rows, and for one text index, it was decided by reading.
>
> **What the kinds show.** Changes of a history: [read from R2], up from 17. The new ones are removals from seven tables: the record of episode accesses, the accesses to archived episodes, chat messages, booking journals and timestamps, artifacts and the Ship's Archive. A kind approves none of them.
>
> **What it does not say.** "No history is named" means that nobody named one, for most of the tables that are a current state. It does not mean that somebody looked and found none.
>
> **Against "Done when":** the first line is met, the second since slice 1. The other three are slice 4.
>
> **Next:** slice 4, the last: the three residual limits of the scan (R6 to R8 of AD-1452 on #2333), an answer for each change of a history, and then the check fails the build.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** Both are limits of a check and not of the ship. R1 takes an injected fault, and R2 makes a rule stricter than it has to be. Neither is a regression of a kind that is declared, and neither has to be done before slice 4. The ten removals of section 3 are not listed: slice 4 answers or files each.

```markdown
## From AD-1455 (#2327, every table has a kind)

- [ ] **R1, P3, injected only, by reading only: words that are no statement can pass for the insert of a history.** In `tests/test_ad1455_each_table_has_a_kind.py`, `test_a_set_text_says_what_the_statements_do` looks for `INTO` and the name of the table in the joined text of each `.py` file under `src/` (search `_SRC.rglob`). A comment, a docstring or a file that git does not track can satisfy it, so "Rows are added" could stay on a table that nothing writes. Reach: a history whose only insert is removed while such words stay. Each of the 29 histories that the test was written for has an insert today. Smallest repair: take the inserts from the strings that `_statements` of `scripts/check_store_traces.py` reads in tracked source, with the table's own module first as in `_homes`. Case: a small tree where the one insert of a history stands in a comment; the check names the table.
- [ ] **R2, P3, ordinary reach, by reading only: the trace scan takes each REPLACE for a change of a row.** In `scripts/check_store_traces.py`, `_CHANGES` has the verb `replace` for `INSERT OR REPLACE` and `REPLACE INTO` (search `"replace", re.compile`) and does not look at the keys of the table. Into a table without a unique key it adds a row. Reach: one table today, `entities_fts` in `src/probos/knowledge/semantic_store.py`, an FTS5 index whose insert gives no rowid. The error is on the safe side: a table that is only added to is refused as a history and shows a change, and no real change is missed. Smallest repair: none is needed while the writer of a history can use a plain INSERT; else read from the `CREATE` text whether the table has a PRIMARY KEY or UNIQUE, or for FTS5 whether the insert gives the rowid. Then `entities_fts` has no change, and two things need an answer in the same commit: `test_the_kind_of_a_table_agrees_with_its_statements` refuses a current state without a change, and the kind of the table. Case: the same REPLACE into a table with a key and into an FTS5 table; only the first is a change.
```

**One defect that is no item of this list: the text index of the semantic store grows and keeps old texts. The orchestrator files it as a BF** (two searches of the issues, for `entities_fts` or `SemanticStore` and for a stale index of this store, found none; BF-902, #1579, was the same class for `episode_fts`). P3, ordinary reach, by reading only:

- `insert_entity` in `src/probos/knowledge/semantic_store.py` (search `INSERT OR REPLACE INTO entities_fts`) adds a row at each save, because `id` is `UNINDEXED` and no rowid is given. No statement of `src/` removes one.
- The start of the ship runs it again for each entity: `_initialize_semantic_work_layer` in `src/probos/runtime.py` calls `bootstrap_from_episodic`, and `sync_m365_to_semantic` where a connector is there.
- So the index gets a row more for each such entity at each start. `search` joins on `id`, and can give an entity more than once, or for a text that it no longer has. No call of it on the runtime's store was found in `src/` (pattern `semantic_store.search(`), so the growth is what a running ship has; its size was not measured.
- Smallest repair: remove the rows of the id before the insert, in one transaction, and remove what is there twice at the next start. The kind of the table stays a current state, and is then true in the plain sense.

## 10. Acceptance criteria

**The issue's "Done when" lines:**

- [ ] **Every table in production code appears with a kind, with a test.** Met (T-1: `test_every_table_has_a_kind`), for the tables that the registry's reader finds; it names its own limits in its docstring.
- [ ] **The check runs in shadow and its first report is posted.** Met by AD-1448.
- [ ] **Each finding is filed or declared, and then the check gates the build; a new table without an entry fails; an undeclared `UPDATE` or `DELETE` fails.** Slice 4. A new table without a kind already fails a test and, in a module of the baseline, the registry step.

**This slice:**

- [ ] The four texts are read by both scripts, and anything else fails (T-1: `test_a_baseline_row_gives_its_table_a_kind`, `test_a_row_without_a_kind_fails_the_registry_check`, `test_a_name_given_twice_fails_the_registry_check`).
- [ ] A baseline that cannot be read ends the scan with 2 and no report (T-1: `test_a_baseline_that_cannot_be_read_ends_the_run`, `test_a_folder_in_the_place_of_the_baseline_is_refused`, `test_a_baseline_that_the_disk_refuses_ends_the_run`).
- [ ] The update keeps the kind that a row gives and makes none, and leaves a file that does not parse or is no mapping (T-1: `test_the_update_keeps_a_kind_and_gives_a_new_table_a_blank`, `test_the_update_leaves_a_baseline_without_a_document`; R7).
- [ ] Each kind agrees with the statements (T-1: `test_the_kind_of_a_table_agrees_with_its_statements`, `test_a_set_text_says_what_the_statements_do`; AD-1452: `test_a_history_says_whether_a_statement_changes_it`).
- [ ] The kinds decided by reading are those of section 2.3 (T-1: `test_the_kinds_that_a_reader_decided`, `test_a_named_history_is_one_of_the_same_module`).
- [ ] The whole declarations of AD-1197 and AD-1206 are compared with their records (T-3, T-4).
- [ ] The report's diff is the one that section 3 names.
- [ ] The runs R1 to R7 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eighteen paths: this contract, two under `scripts/`, nine under `src/`, four under `tests/`, two under `docs/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2327 has the comment of section 9 and stays open, #2333 has the block of section 9a, and the defect named there has an issue.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 48 blocks: 46 edit blocks, which is what the script's verdict shows, and 2 trackers (Q-GK1 and Q-GK2; the SEARCH heading of Q-GK2 has words after it). 47 of them have a SEARCH heading; D-1 has none. The edit blocks: 16 in `scripts/` (S-1 ten, S-2 six), 24 in `src/` (S-3 eight, S-4 eight, S-5 two, S-6 to S-11 one each), 1 in `docs/` (D-1, a whole-file replacement, for which the converter needs the worktree at the base), 5 in `tests/` (T-2 three, T-3 one, T-4 one). One new file beside this contract (T-1), which the verdict does not count as an edit block. The labels in order: S-1, S-2, D-1, S-3, S-4, S-5, S-6, S-7, S-8, S-9, S-10, S-11, T-1, T-2, T-3, T-4.

- **Paths:** eighteen in C1, four in C2, twenty-two in all. C1 is this contract; `scripts/check_store_registry.py`, `scripts/check_store_traces.py`; nine under `src/probos/`: `storage_declarations.py` and the file of that name in `cognitive/`, `execution/`, `substrate/`, `admission/`, `security/`, `threads/` and `tools/`, and `storage/declarations.py`; `tests/test_ad1455_each_table_has_a_kind.py`, `tests/test_ad1256_store_registry.py`, `tests/test_ad1197_envelope_wiring.py`, `tests/test_ad1206_issue_filing_store.py`; `docs/development/store-baseline.yaml` and `docs/development/store-trace-report.md`.
- **Generated:** in C1 the baseline by `PY scripts/check_store_registry.py --update-baseline` (**no change** after D-1), and the report by `PY scripts/check_store_traces.py --write` after the new file is staged (**it changes**, section 3). In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders 2 in the tracker blocks (`YYYY-MM-DD`, as in the contracts before).
- **Tables:** 133 get a kind: 57 in declarations (44 current states, 5 histories, 8 working records) and 76 in the baseline (52 current states, 24 histories).
- **Tests:** T-1 14 functions, 35 cases (33 red, 2 green on the base); three existing files change, five tests in them, no case more or less; slow 0.
- **Mutants:** 25 (M1 to M25; each anchor is one line or a part of one, and no two share an Old text), control 1. M14 is in a file that C1 does not change; M10 to M13 and M23 are in the baseline. Against candidate r2: M24 and M25 are new, the Old text of M18 changed, and the Red column of M8, M18, M19 and M22 did.
- **Focused groups:** 6 (G1 to G6), with 4, 15, 3, 6, 8 and 1 files.
- **Items for #2333:** 2 (R1 and R2 of section 9a), and one BF to file.

**Batching:** after AD-1451 and AD-1452, in the same gate or a later one. An item that adds a table, or changes SQL or a declaration, in the same batch runs both generators again after it.

## 11. What this does not change

Any store, table, trigger, query, retention or setting; the 56 kinds and bases that exist; the modules and tables on the baseline and its review block; the registry's rules for declarations and its output for a tree that passes; the steps of the gate; `SHADOW`; the erase (AD-754); criticality, retention, backup and restore as records that nothing reads; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves (`yaml` is a dependency of the registry script already). `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`, tree `401e887464a69797a458a9bc7e96dd2084570f6f`)

`git rev-parse` of the commit's tree gave the tree above. Read in the work tree of that commit (`G:\tmp\wt-batch2`), and for the code that will stand under this slice in candidate r2 of AD-1452 (`G:\tmp\bld-ad1452b`) and candidate r2 of AD-1451 (`G:\tmp\bld-ad1451b`). The final heads of both were not known. **The builder checks each anchor again on the final base.**

| Claim | Evidence (file: search string) |
|---|---|
| 188 tables in 78 modules, 56 with a kind, 132 without, 17 changes of a history, 3 of a table that no code creates | candidate AD-1452, `docs/development/store-trace-report.md`: `## Counts` |
| Of the 132: 22 with no change, 87 updated, 23 with removals only; 76 `not declared`, 56 declared | the same file, "Tables without a kind", each row read: the last column `none`; with `update`, `replace` or `upsert`; `delete` alone. Declared 0, 42, 14; not declared 22, 45, 9. With `crew_model_checks` the 87 are 88, and without `entities_fts` they are the 87 of group B |
| `crew_model_checks` is the 133rd, and is updated | candidate AD-1451, `src/probos/crew_model_records.py`: `UPDATE crew_model_checks SET alerted_at` |
| 44 modules on the baseline | `docs/development/store-baseline.yaml`: `- module:` |
| The generator writes modules and tables only | `scripts/check_store_registry.py`: `list(detected[module])` |
| The model takes three kinds, and a basis that is not blank | `src/probos/storage/declarations.py`: `RECORD_KINDS`, `must be three texts that are not blank` |
| One existing test holds the file to the generator | `tests/test_ad1256_store_registry.py`: `test_update_baseline_is_byte_identical_on_the_committed_tree` |
| The converter and the applier take a whole-file replacement, as one block | the orchestrator's `contract_to_apply_s2h.py`: `whole-file replacement`; used in the contract of BF-1180, `### S-11` |
| The registry step runs in the gate's preflight | `scripts/run_test_gate.py`: `"store-registry"` |
| PyYAML takes a key twice and keeps the last | the installed `yaml/constructor.py`: `mapping[key] = value` |
| PyYAML takes a merge apart before it looks at a key, and not through `construct_mapping` | the same file, `SafeConstructor`: `self.flatten_mapping(value_node)`, `merge.extend(value_node.value)`; the key has the tag `tag:yaml.org,2002:merge` |
| A plain or quoted text key has one tag, and the loader has its name | the installed `yaml` package: `DEFAULT_SCALAR_TAG = 'tag:yaml.org,2002:str'`, in a base class of `SafeLoader` |
| The disk can refuse when a path is looked for, and a folder is no file but exists | the `pathlib.py` of Python 3.12.13, which `pyvenv.cfg` of the venv names: `exists` and `is_file` raise what `_ignore_error` does not take, and that is `_IGNORED_ERRNOS = (ENOENT, ENOTDIR, EBADF, ELOOP)` and some of Windows; `is_file` asks `S_ISREG` |
| "updated in place" defined a current state in two places | `scripts/check_store_traces.py`: `"updated in place, a` in `render`; `src/probos/storage/declarations.py`: the comment above `RECORD_KINDS` |

**The 88 tables of an UPDATE, a REPLACE or an upsert, walked again after review round 1** (candidate r1: the report's column "Changes in code", and Grep over `src/probos` for `REPLACE\s+INTO`, `VIRTUAL\s+TABLE` and each `CREATE TABLE`). 67 have an `update` or an `upsert`: the first sets columns of rows that are there, and SQLite takes the second only with a unique key. **21 have only a `replace`, beside removals. 20 of these have a key whose columns the insert names; `entities_fts` has none.**

| Tables | Key that the REPLACE meets |
|---|---|
| `agent_skills`, `agent_development_goals`; `qualification_records`; `skill_definitions` (`skill_framework.py`) | `PRIMARY KEY (agent_id, skill_id)`, both; `(agent_id, path_id)`; `skill_id` |
| `chat_thread_tombstones` (`threads/__init__.py`), `directives` (`directive_store.py`), `entities` (`knowledge/semantic_store.py`) | `id TEXT PRIMARY KEY`, each |
| `cognitive_skill_catalog` (`cognitive/skill_catalog.py`); `schema_versions` (`cognitive/schema_versions.py`); `service_profiles` (`service_profile.py`) | `name`; `migration_id`; `domain` |
| `crew_profiles` (`crew_profile.py`), `working_memory` (`cognitive/working_memory_store.py`) | `agent_id`, both |
| `dream_step10_rejections` (`knowledge/rejection_cache.py`) | `PRIMARY KEY (source_id, target_id)` |
| `foreign_birth_certificates`; `foreign_chains`; `slot_mappings`; `transfer_certificates` (`identity.py`) | `agent_uuid`; `origin_ship_did`; `slot_id`; `certificate_hash TEXT UNIQUE NOT NULL` |
| `scenario_gap_links` (`holodeck/scenarios.py`); `team_simulation_records`; `team_simulation_debriefs` (`holodeck/team_simulations.py`) | `gap_id`; `simulation_id`; `debrief_id` |
| **`entities_fts`** (`knowledge/semantic_store.py`) | **none:** `USING fts5(` with `id UNINDEXED`, and the insert names `(id, content, payload)` and no rowid |

`src/` creates two virtual tables, `entities_fts` and `episode_fts`. The second has no REPLACE, and is in group C.

**Group C, each statement read in the candidate of AD-1452:**

| Table | What adds and what removes rows (file: search string) | Kind |
|---|---|---|
| `episode_access_log` | one row with a time for each access; by age and with its episode. `cognitive/activation_tracker.py`: `DELETE FROM episode_access_log` | history with removals |
| `archive_access` | one row with a time for each access; with the erase of its episode. `cognitive/episode_archive.py`: `DELETE FROM archive_access` | history with removals |
| `chat_thread_messages` | one row for each message; with its thread. `threads/__init__.py`: `DELETE FROM chat_thread_messages` | history with removals |
| `booking_timestamps`, `booking_journals` | one row for each status or journal entry; with their work item. `workforce.py`: `DELETE FROM booking_timestamps`, `DELETE FROM booking_journals` | history with removals |
| `artifacts` | a row with a version and a time, which can name the one it supersedes; by id. `artifacts/__init__.py`: `DELETE FROM artifacts` | history with removals |
| `archive` | one row for each entry; the Captain's erase, which writes a marker to `archive_erasures` first. `knowledge/archive_store.py`: `_ERASURE_MARKER_SQL` | history with removals |
| `assignment_members` | the members now; leaving removes the row. `assignment.py`: `DELETE FROM assignment_members` | current-state |
| `procedure_lineage_parents` | the parents of a procedure that is there; with it. `cognitive/procedure_store.py`: `DELETE FROM procedure_lineage_parents` | current-state |
| `hebbian_weights` | the whole table is removed and written again at a save. `mesh/routing.py`: `DELETE FROM hebbian_weights` | current-state |
| `paired_users`, `pending_pairings` | who is paired and what waits; removed when that ends. `security/pairing/store.py`: `DELETE FROM pa`, `DELETE FROM pending_pairings` | current-state |
| `vision_observations` | the newest rows of each agent, up to a capacity. `perception/wm_store.py`: `LIMIT -1 OFFSET` | current-state |
| `episode_participants`, `episode_fts` | an index of the episodes that are there; with them. `cognitive/participant_index.py`: `DELETE FROM episode_participants`; `cognitive/episodic.py`: `DELETE FROM episode_fts`; its declaration: `there is no rebuild entry point` | current-state |
| the four samples of the admission store | a write keeps the newest rows by `seq`. `admission/store.py`: `_TRIM_SAMPLES`, `_TRIM_DISAGREEMENTS`, `_TRIM_TICKET_SAMPLES`, `_TRIM_TICKET_MISSING` | working-record |
| the four shadow events | a write removes the rows before a time. `cognitive/belief_shadow_store.py`: `_PRUNE`; `cognitive/deliberation_shadow_store.py`: `_PRUNE`, `_RETRACTION_PRUNE`, `_INDEPENDENCE_PRUNE`; and the retention notes of both declarations | working-record |

**The seven `From`:**

| Table | Where a row of the history is written with a change |
|---|---|
| `lifecycle` | `acm.py`: `UPDATE lifecycle SET`, and then the `INSERT INTO lifecycle_transitions` of the same unit |
| `effect_operations`, `effect_attempts` | `execution/authority.py`: each of the 8 and 3 `UPDATE` of them is followed by `_insert_effect_transition` |
| `completion_calibration_stats` | `economic_calibration.py`: `_increment_stats` has one caller, `record_completion`, after the `INSERT INTO completion_calibration_outcomes` |
| `bookings` | `workforce.py`: each of the 9 `UPDATE bookings SET status` is followed by `_record_timestamp` |
| `command_approvals` | `execution/command_approvals.py`: `SET uses = uses + 1`, and the `INSERT INTO command_approval_uses` of the same transaction. Its state has no row there |
| `trust_scores` | `consensus/trust.py`: `no score is saved without the rows that lead to it`, and `_INSERT_HISTORY` in the same transaction as the score |

## 14. Absence Verified (2027-01-01)

```
CLAIM: no other test compares a whole store declaration
RUN:   Grep, tests of candidate AD-1451, pattern: declaration\w*\.to_dict; asdict( of a declaration, an item or a match;
       StoreDeclaration(
FOUND: declaration.to_dict() == in AD-1196, AD-1197 and AD-1206; a payload of a test's own declaration in AD-1256; the
       asdict( hits are results of tools
HOLDS: yes; G2 runs all three files

CLAIM: the readers of store-baseline.yaml are the ones listed here (run again after review round 1, which found that the
       first draft named AD-1256 alone)
RUN:   Grep over src, tests, scripts, docs and .github of candidate r1, pattern: store-baseline|baseline_rows|
       baseline_record|baseline_kinds|update-baseline|load_baseline|undeclared_stores; each file with a hit looked at;
       then check_store_registry over the whole tree without prompts/
FOUND: scripts/check_store_registry.py (reads, checks and renders it)
       scripts/check_store_traces.py (S-2.4: the kinds)
       tests/test_ad1256_store_registry.py (the committed file by load_baseline, baseline_rows, render_baseline, check)
       tests/test_bf906_acm_commissioning.py (the committed file by yaml.safe_load: the list and the absence of
       probos.acm; it does not look at `tables`, so the new form does not reach it)
       tests/test_ad1448_store_trace_report.py, tests/test_ad1452_store_trace_reading.py (a small baseline of their own,
       without rows) and T-1 (its own small ones)
       no reader: the head of the file itself and docs/development/store-trace-report.md name it
       another baseline: scripts/check_architecture_principles.py, check_config_facade.py, check_config_profiles.py and
       check_dormant_classes.py, with their tests, their files and engineering-principles.md
       the script and not the file: scripts/run_test_gate.py, src/probos/storage/registry.py and
       src/probos/cognitive/profile_qualification_store.py (words in a docstring and a comment), and the tests of
       AD-1197, AD-1287 and the gate
       .github: no hit
HOLDS: yes; each test that reads the committed file is in G1 or G2

CLAIM: no foreign key removes or changes rows
RUN:   Grep, src/probos of candidate AD-1452, pattern: ON DELETE|FOREIGN KEY|REFERENCES
FOUND: no ON DELETE
HOLDS: yes, so no kind rests on a removal that the scan cannot see in this way

CLAIM: each history of this slice has a statement that adds rows
RUN:   Grep, src/probos, pattern: INTO and each of the 29 names
FOUND: at least one for each
HOLDS: yes; T-1 holds it from now on

CLAIM: no table of the 133 is named twice, in a declaration and in the baseline
RUN:   the 57 rows of the report that name a store (and crew_model_checks) against the 76 of the baseline
FOUND: no name in both
HOLDS: yes; the registry refuses a row of a declared module

CLAIM: no statement removes or updates a row of entities_fts
RUN:   Grep, src/probos of candidate r1, pattern: fts (files), and semantic_store.py read whole
FOUND: in semantic_store.py its creation, one insert, and the join and MATCH of search; the other files that deal with
       an FTS5 table name episode_fts
HOLDS: yes, as the reviewer's own search by name did

CLAIM: the committed baseline has no merge key, anchor or alias
RUN:   Grep, docs/development/store-baseline.yaml of candidate r2, pattern: << and a value or an entry that starts with
       & or *
FOUND: no match
HOLDS: yes, as the reviewer found

CLAIM: no test holds the old words of a current state or the old message of load_baseline
RUN:   Grep over tests, scripts, src, docs, config and .github of candidate r2, pattern: current.state.{0,40}in place|
       does not exist; generate it; and "in place" over the tests of AD-1197, AD-1256, AD-1448, AD-1452 and AD-1455
FOUND: the renderer's line (pattern "updated in place"), the report's line 5 and the comment in storage/declarations.py,
       which change; two rows of docs/development/ship-ledger.md that speak of lifecycle and trust_scores, which are
       updated in place; the basis of a channel; the message in load_baseline and one of
       check_architecture_principles.py; in the tests one note of the envelope store (AD-1197)
HOLDS: yes

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py; git log --all --grep=AD-1455
FOUND: CEILING AD-1454, NEXT AD-1455; no commit
HOLDS: yes
```

**Not verified:** I ran nothing. That the generator leaves D-1 as it is rests on the runs of R7 on candidates r1 and r2; S-1.8 to S-1.10 change how the file is read and not how it is rendered, and R7 is run again. The 87 tables of group B were placed by the scan's verbs, and 20 of them by their keys too, and not by a reader of each writer, so `No history is named` on them means just that; if one of them has a history, a later change can name it. Of the 22 without a change, what one row is was not read and is not said. The time that the scan needs for the baseline is not measured.

**Existing names that hold one of the letter groups this contract avoids:** `CaptureFixture` (pytest's type, in T-1), and no other.

## 15. Prior Art and Blind Spots

**Inside.** AD-1256 (the registry and its baseline), AD-1448 and AD-1452 (the kinds and the scan), `docs/development/deterministic-ship.md` (invariant 4) and `docs/development/ship-ledger.md` (its inventory names the redaction of the assistant's audit log, which is why that table is a current state here).

**Outside.** No web search was made: this declares this repository's own tables.

**Blind spots, and what was decided:**

- **A kind can become a stamp.** A reader could take "current-state" for "somebody decided that no history is needed". The report, the decision and the comment on the issue each say that it is not so.
- **A new table gets a kind by copying a neighbour.** For a table with an UPDATE, a REPLACE or an upsert a test refuses a history, and for one that no statement changes it refuses anything else. For one that only loses rows, a reader has to look.
- **A store that gets a declaration can lose the kinds of its row.** The row goes, and `test_every_table_has_a_kind` fails until the declaration has them.
- **A table could be written by code outside `src/`.** The report says that it does not look there; considered, deferred.
- **The set texts stand in two places:** in the registry script and, as literals, in the declarations. The reader of declarations takes literals only. T-1 compares both with its own.
