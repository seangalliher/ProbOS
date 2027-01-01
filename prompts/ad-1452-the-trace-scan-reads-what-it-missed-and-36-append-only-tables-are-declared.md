# AD-1452: the trace scan reads what it missed, and 36 append-only tables are declared as histories

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect`, 2027-01-01, after review rounds 1 and 2
**Status:** drafted and revised by reading. I ran no test and no script of the scan: expected results, red cases and report counts come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2327. **This change does not end it:** it is slice 2 of six (section 2.1).
**Dependencies:** AD-1448 and AD-1450, both in the base. AD-1451 may be under it or not (section 3). **Read at:** commit `85899ddd860862553e97f62d426b3ca4b2dc986c`, the parent of candidate r1. **Base of candidates r2 and r3:** commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`; the two do not differ under `scripts/`, `src/` and `tests/` (section 13). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** AD-1452, given by the orchestrator (AD-1451 is the highest in use; section 14).
**Kind:** one slice. Two changed scripts, five changed declaration modules, one changed and one new test file, one generated document. No setting, dependency, table, query or trigger. **Size:** 32 edit blocks, 2 tracker blocks, 1 new file (16 test functions, 59 cases).

Design: holds: the repair stays inside the scan that AD-1448 made, and the declarations use its field as it is; the scan stays in shadow, and nothing that the ship does changes.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The scan of AD-1448 has two limits that its contract wrote down (section 9a there, R1 and R2). Some forms of SQL change a table and the scan neither reports nor lists them. And source that cannot be read counts as source without findings: a wrong `--src-root` or a damaged file gives exit 0 and a report of too little. While both stand, "no statement changes this table" is not a statement that a declaration can rest on, and no check can gate.

168 tables have no kind. For 36 of them, in 14 stores that have a declaration, the report lists no change at all.

## 2. Decisions

### 2.1 The slices of what is left of #2327

| Slice | Scope | "Done when" lines it meets | Shown by |
|---|---|---|---|
| **2, this one (AD-1452)** | R1 and R2 of the scan; the 36 tables of declared stores that no statement changes | the first, in part (56 of 188 tables) | T-1 |
| 3 | The kinds of the other 56 tables of declared stores (`crew_model_records` is one), and of `crew_model_checks` when AD-1451 is in. Each basis needs its writers read | the first, in part | the same tests, and a list as in `test_the_epics_tables_are_declared` |
| 4 | Declarations and kinds for the modules on the baseline that hold identity, trust, knowledge, security, routing, federation and cognition: 48 tables in 24 modules | the first, in part | the baseline loses those rows |
| 5 | The same for the other 28 tables in 20 modules (grants, permits, skills, tasks, tools, rooms of practice). The baseline is empty | **the first, whole:** a test that `bare_tables` of the committed tree is empty | that test |
| 6 | `declared_changes` on the declaration: table, verb, place and reason; an answer for each change of a history and of a table that no code creates; the one table in a variable; the variable case becomes a finding class; the record rules mirrored in `declaration_schema_errors`; **before the switch, R6 to R8 of section 9a**; `SHADOW = False`; a test that `main([])` over the committed tree returns 0 | **the third, the fourth and the fifth. It ends the issue** | planted trees with a new table and with an undeclared `UPDATE` and `DELETE`, each exit 1, and the test over the committed tree |

The second line (the shadow report posted on the issue) is met by AD-1448.

**Why this order.** The repair comes first because slice 2's own declarations rest on what the scan sees. Then come kinds that a test can hold (this slice), kinds that only reading can hold (3), and stores that also need an owner, a retention and a backup disposition (4, 5). The gate is last, when its counts can be zero.

**What slice 6 needs of the gate: nothing.** The broad gate and CI run the tests, so a test that runs the script over the committed tree fails the build. A step in the gate's preflight would fail sooner and pay for the scan a second time. I recommend the test and no change of `scripts/run_test_gate.py`. If a selected gate (AD-1391) is in use by then, that test belongs to the files that it always runs.

**Two stores of slices 4 and 5 need no declaration of their own.** `probos.identity` writes to `identity.db` and `probos.fault_report` to `fault_reports.db`, and both paths are declared already; the registry refuses a path that is claimed twice (`declaration-duplicate-path`). They become companions.

### 2.2 Why these 36 tables and not all 92

92 tables are in stores with a declaration. 36 have no change in the report and 56 have. The two groups need different evidence:

- **For the 36, the scan is the evidence of one half of the basis:** that no statement it can read changes or removes a row. A test holds that half in both directions, so a later `UPDATE` or `DELETE` in a form that the scan reads fails on the day it is written. **The other half, what one row is, needs a reader of each statement that writes the table and of its callers.** Review round 1 found two bases where that reading was missing, and round 2 one that said more than its writer does. All 36 were read again after each round (section 13).
- **For the 56, the basis also says what each change means,** and no test can hold that. Slice 1 had 20 such tables and three review rounds.

Put together they would fit a gate. They would not fit one review. The price of the split is that a store such as `acm.db` is declared in two passes; each pass reads other statements.

### 2.3 The repaired scan

| What R1 named | Now |
|---|---|
| (a) `/* */` comments; `--` and `;` inside a quoted text | One pass takes out both sorts of comment and knows quoted texts, where a `;` parts nothing and a `--` starts nothing |
| (b) `%(name)s`, other forms than `%s`, `.format` fields with a conversion, a format or an index | The ten forms of T-1 count as gaps, also in a named constant that is filled in elsewhere. A table in a gap is listed as unseen. A gap that holds a comment sign outside brackets is still missed (R6 of section 9a) |
| (c) INSERT OR IGNORE, OR ABORT, OR FAIL, OR ROLLBACK with DO UPDATE | Read as an upsert |
| (c) An UPDATE with an alias after AS, INDEXED BY, NOT INDEXED | Read |
| (c) A database in front, a quoted name with a space or another sign | The database is passed over; the name is read to its end quote, with each sign in it |
| (d) A trigger whose name is quoted | Read |
| (e) A change put together from parts of words | Read when the parts are one expression: the word filter over the source is gone, and each module that the registry's reader took is parsed. Cost: the modules that the filter left out are parsed a second time; not measured |

**R1 is repaired for the forms that the tests name, and not as a whole.**

Beyond R1, **a change after WITH is read,** because the fifth "Done when" line would have a hole there. What stands in front of a verb is passed over: gaps, and WITH up to the first verb that is a word of its own. SQLite takes only a SELECT inside a WITH, so that verb is the statement's. The first text that merely looks like a verb need not be: candidate r2 took it, and so read `:delete` as a removal and lost the UPDATE after `(SELECT :update)` (review round 2, N1).

**Where a word begins and ends (N1).** `\b` knows letters, digits and `_`. A name in SQL can also hold `$`, and the name of a parameter follows `:`, `@` or `$`. So `_WORD_STARTS` refuses a word right after any of these signs, and `_WORD_ENDS` refuses one that goes on with a letter, a digit, `_` or `$`. After a verb the rule is stricter: a space has to follow, as in each pattern of `_CHANGES`, so a name such as `update{}` is no verb either. A gap that touches the front of a verb stays a gap, as at the start of a statement.

The patterns that look for a verb or another word of a statement, one by one:

| Pattern | Can the same fault occur? | Done |
|---|---|---|
| `_WITH` | yes, at both ends | both ends changed (`after-with-and-parameter`, `after-with-and-named-parameter`, `after-with-and-dollar`, `dollar-in-a-name`, `parameter-after-with`) |
| `_TRIGGER`, its BEGIN | yes: a column `begin$at` or `soft$begin` in the WHEN; the base has it too | both ends changed (a test of its own) |
| the upsert, its DO UPDATE | yes, at the end: `SELECT :do update$mark`; the base has it too. Not at the front: UPDATE is reserved, so as a whole word it follows only the DO of an upsert | the end changed (`do-update-in-a-name`) |
| `_LEAD`, its `WITH\b` | no: it is looked for at the start of a statement only, and no statement starts with a name | left |
| the verbs of `_CHANGES` | no: each is matched at the start of what `_LEAD` leaves, and needs a space after it | left |
| `SET\b` of the UPDATE | no: it is matched right after the table, the alias and the index words | left |

A column whose whole name is `begin` still passes for the BEGIN of a trigger, as on the base. SQLite takes that name without quotes; `src/` has no such column (section 14), and the report's list names it.

**Words are looked for in a covered copy (review round 1, finding 2).** Candidate r1 protected a quoted text from the split and still searched it for DO UPDATE, for a trigger's BEGIN and for a verb after WITH, so a plain append could be reported as a change. Now `_readings` gives two texts of one length: the statement, and a copy in which each sign between quotes is an `x`. The split at `;` and each pattern work on the copy; a name is read from the statement at the same place. So:

- a quoted name still ends at its end quote, and keeps a `;` that it holds, because no text is rewritten any more;
- a name in a gap is `{}` in both, so the list of what is unseen works as before;
- `_covered` is made from `_plain`, which is what keeps the two of one length. The gaps are found once, in the statement, and cut from both at the same places, because a gap can hold a quote.

The statement about a constant that stands alone stays as it is: nothing receives it.

**What the scan still cannot see** is in the report, as far as it is known: S-2.14 drops the repaired rows and adds those that were not written down. `src/` holds no `+=` of a SET or a table, no SET in a variable and no alias without AS, by search (section 14).

### 2.4 Source that cannot be read ends the run with 2

`SymbolIndex` of the registry script keeps the files that it could not read or parse, each with its reason. The scan adds the errors of both declaration readers, and the case that no module was read at all. If there is one, `main` prints them, shows no counts, writes no report and returns 2, with `SHADOW` on and off. The scan still goes through what it could read before `main` refuses; only its counts are held back.

**An empty list is no proof that the whole source was read (review round 1, finding 4).** R2 is repaired for the seven cases of T-1. Three things leave no entry: a tracked file that is missing from the disk; a member of `DECLARATION_MODULES`, or a field of a declaration, that is no literal; and the statements of a `.sql` file, of which the registry takes the tables only. Each takes an injected fault. They are in the report's own list (S-2.14), and R7 and R8 of section 9a, for slice 6. **For the last one a line of T-1 is enough today:** it asserts that `src/` holds no `.sql` file, which is stronger than AD-1256's test of detected stores and changes no other file.

**This differs from R2's sketch in one point:** the report does not list them, because no report is written. A test over the committed tree holds that its list is empty.

**The registry check is the same as before:** it still passes over such a file and leaves it to the `compile` step. The script of a preflight step gets one field and one line, and no output, rule or exit code.

### 2.5 What a kind means for a table that is updated in place and keeps no history

**Decided here, under the orchestrator's delegated authority** (it can be taken back, weakens no control and changes no data): memberships, votes, channel archiving, thread flags and restrictions stay declared as AD-1448 declared them, as a current state with "No history". **The declaration records what the code does. It is no approval that it should stay so.** Those that lose a trace which the issue's principle wants are items of #2333 (section 9a), with the evidence. No history is built here. The same rule holds for slices 3 to 5.

### 2.6 What a basis of this slice says

Each of the 36 is a `history`. Its basis says what one row is, and holds the words "No SQL statement changes or removes one". Ten tables also refuse a change by trigger, and say "and triggers refuse it". Both are plain words that the tests read. A reset of the whole file is said once, above the list in the report.

**"One row for each" says what a row is, and not that each such thing has one.** Several writers log a failed write and go on (the eviction audit, the drift check, the session trace). S-2.13 says so above the list, for AD-1448's bases too.

**What a basis needs:** the table's schema, each statement that writes it, and the callers that decide when it runs. The scan shows none of that.

Two bases name a migration: the value resolutions and the spends of the calibration are copied to a table of the new layout, and the old copy is dropped. The scan shows those two `DROP TABLE` statements under "a table that no code creates", and slice 6 answers them.

### 2.7 Why edit blocks and no table of rows

Each store gets one block: an anchor of one or two lines at the end of its declaration, and the new `table_records` after it. That is 14 blocks for 36 tables. A generated file or a table of rows outside the modules would be a second place for what a declaration says, which the issue rules out. The registry's reader also takes literals only.

### 2.8 Rejected, each heavier than this slice needs

- A SQL parser: a dependency, for what three patterns and one pass do.
- `string.Formatter` and the rules of `%` in full: the scan needs to know that there is a gap, not what fills it.
- A second search for quotes after the gaps are filled, in place of cutting both texts at once: a gap that holds one quote would turn inside and outside around for the rest of the statement.
- Counting brackets to find the verb after WITH: SQLite has no change inside a WITH to tell apart.
- Hiding `table_records` from `to_dict()` so that AD-1196's test stays as it is: a serialized declaration would leave out a field that it has.
- A copy of the registry's file listing inside the scan, so that the registry script stays untouched: two listings could disagree.
- `declared_changes` now: it answers findings, and the 36 tables have none.
- The record rules in `declaration_schema_errors` now: they change what a preflight step refuses, and `found.mismatches == []` holds the committed tree until slice 6.
- A test that only new findings fail (a second baseline): it would freeze the 132 tables that slices 3 to 5 declare.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-7, T-1, T-2 and the generated report, subject `AD-1452: the trace scan reads what it missed, and 36 append-only tables are declared (#2327)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2327.`

**Generated document of C1:** `docs/development/store-trace-report.md`. **Order:** apply the blocks, stage the new files, then `PY scripts/check_store_traces.py --write`, then stage the report. Its diff by reading, and nothing else in it is expected:

- 36 rows move from "Tables without a kind" to "Tables with a kind";
- in the counts, "tables with a kind" goes up by 36 and "tables without a kind" down by 36. With the base of the header that is 56 and 132 of 188; with AD-1451 under it, 56 and 133 of 189;
- the list of what is not seen changes as S-2.14 says, and the text above "Tables with a kind" gains the sentence of S-2.13;
- **no change of a history, no table in a variable and no table that no code creates comes or goes.** One that comes is a form that the old scan missed in `src/`. It goes to the Architect with its row before the review.

`docs/development/store-baseline.yaml` does not change: no store is declared or taken off.

**What AD-1451 can also touch.** Of the files here only `src/probos/storage_declarations.py` and the generated report. Its two blocks there change texts of the `acm.agent-capital` declaration; S-4.3 anchors on the line of its companion module, which AD-1451 leaves alone. Either order applies. The trackers and the ledger pair are rebuilt.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than the one of T-2, that needs a change to pass; any run that would touch the vessel's live data.

### S-1: `scripts/check_store_registry.py` (2 blocks)

S-1.1, the files that were passed over (base `:286`).

SEARCH:
```python
    #: (rule (c)) can be found without threading the path through every caller.
    src_root: Path | None = None
```
REPLACE:
```python
    #: (rule (c)) can be found without threading the path through every caller.
    src_root: Path | None = None
    #: Each file that could not be read or parsed, with its reason. ``check``
    #: leaves them to the ``compile`` phase; ``check_store_traces.py`` refuses a
    #: tree that has one (AD-1452). A tracked file that is missing from the disk
    #: is not listed.
    unread: list[str] = field(default_factory=list)
```

S-1.2, where a file is passed over (base `:358-361`).

SEARCH:
```python
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
```
REPLACE:
```python
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError, OSError) as exc:
            index.unread.append(f"{py_file.as_posix()}: {exc}")
            continue
```

### S-2: `scripts/check_store_traces.py` (15 blocks)

S-2.1, the exit codes in the module's words (base `:8-9`).

SEARCH:
```python
**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.
```
REPLACE:
```python
**It runs in shadow.** A finding changes no exit code while ``SHADOW`` is True. ``--check`` exits 1 for one reason
only: the report no longer matches the tree.

Source that the run finds it cannot read ends it with 2, whatever ``SHADOW`` says: no counts are shown, and no report is
written (AD-1452). What it cannot find out is in ``_unseen_lines``.
```

S-2.2, how a statement is found (base `:21-22`).

SEARCH:
```python
docstring does, is not read. A string is split at ``;`` without its ``--`` comments, and a statement counts when the
text begins with its verb. A trigger's body is read as changes that the trigger makes. What this misses is printed in
```
REPLACE:
```python
docstring does, is not read. Comments are taken out, and a string is split at each ``;`` that is not inside quotes. A
statement counts when the text begins with its verb, or with ``WITH`` and then its verb. Words inside quotes are no words
of a statement. A trigger's body is read as changes that the trigger makes. What this misses is printed in
```

S-2.3, quoted texts, comments and gaps (base `:58-61`).

SEARCH:
```python
#: A module without any of these words holds no change and no call that could make one.
_WORDS = re.compile(r"UPDATE|DELETE|REPLACE|DROP|execute", re.IGNORECASE)
_COMMENT = re.compile(r"--[^\n]*")
_HOLE = re.compile(r"\{[A-Za-z0-9_.]*\}")
```
REPLACE:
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

S-2.4, what stands before a verb, a trigger and a name (base `:62-67`). The `++` lets a name give back no letter: a missing BEGIN or DO UPDATE then costs a few passes over the text and not one for each letter of the name.

SEARCH:
```python
_LEAD = re.compile(r"^(?:\s|\{\})+")
_TRIGGER = re.compile(
    r"CREATE\s+(?:TEMP\s+|TEMPORARY\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?(?P<name>\w+).*?\bBEGIN\b",
    re.IGNORECASE | re.DOTALL,
)
_NAME = r"[\"'`\[]?(?P<table>(?:\{\}|[A-Za-z0-9_])+)"
```
REPLACE:
```python
#: Where a word of SQL begins and ends. A name can hold ``$``, and that of a parameter follows ``:``, ``@`` or ``$``.
_WORD_STARTS = r"(?<![\w$:@])"
_WORD_ENDS = r"(?![\w$])"
#: A verb, and the space that each pattern of ``_CHANGES`` needs after it.
_VERB = r"(?:DELETE|INSERT|UPDATE|REPLACE\s+INTO)\s"
#: SQLite takes only a SELECT inside a WITH, so the first verb that is a word of its own is the statement's.
_WITH = r"(?:WITH\b.*?" + _WORD_STARTS + r"(?=" + _VERB + r"))?"
#: What stands before the verb of a statement.
_LEAD = re.compile(r"^(?:\s|\{\})*" + _WITH, re.IGNORECASE | re.DOTALL)
#: One name, to its end quote if it has one.
_ONE = r"(?:\"(?:[^\"]|\"\")+\"|'(?:[^']|'')+'|`[^`]+`|\[[^\]]+\]|(?:\{\}|[\w$])++)"
#: The table of a statement. A database in front is not the table.
_NAME = r"(?:" + _ONE + r"\s*\.\s*)?(?P<table>" + _ONE + r")"
_OR = r"(?:OR\s+\w+\s+)?"
_ALIAS = r"(?:\s+AS\s+" + _ONE + r")?"
_INDEX = r"(?:\s+INDEXED\s+BY\s+" + _ONE + r")?(?:\s+NOT\s+INDEXED)?"
_TRIGGER = re.compile(
    r"CREATE\s+(?:TEMP\s+|TEMPORARY\s+)?TRIGGER\s+(?:IF\s+NOT\s+EXISTS\s+)?"
    + _NAME + r".*?" + _WORD_STARTS + r"BEGIN" + _WORD_ENDS,
    re.IGNORECASE | re.DOTALL,
)
```

S-2.5, the UPDATE (base `:70`).

SEARCH:
```python
    ("update", re.compile(r"UPDATE\s+(?:OR\s+[A-Za-z]+\s+)?" + _NAME + r"[\"'`\]]?\s+SET\b", re.IGNORECASE)),
```
REPLACE:
```python
    ("update", re.compile(r"UPDATE\s+" + _OR + _NAME + _ALIAS + _INDEX + r"\s+SET\b", re.IGNORECASE)),
```

S-2.6, the upsert (base `:72`). The row above it takes an INSERT OR REPLACE first, so `_OR` leaves the other four words to this one.

SEARCH:
```python
    ("upsert", re.compile(r"INSERT\s+INTO\s+" + _NAME + r".*?\bDO\s+UPDATE\b", re.IGNORECASE | re.DOTALL)),
```
REPLACE:
```python
    (
        "upsert",
        re.compile(
            r"INSERT\s+" + _OR + r"INTO\s+" + _NAME + r".*?\bDO\s+UPDATE" + _WORD_ENDS,
            re.IGNORECASE | re.DOTALL,
        ),
    ),
```

S-2.7, what could not be read (base `:97`).

SEARCH:
```python
    mismatches: list[str] = field(default_factory=list)
```
REPLACE:
```python
    mismatches: list[str] = field(default_factory=list)
    unread: list[str] = field(default_factory=list)
```

S-2.8, the scan (base `:116-126`).

SEARCH:
```python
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
```
REPLACE:
```python
    """Read the declarations and every module under ``src_root``.

    ``unread`` names what could not be read. With an entry there the other counts are of a part of the source only.
    Without one they still are when a part was lost in a way that ``_unseen_lines`` names.
    """
    registry = _registry_checker()
    index = registry.build_symbol_index(src_root)
    found = Scan(stores=registry.detect_stores(index))
    names, registry_problems = registry.read_declaration_modules(src_root)
    declarations, declaration_problems = registry.read_declarations(names, index, src_root)
    if not index.sources:
        found.unread.append(f"no module was read under {src_root}")
    found.unread += [*index.unread, *registry_problems, *declaration_problems]
    for declaration in declarations:
        _take_records(found, declaration)
    for module, source in index.sources.items():
        if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE:
```

S-2.9, the match (base `:164-169`).

SEARCH:
```python
        for statement, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(statement)
                if match is not None:
                    change = Change(match["table"], verb, module, place)
```
REPLACE:
```python
        for statement, words, trigger in _statements(text):
            place = f"trigger {trigger}" if trigger else where or "module level"
            for verb, pattern in _CHANGES:
                match = pattern.match(words)
                if match is not None:
                    change = Change(_named(statement, match), verb, module, place)
```

S-2.10, the `%` forms are gaps by `_HOLE` (base `:220-221`).

SEARCH:
```python
        holes.append(node.right)
        return text.replace("%s", "{}")
```
REPLACE:
```python
        holes.append(node.right)
        return text
```

S-2.11, the two readings and the statements (base `:230-241`, the whole function). `_LEAD` takes signs from the front only, so `words` is the end of `part` at each place where its length is used.

SEARCH:
```python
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
```
REPLACE:
```python
def _plain(part: re.Match[str]) -> str:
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


def _named(text: str, found: re.Match[str]) -> str:
    """The name that ``found`` points at in ``text``, without its quotes."""
    name = text[found.start("table"):found.end("table")]
    quoted = name[0] in "\"'`["
    return name[1:-1] if quoted else name


def _statements(sql: str) -> Iterator[tuple[str, str, str]]:
    """Each statement of ``sql`` from its verb on, the same covered, and the trigger whose body holds it, or ''."""
    text, cover = _readings(sql)
    trigger, start = "", 0
    for part in cover.split(";"):
        end = start + len(part)
        words = _LEAD.sub("", part)
        opened = _TRIGGER.match(words)
        if opened is not None:
            trigger = _named(text[end - len(words):end], opened)
            words = _LEAD.sub("", words[opened.end():])
        elif words.strip().upper() == "END":
            trigger = ""
        yield text[end - len(words):end], words, trigger
        start = end + 1
```

S-2.12, the slice that turns the switch (base `:47`).

SEARCH:
```python
#: While True, findings are reported and fail nothing. Slice 2 of #2327 sets it to False.
```
REPLACE:
```python
#: While True, findings are reported and fail nothing. Slice 6 of #2327 sets it to False.
```

S-2.13, what a basis says of its rows (base `:396`).

SEARCH:
```python
        "A basis speaks of SQL statements: `probos reset` can delete the whole file, and a restore can replace it. "
```
REPLACE:
```python
        "A basis speaks of SQL statements: `probos reset` can delete the whole file, and a restore can replace it. "
        "\"One row for each\" says what a row is, and not that each such thing has one. "
```

S-2.14, what the report says it cannot see (base `:327-341`).

SEARCH:
```python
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
```
REPLACE:
```python
        "**Not counted, and not seen, as far as it is known:**",
        "",
        "- a statement whose verb is in a variable, or whose words are joined from a list;",
        "- a statement that is put together by separate assignments, as with `+=`: each string is read on its own, so "
        "a table or a SET that comes with a later one is missed;",
        "- an UPDATE whose SET is in a variable, or follows an alias without AS;",
        "- a statement that is filled in by a field with `--` or `/*` in it, as `%(a--b)s` or `{day:%Y--%m}`: from "
        "there on it is read as a comment, unless the sign stands in square brackets;",
        "- the first change in the body of a trigger that names a column `begin` without quotes: the body is read from "
        "that name on;",
        "- a parameter written as `$name(text)` whose text holds words of a statement: they are read as such words;",
        "- the kind of a table whose quoted name holds a sign other than a letter, a digit or `_`: the registry reads "
        "such a name up to that sign, so a change of it shows for a table that no code creates;",
        "- source that is lost without a refusal: a tracked file that is missing from the disk, and a member of "
        "`DECLARATION_MODULES` or a field of a declaration that is no literal (such a `table_records` shows as a "
        "record that does not match);",
        "- the statements of a `.sql` file: only the tables that it creates are known, and nothing of one that cannot "
        "be read;",
```

S-2.15, the run (base `:433-434`).

SEARCH:
```python
    found = scan(Path(args.src_root))
    text = render(found)
```
REPLACE:
```python
    found = scan(Path(args.src_root))
    if found.unread:
        for reason in found.unread:
            print(f"UNREAD: {reason}", file=sys.stderr)
        print(
            "store traces: the source was not read whole, so no counts are shown and no report was written",
            file=sys.stderr,
        )
        return 2
    text = render(found)
```

### S-3: `src/probos/cognitive/storage_declarations.py` (7 blocks)

S-3.1, `cognitive.eviction-audit` (base `:66`).

SEARCH:
```python
        notes="Verified unbounded: git grep 'DELETE FROM' finds nothing here.",
```
REPLACE:
```python
        notes="Verified unbounded: git grep 'DELETE FROM' finds nothing here.",
        table_records=(
            (
                "eviction_audit",
                "history",
                "One row for each attempt to evict or overwrite an episode, and one for each tier from 2 up that a "
                "reset reached. No SQL statement changes or removes one.",
            ),
        ),
```

S-3.2, `cognitive.elastic-teams` (base `:195-196`).

SEARCH:
```python
            "never creates the file."
        ),
```
REPLACE:
```python
            "never creates the file."
        ),
        table_records=(
            (
                "elastic_team_specs",
                "history",
                "One row for each revision of a team. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_worker_slots",
                "history",
                "One row for each slot of a revision. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_worker_attempts",
                "history",
                "One row for each attempt. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_attempt_outcomes",
                "history",
                "One row for each outcome. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
```

S-3.3, `cognitive.repair-evidence` (base `:220-221`).

SEARCH:
```python
            "first trusted digests (D-B2)."
        ),
```
REPLACE:
```python
            "first trusted digests (D-B2)."
        ),
        table_records=(
            (
                "repair_evidence_first_digests",
                "history",
                "One row for each candidate, kind and evidence reference: the first trusted digest. No SQL statement "
                "changes or removes one, and triggers refuse it.",
            ),
            (
                "repair_evidence_digest_changes",
                "history",
                "One row for each candidate, kind and evidence reference whose digest changed: the first different "
                "one. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
```

S-3.4, `cognitive.profile-qualifications` (base `:251-252`).

SEARCH:
```python
            "within range, is not detected, and evaluators are not authenticated."
        ),
```
REPLACE:
```python
            "within range, is not detected, and evaluators are not authenticated."
        ),
        table_records=(
            (
                "execution_profiles",
                "history",
                "One row for each registered profile. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_evaluations",
                "history",
                "One row for each evaluation run. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_invalidations",
                "history",
                "One row for each invalidation. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_outcomes",
                "history",
                "One row for each learned outcome. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
```

S-3.5, `cognitive.procedure-challenges` (base `:290-291`).

SEARCH:
```python
            "procedures.db leaves the older routing in place."
        ),
```
REPLACE:
```python
            "procedures.db leaves the older routing in place."
        ),
        table_records=(
            (
                "procedure_comparisons",
                "history",
                "One row for each comparison with the champion. No SQL statement changes or removes one.",
            ),
            (
                "procedure_challenge_cycles",
                "history",
                "One row for each dream cycle that judged, deferred or decided something. No SQL statement changes or "
                "removes one.",
            ),
        ),
```

S-3.6, `cognitive.drill-calendar` (base `:342-343`).

SEARCH:
```python
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
```
REPLACE:
```python
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
        table_records=(
            (
                "drill_event",
                "history",
                "One row for each change of a drill. No SQL statement changes or removes one.",
            ),
            (
                "drill_notice",
                "history",
                "One row for each missed drill whose notice was delivered; the first stays. No SQL statement changes "
                "or removes one.",
            ),
        ),
```

S-3.7, `cognitive.qualification` (base `:371-372`).

SEARCH:
```python
            "text; its one reader is qualification.session_trace_line."
        ),
```
REPLACE:
```python
            "text; its one reader is qualification.session_trace_line."
        ),
        table_records=(
            (
                "drift_check_run",
                "history",
                "One row for each crew-wide check that ended. No SQL statement changes or removes one.",
            ),
            (
                "qualification_session_trace",
                "history",
                "One row for each session where the agent's sovereign id matched at the start and at the end. No SQL "
                "statement changes or removes one.",
            ),
        ),
```

### S-4: `src/probos/storage_declarations.py` (3 blocks)

S-4.1, `workforce.work-items` (base `:63`).

SEARCH:
```python
        companion_schema_modules=("probos.economic_calibration",),
```
REPLACE:
```python
        companion_schema_modules=("probos.economic_calibration",),
        table_records=(
            (
                "owned_steps_journal",
                "history",
                "One row for each record of a parent's owned steps. No SQL statement changes or removes one.",
            ),
            (
                "owned_steps_observations",
                "history",
                "One row for each different observation of a parent's steps. No SQL statement changes or removes one.",
            ),
            (
                "owned_steps_retired_children",
                "history",
                "One row for each child that was retired. No SQL statement changes or removes one.",
            ),
            (
                "agent_work_watchers",
                "history",
                "One row for each watcher of a work item, with the time. No SQL statement changes or removes one.",
            ),
            (
                "agent_work_notices",
                "history",
                "One row for each claim to act once for a work item: to send a notice, to decline it, or to use an "
                "approval. No SQL statement changes or removes one.",
            ),
            (
                "completion_value_resolutions",
                "history",
                "One row for each confirmed value band. No SQL statement changes or removes one. A migration copies "
                "the rows of an older layout to a new table and drops the old copy.",
            ),
            (
                "completion_calibration_outcomes",
                "history",
                "One row for each recorded outcome of a work item. No SQL statement changes or removes one.",
            ),
            (
                "completion_calibration_spends",
                "history",
                "One row for each model request of an outcome. No SQL statement changes or removes one. A migration "
                "copies the rows of an older layout to a new table and drops the old copy.",
            ),
        ),
```

S-4.2, `identity.key-binding` (base `:181-182`).

SEARCH:
```python
            "federation.peer_admission_enabled; its schema is declared here because identity.db has one declaration."
        ),
```
REPLACE:
```python
            "federation.peer_admission_enabled; its schema is declared here because identity.db has one declaration."
        ),
        table_records=(
            (
                "identity_key_events",
                "history",
                "One row for each key event of a DID. No SQL statement changes or removes one.",
            ),
            (
                "identity_signatures",
                "history",
                "One row for each signed certificate. No SQL statement changes or removes one.",
            ),
            (
                "transfer_marks",
                "history",
                "One row for each judgement that changed the recorded standing of an incoming transfer certificate, "
                "or its reason. No SQL statement changes or removes one.",
            ),
        ),
```

S-4.3, `acm.agent-capital` (base `:238`). Its other tables are slice 3's.

SEARCH:
```python
        companion_schema_modules=("probos.crew_model_records",),
```
REPLACE:
```python
        companion_schema_modules=("probos.crew_model_records",),
        table_records=(
            ("identity_mapping", "history", "The first id of a slot stays. No SQL statement changes or removes one."),
            (
                "lifecycle_transitions",
                "history",
                "One row for each lifecycle transition, and one for each commissioning or new commissioning of an "
                "agent, where the state stays. No SQL statement changes or removes one.",
            ),
        ),
```

### S-5: `src/probos/execution/storage_declarations.py` (2 blocks)

S-5.1, `execution.protected-authority` (base `:25-26`).

SEARCH:
```python
            "and transitions are governance evidence."
        ),
```
REPLACE:
```python
            "and transitions are governance evidence."
        ),
        table_records=(
            (
                "execution_manifests",
                "history",
                "One row for each manifest. No SQL statement changes or removes one.",
            ),
            (
                "manifest_sources",
                "history",
                "One row for each source of a manifest. No SQL statement changes or removes one.",
            ),
            (
                "effect_transitions",
                "history",
                "One row for each transition of an effect. No SQL statement changes or removes one.",
            ),
        ),
```

S-5.2, `execution.command-approvals` (base `:46-47`).

SEARCH:
```python
            "before the command starts."
        ),
```
REPLACE:
```python
            "before the command starts."
        ),
        table_records=(
            (
                "command_approval_uses",
                "history",
                "One row for each run that an approval admitted. No SQL statement changes or removes one.",
            ),
        ),
```

### S-6: `src/probos/substrate/storage_declarations.py` (1 block)

`substrate.vessel-clock` (base `:77-78`).

SEARCH:
```python
            "(init_cognitive_services) and stopped by shutdown()."
        ),
```
REPLACE:
```python
            "(init_cognitive_services) and stopped by shutdown()."
        ),
        table_records=(
            ("stasis_interval", "history", "One row for each stasis that a start inferred or an operator added. No SQL "
             "statement changes or removes one."),
        ),
```

### S-7: `src/probos/admission/storage_declarations.py` (1 block)

`admission.shadow-decisions` (base `:55-56`).

SEARCH:
```python
            "tier deletes it."
        ),
```
REPLACE:
```python
            "tier deletes it."
        ),
        table_records=(
            (
                "schema_version",
                "history",
                "One row with the version of the layout, written once. No SQL statement changes or removes one.",
            ),
        ),
```

### T-1: new file `tests/test_ad1452_store_trace_reading.py`

It takes the small tree and the readers of AD-1448's test file, as other tests here take theirs from a neighbour.

```python
"""AD-1452 (#2327): the trace scan reads the forms it missed, and refuses source that it cannot read whole.

The small trees are those of AD-1448's tests, with one planted statement each. Nothing here opens a database.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.test_ad1448_store_trace_report import (
    _BASELINE,
    READ,
    SCHEMA,
    _build,
    _module,
    _real,
    _records,
    _script,
    _traces,
)

_SRC = Path(__file__).absolute().parent.parent / "src"
_NOT_CHANGED = "No SQL statement changes or removes one"
_REFUSED = "triggers refuse it"
_UPSERT = "INTO entries (id, body) VALUES (1, 'x') ON CONFLICT(id) DO UPDATE SET body = 'y'"

#: The tables of a declared store that no statement changes, by store.
_APPENDED = {
    "acm.agent-capital": ("identity_mapping", "lifecycle_transitions"),
    "admission.shadow-decisions": ("schema_version",),
    "cognitive.drill-calendar": ("drill_event", "drill_notice"),
    "cognitive.elastic-teams": (
        "elastic_team_specs", "elastic_worker_slots", "elastic_worker_attempts", "elastic_attempt_outcomes",
    ),
    "cognitive.eviction-audit": ("eviction_audit",),
    "cognitive.procedure-challenges": ("procedure_comparisons", "procedure_challenge_cycles"),
    "cognitive.profile-qualifications": (
        "execution_profiles", "profile_evaluations", "profile_invalidations", "profile_outcomes",
    ),
    "cognitive.qualification": ("drift_check_run", "qualification_session_trace"),
    "cognitive.repair-evidence": ("repair_evidence_first_digests", "repair_evidence_digest_changes"),
    "execution.command-approvals": ("command_approval_uses",),
    "execution.protected-authority": ("execution_manifests", "manifest_sources", "effect_transitions"),
    "identity.key-binding": ("identity_key_events", "identity_signatures", "transfer_marks"),
    "substrate.vessel-clock": ("stasis_interval",),
    "workforce.work-items": (
        "owned_steps_journal", "owned_steps_observations", "owned_steps_retired_children", "agent_work_watchers",
        "agent_work_notices", "completion_value_resolutions", "completion_calibration_outcomes",
        "completion_calibration_spends",
    ),
}


def _execute(sql: str) -> str:
    """One call of ``execute`` as source text."""
    return f"db.execute({sql!r})"


# -- The forms of SQL --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sql", "verb"),
    [
        pytest.param("/* why */ DELETE FROM entries", "delete", id="comment-in-front"),
        pytest.param("DELETE /* why */ FROM entries", "delete", id="comment-between"),
        pytest.param(f"INSERT {_UPSERT.replace('x', '--')}", "upsert", id="dashes-in-quotes"),
        pytest.param(f"INSERT {_UPSERT.replace('x', ';')}", "upsert", id="semicolon-in-quotes"),
        pytest.param(f"INSERT OR IGNORE {_UPSERT}", "upsert", id="or-ignore"),
        pytest.param(f"INSERT OR ABORT {_UPSERT}", "upsert", id="or-abort"),
        pytest.param(f"INSERT OR FAIL {_UPSERT}", "upsert", id="or-fail"),
        pytest.param(f"INSERT OR ROLLBACK {_UPSERT}", "upsert", id="or-rollback"),
        pytest.param("UPDATE entries AS e SET body = 1", "update", id="alias"),
        pytest.param("UPDATE entries INDEXED BY by_body SET body = 1", "update", id="indexed-by"),
        pytest.param("UPDATE entries NOT INDEXED SET body = 1", "update", id="not-indexed"),
        pytest.param("UPDATE main.entries SET body = 1", "update", id="update-database"),
        pytest.param('UPDATE "main"."entries" SET body = 1', "update", id="quoted-names"),
        pytest.param("DELETE FROM main.entries", "delete", id="delete-database"),
        pytest.param("REPLACE INTO main.entries (id) VALUES (1)", "replace", id="replace-database"),
        pytest.param(f"INSERT {_UPSERT.replace('INTO ', 'INTO main.')}", "upsert", id="upsert-database"),
        pytest.param("DROP TABLE main.entries", "drop", id="drop-database"),
        pytest.param(
            "WITH old AS (SELECT 1 AS id) DELETE FROM entries WHERE id IN (SELECT id FROM old)", "delete",
            id="after-with",
        ),
        pytest.param(
            "WITH c AS (SELECT replace(body, 'DELETE FROM notes', '') AS id FROM entries) UPDATE entries SET body = 1",
            "update", id="after-with-and-quotes",
        ),
        pytest.param(
            "WITH c AS (SELECT :update) UPDATE entries SET body = 1", "update", id="after-with-and-parameter",
        ),
        pytest.param(
            "WITH c AS (SELECT @update AS id) UPDATE entries SET body = 1", "update",
            id="after-with-and-named-parameter",
        ),
        pytest.param(
            "WITH c AS (SELECT update$mark FROM entries) UPDATE entries SET body = 1", "update",
            id="after-with-and-dollar",
        ),
    ],
)
def test_each_form_of_a_change_is_read(tmp_path: Path, sql: str, verb: str) -> None:
    """Reported for a history, and read without a report for a current state."""
    traces = _traces()
    change = traces.Change("entries", verb, "probos.logbook", "Logbook.change")
    history = traces.scan(_build(tmp_path / "history", _execute(sql)))
    state = traces.scan(_build(tmp_path / "state", _execute(sql), records=_records("current-state")))
    assert traces.history_changes(history) == [change]
    assert history.unseen == []
    assert state.changes == [change]
    assert not any(traces.findings(state).values())


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("db.execute('DELETE FROM %(name)s' % {'name': table})", id="percent-name"),
        pytest.param("db.execute('DELETE FROM %r' % table)", id="percent-repr"),
        pytest.param("db.execute('DELETE FROM %-8s' % table)", id="percent-width"),
        pytest.param("sql = 'DELETE FROM %s'; db.execute(sql % table)", id="named-percent"),
        pytest.param("db.execute('DELETE FROM {name!s}'.format(name=table))", id="conversion"),
        pytest.param("db.execute('DELETE FROM {name:>8}'.format(name=table))", id="format"),
        pytest.param("db.execute('DELETE FROM {name:{rest}}'.format(name=table, rest=rest))", id="nested-format"),
        pytest.param("db.execute('DELETE FROM {name[0]}'.format(name=[table]))", id="index"),
        pytest.param("db.execute('DELETE FROM {tables[--]}'.format(tables={'--': table}))", id="index-with-dashes"),
        pytest.param("db.execute('DELETE FROM \"{name!s}\"'.format(name=table))", id="quoted-gap"),
    ],
)
def test_each_form_of_a_gap_is_listed_as_unseen(tmp_path: Path, body: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, body))
    assert found.changes == []
    assert found.unseen == [traces.Change("{}", "delete", "probos.logbook", "Logbook.change")]


def test_a_database_in_front_is_not_taken_for_a_table_of_its_name(tmp_path: Path) -> None:
    traces = _traces()
    other = _module(READ, SCHEMA.replace("entries", "main"))
    found = traces.scan(_build(tmp_path, _execute("DELETE FROM main.entries"), more={"other.py": other}))
    assert ("probos.other", "main") in traces.bare_tables(found)  # premise: a table has the database's name
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "Logbook.change")]


@pytest.mark.parametrize("name", ["old entries", "old;entries"], ids=["space", "semicolon"])
def test_a_quoted_name_is_read_to_its_end(tmp_path: Path, name: str) -> None:
    traces = _traces()
    found = traces.scan(_build(tmp_path, _execute(f'UPDATE "{name}" SET body = 1')))
    assert [change.table for change in traces.orphan_changes(found)] == [name]


def test_the_first_change_of_a_trigger_with_a_quoted_name_is_read(tmp_path: Path) -> None:
    traces = _traces()
    schema = f'{SCHEMA}\nCREATE TRIGGER "entries go" AFTER DELETE ON notes\nBEGIN\n    DELETE FROM entries;\nEND;'
    found = traces.scan(_build(tmp_path, schema=schema))
    assert [(change.verb, change.where) for change in traces.history_changes(found)] == [
        ("delete", "trigger entries go"),
    ]


def test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\nCREATE TRIGGER entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.body = 'BEGIN DELETE FROM other;'\nBEGIN\n    DELETE FROM entries;\nEND;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "trigger entries_go")]


def test_a_begin_in_a_longer_name_does_not_open_the_body_of_a_trigger(tmp_path: Path) -> None:
    traces = _traces()
    schema = (
        f"{SCHEMA}\nCREATE TRIGGER entries_go AFTER DELETE ON notes\n"
        "WHEN OLD.begin$at > OLD.soft$begin\nBEGIN\n    DELETE FROM entries;\nEND;"
    )
    found = traces.scan(_build(tmp_path, schema=schema))
    assert found.changes == [traces.Change("entries", "delete", "probos.logbook", "trigger entries_go")]


def test_a_change_put_together_from_parts_of_words_is_read(tmp_path: Path) -> None:
    """In a module that holds none of the words whole, and hands the text to a function of its own."""
    traces = _traces()
    route = "def change(run):\n    run('DEL' + 'ETE FROM entries')\n"
    found = traces.scan(_build(tmp_path, more={"route.py": route}))
    assert traces.history_changes(found) == [traces.Change("entries", "delete", "probos.route", "change")]


@pytest.mark.parametrize(
    "sql",
    [
        pytest.param("INSERT INTO entries (body) VALUES ('x; DELETE FROM entries')", id="after-a-semicolon"),
        pytest.param("INSERT INTO entries (body) VALUES ('x DO UPDATE')", id="do-update"),
        pytest.param("INSERT INTO entries (body) VALUES ('x; DO UPDATE')", id="do-update-after-a-semicolon"),
        pytest.param("WITH c AS (SELECT 'DELETE FROM entries') SELECT * FROM c", id="verb-after-with"),
        pytest.param("WITH c AS (SELECT 1) SELECT soft_delete FROM entries", id="part-of-a-name"),
        pytest.param("WITH c AS (SELECT 1) SELECT soft$delete FROM entries", id="dollar-in-a-name"),
        pytest.param("WITH c AS (SELECT :delete FROM entries) SELECT * FROM c", id="parameter-after-with"),
        pytest.param("INSERT INTO entries (body) SELECT :do update$mark FROM notes", id="do-update-in-a-name"),
    ],
)
def test_a_statement_inside_a_quoted_text_is_no_change(tmp_path: Path, sql: str) -> None:
    """Nor is a verb that is a part of a longer name, or the name of a parameter."""
    found = _traces().scan(_build(tmp_path, _execute(sql)))
    assert found.changes == []
    assert found.unseen == []


# -- Source that cannot be read ----------------------------------------------------------------------------------------


def _refusals(
    src: Path, report: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> list[str]:
    """What each run says. Every mode ends with 2, with the switch on and off, and the report stays as it was."""
    traces = _traces()
    report.write_text("as it was", encoding="utf-8")
    said: list[str] = []
    for shadow in (True, False):
        monkeypatch.setattr(traces, "SHADOW", shadow)
        for mode in (["--write"], ["--check"], []):
            capsys.readouterr()
            assert traces.main([*mode, "--src-root", str(src), "--report", str(report)]) == 2
            said.append(capsys.readouterr().err)
    assert report.read_text(encoding="utf-8") == "as it was"
    return said


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        pytest.param("stray.py", b"def (", "stray.py: ", id="module-that-does-not-parse"),
        pytest.param("stray.py", b"text = '\xff'", "stray.py: ", id="module-that-is-not-utf-8"),
        pytest.param(
            "storage_declarations.py", b"STORE_DECLARATIONS = (", "storage_declarations.py: ",
            id="declaration-that-does-not-parse",
        ),
        pytest.param(
            "storage_declarations.py", b"STORE_DECLARATIONS = make()", "must be a literal tuple",
            id="declaration-that-is-no-literal",
        ),
        pytest.param("storage/registry.py", None, "registry.py does not exist", id="no-registry"),
    ],
)
def test_a_file_that_cannot_be_read_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
    name: str, content: bytes | None, reason: str,
) -> None:
    src = _build(tmp_path)
    target = src / "probos" / name
    if content is None:
        target.unlink()
    else:
        target.write_bytes(content)
    said = _refusals(src, tmp_path / "report.md", monkeypatch, capsys)
    assert [text for text in said if reason not in text] == []


@pytest.mark.parametrize("made", [False, True], ids=["no-such-folder", "empty-folder"])
def test_a_source_root_without_a_module_ends_the_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], made: bool,
) -> None:
    src = tmp_path / "src"
    if made:
        src.mkdir()
    said = _refusals(src, tmp_path / "report.md", monkeypatch, capsys)
    assert [text for text in said if "no module was read under" not in text] == []


def test_the_registry_check_still_passes_over_such_a_file(tmp_path: Path) -> None:
    """It is the ``compile`` step's to report. The registry only remembers it for the scan."""
    registry = _script("check_store_registry")
    baseline = tmp_path / "baseline.yaml"
    baseline.write_text(_BASELINE, encoding="utf-8")
    src = _build(tmp_path, more={"stray.py": "def ("})
    assert registry.main(["--check", "--src-root", str(src), "--baseline", str(baseline)]) == 0
    unread = registry.build_symbol_index(src).unread
    assert len(unread) == 1
    assert "stray.py: " in unread[0]


# -- The committed tree ------------------------------------------------------------------------------------------------


def test_the_committed_tree_is_read_whole() -> None:
    """As far as the scan can tell. It reads no statement of a ``.sql`` file, so there is to be none."""
    assert _real().unread == []
    assert list(_SRC.rglob("*.sql")) == []


def test_the_tables_that_no_statement_changes_are_histories() -> None:
    found = _real()
    declared = {table: (found.owners[module], kind) for (module, table), (kind, _) in found.records.items()}
    expected = {table: (store, "history") for store, tables in _APPENDED.items() for table in tables}
    assert len(expected) == 36
    assert {table: declared.get(table) for table in expected} == expected
    assert found.mismatches == []


def test_a_history_says_whether_a_statement_changes_it() -> None:
    """For each history of the tree, in both directions, so that a new change of one fails on the day it is written."""
    traces = _traces()
    found = _real()
    changed = {(home, change.table) for change in found.changes for home in traces._homes(found, change)}
    wrong = [
        where for where, (kind, basis) in found.records.items()
        if kind == "history" and (_NOT_CHANGED in basis) == (where in changed)
    ]
    assert wrong == [], f"a basis says {_NOT_CHANGED!r} exactly when no statement of src/ does: {wrong}"


def test_the_tables_whose_triggers_refuse_a_change_say_so() -> None:
    refusal = re.compile(r"BEFORE\s+DELETE\s+ON\s+(\w+)\s+BEGIN\s+SELECT\s+RAISE\(ABORT")
    guarded = {table for path in _SRC.rglob("*.py") for table in refusal.findall(path.read_text(encoding="utf-8"))}
    said = {table for (_, table), (_, basis) in _real().records.items() if _REFUSED in basis}
    assert guarded  # premise
    assert said == guarded
```

### T-2: `tests/test_ad1196_did_key_binding.py` (1 block)

T-2.1, the whole declaration of `identity.key-binding` as `to_dict()` gives it (base `:1986-1988`). The key comes only with records that are not empty, so this test fails on C1 without the block. The assertion stays whole.

SEARCH:
```python
            "federation.peer_admission_enabled; its schema is declared here because identity.db has one declaration."
        ),
    }
```
REPLACE:
```python
            "federation.peer_admission_enabled; its schema is declared here because identity.db has one declaration."
        ),
        "table_records": [  # AD-1452: what each of its three tables is
            [
                "identity_key_events",
                "history",
                "One row for each key event of a DID. No SQL statement changes or removes one.",
            ],
            [
                "identity_signatures",
                "history",
                "One row for each signed certificate. No SQL statement changes or removes one.",
            ],
            [
                "transfer_marks",
                "history",
                "One row for each judgement that changed the recorded standing of an incoming transfer certificate, "
                "or its reason. No SQL statement changes or removes one.",
            ],
        ],
    }
```

**The other readers of a serialized declaration** (section 14 has the searches). None of them changes:

- `test_ad1197_envelope_wiring` and `test_ad1206_issue_filing_store` compare a whole dictionary too, for `federation.envelope-replay` and `fault.issue-filings`. This slice declares no table of either, so the key stays away.
- `test_ad1256_store_registry` compares its own small declaration, which has no records, and holds the records of each real one equal between the import and the reader of the source (`if key == "table_records"`).
- `test_ad1448_store_trace_report` tests the key itself, on a declaration of its own.
- The tests of G2 that take one declaration read single fields: the owner, the path, the criticality, the notes.
- `scripts/check_store_registry.py` keeps the field as it is read, and neither its JSON report, which counts declarations, nor the baseline, which lists modules and tables, holds a field of one. The trace scan reads the field on purpose.
- In `src/` nothing calls `to_dict()` of a store declaration. The one hit of that shape, `maturity/model.py`, is another class. In `docs/` only the trace report and PROGRESS name the field.

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1452 (YYYY-MM-DD), #2327 -- the trace scan reads what it missed, and 36 append-only tables are declared.** Slice 2 of six; #2327 stays open.
- **Why.** The scan of AD-1448 missed some forms of SQL, and source that it could not read looked like source without findings. A declaration that says "no statement changes this table" could not rest on it, and no check can gate on it.
- **The scan.** It knows quoted texts, both sorts of comment, the common forms of a gap, a database in front of a table, index words, aliases after AS, the other conflict words and WITH. Words inside quotes are no statement. Source that it finds it cannot read ends the run with 2, and no report is written. What it still misses is in the report and on #2333.
- **The declarations.** 36 tables in 14 stores are histories that no SQL statement changes or removes a row of. Ten of them refuse it by trigger.
- **Held from now on.** A test compares what each history says with the statements of `src/`, so a new change of one of them, in a form that the scan reads, fails.
- **Shadow.** Findings still fail nothing, and no step of the gate runs the script.
- **Shown by.** `tests/test_ad1452_store_trace_reading.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1452 -- a scan that cannot read its source says so, and a declaration records without approving (YYYY-MM-DD, #2327)

**Decision.** The trace scan ends with 2 and writes no report when it finds a part of the source that it cannot read, in shadow or not. A count over a part of the source is no count. Three ways to lose source without a refusal are known; they come before the gate.

**Kinds that a test can hold come first.** The 36 tables of declared stores that no statement changes are histories, and a test compares each history's own words with the statements of `src/`. What one row is needs a reader in each case, and was read from the writers. The tables that are changed also need a reader for each change and are the next slice.

**"No history" is a record and no approval.** A table that is updated in place without one is declared as it is. Where a trace is lost that the principle of #2327 wants, it is an item of #2333.

**The gate will be a test.** When each finding has an answer, `SHADOW` is turned off and a test runs the script over the committed tree. The gate's preflight stays as it is.

**Rejected.** A SQL parser; all 92 tables in one review; a second baseline of findings; kinds outside the declaration modules.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1452_store_trace_reading.py -n 0 -q -rf` | 53 failed, 6 passed (section 5) |
| R2 | C1 | the same, then `PY scripts/check_store_traces.py` (the counts) | 59 passed; exit 0 |
| R3 | C1 | `tests/test_ad1448_store_trace_report.py`, `tests/test_ad1256_store_registry.py`, `tests/test_ad1196_did_key_binding.py`, `tests/test_ad1197_envelope_wiring.py` and `tests/test_ad1206_issue_filing_store.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |
| R6 | C1 | `PY -P scripts/check_store_registry.py --check` | exit 0, and the same line as on the base |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 32 + 10 + 7 + 2 + 2 = 53):

- **The list of changes or of unseen ones differs, 32 cases:** `test_each_form_of_a_change_is_read` (22) and `test_each_form_of_a_gap_is_listed_as_unseen` (10).
- **The same in the seven tests after them, 10 cases:** the database in front (1), the quoted name (2), the quoted trigger (1), the quoted BEGIN (1), the BEGIN in a longer name (1), the parts of words (1), the quoted statement (3 of 8: `after-a-semicolon`, `do-update`, `do-update-in-a-name`).
- **`assert 0 == 2` at the first run, 7 cases:** the two tests of source that cannot be read.
- **`AttributeError`, no `unread`, 2 cases:** `test_the_registry_check_still_passes_over_such_a_file` (after its exit 0) and `test_the_committed_tree_is_read_whole`.
- **The declared tables differ, 2 cases:** `test_the_tables_that_no_statement_changes_are_histories` and `test_the_tables_whose_triggers_refuse_a_change_say_so`.

**The six that pass on the base:** the other five cases of the quoted statement and `test_a_history_says_whether_a_statement_changes_it`. The five hold what the candidates broke: by reading all five fail on r1, `dollar-in-a-name` and `parameter-after-with` fail on r2 as well, and M25, M27 and M28 show what they catch.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

**The orchestrator reads the report's diff after R2 and before the review,** against the list in section 3.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_each_form_of_a_change_is_read` (`comment-in-front`, `comment-between`, `dashes-in-quotes`, `semicolon-in-quotes`, `or-ignore`, `or-abort`, `or-fail`, `or-rollback`, `alias`, `indexed-by`, `not-indexed`, `update-database`, `quoted-names`, `delete-database`, `replace-database`, `upsert-database`, `drop-database`, `after-with`, `after-with-and-quotes`, `after-with-and-parameter`, `after-with-and-named-parameter`, `after-with-and-dollar`) | 22 | **red** | each form of R1 (a) and (c), and WITH; the same form in a current state is read and not reported |
| `test_each_form_of_a_gap_is_listed_as_unseen` (`percent-name`, `percent-repr`, `percent-width`, `named-percent`, `conversion`, `format`, `nested-format`, `index`, `index-with-dashes`, `quoted-gap`) | 10 | **red** | R1 (b), for these forms |
| `test_a_database_in_front_is_not_taken_for_a_table_of_its_name` | 1 | **red** | R1 (c), with a table that has the database's name |
| `test_a_quoted_name_is_read_to_its_end` (`space`, `semicolon`) | 2 | **red** | R1 (c), and a name that keeps each sign in it |
| `test_the_first_change_of_a_trigger_with_a_quoted_name_is_read` | 1 | **red** | R1 (d) |
| `test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger` | 1 | **red** | the trigger's own body is read, and nothing of its WHEN |
| `test_a_begin_in_a_longer_name_does_not_open_the_body_of_a_trigger` | 1 | **red** | the same for a column whose name holds the word and a `$`, at either end |
| `test_a_change_put_together_from_parts_of_words_is_read` | 1 | **red** | R1 (e) |
| `test_a_statement_inside_a_quoted_text_is_no_change` (`after-a-semicolon`, `do-update`, `do-update-in-a-name`) | 3 | **red** | three false findings of the old scan |
| the same test (`do-update-after-a-semicolon`, `verb-after-with`, `part-of-a-name`, `dollar-in-a-name`, `parameter-after-with`) | 5 | green | five false findings of candidate r1, the last two of r2 as well; M25, M27 and M28 show what they catch |
| `test_a_file_that_cannot_be_read_ends_the_run` (`module-that-does-not-parse`, `module-that-is-not-utf-8`, `declaration-that-does-not-parse`, `declaration-that-is-no-literal`, `no-registry`) | 5 | **red** | R2: exit 2, the reason, the report as it was, in each mode, with the switch on and off |
| `test_a_source_root_without_a_module_ends_the_run` (`no-such-folder`, `empty-folder`) | 2 | **red** | R2, the wrong folder |
| `test_the_registry_check_still_passes_over_such_a_file` | 1 | **red** | the preflight step's exit code is the same |
| `test_the_committed_tree_is_read_whole` | 1 | **red** | no refusal for the committed tree, and no `.sql` file in `src/` |
| `test_the_tables_that_no_statement_changes_are_histories` | 1 | **red** | S-3 to S-7, and no record that does not match |
| `test_a_history_says_whether_a_statement_changes_it` | 1 | green | each history's words against the statements. Green on the base for AD-1448's histories; M22 and M23 show what it catches |
| `test_the_tables_whose_triggers_refuse_a_change_say_so` | 1 | **red** | the bases that name triggers are those of the tables that have them |

Sixteen functions, 59 cases: 53 red and 6 green on the base.

**Existing tests:** one changes, by T-2. `test_identity_key_store_declaration_matches_companion_lifecycle` (AD-1196) gains three expected records: green on the base as it stands, red on C1 without T-2, green with it. `test_the_committed_report_is_current` (AD-1448) passes only with the new report.

**What is not tested:** the time of the scan; the three ways of section 2.4 to lose source without a refusal, the gap of R6, a column with the whole name `begin` and a parameter as `$name(text)`, which are written down and not repaired; `--write` and `--check` in one call; what one row of a table is, which section 13 rests on reading.

**Time, by reading only.** No pattern of S-2 has a repeat inside a repeat over the same letters, and a name gives no letter back (`++`), so a missing BEGIN, DO UPDATE or verb costs a small number of passes over the text. Two costs grow faster: a line with many `[` and no `]` is read on from each of them, and the two texts are copied once for each gap. I claim no time.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `scripts/check_store_traces.py` | `text.startswith(("--", "/*"))` | `text.startswith("--")` | `test_each_form_of_a_change_is_read` (`comment-in-front`, `comment-between`) |
| M2 | `scripts/check_store_traces.py` | `for part in cover.split(";"):` | `for part in text.split(";"):` | `test_each_form_of_a_change_is_read` (`semicolon-in-quotes`, `after-with-and-quotes`), `test_a_quoted_name_is_read_to_its_end` (`semicolon`), `test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger`, `test_a_statement_inside_a_quoted_text_is_no_change` (`after-a-semicolon`, `do-update`, `verb-after-with`) |
| M3 | `scripts/check_store_traces.py` | `_PARTS = re.compile(_QUOTED` | `_PARTS = re.compile("(?!)"` | `test_each_form_of_a_change_is_read` (`dashes-in-quotes`, `semicolon-in-quotes`, `after-with-and-quotes`), `test_each_form_of_a_gap_is_listed_as_unseen` (`index-with-dashes`), `test_a_quoted_name_is_read_to_its_end` (`semicolon`), `test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger`, `test_a_statement_inside_a_quoted_text_is_no_change` (`after-a-semicolon`, `do-update`, `verb-after-with`) |
| M4 | `scripts/check_store_traces.py` | `_FIELD = r"\{[^{}\n]*(?:\{[^{}\n]*\}[^{}\n]*)*\}"` | `_FIELD = r"\{[A-Za-z0-9_.]*\}"` | `test_each_form_of_a_gap_is_listed_as_unseen` (`conversion`, `format`, `nested-format`, `index`, `index-with-dashes`, `quoted-gap`) |
| M5 | `scripts/check_store_traces.py` | `_PERCENT = r"%(?:\([^()\n]*\))?[#0 +.*\d-]*[A-Za-z]"` | `_PERCENT = r"%s"` | `test_each_form_of_a_gap_is_listed_as_unseen` (`percent-name`, `percent-repr`, `percent-width`) |
| M6 | `scripts/check_store_traces.py` | `for gap in reversed(list(_HOLE.finditer(text))):` | `for gap in ():` | `test_each_form_of_a_gap_is_listed_as_unseen` |
| M7 | `scripts/check_store_traces.py` | `_NAME = r"(?:" + _ONE + r"\s*\.\s*)?(?P<table>" + _ONE + r")"` | `_NAME = r"(?P<table>" + _ONE + r")"` | `test_each_form_of_a_change_is_read` (`update-database`, `quoted-names`, `delete-database`, `replace-database`, `upsert-database`, `drop-database`), `test_a_database_in_front_is_not_taken_for_a_table_of_its_name` |
| M8 | `scripts/check_store_traces.py` | `_ALIAS = r"(?:\s+AS\s+" + _ONE + r")?"` | `_ALIAS = ""` | `test_each_form_of_a_change_is_read` (`alias`) |
| M9 | `scripts/check_store_traces.py` | `_INDEX = r"(?:\s+INDEXED\s+BY\s+" + _ONE + r")?(?:\s+NOT\s+INDEXED)?"` | `_INDEX = ""` | `test_each_form_of_a_change_is_read` (`indexed-by`, `not-indexed`) |
| M10 | `scripts/check_store_traces.py` | `r"INSERT\s+" + _OR + r"INTO\s+"` | `r"INSERT\s+INTO\s+"` | `test_each_form_of_a_change_is_read` (`or-ignore`, `or-abort`, `or-fail`, `or-rollback`) |
| M11 | `scripts/check_store_traces.py` | `_WITH = r"(?:WITH\b.*?" + _WORD_STARTS + r"(?=" + _VERB + r"))?"` | `_WITH = ""` | `test_each_form_of_a_change_is_read` (`after-with`, `after-with-and-quotes`, `after-with-and-parameter`, `after-with-and-named-parameter`, `after-with-and-dollar`) |
| M12 | `scripts/check_store_traces.py` | `return name[1:-1] if quoted else name` | `return name` | `test_each_form_of_a_change_is_read` (`quoted-names`), `test_each_form_of_a_gap_is_listed_as_unseen` (`quoted-gap`), `test_a_quoted_name_is_read_to_its_end`, `test_the_first_change_of_a_trigger_with_a_quoted_name_is_read` |
| M13 | `scripts/check_store_traces.py` | `+ _NAME + r".*?" + _WORD_STARTS + r"BEGIN"` | `+ r"(?P<table>\w+).*?" + _WORD_STARTS + r"BEGIN"` | `test_the_first_change_of_a_trigger_with_a_quoted_name_is_read` |
| M14 | `scripts/check_store_traces.py` | `trigger = _named(text[end - len(words):end], opened)` | `trigger = opened["table"]` | `test_the_first_change_of_a_trigger_with_a_quoted_name_is_read` |
| M15 | `scripts/check_store_traces.py` | `if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE:` | `if module.rsplit(".", 1)[-1] != _DECLARATION_MODULE and "execute" in source:` | `test_a_change_put_together_from_parts_of_words_is_read` |
| M16 | `scripts/check_store_registry.py` | `index.unread.append(f"{py_file.as_posix()}: {exc}")` | `pass` | `test_a_file_that_cannot_be_read_ends_the_run` (`module-that-does-not-parse`, `module-that-is-not-utf-8`, `declaration-that-does-not-parse`), `test_the_registry_check_still_passes_over_such_a_file` |
| M17 | `scripts/check_store_traces.py` | `if not index.sources:` | `if False:` | `test_a_source_root_without_a_module_ends_the_run` |
| M18 | `scripts/check_store_traces.py` | `found.unread += [*index.unread, *registry_problems, *declaration_problems]` | `found.unread += index.unread` | `test_a_file_that_cannot_be_read_ends_the_run` (`declaration-that-is-no-literal`, `no-registry`) |
| M19 | `scripts/check_store_traces.py` | `if found.unread:` | `if False:` | `test_a_file_that_cannot_be_read_ends_the_run`, `test_a_source_root_without_a_module_ends_the_run` |
| M20 | `scripts/check_store_traces.py` | `return 2` | `return 1` | `test_a_file_that_cannot_be_read_ends_the_run`, `test_a_source_root_without_a_module_ends_the_run` |
| M21 | `src/probos/substrate/storage_declarations.py` | `("stasis_interval", "history",` | `("stasis_interval", "current-state",` | `test_the_tables_that_no_statement_changes_are_histories` |
| M22 | `src/probos/storage_declarations.py` | `"The first id of a slot stays. No SQL statement changes or removes one."` | `"The first id of a slot stays."` | `test_a_history_says_whether_a_statement_changes_it` |
| M23 | `src/probos/acm.py` | `"INSERT OR IGNORE INTO identity_mapping (slot_id, sovereign_id) VALUES (?, ?)",` | `"INSERT OR REPLACE INTO identity_mapping (slot_id, sovereign_id) VALUES (?, ?)",` | `test_a_history_says_whether_a_statement_changes_it` |
| M24 | `src/probos/cognitive/storage_declarations.py` | `"One row for each evaluation run. No SQL statement changes or removes one, and triggers refuse it.",` | `"One row for each evaluation run. No SQL statement changes or removes one.",` | `test_the_tables_whose_triggers_refuse_a_change_say_so` |
| M25 | `scripts/check_store_traces.py` | `{'x' * (len(text) - 4)}` | `{text[2:-2].replace(';', ' ')}` | `test_each_form_of_a_change_is_read` (`after-with-and-quotes`), `test_a_begin_inside_quotes_does_not_open_the_body_of_a_trigger`, `test_a_statement_inside_a_quoted_text_is_no_change` (`do-update`, `do-update-after-a-semicolon`, `verb-after-with`) |
| M26 | `scripts/check_store_traces.py` | `change = Change(_named(statement, match), verb, module, place)` | `change = Change(_named(words, match), verb, module, place)` | `test_each_form_of_a_change_is_read` (`quoted-names`), `test_a_quoted_name_is_read_to_its_end` |
| M27 | `scripts/check_store_traces.py` | `+ _WORD_STARTS + r"(?="` | `+ r"(?="` | `test_each_form_of_a_change_is_read` (`after-with-and-named-parameter`), `test_a_statement_inside_a_quoted_text_is_no_change` (`part-of-a-name`, `dollar-in-a-name`, `parameter-after-with`) |
| M28 | `scripts/check_store_traces.py` | `_WORD_STARTS = r"(?<![\w$:@])"` | `_WORD_STARTS = r"\b"` | `test_each_form_of_a_change_is_read` (`after-with-and-named-parameter`), `test_a_begin_in_a_longer_name_does_not_open_the_body_of_a_trigger`, `test_a_statement_inside_a_quoted_text_is_no_change` (`dollar-in-a-name`, `parameter-after-with`) |
| M29 | `scripts/check_store_traces.py` | `REPLACE\s+INTO)\s"` | `REPLACE\s+INTO)\b"` | `test_each_form_of_a_change_is_read` (`after-with-and-dollar`) |
| M30 | `scripts/check_store_traces.py` | `\bDO\s+UPDATE" + _WORD_ENDS` | `\bDO\s+UPDATE\b"` | `test_a_statement_inside_a_quoted_text_is_no_change` (`do-update-in-a-name`) |
| M31 | `scripts/check_store_traces.py` | `r"BEGIN" + _WORD_ENDS` | `r"BEGIN\b"` | `test_a_begin_in_a_longer_name_does_not_open_the_body_of_a_trigger` |
| control | `scripts/check_store_traces.py` | `"""Changes of a table that no code creates."""` | `"""The changes of a table that no code creates."""` | `none` |

Thirty-one mutants and the control; no two share an Old text (M11 and M27 stand in one line, and so do M13 and M31, and M10 and M30). **M25 is candidate r1's fault:** the quotes are known to the split and not to the words. **M28 is candidate r2's:** the boundary that knows no parameter and no `$`. **M23 is the one that shows what the declarations buy:** it changes a file that this slice does not touch, and the test sees it. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the two scripts, the five declaration modules, `src/probos/acm.py` and T-1's file. A run on candidate r1 or r2, if there was one, does not count: the trace script, two declaration modules and T-1 differ.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the registry | `test_ad1452_store_trace_reading`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry` |
| G2 the tests that read a declaration or the baseline | `test_ad1192_owned_steps_store`, `test_ad1196_did_key_binding`, `test_ad1197_envelope_wiring`, `test_ad1206_issue_filing_store`, `test_ad1287_profile_qualification_store`, `test_ad1299_s1b_repair_evidence_store`, `test_ad1315_protected_execution_authority`, `test_ad1325_boundaries`, `test_ad1326_procedure_ledger`, `test_ad1328_s2b_seam_and_wiring`, `test_ad1340_s1_restore_reset`, `test_ad1346_admission_shadow_boot`, `test_ad1346_admission_shadow_store`, `test_bf906_acm_commissioning` |
| G3 the gate's steps and the databases it names | `test_run_test_gate`, `test_ad1265_backup_coverage`, `test_ad1195_eventlog_pair_freeze` |
| G4 the tests that read a changed file as text or as a tree | `test_ad1287_slot_qualification`, `test_ad1374_s2b_session_trace`, `test_ad1346_admission_service`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_file_write_census` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** Grep over `tests/`, `scripts/` and `.github/` at the tree of the header, listing files, for the names and the paths at once: `check_store_registry`, `check_store_traces`, `store-trace-report`, `storage_declarations`, `STORE_DECLARATIONS`, `load_default_store_registry`, `store-baseline`. It found 23 files: 20 in `tests/`, and the two scripts and the gate's. All 20 are in G1 to G4. The changed test file of T-2 is one of them and stays in G2, so no group grows. The other files of G3 and G4, and G5, are those of AD-1448's groups, which read the source as text or as a tree. With AD-1451 in the base, `test_ad1451_continuity_checks` joins G2.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the report is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) Each of the 36 bases is true of the code, by its writers and not by the scan: one row is what it says, and no statement in `src/` changes or removes one. (b) Each form of R1 in section 9a of AD-1448's contract is read or listed as unseen in the cases that T-1 names, and what stays of it is named in the report and in R6. (c) No statement that the old scan found in `src/` is lost: the report's rows of changes are the same before and after. (d) No path of `main` writes a report or returns 0 when `unread` has an entry, and the ways to lose source without an entry that are known are named in the report and in R7 and R8. (e) The registry check has the same output and exit codes as before. (f) `scripts/run_test_gate.py` is not in the diff, and `SHADOW` is True. (g) No declaration says more than the code does: a "No history" of AD-1448 is unchanged, and no text calls it approved. (h) The patterns end in reasonable time on a long string with one open quote or brace. (i) No text says that an empty list means a clean store. (j) AD-1196's assertion compares the whole dictionary as before, and no other test compares a declaration that gained records. (k) No text between quotes can pass for a verb, a BEGIN or a DO UPDATE, no name is read from the covered copy, and the two readings have one length for any string. (l) The ten bases that the review rounds changed, five of them in round 2 (section 13), say no more than their writers do: none turns two readings, a claim or an attempt into more than that. (m) The comments of the script, the report and this contract name the same slice for the switch and the same limits. (n) A verb after WITH, a BEGIN and a DO UPDATE count only as words of their own: no name of a parameter after `:`, `@` or `$` and no part of a name with a `$` passes for one, the UPDATE after `(SELECT :update)` is found, and the table of section 2.3 is right about the patterns that were left.

## 8. Pull request paragraph

> **The trace scan reads what it missed, and 36 append-only tables are declared.** The scan of AD-1448 compares what each table is declared to be with the SQL in `src/`. It missed some forms of SQL, and it took source that it could not read for source without findings.
>
> It now reads statements with comments, quoted texts, aliases after AS, index words, a database in front, the other conflict words of an INSERT, and WITH, and it takes no words between quotes for a statement. A table that is filled in by the common forms of `%` or `.format` is listed as one that the scan cannot place. When the run finds a part of the source that it cannot read, it ends with 2 and writes no report. The limits that stay are listed in the report and on #2333; they come before the scan can fail a build.
>
> On that basis, and on a reading of each table's writers, 36 tables in 14 stores are declared as histories: no SQL statement changes or removes a row of them, and ten refuse it by trigger. A test compares the words of each history with the statements in `src/`, so a new change of one of these tables, in a form that the scan reads, fails from now on. One older test that compares a whole declaration gains the three new records.
>
> The scan stays in shadow: its findings fail nothing, and the gate's preflight does not run it. The registry check behaves as before. Nothing changes while the ship runs.
>
> AD-1452, slice 2 of #2327. Refs #2327.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice 2 of six is merged** by pull request [number], merge commit [commit] (AD-1452). This issue stays open.
>
> **The scan.** The two limits that slice 1 wrote down are repaired for the forms that the tests name, with residuals. It reads those forms of SQL, and source that it finds it cannot read ends the run with 2 instead of a clean result. What stays is small and takes an unusual form or a damaged checkout: three items on #2333, each to be done before slice 6 turns the shadow off.
>
> **The declarations.** 36 tables that no SQL statement changes are histories now. Of [read from R2] tables, [read from R2] have a kind and [read from R2] have none. A test holds the 36 to it: a new statement that changes one of them, in a form that the scan reads, fails.
>
> **Changes of a history:** [read from R2], and [read from R2] of a table that no code creates. Slice 6 answers each.
>
> **"No history" is accepted as a record and not as a goal.** Memberships, votes, channel archiving, thread flags and restrictions stay declared as tables without a history, because that is what the code does. Each one that loses a trace is now an item of #2333, and the journal's pruning without a marker is one too. This was decided under delegated authority; the Captain can overrule it for each table.
>
> **Against "Done when":** the first line is met in part, the second since slice 1. The other three are slice 6.
>
> **Next:** slice 3, the 56 tables of declared stores that are changed in place; slices 4 and 5, the stores that have no declaration yet; slice 6, the three residual limits of the scan and an answer for each finding, and then the check fails the build.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** R1 to R4 are the tables without a history that AD-1448 named, and R5 is a removal without a marker. Each needs a design (which trace, how long it is kept, how many bytes a day) and none is a regression. R6 to R8 are limits of the scan that review round 1 found: each takes an injected fault, none is a regression, and nothing fails on the scan while it is in shadow.

**R1 and R2 of AD-1448's section in that register are repaired for the forms that the tests name, and not as a whole.** The orchestrator writes the merge commit beside each, with "what stays is R6 to R8 of AD-1452", and ticks neither before those three are done.

```markdown
## From AD-1452 (#2327, the trace scan reads what it missed, and 36 append-only tables are declared)

- [ ] **R1, P3, injected only today, by reading only: a restriction of a crew member would be set and lifted without a record.** `set_restriction` and `remove_restriction` in `src/probos/ward_room/messages.py` (search `UPDATE credibility SET restrictions`) write the new list over the old one. Who did it, when and why is kept nowhere, and neither function emits an event. Reach: no code of `src/` calls either function; the calls are in tests, and `src/probos/cognitive/counselor.py` (search `no automatic quarantine`) leaves the quarantine off and says that nothing lifts one. It becomes ordinary, and P2, with the first caller: whoever adds one adds the record in the same change. Smallest repair: one row for each change in a table that is only added to, with the member, the restriction, the actor and the time; the callers have to pass the actor. Case: set and lift one; assert two rows with the actor and the times.
- [ ] **R2, P3, ordinary reach, by reading only: joining and leaving a channel leaves no trace.** In the same file `subscribe` changes a role in place (search `DO UPDATE SET role`) and `unsubscribe` removes the row (search `DELETE FROM memberships`). `last_seen` of the same table is #2312 and #2325. Reach: the route of the Ward Room calls both (`src/probos/routers/wardroom.py`, search `ward_room.unsubscribe`), and the start subscribes the crew. After a member left a channel, no table of memberships says that she was in it. Smallest repair: one row for each join, change of role and leaving, with ids and the time. Case: join, change the role, leave; assert three rows.
- [ ] **R3, P3, ordinary reach, by reading only: a vote that is changed or withdrawn keeps no earlier value in a store.** `endorse` in the same file (search `DELETE FROM endorsements` and `DO UPDATE SET direction`). An event is emitted for it (search `WARD_ROOM_ENDORSEMENT`), and that is no proof of a record: the name is in `GRANDFATHERED` of `src/probos/event_persistence.py` and not declared DURABLE, so the router of `src/probos/substrate/durable_events.py` does not write it to `events.db`. What the message bus may keep was not looked at. Reach: a vote up that becomes a vote down, from the route and from the crew's own votes. Smallest repair: decide first whether the event is to be durable and is then trace enough; if not, one row for each change, with ids, the direction and the time. Case: vote, change, withdraw; assert what the chosen trace shows.
- [ ] **R4, P3, ordinary reach, by reading only: a channel's archiving and a thread's flags are set in place.** `archive_channel` in `src/probos/ward_room/channels.py` (search `UPDATE channels SET archived`) keeps no time and no actor; `update_thread` in `src/probos/ward_room/threads.py` (search `allowed = {"locked"`) overwrites locked, pinned, the mode and the number of responders. `update_thread` emits `WARD_ROOM_THREAD_UPDATED`, which is in `GRANDFATHERED` too, so the same holds as for R3: the event is no proof of a row in `events.db`. Reach: a thread that was locked and opened again over the route of the Ward Room; a channel whose assignment ended (`src/probos/assignment.py`, search `archive_channel`). Smallest repair: one row for each change, with the field, the old and the new value, the actor and the time; one table can serve both. Case: lock and open a thread; assert two rows.
- [ ] **R5, P3, ordinary reach, by reading only: the journal's retention removes rows and leaves no marker.** `prune` in `src/probos/cognitive/journal.py` (search `async def prune`) deletes old rows of six histories: `journal`, `chain_traces`, `causal_templates`, `cycle_causes`, `cycle_posts` and `ward_room_reads`. The event log leaves an anchor for the same act (BF-942), and keeps the last one only. Reach: each retention pass; a reader cannot tell a time without calls from a time that was pruned. Smallest repair: one row for each pass and table that lost rows, with the time, the cutoff and the count. Slice 6 of #2327 needs the answer, because it records each removal from a history as one that is meant to be there. Case: prune old rows; assert the marker, and none after a pass that removed nothing.
- [ ] **R6, P2, injected only, by reading only; before slice 6 of #2327: a gap that holds a comment sign hides the statement from the trace scan.** In `scripts/check_store_traces.py`, `_readings` takes the comments out before it looks for gaps, so the rest of the line after a `--` goes, in `DELETE FROM %(a--b)s` and in `DELETE FROM {day:%Y--%m}`. The statement is then neither a change nor unseen. A `--` in square brackets is safe (T-1: `index-with-dashes`). Reach: a field with `--` or `/*` in its key or its format; `src/` holds none in a statement today. Smallest repair: make the gaps `{}` first and take the comments out after, with a case where a comment holds a brace or a `%`. Case: both statements are listed as unseen.
- [ ] **R7, P2, injected only, by reading only; before slice 6 of #2327: a part of a declaration that is no literal is dropped without an error.** In `scripts/check_store_registry.py`, `_literal` gives None for it (search `return None` there), `read_declarations` keeps the None, and `read_declaration_modules` leaves out a member of `DECLARATION_MODULES` that is no string constant. So `check_store_traces.py --write` can write a report and return 0. Reach: a hand-made declaration with a call or a name in a field; the tests over the committed tree catch the cases that change a record or a list of modules. Smallest repair: both readers also give a list of what they could not read, `check_store_traces.py` adds it to `unread`, and the registry's output and exit codes stay. Case: a name in `table_records` and a name in `DECLARATION_MODULES`, each exit 2.
- [ ] **R8, P2, injected only, by reading only; before slice 6 of #2327: source that is not on the disk, or in a `.sql` file, is not named.** `build_symbol_index` in the same script keeps the tracked files that exist (search `if path.is_file()`), so a tracked module that is missing leaves no entry in `unread`. `detect_sql_file_stores` takes only the tables that a `.sql` file creates, and passes over one that it cannot read. Reach: a damaged or partial checkout; the first `.sql` file under `src/`, which fails T-1's `test_the_committed_tree_is_read_whole`. Smallest repair: one entry for each tracked file that is missing, and the statements of a `.sql` file read like those of a string. Case: a tracked file taken away in a small git tree, exit 2; a `DELETE` in a `.sql` file, reported.
```

## 10. Acceptance criteria

**The issue's "Done when" lines:**

- [ ] **Every table appears with a kind, with a test.** In part: 36 more (T-1: `test_the_tables_that_no_statement_changes_are_histories`). Slice 5 ends it.
- [ ] **The check runs in shadow and its first report is posted.** Met by AD-1448.
- [ ] **Each finding is filed or declared, and then the check gates the build; a new table without an entry fails; an undeclared `UPDATE` or `DELETE` fails.** Slice 6. For the 36 tables of this slice and the two of AD-1448 that say the same, a new change in a form that the scan reads fails now (T-1: `test_a_history_says_whether_a_statement_changes_it`).

**This slice:**

- [ ] The forms of R1 that T-1 names are read or listed (`test_each_form_of_a_change_is_read`, `test_each_form_of_a_gap_is_listed_as_unseen` and the seven tests after them).
- [ ] No word between quotes, in a longer name or in the name of a parameter is taken for a statement in the cases of T-1 (`test_a_statement_inside_a_quoted_text_is_no_change`, the two tests of a BEGIN, and the four cases of `test_each_form_of_a_change_is_read` that begin with `after-with-and-`).
- [ ] The whole declaration of `identity.key-binding` is compared with its three records (T-2).
- [ ] Source that the run finds it cannot read ends it with 2 and leaves the report alone (T-1: `test_a_file_that_cannot_be_read_ends_the_run`, `test_a_source_root_without_a_module_ends_the_run`).
- [ ] The registry step of the gate has the same result (R6; T-1: `test_the_registry_check_still_passes_over_such_a_file`).
- [ ] The report's rows of changes are the same before and after (the diff of section 3).
- [ ] A declaration with "No history" records what the code does and approves nothing; those that lose a trace are items of #2333, and the comment of section 9 says both.
- [ ] The runs R1 to R6 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eleven paths: this contract, two under `scripts/`, five under `src/`, two under `tests/`, one under `docs/`.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2327 has the comment of section 9 and stays open; #2333 has the block of section 9a, and R1 and R2 of AD-1448 there name this merge and what stays.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 34 SEARCH/REPLACE blocks: 32 edit blocks, which is what the script's verdict shows, and 2 trackers (Q-GK1 and Q-GK2, whose SEARCH heading has words after it). The edit blocks: 17 in `scripts/` (S-1 two, S-2 fifteen), 14 in `src/` (S-3 seven, S-4 three, S-5 two, S-6 one, S-7 one), 1 in `tests/` (T-2), 0 in `docs/`. One new file beside this contract (T-1), which the verdict does not count as an edit block. Against r2 the labels, their number and each SEARCH are the same; the REPLACE texts of S-2.4, S-2.6, S-2.14, S-3.1, S-3.7, S-4.1, S-4.2 and T-2.1 differ, and so does T-1.

- **Paths:** eleven in C1, four in C2, fifteen in all. C1 is this contract; `scripts/check_store_registry.py`, `scripts/check_store_traces.py`; five under `src/probos/`: `storage_declarations.py`, `cognitive/storage_declarations.py`, `execution/storage_declarations.py`, `substrate/storage_declarations.py`, `admission/storage_declarations.py`; `tests/test_ad1452_store_trace_reading.py` and `tests/test_ad1196_did_key_binding.py`; and `docs/development/store-trace-report.md`.
- **Generated:** in C1 the report, by `PY scripts/check_store_traces.py --write` after the new files are staged; **it changes** (section 3). Against r2's report: five basis rows (`eviction_audit`, `qualification_session_trace`, `agent_work_notices`, `completion_calibration_outcomes`, `transfer_marks`) and two more lines in the list of what is not seen; no count. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders 2 in the tracker blocks (`YYYY-MM-DD`, as in the contracts before).
- **Tests:** T-1 16 functions, 59 cases (53 red, 6 green on the base); one existing test file changes (T-2: one assertion in one test, no case more or less); slow 0.
- **Mutants:** 31 (M1 to M31; each anchor is one line or a part of one, and no two share an Old text), control 1. Against r2: M28 to M31 are new; M11, M13 and M27 have a new Old text; M11 and M27 have more red cases. M23 is in a file that C1 does not change.
- **Focused groups:** 6 (G1 to G6), with 3, 14, 3, 6, 8 and 1 files.
- **Items for #2333:** 8 new (R1 to R8), and a line beside each of 2 of AD-1448.

**Batching:** it can share a gate with an item that does not touch its files. An item that adds or changes SQL or a declaration in the same batch runs `--write` again after it. With AD-1451 in the batch, AD-1451 goes first.

## 11. What this does not change

Any store, table, trigger, query, retention or setting; the kinds and bases that AD-1448 declared; the baseline; the rules, output and exit codes of the registry check; the steps of the gate; `SHADOW`; the erase (AD-754); criticality, retention, backup and restore as records that nothing reads; `config/system.yaml`; the screens.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `85899ddd860862553e97f62d426b3ca4b2dc986c`, tree `2a4a0777b02c0b5da2ac5a930f2c9f649de0df16`)

Read in the work tree of that commit and with `git show`. `git rev-parse` of the commit's tree gave the tree above.

**The revision** was read in the work tree of candidate r1 (commit `de8682c0f8f41df1f32bcc68d144d306843cbcb3`) and with `git show` at the base of r2, commit `2e2e8f2fe82dfbba9fb72e8f89acf4be239bb8e7`, tree `401e887464a69797a458a9bc7e96dd2084570f6f`. `git diff --stat` between `85899ddd` and `2e2e8f2f` over `scripts`, `src`, `tests`, `docs` and the two trackers shows the trackers and the ledger pair only. So each SEARCH of S-1 to S-7 and T-2 has the same text in both; the trackers' SEARCH texts are their first lines. **After round 2** the scan and the writers were read in the tree of candidate r2 (commit `f9481659008d827c5b8fc98aceab741ecd6af02e`, tree `45db50dbb473edd5578b1cb70ac27d85b1fbd175`), whose parent is that base.

**What one row of each of the 36 is, read from each statement that writes it and its callers** (one `INSERT` each, but for those named). After round 2 all 36 were read once more for a word that the writer does not establish (`from start to end`, `each`, `one`). Five bases changed; the new wording keeps the sentence that T-1 compares with the statements, so `test_a_history_says_whether_a_statement_changes_it` reads them as before:

| Store | Writers read | What came of it |
|---|---|---|
| `acm.agent-capital` | `acm.py`: `transition`, `record_commissioning` (two writers), `onboard` | `lifecycle_transitions` **changed**: commissioning rows have one state twice |
| `cognitive.eviction-audit` | `cognitive/eviction_audit.py` (two) and its callers in `cognitive/episodic.py` and `knowledge/store.py`; the loop over the tiers in `__main__.py` | `eviction_audit` **changed**, in both rounds: overwritten episodes, and a row for each tier from 2; then "attempt", because `_remove_from_live` writes the rows before it deletes and can leave an episode live after that (search `_unchanged_since_archived`), and one episode can have more than one row |
| `substrate.vessel-clock` | `substrate/vessel_clock.py`: the start, and the operator's entry | `stasis_interval` **changed**: inferred or added |
| `cognitive.qualification` | `cognitive/qualification.py`: `record_drift_check`, `save_session`, `_save_session_trace` and its caller `_session` | `qualification_session_trace` **changed**, in both rounds: no row when the sovereign id at the end differs from the one at the start. The id is read at those two moments and not between them, so the row does not show that it never changed (N2) |
| `cognitive.repair-evidence` | `cognitive/repair_evidence_store.py`: `check_and_record` (both tables) | both **changed**: the key is candidate, kind and reference |
| `execution.protected-authority` | `execution/authority.py`: the manifest and its sources; `_insert_effect_transition` and its calls | `effect_transitions` **changed**: it says transition, as the table does |
| `identity.key-binding` | `identity_key_binding.py`: `_commit_event_locked`, `record_attestation_locked`; `identity_transfer_marks.py`: `recheck` | `transfer_marks` **changed**: a row comes from a judgement that differs from the newest row, and a change between two judgements is not seen. The other two as they were |
| `workforce.work-items` | `workforce.py`: the five `INSERT`s of its tables, and the callers of `claim_work_notice` in `agent_work.py` and `agent_work_runner.py`; `economic_calibration.py`: `record_value_resolution`, `record_completion`, `_insert_spend` and the migration | `agent_work_notices` **changed**: the same claim also guards a decline and the use of an approval (search `return CONFINEMENT_ADMIT`). `completion_calibration_outcomes` **changed**: the row is written before it is known whether the outcome counts (search `if cost_bucket is not None or value_match`). The other six as they were |
| `admission.shadow-decisions`, `cognitive.drill-calendar`, `cognitive.elastic-teams`, `cognitive.procedure-challenges`, `cognitive.profile-qualifications`, `execution.command-approvals` | each `INSERT` of their 14 tables, in `admission/store.py`, `drill_calendar_store.py`, `elastic_team_store.py`, `procedure_challenges.py`, `profile_qualification_store.py` and `command_approvals.py` | as they were |

| Claim | Evidence (file: search string) |
|---|---|
| The report: 188 tables in 78 modules, 20 with a kind, 168 without; 17 changes of a history; 3 of a table that no code creates; 1 in a variable; 263 calls in 92 modules | `docs/development/store-trace-report.md`: `## Counts`, `The table is in a variable`, `263 calls` |
| 76 of the 168 are in no declaration, 92 are in one | the same file: 76 lines hold `not declared`; 92 rows of "Tables without a kind" name a store |
| 36 of the 92 have no change, 56 have | the same file: the rows that name a store and end in `none`; listed, they are the tables of `_APPENDED` in T-1 |
| 44 modules on the baseline | `docs/development/store-baseline.yaml`: `- module:`, 44 lines. Slices 4 and 5 part them as 24 and 20 modules, 48 and 28 tables, counted from the report's rows |
| The two limits | `scripts/check_store_traces.py`: `_COMMENT.sub`, `_WORDS.search(source)`, `names, _ =`, `declarations, _ =`; `scripts/check_store_registry.py`: `except (SyntaxError, UnicodeDecodeError, OSError):`, `if not src_root.is_dir():` |
| The registry check passes over a file that does not parse, by design | `scripts/check_store_registry.py`: `A file that does not parse is skipped rather than fatal` |
| A path may be declared once | the same file: `declaration-duplicate-path` |
| The gate runs the registry script and not the scan | `scripts/run_test_gate.py`: `"store-registry"`; no hit for `check_store_traces` there |
| Ten tables refuse a change by trigger | `RAISE(ABORT` in `src/probos`: 12 in `elastic_team_store.py`, 12 in `profile_qualification_store.py`, 6 in `repair_evidence_store.py`, each after `BEFORE UPDATE`, `BEFORE DELETE` or `BEFORE INSERT` of one of the ten |
| What one row of each of the 36 is | the table above |
| Restrictions have no caller in `src/` | `set_restriction` and `remove_restriction` over `src/`, `tests/`, `scripts/` and `ui/src/`: the two definitions, one comment in `cognitive/counselor.py`, and tests |
| The events of a vote and of a thread's flags are not DURABLE | `src/probos/event_persistence.py`: both names stand in `GRANDFATHERED`; `"""True when the router writes member` |
| Python allows `++` in a pattern | `pyproject.toml`: `requires-python = ">=3.12"`; possessive repeats came with 3.11 |
| The first id of a slot stays | `src/probos/acm.py`: `INSERT OR IGNORE INTO identity_mapping`, once |
| The calibration's migration copies and drops | `src/probos/economic_calibration.py`: `RENAME TO completion_value_resolutions_legacy`, `RENAME TO completion_calibration_spends_legacy`, and a `DROP TABLE` of each |
| A reset adds a row to the eviction audit for each tier from 2 up that it runs | `src/probos/__main__.py`: `INSERT INTO eviction_audit`, inside `for t in range(1, tier + 1)` |
| The layout's version is written only to a file without one | `src/probos/admission/store.py`: `if not rows:`, then `_INSERT_VERSION` |
| AD-1451's blocks in the top-level declarations | its contract, S-5: `of her models, and loses none.` and `crew_model_records (AD-1450, additive) is made by`; not the line of the companion module |
| Tests take helpers from a neighbour | `tests/`: `from tests.test_ad1320_agentic_budget_awareness import`, `from tests.test_ad1224_durable_tool_start import` |
| Restrictions, memberships, votes, archiving and flags | `src/probos/ward_room/messages.py`, `channels.py` and `threads.py` there: the search strings of section 9a. Among the calls of `_emit` in the first two none belongs to a restriction, a membership or an archiving |

## 14. Absence Verified (2027-01-01)

Each search is over the tree of the header, case ignored.

```
CLAIM: no statement of src/ changes one of the 36 tables
RUN:   Grep, src/probos, pattern: each of the 36 names on one line with SET, DELETE, REPLACE, DROP, UPDATE or RENAME,
       in either order; and the report's column "Changes in code"
FOUND: a docstring of profile_qualification_store.py and the retention note of acm.agent-capital; the two RENAME TO
       of economic_calibration.py stand on a line of their own after ALTER TABLE; "none" in all 36 rows
HOLDS: yes, by reading; T-1 holds it from now on

CLAIM: src/ holds none of the forms that the repaired scan reads in addition, so no row of a change comes
RUN:   Grep, src/probos, patterns: a verb and a quoted name; a verb and name.name; a comment /* with a verb; INDEXED BY;
       OR IGNORE, ABORT, FAIL or ROLLBACK with DO UPDATE; UPDATE name AS; a verb and %
FOUND: prose only (into "..., update %s in a log text that does not begin with it, indexed by in semantic.py)
RUN:   Grep, src/probos, pattern: a quote, then UPDATE, DELETE FROM, DROP TABLE or INTO, then %, { or the end quote
FOUND: one statement, UPDATE {table} in ward_room/messages.py, which the report lists; the others are words in code
HOLDS: yes, except for forms over two lines, where the pattern saw one line at a time; the report's diff decides

CLAIM: no change follows WITH
RUN:   Grep, src/probos, pattern: WITH name AS (
FOUND: cognitive/journal.py, cognitive/run_evidence.py, ward_room/threads.py
HOLDS: yes; the three are reads

CLAIM: src/ holds no parameter and no name with a $ that the new word boundaries tell apart, and no column begin
RUN:   Grep, candidate r2, src/probos: [:@$] before delete, insert, update, begin or do; delete, insert, update or begin
       before $; begin or do before INTEGER, TEXT, REAL or BLOB; and over src: NEW.begin, OLD.begin, OF begin
FOUND: two patterns of Python with (?:do, in cognitive_agent.py and salience.py; no SQL
HOLDS: yes, so by reading no row of the report's changes comes or goes by N1; the report's diff decides

CLAIM: no SET and no table is added in a later part
RUN:   Grep, src/probos, patterns: UPDATE name and then { or a quote and +; += and a string that begins with SET or FROM
FOUND: no such statement; the += hits add a WHERE
HOLDS: yes, for these shapes

CLAIM: no UPDATE has an alias without AS
RUN:   Grep over lines, src/probos, pattern: UPDATE name name SET
FOUND: no statement; an UPDATE OR form would show here too
HOLDS: yes

CLAIM: no file outside the scan uses _WORDS, _statements, opened["name"] or the field unread
RUN:   Grep, tests scripts .github, pattern: check_store_traces
FOUND: the script and AD-1448's test, which names none of them
HOLDS: yes

CLAIM: AD-1196's is the one existing test that a record of this slice turns red
RUN:   Grep, tests scripts src docs ui/src .github, patterns: declaration with to_dict(; asdict( or fields( with a
       declaration; STORE_DECLARATIONS; load_default_store_registry; table_records; and .to_dict() == over tests scripts src
FOUND: three whole comparisons of a real declaration (AD-1196, AD-1197, AD-1206), one of a test's own (AD-1256), the key
       in AD-1448's test; single fields in the other readers; no asdict( or fields( of a store declaration;
       json.dumps(result.report) in check_store_registry.py, whose report holds the number of declarations
HOLDS: yes, by reading; G1 and G2 run all of these files

CLAIM: src/ holds no .sql file
RUN:   git ls-tree -r --name-only 2e2e8f2f -- src, count of names that end in .sql
FOUND: 0
HOLDS: yes; T-1 holds it from now on

CLAIM: no text of src/ gets a new finding from the reading after WITH
RUN:   Grep over lines, src/probos, case as written: with, and then DELETE, INSERT, UPDATE or REPLACE INTO
FOUND: a comment, and a message in apply_patch.py that does not begin with the word
HOLDS: yes, for one line at a time; the report's diff decides

CLAIM: no refusing trigger is outside the three stores
RUN:   Grep, src/probos, pattern: RAISE\s*\(
FOUND: 30 in three files
HOLDS: yes

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py; git log --all --grep=AD-1452
FOUND: CEILING AD-1451, NEXT AD-1452; no commit
HOLDS: yes
```

**Not verified:** I ran nothing, so each count of the new report is a reading. How much longer the scan takes without the word filter is not measured; no step of the gate pays for it, and the tests of AD-1448 and of T-1 do. That SQLite wants AS before an alias of an UPDATE is from memory; the report names the other form either way. That SQLite takes only a SELECT inside a WITH is from memory too, and so is what section 2.3 says of its names: `$` inside one, `:`, `@` and `$` before that of a parameter, `begin` and `do` allowed without quotes, `update` not. The meaning of a row was read from schema, writers and declaration; of the callers, those that decide whether a row is written, and not each caller of a store's public function.

**Existing names that hold one of the letter groups this contract avoids:** `CaptureFixture` (pytest's type, in T-1), and no other.

## 15. Prior Art and Blind Spots

**Inside.** AD-1448 (the scan and its two written limits), AD-1256 (the registry), BF-942 (the marker that a prune leaves). No note of `docs/research/` was searched, because this repairs a check over this repository's own source.

**Outside.** No web search was made, for the same reason. A SQL parser was weighed and rejected (2.8).

**Blind spots, and what was decided:**

- **A scan that lost files could still write a smaller report that looks current.** The run refuses now when it finds the loss, and a test holds the committed tree to an empty list. The losses that it does not find are R7 and R8.
- **A declaration is data that other tests compare whole.** The first draft searched for readers of the modules and not for comparisons of the serialized form, and so missed AD-1196. Slices 3 to 5 search for both: AD-1197 and AD-1206 each need the same block when their tables get a kind.
- **Words in a basis that a test reads.** If somebody rewords the sentence, the test fails and its message names the words. That is wanted: the sentence is a claim.
- **A removal without a statement.** A reset deletes whole files, and a restore replaces them. The report says so above its list; considered, deferred to the ship-ledger work.
- **Two names in one file's history.** `completion_value_resolutions` is rebuilt by a migration. A migration that drops rows would look the same to the scan; slice 6 makes each such `DROP TABLE` a declared one with a reason.
- **A history may still be incomplete.** The scan sees what removes rows and not what was never written. Considered, deferred: it is the Reality Stream's question (#2310).
