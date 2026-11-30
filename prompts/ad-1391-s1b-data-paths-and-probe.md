# AD-1391 S1b (#1968): rules 3 and 4 relate non-.py paths to the tests that open or name them; the selection probe is decided

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**What this file holds:** slice **S1b1** (the selector's rules 3 and 4), ready to build. It also records the design of slice **S1b2** (the selection probe and its 70% decision gate); S1b2 gets its own build prompt after S1b1 converges (section 2, *Slicing*).
**Status:** S1b1 ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`.
**Contract this continues:** S1a, `prompts/ad-1391-s1-selector-v2-rules.md`, section 2 (*Slicing*, *Rule 3 before S2*, *The probe*). Design: the AD-1391 consult of 2026-11-30 (`logs/architect/inputs/ad1391-design-answer.md`, gitignored, Q1 rules 3 and 4 at lines 27-33).
**Base:** a temporary commit `4933dbc00cd05ef39425d790e3e94dcabe6acd6b` (tree `27abc56583906cda879c8d32defad492749be685`), never on a branch: main's BF-1031/S1b/S1c batch successor of `53fb5cfd` with S1a applied. On the real branch S1b1 goes on top of the reviewed S1a commit. If S1a's review moves an anchor, the orchestrator reruns this prompt's oracle there. Blobs at the base:
- `scripts/select_tests.py` `db52e741439a6ac5d23dc449fc75b80f5b45b7b7` (2,164 lines)
- `tests/test_ad1270f_impact_selector.py` `21a46c32ccdbf648887381e3e4874169d869d57b` (2,234 lines)
- `PROGRESS.md` `78b8a40be227a02803b7009f9fc779ba98ffde7a`
- `DECISIONS.md` `021713df3e776c4e7d25fbed4b00fc8ed07a74d1`

**Number:** AD-1391 is #1968's own number. Nothing new is allocated.
**Dependencies:** S1a (applied at the base).
**Estimated tests:** `tests/test_ad1270f_impact_selector.py` gains 15 test functions (35 collected cases; 31 before the round 1 amendment, section 16); three existing tests are updated in place. No other test file changes in S1b1.
**Scope:** `scripts/select_tests.py`, its test file, the two tracker entries and the regenerated AD ledger pair. The selector stays **shadow-only**: no gate, receipt, map capture, `--select` consumer, nightly or standing-order change. Nothing under `src/probos` changes, so the vessel needs no restart.
**Line endings:** the four working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf`). The blocks below are LF, so match after normalising. All text is ASCII.

---

## 1. Problem

At the base (S1a applied), `select()` treats every changed non-`.py` path the same way. The `unknown-module` loop fires for any path the map does not measure and that is not a `tests/**.py` file (`select_tests.py:1050-1061`). So a change to `PROGRESS.md`, a prompt, a doc or a UI file fails broad, whatever reads it. Every merge carries tracker updates, so this alone sends almost every change to the full suite. The orchestrator's probe found 77 of 77 merges full; its R1 variant, which treated tracker, prompt and doc paths as neutral, was the only reading in which any merge was selectable (`logs/architect/inputs/fallback_rate.py:8`, `:39`).

Two more effects of the same blanket rule:
- A deleted or renamed non-`.py` path fires `change-deleted` or `change-renamed` (`:1021-1029`), though a deleted doc changes no code.
- The S1a invariant (`:1157-1179`) has no evidence form for a data path. A non-`.py` path can never contribute a node (`:1151-1152` adds nodes only for `.py`), so the only possible outcomes are "fail broad" or (before S1a) "silently neutral".

The design's rule 3 (design answer, lines 30-33) relates such a path to the tests that **open** it (S2's audit hook, not built yet) or **name** it. S1b1 builds that rule with naming live and opening as a map input that S2 fills.

## 2. Solution

### Rule 3 and rule 4 (S1b1)

For each changed path that is not `.py`, after the always-full and selector tiers (a path those already send to the full suite is not classified again), on **both** sides of a rename and for a deleted path:

1. **Evidence.** The test files that opened it during the capture (`TestMap.data_readers[path]`) plus the test files whose string literals name it. If any exist, their collected nodes are selected for this path.
2. **`data-read-by-code`.** Otherwise, if a non-test tracked `.py` file names it, the run fails broad. So does a tracked `.py` file that cannot be read or parsed, which might name it.
3. **`data-unmapped`.** Otherwise, if the path is under `tests/` (rule 4), or the map has no open-tracking evidence (`data_readers is None`, every v1 map), the run fails broad.
4. **Neutral.** Otherwise the evidence shows nothing opens it and nothing names it. The path is neutral and recorded in `details` as `neutral: <path>: ...`. This is the one exception to the S1a invariant; `test_no_changed_path_reads_as_neutral_without_evidence` is extended to name it.

**What counts as naming.** The literals are `str` constants found by AST (f-string constant parts included), normalised: stripped, `\` becomes `/`, leading `./` and trailing `/` removed. A literal whose raw value holds a newline is dropped, tested **before** stripping (so `"\ndata/catalog.json\n"`, a line of multi-line prose, names nothing); so is a literal over 260 characters after normalising. A literal names path `P` when it is:
- `P` itself;
- a directory prefix of `P` with **at least two segments** (`docs/development` names `docs/development/seams/a.yaml`; `docs` alone does not);
- a glob (`*`, `?`, `[`) whose text before the first wildcard contains a `/`: the directory before that wildcard names every path under it (`prompts/*.md` names every prompt; `*.md` names nothing);
- `P`'s basename, when no other tracked path carries that basename (a distinctive basename).

**A test file** is a tracked `.py` under `tests/` with a pytest default name (`test_*.py`, `*_test.py`; `pyproject.toml:182` sets only `testpaths`). Every other tracked `.py` file is code, including `tests/` helpers and fixtures.

**Why two segments, not the design's "a directory prefix".** One-segment literals such as `"docs"`, `"tests"` and `"src"` appear in hundreds of files as path pieces (`REPO / "docs" / ...`). As evidence they would let any such test stand in for the real reader of every path below, which suppresses `data-read-by-code` and rule 4. Requiring two segments only removes evidence. A path that loses its evidence becomes full, or neutral only with S2's open tracking present, which then records the real readers. A bare glob is excluded for the same reason (`"*" * 80` is a common literal).

**Why a test that names the path wins over code that names it** (the design's rule 3, "if only non-test code names it"): `PROGRESS.md` is named, as a whole literal, by `src/probos/cognitive/codebase_index.py` and `scripts/gen_ad_ledger.py`, and by two test files, `tests/test_codebase_index.py` and `tests/test_ad1270f_codebase_index_memo.py` (grep, sections 13 and 14; `architect.py`'s `"docs:PROGRESS.md"` and `test_ad1184_ad_ledger.py`'s literals are not whole-literal namings). Requiring "no code names it" would send every tracker change to the full suite until S2. The gap: tests that reach a path only through code that names it are missed until S2's open tracking records them. The nightly (S4) is the backstop. Recorded in DECISIONS and section 15.

**Deleted and renamed paths.** `change-deleted` and `change-renamed` now fire only when either side of the entry is `.py`, anywhere (S1c narrows them further, to `.py` outside `tests/`). A `.py` file renamed to a non-`.py` name still fires `change-renamed`.

**The map field.** `TestMap.data_readers: dict[str, tuple[str, ...]] | None = None`, the last field. `load_map` reads it when the payload holds a mapping of lists. Anything else reads as `None`, so no path can be neutral; a path a test names is still selected. (It does not "only ever select more": naming plus valid opening evidence can select more nodes than naming alone. The guarantee is that absent evidence never yields a neutral disposition.) `MAP_VERSION` stays `"1"` and `capture_map` is unchanged; S2 fills the field.

**Shared, pure building blocks.** S1b2's probe must classify merges exactly as the selector does, from git blobs instead of the working tree. So S1b1 factors the per-path logic into functions that take contents, not a repository:
- `parse_name_status` (from `changed_entries`);
- `change_findings` (the `.py`-only deletion and rename rule);
- `code_findings` (S1a's three code rules and their doubt handling, moved out of `select`);
- `is_test_file`, `PathNames`/`path_names`, `NameIndex`/`name_index` (the literal index);
- `DataDisposition`/`classify_data_path` (rules 3 and 4);
- `data_paths` (which paths rule 3 sees).

`build_name_index(repo_root)` is the only new function that reads files; the probe builds the same index from blobs through `name_index`.

**Heavier designs rejected:**
- *Text search for path names instead of AST literals.* Comments and prose would read as behaviour; the selector is AST-only by charter (module docstring point 4).
- *Tokenise literals (split command strings on whitespace).* More matching is not always safer: a spurious test match suppresses `data-read-by-code`. Whole literals keep evidence meaningful.
- *A persistent literal index cached on disk.* The selector is shadow-only; the cost (3,108 tracked `.py` files parsed once per run that has a data path) is measured in section 3 and is S3b's question.
- *One hop from data path to the tests of the code that names it* (map contexts of the naming module). This is more precise, but it needs the map, so the S1b2 probe cannot project it. It is S2's open tracking in a weaker form. Considered, deferred to S2.

### Slicing (the size decision)

S1b as S1a scoped it is about 1,000 changed lines: about 210 selector source and 260 selector tests, plus about 280 probe and 250 probe tests. That is over one Builder milestone, so it splits again:

| Slice | Contents | Approx. lines |
|---|---|---|
| **S1b1** (this prompt) | Rules 3 and 4, `data_readers`, `.py`-only deletion and rename, the shared pure functions, the invariant exception, `SELECTOR_SELF_PATTERNS` entries for S1b2's two files, trackers. | ~210 source, ~260 tests |
| **S1b2** (next prompt) | `scripts/selection_probe.py` and `tests/test_ad1391_selection_probe.py` (both new, nothing else in the code changes), the real-tip run and the `DECISION-GATE`, trackers. Designed below. | ~280 probe, ~250 tests |

**Gate.** The S1 batch is S1a, S1b1 and S1b2: three coupled slices under one canonical gate, label `ad-1391-s1`, as S1a's section 8 named it. S1c comes after the probe's decision, as its own batch with its own gate (`ad-1391-s1c`). This replaces S1a's "S1a, S1b and S1c are one batch"; the cap of three slices per batch is why.

### S1b2: the probe (decided now, built next)

**Files.** S1b2 creates `scripts/selection_probe.py` and `tests/test_ad1391_selection_probe.py`. S1b1 already lists both in `SELECTOR_SELF_PATTERNS`. S1b2 changes no other code file.

**Read-only, stdlib only, git objects only.**
- It imports only the standard library. It loads `select_tests.py` from its own directory by path, as `_load_gate_timing` does (`select_tests.py:141-163`), under the module name `select_tests`. `select_tests.py` itself imports `yaml`, so the probe runs with the venv's interpreter.
- It never reads the working tree. Its git calls:
  - `git rev-parse --verify --quiet <tip>^{commit}`;
  - `git log --first-parent --format=%H%x09%P%x09%ct%x09%s <tip>`;
  - `git diff --name-status -M -z <parent> <merge>`;
  - `git ls-tree -r -z --full-tree <rev>`;
  - `git cat-file --batch`, once per merge, fed only the blob shas not already cached.
- `PathNames` are cached by blob sha, so the about 3,100 `.py` files are parsed once and later merges parse only their new blobs.

**CLI.** `selection_probe.py --repo PATH --tip SHA --since YYYY-MM-DD --expect-ad1270f F/M [--min-merges 30]`.
- `--tip` must be a full 40-hex sha (never a ref such as `origin/main`); anything else exits 2.
- `--since` means 00:00:00 UTC of that date. Merges are filtered in Python on `%ct >= since`, never with git's `--since`, which fills a bare date with the current time of day.
- Merges are the first-parent commits whose subject starts with `Merge pull request #`. Rows run oldest first.

**Contents.** The selector's rules need each merge's new contents only: the changed `.py` blobs for the code rules, and every `.py` blob for the name index. The first parent supplies only the diff. S1c's body-only rule will add `<parent>:<path>` reads through the same cached reader.

**Three columns per merge** (reason ids, sorted):

| Column | Rules |
|---|---|
| `ad1270f` | A frozen reimplementation of `fallback_rate.py`'s "current path rules". It has its own copies of the base's 15 `BLAST_RADIUS_PATTERNS` (`git show 53fb5cfd:scripts/select_tests.py`, lines 217-233) and four `SELECTOR_SELF_PATTERNS`. `D` gives `change-deleted`; `R`/`C` gives `change-renamed`. The new-side path is checked against both pattern lists, and gets `unknown-module` unless it is a `src/probos/**.py` tracked at the **tip** or a `tests/**.py`. This column reproduces that probe; it does not improve on it. |
| `conservative` | S1's map-independent rules plus every map-dependent unknown resolved **against** selection (table below). |
| `optimistic` | S1's map-independent rules only. |

Both S1 columns call the shared functions:
- `matches_any` on `BLAST_RADIUS_PATTERNS` without the hubs, and on `SELECTOR_SELF_PATTERNS`;
- `change_findings`, `code_findings`, `data_paths`;
- `classify_data_path` with `data_readers={}`: open tracking present and empty, as S1a section 2 decided.

| Situation (map-dependent) | conservative | optimistic | Resolved by |
|---|---|---|---|
| a path matches `HUB_PATTERNS` (the five hub entries still at the end of `BLAST_RADIUS_PATTERNS`, `select_tests.py:282-286`) | `hub` | selectable | S1c's importer hop and wide reach |
| `data-read-by-code` | full | selectable | S2's open tracking |
| a `.py` deleted or renamed with both sides under `tests/` | full | selectable | S1c's drift set |
| an added `.py` under `src/probos/` | `unknown-module` | selectable | S1c's module-level rule |
| a changed `.py` under `tests/` that is not a test file | `unknown-module` | selectable | S1c's importer hop |

In both columns:
- `blast-radius` for the non-hub patterns;
- `selector-self-change`;
- the three code rules;
- `change-deleted`/`change-renamed` for other `.py` entries;
- `unknown-module` for a `.py` outside `src/probos/` and `tests/`;
- `data-unmapped`.

A modified `src/probos` module is assumed measured with contexts in both columns. The import-time-only case (S1a's invariant) cannot be projected without a map (section 15).

**Premises** (each exits 2 with `PREMISE FAILED: <reason>`, printed after the summary in this order; with any failure the `DECISION-GATE` line is not printed):
1. the tip is a full sha and a commit;
2. at least `--min-merges` merges (default 30);
3. the `ad1270f` column reads exactly `--expect-ad1270f`;
4. at least one merge's conservative set holds `process-code`, `storage-code`, `data-read-by-code` or `data-unmapped` (the S1 tiers fire on real data);
5. at least one merge is selectable under the conservative figure;
6. every requested blob was returned (`git cat-file --batch` printed no `missing`), and every diff and tree listing succeeded.

**Output** (stdout, bytes `ascii` with `backslashreplace`, `\n` line ends, no timestamps, no paths, no subjects):
```
selection-probe ad-1391.1 tip=<sha40> since=<YYYY-MM-DD> merges=<M>
<sha40> pr=#<N> files=<n> ad1270f=<ids|selectable> conservative=<ids|selectable> optimistic=<ids|selectable>
...
unparsed .py files at tip: <k>
reasons ad1270f: <id>=<merges> ...      (sorted by id; "none" when empty)
reasons conservative: ...
reasons optimistic: ...
AD-1270f rules: full F/M
S1 conservative (hubs full): full X/M (P%)
S1 optimistic (hubs measured): full Y/M (Q%)
DECISION-GATE threshold 70%: PROCEED | STOP | INDETERMINATE
```
- The version token is `select_tests.SELECTOR_VERSION`.
- Percentages are integer arithmetic, rounded half up to one decimal: `tenths = (2000 * X + M) // (2 * M)`.
- The gate compares integers: **PROCEED** when `100 * X <= 70 * M`; **STOP** when `100 * Y > 70 * M`; otherwise **INDETERMINATE**.
- So the output is byte-identical across runs on the same repository objects and tip. The orchestrator compares sha256.

**Pinned tip and window.**
- `--tip 53fb5cfd68514e87c90a8b603abb086890e17078 --since 2026-11-10`: S1a's own base, and present in every checkout of this work.
- **79** merges at that tip (`git log --first-parent "--since=2026-11-10 00:00:00 +0000"`, section 13).
- The design's "77 of 77" matches tip `a787a618` (Merge #1944): 77 merges in the same window, section 13. Main has since moved two merges.
- The orchestrator now runs `fallback_rate.py` at the pinned tip and window (section 16, *Needed from the orchestrator*); its full count `F` becomes the `--expect-ad1270f F/79` of S1b2's command. If that run's merge count is not 79, S1b2 stops and returns to the Architect.

**S1b2 tests** (synthetic repository, git plumbing, fixed author and committer dates, `commit.gpgsign=false`, so shas are reproducible). There are 14 planted merges plus three commits the listing must exclude: a direct commit on main, a `Merge branch` merge, and a `Merge pull request` dated before `--since`. Planted:

| # | Change | ad1270f | conservative | optimistic |
|---|---|---|---|---|
| 1 | `src/probos/alpha.py` edited | selectable | selectable | selectable |
| 2 | `src/probos/spawner.py` added, calls `subprocess.run` | selectable | process-code | process-code |
| 3 | `src/probos/store.py` added, `import sqlite3` | selectable | storage-code | storage-code |
| 4 | `src/probos/plugin.py` added, `import_module(name)` | selectable | dynamic-import | dynamic-import |
| 5 | `uv.lock` edited | unknown-module | blast-radius | blast-radius |
| 6 | `src/probos/runtime.py` edited | blast-radius | hub | selectable |
| 7 | `data/catalog.json` (a test names it) | unknown-module | selectable | selectable |
| 8 | `data/settings.json` (only `src/probos/loader.py` names it) | unknown-module | data-read-by-code | selectable |
| 9 | `PROGRESS.md` (named by nothing) | unknown-module | selectable | selectable |
| 10 | `tests/fixtures/sample.json` (named by nothing) | unknown-module | data-unmapped | data-unmapped |
| 11 | `scripts/select_tests.py` (stand-in file) | selector-self-change | selector-self-change | selector-self-change |
| 12 | `tests/test_old.py` deleted | change-deleted | change-deleted | selectable |
| 13 | `notes/old.txt` deleted (named by nothing) | change-deleted, unknown-module | selectable | selectable |
| 14 | `scripts/tool.py` edited | unknown-module | unknown-module | unknown-module |

Expected: `merges=14`; `AD-1270f rules: full 10/14`; `S1 conservative (hubs full): full 10/14 (71.4%)`; `S1 optimistic (hubs measured): full 7/14 (50.0%)`; `DECISION-GATE threshold 70%: INDETERMINATE`. The run uses `--min-merges 5 --expect-ad1270f 10/14`.

Tests:
- the exact rows and summary, with shas taken from `git rev-parse`;
- two runs byte-identical;
- a pure, parametrized `decision()` test: (7, 7, 10) PROCEED at exactly 70%; (8, 8, 10) STOP; (8, 7, 10) INDETERMINATE; (7, 8, 10) PROCEED;
- one premise-failure test each:
  - fewer merges than `--min-merges`;
  - a wrong `--expect-ad1270f`;
  - a ref given as `--tip`;
  - a `.py` blob's loose object deleted (`os.chmod` to writable first, for Windows), so `missing` gives exit 2;
- `HUB_PATTERNS == select_tests.BLAST_RADIUS_PATTERNS[-5:]`. S1c updates that test when it deletes the hubs;
- `SELECTOR_SELF_PATTERNS` matches both new files.

**Who runs it.**
- The Builder runs it once with `--repo D:/ProbOS` at the pinned tip and pastes the output.
- The orchestrator reruns it on the frozen candidate, compares sha256, and posts the summary block on #1968.
- STOP and INDETERMINATE follow S1a section 2 (*If it reads STOP*): the batch still merges (shadow-only), and S1c is not started until the Architect reviews the reason table.

**Seams left for S1c** (S1b builds none of S1c's rules):
1. `change_findings`: S1c narrows its `.py` condition to "not both sides under `tests/`". This is one condition, and the probe's conservative column already projects it.
2. `select()`'s per-path selection loop (`found` per path) is where S1c's body-only and module-level rules add nodes for a `.py` path. `SMOKE_TEST_FILES` join `selected` beside the uncontexted census.
3. Wide reach goes after the loop and before the `selected` return.
4. Drift goes in `stale_map_paths`'s caller.
5. `build_name_index` reads every tracked `.py` once. S1c's static import graph can share that read, by parsing once and extracting both literals and imports.
6. In the probe, `HUB_PATTERNS` and its alignment test are the one place S1c must edit when it deletes the hubs. The conservative column then reads S1c's wide-reach result if S1c exposes it as a pure function, or keeps the five patterns as a historical projection.

## 3. Operation order and commit (S1b1)

| Step | Who | What |
|---|---|---|
| 1 | Builder | On the S1a commit, record the collected count: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py --collect-only -q -n 0`. Apply P-1 to P-14 (`scripts/select_tests.py`), then P-15 to P-18 (`tests/test_ad1270f_impact_selector.py`), in order. Run the focused command (section 6) and the mutation campaign (section 7). |
| 2 | Builder | Measure the live index cost once and report it: `d:/ProbOS/.venv/Scripts/python.exe -c "import importlib.util,sys,time;from pathlib import Path;s=importlib.util.spec_from_file_location('select_tests','scripts/select_tests.py');m=importlib.util.module_from_spec(s);sys.modules['select_tests']=m;s.loader.exec_module(m);t=time.perf_counter();i=m.build_name_index(Path('.'));print(len(i.files),len(i.unreadable()),round(time.perf_counter()-t,1))"`. It is read-only. Report the file count, the unreadable count and the seconds. **A nonzero unreadable count is a hard stop for the Architect**: it would make every unnamed data path `data-read-by-code`. |
| 3 | Builder | Apply P-19 and P-20, regenerate the AD ledger pair (section 9), and commit with explicit paths: `AD-1391 S1b1: rules 3 and 4 relate non-.py paths to the tests that open or name them (Refs #1968)`. |
| 4 | Orchestrator | One consolidated focused check on the frozen candidate (section 6), then the Diff Reviewer (section 10). |
| 5 | Orchestrator | No gate for S1b1 alone: it rides the `ad-1391-s1` batch gate with S1a and S1b2 (section 8). |

## 4. Builder: may and may not

**May:**
- wrap long lines and adjust comment wording, keeping every substring a test asserts (section 6) and every fact the comments state;
- order the new tests within the inserted block.

**May not:**
- change `BLAST_RADIUS_PATTERNS` (`check_config_facade.py:1146` reads it by AST as one literal tuple), `capture_map`, `MAP_VERSION`, `SELECTOR_VERSION`, `run_test_gate.py`, `check_config_facade.py`, or the promotion condition in the module docstring (`:16-29`);
- add an import (none is needed: `ast`, `fnmatch`, `dataclass`, `Iterable` are imported at `:114-129`);
- create `scripts/selection_probe.py` or its test (S1b2);
- run `select_tests.py --shadow` without `--dry-run`, or `--declare-enrollment`;
- commit a mutant, a `.mutbak` file or a measurement output;
- stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop. Report it to the Architect and do not improvise.

## 5. Implementation (S1b1)

### Section 1: rule ids, self patterns, constants and the docstring (`scripts/select_tests.py`)

**P-1** (`FAIL_BROAD_RULES` comment)

SEARCH:
```
#: ``process-code`` and ``storage-code`` (a changed non-test module starts or
#: signals a process, or touches SQLite storage).
FAIL_BROAD_RULES: tuple[str, ...] = (
```
REPLACE:
```
#: ``process-code`` and ``storage-code`` (a changed non-test module starts or
#: signals a process, or touches SQLite storage).
#:
#: AD-1391 S1b adds two for a changed non-``.py`` path (rules 3 and 4, see
#: :func:`classify_data_path`): ``data-read-by-code`` (no test file opens or
#: names it, but non-test code may read it) and ``data-unmapped`` (no test
#: file opens or names it, and the map cannot show that nothing does).
FAIL_BROAD_RULES: tuple[str, ...] = (
```

**P-2** (`FAIL_BROAD_RULES` entries)

SEARCH:
```
    "process-code",
    "storage-code",
    "uncontexted-test",
```
REPLACE:
```
    "process-code",
    "storage-code",
    "data-read-by-code",
    "data-unmapped",
    "uncontexted-test",
```

**P-3** (`SELECTOR_SELF_PATTERNS`)

SEARCH:
```
SELECTOR_SELF_PATTERNS: tuple[str, ...] = (
    "scripts/select_tests.py",
    "tests/test_ad1270f_impact_selector.py",
```
REPLACE:
```
SELECTOR_SELF_PATTERNS: tuple[str, ...] = (
    "scripts/select_tests.py",
    "tests/test_ad1270f_impact_selector.py",
    # AD-1391 S1b2 creates these two: the selection probe loads this module and
    # projects its rules over past merges.
    "scripts/selection_probe.py",
    "tests/test_ad1391_selection_probe.py",
```

**P-4** (rule-3 constants)

SEARCH:
```
_MEASURED_SOURCE_PREFIX = "src/probos/"
```
REPLACE:
```
_MEASURED_SOURCE_PREFIX = "src/probos/"

#: Rule 3 (AD-1391 S1b): a string literal longer than this, or with a newline,
#: is prose, never a repository path.
_LITERAL_MAX_LENGTH = 260
#: A literal holding any of these is a glob; the directory before the first
#: one names every path under it.
_GLOB_CHARACTERS = "*?["
#: A directory literal names the paths under it only from two segments up.
#: ``"docs"`` or ``"tests"`` alone appears in hundreds of files as a path
#: piece; as evidence it would let any of them stand in for the real reader.
_MIN_PREFIX_SEGMENTS = 2
```

**P-5** (module docstring, point 6; the promotion condition at `:16-29` is untouched)

SEARCH:
```
    nodes before that widening, which is the exact miss shape the ledger would
    have recorded as a clean ``selected`` verdict.
```
REPLACE:
```
    nodes before that widening, which is the exact miss shape the ledger would
    have recorded as a clean ``selected`` verdict. AD-1391 S1b (#1968)
    replaces the widening for non-``.py`` paths with rule 3
    (:func:`classify_data_path`): the test files that open or name the path
    are selected; a path only code names fails broad (``data-read-by-code``);
    a path nothing names fails broad (``data-unmapped``) unless the map's
    open-tracking evidence shows nothing opens it, and then it is neutral,
    recorded in ``details``.
```

### Section 2: the shared pure functions (`scripts/select_tests.py`)

**P-6** (`changed_entries` delegates its parsing to `parse_name_status`)

SEARCH:
```
    fields = [item for item in (completed.stdout or "").split("\0") if item]
    entries: list[ChangeEntry] = []
    index = 0
    while index < len(fields):
        raw_status = fields[index]
        letter = raw_status[:1]
        index += 1
        if letter in {"R", "C"}:
            if index + 1 >= len(fields):
                break
            old_path = fields[index].replace("\\", "/")
            new_path = fields[index + 1].replace("\\", "/")
            index += 2
            entries.append(ChangeEntry(letter, raw_status, new_path, old_path))
        else:
            if index >= len(fields):
                break
            path = fields[index].replace("\\", "/")
            index += 1
            entries.append(ChangeEntry(letter, raw_status, path))
    return tuple(sorted(entries, key=lambda item: (item.path, item.status))), ()
```
REPLACE:
```
    return parse_name_status(completed.stdout or ""), ()


def parse_name_status(output: str) -> tuple[ChangeEntry, ...]:
    """Entries of ``git diff --name-status -M -z`` output, sorted by path.

    Shared with the AD-1391 S1b2 probe, which diffs two commits instead of the
    working tree.
    """
    fields = [item for item in output.split("\0") if item]
    entries: list[ChangeEntry] = []
    index = 0
    while index < len(fields):
        raw_status = fields[index]
        letter = raw_status[:1]
        index += 1
        if letter in {"R", "C"}:
            if index + 1 >= len(fields):
                break
            old_path = fields[index].replace("\\", "/")
            new_path = fields[index + 1].replace("\\", "/")
            index += 2
            entries.append(ChangeEntry(letter, raw_status, new_path, old_path))
        else:
            if index >= len(fields):
                break
            path = fields[index].replace("\\", "/")
            index += 1
            entries.append(ChangeEntry(letter, raw_status, path))
    return tuple(sorted(entries, key=lambda item: (item.path, item.status)))
```

**P-7** (after `storage_code_sites`: the per-entry rules and the data-path section)

SEARCH:
```
                    f"{STORAGE_PROTOCOL}"
                )
    return sorted(findings)


# ---------------------------------------------------------------------------
# Seam manifest input
```
REPLACE:
```
                    f"{STORAGE_PROTOCOL}"
                )
    return sorted(findings)


def code_findings(
    path: str, source: str | None, error: str = ""
) -> list[tuple[str, str]]:
    """``(rule, detail)`` pairs for one changed ``.py`` file's content.

    ``dynamic-import`` reads every file. ``process-code`` and ``storage-code``
    read non-test modules only: about 270 test files use a process or SQLite
    API for their own fixtures (git, temporary databases), and a changed test
    file already selects its own nodes. ``source`` ``None`` means the file
    could not be read, and doubt fires every rule that applies. Shared by
    :func:`select` and the AD-1391 S1b2 probe.
    """
    code_rules = not path.startswith("tests/")
    if source is None:
        unread = (
            ("dynamic-import", "process-code", "storage-code")
            if code_rules
            else ("dynamic-import",)
        )
        return [(rule, f"{path} could not be read: {error}") for rule in unread]
    findings = [
        ("dynamic-import", found) for found in dynamic_import_sites(source, path)
    ]
    if code_rules:
        findings.extend(
            ("process-code", found) for found in process_code_sites(source, path)
        )
        findings.extend(
            ("storage-code", found) for found in storage_code_sites(source, path)
        )
    return findings


def change_findings(entry: ChangeEntry) -> list[tuple[str, str]]:
    """``change-deleted`` or ``change-renamed`` when either side is ``.py``.

    AD-1391 S1b (#1968): a deleted or renamed non-``.py`` path goes through
    rule 3 on both sides instead (:func:`classify_data_path`), so a test that
    names it is selected and doubt still fails broad.
    """
    if not (entry.path.endswith(".py") or (entry.old_path or "").endswith(".py")):
        return []
    if entry.status == "D":
        return [("change-deleted", entry.path)]
    if entry.status in {"R", "C"}:
        return [
            (
                "change-renamed",
                f"{entry.old_path} -> {entry.path} ({entry.raw_status})",
            )
        ]
    return []


# ---------------------------------------------------------------------------
# Data paths: rules 3 and 4 (AD-1391 S1b, #1968)
# ---------------------------------------------------------------------------


def is_test_file(path: str) -> bool:
    """A ``.py`` under ``tests/`` with a pytest default name.

    Every other tracked ``.py`` file, ``tests/`` helpers and fixtures included,
    is code: a path it names is read by code, not by a test.
    """
    name = path.rsplit("/", 1)[-1]
    return path.startswith("tests/") and (
        fnmatch.fnmatchcase(name, "test_*.py") or fnmatch.fnmatchcase(name, "*_test.py")
    )


@dataclass(frozen=True)
class PathNames:
    """The string literals of one ``.py`` file that can name a path."""

    literals: frozenset[str]
    glob_dirs: frozenset[str]


def path_names(source: str) -> PathNames | None:
    """Every ``str`` constant in ``source``, normalised as a repo-relative path.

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
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        value = node.value.strip().replace("\\", "/")
        while value.startswith("./"):
            value = value[2:]
        value = value.rstrip("/")
        if not value or "\n" in node.value or len(value) > _LITERAL_MAX_LENGTH:
            continue
        literals.add(value)
        cut = min(
            (value.find(mark) for mark in _GLOB_CHARACTERS if mark in value),
            default=-1,
        )
        if cut >= 0 and "/" in value[:cut]:
            glob_dirs.add(value[:cut].rsplit("/", 1)[0])
    return PathNames(frozenset(literals), frozenset(glob_dirs))


@dataclass(frozen=True)
class NameIndex:
    """Which tracked ``.py`` files name a path in a string literal.

    ``files`` holds every tracked ``.py`` file's :class:`PathNames`, or ``None``
    when it could not be read or parsed. ``owners`` maps each basename to the
    tracked paths carrying it, so a basename names a path only when no other
    tracked path carries it.
    """

    files: dict[str, PathNames | None]
    owners: dict[str, tuple[str, ...]]

    def namers(self, path: str) -> tuple[str, ...]:
        """Files with a literal naming ``path``: the exact path, a directory
        prefix of at least two segments, a glob's directory, or a distinctive
        basename."""
        parts = path.split("/")
        candidates = {path}
        candidates.update(
            "/".join(parts[:count])
            for count in range(_MIN_PREFIX_SEGMENTS, len(parts))
        )
        if set(self.owners.get(parts[-1], ())) <= {path}:
            candidates.add(parts[-1])
        found = [
            name
            for name, names in self.files.items()
            if names is not None
            and (
                names.literals & candidates
                or any(path.startswith(f"{folder}/") for folder in names.glob_dirs)
            )
        ]
        return tuple(sorted(found))

    def unreadable(self) -> tuple[str, ...]:
        """Tracked ``.py`` files that could not be read or parsed."""
        return tuple(sorted(name for name, names in self.files.items() if names is None))


def name_index(tracked: Iterable[str], files: dict[str, PathNames | None]) -> NameIndex:
    """A :class:`NameIndex` from the tracked paths and the ``.py`` files' names.

    Pure: the selector feeds it the working tree, the S1b2 probe git blobs.
    """
    owners: dict[str, list[str]] = {}
    for path in tracked:
        owners.setdefault(path.rsplit("/", 1)[-1], []).append(path)
    return NameIndex(
        files=dict(files),
        owners={name: tuple(sorted(found)) for name, found in owners.items()},
    )


def build_name_index(repo_root: Path) -> NameIndex | None:
    """The name index of the working tree's tracked files, or ``None`` when git
    cannot list them. Reads every tracked ``.py`` file, so :func:`select` builds
    it only when the change has a path for rule 3."""
    tracked = tracked_files(repo_root)
    if tracked is None:
        return None
    files: dict[str, PathNames | None] = {}
    for name in tracked:
        if not name.endswith(".py"):
            continue
        target = repo_root / name
        if not target.is_file():
            continue  # deleted in the working tree: it names nothing there
        try:
            files[name] = path_names(target.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            files[name] = None
    return name_index(tracked, files)


@dataclass(frozen=True)
class DataDisposition:
    """How rules 3 and 4 relate one changed non-``.py`` path to tests.

    ``rule`` is a fail-broad rule id, or empty. With no rule, ``evidence`` lists
    the test files to select, or ``neutral`` is true: the one neutral
    disposition, which the caller records in ``details``.
    """

    path: str
    rule: str
    detail: str
    evidence: tuple[str, ...] = ()
    neutral: bool = False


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
    if index is None:
        return DataDisposition(
            path, "data-unmapped", f"{path}: the name index could not be built"
        )
    readers = data_readers.get(path, ()) if data_readers is not None else ()
    namers = index.namers(path)
    tests = sorted({*readers, *(name for name in namers if is_test_file(name))})
    if tests:
        return DataDisposition(
            path,
            "",
            f"{path} is opened or named by {len(tests)} test file(s), "
            f"first={tests[0]}",
            evidence=tuple(tests),
        )
    code = sorted(
        {*(name for name in namers if not is_test_file(name)), *index.unreadable()}
    )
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
        path,
        "",
        f"{path}: open-tracking evidence shows no test opens it and no tracked "
        ".py file names it",
        neutral=True,
    )


def data_paths(paths: Iterable[str]) -> tuple[str, ...]:
    """The changed paths rule 3 classifies: not ``.py``, and not already sent
    to the full suite by the always-full or selector tier."""
    return tuple(
        path
        for path in paths
        if not path.endswith(".py")
        and matches_any(path, BLAST_RADIUS_PATTERNS) is None
        and matches_any(path, SELECTOR_SELF_PATTERNS) is None
    )


# ---------------------------------------------------------------------------
# Seam manifest input
```

### Section 3: the map carries optional open-tracking evidence (`scripts/select_tests.py`)

**P-8** (`TestMap`)

SEARCH:
```
    uncontexted_tests: tuple[str, ...]

    def files_to_contexts(self) -> dict[str, tuple[str, ...]]:
```
REPLACE:
```
    uncontexted_tests: tuple[str, ...]
    #: AD-1391 S1b (#1968): data path -> the test files that opened it during
    #: the capture. ``None`` (every v1 map) means no open-tracking evidence, so
    #: no path can be neutral. S2's audit hook fills it; ``MAP_VERSION`` stays
    #: ``"1"`` because the field is optional.
    data_readers: dict[str, tuple[str, ...]] | None = None

    def files_to_contexts(self) -> dict[str, tuple[str, ...]]:
```

**P-9** (`load_map` reads the field)

SEARCH:
```
    measured = payload.get("measured_files")
    uncontexted = payload.get("uncontexted_tests")
    return (
```
REPLACE:
```
    measured = payload.get("measured_files")
    uncontexted = payload.get("uncontexted_tests")
    # AD-1391 S1b: optional open-tracking evidence. Anything but a mapping of
    # lists reads as absent (``None``): without evidence no path is neutral,
    # though a path a test names is still selected.
    readers_raw = payload.get("data_readers")
    data_readers: dict[str, tuple[str, ...]] | None = None
    if isinstance(readers_raw, dict) and all(
        isinstance(files, list) for files in readers_raw.values()
    ):
        data_readers = {
            str(name).replace("\\", "/"): tuple(
                sorted(str(found).replace("\\", "/") for found in files)
            )
            for name, files in readers_raw.items()
        }
    return (
```

**P-10** (`load_map` passes it)

SEARCH:
```
            uncontexted_tests=tuple(sorted(str(node) for node in uncontexted))
            if isinstance(uncontexted, list)
            else (),
```
REPLACE:
```
            uncontexted_tests=tuple(sorted(str(node) for node in uncontexted))
            if isinstance(uncontexted, list)
            else (),
            data_readers=data_readers,
```

### Section 4: `select()` (`scripts/select_tests.py`)

**P-11** (deletions and renames: `.py` only)

SEARCH:
```
    for entry in entries:
        if entry.status == "D":
            reasons.add("change-deleted")
            details.append(f"change-deleted: {entry.path}")
        elif entry.status in {"R", "C"}:
            reasons.add("change-renamed")
            details.append(
                f"change-renamed: {entry.old_path} -> {entry.path} ({entry.raw_status})"
            )
```
REPLACE:
```
    for entry in entries:
        for rule, detail in change_findings(entry):
            reasons.add(rule)
            details.append(f"{rule}: {detail}")
```

**P-12** (`unknown-module` reads `.py` paths only)

SEARCH:
```
    for path in paths:
        if path in measured:
            continue
```
REPLACE:
```
    for path in paths:
        if not path.endswith(".py"):
            # AD-1391 S1b: rule 3 below relates a non-.py path, or fails broad
            # with ``data-read-by-code`` or ``data-unmapped``.
            continue
        if path in measured:
            continue
```

**P-13** (the code rules through `code_findings`, then rule 3)

SEARCH:
```
        # The code rules read non-test modules only: about 270 test files use a
        # process or SQLite API for their own fixtures (git, temporary
        # databases), and a changed test file already selects its own nodes.
        code_rules = not entry.path.startswith("tests/")
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unread = (
                ("dynamic-import", "process-code", "storage-code")
                if code_rules
                else ("dynamic-import",)
            )
            for rule in unread:
                reasons.add(rule)
                details.append(f"{rule}: {entry.path} could not be read: {exc}")
            continue
        for finding in dynamic_import_sites(source, entry.path):
            reasons.add("dynamic-import")
            details.append(f"dynamic-import: {finding}")
        if not code_rules:
            continue
        for finding in process_code_sites(source, entry.path):
            reasons.add("process-code")
            details.append(f"process-code: {finding}")
        for finding in storage_code_sites(source, entry.path):
            reasons.add("storage-code")
            details.append(f"storage-code: {finding}")
```
REPLACE:
```
        source_path = repo_root / entry.path
        try:
            source = source_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings = code_findings(entry.path, None, str(exc))
        else:
            findings = code_findings(entry.path, source)
        for rule, detail in findings:
            reasons.add(rule)
            details.append(f"{rule}: {detail}")

    # AD-1391 S1b, rules 3 and 4: a changed non-.py path is related to tests by
    # the test files that open it (the map's open-tracking evidence) or name it.
    data_evidence: dict[str, tuple[str, ...]] = {}
    neutral: set[str] = set()
    pending = data_paths(paths)
    if pending:
        names = build_name_index(repo_root)
        for path in pending:
            disposition = classify_data_path(path, names, test_map.data_readers)
            if disposition.rule:
                reasons.add(disposition.rule)
                details.append(f"{disposition.rule}: {disposition.detail}")
            elif disposition.neutral:
                neutral.add(path)
                details.append(f"neutral: {disposition.detail}")
            else:
                data_evidence[path] = disposition.evidence
```

**P-14** (the per-path selection: a data path selects its evidence; a neutral path is skipped)

SEARCH:
```
    for path in paths:
        found: set[str] = set()
        for context in files_to_contexts.get(path, ()):
            found.update(context_index.get(context, ()))
        if path.endswith(".py"):
            found.update(node for node in full if node.split("::", 1)[0] == path)
        if not found:
```
REPLACE:
```
    for path in paths:
        if path in neutral:
            # The one neutral disposition (AD-1391 S1b): open-tracking evidence
            # shows nothing opens it and no tracked .py file names it. It is in
            # ``details`` already, never silent.
            continue
        found: set[str] = set()
        for context in files_to_contexts.get(path, ()):
            found.update(context_index.get(context, ()))
        if path.endswith(".py"):
            found.update(node for node in full if node.split("::", 1)[0] == path)
        else:
            readers = set(data_evidence.get(path, ()))
            found.update(node for node in full if node.split("::", 1)[0] in readers)
        if not found:
```

### Section 5: the tests (`tests/test_ad1270f_impact_selector.py`)

**P-15** (the rule-id pin)

SEARCH:
```
    "process-code": "test_process_code_fails_broad",
    "storage-code": "test_storage_code_fails_broad",
}
```
REPLACE:
```
    "process-code": "test_process_code_fails_broad",
    "storage-code": "test_storage_code_fails_broad",
    # AD-1391 S1b (#1968).
    "data-read-by-code": "test_data_read_by_code_fails_broad",
    "data-unmapped": "test_data_unmapped_fails_broad",
}
```

**P-16** (the invariant test names its one exception: docstring)

SEARCH:
```
    ``movable.py`` is measured but carries no context (its code runs only at
    import). At the base, the selection guard looked only at the whole change
    set, so ``alpha.py``'s tests made this change read ``selected`` and
    ``movable.py`` contributed nothing.
    """
```
REPLACE:
```
    ``movable.py`` is measured but carries no context (its code runs only at
    import). At the base, the selection guard looked only at the whole change
    set, so ``alpha.py``'s tests made this change read ``selected`` and
    ``movable.py`` contributed nothing.

    The one recorded exception (AD-1391 S1b): a non-``.py`` path that the
    map's open-tracking evidence shows nothing opens, and that no tracked
    ``.py`` file names, is neutral. It appears in ``details`` as ``neutral:``,
    never silently, and only with that evidence: without it the same path is
    ``data-unmapped``.
    """
```

**P-17** (the exception's assertions, then the S1b tests, after the invariant test)

SEARCH:
```
    assert not any("src/probos/alpha.py resolved" in d for d in result.details)
    assert result.nodes == result.full_nodes


# ---------------------------------------------------------------------------
# Non-firing tests -- one per rule ID, on a discriminating benign input
```
REPLACE:
```
    assert not any("src/probos/alpha.py resolved" in d for d in result.details)
    assert result.nodes == result.full_nodes

    # The one recorded exception (AD-1391 S1b).
    _git(repo, "checkout", "--", "src/probos/movable.py")
    (repo / "notes").mkdir()
    (repo / "notes" / "plan.txt").write_text("plan\n", encoding="utf-8")
    _git(repo, "add", "notes/plan.txt")
    with_evidence = _select(
        selector, repo, _map(selector, repo, head, data_readers={})
    )
    assert with_evidence.changed_paths == ("notes/plan.txt", "src/probos/alpha.py")
    assert with_evidence.verdict == "selected"
    assert [d for d in with_evidence.details if d.startswith("neutral: ")] == [
        "neutral: notes/plan.txt: open-tracking evidence shows no test opens it "
        "and no tracked .py file names it"
    ]
    without_evidence = _select(selector, repo, _map(selector, repo, head))
    assert without_evidence.verdict == "fail-broad"
    assert without_evidence.reasons == ("data-unmapped",)


# ---------------------------------------------------------------------------
# AD-1391 S1b (#1968): rules 3 and 4, changed non-.py paths
# ---------------------------------------------------------------------------


def _make_data_repo(tmp_path: Path, *, test_names_it: bool) -> tuple[Path, str]:
    """``_make_repo`` plus a data file a module names, committed as main.

    ``src/probos/loader.py`` names ``data/catalog.json``; with
    ``test_names_it`` the test file names it too. ``docs/guide.md`` is named
    by nothing.
    """
    repo, _ = _make_repo(tmp_path)
    (repo / "data").mkdir()
    (repo / "data" / "catalog.json").write_text('{"catalog": 1}\n', encoding="utf-8")
    (repo / "src" / "probos" / "loader.py").write_text(
        'CATALOG = "data/catalog.json"\n', encoding="utf-8"
    )
    if test_names_it:
        (repo / "tests" / "test_alpha.py").write_text(
            'FIXTURE = "data/catalog.json"\n\n\n'
            "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
            "def test_three():\n    pass\n",
            encoding="utf-8",
        )
    head = _advance_main(repo, "docs/guide.md", "# guide\n")
    return repo, head


def test_data_read_by_code_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """Only non-test code names the path. The tests that reach it through that
    code are unknown until S2's open tracking, so the run is full."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-read-by-code",)
    assert (
        "data-read-by-code: data/catalog.json: no test file opens or names it, "
        "and non-test code may read it, first=src/probos/loader.py"
    ) in result.details


def test_data_unmapped_fails_broad(selector: ModuleType, tmp_path: Path) -> None:
    """Nothing names the path and the map has no open-tracking evidence (every
    v1 map): no evidence is full, never neutral."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: docs/guide.md: no test file names it and the map has no "
        "open-tracking evidence"
    ) in result.details


def test_a_test_that_names_a_data_path_selects_its_file(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The control for both data rules: a test file names the path, so its
    nodes are selected, though code names it too (the design's rule 3)."""
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert result.nodes == FULL_NODES


def test_open_tracking_evidence_selects_the_test_files_that_opened_the_path(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    readers = {"docs/guide.md": ("tests/test_alpha.py",)}
    result = _select(
        selector, repo, _map(selector, repo, head, data_readers=readers)
    )
    assert result.verdict == "selected"
    assert result.reasons == ()
    assert result.nodes == FULL_NODES


def test_naming_evidence_without_a_collected_node_falls_to_the_invariant(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Property (b): a test file names the path but collects no node. The path
    resolves to zero tests, so the S1a invariant fails the run broad, though
    ``alpha.py``'s change selects nodes of its own."""
    repo, _ = _make_data_repo(tmp_path, test_names_it=False)
    head = _advance_main(
        repo, "tests/test_gamma.py", 'FIXTURE = "data/catalog.json"\n'
    )
    (repo / "data" / "catalog.json").write_text('{"catalog": 2}\n', encoding="utf-8")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.changed_paths == ("data/catalog.json", "src/probos/alpha.py")
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert result.details == (
        "unknown-module: data/catalog.json resolved to zero tests; a changed "
        "path with no evidence is fail-broad, never neutral",
    )
    assert result.nodes == result.full_nodes


def test_opening_evidence_without_a_collected_node_falls_to_the_invariant(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Property (b) for open-tracking evidence: the map records a test file
    that opened the path, but no collected node belongs to that file."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    (repo / "src" / "probos" / "alpha.py").write_text("VALUE = 40\n", encoding="utf-8")
    readers = {"docs/guide.md": ("tests/test_gone.py",)}
    result = _select(
        selector, repo, _map(selector, repo, head, data_readers=readers)
    )
    assert result.changed_paths == ("docs/guide.md", "src/probos/alpha.py")
    assert result.verdict == "fail-broad"
    assert result.reasons == ("unknown-module",)
    assert result.details == (
        "unknown-module: docs/guide.md resolved to zero tests; a changed path "
        "with no evidence is fail-broad, never neutral",
    )
    assert result.nodes == result.full_nodes


def test_an_unnamed_file_under_tests_is_data_unmapped_despite_evidence(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Rule 4: a non-.py file under tests/ that nothing opens or names is full,
    even when the map carries open-tracking evidence."""
    repo, head = _make_data_repo(tmp_path, test_names_it=False)
    (repo / "tests" / "fixtures").mkdir()
    (repo / "tests" / "fixtures" / "sample.json").write_text("{}\n", encoding="utf-8")
    _git(repo, "add", "tests/fixtures/sample.json")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)
    assert (
        "data-unmapped: tests/fixtures/sample.json: under tests/, and no test "
        "file opens or names it"
    ) in result.details


def test_a_deleted_data_file_goes_through_rule_3_not_change_deleted(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    (repo / "data" / "catalog.json").unlink()
    result = _select(selector, repo, _map(selector, repo, head))
    assert [(entry.status, entry.path) for entry in result.changed] == [
        ("D", "data/catalog.json")
    ]
    assert "change-deleted" not in result.reasons
    assert result.verdict == "selected"
    assert result.nodes == FULL_NODES


def test_a_renamed_data_file_goes_through_rule_3_on_both_sides(
    selector: ModuleType, tmp_path: Path
) -> None:
    """The test names the old path and nothing names the new one: with
    open-tracking evidence the new side is neutral, never ``change-renamed``."""
    repo, head = _make_data_repo(tmp_path, test_names_it=True)
    _git(repo, "mv", "data/catalog.json", "data/catalog-v2.json")
    _commit(repo, "rename the catalog")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert [
        (entry.status, entry.old_path, entry.path) for entry in result.changed
    ] == [("R", "data/catalog.json", "data/catalog-v2.json")]
    assert "change-renamed" not in result.reasons
    assert result.verdict == "selected"
    assert (
        "neutral: data/catalog-v2.json: open-tracking evidence shows no test "
        "opens it and no tracked .py file names it"
    ) in result.details


def test_a_python_file_renamed_to_data_still_fires_change_renamed(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    _git(repo, "mv", "src/probos/movable.py", "src/probos/movable.txt")
    _commit(repo, "rename to data")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "change-renamed" in result.reasons
    assert any(
        detail.startswith(
            "change-renamed: src/probos/movable.py -> src/probos/movable.txt"
        )
        for detail in result.details
    )


def test_a_python_file_that_cannot_be_parsed_may_name_any_path(
    selector: ModuleType, tmp_path: Path
) -> None:
    """Doubt: an unparseable tracked .py file could name the changed path, so
    while it exists no path is neutral and no test-less path is selectable."""
    repo, _ = _make_repo(tmp_path)
    (repo / "scripts" / "broken.py").write_text("def (\n", encoding="utf-8")
    head = _advance_main(repo, "docs/guide.md", "# guide\n")
    (repo / "docs" / "guide.md").write_text("# guide, revised\n", encoding="utf-8")
    result = _select(selector, repo, _map(selector, repo, head, data_readers={}))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-read-by-code",)
    assert (
        "data-read-by-code: docs/guide.md: no test file opens or names it, and "
        "non-test code may read it, first=scripts/broken.py"
    ) in result.details


@pytest.mark.parametrize(
    ("source", "path", "others", "named"),
    [
        pytest.param(
            'P = "docs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="exact-path",
        ),
        pytest.param(
            r'P = ".\\docs\\development\\seams\\a.yaml"' + "\n",
            "docs/development/seams/a.yaml",
            (),
            True,
            id="windows-separators",
        ),
        pytest.param(
            'ROOT = "docs/development"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="two-segment-directory",
        ),
        pytest.param(
            'ROOT = "docs"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="one-segment-directory",
        ),
        pytest.param(
            'P = f"docs/development/seams/{name}"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="f-string-part",
        ),
        pytest.param(
            'GLOB = "prompts/*.md"\n', "prompts/ad-1-x.md", (), True, id="glob-directory"
        ),
        pytest.param('GLOB = "*.md"\n', "prompts/ad-1-x.md", (), False, id="bare-glob"),
        pytest.param(
            'NAME = "a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            True,
            id="distinctive-basename",
        ),
        pytest.param(
            'NAME = "a.yaml"\n',
            "docs/development/seams/a.yaml",
            ("config/a.yaml",),
            False,
            id="shared-basename",
        ),
        pytest.param(
            "X = 1  # docs/development/seams/a.yaml\n",
            "docs/development/seams/a.yaml",
            (),
            False,
            id="comment",
        ),
        pytest.param(
            'MESSAGE = "see docs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="prose",
        ),
        pytest.param(
            'P = "\\ndocs/development/seams/a.yaml"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="leading-newline",
        ),
        pytest.param(
            'P = "docs/development/seams/a.yaml\\n"\n',
            "docs/development/seams/a.yaml",
            (),
            False,
            id="trailing-newline",
        ),
    ],
)
def test_the_name_index_matches_as_rule_3_defines(
    selector: ModuleType,
    source: str,
    path: str,
    others: tuple[str, ...],
    named: bool,
) -> None:
    reader = "tests/test_reader.py"
    index = selector.name_index(
        (path, reader, *others), {reader: selector.path_names(source)}
    )
    assert index.namers(path) == ((reader,) if named else ())


def test_path_names_reads_nothing_from_an_unparseable_file(
    selector: ModuleType,
) -> None:
    assert selector.path_names("def (\n") is None
    assert selector.path_names("X = 1\n") == selector.PathNames(
        frozenset(), frozenset()
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param(
            {"docs/guide.md": ["tests\\test_alpha.py"]},
            {"docs/guide.md": ("tests/test_alpha.py",)},
            id="present",
        ),
        pytest.param(None, None, id="absent"),
        pytest.param(
            {"docs/guide.md": "tests/test_alpha.py"}, None, id="value-not-a-list"
        ),
        pytest.param(["docs/guide.md"], None, id="not-a-mapping"),
    ],
)
def test_load_map_reads_open_tracking_evidence(
    selector: ModuleType, tmp_path: Path, raw: object, expected: object
) -> None:
    """Anything but a mapping of lists is absent (``None``): no path can then
    be neutral."""
    payload: dict[str, object] = {"contexts": {}}
    if raw is not None:
        payload["data_readers"] = raw
    path = tmp_path / "map.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    test_map, errors = selector.load_map(path)
    assert errors == []
    assert test_map.data_readers == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("tests/test_alpha.py", True),
        ("tests/unit/test_beta.py", True),
        ("tests/gamma_test.py", True),
        ("tests/conftest.py", False),
        ("tests/fixtures/helper.py", False),
        ("src/probos/test_widget.py", False),
    ],
)
def test_a_test_file_is_a_pytest_default_name_under_tests(
    selector: ModuleType, path: str, expected: bool
) -> None:
    assert selector.is_test_file(path) is expected


# ---------------------------------------------------------------------------
# Non-firing tests -- one per rule ID, on a discriminating benign input
```

**P-18** (the two data-file tests read the new rules)

SEARCH:
```
    repo, head = _make_repo(tmp_path)
    (repo / "config").mkdir()
    (repo / "config" / "system.yaml").write_text("value: 1\n", encoding="utf-8")
    _git(repo, "add", "config/system.yaml")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "unknown-module" in result.reasons
    assert any("cannot be related to any test" in d for d in result.details)


def test_a_changed_markdown_file_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    repo, head = _make_repo(tmp_path)
    (repo / "README.md").write_text("# docs\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert "unknown-module" in result.reasons
```
REPLACE:
```
    repo, head = _make_repo(tmp_path)
    (repo / "config").mkdir()
    (repo / "config" / "system.yaml").write_text("value: 1\n", encoding="utf-8")
    _git(repo, "add", "config/system.yaml")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    # AD-1391: config/ is in the always-full tier (S1a), and a non-.py path goes
    # through rule 3, not unknown-module (S1b). Rule 3 skips a path the
    # always-full tier already sends to the full suite.
    assert "blast-radius: config/system.yaml matches config/*" in result.details
    assert "unknown-module" not in result.reasons
    assert "data-unmapped" not in result.reasons


def test_a_changed_markdown_file_fails_broad(
    selector: ModuleType, tmp_path: Path
) -> None:
    """AD-1391 S1b: no test opens or names it, and a v1 map has no
    open-tracking evidence, so it is ``data-unmapped``, never neutral."""
    repo, head = _make_repo(tmp_path)
    (repo / "README.md").write_text("# docs\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    result = _select(selector, repo, _map(selector, repo, head))
    assert result.verdict == "fail-broad"
    assert result.reasons == ("data-unmapped",)
```

## 6. Tests (named) and the focused command

| Test | Property | Fails at the base? |
|---|---|---|
| `test_data_read_by_code_fails_broad` | Only code names the path: full, exact detail. | yes (no rule id) |
| `test_data_unmapped_fails_broad` | Nothing names it, v1 map: full, exact detail. | yes |
| `test_a_test_that_names_a_data_path_selects_its_file` | Control: test evidence selects its file's nodes. | yes (base: `unknown-module`) |
| `test_open_tracking_evidence_selects_the_test_files_that_opened_the_path` | `data_readers` is evidence. | yes (no field) |
| `test_naming_evidence_without_a_collected_node_falls_to_the_invariant` | Property (b): naming evidence whose file collects no node is `unknown-module ... resolved to zero tests`, exact and only detail, beside a second change that selects. | yes (base: `cannot be related to any test by the map`) |
| `test_opening_evidence_without_a_collected_node_falls_to_the_invariant` | Property (b) for `data_readers`, the same way. | yes (no field) |
| `test_an_unnamed_file_under_tests_is_data_unmapped_despite_evidence` | Rule 4. | yes |
| `test_a_deleted_data_file_goes_through_rule_3_not_change_deleted` | A deleted non-`.py` path is rule 3. | yes |
| `test_a_renamed_data_file_goes_through_rule_3_on_both_sides` | Both sides; the new side is neutral with evidence. | yes |
| `test_a_python_file_renamed_to_data_still_fires_change_renamed` | The `.py` side keeps the rule. | no (control) |
| `test_a_python_file_that_cannot_be_parsed_may_name_any_path` | Doubt in the index. | yes |
| `test_the_name_index_matches_as_rule_3_defines` (13 cases) | Exact, separators, two-segment prefix, one-segment refused, f-string part, glob directory, bare glob refused, distinctive and shared basename, comment, prose, leading and trailing newline refused. | yes (no function) |
| `test_path_names_reads_nothing_from_an_unparseable_file` | `None` on a syntax error. | yes |
| `test_load_map_reads_open_tracking_evidence` (4 cases) | Present, absent, malformed (twice). | yes |
| `test_a_test_file_is_a_pytest_default_name_under_tests` (6 cases) | Helpers and fixtures are code. | yes |
| `test_no_changed_path_reads_as_neutral_without_evidence` (extended) | The invariant and its one recorded exception. | yes (the extension) |
| `test_a_changed_data_file_fails_broad` (updated) | `config/` is always-full; rule 3 does not run on it. | updated in this change (P-18) |
| `test_a_changed_markdown_file_fails_broad` (updated) | `data-unmapped`, not `unknown-module`. | updated in this change (P-18) |
| `test_every_fail_broad_rule_has_a_firing_test` (existing pin) | The two new ids have firing tests. | updated in this change (P-15) |

Existing tests that must still pass unchanged, and why:
- `test_change_deleted_fails_broad` and `test_change_renamed_fails_broad`: their paths are `.py`.
- `test_a_diff_failure_forces_fail_broad`: the diff-error branch still adds both ids.
- `test_an_unparseable_or_unreadable_module_fails_every_code_rule` and the code-rule tests: `code_findings` keeps every detail text (`<path> could not be read: <exc>`, and each finding unchanged).
- `test_seam_crossing_tests_are_unioned_into_a_selection`: its manifest is untracked, so it is not in the diff.

**Focused command** (Builder after section 5, and the orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1270f_impact_selector.py tests/test_ad1270e1_config_facade.py -q -n 0 -p no:randomly
```
Expected: all pass. `tests/test_ad1270f_impact_selector.py` collects **base + 35** (158 + 35 = 193 on the round 1 base; it was base + 31 = 189 before the round 1 amendment: two `test_the_name_index_matches_as_rule_3_defines` cases and two test functions added); the Builder records both numbers.

**For S1b2.** After round 1, `path_names` drops a literal whose **raw** value holds a newline, before stripping. S1b2's planted blobs name paths only in one-line literals (`'CATALOG = "data/catalog.json"\n'`, `'SETTINGS = "data/settings.json"\n'`), so its 14 planted rows and its expected summary lines are unchanged. Its real-tip S1 figures are measured on this repaired selector, never on the round 1 candidate. Also run `d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --check`, which is read-only and must exit 0.

## 7. Mutation rows

These rows were not executed by the Architect (drafting call, no pytest). They are the Builder's targeted campaign, per Testing Standards: baseline first; single-line anchors mutated in place with `.mutbak` and restored after each row; at the end, `git diff --stat` shows only section 5.

**One campaign of record.** The Builder records each mutated file's sha256 first. If the committed files match, the orchestrator does not repeat the campaign.

| Row | Mutant | Expected |
|---|---|---|
| S1b-M0 | none | Focused command passes. |
| S1b-M1 | `classify_data_path`: `if tests:` becomes `if False:`. | Killed by `test_a_test_that_names_a_data_path_selects_its_file`, `test_open_tracking_evidence_selects_...`, the deleted and renamed data tests. |
| S1b-M2 | `classify_data_path`: `if code:` becomes `if False:`. | Killed by `test_data_read_by_code_fails_broad` and `test_a_python_file_that_cannot_be_parsed_may_name_any_path`. |
| S1b-M3 | `classify_data_path`: `if path.startswith("tests/"):` becomes `if False:`. | Killed by `test_an_unnamed_file_under_tests_is_data_unmapped_despite_evidence`. |
| S1b-M4 | `classify_data_path`: `if data_readers is None:` becomes `if False:`. | Killed by `test_data_unmapped_fails_broad`, `test_a_changed_markdown_file_fails_broad` and the invariant test's `without_evidence`. |
| S1b-M5 | `select`: `if path in neutral:` becomes `if False:`. | Killed by the invariant test's `with_evidence` and the renamed-data test. |
| S1b-M6 | `change_findings`: its first `if not (...)` line becomes `if False:`. | Killed by the deleted- and renamed-data tests. |
| S1b-M7 | `change_findings`: the condition drops ` or (entry.old_path or "").endswith(".py")`. | Killed by `test_a_python_file_renamed_to_data_still_fires_change_renamed`. |
| S1b-M8 | `NameIndex.namers`: `range(_MIN_PREFIX_SEGMENTS, len(parts))` becomes `range(1, len(parts))`. | Killed by the `one-segment-directory` case. |
| S1b-M9 | `NameIndex.namers`: `if set(self.owners.get(parts[-1], ())) <= {path}:` becomes `if True:`. | Killed by the `shared-basename` case. |
| S1b-M10 | `path_names`: `if cut >= 0 and "/" in value[:cut]:` becomes `if False:`. | Killed by the `glob-directory` case. |
| S1b-M11 | `path_names`: `.replace("\\", "/")` removed from the `value = node.value...` line. | Killed by the `windows-separators` case. |
| S1b-M12 | `select`: `if not path.endswith(".py"):` (the `unknown-module` loop) becomes `if False:`. | Killed by `test_a_test_that_names_a_data_path_selects_its_file` and `test_data_unmapped_fails_broad` (`unknown-module` joins the reasons). |
| S1b-M13 | `classify_data_path`: the `{*(...), *index.unreadable()}` line drops `, *index.unreadable()`. | Killed by `test_a_python_file_that_cannot_be_parsed_may_name_any_path`. |
| S1b-M14 | `load_map`: `data_readers=data_readers,` becomes `data_readers=None,`. | Killed by the `present` case of `test_load_map_reads_open_tracking_evidence`. |
| S1b-M15 | `data_paths`: `and matches_any(path, BLAST_RADIUS_PATTERNS) is None` becomes `and True`. | Killed by `test_a_changed_data_file_fails_broad` (`data-unmapped` appears). |
| S1b-M16 | `select`: `... node.split("::", 1)[0] in readers)` becomes `... node.split("::", 1)[0] == path)`. | Killed by `test_a_test_that_names_a_data_path_selects_its_file` and `test_open_tracking_evidence_...` (zero nodes, `unknown-module`). |
| S1b-M17 | `is_test_file`: insert `    return path.startswith("tests/")` as its first body line. | Killed by the `tests/conftest.py` and `tests/fixtures/helper.py` cases. |
| S1b-M18 | `path_names`: `"\n" in node.value` becomes `"\n" in value` (the round 1 line). | Killed by the `leading-newline` and `trailing-newline` cases. |
| S1b-M19 | `select`: `if not found:` (the per-path selection loop) becomes `if not found and path.endswith(".py"):`. | Killed by both `..._without_a_collected_node_falls_to_the_invariant` tests (verdict `selected`). |
| S1b-M20 | `select`: `if unrelated:` becomes `if unrelated and not selected:`. | Killed by both `..._without_a_collected_node_falls_to_the_invariant` tests (`alpha.py` selects, so a whole-set guard reads `selected`). |

**Round 1 amendment: what to run.** If a campaign of record exists from the round 1 candidate, run only S1b-M0 (baseline on the repaired files), S1b-M18 to S1b-M20 (new), and rerun S1b-M8 to S1b-M11 (their killing test, `test_the_name_index_matches_as_rule_3_defines`, gained two cases; M11's mutated line is the unchanged `value = node.value...` line) and S1b-M14 (its killing test's docstring changed). S1b-M1 to S1b-M7, S1b-M12, S1b-M13 and S1b-M15 to S1b-M17 keep their round 1 results when their mutated lines and killing tests are byte-identical in the repaired files; record the sha256 of both repaired files beside the new rows.

## 8. Gate and completion

- **Gate.** S1a, S1b1 and S1b2 are one batch under one canonical gate, after all three reviews converge and the base is merged in:
  - command: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s1 --receipt logs/gates/ad-1391-s1.receipt.json`;
  - workers: the default 12.

  Accept it only with exit 0, `failed_nodeids == []` and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- S1c is its own later batch (section 2, *Slicing*), and only after the probe's `DECISION-GATE`.
- **#1968** stays open. The orchestrator ticks S1b1 on its checklist when the batch merges.

## 9. Tracking

Two pairs, applied after section 5 and in this order. Each SEARCH occurs exactly once at the base; both anchor on S1a's own entries.

**P-19** (`PROGRESS.md`, after the S1a bullet)

SEARCH:
```
- **S1a, the selector's diff base and fall-back tiers (shadow-only).** `scripts/select_tests.py` measures a change from `git merge-base HEAD origin/main`, not from the map's base, so merges since the capture no longer pile into every change set. An always-full path merged since the capture fires `map-stale`, a map newer than the merge base fires `map-not-ancestor`, and a missing merge base fires `merge-base-unknown`. `BLAST_RADIUS_PATTERNS` adds the lock files, the gate and CI tooling, all of `config/` and 19 security and authentication paths; its five hub patterns stay until S1c. New AST rules `process-code` and `storage-code` cover non-test modules. Every changed path must resolve to a test or fail broad. No gate, receipt or standing order changes. Contract `prompts/ad-1391-s1-selector-v2-rules.md`.
```
REPLACE:
```
- **S1a, the selector's diff base and fall-back tiers (shadow-only).** `scripts/select_tests.py` measures a change from `git merge-base HEAD origin/main`, not from the map's base, so merges since the capture no longer pile into every change set. An always-full path merged since the capture fires `map-stale`, a map newer than the merge base fires `map-not-ancestor`, and a missing merge base fires `merge-base-unknown`. `BLAST_RADIUS_PATTERNS` adds the lock files, the gate and CI tooling, all of `config/` and 19 security and authentication paths; its five hub patterns stay until S1c. New AST rules `process-code` and `storage-code` cover non-test modules. Every changed path must resolve to a test or fail broad. No gate, receipt or standing order changes. Contract `prompts/ad-1391-s1-selector-v2-rules.md`.
- **S1b1, rules 3 and 4 for non-`.py` paths (shadow-only).** A changed non-`.py` path selects the test files that open it (the map's new optional `data_readers`, which S2 fills) or name it in a string literal: the exact path, a directory prefix of two or more segments, a glob's directory, or a distinctive basename. A path that only non-test code names fails broad (`data-read-by-code`). A path nothing names fails broad (`data-unmapped`), unless the map's open-tracking evidence shows nothing opens it: then it is neutral and recorded in the selection's details. A deleted or renamed non-`.py` path goes through the same rule instead of `change-deleted`/`change-renamed`. The selection probe and its 70% decision gate follow in S1b2. Contract `prompts/ad-1391-s1b-data-paths-and-probe.md`.
```

**P-20** (`DECISIONS.md`, after the S1a invariant bullet)

SEARCH:
```
- *S1a: no path is neutral without evidence.* A changed path that resolves to no test fails broad, even when the rest of the change selects something. S1b adds the one recorded exception: a non-`.py` path that open-tracking evidence shows nothing reads.
```
REPLACE:
```
- *S1a: no path is neutral without evidence.* A changed path that resolves to no test fails broad, even when the rest of the change selects something. S1b adds the one recorded exception: a non-`.py` path that open-tracking evidence shows nothing reads.
- *S1b1: a test that names a data path outweighs code that names it.* That is the design's rule 3. Requiring "no code names it" would send every tracker change to the full suite until S2: `PROGRESS.md` is named by `src/probos/cognitive/codebase_index.py` and `scripts/gen_ad_ledger.py`. Tests that reach a path only through such code are missed until S2's open tracking records them; the nightly is the backstop.
- *S1b1: directory literals count from two segments, and a glob needs a directory.* `"docs"`, `"tests"` or `"*"` alone appear in hundreds of files. As evidence they would let any of them stand in for the real reader and suppress `data-read-by-code`. Fewer matches only make a path full, or neutral only with open-tracking evidence.
- *S1b1: an unparseable `.py` file may name anything.* While one is tracked, no data path is neutral and a path no test names is `data-read-by-code`.
- *S1b2: the probe is pinned.* Tip `53fb5cfd` (S1a's base) and a window from 2026-11-10 00:00 UTC: 79 merges. Its AD-1270f column must equal the orchestrator's `fallback_rate.py` figure for the same tip and window, or it exits 2. The conservative figure counts every map-dependent unknown as full, the optimistic none; PROCEED at or below 70% conservative, STOP above 70% optimistic.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, which must exit 0;
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Expected to move: the `PROGRESS.md:<line>` references that P-19's added line shifts, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

Scope: the S1b1 diff of `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py`, and the tracker hunks. Properties:
- **(a) No path is neutral without open-tracking evidence.** A `neutral` disposition requires all of these: `data_readers` is not `None`; the index was built; no tracked `.py` is unreadable; the path is not under `tests/`; and nothing names it. Every other path either selects its evidence or fails broad.
- **(b) Evidence must select something.** A data path whose evidence files have no collected node falls to the S1a invariant (`unknown-module ... resolved to zero tests`), never to a silent `selected`. Pinned for naming and for `data_readers` evidence, each beside a second change that selects, with the exact detail (round 1).
- **(c) `.py` keeps its structural rules.** `change-deleted`/`change-renamed` still fire when either side is `.py`, and the diff-error branch still adds both.
- **(d) Naming is AST only and never widened.** Whole literals only (no substring or token match), two-segment directories, globs with a directory, distinctive basenames. No regex over source text. A literal whose raw value holds a newline names nothing, whatever stripping would leave (round 1).
- **(d2) No overclaim.** Neither code comments nor test docstrings say an absent or malformed `data_readers` "only ever selects more"; the guarantee stated is that it makes no path neutral (round 1).
- **(e) The refactor is behaviour-preserving for `.py`.** `code_findings` returns the same rule ids and detail texts as the inlined loop it replaces; `parse_name_status` returns what `changed_entries` returned.
- **(f) The map stays v1.** `MAP_VERSION` and `capture_map` are unchanged; `load_map` reads a malformed `data_readers` as `None`.
- **(g) The consumers accept it:**
  - `BLAST_RADIUS_PATTERNS` is untouched (`check_config_facade.py:1146` reads it by AST);
  - `run_shadow`'s ledger row keys are unchanged, and `--check` passes;
  - the shared functions are pure except `build_name_index`, so S1b2 can call them on blob contents.
- **(h) Scope.** No change outside the two files and the four tracker files.

The consumers that must accept the change:
- `select_tests.py --select`, `--shadow`, `--check` and the tracked ledger;
- `scripts/check_config_facade.py` and `tests/test_ad1270e1_config_facade.py`;
- S1b2's probe, which calls `parse_name_status`, `change_findings`, `code_findings`, `name_index`, `path_names`, `classify_data_path`, `data_paths`, `matches_any` and the pattern tuples by name;
- Linux CI (`.github/workflows/ci.yml`), which runs the synthetic-repository tests with git.

## 11. What this does NOT change

- `scripts/run_test_gate.py`, the receipt and its readers, `capture_map`, `MAP_VERSION`, `SELECTOR_VERSION` (S1a's `ad-1391.1` already marks this series), the shadow ledger's rows, schema and enrollment header.
- `BLAST_RADIUS_PATTERNS`, including the five hub patterns (S1c).
- The module docstring's promotion condition (`:16-29`). The selector stays advisory, and the AD-1270f promotion stays the Captain's decision.
- S1c's rules (body-only, module-level, one hop, wide reach, smoke set, drift), S2's audit hook (it fills `data_readers`), the serial pass (S3a), `--select` in the gate (S3b), the nightly (S4) and the standing orders (S5).
- The probe (S1b2).
- Anything under `src/probos`, `config/` or `pyproject.toml`. No vessel restart.

## 12. Acceptance criteria

1. On the S1a commit, P-1 to P-18 apply in order, each SEARCH matching once; then P-19 and P-20; then the ledger regeneration with `--check` exit 0, and `tests/test_ad1184_ad_ledger.py` passes. The pair moved only as section 9 says.
2. The focused command passes; `tests/test_ad1270f_impact_selector.py` collects base + 35 (193 on the round 1 base); `select_tests.py --check` exits 0.
3. Step 2's live measurement is reported, with zero unreadable files.
4. S1b-M1 to S1b-M20 are killed as section 7 says (after round 1, the subset section 7 names is run).
5. `FAIL_BROAD_RULES` has 18 ids, each with a firing test in `FIRING_TESTS`.
6. No file outside `scripts/select_tests.py`, `tests/test_ad1270f_impact_selector.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` changes. No `.mutbak` file is left in the worktree.
7. The Diff Reviewer's properties (a) to (h) hold.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `4933dbc0`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:scripts/select_tests.py HEAD:tests/test_ad1270f_impact_selector.py HEAD:PROGRESS.md HEAD:DECISIONS.md` | `4933dbc0...`, `27abc565...`, `db52e741...`, `21a46c32...`, `78b8a40b...`, `021713df...` |
| line endings | `git ls-files --eol` on the four | `i/lf w/crlf` for all four |
| non-`.py` paths fire `unknown-module` | read `select_tests.py:1050-1061` | `if path in measured: continue` / `if path.startswith("tests/") and path.endswith(".py"): continue` / `reasons.add("unknown-module")` |
| every deletion or rename fires | read `:1021-1029` | `if entry.status == "D": reasons.add("change-deleted")` |
| only `.py` contributes nodes | read `:1146-1155` | `if path.endswith(".py"): found.update(...)` |
| the S1a invariant | read `:1157-1179` | `if unrelated:` ... `resolved to zero tests` |
| the S1a code-rule loop | read `:1063-1093` | `code_rules = not entry.path.startswith("tests/")`, the `unread` tuple, three detector loops |
| `changed_entries` parsing | read `:486-517` | the `-z` field loop; `return tuple(sorted(...)), ()` |
| detectors and alias helpers | read `:543-660` | `import_aliases`, `render_callee`, `canonical_callee`, `dynamic_import_sites`, `process_code_sites`, `storage_code_sites` |
| `TestMap`, `load_map` | read `:711-770` | eight fields, keyword construction at `:753` |
| `tracked_files` | read `:403-415` | `git ls-files -z --`; `None` on failure |
| measured roots are `src/probos` only | read `:1291`, `:1325-1329` | `source = src/probos,tests`; filtered by `_MEASURED_SOURCE_PREFIX` |
| `_load_gate_timing` | read `:141-163` | `spec_from_file_location(name, path)` |
| imports present | read `:114-129` | `ast`, `fnmatch`, `dataclass`, `Path`, `Iterable`, `Sequence` |
| hub patterns at the tuple's end | read `:280-287` | the five entries after `# Hub modules.` |
| `SELECTOR_SELF_PATTERNS` readers | grep `SELECTOR_SELF_PATTERNS` in the repo | `select_tests.py:291` (definition), `:947`, `:1037`; one historical prompt; no test, no other script |
| facade reads only `BLAST_RADIUS_PATTERNS` | grep `_module_assignment\(` in `scripts/check_config_facade.py` | `:1129` (`_DEFAULT_CONFIG_MODULE`), `:1146` (`BLAST_RADIUS_PATTERNS`) |
| test helpers | read `tests/test_ad1270f_impact_selector.py:76-179`, `:334-342` | `_git`, `_commit`, `FULL_NODES`, `_make_repo` (sets `origin/main`), `_map(**overrides)` builds `TestMap(**payload)`, `_select`, `_advance_main` |
| the two tests P-18 updates | read `:658-687` | `assert "unknown-module" in result.reasons` (twice) |
| pytest file names | grep `python_files\|testpaths` in `pyproject.toml` | `:182 testpaths = ["tests"]` only, so defaults apply |
| `PROGRESS.md` namers (corrected in round 1) | grep `["'](\./)?PROGRESS\.md/?["']` in `*.py` (the whole-literal forms; a root file has no directory prefix or glob directory, and it is the only tracked `PROGRESS.md`, so its basename is distinctive) | code: `scripts/gen_ad_ledger.py:269`, `src/probos/cognitive/codebase_index.py:65`; tests: `tests/test_ad1270f_codebase_index_memo.py:246`, `tests/test_codebase_index.py:137`. The round 1 reviewer's live index enumerated the same two code files. |
| tracked `.py` count | `git ls-files "*.py" \| wc -l`; `git ls-files "tests/*.py" \| wc -l` | 3108; 1974 |
| the AD-1270f base patterns | `git show 53fb5cfd:scripts/select_tests.py`, lines 217-242 | 15 `BLAST_RADIUS_PATTERNS`, 4 `SELECTOR_SELF_PATTERNS` (S1b2 copies them) |
| the pinned window | `git log --first-parent "--since=2026-11-10 00:00:00 +0000" --format=%s 53fb5cfd... \| grep -c "^Merge pull request #"` | 79 |
| the design's 77 | the same at `a787a618af8bdcee5596d8fb3768e4aaf360491e` | 77 |
| `fallback_rate.py`'s rules | read `logs/architect/inputs/fallback_rate.py:36-71` | measured = `ls-tree` of the **tip** under `src/probos`; new-side path only; `git log --since` |
| tracker anchors | grep in `PROGRESS.md`, `DECISIONS.md` | `PROGRESS.md:4` (S1a bullet; `ad-1391-s1-selector-v2-rules.md` occurs once); `DECISIONS.md:26` (`S1a: no path is neutral`) |

**Round 1 amendment, verified on the staged S1b1 candidate (2026-11-30, base `192f193d`)**:

| Claim | Command | Hit |
|---|---|---|
| P-7's newline test is on the stripped value | grep `"\\n" in value` in `scripts/select_tests.py` | `:807` `if not value or "\n" in value or len(value) > _LITERAL_MAX_LENGTH:` (the one line P-7 now changes) |
| the false comment is P-9's | grep `only ever selects more` in `scripts/select_tests.py` | `:1079` only; P-9's comment keeps three lines, so no later line moves |
| the false docstring is P-17's | grep `only ever selects more` in `tests/test_ad1270f_impact_selector.py` | `:956` (`test_load_map_reads_open_tracking_evidence`) |
| the invariant's exact detail | read `scripts/select_tests.py:1501-1519` | `if not found:` / `unrelated.append(path)` / `if unrelated:` / `f"unknown-module: {path} resolved to zero tests; a changed "` `"path with no evidence is fail-broad, never neutral"` |
| evidence adds no detail of its own | read `:1424-1433` | the evidence branch only sets `data_evidence[path]`, so a zero-node run's `details` is the invariant line alone |
| `changed_paths` is a property, `_advance_main` sets `origin/main` | read `:1200-1202`; test file `:337-345` | `def changed_paths(self)`; `update-ref refs/remotes/origin/main` |
| zero-node assertions before round 1 concern `.py` only | grep `resolved to zero tests` in the test file | `:647` (`src/probos/movable.py`), `:1097` (a `.py` case) |

**Each SEARCH occurs exactly once at the base** (unchanged by round 1: the amendment edits REPLACE blocks only; grep with line numbers; CRLF hides `$`, so anchors were checked by unique first lines and read context):
- P-1: `#: AD-1391 S1a (#1968) adds four` occurs only at `:197`; the block is `:200-202`.
- P-2: `    "process-code",` as a tuple line occurs only at `:215`.
- P-3: `SELECTOR_SELF_PATTERNS: tuple` occurs only at `:291`.
- P-4: `_MEASURED_SOURCE_PREFIX = "src/probos/"` occurs only at `:332`.
- P-5: `have recorded as a clean` occurs only at `:89`.
- P-6: `fields = [item for item` occurs only at `:497`.
- P-7: `f"{STORAGE_PROTOCOL}"` occurs only at `:658`; `# Seam manifest input` only at `:664`.
- P-8: `uncontexted_tests: tuple[str, ...]` occurs only at `:722`.
- P-9: `measured = payload.get` occurs only at `:750`.
- P-10: `uncontexted_tests=tuple(sorted` occurs only at `:765`.
- P-11: `if entry.status == "D":` occurs only at `:1022`.
- P-12: `if path in measured:` occurs only at `:1051`; `for path in paths:` precedes it at `:1050`.
- P-13: `# The code rules read non-test modules only` occurs only at `:1066`.
- P-14: `for path in paths:` occurs at `:1032`, `:1050` and `:1147`; only `:1147` is followed by `found: set[str] = set()` (`:1148`; the other `found: set[str]` is `:679`, four-space indent, in `seam_crossing_tests`).
- P-15: `"storage-code": "test_storage_code_fails_broad"` occurs only at `:67`.
- P-16: the docstring lines follow `AD-1391's review property` (`:573`), once.
- P-17: `src/probos/alpha.py resolved` occurs only at `:594`; `Non-firing tests -- one per rule ID` only at `:599`.
- P-18: `def test_a_changed_data_file_fails_broad` at `:658`; the block spans `:668-687`.
- P-19: `PROGRESS.md:4`, once.
- P-20: `DECISIONS.md:26`, once.

## 14. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| nothing constructs `TestMap` positionally (a defaulted last field is safe) | grep `TestMap\(` in `*.py` | `select_tests.py:753` (keywords), `tests/test_ad1270f_impact_selector.py:167` (`**payload`) | yes |
| no reader of `change-deleted` outside the selector and its test | grep `change-deleted` in `*.py` | `select_tests.py:210`, `:1018`, `:1023-1024`; test `:56`, `:260`, `:640`, `:2064` | yes |
| no new rule id or function name exists yet | grep `data-unmapped\|data-read-by-code\|data_readers\|classify_data_path\|name_index` in `*.py` | none in `scripts/` or `tests/` | yes |
| no test reads the docstring text P-5 extends | grep `before that widening\|__doc__` in `tests/` | none | yes |
| no test asserts `SELECTOR_SELF_PATTERNS` entries are tracked | grep `SELECTOR_SELF_PATTERNS` in `tests/` | none | yes; the two forward entries break nothing |
| no test-selection row in the reference-projects list | grep `test.selection\|testmon\|ekstazi` (case-insensitive) in `docs/research/reference-projects.md` | 0 | yes |
| no `TestMap` field named for open tracking already | read `:711-723` | eight fields, none for files opened | yes |
| no other `.py` names `PROGRESS.md` as a whole literal (round 1) | grep `PROGRESS\.md` in `*.py` (count), then each hit | 6 files: the four whole-literal namers (section 13) plus `src/probos/cognitive/architect.py` (`"docs:PROGRESS.md"`, a key, not a path) and `tests/test_ad1184_ad_ledger.py` (`:7` a multi-line docstring, `:226` `"PROGRESS.md:1 AD-9999 deferred"`); `gen_ad_ledger.py`'s other four hits are docstring or message text | yes |

**Not verified:** that every tracked `.py` parses under the venv's Python (no script was run). Step 2's measurement is the check, and a nonzero count is a hard stop.

## 15. Prior Art and Blind Spots

Date used: 2026-11-30. The AD-1391 design consult did the broad review (pytest-cov contexts, Ekstazi, arXiv 2509.10279). `docs/research/reference-projects.md` has no test-selection row (section 14), so no row is overdue for this problem and none needs updating. Two targeted searches for rule 3:

- **pytest-testmon** tracks executed Python, environment and Python version. Its own pages list data files ("txt, xml, other project assets") as a change category it does not handle, and its early releases asked the developer to declare a test's data files ([0.9.9](https://pypi.org/project/pytest-testmon/0.9.9), [0.5](https://pypi.org/project/pytest-testmon/0.5/)). **Adopted as a warning:** coverage-only selection misses data files, which is why rule 3 exists and why a path with no evidence fails broad, never neutral.
- **Ekstazi and class-level selection.** Class-level dependency tracking misses changes to non-source files such as configuration; Zhu et al. report safety violations in Ekstazi and STARTS for that reason. The GIBstazi hybrid falls back to a coarser, module-level selection when a change touches a file the class-level tool does not track ([Gligoric thesis](https://users.ece.utexas.edu/~gligoric/papers/Gligoric15PhD.pdf), [Legunsen et al.](https://mir.cs.illinois.edu/~marinov/publications/LegunsenETAL16StaticRTS.pdf)). **Adopted:** `data-unmapped` and `data-read-by-code` are that fall-back. S2's open tracking is the dynamic file-dependency record those tools lack for non-class files.

**Blind spots (named, not fixed here):**
1. **Reach through code.** A test that reads a data path only through code that names it is missed whenever another test names the path (the design's rule 3). S2's open tracking closes it; the nightly is the backstop.
2. **Paths built from pieces.** `Path("docs") / "guide.md"` contributes `docs` (refused, one segment) and `guide.md` (a distinctive basename names it; a shared one does not). A path assembled entirely from shared pieces is unnamed, so it is full under v1 maps and neutral only with open tracking, which records the real reader.
3. **Index cost.** Each selector run with a data path parses the about 3,100 tracked `.py` files. Step 2 measures it. A blob-sha cache, as S1b2's probe uses, is S3b's question if the time matters inside the gate.
4. **An unparseable tracked `.py`** disables neutral for every data path and turns every test-less path into `data-read-by-code`. That is conservative. It is visible through `NameIndex.unreadable()` and S1b2's `unparsed .py files at tip` line.
5. **`scripts/*.py` outside the gate tooling** is still `unknown-module` (the map measures `src/probos` only). The S1b2 reason table shows how often. A rule 3 analogue for loaded-by-path scripts is considered, deferred to after the probe.
6. **Open-tracking evidence covers only paths that existed at the capture.** A data path created or renamed on main since the capture has no record, so with `data_readers` present and no name it would read neutral, even if a test now opens it through code. No live map has `data_readers` until S2, so nothing is neutral today. **S2's contract must close this:** neutral requires that the path existed in the map's base tree, and the audit hook records every tracked path a test opens, so that a missing key means "not opened".
7. **Paths named only inside multi-line strings** (round 1). A literal whose raw value holds a newline names nothing, so a test that lists a path only in a multi-line string is not evidence. Such a path is full (`data-read-by-code` or `data-unmapped`) under v1 maps, and neutral only with open tracking, which records the real reader. Counting it would let prose stand in for the reader, which is the round 1 finding.

## 16. Review history (append-only)

- **Draft (2026-11-30).** Drafted by `claude-architect` (headless) at the temporary base `4933dbc0` (S1a applied). S1b split into S1b1 (this build) and S1b2 (the probe, designed in section 2). The S1 batch gate is now S1a + S1b1 + S1b2; S1c is its own batch after the probe's decision. Not run: pytest, any script, the mutation rows, the live index measurement (step 2).
  - **Needed from the orchestrator before S1b2 is drafted:** run `d:/ProbOS/.venv/Scripts/python.exe logs/architect/inputs/fallback_rate.py --tip 53fb5cfd68514e87c90a8b603abb086890e17078 --since "2026-11-10 00:00:00 +0000" --repo D:/ProbOS --list`, with `D:/ProbOS`'s working-tree `scripts/select_tests.py` at the AD-1270f blob `63580e668094d1ca298e2455a2b1e08373ea4274` (check with `git -C D:/ProbOS hash-object scripts/select_tests.py`). Report the merge count, which must be 79, and `F`, the "current path rules" full count. S1b2's command then carries `--expect-ad1270f F/79`.
  - **Done (2026-11-30, orchestrator):** the run at that tip and window read 79 merges and F = 79 (79 of 79 full under AD-1270f's path rules; reasons `unknown-module` 79, `blast-radius` 30, `change-deleted` 1; the selector blob was `63580e66...`). S1b2's command carries `--expect-ad1270f 79/79`.
- **Rebased (2026-11-30, orchestrator).** S1a's first review (round 1) found two defects in S1a and the S1a prompt was amended in place (commit `434eb454`): `storage_code_sites` canonicalises class bases through the import aliases, and three test pins were added (S1a collects base + 36). The oracle applied this prompt's pairs P-1 to P-20 to the amended S1a result (temporary commit `a8b2fe05870ae331d4f86311a2d31e10e044132c`, tree `bf9a3d70030c5edfbce443c463f5f44e48c942f7`, never on a branch): every SEARCH still occurs exactly once, and the final blobs are `scripts/select_tests.py` `8172c4cd044e5a56eee12cbb1a13893ee28c3ee0`, `tests/test_ad1270f_impact_selector.py` `6dd48ea441d093504d416cbfed24ffb1ea56ac94`, `PROGRESS.md` `8d7d982c3d8030211fd49e496ca31f7ea694631b` and `DECISIONS.md` `882da2ac46275fe8f5d88ad52bdca7dbd8f5d3a1`. The Base blobs and the line citations in this prompt's header and sections 2, 13 and 14 refer to the earlier base. The amended S1a's blobs are `scripts/select_tests.py` `a254460d6f0d33cdfaa9cac15cd466f93da544b3` (2,170 lines) and `tests/test_ad1270f_impact_selector.py` `a84a20c1391f72c67e89b2233799668107f9d068` (2,281 lines): `storage_code_sites` grew by 6 lines, so citations after `:653` move by +6, and the test file's citations after the first inserted test move by the lines the S1a amendment added. The counts are unchanged (S1b1 collects its base + 31).
- **Review round 1 (2026-11-30, Diff Reviewer gpt-6.1-sol): BLOCKED, 2 P2 + 2 P3, all new in S1b1, none a regression.** Candidate staged on base `192f193d` (main + amended S1a + this prompt), 189 collected = 158 + 31. Held: `main()` serialisation (`--select`, `--shadow --dry-run`), evidence union, neutral/absent tracking, undecodable tracked Python; live index 14.255 s, 3,108 reads, one git call, 0 unreadable; 30 of 31 new cases and all three modified tests fail against S1a (the Python-rename control passes); 11 differential `.py` probes identical to S1a; S1b2's 14 call sites accepted; facade AST extraction unchanged (42 patterns); `MAP_VERSION`, `capture_map`, `BLAST_RADIUS_PATTERNS`, `run_shadow` unchanged; ledger checks pass. Findings: (1) P2, `path_names` tested the newline after `.strip()`, so `"\ndata/catalog.json\n"` counted as naming and left a real reader out of a `selected` run; (2) P2, no test pinned property (b) for data evidence; (3) P3, "only ever selects more" is false (naming + valid opening evidence 4 of 5 nodes, absent or malformed 3 of 5); (4) P3, the `PROGRESS.md` namer count used the wrong definition.
  - **Amendment (2026-11-30, `claude-architect`, drafting call; REPLACE blocks and prose only, no SEARCH changed):** P-7's line becomes `if not value or "\n" in node.value or len(value) > _LITERAL_MAX_LENGTH:` (everything else in `path_names` byte-identical). P-9's comment drops the false clause and keeps three lines. P-17 adds the `leading-newline` and `trailing-newline` cases, `test_naming_evidence_without_a_collected_node_falls_to_the_invariant` and `test_opening_evidence_without_a_collected_node_falls_to_the_invariant` (exact sole detail, each beside an `alpha.py` change that selects), and corrects the `test_load_map_reads_open_tracking_evidence` docstring. P-20's rule-3 bullet names the two code namers. Sections 2, 6, 7 (S1b-M18 to S1b-M20 and the rerun set), 10, 12, 13, 14 and 15 follow. Collected: base + 35 (193). P-19, the P-20 bullets other than the rule-3 one, and every S1b2 anchor are unchanged. Not run: pytest, any script, the mutation rows.
