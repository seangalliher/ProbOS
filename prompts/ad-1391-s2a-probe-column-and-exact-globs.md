# AD-1391 S2a (#1968): exact globs, rule 3 under open tracking with child processes, the probe's S2 column, and the four probe findings

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (round 1 of the Diff Reviewer: P-35's anchor, the probe's two "three columns" comments, the campaign rule for comment-only differences, and the S2 gate's recorded survivor; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (round 2 of the Diff Reviewer: the scope check measured against the commit's own parent, and every claim that depends on the commit chain; section 17)

**File in the repository:** `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`. Slice 1 of 2 of batch **B3** of AD-1391 part 1. The batch is S2a (this prompt), then S1c1 (`prompts/ad-1391-s1c1-module-level-edits.md`), then one broad gate (`ad-1391-b3`, section 9 here). **The S2 gate decides whether S1c1 is built** (section 8).
**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, and never use a release word (section 3). **Number:** none allocated (a slice of AD-1391).
**What it builds:** decisions 1 to 3 of the Architect's reading of the selection probe (comment 7280915042), the four injected-only findings on the status comment's "Recorded, not repaired" list, and the carried finding S3a2-R1 (this is the first B3 slice that edits `scripts/select_tests.py`).
**Base:** `282d867e16dc4543a5b1141da0b1363815d62e72` (tree `c1d8c31422ea0583a4875cc45a72245edd064324`), called R: `main` at `481c182d` (the merge of #2011), then the contract commit `84c86493` and the record commit R. **The S2a commit's parent is C0c, not R.** The chain is `R -> C0b (6537d455) -> C0c -> the S2a commit -> the S1c1 commit`; C0b and C0c are prompt-only commits that change these two B3 prompts and nothing else (`git diff --name-only 282d867e16dc4543a5b1141da0b1363815d62e72 6537d455` lists exactly the two; section 9 checks the same for C0c). So every blob below is also C0c's, and every line number, count or "once" this prompt states "at R" for one of the seven edited files holds at C0c too; R's commit id and tree are R's alone (section 14). The draft was written at `6df942d8` (after B2b, PR #2008); the five code and test files are unchanged from there to R, and `PROGRESS.md` and `DECISIONS.md` moved (PR #2009 inserted the `#1905 C1` entry after AD-1391's). Blobs at R, and so at C0c (`git rev-parse 282d867e16dc4543a5b1141da0b1363815d62e72:<path>`):
- `scripts/select_tests.py` `4c4f6ff904ee33427941b4fa38bb249026606e38` (P-1 to P-10)
- `scripts/selection_probe.py` `0bee46fbe83deeeea78b1bba128a32c338440447` (P-11 to P-21, with P-16-1 and P-19-2)
- `tests/test_ad1391_selection_probe.py` `2ca1882c16007a5c50829ceff64e1daa792e7819` (P-22 to P-28)
- `tests/test_ad1270f_impact_selector.py` `70734539785c8430c3cf120c0a132b069a96f446` (P-29 to P-32)
- `tests/test_ad1391_gate_balance_serial.py` `cd39513ffd358ae064b2bcc800c17ebd9c68ed67` (P-33, P-34)
- `PROGRESS.md` `2f557e6d7409405e45429da0b3f94d22390edc01` (P-35), `DECISIONS.md` `8fd8630fe862d64f976f38fbfc7360190fbc6274` (P-36)

**Estimated tests:** `tests/test_ad1270f_impact_selector.py` gains 22 collected; `tests/test_ad1391_selection_probe.py` gains 12 (21 to 33); `tests/test_ad1391_gate_balance_serial.py` gains 1 (9 to 10). Four existing probe tests change their expectations (P-23 to P-27: the exact-rows test and the three premise tails).
**Line endings:** every edited file is `i/lf w/crlf` (`git ls-files --eol`). The blocks are LF: match after normalising. ASCII only.

---

## 1. Problem

The probe on the pinned window (tip `53fb5cfd`, 79 merges since 2026-11-10) reads INDETERMINATE: conservative 73/79, optimistic 47/79 (status comment, S1b2 line). The reading (comment 7280915042) traced it to two places:

1. **The name index reduces a glob to its directory.** `path_names` keeps, for a literal with a wildcard and a `/` before it, only the directory before the first wildcard (`scripts/select_tests.py:810-815`), and `NameIndex.namers` names every path under that directory (`:850`). The label `"prompts/ad-*.md filenames"` (`scripts/ad_ceiling.py:108`) therefore names every file under `prompts/`. That label alone puts `data-read-by-code` on 72 of the 73 conservative fall-backs (the reading, checked by the orchestrator).
2. **Rule 3 ignores open tracking for a path that code names.** `classify_data_path` returns `data-read-by-code` whenever non-test code names the path and no test opens or names it, whatever `data_readers` holds (`:940-949`). The optimistic column assumed S2's open tracking clears that case, but no code can clear it.

The probe also has no column for the S2 decision, which the reading pre-registered: "S2 projection (open tracking with children): full X/M (P%)", where more than 70% means S2's capture is not built (decision 3).

Four injected-only findings from the S1 reviews wait on the next probe change, because any probe change reruns the probe's whole mutation campaign (status comment, "Recorded, not repaired"):
- **(a)** the probe's git honours an inherited `GIT_DIR` (or another repository-redirection variable) over `-C <repo>` (`scripts/selection_probe.py:148-155`, unchanged at this base);
- **(b)** the naming rule's 260-character bound (`select_tests.py:807`, on the normalised `value`) has no boundary case in `tests/test_ad1270f_impact_selector.py`, so a mutant using the raw length survives;
- **(c)** the probe's tests isolate git's global and system files (`tests/test_ad1391_selection_probe.py:61-77`) and check two markers (`:456-462`), but nothing shows that git reads no other file (Git for Windows before 2.24.0 also read `%PROGRAMDATA%\Git\config`);
- **(d)** nothing asserts that `hostile_git_configuration` restores the environment it found.

**S3a2-R1** (carried to "the next slice that edits `scripts/select_tests.py`"): no committed test pins a counted serial worker with valid serial evidence and missing parallel evidence (`tests/test_ad1391_gate_balance_serial.py:133-165`).

## 2. Solution

**Exact globs (decision 1).** `PathNames.glob_dirs` becomes `PathNames.globs`: the whole normalised literal, kept when it holds `*`, `?` or `[` and a `/` before the first of them. `namers` names `path` through a glob exactly when `fnmatch.fnmatchcase(path, glob)` holds. `*` still crosses `/` (`fnmatch` semantics, as `BLAST_RADIUS_PATTERNS` already relies on, `:239-243`). Every glob literal also stays in `literals`, so a path that holds a `[` itself is still named by its exact literal. The label names nothing: no tracked path ends in `.md filenames`.

**Rule 3 under open tracking with child processes (decision 2).** The map gains one optional key, `data_readers_cover_children`. `load_map` reads it as `True` only when it is JSON `true` and `data_readers` is readable; `TestMap.data_readers_cover_children` defaults to `False`. `classify_data_path` gains a keyword, `children_covered`:
1. test files open or name the path: select them (unchanged);
2. non-test code names it (or a `.py` file cannot be parsed): `data-read-by-code`, **unless** `children_covered` and `data_readers` is present;
3. the path is under `tests/` (rule 4) or `data_readers` is absent: `data-unmapped` (unchanged);
4. otherwise neutral, recorded in `details`; when code names the path, the detail names the first such file: `<path>: open tracking with child processes shows no test opens it; non-test code names it, first=<file>`.

Rule 4 stands under the flag: a `tests/` data path that only a helper names is `data-unmapped`, as S1b decided for open-tracking evidence (`:950-955` precede the evidence check). This is a test-selection heuristic in a shadow-only tool; it weakens no security, governance or audit control (decision 2).

**The probe's S2 column (decision 3).** `s1_reasons` gains `children` (default `False`); the `s2` column is the conservative column with `classify_data_path(..., {}, children_covered=True)`. So `s2` differs from `conservative` only where code alone names a data path outside `tests/`: there it is selectable. Each row line ends with ` s2=<ids>`; a `reasons s2:` line follows the optimistic one; `S2 projection (open tracking with children): full X/M (P%)` follows the optimistic summary; and after `DECISION-GATE`, a new line `S2-GATE threshold 70%: PROCEED|STOP` (`s2_decision`, integers: PROCEED exactly when `100 * X <= 70 * M`).
- **Against the pre-registered wording.** The reading defined the column as "the conservative column with `data-read-by-code` cleared". The column built here keeps rule 4 for a `tests/` path that only code names. That can only add full merges, never remove one, so it cannot move the reading toward PROCEED. The column measures the rule S2a builds.

**`SELECTOR_VERSION` becomes `ad-1391.2`.** The meaning of a map changes (a new coverage key), and naming changes, so a map stamped `ad-1391.1` fires `map-schema`. No map exists today.

**Finding (a).** `REPOSITORY_VARIABLES` lists the 15 names `git rev-parse --local-env-vars` prints on this host's git 2.53.0, plus `GIT_INTERNAL_SUPER_PREFIX`, which older gits list (keeping it is harmless). `git_environment(environ)` returns `environ` without them, and `GitObjects.run` passes it as `env`. A test runs the probe with `GIT_DIR`, `GIT_COMMON_DIR` or `GIT_OBJECT_DIRECTORY` aimed at another repository and gets the planted run's bytes. A second test checks that the constant covers every variable the running git lists (a subset, so an older or newer git on CI passes).
**Finding (b).** Three cases in the naming table: a 260-character literal names its path; the same path padded to 267 raw characters (`"  ./<path>/  "`) still names it; a 261-character literal names nothing.
**Finding (c).** A test lists `git config --list --show-origin -z` in the module's environment (outside any repository, through `GIT_CEILING_DIRECTORIES`) and requires the file origins to be exactly the module's two files, and every origin a file or the command line. On an affected git, the extra file is then named by a failing test instead of being read in silence. Git for Windows 2.24.0 moved its system configuration and stopped splitting it with `C:\ProgramData\Git\config` (release notes, section 16). The module's fixture is not changed: setting `GIT_CONFIG_NOSYSTEM` would also stop the hostile system file the tests depend on.
**Finding (d).** A test drives `hostile_git_configuration.__wrapped__(tmp_path_factory)` by hand. A sentinel `GIT_` variable is gone and `GIT_CONFIG_GLOBAL` differs inside it, and after the generator ends the environment equals what it was before.
**S3a2-R1.** A sixth case of `test_a_counted_serial_worker_needs_its_evidence`, `missing-parallel`: the parallel directory is removed and the serial evidence is valid. It expects `missing ['gw0', 'gw1'], unexpected []`.

**What S2a can and cannot show.** No map exists, and none has a capture or the coverage flag. S2a exercises the rule with fake maps (`TestMap` objects in synthetic repositories, and map files for `load_map`) and with the probe's projection on the pinned window, which takes open tracking as present and empty. **Only S2b's capture can show** that the audit hook sees opens in Python child processes, what `data_readers` really holds, and the fall-back rate with a real map.

**What S2a leaves in the map schema for S2b:** the keys `data_readers` (path to the test files that opened it, S1b) and `data_readers_cover_children` (`true` only when the hook ran in every Python child of the capture). `capture_map` writes neither today, and S2a does not change it. `SCHEMA_VERSION` stays 1 and `MAP_VERSION` stays `"1"`: both keys are optional and default to "no evidence". The requirements this leaves for S2b are in section 16 (S2a-C1 to S2a-C4).

**Heavier designs rejected:**
- *A whitespace or "looks like prose" filter on glob literals.* `prompts/ad-*.md` without the suffix would still name every prompt under the directory reduction (the reading, decision 1). Exact matching settles both.
- *A separate S2 probe script or a `--s2` flag.* The column must call the selector's own `classify_data_path`, as the other S1 columns do. A fourth column on the same run keeps one pinned output.
- *Clearing rule 4 too under the flag.* That would make S2a's rule weaker than S1b's decision for `tests/` data, with no evidence about collection-time opens (S2a-C2).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | Apply P-1 to P-34, with their sub-pairs, on the base. Each SEARCH occurs once at its turn (section 14). |
| 2 | Builder | Run the focused command (section 6). Record the sha256 of the five edited code and test files, then run the mutation campaign (section 7). |
| 3 | Builder | **The real-tip run** (section 8, step 1), read-only. Paste its whole output and its last line into the build report. |
| 4 | Builder | Apply P-35 and P-36, regenerate the AD ledger pair (section 10), and commit with explicit paths: `AD-1391 S2a: exact globs, rule 3 under open tracking with child processes, the probe's S2 column and its gate (Refs #1968)`. Run `git diff --cached --stat` first. |
| 5 | Orchestrator | One focused check on the frozen candidate (section 6); rerun the real-tip run and compare its sha256 with the Builder's (a difference is a hard stop for the Architect). Then the Diff Reviewer (section 11). |
| 6 | Orchestrator | **The S2 gate** (section 8, step 2): on PROCEED, build S1c1; on STOP, do not start S1c1 (section 8). |

The commit and PR text must not hold `fix`, `close` or `resolve`, even inside another word (`fixture`, `prefix`, `closed`). The subject above holds none.

## 4. Builder: may and may not

**May:** wrap long lines and adjust comments and docstrings, keeping every string a test asserts and every fact a comment states; order new tests within their file.
**May not:**
- edit any file outside the base list, or `scripts/ad_ceiling.py`, `scripts/run_test_gate.py`, `scripts/_gate_timing.py`, `scripts/nightly_gate.py` or `scripts/nightly_status.py`;
- change `gate_balance`, `_attach_busy` or `_serial_worker` (S3a2's code; P-33 and P-34 add a test case only);
- change `EXPECTED`, `SUMMARY`, a planted change, the frozen AD-1270f tuples or an expected premise line to make a test pass. A mismatch is a hard stop for the Architect, with the actual and expected lines;
- run the probe with a `--tip`, `--since` or `--expect-ad1270f` other than section 8's, or against a repository other than `D:/ProbOS`;
- commit the probe's output, a mutant, a `.mutbak` or a measurement file; stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop: report it and do not improvise.

## 5. Implementation

### Section 1: the version and the glob constant (`scripts/select_tests.py`)

**P-1** (`scripts/select_tests.py`, `SELECTOR_VERSION`)

SEARCH:
```
#: ``ad-1391.1``: the change set is the change's own diff (AD-1391 S1a, #1968).
SELECTOR_VERSION = "ad-1391.1"
```
REPLACE:
```
#: ``ad-1391.1``: the change set is the change's own diff (AD-1391 S1a, #1968).
#: ``ad-1391.2``: a glob names exactly the paths it matches, and rule 3 reads
#: the map's ``data_readers_cover_children`` flag (AD-1391 S2a).
SELECTOR_VERSION = "ad-1391.2"
```

**P-2** (`scripts/select_tests.py`, `_GLOB_CHARACTERS`)

SEARCH:
```
#: A literal holding any of these is a glob; the directory before the first
#: one names every path under it.
_GLOB_CHARACTERS = "*?["
```
REPLACE:
```
#: A literal holding any of these, with a ``/`` before the first, is a glob: it
#: names exactly the paths ``fnmatch.fnmatchcase`` matches (AD-1391 S2a).
_GLOB_CHARACTERS = "*?["
```

### Section 2: the name index keeps globs whole (`scripts/select_tests.py`)

**P-3** (`scripts/select_tests.py`, `PathNames`)

SEARCH:
```
    literals: frozenset[str]
    glob_dirs: frozenset[str]
```
REPLACE:
```
    literals: frozenset[str]
    #: AD-1391 S2a: each glob literal whole (a wildcard with a ``/`` before it).
    globs: frozenset[str]
```

**P-4** (`scripts/select_tests.py`, `path_names`)

SEARCH:
```
    AST only: a name in a comment is never seen, and a docstring or a message
    never equals a path, because a literal names a path only as a whole. A
    glob such as ``prompts/*.md`` also yields the directory before its first
    wildcard. ``None`` when ``source`` cannot be parsed: the caller treats the
    file as code that may name anything.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    literals: set[str] = set()
    glob_dirs: set[str] = set()
```
REPLACE:
```
    AST only: a name in a comment is never seen, and a docstring or a message
    never equals a path, because a literal names a path only as a whole. A
    glob such as ``prompts/ad-*.md``, with a ``/`` before its first wildcard,
    is also kept whole in ``globs``: it names exactly the paths
    ``fnmatch.fnmatchcase`` matches (AD-1391 S2a). ``None`` when ``source``
    cannot be parsed: the caller treats the file as code that may name
    anything.
    """
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return None
    literals: set[str] = set()
    globs: set[str] = set()
```

**P-5** (`scripts/select_tests.py`, the end of `path_names`)

SEARCH:
```
        if cut >= 0 and "/" in value[:cut]:
            glob_dirs.add(value[:cut].rsplit("/", 1)[0])
    return PathNames(frozenset(literals), frozenset(glob_dirs))
```
REPLACE:
```
        if cut >= 0 and "/" in value[:cut]:
            globs.add(value)
    return PathNames(frozenset(literals), frozenset(globs))
```

**P-6** (`scripts/select_tests.py`, `NameIndex.namers`)

SEARCH:
```
        """Files with a literal naming ``path``: the exact path, a directory
        prefix of at least two segments, a glob's directory, or a distinctive
        basename."""
```
REPLACE:
```
        """Files with a literal naming ``path``: the exact path, a directory
        prefix of at least two segments, a glob that matches it
        (``fnmatch.fnmatchcase``; AD-1391 S2a), or a distinctive basename."""
```

**P-7** (`scripts/select_tests.py`, the match in `namers`)

SEARCH:
```
                or any(path.startswith(f"{folder}/") for folder in names.glob_dirs)
```
REPLACE:
```
                or any(fnmatch.fnmatchcase(path, glob) for glob in names.globs)
```

### Section 3: rule 3 under open tracking with child processes (`scripts/select_tests.py`)

**P-8** (`scripts/select_tests.py`, `classify_data_path`, whole function)

SEARCH:
```
def classify_data_path(
    path: str,
    index: NameIndex | None,
    data_readers: dict[str, tuple[str, ...]] | None,
) -> DataDisposition:
    """Rules 3 and 4 of AD-1391 (#1968) for one changed non-``.py`` path.

    1. Test files open it (``data_readers``) or name it: select them.
    2. Otherwise non-test code names it, or a ``.py`` file that cannot be
       parsed might: ``data-read-by-code``.
    3. Otherwise it is under ``tests/`` (rule 4), or the map has no
       open-tracking evidence (every v1 map): ``data-unmapped``.
    4. Otherwise neutral: the evidence shows nothing opens or names it.
    """
```
REPLACE:
```
def classify_data_path(
    path: str,
    index: NameIndex | None,
    data_readers: dict[str, tuple[str, ...]] | None,
    *,
    children_covered: bool = False,
) -> DataDisposition:
    """Rules 3 and 4 of AD-1391 (#1968) for one changed non-``.py`` path.

    1. Test files open it (``data_readers``) or name it: select them.
    2. Otherwise non-test code names it, or a ``.py`` file that cannot be
       parsed might: ``data-read-by-code``, unless ``children_covered`` and
       ``data_readers`` is present (AD-1391 S2a): the open tracking then
       covered Python child processes and saw no test open the path, so code
       that names it is no evidence that a test reads it.
    3. Otherwise it is under ``tests/`` (rule 4), or the map has no
       open-tracking evidence (every v1 map): ``data-unmapped``.
    4. Otherwise neutral: the evidence shows nothing opens it, and the
       detail names the first file of code that names it, if any.
    """
```

**P-9** (`scripts/select_tests.py`, the code branch and the neutral end of `classify_data_path`)

SEARCH:
```
    if code:
        return DataDisposition(
            path,
            "data-read-by-code",
            f"{path}: no test file opens or names it, and non-test code may "
            f"read it, first={code[0]}",
        )
    if path.startswith("tests/"):
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: under tests/, and no test file opens or names it",
        )
    if data_readers is None:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: no test file names it and the map has no open-tracking "
            "evidence",
        )
    return DataDisposition(
```
REPLACE:
```
    if code and not (children_covered and data_readers is not None):
        return DataDisposition(
            path,
            "data-read-by-code",
            f"{path}: no test file opens or names it, and non-test code may "
            f"read it, first={code[0]}",
        )
    if path.startswith("tests/"):
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: under tests/, and no test file opens or names it",
        )
    if data_readers is None:
        return DataDisposition(
            path,
            "data-unmapped",
            f"{path}: no test file names it and the map has no open-tracking "
            "evidence",
        )
    if code:
        return DataDisposition(
            path,
            "",
            f"{path}: open tracking with child processes shows no test opens "
            f"it; non-test code names it, first={code[0]}",
            neutral=True,
        )
    return DataDisposition(
```

### Section 4: the map's coverage flag (`scripts/select_tests.py`)

**P-10** (`scripts/select_tests.py`, `TestMap`)

SEARCH:
```
    #: no path can be neutral. S2's audit hook fills it; ``MAP_VERSION`` stays
    #: ``"1"`` because the field is optional.
    data_readers: dict[str, tuple[str, ...]] | None = None
```
REPLACE:
```
    #: no path can be neutral. S2's audit hook fills it; ``MAP_VERSION`` stays
    #: ``"1"`` because the field is optional.
    data_readers: dict[str, tuple[str, ...]] | None = None
    #: AD-1391 S2a: true only when that open tracking also covered every Python
    #: child process of the capture (map key ``data_readers_cover_children``,
    #: JSON ``true`` exactly, beside readable ``data_readers``). Then a path that
    #: only non-test code names, and no test opened, is neutral instead of
    #: ``data-read-by-code``. S2b's capture sets it.
    data_readers_cover_children: bool = False
```

**P-10-1** (`scripts/select_tests.py`, `load_map` reads the flag)

SEARCH:
```
        data_readers = {
            str(name).replace("\\", "/"): tuple(
                sorted(str(found).replace("\\", "/") for found in files)
            )
            for name, files in readers_raw.items()
        }
    return (
        TestMap(
```
REPLACE:
```
        data_readers = {
            str(name).replace("\\", "/"): tuple(
                sorted(str(found).replace("\\", "/") for found in files)
            )
            for name, files in readers_raw.items()
        }
    # AD-1391 S2a: the coverage flag counts only as JSON ``true`` beside
    # readable evidence; anything else is no coverage.
    cover_children = (
        data_readers is not None
        and payload.get("data_readers_cover_children") is True
    )
    return (
        TestMap(
```

**P-10-2** (`scripts/select_tests.py`, `load_map` passes it)

SEARCH:
```
            data_readers=data_readers,
        ),
        [],
    )
```
REPLACE:
```
            data_readers=data_readers,
            data_readers_cover_children=cover_children,
        ),
        [],
    )
```

**P-10-3** (`scripts/select_tests.py`, `select` passes it to rule 3)

SEARCH:
```
            disposition = classify_data_path(path, names, test_map.data_readers)
```
REPLACE:
```
            disposition = classify_data_path(
                path,
                names,
                test_map.data_readers,
                children_covered=test_map.data_readers_cover_children,
            )
```

**P-10-4** (`scripts/select_tests.py`, the module docstring's rule 3 sentence)

SEARCH:
```
    (:func:`classify_data_path`): the test files that open or name the path
    are selected; a path only code names fails broad (``data-read-by-code``);
    a path nothing names fails broad (``data-unmapped``) unless the map's
    open-tracking evidence shows nothing opens it, and then it is neutral,
    recorded in ``details``.
```
REPLACE:
```
    (:func:`classify_data_path`): the test files that open or name the path
    are selected; a path only code names fails broad (``data-read-by-code``)
    unless that evidence covered Python child processes (AD-1391 S2a); a path
    nothing names fails broad (``data-unmapped``) unless the map's
    open-tracking evidence shows nothing opens it, and then it is neutral,
    recorded in ``details``.
```

### Section 5: the probe (`scripts/selection_probe.py`)

**P-11** (`scripts/selection_probe.py`, the module docstring)

SEARCH:
```
For every first-parent ``Merge pull request #`` merge of a pinned tip since a
date, the probe classifies the merge's own change (first parent to merge) in
three columns and counts how many would run the full suite:
```
REPLACE:
```
For every first-parent ``Merge pull request #`` merge of a pinned tip since a
date, the probe classifies the merge's own change (first parent to merge) in
four columns and counts how many would run the full suite:
```

**P-12** (`scripts/selection_probe.py`, the column list and the gate text)

SEARCH:
```
* ``optimistic``: S1's map-independent rules only.

The S1 columns call the selector's own functions (``select_tests.py``, loaded
by path from this directory), so the probe cannot drift from the rules it
projects. Open tracking is taken as present and empty (``data_readers={}``),
and a modified ``src/probos`` module as measured with contexts: the
import-time-only case needs a map.

Read-only, git objects only: the probe imports only the standard library,
never reads the working tree, and gives byte-identical output for the same
objects and tip. A failed premise prints ``PREMISE FAILED: <reason>`` and exits
2, and the decision gate is then not printed. The gate (70%) reads PROCEED when
the conservative figure is at most 70%, STOP when the optimistic figure is
above it, and INDETERMINATE otherwise.
"""
```
REPLACE:
```
* ``optimistic``: S1's map-independent rules only.
* ``s2`` (AD-1391 S2a): the conservative column with rule 3 under S2's open
  tracking with child processes (``children_covered``): a data path that only
  code names is selectable, unless it is under ``tests/`` (rule 4).

The S1 columns call the selector's own functions (``select_tests.py``, loaded
by path from this directory), so the probe cannot drift from the rules it
projects. Open tracking is taken as present and empty (``data_readers={}``),
and a modified ``src/probos`` module as measured with contexts: the
import-time-only case needs a map.

Read-only, git objects only: the probe imports only the standard library,
never reads the working tree, and gives byte-identical output for the same
objects and tip. Git runs without the variables that point it at another
repository (``REPOSITORY_VARIABLES``), so ``--repo`` decides what is read. A
failed premise prints ``PREMISE FAILED: <reason>`` and exits 2, and no gate is
then printed. The gate (70%) reads PROCEED when the conservative figure is at
most 70%, STOP when the optimistic figure is above it, and INDETERMINATE
otherwise. The S2 gate (pre-registered by the Architect's reading of
2026-11-30) reads PROCEED when the ``s2`` figure is at most 70% and STOP
otherwise; STOP means S2's capture is not built.
"""
```

**P-13** (`scripts/selection_probe.py`, imports)

SEARCH:
```
import argparse
import importlib.util
import re
```
REPLACE:
```
import argparse
import importlib.util
import os
import re
```

**P-14** (`scripts/selection_probe.py`, typing import)

SEARCH:
```
from typing import Iterable, Sequence
```
REPLACE:
```
from typing import Iterable, Mapping, Sequence
```

**P-15** (`scripts/selection_probe.py`, the repository variables)

SEARCH:
```
THRESHOLD_PERCENT = 70
MERGE_PREFIX = "Merge pull request #"
SOURCE_PREFIX = "src/probos/"
_FULL_SHA = re.compile(r"[0-9a-f]{40}")
```
REPLACE:
```
THRESHOLD_PERCENT = 70
MERGE_PREFIX = "Merge pull request #"
SOURCE_PREFIX = "src/probos/"
_FULL_SHA = re.compile(r"[0-9a-f]{40}")

#: Variables that point git at another repository, object store, index or
#: configuration: ``git rev-parse --local-env-vars`` on git 2.53.0, plus
#: ``GIT_INTERNAL_SUPER_PREFIX``, which older gits list. An inherited one would
#: override ``-C <repo>`` (AD-1391 S2a, finding (a) of the S1 reviews).
REPOSITORY_VARIABLES: tuple[str, ...] = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_INTERNAL_SUPER_PREFIX",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)


def git_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """``environ`` without :data:`REPOSITORY_VARIABLES`, for the probe's git."""
    return {
        key: value for key, value in environ.items() if key not in REPOSITORY_VARIABLES
    }
```

**P-16** (`scripts/selection_probe.py`, `GitObjects.run`)

SEARCH:
```
            completed = subprocess.run(
                ["git", "-C", str(self.repo), *arguments],
                input=stdin,
                capture_output=True,
                check=False,
            )
```
REPLACE:
```
            completed = subprocess.run(
                ["git", "-C", str(self.repo), *arguments],
                input=stdin,
                capture_output=True,
                check=False,
                env=git_environment(os.environ),
            )
```

**P-16-1** (`scripts/selection_probe.py`, the section comment above the columns; a comment only, added in round 1)

SEARCH:
```
# ---------------------------------------------------------------------------
# The three columns
# ---------------------------------------------------------------------------
```
REPLACE:
```
# ---------------------------------------------------------------------------
# The four columns
# ---------------------------------------------------------------------------
```

**P-17** (`scripts/selection_probe.py`, `s1_reasons` signature and docstring)

SEARCH:
```
    index: selector.NameIndex,
    *,
    optimistic: bool,
) -> tuple[str, ...]:
    """S1's reason ids for one merge, from the selector's own functions.

    ``sources`` maps each changed, non-deleted ``.py`` path to its new content
    (``None`` and the error when it cannot be decoded); ``index`` is the
    merge's name index. The conservative column counts every map-dependent
    unknown as full, the optimistic one none (module docstring). ``hub`` is
    the probe's own id for a hub pattern, not a selector rule id.
    """
```
REPLACE:
```
    index: selector.NameIndex,
    *,
    optimistic: bool,
    children: bool = False,
) -> tuple[str, ...]:
    """S1's reason ids for one merge, from the selector's own functions.

    ``sources`` maps each changed, non-deleted ``.py`` path to its new content
    (``None`` and the error when it cannot be decoded); ``index`` is the
    merge's name index. The conservative column counts every map-dependent
    unknown as full, the optimistic one none (module docstring). ``hub`` is
    the probe's own id for a hub pattern, not a selector rule id.
    ``children`` reads rule 3 under open tracking with child processes (the
    ``s2`` column, AD-1391 S2a).
    """
```

**P-18** (`scripts/selection_probe.py`, the data rule in `s1_reasons`)

SEARCH:
```
    for path in selector.data_paths(paths):
        rule = selector.classify_data_path(path, index, {}).rule
```
REPLACE:
```
    for path in selector.data_paths(paths):
        rule = selector.classify_data_path(
            path, index, {}, children_covered=children
        ).rule
```

**P-19** (`scripts/selection_probe.py`, `Row` and `measure_merge`)

SEARCH:
```
    ad1270f: tuple[str, ...]
    conservative: tuple[str, ...]
    optimistic: tuple[str, ...]
```
REPLACE:
```
    ad1270f: tuple[str, ...]
    conservative: tuple[str, ...]
    optimistic: tuple[str, ...]
    s2: tuple[str, ...]
```

**P-19-1** (`scripts/selection_probe.py`, the row's fourth column)

SEARCH:
```
        s1_reasons(entries, sources, index, optimistic=False),
        s1_reasons(entries, sources, index, optimistic=True),
    )
```
REPLACE:
```
        s1_reasons(entries, sources, index, optimistic=False),
        s1_reasons(entries, sources, index, optimistic=True),
        s1_reasons(entries, sources, index, optimistic=False, children=True),
    )
```

**P-19-2** (`scripts/selection_probe.py`, `measure_merge`'s docstring; a docstring only, added in round 1)

SEARCH:
```
    """One merge's row: its first-parent diff, classified in three columns."""
```
REPLACE:
```
    """One merge's row: its first-parent diff, classified in four columns."""
```

**P-20** (`scripts/selection_probe.py`, the S2 gate)

SEARCH:
```
    if 100 * optimistic_full > THRESHOLD_PERCENT * merges:
        return "STOP"
    return "INDETERMINATE"
```
REPLACE:
```
    if 100 * optimistic_full > THRESHOLD_PERCENT * merges:
        return "STOP"
    return "INDETERMINATE"


def s2_decision(full: int, merges: int) -> str:
    """The pre-registered S2 gate (AD-1391 S2a), compared in integers: at or
    below 70% of the merges full, S2's capture is built; above it, it is not."""
    return "PROCEED" if 100 * full <= THRESHOLD_PERCENT * merges else "STOP"
```

**P-21** (`scripts/selection_probe.py`, the report's rows and summary)

SEARCH:
```
    full_optimistic = sum(1 for row in rows if row.optimistic)
    lines = [
        f"selection-probe {selector.SELECTOR_VERSION} tip={tip} "
        f"since={since.isoformat()} merges={count}"
    ]
    lines.extend(
        f"{row.merge.sha} pr=#{row.merge.pr} files={row.files} "
        f"ad1270f={_ids(row.ad1270f)} conservative={_ids(row.conservative)} "
        f"optimistic={_ids(row.optimistic)}"
        for row in rows
    )
    lines.append(f"unparsed .py files at tip: {unparsed}")
    lines.append(_reasons_line("ad1270f", [row.ad1270f for row in rows]))
    lines.append(_reasons_line("conservative", [row.conservative for row in rows]))
    lines.append(_reasons_line("optimistic", [row.optimistic for row in rows]))
    lines.append(f"AD-1270f rules: full {full_ad1270f}/{count}")
    lines.append(
        f"S1 conservative (hubs full): full {full_conservative}/{count} "
        f"({percent(full_conservative, count)})"
    )
    lines.append(
        f"S1 optimistic (hubs measured): full {full_optimistic}/{count} "
        f"({percent(full_optimistic, count)})"
    )
```
REPLACE:
```
    full_optimistic = sum(1 for row in rows if row.optimistic)
    full_s2 = sum(1 for row in rows if row.s2)
    lines = [
        f"selection-probe {selector.SELECTOR_VERSION} tip={tip} "
        f"since={since.isoformat()} merges={count}"
    ]
    lines.extend(
        f"{row.merge.sha} pr=#{row.merge.pr} files={row.files} "
        f"ad1270f={_ids(row.ad1270f)} conservative={_ids(row.conservative)} "
        f"optimistic={_ids(row.optimistic)} s2={_ids(row.s2)}"
        for row in rows
    )
    lines.append(f"unparsed .py files at tip: {unparsed}")
    lines.append(_reasons_line("ad1270f", [row.ad1270f for row in rows]))
    lines.append(_reasons_line("conservative", [row.conservative for row in rows]))
    lines.append(_reasons_line("optimistic", [row.optimistic for row in rows]))
    lines.append(_reasons_line("s2", [row.s2 for row in rows]))
    lines.append(f"AD-1270f rules: full {full_ad1270f}/{count}")
    lines.append(
        f"S1 conservative (hubs full): full {full_conservative}/{count} "
        f"({percent(full_conservative, count)})"
    )
    lines.append(
        f"S1 optimistic (hubs measured): full {full_optimistic}/{count} "
        f"({percent(full_optimistic, count)})"
    )
    lines.append(
        f"S2 projection (open tracking with children): full {full_s2}/{count} "
        f"({percent(full_s2, count)})"
    )
```

**P-21-1** (`scripts/selection_probe.py`, the S2 gate line)

SEARCH:
```
    lines.append(
        f"DECISION-GATE threshold {THRESHOLD_PERCENT}%: "
        f"{decision(full_conservative, full_optimistic, count)}"
    )
    return lines, 0
```
REPLACE:
```
    lines.append(
        f"DECISION-GATE threshold {THRESHOLD_PERCENT}%: "
        f"{decision(full_conservative, full_optimistic, count)}"
    )
    lines.append(
        f"S2-GATE threshold {THRESHOLD_PERCENT}%: {s2_decision(full_s2, count)}"
    )
    return lines, 0
```

### Section 6: the probe's tests (`tests/test_ad1391_selection_probe.py`)

**P-22** (`tests/test_ad1391_selection_probe.py`, the module docstring)

SEARCH:
```
A synthetic repository holds 14 planted ``Merge pull request`` merges, one per
situation the probe's three columns must tell apart, and three commits the
```
REPLACE:
```
A synthetic repository holds 14 planted ``Merge pull request`` merges, one per
situation the probe's four columns must tell apart, and three commits the
```

**P-23** (`tests/test_ad1391_selection_probe.py`, `EXPECTED` and `SUMMARY`)

SEARCH:
```
#: (files, ad1270f, conservative, optimistic) per planted merge, in order.
EXPECTED: tuple[tuple[int, str, str, str], ...] = (
    (1, "selectable", "selectable", "selectable"),
    (1, "selectable", "process-code,unknown-module", "process-code"),
    (1, "selectable", "storage-code,unknown-module", "storage-code"),
    (1, "selectable", "dynamic-import,unknown-module", "dynamic-import"),
    (1, "unknown-module", "blast-radius", "blast-radius"),
    (1, "blast-radius", "hub", "selectable"),
    (1, "unknown-module", "selectable", "selectable"),
    (1, "unknown-module", "data-read-by-code", "selectable"),
    (1, "unknown-module", "selectable", "selectable"),
    (2, "unknown-module", "data-unmapped,unknown-module", "data-unmapped"),
    (
        1,
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
    ),
    (1, "change-deleted", "change-deleted", "selectable"),
    (1, "change-deleted,unknown-module", "selectable", "selectable"),
    (1, "unknown-module", "unknown-module", "unknown-module"),
)

SUMMARY: tuple[str, ...] = (
    "unparsed .py files at tip: 0",
    "reasons ad1270f: blast-radius=1 change-deleted=2 selector-self-change=1 "
    "unknown-module=8",
    "reasons conservative: blast-radius=1 change-deleted=1 data-read-by-code=1 "
    "data-unmapped=1 dynamic-import=1 hub=1 process-code=1 "
    "selector-self-change=1 storage-code=1 unknown-module=6",
    "reasons optimistic: blast-radius=1 data-unmapped=1 dynamic-import=1 "
    "process-code=1 selector-self-change=1 storage-code=1 unknown-module=2",
    "AD-1270f rules: full 10/14",
    "S1 conservative (hubs full): full 10/14 (71.4%)",
    "S1 optimistic (hubs measured): full 7/14 (50.0%)",
)
```
REPLACE:
```
#: (files, ad1270f, conservative, optimistic, s2) per planted merge, in order.
#: s2 (AD-1391 S2a) is the conservative column, except merge 8: only code
#: names data/settings.json, and open tracking with children clears that.
EXPECTED: tuple[tuple[int, str, str, str, str], ...] = (
    (1, "selectable", "selectable", "selectable", "selectable"),
    (
        1,
        "selectable",
        "process-code,unknown-module",
        "process-code",
        "process-code,unknown-module",
    ),
    (
        1,
        "selectable",
        "storage-code,unknown-module",
        "storage-code",
        "storage-code,unknown-module",
    ),
    (
        1,
        "selectable",
        "dynamic-import,unknown-module",
        "dynamic-import",
        "dynamic-import,unknown-module",
    ),
    (1, "unknown-module", "blast-radius", "blast-radius", "blast-radius"),
    (1, "blast-radius", "hub", "selectable", "hub"),
    (1, "unknown-module", "selectable", "selectable", "selectable"),
    (1, "unknown-module", "data-read-by-code", "selectable", "selectable"),
    (1, "unknown-module", "selectable", "selectable", "selectable"),
    (
        2,
        "unknown-module",
        "data-unmapped,unknown-module",
        "data-unmapped",
        "data-unmapped,unknown-module",
    ),
    (
        1,
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
        "selector-self-change,unknown-module",
    ),
    (1, "change-deleted", "change-deleted", "selectable", "change-deleted"),
    (1, "change-deleted,unknown-module", "selectable", "selectable", "selectable"),
    (1, "unknown-module", "unknown-module", "unknown-module", "unknown-module"),
)

SUMMARY: tuple[str, ...] = (
    "unparsed .py files at tip: 0",
    "reasons ad1270f: blast-radius=1 change-deleted=2 selector-self-change=1 "
    "unknown-module=8",
    "reasons conservative: blast-radius=1 change-deleted=1 data-read-by-code=1 "
    "data-unmapped=1 dynamic-import=1 hub=1 process-code=1 "
    "selector-self-change=1 storage-code=1 unknown-module=6",
    "reasons optimistic: blast-radius=1 data-unmapped=1 dynamic-import=1 "
    "process-code=1 selector-self-change=1 storage-code=1 unknown-module=2",
    "reasons s2: blast-radius=1 change-deleted=1 data-unmapped=1 "
    "dynamic-import=1 hub=1 process-code=1 selector-self-change=1 "
    "storage-code=1 unknown-module=6",
    "AD-1270f rules: full 10/14",
    "S1 conservative (hubs full): full 10/14 (71.4%)",
    "S1 optimistic (hubs measured): full 7/14 (50.0%)",
    "S2 projection (open tracking with children): full 9/14 (64.3%)",
)
```

**P-24** (`tests/test_ad1391_selection_probe.py`, the exact-rows test)

SEARCH:
```
    rows = [
        f"{sha} pr=#{100 + number} files={files} ad1270f={ad1270f} "
        f"conservative={conservative} optimistic={optimistic}"
        for number, (sha, (files, ad1270f, conservative, optimistic)) in enumerate(
            zip(merges, EXPECTED), start=1
        )
    ]
    expected = [
        f"selection-probe {probe.selector.SELECTOR_VERSION} tip={tip} "
        "since=2026-11-10 merges=14",
        *rows,
        *SUMMARY,
        "DECISION-GATE threshold 70%: INDETERMINATE",
    ]
```
REPLACE:
```
    rows = [
        f"{sha} pr=#{100 + number} files={files} ad1270f={ad1270f} "
        f"conservative={conservative} optimistic={optimistic} s2={s2}"
        for number, (sha, (files, ad1270f, conservative, optimistic, s2)) in enumerate(
            zip(merges, EXPECTED), start=1
        )
    ]
    expected = [
        f"selection-probe {probe.selector.SELECTOR_VERSION} tip={tip} "
        "since=2026-11-10 merges=14",
        *rows,
        *SUMMARY,
        "DECISION-GATE threshold 70%: INDETERMINATE",
        "S2-GATE threshold 70%: PROCEED",
    ]
```

**P-25** (`tests/test_ad1391_selection_probe.py`, premise two's tail)

SEARCH:
```
    assert lines[-3:] == [
        "S1 optimistic (hubs measured): full 7/14 (50.0%)",
        "PREMISE FAILED: 14 merges since 2026-11-10, fewer than --min-merges 15",
        "",
    ]
    assert not any(line.startswith("DECISION-GATE") for line in lines)
```
REPLACE:
```
    assert lines[-3:] == [
        "S2 projection (open tracking with children): full 9/14 (64.3%)",
        "PREMISE FAILED: 14 merges since 2026-11-10, fewer than --min-merges 15",
        "",
    ]
    assert not any(line.startswith(("DECISION-GATE", "S2-GATE")) for line in lines)
```

**P-26** (`tests/test_ad1391_selection_probe.py`, premises four and five)

SEARCH:
```
    assert _lines(output)[-6:] == [
        "AD-1270f rules: full 1/1",
        "S1 conservative (hubs full): full 1/1 (100.0%)",
        "S1 optimistic (hubs measured): full 1/1 (100.0%)",
```
REPLACE:
```
    assert _lines(output)[-7:] == [
        "AD-1270f rules: full 1/1",
        "S1 conservative (hubs full): full 1/1 (100.0%)",
        "S1 optimistic (hubs measured): full 1/1 (100.0%)",
        "S2 projection (open tracking with children): full 1/1 (100.0%)",
```

**P-27** (`tests/test_ad1391_selection_probe.py`, premise five's window)

SEARCH:
```
        f"{merges[0]} pr=#101 files=1 ad1270f=unknown-module "
        "conservative=data-read-by-code optimistic=selectable",
        f"{merges[1]} pr=#102 files=1 ad1270f=unknown-module "
        "conservative=unknown-module optimistic=unknown-module",
        "unparsed .py files at tip: 0",
        "reasons ad1270f: unknown-module=2",
        "reasons conservative: data-read-by-code=1 unknown-module=1",
        "reasons optimistic: unknown-module=1",
        "AD-1270f rules: full 2/2",
        "S1 conservative (hubs full): full 2/2 (100.0%)",
        "S1 optimistic (hubs measured): full 1/2 (50.0%)",
        "DECISION-GATE threshold 70%: INDETERMINATE",
    ]
```
REPLACE:
```
        f"{merges[0]} pr=#101 files=1 ad1270f=unknown-module "
        "conservative=data-read-by-code optimistic=selectable s2=selectable",
        f"{merges[1]} pr=#102 files=1 ad1270f=unknown-module "
        "conservative=unknown-module optimistic=unknown-module s2=unknown-module",
        "unparsed .py files at tip: 0",
        "reasons ad1270f: unknown-module=2",
        "reasons conservative: data-read-by-code=1 unknown-module=1",
        "reasons optimistic: unknown-module=1",
        "reasons s2: unknown-module=1",
        "AD-1270f rules: full 2/2",
        "S1 conservative (hubs full): full 2/2 (100.0%)",
        "S1 optimistic (hubs measured): full 1/2 (50.0%)",
        "S2 projection (open tracking with children): full 1/2 (50.0%)",
        "DECISION-GATE threshold 70%: INDETERMINATE",
        "S2-GATE threshold 70%: PROCEED",
    ]
```

**P-28** (`tests/test_ad1391_selection_probe.py`, the new tests at the end of the file)

SEARCH:
```
def test_the_selector_treats_the_probe_and_its_tests_as_itself(
    probe: ModuleType, path: str
) -> None:
    patterns = probe.selector.SELECTOR_SELF_PATTERNS
    assert probe.selector.matches_any(path, patterns) == path
```
REPLACE:
```
def test_the_selector_treats_the_probe_and_its_tests_as_itself(
    probe: ModuleType, path: str
) -> None:
    patterns = probe.selector.SELECTOR_SELF_PATTERNS
    assert probe.selector.matches_any(path, patterns) == path


# ---------------------------------------------------------------------------
# AD-1391 S2a (#1968): the S2 gate and the four recorded probe findings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("full", "merges", "reading"),
    [
        (7, 10, "PROCEED"),  # exactly 70% is at or below the line
        (8, 10, "STOP"),
        (55, 79, "PROCEED"),  # the pinned window: 69.6%
        (56, 79, "STOP"),  # 70.9%
        (0, 1, "PROCEED"),
    ],
)
def test_the_s2_gate_compares_integers(
    probe: ModuleType, full: int, merges: int, reading: str
) -> None:
    assert probe.s2_decision(full, merges) == reading


def test_repository_variables_cover_every_one_git_lists(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    # Finding (a): a subset, so a git that lists fewer (or the older
    # GIT_INTERNAL_SUPER_PREFIX) passes, and one that adds a variable fails.
    listed = _git(planted[0], "rev-parse", "--local-env-vars").split()
    assert listed, "premise: git lists its repository-local variables"
    assert set(listed) <= set(probe.REPOSITORY_VARIABLES)


def test_git_environment_drops_only_the_repository_variables(probe: ModuleType) -> None:
    environ = {name: "x" for name in probe.REPOSITORY_VARIABLES}
    environ.update(PATH="p", GIT_CONFIG_GLOBAL="g", GIT_CONFIG_SYSTEM="s")
    assert probe.git_environment(environ) == {
        "PATH": "p",
        "GIT_CONFIG_GLOBAL": "g",
        "GIT_CONFIG_SYSTEM": "s",
    }


@pytest.mark.parametrize(
    ("variable", "target"),
    [
        ("GIT_DIR", ".git"),
        ("GIT_COMMON_DIR", ".git"),
        ("GIT_OBJECT_DIRECTORY", ".git/objects"),
    ],
)
def test_an_inherited_repository_variable_does_not_redirect_the_probe(
    probe: ModuleType,
    planted: tuple[Path, str, list[str]],
    planted_run: tuple[bytes, int],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    variable: str,
    target: str,
) -> None:
    # Finding (a): without the probe's own environment, git -C <repo> reads
    # the other repository and the tip is not a commit there.
    other = tmp_path / "other"
    other.mkdir()
    _git(other, "init", "-q", "--object-format=sha1")
    repo, tip, _ = planted
    monkeypatch.setenv(variable, str(other / target))
    assert probe.run(_argv(repo, tip)) == planted_run


def test_git_reads_no_configuration_file_but_the_modules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Finding (c): the marker test shows the two files are read; this shows
    # nothing else is (Git for Windows before 2.24.0 also read
    # %PROGRAMDATA%\Git\config). The ceiling keeps git out of any repository
    # above tmp_path, so no local configuration is listed.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    listing = _git(tmp_path, "config", "--list", "--show-origin", "-z")
    origins = [item for item in listing.split("\0")[0::2] if item]
    assert origins, "premise: the module's files hold settings"
    assert all(origin.startswith(("file:", "command line:")) for origin in origins)
    files = {
        Path(origin[len("file:") :]).resolve()
        for origin in origins
        if origin.startswith("file:")
    }
    assert files == {
        Path(os.environ["GIT_CONFIG_GLOBAL"]).resolve(),
        Path(os.environ["GIT_CONFIG_SYSTEM"]).resolve(),
    }


def test_the_module_configuration_is_undone_after_the_module(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Finding (d): the fixture's teardown restores the environment it found,
    # a GIT_ variable it removed included.
    monkeypatch.setenv("GIT_PROBOS_SENTINEL", "outer")
    before = dict(os.environ)
    fixture = hostile_git_configuration.__wrapped__(tmp_path_factory)
    next(fixture)
    inside = dict(os.environ)
    assert "GIT_PROBOS_SENTINEL" not in inside
    assert inside["GIT_CONFIG_GLOBAL"] != before["GIT_CONFIG_GLOBAL"]
    with pytest.raises(StopIteration):
        next(fixture)
    assert dict(os.environ) == before
```

### Section 7: the selector's tests (`tests/test_ad1270f_impact_selector.py`)

**P-29** (`tests/test_ad1270f_impact_selector.py`, rule 3 under open tracking with children, and the length constants, after the unparseable-file test)

SEARCH:
```
    assert (
        "data-read-by-code: docs/guide.md: no test file opens or names it, and "
        "non-test code may read it, first=scripts/broken.py"
    ) in result.details


@pytest.mark.parametrize(
    ("source", "path", "others", "named"),
```
REPLACE:
```
    assert (
        "data-read-by-code: docs/guide.md: no test file opens or names it, and "
        "non-test code may read it, first=scripts/broken.py"
    ) in result.details


def test_open_tracking_with_children_makes_a_path_only_code_names_neutral(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AD-1391 S2a, decision 2: with the coverage flag, a path only non-test
    code names, and no test opened, is neutral, recorded with the naming code
    first. Without the flag the same path stays data-read-by-code."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    covered = _select(
        selector,
        repo,
        _map(selector, repo, head, data_readers={}, data_readers_cover_children=True),
    )
    assert covered.verdict == "selected"
    assert covered.reasons == ()
    assert [d for d in covered.details if d.startswith("neutral: ")] == [
        "neutral: data/catalog.json: open tracking with child processes shows no "
        "test opens it; non-test code names it, first=src/probos/loader.py"
    ]
    uncovered = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert uncovered.verdict == "fail-broad"
    assert uncovered.reasons == ("data-read-by-code",)


def test_open_tracking_with_children_still_selects_the_openers(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    readers = {"data/catalog.json": ("tests/test_alpha.py",)}
    result = _select(
        selector,
        repo,
        _map(
            selector, repo, head, data_readers=readers, data_readers_cover_children=True
        ),
    )
    assert result.verdict == "selected"
    assert result.nodes == FULL_NODES


@pytest.mark.parametrize(
    ("path", "readers", "covered", "rule"),
    [
        pytest.param("data/catalog.json", None, True, "data-read-by-code", id="flag-without-evidence"),
        pytest.param("data/catalog.json", {}, False, "data-read-by-code", id="evidence-without-flag"),
        pytest.param("tests/fixtures/sample.json", {}, True, "data-unmapped", id="under-tests"),
        pytest.param("data/catalog.json", {}, True, "", id="covered"),
    ],
)
def test_rule_3_clears_code_naming_only_under_open_tracking_with_children(
    selector: ModuleType,
    path: str,
    readers: dict[str, tuple[str, ...]] | None,
    covered: bool,
    rule: str,
) -> None:
    reader = "src/probos/loader.py"
    index = selector.name_index(
        (path, reader), {reader: selector.path_names(f'P = "{path}"\n')}
    )
    disposition = selector.classify_data_path(
        path, index, readers, children_covered=covered
    )
    assert disposition.rule == rule
    assert disposition.neutral is (rule == "")


#: Finding (b): the naming rule's 260-character bound, on the normalised literal.
LONG_260 = "data/" + "x" * 251 + ".txt"
LONG_261 = "data/" + "x" * 252 + ".txt"


@pytest.mark.parametrize(
    ("source", "path", "others", "named"),
```

**P-30** (`tests/test_ad1270f_impact_selector.py`, the naming table's new cases)

SEARCH:
```
            id="trailing-newline",
        ),
    ],
)
def test_the_name_index_matches_as_rule_3_defines(
```
REPLACE:
```
            id="trailing-newline",
        ),
        # AD-1391 S2a: a glob with a "/" before its first wildcard names
        # exactly the paths fnmatch matches (the probe reading, decision 1).
        pytest.param(
            'GLOB = "prompts/ad-*.md"\n', "prompts/ad-1.md", (), True, id="exact-glob-match"
        ),
        pytest.param(
            'GLOB = "prompts/ad-*.md"\n', "prompts/bf-1.md", (), False, id="exact-glob-miss"
        ),
        pytest.param(
            'LABEL = "prompts/ad-*.md filenames"\n',
            "prompts/ad-1.md",
            (),
            False,
            id="label-names-nothing",
        ),
        pytest.param(
            'GLOB = "data/v?.json"\n', "data/v1.json", (), True, id="question-mark-match"
        ),
        pytest.param(
            'GLOB = "data/v?.json"\n', "data/v10.json", (), False, id="question-mark-miss"
        ),
        # Finding (b): 260 names, a padded 260 (267 raw) names, 261 does not.
        pytest.param(f'P = "{LONG_260}"\n', LONG_260, (), True, id="length-260"),
        pytest.param(
            f'P = "  ./{LONG_260}/  "\n', LONG_260, (), True, id="length-260-padded"
        ),
        pytest.param(f'P = "{LONG_261}"\n', LONG_261, (), False, id="length-261"),
    ],
)
def test_the_name_index_matches_as_rule_3_defines(
```

**P-31** (`tests/test_ad1270f_impact_selector.py`, globs, the live label and the version, after the unparseable-names test)

SEARCH:
```
    assert selector.path_names("def (\n") is None
    assert selector.path_names("X = 1\n") == selector.PathNames(
        frozenset(), frozenset()
    )
```
REPLACE:
```
    assert selector.path_names("def (\n") is None
    assert selector.path_names("X = 1\n") == selector.PathNames(
        frozenset(), frozenset()
    )


def test_path_names_keeps_a_glob_whole(selector: ModuleType) -> None:
    names = selector.path_names(
        'A = "prompts/ad-*.md"\nB = "*.md"\nC = "docs/guide.md"\n'
    )
    assert names.globs == frozenset({"prompts/ad-*.md"})
    assert names.literals == frozenset({"prompts/ad-*.md", "*.md", "docs/guide.md"})


def test_the_ad_ceiling_label_names_no_prompt(selector: ModuleType) -> None:
    """AD-1391 S2a: the label "prompts/ad-*.md filenames" in the live
    scripts/ad_ceiling.py named every prompt under the directory reduction
    (72 of the probe's 73 conservative fall-backs). It names none now."""
    reader = "scripts/ad_ceiling.py"
    source = (REPO_ROOT / reader).read_text(encoding="utf-8")
    prompts = ("prompts/ad-1391-s1-selector-v2-rules.md", "prompts/bf-1.md")
    index = selector.name_index((*prompts, reader), {reader: selector.path_names(source)})
    assert [index.namers(path) for path in prompts] == [(), ()]


def test_the_selector_version_names_the_s2a_semantics(selector: ModuleType) -> None:
    # A map from before exact globs and the coverage flag fires map-schema.
    assert selector.SELECTOR_VERSION == "ad-1391.2"
```

**P-32** (`tests/test_ad1270f_impact_selector.py`, the coverage flag in `load_map`)

SEARCH:
```
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers == expected
```
REPLACE:
```
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers == expected


@pytest.mark.parametrize(
    ("readers", "flag", "expected"),
    [
        pytest.param({"docs/guide.md": []}, True, True, id="true-with-evidence"),
        pytest.param(None, True, False, id="true-without-evidence"),
        pytest.param({}, "yes", False, id="not-a-boolean"),
        pytest.param({}, 1, False, id="one-is-not-true"),
        pytest.param({}, None, False, id="absent"),
    ],
)
def test_load_map_reads_the_child_coverage_flag(
    selector: ModuleType, tmp_path: Path, readers: object, flag: object, expected: bool
) -> None:
    """AD-1391 S2a: only JSON true beside readable evidence is coverage."""
    payload: dict[str, object] = {"contexts": {}}
    if readers is not None:
        payload["data_readers"] = readers
    if flag is not None:
        payload["data_readers_cover_children"] = flag
    path = tmp_path / "map.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers_cover_children is expected
```

### Section 8: S3a2-R1 (`tests/test_ad1391_gate_balance_serial.py`)

**P-33** (`tests/test_ad1391_gate_balance_serial.py`, the sixth fault)

SEARCH:
```
    "other-nodes": "executed by more than one worker",
}
```
REPLACE:
```
    "other-nodes": "executed by more than one worker",
    # S3a2-R1 (AD-1391 S2a): valid serial evidence, no parallel evidence.
    "missing-parallel": "missing ['gw0', 'gw1'], unexpected []",
}
```

**P-34** (`tests/test_ad1391_gate_balance_serial.py`, its branch)

SEARCH:
```
    elif case == "unexpected-worker":
        # Beside the real gw0.json; the wrapper's proof refuses this directory.
        _worker(serial_dir, "gw1", [])
```
REPLACE:
```
    elif case == "unexpected-worker":
        # Beside the real gw0.json; the wrapper's proof refuses this directory.
        _worker(serial_dir, "gw1", [])
    elif case == "missing-parallel":
        # The serial worker's own evidence is valid; the counted parallel
        # workers have none, so the check names them missing.
        shutil.rmtree(tmp_path / f"{STEM}.collection-workers")
```

## 6. Tests (named) and the focused command

Every new test fails on the unrepaired code, by reading: the S2a selector tests raise on the missing `children_covered` keyword, `data_readers_cover_children` field, `globs` attribute or `ad-1391.2` value, or get the old answer (`exact-glob-miss`, `label-names-nothing`, `question-mark-miss` and the live label are named by the directory reduction today). The probe's new tests raise on the missing `s2_decision`, `REPOSITORY_VARIABLES` and `git_environment`; the redirection cases get `PREMISE FAILED: tip ... is not a commit`. **Four are pins of behaviour that is already right**, and their "unrepaired code" is the named mutant: `length-260`, `length-260-padded` and `length-261` (rows S2a-L1 to S2a-L3), the configuration-origins test (S2a-T2), the restore test (S2a-T1) and `missing-parallel` (S2a-B1).

| Test | Property | Kills (at least) |
|---|---|---|
| `test_the_name_index_matches_as_rule_3_defines` (13 existing + 8 new) | exact globs; the label; `?`; the 260 bound on the normalised literal | G1 to G3, L1 to L3 |
| `test_path_names_keeps_a_glob_whole` | a glob is kept whole, a bare glob is not a glob | G2, G3 |
| `test_the_ad_ceiling_label_names_no_prompt` | the live label names no prompt | G1 |
| `test_the_selector_version_names_the_s2a_semantics` | literal pin | V1 |
| `test_load_map_reads_the_child_coverage_flag` (5) | the flag is JSON `true` beside evidence only | R4, R5 |
| `test_open_tracking_with_children_makes_a_path_only_code_names_neutral` | decision 2 end to end; the detail names the code first | R6, R7 |
| `test_open_tracking_with_children_still_selects_the_openers` | openers still selected under the flag | (control) |
| `test_rule_3_clears_code_naming_only_under_open_tracking_with_children` (4) | the flag needs evidence; evidence needs the flag; rule 4 stands | R1 to R3 |
| probe: `test_the_probe_reads_every_planted_merge_exactly` (changed) | the `s2` column, its reasons, its summary and its gate line | S1b2 rows, P1, P2, P4, P8 |
| probe: `test_the_s2_gate_compares_integers` (5) | inclusive at exactly 70% (7/10 PROCEED), 80% STOP, the pinned window's 55/79 PROCEED and 56/79 STOP, 0/1 PROCEED. **Not pinned:** that the rule compares the integer counts rather than the printed one-decimal percentage; no case separates the two (S2a-R1-F1, section 16) | P3 |
| probe: `test_repository_variables_cover_every_one_git_lists` | the constant covers the running git's list | P6 |
| probe: `test_git_environment_drops_only_the_repository_variables` | exactly the listed names go | P7 |
| probe: `test_an_inherited_repository_variable_does_not_redirect_the_probe` (3) | finding (a) | P5, P6, P7 |
| probe: `test_git_reads_no_configuration_file_but_the_modules` | finding (c) | T2 |
| probe: `test_the_module_configuration_is_undone_after_the_module` | finding (d) | T1 |
| gate balance: `test_a_counted_serial_worker_needs_its_evidence[missing-parallel]` | S3a2-R1 | B1 |

Counts: selector file **+22** (8 + 1 + 1 + 1 + 5 + 1 + 1 + 4); probe file **+12** (5 + 1 + 1 + 3 + 1 + 1), from 21 to 33; gate-balance file **+1**, from 9 to 10.

**Focused command** (the orchestrator runs the same one on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1391_selection_probe.py tests/test_ad1391_gate_balance_serial.py tests/test_ad1270e1_config_facade.py -q -n 0 -p no:randomly
```
Expected: all pass. `tests/test_ad1270e1_config_facade.py` parses the live `BLAST_RADIUS_PATTERNS` literal, which this slice does not touch.

## 7. Mutation rows (the probe campaign of record for B3)

Not run by the Architect. Run the baseline (M0) first. Mutate one line or block in place (keep a `.mutbak`), run the named test file with `-q -n 0 -p no:randomly`, and restore after each row. At the end `git status` shows no `.mutbak`. **One campaign of record:** record first the sha256 of `scripts/select_tests.py`, `scripts/selection_probe.py` and the three test files. A later candidate whose five files match does not repeat it. If only a test file differs, rerun the rows whose killing test is in that file. **A script that differs from the campaign of record only in comments and docstrings reruns no row of that script** (added in round 1). The orchestrator proves it with an AST comparison of the campaign's copy (by its recorded sha256) and the candidate's, with every module, class and function docstring removed (comments are not in the AST, and `ast.dump` omits line numbers by default), and records the command and its output with the campaign. For example: `d:/ProbOS/.venv/Scripts/python.exe -I -c "import ast,sys;t=[ast.parse(open(p,encoding='utf-8').read()) for p in sys.argv[1:3]];[n.body.pop(0) for x in t for n in ast.walk(x) if isinstance(n,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and n.body and isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str)];print('AST-EQUAL' if ast.dump(t[0])==ast.dump(t[1]) else 'AST-DIFFERENT')" <campaign copy> <candidate>`. Only `AST-EQUAL` spares the rows. **Any other difference in either script reruns every row of that script.** S1c1 changes no function the probe calls (S1c1, section 2), so S1c1 does not rerun the probe rows; its byte-identical probe output is the evidence (S1c1, section 8).

**Rerun whole, from S1b2's campaign** (`prompts/ad-1391-s1b2-selection-probe.md`, section 7): S1b2-M1 to S1b2-M17 and S1b2-M19 to S1b2-M26, each mutant as written there, against `tests/test_ad1391_selection_probe.py`. Killed by at least the test named there. **One line moved:** S1b2-M6 now reads "in `s1_reasons`, `path, index, {}, children_covered=children` becomes `path, index, None, children_covered=children`". It is still killed by the exact-rows test: rows 9 and 13 read `data-unmapped`, and the `s2` row 8 reads `data-read-by-code`.

**New probe rows** (`tests/test_ad1391_selection_probe.py`):

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S2a-M0 | none | the three test files pass (the probe file collects 33) |
| S2a-P1 | in `s1_reasons`, `children_covered=children` becomes `children_covered=False` | exact rows (row 8 `s2=data-read-by-code`; `full 10/14`; `S2-GATE ... STOP`) |
| S2a-P2 | in `measure_merge`, `optimistic=False, children=True` becomes `optimistic=False, children=False` | exact rows (as P1) |
| S2a-P3 | in `s2_decision`, `<=` becomes `<` | `test_the_s2_gate_compares_integers[7-10-PROCEED]` only. `[55-79-PROCEED]` survives it: 100 * 55 = 5500 is below 70 * 79 = 5530, so `<` and `<=` agree (corrected in round 1) |
| S2a-P4 | `s2_decision(full_s2, count)` becomes `s2_decision(full_conservative, count)` | exact rows (`STOP`: 10/14 is above 70%) |
| S2a-P5 | delete `env=git_environment(os.environ),` | the three redirection cases |
| S2a-P6 | delete `"GIT_DIR",` from `REPOSITORY_VARIABLES` | `[GIT_DIR-.git]`, `test_repository_variables_cover_every_one_git_lists` |
| S2a-P7 | `git_environment` returns `dict(environ)` | `test_git_environment_drops_only_the_repository_variables`, the three redirection cases |
| S2a-P8 | delete `lines.append(_reasons_line("s2", [row.s2 for row in rows]))` | exact rows, premise five |
| S2a-T1 | test file, `with pytest.MonkeyPatch.context() as patch:` becomes `for patch in [pytest.MonkeyPatch()]:` (no undo) | `test_the_module_configuration_is_undone_after_the_module` |
| S2a-T2 | test file, in `hostile_git_configuration`, after `global_file.write_bytes(...)`: write `folder / "third"` with `[probos]\n\tthird = 1\n` and append `[include]\n\tpath = <that file, as_posix>\n` to the global file | `test_git_reads_no_configuration_file_but_the_modules` (a third file origin); the marker test survives it, which is why the origins test exists |

**Selector rows** (`tests/test_ad1270f_impact_selector.py`):

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S2a-G1 | in `namers`, `fnmatch.fnmatchcase(path, glob)` becomes `path.startswith(glob.rsplit("/", 1)[0] + "/")` | `exact-glob-miss`, `label-names-nothing`, `question-mark-miss`, the live label test |
| S2a-G2 | in `path_names`, `if cut >= 0 and "/" in value[:cut]:` becomes `if cut >= 0:` | `bare-glob` (now a glob that names `prompts/ad-1-x.md`), `test_path_names_keeps_a_glob_whole` |
| S2a-G3 | `globs.add(value)` becomes `globs.add(value[:cut])` | `glob-directory`, `exact-glob-match`, `question-mark-match` |
| S2a-L1 | `len(value) > _LITERAL_MAX_LENGTH` becomes `len(node.value) > _LITERAL_MAX_LENGTH` | `length-260-padded` |
| S2a-L2 | `len(value) > _LITERAL_MAX_LENGTH` becomes `len(value) >= _LITERAL_MAX_LENGTH` | `length-260` |
| S2a-L3 | `_LITERAL_MAX_LENGTH = 260` becomes `_LITERAL_MAX_LENGTH = 261` | `length-261` |
| S2a-R1 | `if code and not (children_covered and data_readers is not None):` becomes `if code and not (data_readers is not None):` | `evidence-without-flag`, `test_a_python_file_that_cannot_be_parsed_may_name_any_path` |
| S2a-R2 | the same line becomes `if code and not children_covered:` | `flag-without-evidence` |
| S2a-R3 | `if path.startswith("tests/"):` (in `classify_data_path`) becomes `if path.startswith("tests/") and not code:` | `under-tests` |
| S2a-R4 | `and payload.get("data_readers_cover_children") is True` becomes `and bool(payload.get("data_readers_cover_children"))` | `not-a-boolean`, `one-is-not-true` |
| S2a-R5 | in `load_map`, `cover_children = (data_readers is not None and payload.get(...) is True)` loses `data_readers is not None and` | `true-without-evidence` |
| S2a-R6 | in `select`, `children_covered=test_map.data_readers_cover_children,` becomes `children_covered=False,` | the neutral end-to-end test |
| S2a-R7 | the code-first neutral detail is replaced by the existing neutral detail text | the neutral end-to-end test (exact detail) |
| S2a-V1 | `SELECTOR_VERSION = "ad-1391.2"` becomes `"ad-1391.1"` | `test_the_selector_version_names_the_s2a_semantics` |

**Gate-balance row** (`tests/test_ad1391_gate_balance_serial.py`):

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S2a-B1 | in `_attach_busy`, `if load.errors or not (load.workers or GATE_SERIAL_WORKER_KEY in counts):` / `return` becomes `if load.errors or not load.workers:` / `if GATE_SERIAL_WORKER_KEY in counts: _serial_worker(report, serial_dir)` / `return` | `missing-parallel` (no error); `no-evidence-at-all` survives it (the serial directory is missing, so `_serial_worker` errors), which is S3a2-R1's gap |

## 8. The decision point: the real-tip run and the S2 gate

**Step 1, the real-tip run (Builder, section 3 step 3; read-only).** From the worktree root:

`d:/ProbOS/.venv/Scripts/python.exe -c "import hashlib,subprocess,sys,time;t=time.perf_counter();p=subprocess.run([sys.executable,'scripts/selection_probe.py','--repo','D:/ProbOS','--tip','53fb5cfd68514e87c90a8b603abb086890e17078','--since','2026-11-10','--expect-ad1270f','79/79'],capture_output=True);sys.stdout.write(p.stdout.decode('ascii'));sys.stdout.write(p.stderr.decode('utf-8','replace'));print('exit',p.returncode,'seconds',round(time.perf_counter()-t,1),'sha256',hashlib.sha256(p.stdout).hexdigest())"`

Do not capture it through PowerShell `>` or `Out-File`, which re-encode the bytes.
- **Exit 2 is a hard stop for the Architect.** Report the first `PREMISE FAILED` line verbatim.
- **These lines must read exactly so; any difference is a hard stop for the Architect:** `selection-probe ad-1391.2 tip=53fb5cfd68514e87c90a8b603abb086890e17078 since=2026-11-10 merges=79`; `AD-1270f rules: full 79/79`; `reasons ad1270f: blast-radius=30 change-deleted=1 unknown-module=79` (the frozen column does not move).
- **Must hold (a hard stop otherwise):** the `S2 projection` count is at most the `S1 conservative` count (the `s2` column can only clear a conservative reason).
- **The new pinned value** is the sha256 this command prints. The old value `134310e4e11a012582bd3fd0536ae3892f8eaf76bddcbb9f694d36c5fdbe6cfc` no longer applies: the header names `ad-1391.2`, and every row gains `s2=`. The orchestrator reruns the command on the frozen candidate (step 5) and must get the same sha256. S1c1's Builder and the orchestrator after B3's gate get it again (S1c1, section 8).
- **Not a build failure:** any conservative or optimistic figure (the projections were 59/79 and about 51/79; exact globs may also move the optimistic figure); a nonzero `unparsed .py files at tip`; a wall time over 15 minutes (report it).

**Step 2, the S2 gate (orchestrator, section 3 step 6).** The reading is the last line, `S2-GATE threshold 70%: PROCEED` or `STOP`.
- **The rule, pre-registered (comment 7280915042, decision 3).** PROCEED exactly when `100 * X <= 70 * M`, with X the `S2 projection` count and M the merges: **inclusive**, on the integer counts, not the printed percentage. For M = 79, X = 55 is 69.6% (PROCEED) and X = 56 is 70.9% (STOP), so the rounded print and the rule agree on this window. The rule is the probe's own `s2_decision`. `test_the_s2_gate_compares_integers` pins its inclusive boundary (7/10) and this window's readings, not the integer comparison itself (a rule on the printed percentage passes all five cases; S2a-R1-F1, section 16).
- **PROCEED:** the orchestrator decides nothing. It builds S1c1, then runs B3's gate (section 9) and, after it, the quiet-window capture measurement, then B4 (S2b, S3b) as the closure list plans.
- **STOP:** S2's capture is not built (pre-registered). The orchestrator **does not start S1c1**: with no capture, the selector has no map, so S1c1's rules could never apply. It runs B3's gate on S2a alone (label `ad-1391-b3`; S2a is shadow-only and correct without the capture), merges it, then **stops AD-1391 and reports to the Captain** with the numbers: the full summary block, the sha256, and the S2 figure against 55 of 79. The orchestrator does not choose. The Captain's decision (closure list, "Needs the Captain", item 3): Done-when line 3 says the nightly "rebuilds the map", which cannot be met as written. The design's fall-back is the nightly and the serial pass only (design answer, decision 2), so B4's S2b and S3b are not built, and line 2's "selected gate" falls with them. Amending the Done-when is his decision. The Architect's recommendation, for the report: amend lines 2 and 3 to the nightly and the serial pass, then build B5 (P2a, S5) and close on the week's numbers.
- **Who records it, and where:** the orchestrator posts the summary block (from `unparsed .py files at tip` to the last line), the S2 line, the S2-GATE line and the new sha256 on #1968. It updates the status comment's S2 item, recording S2a and the reading, and puts the reading in B3's PR body. The rule is already in `DECISIONS.md` (P-36).

## 9. Gate and completion

- **B3's broad gate**, once, after S1c1 (or after S2a alone on STOP), with the base merged in first: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-b3 --receipt logs/gates/ad-1391-b3.receipt.json`, **unflagged** (no `--serial-process-timing`), with no live night. Workers follow the commit-charge rule (`.github/agents/orchestrator.agent.md`, **Gate workers**; `DECISIONS.md` S4b2 bullet): 12 at or below 51% of the commit limit before the gate, 8 above 51%, 3 above 60%.
- **Accept** only exit 0, the manifest's `failed_nodeids == []`, `tested_tree` equal to `git rev-parse HEAD^{tree}`, and a valid receipt. Then the orchestrator reruns section 8's step 1 on the gated head (read-only; it changes no file, so the gate stands) and compares the sha256.
- **The selector's own rule on this change** (by reading `scripts/select_tests.py:304-313` and `:1373-1376`): `scripts/select_tests.py`, `scripts/selection_probe.py`, `tests/test_ad1270f_impact_selector.py` and `tests/test_ad1391_selection_probe.py` match `SELECTOR_SELF_PATTERNS`, so `selector-self-change` sends the change to the full suite. A selected gate could never stand for this batch.
- **Scope check** (two commands with their expected output; neither depends on how many prompt-only commits precede the S2a commit, and neither on a later merge of the base for the gate). (1) `git diff --name-only <S2a's commit>^ <S2a's commit>` (the commit against its own parent, C0c) lists exactly `DECISIONS.md`, `PROGRESS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`, `scripts/select_tests.py`, `scripts/selection_probe.py`, `tests/test_ad1270f_impact_selector.py`, `tests/test_ad1391_gate_balance_serial.py` and `tests/test_ad1391_selection_probe.py`. The code changes are under `scripts/` and `tests/` only; the rest are the trackers and the regenerated ledger pair. (2) `git diff --name-only 282d867e16dc4543a5b1141da0b1363815d62e72 <S2a's commit>^` lists no path outside `prompts/` (at C0c exactly the two B3 prompts), which is the premise that R's blobs are the parent's. Round 2 of the Diff Reviewer: the earlier single check, R against the S2a commit, also listed the two prompts that C0b and C0c amend (11 paths, not nine).
- **#1968, when B3 merges:** the orchestrator ticks the four "Recorded, not repaired" items and S3a2-R1, and records S2a under the S2 item; S2 itself stays open (S2b remains). **S4b-R5 stays unticked:** neither B3 slice edits `scripts/nightly_status.py`, which is its carry target ("the next slice that edits `scripts/nightly_status.py`"). S3b-R1, W-C and BF1035-F1 are not B3's.

## 10. Tracking

**P-35** (`PROGRESS.md`; the SEARCH is S4c's bullet, the last of AD-1391's entry (`PROGRESS.md:34` at R and at C0c), so the bullet joins the end of AD-1391's entry, after S4c's and before the `#1905 C1` heading, whatever entry follows AD-1391's. Round 1: the draft anchored on the next entry's heading, which PR #2009 moved)

SEARCH:
```
- **S4c, the nightly launcher and the Captain's steps.** `nightly_gate.py`'s default stage, `launch`, holds `launch.lock`, fetches `origin main` in `D:\ProbOS`, checks it out detached in `D:\ProbOS-worktrees\nightly` (creating a missing worktree, refusing the main checkout itself, one with changes, or one that is not the repository's (unlisted, or with another git common directory), each refusal recorded as an error night), and re-runs the worktree's copy with `--stage run`, returning its exit code; path options reach the child absolute, and an unexpected fault is logged with its traceback and propagates. `docs/development/nightly-gate.md` holds the Captain's `Register-ScheduledTask` steps (01:00 local time daily, `pythonw.exe`, Interactive logon, wake and late-start rules), the exit codes, `--now`, the red procedure and the manual bisect; a test parses the task's argument line with the launcher's parser. The Captain registers the task after the batch merges. Contract `prompts/ad-1391-s4c-nightly-launcher.md`.
```
REPLACE:
```
- **S4c, the nightly launcher and the Captain's steps.** `nightly_gate.py`'s default stage, `launch`, holds `launch.lock`, fetches `origin main` in `D:\ProbOS`, checks it out detached in `D:\ProbOS-worktrees\nightly` (creating a missing worktree, refusing the main checkout itself, one with changes, or one that is not the repository's (unlisted, or with another git common directory), each refusal recorded as an error night), and re-runs the worktree's copy with `--stage run`, returning its exit code; path options reach the child absolute, and an unexpected fault is logged with its traceback and propagates. `docs/development/nightly-gate.md` holds the Captain's `Register-ScheduledTask` steps (01:00 local time daily, `pythonw.exe`, Interactive logon, wake and late-start rules), the exit codes, `--now`, the red procedure and the manual bisect; a test parses the task's argument line with the launcher's parser. The Captain registers the task after the batch merges. Contract `prompts/ad-1391-s4c-nightly-launcher.md`.
- **S2a, exact globs, rule 3 under open tracking with child processes, and the probe's S2 column (shadow-only).** A string literal with a wildcard after a `/` now names exactly the paths `fnmatch` matches, not every path under its directory, so the label `"prompts/ad-*.md filenames"` in `scripts/ad_ceiling.py` names no prompt. A map whose open tracking covered Python child processes (the new optional key `data_readers_cover_children`, which S2b's capture is to set) makes a data path that only non-test code names neutral, recorded with that code first, unless it is under `tests/`; without the flag it stays `data-read-by-code`. `SELECTOR_VERSION` is `ad-1391.2`. `scripts/selection_probe.py` adds the `s2` column and its pre-registered gate (`S2-GATE threshold 70%`: above 70% of merges full means S2's capture is not built), and runs git without inherited repository-redirection variables. New tests pin the naming rule's 260-character bound, the git configuration files the probe's tests read, the restoration of their environment, and a counted serial worker without parallel evidence in `--gate-balance`. Contract `prompts/ad-1391-s2a-probe-column-and-exact-globs.md`.
```

The bullet's last sentence names this contract's file, which no other line of `PROGRESS.md` names, so S1c1's P-11 anchors on this whole bullet and lands after it.

**P-36** (`DECISIONS.md`)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S2a: a glob names what it matches.* A literal with a wildcard after a `/` names exactly the paths `fnmatch.fnmatchcase` matches. Reducing it to its directory let one label in `scripts/ad_ceiling.py` name every prompt and send 72 of 79 probed merges to the full suite.
- *S2a: rule 3 trusts open tracking only when it covered child processes.* A data path that only non-test code names is neutral only when the map's open tracking covered every Python child process (`data_readers_cover_children`) and no test opened the path. Rule 4 stands: a `tests/` path no test opens or names stays full, because opens at collection time belong to no test.
- *S2a: the S2 gate is pre-registered.* The probe's `s2` column on the pinned window (tip `53fb5cfd`, 79 merges) reads PROCEED when at most 70% of merges are full (`100 * full <= 70 * merges`, inclusive, on the counts) and STOP otherwise. STOP means S2's capture is not built, and the Done-when line "rebuilds the map" goes to the Captain.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair, never by hand: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: the `PROGRESS.md:<line>` references after P-35, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. The snapshot's `head` and `subject_count` record the commit checked out when the pair was regenerated, which need not be the S2a commit's parent: the frozen candidate's pair was regenerated at C0b (`head` `6537d455`, `subject_count` 4996) and stays valid on C0c, because `--check` re-renders from the pinned snapshot and parses only `PROGRESS.md` and `DECISIONS.md` (`scripts/gen_ad_ledger.py:50-56`), which no prompt-only commit changes. That is not a hard stop. `docs/development/roadmap.md`: none.

## 11. Diff Reviewer: properties to verify

- **(a) Naming.** A glob names exactly its `fnmatchcase` matches; a literal without a `/` before its first wildcard is no glob; every glob literal is still in `literals`; the length bound reads the normalised value.
- **(b) Rule 3.** `data-read-by-code` is cleared only when `children_covered` is true **and** `data_readers` is not None; a `tests/` path stays `data-unmapped`; every existing detail string is unchanged; `load_map` sets the flag only from JSON `true` beside readable evidence.
- **(c) The probe.** The `conservative`, `optimistic` and `ad1270f` columns are computed exactly as before (no call changed except the keyword); `s2` differs from `conservative` only in the data rule; the S2 gate compares integers, inclusive; no gate line prints after a failed premise; `env` drops exactly `REPOSITORY_VARIABLES` and keeps `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM`.
- **(d) Tests.** The redirection cases build the other repository before setting the variable; the origins test cannot pass with a third configuration file; the restore test drives the fixture's generator and checks equality of the whole environment; `missing-parallel` changes no S3a2 code.
- **(e) Scope.** No change to `gate_balance` or its helpers, `capture_map`, `BLAST_RADIUS_PATTERNS`, `SELECTOR_SELF_PATTERNS`, `FAIL_BROAD_RULES` or the wrapper.

Consumers that must accept it: S1c1 (next), the orchestrator's decision-point reading (section 8), S2b's capture (the two map keys) and `tests/test_ad1270e1_config_facade.py`.

## 12. What this does NOT change

`capture_map` (it still writes no `data_readers` and no flag: S2b); `SCHEMA_VERSION`, `MAP_VERSION` and the report's keys; the always-full and selector tiers; the hub patterns (S1c2); `FAIL_BROAD_RULES` and `FIRING_TESTS` (no new rule id); `--gate-balance`; the selector's own `_git`, which runs in the repository it is pointed at (a hook that sets `GIT_DIR` sets it to that repository); the nightly scripts; any standing order.

## 13. Acceptance criteria

1. P-1 to P-36, with their sub-pairs (P-16-1 and P-19-2 among them), each match once at their turn on C0c, the S2a commit's parent, whose seven edited files hold R's blobs (the oracle reads them as written).
2. The focused command passes; the new counts are as section 6 says (selector +22, probe 33, gate balance 10).
3. The campaign of section 7 kills every row as stated, on the committed files, with the five sha256 values recorded.
4. Section 8, step 1: exit 0; the three pinned lines read exactly; S2 projection at most S1 conservative; the sha256 recorded and reproduced on the frozen candidate.
5. `gen_ad_ledger.py --check` exits 0 and `tests/test_ad1184_ad_ledger.py` passes.
6. Both scope commands of section 9 give the output named there: the S2a commit against its own parent lists exactly the nine paths; R against that parent lists nothing outside `prompts/`.
7. Section 11's properties hold.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-01, at `6df942d8`)

**The chain rule (round 2, 2026-12-02).** A row "at R" about one of the seven edited files holds at C0c too: C0b changes only the two B3 prompts (`git diff --name-only 282d867e16dc4543a5b1141da0b1363815d62e72 6537d455`, read first-hand), and section 9's second scope command checks the same for C0c. Commit ids and trees are each commit's own.

| Claim | Command | Hit |
|---|---|---|
| base and blobs (revised round 2) | `git rev-parse 282d867e16dc4543a5b1141da0b1363815d62e72^{tree} 282d867e16dc4543a5b1141da0b1363815d62e72:<file>`; on the build, `git rev-parse HEAD:<file>` at C0c | R's tree and each file's blob as in the header; at C0c the same file blobs (C0c's own `HEAD` and `HEAD^{tree}` differ from R's, by the two prompts) |
| line endings | `git ls-files --eol <files>` | all `i/lf w/crlf` |
| the glob reduction | read `scripts/select_tests.py:777-816` | `glob_dirs.add(value[:cut].rsplit("/", 1)[0])` at `:815` |
| the directory match | read `:832-853` | `path.startswith(f"{folder}/") for folder in names.glob_dirs` at `:850` |
| the length bound | read `:803-808` | `len(value) > _LITERAL_MAX_LENGTH` on the normalised value |
| rule 3 | read `:911-969` | code branch `:940-949` before the `tests/` check `:950` |
| `data_readers` field and reader | read `:1044-1048`, `:1078-1108` | optional field; mapping of lists or `None` |
| the call in `select` | grep `classify_data_path(path, names` | `:1425` only |
| `SELECTOR_VERSION` | grep `SELECTOR_VERSION =` | `:181` `"ad-1391.1"` |
| self patterns | read `:304-313`, `:1373-1376` | the selector, the probe and their tests; `selector-self-change` |
| the label | grep `prompts/ad-\*` in `scripts/ad_ceiling.py` | `:108` `"prompts/ad-*.md filenames"`; `:4` is inside the docstring (multi-line, skipped) |
| the probe's git | read `scripts/selection_probe.py:142-160` | `["git", "-C", str(self.repo), *arguments]`, no `env` |
| the probe's columns and lines | read `:321-369`, `:372-416`, `:424-535` | three columns; summary order; `DECISION-GATE` last |
| the probe's imports | read `:30-42` | no `os`; `from typing import Iterable, Sequence` |
| git's local variables | `git rev-parse --local-env-vars` | 15 names, `GIT_ALTERNATE_OBJECT_DIRECTORIES` to `GIT_COMMON_DIR` |
| git version (campaign) | `prompts/ad-1391-s1b2-selection-probe.md:1309` | local git 2.53.0 |
| probe tests' expectations | read `tests/test_ad1391_selection_probe.py:216-300`, `:341-453` | `EXPECTED`, `SUMMARY`, the tails P-25 to P-27 change |
| probe tests' isolation | read `:51-99`, `:456-462` | `hostile_git_configuration`, `_git` copies `os.environ` |
| `__wrapped__` on fixtures | grep `__wrapped__(` in `tests/` | `tests/test_ad1127_crew_session_lifecycle_recovery.py:1891` |
| selector naming table | read `tests/test_ad1270f_impact_selector.py:888-994` | 13 cases; `PathNames(frozenset(), frozenset())` positional (unchanged) |
| `load_map` test | read `:997-1024` | the `data_readers` table |
| S3a2-R1's test | read `tests/test_ad1391_gate_balance_serial.py:133-166` | `SERIAL_FAULTS`, five cases |
| its expected text | read `scripts/_gate_timing.py:408-415`; `scripts/select_tests.py:2304-2319` | `missing {sorted(recorded - loaded)}, unexpected {...}`; the guard keeps a counted serial worker |
| tracker anchors (at `6df942d8`, superseded) | grep in `PROGRESS.md`, `DECISIONS.md` | `#1905 F5` heading `:33` once; `- *Shadow-only.*` `:81` once |
| tracker anchors at R (round 1, 2026-12-02) | `grep -c -x -F -e "<S4c bullet>" PROGRESS.md`; read `PROGRESS.md:24-43`; `grep -n "Shadow-only" DECISIONS.md`; read `DECISIONS.md:84-107` | S4c's bullet `PROGRESS.md:34`, count 1, the last bullet of AD-1391's entry (heading `:25`); the `#1905 C1` heading follows at `:36`, so P-35's bullet lands at `:35`, inside AD-1391's entry. `- *Shadow-only.*` `DECISIONS.md:103` once, the last bullet of AD-1391's decisions (the `### BF-1030` heading at `:105`): P-36 inserts before it, inside the entry, so P-36 has no stale-anchor shape |
| the probe's stale comments (round 1) | `grep -n three scripts/selection_probe.py` at R | `:5` (P-11), `:283` `# The three columns` (P-16-1), `:387` `measure_merge`'s docstring (P-19-2); `grep -c "# The three columns\|classified in three columns"` is 2 |
| the ledger pair | read `scripts/gen_ad_ledger.py:72-73` | `open-ads-report.md`, `ad-ledger-snapshot.json` |
| the default map hook (for S2b) | read `scripts/nightly_gate.py:144-168` | `NoMapHook` returns `NOT_BUILT`; S2 replaces `default_map_hook` |

**Each SEARCH occurs once at the base** (read in this worktree): P-1 `:180-181`; P-2 `:354-356`; P-3 `:781-782`; P-4 `:788-799`; P-5 `:814-816`; P-6 `:833-835`; P-7 `:850`; P-8 `:911-924`; P-9 `:943-963`; P-10 `:1046-1048`; P-10-1 `:1086-1093` (the `return (` at `:2378` is not preceded by the dict); P-10-2 `:1108-1111`; P-10-3 `:1425`; P-10-4 `:91-95`; P-11 `selection_probe.py:3-5`; P-12 `:14-28`; P-13 `:32-34`; P-14 `:42`; P-15 `:119-122`; P-16 `:150-155`; P-16-1 `:282-284` (read at R; the dash lines alone recur, the three lines together once); P-17 `:324-335`; P-18 `:363-364`; P-19 `:376-378`; P-19-1 `:414-416`; P-19-2 `:387` (read at R); P-20 `:437-439`; P-21 `:485-508`; P-21-1 `:531-535`; P-22 `tests/test_ad1391_selection_probe.py:3-4`; P-23 `:216-251`; P-24 `:286-299`; P-25 `:348-353`; P-26 `:407-410`; P-27 `:437-449`; P-28 `:475-479`; P-29 `tests/test_ad1270f_impact_selector.py:882-890`; P-30 `:970-974`; P-31 `:991-994`; P-32 `:1022-1024`; P-33 `tests/test_ad1391_gate_balance_serial.py:138-139`; P-34 `:157-159`; P-35 and P-36 as in the "tracker anchors at R" row. The five code and test files hold the same blobs at `6df942d8`, R and C0c, so their line numbers stand on the S2a commit's parent.

## 15. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no test pins `ad-1391.1` or `glob_dirs` | grep `ad-1391\.1\|glob_dirs` in `tests/` | none (`SELECTOR_VERSION` is read by name at `tests/test_ad1270f_impact_selector.py:153` and in the probe tests) | yes |
| nothing outside the selector, the probe and their tests reads `SELECTOR_VERSION`, `PathNames`, `data_readers` or the probe's text | grep `SELECTOR_VERSION\|glob_dirs\|PathNames(\|selection_probe\|S1 conservative\|data_readers` repository-wide, prompts excluded | `scripts/select_tests.py`, `scripts/selection_probe.py`, the two test files, `PROGRESS.md` (prose) | yes |
| the shadow ledger does not pin the current version | grep `selector_version` in the ledger | 2 historical rows; `check_ledger` compares no version | yes |
| no map in the repository carries `data_readers` | glob `logs/gates/testmap-*.json` (gitignored); grep `data_readers` outside the selector | none | yes |
| nothing writes `data_readers_cover_children` | grep repository-wide | none before this prompt | yes |
| neither B3 slice edits `scripts/nightly_status.py` (S4b-R5) | the base lists of both prompts | not listed | yes |

**Not verified:** that the tests pass and the rows die (no pytest in a drafting call); the real-tip figures and the new sha256 (section 8 derives them); that git on CI lists no variable outside `REPOSITORY_VARIABLES` (the subset test checks it where it runs); that `git config --list --show-origin -z` prints `<origin>\0<key>\n<value>\0` (read from git's `config.c` behaviour as documented, not run here; if the format differs the origins test fails loudly, and that is a hard stop for the Architect).

## 16. Prior Art and Blind Spots

Date used for overdue checks: 2026-12-01. `docs/research/reference-projects.md` lists agent harnesses, frameworks, memory and audio projects; none concerns test selection, so no overdue row applies.
- **Git for Windows 2.24.0** moved the system configuration to `C:\Program Files\Git\etc\gitconfig`, and the ProgramData file is no longer a split part of it ([announcement](https://groups.google.com/g/git-for-windows/c/YwRMIxDFihk/m/_8yzNqxGEwAJ), [lostechies note on the older layout](https://lostechies.com/derekgreer/2016/08/22/git-on-windows-whence-cometh-configuration)). **Adapted:** finding (c) becomes a read-back of every origin, not a new isolation variable, because `GIT_CONFIG_NOSYSTEM` would also drop the hostile system file.
- **PEP 578 audit hooks** ([PEP 578](https://peps.python.org/pep-0578/)) are installed per interpreter: a child process starts with none unless its startup installs one. **Absorbed** into the flag's meaning ("covered every Python child") and into S2a-C1.
- **pytest-testmon** separates data files and libraries from executed code as change categories ([PyPI](https://pypi.org/project/pytest-testmon)). **Considered:** it gives no answer for files read only through code, which is the case rule 3 handles.

**Blind spots, and what S2a leaves for S2b** (carried on #1968 to S2b's prompt, not new issues):
- **S2a-C1 (S2b requirement).** Write `data_readers_cover_children: true` only when the capture's hook ran in every Python child (for example installed at interpreter start). Non-Python children (git, node) are never covered, and the key's name says so.
- **S2a-C2 (S2b requirement).** An open outside any test's context (collection, a session fixture, import time) must not be dropped: attribute it so that the path is not neutral (doubt).
- **S2a-C3 (S2b requirement).** A data path absent at the map's base has no open-tracking evidence: it must not be neutral under the flag (S1b's blind spot 6). The probe's `s2` column does not model this, because the probe has no map.
- **S2a-C4.** `fnmatch`'s `*` crosses `/`, so `docs/*/a.yaml` also names `docs/x/y/a.yaml`. That only names more, which selects more or falls back more.
- A glob literal that is a regular expression or a format template (`"v?"` inside a message) now names only the paths it matches, which is fewer than before; a path named by fewer literals can only fall back more.
- **S2a-R1-F1 (recorded in round 1, not repaired; a follow-up on #1968).** The S2 gate's tests do not pin the integer comparison. The five `test_the_s2_gate_compares_integers` cases and the exact-rows test (10/14) also pass for an `s2_decision` that decides on the printed one-decimal percentage: such a mutant returns PROCEED for 1401 of 2001 (printed `70.0%`), where the pre-registered rule gives STOP (100 * 1401 = 140100 > 70 * 2001 = 140070). Severity P2; reach injected-only (the shipped `s2_decision` compares integers, and on the pinned window, 79 merges, the printed figure and the rule agree for every count, since no X/79 rounds to 70.0%); not a regression. Remedy: one more case, `(1401, 2001, "STOP")`, in `test_the_s2_gate_compares_integers` (`tests/test_ad1391_selection_probe.py`), in the next slice that edits that file; it reruns that file's killing rows. Not repaired in S2a, because a change to that test file would rerun every row it kills (convergence rule).

## 17. Review history (append-only)

- **Draft (2026-12-01, about 19:30Z).** Drafted by `claude-architect` (headless) at `6df942d8`, slice 1 of batch B3. Not run: pytest, the mutation rows, the probe.
- **Round 1 (2026-12-02, about 02:05Z; Diff Reviewer `gpt-6.1-sol`, `logs/architect/inputs/review-s2a-r1.md`).** Part A (the S2a candidate, built from P-1 to P-34 on R): **BLOCKED**. Part B (the record commit R): **READY**. Real-tip run on the candidate: S2 projection 51 of 79 (64.6%), `S2-GATE threshold 70%: PROCEED`, sha256 `769d55c6509a6b2d56b9c3de2ea2ea7ad3479973d2f9cf113f22ce321bb70348`, reproduced by the orchestrator and the reviewer.
  - **Finding 1** (P2, injected-only, not a regression): the S2 gate's cases accept a rule on the printed percentage (1401 of 2001). **Recorded, not repaired**: S2a-R1-F1 (section 16); section 6's and section 8's wording now state only what the cases pin. No test or test pair changes.
  - **Finding 2** (P3, ordinary reach, a regression): P-35's anchor, written at `6df942d8`, put the bullet under PR #2009's `#1905 C1` heading (`PROGRESS.md:40` in the candidate). **Repaired:** P-35 now anchors on S4c's bullet, the last of AD-1391's entry, and S1c1's P-11 on S2a's bullet. P-36 checked for the same shape: its anchor is AD-1391's own last decision bullet, unchanged.
  - **Finding 3** (P3, ordinary reach, a regression): two comments in `scripts/selection_probe.py` still said "three columns". **Repaired** by P-16-1 and P-19-2 (comment and docstring only). Section 7 now spares a script whose difference from the campaign of record is comments and docstrings only, proved by the AST comparison; **this revision's probe change is such a difference**, so the probe rows run in lanes A and B need no rerun once the orchestrator records `AST-EQUAL`. Each edit keeps its line count, so the rows' line references stand.
  - **Table correction (lane B):** S2a-P3 is killed by `[7-10-PROCEED]` only; `[55-79-PROCEED]` is not a boundary case (5500 < 5530).
  - **Campaign state at this revision:** lane A (probe) 17 of 17 rows killed, lane B 18 of 18 killed, both on the candidate without P-16-1 and P-19-2; lane C (selector rows) not reported. After this revision `scripts/select_tests.py` and the three test files keep their candidate blobs; only `scripts/selection_probe.py` changes. The base is now R (header).
- **Round 2 (2026-12-02, about 02:30Z; delta review, Diff Reviewer `gpt-6.1-sol`, `logs/architect/inputs/review-s2a-r2.md`).** **BLOCKED** on two P3 findings (ordinary reach, regressions of the round-1 repair, no size finding). The round-1 repairs were verified (F2, F3); F1 stays recorded (S2a-R1-F1). Repaired after 02:35Z, text only, in the prompt-only commit C0c:
  - **Finding 1:** section 9's scope check, `git diff --name-only` from R to the S2a commit, listed 11 paths: the nine plus the two prompts that C0b and C0c amend (reproduced by the orchestrator against the frozen tree `8d2797e6`). **Repaired:** two chain-proof commands, the S2a commit against its own parent (exactly the nine) and R against that parent (nothing outside `prompts/`); section 13 item 6 matches them.
  - **Finding 2:** S1c1's anchor-proof summaries; repaired in that prompt (its section 17).
  - **Chain sweep:** the header's Base paragraph names the chain `R -> C0b -> C0c -> S2a -> S1c1` and states that R's blobs, and every "at R" line, count or "once" for the seven edited files, hold at C0c; section 14 gains that rule, and its base row no longer reads C0c's `HEAD` and `HEAD^{tree}` as R's; acceptance 1 reads "on C0c"; P-35's label reads "at R and at C0c"; section 10 records that the pinned snapshot's `head` (`6537d455`, C0b) need not be the parent. Checked and true as written: section 3 step 1 ("on the base", now defined), section 1 (a) ("unchanged at this base"), section 9's line references, the "tracker anchors at R" row, and the "at `6df942d8`" labels. No SEARCH or REPLACE text changed; no code, test, tracker or ledger blob changes.
