# AD-1391 S1b2 (#1968): the selection probe replays past merges through the selector's rules and reads the 70% decision gate

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`.
**Contract this continues:** S1b, `prompts/ad-1391-s1b-data-paths-and-probe.md`, section 2 (*S1b2: the probe*), which decided this slice. This prompt builds that design; section 2 lists every place the code made it change.
**Base:** a temporary commit `8deda6d9b44358702442d69d4a73a06c65b1da3a` (tree `d68daf91147d51f0b2afb5caefcb06326c856043`), never on a branch: merge `83d6261d` (#1986) with S1a and S1b1 applied by the orchestrator's oracle. On the real branch `feat/ad-1391-s1-selector-v2-rules-20261130`, S1b2 goes on top of the reviewed S1b1 commit. If S1a or S1b1 change in review, the orchestrator reruns this prompt's oracle; S1b2 creates two files and adds one bullet to each of two tracker entries, so only P-3 and P-4 can move. Blobs at the base:
- `scripts/select_tests.py` `1ec6ab15ca2b65828537ab83a0784ed75bca51c6` (read, not edited)
- `tests/test_ad1270f_impact_selector.py` `e4baf4ee819fffff147fd4a866468733949132ee` (not edited)
- `PROGRESS.md` `8d7d982c3d8030211fd49e496ca31f7ea694631b` (P-3)
- `DECISIONS.md` `882da2ac46275fe8f5d88ad52bdca7dbd8f5d3a1` (P-4)

**Number:** AD-1391 is #1968's own number. Nothing new is allocated.
**Dependencies:** S1b1 (the shared pure functions in `scripts/select_tests.py`, and the two `SELECTOR_SELF_PATTERNS` entries for this slice's files).
**Estimated tests:** one new file, `tests/test_ad1391_selection_probe.py`: 13 test functions, **21 collected cases** (amended after review round 1, section 16; was 11 and 19). No existing test changes.
**Scope:** `scripts/selection_probe.py` (new), its test file (new), one bullet in each of the AD-1391 entries of `PROGRESS.md` and `DECISIONS.md`, and the regenerated AD ledger pair. The selector stays **shadow-only**: no gate, receipt, map, `--select` consumer, nightly or standing-order change. Nothing under `src/probos` changes, so the vessel needs no restart.
**Line endings:** the two tracker working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf`); the blocks below are LF, so match after normalising. Create the two new files with LF. All text is ASCII.

---

## 1. Problem

S1a and S1b1 changed what the selector sends to the full suite, but nothing yet measures how often it would select on real changes. The orchestrator's `fallback_rate.py` measured AD-1270f's path rules at tip `53fb5cfd` since 2026-11-10: **79 of 79 merges full** (`logs/architect/inputs/fallback-rate-53fb5cfd.txt:1-4`, reasons `unknown-module` 79, `blast-radius` 30, `change-deleted` 1). AD-1391's S1c (the module-level rule, the importer hop, wide reach and drift) is only worth building if S1's rules leave enough merges selectable. S1a section 2 and S1b section 2 decided the measurement: a read-only probe that replays the same 79 merges through the selector's own rule functions and reads a 70% decision gate. This slice builds it.

## 2. Solution

The design is S1b's section 2, *S1b2: the probe*: files, git calls, CLI, three columns, the map-dependent table, premises, output, pinned tip and window, planted merges and test list. What follows is what the code changed, then the decisions the drafting call took.

### What the code changed in the S1b design (deviations)

1. **Planted rows 2 to 4 carry `unknown-module` in the conservative column.** The S1b table gave `process-code`, `storage-code` and `dynamic-import` alone. But the same section's map-dependent table counts "an added `.py` under `src/probos/`" as `unknown-module` in the conservative column, and rows 2 to 4 add their module. The rows now read `process-code,unknown-module` and so on; the optimistic column still shows the code rule alone. Totals are unchanged.
2. **Planted row 11 carries `unknown-module` in all three columns.** `scripts/select_tests.py` is a `.py` outside `src/probos/` and `tests/`. `fallback_rate.py` fires `unknown-module` for it (`fallback_rate.py:65-67`), and so does the selector (`select_tests.py:1380-1395`, every `.py` not measured and not under `tests/`). Totals are unchanged.
3. **Planted row 10 also edits `tests/fixtures/helper.py`.** S1b's map-dependent table has five situations and the planted table covered four; "a changed `.py` under `tests/` that is not a test file" had no row. Folding it into row 10 (already full in every column) adds no merge and keeps the totals: the conservative column reads `data-unmapped,unknown-module`, the optimistic `data-unmapped`, and `files=2`.
4. **Premise 5 reads the optimistic figure, not the conservative one.** See *Premises on real data* below.
5. **Premises 1 and 6 stop the run and print alone.** A tip that is not a commit, or a git object or listing the run cannot read, leaves no row to trust, so the run prints only `PREMISE FAILED: <reason>` and exits 2. Premises 2 to 5 print after the summary, in order, as designed.
6. **Three more tests:** premises 4 and 5 failing together (in order), a parametrized `percent()` rounding test, and premise 1's second case (a tree sha as `--tip`). They cover branches the S1b list left without a killing test (section 7, S1b2-M14, -M15, -M10, -M22).
7. **`git log` adds `--no-show-signature`**, so a user's `log.showSignature` cannot put signature text into the listing.
8. **A non-`.py` path matching only a hub pattern** (only `src/probos/startup/*` can) is `hub` in the conservative column and selectable in the optimistic one, like a hub `.py`. No such path is tracked (section 14), so the probe does not run rule 3 on it in the optimistic column.

### Premises on real data (the two questions for the Architect)

**Premise 4 holds on the pinned window.** `scripts/ad_ceiling.py:108` holds the literal `"prompts/ad-*.md filenames"`, whose glob directory is `prompts` (`select_tests.py:804-809`), and `ad_ceiling.py:68` does read `prompts/` (`d = _REPO_ROOT / "prompts"`). The line dates from 2026-08-29 (`git blame`), before the window. No test file names a prompt path (section 14). So every merge that adds or edits a prompt is `data-read-by-code` in the conservative column. `53b90d91` (`A prompts/ad-1302-s1-context-claim-currency.md`, its only change) is one of them.

**Premise 5, as designed, could fail on bad news, so it moves to the optimistic column.** A window in which no merge is selectable under the conservative figure is a legitimate reading (STOP or INDETERMINATE), and the probe must print it, not exit 2. It is plausible here. Most merges carry a prompt (above). And a single tracked `.py` that fails to parse turns every unnamed data path into `data-read-by-code` (`select_tests.py:934-943`), which the probe reports as `unparsed .py files at tip` but cannot otherwise avoid. The optimistic column fails a merge only on map-independent rules. A docs-only merge is selectable there whatever names its paths: `664520fe` (`A docs/research/platos-key-representation-transfer-absorption.md`, its only change) and `53b90d91` are in the window. So "no merge selectable under the optimistic figure" on this window can only mean the probe is broken, which is what a premise is for. I could not show from `fallback-rate-53fb5cfd.txt` that the conservative premise *would* fail (`664520fe`'s path is named by no literal, section 14, so it is likely selectable). The change is made because the designed premise conflated a broken probe with bad data.

**Expected reading at the pinned tip (a forecast, not a premise).** The conservative figure will be high: prompts are `data-read-by-code`, and every changed `scripts/*.py` outside the gate tooling is `unknown-module` in both S1 columns. PROCEED is therefore unlikely, and the optimistic figure decides between STOP and INDETERMINATE. Neither reading is a build failure (section 3).

### The probe, as built

- **Files.** `scripts/selection_probe.py` (P-1) and `tests/test_ad1391_selection_probe.py` (P-2). Both are already in `SELECTOR_SELF_PATTERNS` (`select_tests.py:307-310`).
- **Imports.** The probe imports only the standard library. It loads `select_tests.py` from its own directory by path, under the module name `select_tests`, with the same cache check as `_load_gate_timing` (`select_tests.py:147-169`). The module is exposed as `selection_probe.selector`. `select_tests.py` imports `yaml` (`:137`), so the probe runs with the venv's interpreter.
- **Git objects only.** The probe makes five kinds of git call and never reads the working tree:
  - `rev-parse --verify --quiet <tip>^{commit}`;
  - `log --no-show-signature --first-parent --format=%H%x09%P%x09%ct%x09%s <tip>`;
  - `diff --name-status -M -z <parent> <merge>`;
  - `ls-tree -r -z --full-tree <rev>`;
  - `cat-file --batch`, once per merge, fed only the blob shas it still needs.
- **The shared functions, called by name** (signatures as at the base): `parse_name_status(output)`, `changed_paths(entries)`, `change_findings(entry)`, `code_findings(path, source, error)`, `is_test_file(path)`, `path_names(source)`, `name_index(tracked, files)` and `NameIndex.unreadable()`, `classify_data_path(path, index, data_readers)` with `data_readers={}`, `data_paths(paths)`, `matches_any(path, patterns)`, `BLAST_RADIUS_PATTERNS`, `SELECTOR_SELF_PATTERNS` and `SELECTOR_VERSION`.
- **Contents are read as the selector reads files.** Blobs are decoded as UTF-8 with universal newlines (`Path.read_text`, which `build_name_index` uses at `:883` and `select` at `:1402`). A blob that cannot be decoded names anything (`None` in the index) and fires every code rule that applies (`code_findings(path, None, error)`), as in the selector.
- **Parse cost (corrected after review round 1).** Two kinds of parse:
  - *Name index.* `PathNames` are cached by blob sha for the run, so each distinct `.py` blob is parsed once: the oldest merge's tree (at most the tip's 3,108 `.py` files) plus each new `.py` blob of a later merge.
  - *Code rules.* `code_findings` (`select_tests.py:706`) runs the site functions whose rules apply to the path, and each parses the source itself, uncached (`ast.parse` at `:629`, `:658`, `:680`). `s1_reasons` calls it in both S1 columns, so a changed `.py` is parsed up to three times per column. The probe does not cache these, because it calls the selector's function as the selector does.

  Git processes: at most 3 per merge (`diff`, `ls-tree`, and `cat-file` when a blob is still needed) plus 3 for the tip (`rev-parse`, `ls-tree`, `log`), and one more `cat-file` only if the tip holds an uncached blob. That is at most 241. **Measured on the pinned window** (review round 1, section 16): 221 git calls and 5,545 AST parses (3,525 name-index parses and 2,020 code-rule parses), 94.4 s for the reviewer and 93.4 s for the Builder. The earlier "about 4,200 parses" counted the name index alone and was wrong. **Report threshold:** a real-tip run over 15 minutes is reported to the Architect, not a failure (section 3).

**Heavier designs rejected:**
- *Reimplement the S1 rules in the probe.* That copies the selector's rules and lets them drift. The probe calls the selector's functions; only the frozen AD-1270f column is a copy, on purpose.
- *A worktree checkout per merge, running `select()` itself.* `select()` needs a map and collected nodes the past merges do not have, and 79 checkouts of a 3,000-file tree cost minutes. Blobs and pure functions give the same rules.
- *A pin test comparing the frozen AD-1270f patterns to `git show 53fb5cfd:...`.* CI clones may not hold `53fb5cfd`. The real-tip `--expect-ad1270f 79/79` and the AD-1270f reasons line (section 3) check the copy against the orchestrator's own measurement.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On the S1b1 commit, create P-1 (`scripts/selection_probe.py`) and P-2 (`tests/test_ad1391_selection_probe.py`) exactly as written. Run the focused command (section 6). |
| 2 | Builder | Run the mutation campaign (section 7). Record each file's sha256 first. |
| 3 | Builder | The real-tip run, read-only, from the worktree root (any shell): `d:/ProbOS/.venv/Scripts/python.exe -c "import hashlib,subprocess,sys,time;t=time.perf_counter();p=subprocess.run([sys.executable,'scripts/selection_probe.py','--repo','D:/ProbOS','--tip','53fb5cfd68514e87c90a8b603abb086890e17078','--since','2026-11-10','--expect-ad1270f','79/79'],capture_output=True);sys.stdout.write(p.stdout.decode('ascii'));sys.stdout.write(p.stderr.decode('utf-8','replace'));print('exit',p.returncode,'seconds',round(time.perf_counter()-t,1),'sha256',hashlib.sha256(p.stdout).hexdigest())"`. Paste the whole output (79 rows and the summary) and the last line into the build report. Do not capture the probe through PowerShell `>` or `Out-File`, which re-encode the bytes. |
| 4 | Builder | Apply P-3 and P-4, regenerate the AD ledger pair (section 9), and commit with explicit paths: `AD-1391 S1b2: the selection probe replays past merges through the selector's rules (Refs #1968)`. |
| 5 | Orchestrator | One consolidated focused check on the frozen candidate (section 6). Rerun step 3's command there and compare its sha256 with the Builder's; a difference is a hard stop for the Architect. Then the Diff Reviewer (section 10). |
| 6 | Orchestrator | Post the summary block (from `unparsed .py files at tip` to the last line) and the sha256 on #1968. The batch gate is `ad-1391-s1` (section 8). |

**Step 3 hard stops and non-stops:**
- **Exit 2 is a hard stop for the Architect.** Report the first `PREMISE FAILED` line verbatim; do not retry with other arguments.
- **These lines must read exactly as follows; any difference is a hard stop for the Architect:**
  - the header: `selection-probe ad-1391.1 tip=53fb5cfd68514e87c90a8b603abb086890e17078 since=2026-11-10 merges=79`;
  - `AD-1270f rules: full 79/79`;
  - `reasons ad1270f: blast-radius=30 change-deleted=1 unknown-module=79`. These are the orchestrator's `fallback_rate.py` reasons for the same tip and window (`fallback-rate-53fb5cfd.txt:4`).
- **Not a build failure:**
  - a `DECISION-GATE` reading of STOP or INDETERMINATE. The batch still merges (shadow-only) and S1c waits for the Architect's review of the reason table (S1a section 2, *If it reads STOP*);
  - a nonzero `unparsed .py files at tip`. Report it; the Architect reads it with the reason table;
  - a wall time over 15 minutes. Report it.

## 4. Builder: may and may not

**May:**
- wrap long lines and adjust comment and docstring wording, keeping every string the tests assert (section 6) and every fact the comments state;
- order the tests within the new test file.

**May not:**
- edit `scripts/select_tests.py`, `tests/test_ad1270f_impact_selector.py`, `fallback_rate.py`, `run_test_gate.py` or any file outside section 2's scope;
- change `EXPECTED`, `SUMMARY`, a planted change, an expected premise line or the frozen pattern tuples to make a test pass. A mismatch is a hard stop for the Architect, with the actual and expected lines;
- run the probe with a `--tip`, `--since` or `--expect-ad1270f` other than section 3's, or against a repository other than `D:/ProbOS` (the tests use their own synthetic repositories);
- commit the probe's output, a mutant, a `.mutbak` file or a measurement file;
- stage with `git add -A`.

A SEARCH (P-3, P-4) that does not match exactly once is a hard stop. Report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: the probe (`scripts/selection_probe.py`)

**P-1** (`scripts/selection_probe.py`, new file)

CREATE:
```python
"""AD-1391 S1b2 (#1968): replay past merges through the selector's rules.

For every first-parent ``Merge pull request #`` merge of a pinned tip since a
date, the probe classifies the merge's own change (first parent to merge) in
three columns and counts how many would run the full suite:

* ``ad1270f``: a frozen copy of the orchestrator's ``fallback_rate.py``
  "current path rules" (AD-1270f's patterns at ``53fb5cfd``). It reproduces
  that measurement, and ``--expect-ad1270f`` checks that it does.
* ``conservative``: S1's map-independent rules, with every map-dependent
  unknown counted against selection: a hub module, a data path only code
  names, a ``.py`` deleted or renamed inside ``tests/``, an added
  ``src/probos`` module and a changed ``tests/`` helper.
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

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Iterable, Sequence


def _load_selector() -> ModuleType:
    """Load ``select_tests.py`` from this directory by path, as the selector
    loads ``_gate_timing``: ``python -P`` and a path-loaded test have no
    ``scripts/`` on ``sys.path``."""
    name = "select_tests"
    path = Path(__file__).resolve().with_name("select_tests.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"the selector cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


selector = _load_selector()

#: AD-1270f's always-full patterns as ``fallback_rate.py`` applied them
#: (``git show 53fb5cfd:scripts/select_tests.py``, lines 217-233). Frozen on
#: purpose: this column reproduces that measurement and must not move with the
#: selector.
AD1270F_BLAST_RADIUS_PATTERNS: tuple[str, ...] = (
    "src/probos/runtime.py",
    "src/probos/startup/*",
    "src/probos/config.py",
    "src/probos/config_models/*.py",
    "src/probos/config_profiles.py",
    "config/profiles/*",
    "src/probos/types.py",
    "src/probos/*protocol*.py",
    "src/probos/*event*.py",
    "pyproject.toml",
    "requirements*.txt",
    "*conftest.py",
    "scripts/run_test_gate.py",
    "scripts/_gate_pytest_plugin.py",
    "scripts/_gate_process_supervisor.py",
)
#: The same file, lines 237-242.
AD1270F_SELECTOR_SELF_PATTERNS: tuple[str, ...] = (
    "scripts/select_tests.py",
    "tests/test_ad1270f_impact_selector.py",
    "docs/development/test-selection-shadow-ledger.jsonl",
    "logs/gates/testmap-*.json",
)

#: The five hub entries at the end of ``select_tests.BLAST_RADIUS_PATTERNS``.
#: When S1c deletes them from the selector, this tuple and
#: ``test_hub_patterns_are_the_selectors_last_five`` are the one place to change.
HUB_PATTERNS: tuple[str, ...] = (
    "src/probos/runtime.py",
    "src/probos/startup/*",
    "src/probos/types.py",
    "src/probos/*protocol*.py",
    "src/probos/*event*.py",
)
NON_HUB_PATTERNS: tuple[str, ...] = tuple(
    pattern
    for pattern in selector.BLAST_RADIUS_PATTERNS
    if pattern not in HUB_PATTERNS
)

#: S1's new tiers. Premise 4: at least one fires on the window's merges.
S1_TIER_RULES: frozenset[str] = frozenset(
    {"process-code", "storage-code", "data-read-by-code", "data-unmapped"}
)
THRESHOLD_PERCENT = 70
MERGE_PREFIX = "Merge pull request #"
SOURCE_PREFIX = "src/probos/"
_FULL_SHA = re.compile(r"[0-9a-f]{40}")


class ProbeError(Exception):
    """A premise the run cannot go on without (1 or 6): no row can be trusted."""


# ---------------------------------------------------------------------------
# Git objects (read-only)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tree:
    """One commit's tracked paths, and the blob sha of each file."""

    paths: tuple[str, ...]
    blobs: dict[str, str]


class GitObjects:
    """Reads one repository's objects through git. Never the working tree."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def run(self, *arguments: str, stdin: bytes | None = None) -> bytes:
        try:
            completed = subprocess.run(
                ["git", "-C", str(self.repo), *arguments],
                input=stdin,
                capture_output=True,
                check=False,
            )
        except OSError as exc:
            raise ProbeError(f"git cannot be run: {type(exc).__name__}") from exc
        if completed.returncode != 0:
            raise ProbeError(f"git {arguments[0]} exited {completed.returncode}")
        return completed.stdout

    def text(self, *arguments: str) -> str:
        """Output decoded as the selector decodes git output."""
        return self.run(*arguments).decode("utf-8", "replace")

    def tree(self, revision: str) -> Tree:
        paths: list[str] = []
        blobs: dict[str, str] = {}
        listing = self.run("ls-tree", "-r", "-z", "--full-tree", revision)
        for record in listing.split(b"\0"):
            if not record:
                continue
            meta, _, name = record.partition(b"\t")
            fields = meta.decode("ascii", "replace").split()
            path = name.decode("utf-8", "replace")
            paths.append(path)
            if len(fields) == 3 and fields[1] == "blob":
                blobs[path] = fields[2]
        return Tree(tuple(sorted(paths)), blobs)

    def blobs(self, shas: Sequence[str]) -> dict[str, bytes]:
        """The contents of ``shas`` through one ``git cat-file --batch``. A
        ``missing`` reply fails premise 6."""
        if not shas:
            return {}
        request = "".join(f"{sha}\n" for sha in shas).encode("ascii")
        output = self.run("cat-file", "--batch", stdin=request)
        found: dict[str, bytes] = {}
        position = 0
        for sha in shas:
            end = output.find(b"\n", position)
            header = (
                output[position:end].decode("ascii", "replace").split()
                if end >= 0
                else []
            )
            if header == [sha, "missing"]:
                raise ProbeError(f"git cat-file --batch printed missing for {sha}")
            if len(header) != 3 or header[0] != sha or not header[2].isdigit():
                raise ProbeError(f"git cat-file --batch returned no object for {sha}")
            size = int(header[2])
            found[sha] = output[end + 1 : end + 1 + size]
            position = end + 2 + size
        return found


@dataclass(frozen=True)
class Merge:
    sha: str
    parent: str
    pr: str


def list_merges(git: GitObjects, tip: str, since: int) -> list[Merge]:
    """First-parent ``Merge pull request #`` merges of ``tip`` committed at or
    after ``since`` (epoch seconds), oldest first. Filtered here on ``%ct``,
    never with ``git log --since``, which fills a bare date with the current
    time of day."""
    merges: list[Merge] = []
    log = git.text(
        "log",
        "--no-show-signature",
        "--first-parent",
        "--format=%H%x09%P%x09%ct%x09%s",
        tip,
    )
    for line in log.split("\n"):
        if not line:
            continue
        fields = line.split("\t", 3)
        if len(fields) != 4 or not fields[2].isdigit():
            raise ProbeError("git log printed a line the probe cannot read")
        sha, parents, stamp, subject = fields
        if not subject.startswith(MERGE_PREFIX) or not parents or int(stamp) < since:
            continue
        pr = subject[len(MERGE_PREFIX) :].split(" ", 1)[0]
        merges.append(Merge(sha, parents.split(" ")[0], pr))
    merges.reverse()
    return merges


# ---------------------------------------------------------------------------
# Contents, read as the selector reads files
# ---------------------------------------------------------------------------


def _source(content: bytes) -> str:
    """``content`` as the selector reads a file (``Path.read_text``): UTF-8
    with universal newlines. Raises ``UnicodeDecodeError``."""
    return content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _path_names(content: bytes) -> selector.PathNames | None:
    try:
        return selector.path_names(_source(content))
    except UnicodeDecodeError:
        return None  # unreadable: it may name anything, as in build_name_index


def name_index_at(
    git: GitObjects,
    tree: Tree,
    cache: dict[str, selector.PathNames | None],
    also: Iterable[str] = (),
) -> tuple[selector.NameIndex, dict[str, bytes]]:
    """The selector's name index of ``tree``, built from blobs.

    ``cache`` holds each ``.py`` blob's names by sha, so a blob is parsed once
    per run. ``also`` names more blobs to fetch; the fetched contents are
    returned with the index.
    """
    python = {path: blob for path, blob in tree.blobs.items() if path.endswith(".py")}
    wanted = sorted({blob for blob in python.values() if blob not in cache} | set(also))
    contents = git.blobs(wanted)
    for blob in wanted:
        if blob not in cache:
            cache[blob] = _path_names(contents[blob])
    files = {path: cache[blob] for path, blob in python.items()}
    return selector.name_index(tree.paths, files), contents


# ---------------------------------------------------------------------------
# The three columns
# ---------------------------------------------------------------------------


def ad1270f_reasons(
    entries: Sequence[selector.ChangeEntry], measured: frozenset[str]
) -> tuple[str, ...]:
    """``fallback_rate.py``'s "current path rules" for one merge, unchanged.

    Every deletion and rename fires. The new-side path is checked against
    AD-1270f's patterns, and is ``unknown-module`` unless it is a
    ``src/probos`` ``.py`` tracked at the tip or a ``tests/`` ``.py``.
    """
    reasons: set[str] = set()
    for entry in entries:
        if entry.status == "D":
            reasons.add("change-deleted")
        if entry.status in {"R", "C"}:
            reasons.add("change-renamed")
        if selector.matches_any(entry.path, AD1270F_BLAST_RADIUS_PATTERNS) is not None:
            reasons.add("blast-radius")
        if selector.matches_any(entry.path, AD1270F_SELECTOR_SELF_PATTERNS) is not None:
            reasons.add("selector-self-change")
        relatable = entry.path in measured or (
            entry.path.startswith("tests/") and entry.path.endswith(".py")
        )
        if not relatable:
            reasons.add("unknown-module")
    return tuple(sorted(reasons))


def _inside_tests(entry: selector.ChangeEntry) -> bool:
    """Both sides of the entry are under ``tests/`` (S1c's drift set)."""
    return entry.path.startswith("tests/") and (
        entry.old_path or entry.path
    ).startswith("tests/")


def s1_reasons(
    entries: Sequence[selector.ChangeEntry],
    sources: dict[str, tuple[str | None, str]],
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
    reasons: set[str] = set()
    for entry in entries:
        if optimistic and _inside_tests(entry):
            continue  # S1c's drift set relates it
        reasons.update(rule for rule, _ in selector.change_findings(entry))
    added = {entry.path for entry in entries if entry.status in {"A", "R", "C"}}
    present = {entry.path for entry in entries if entry.status != "D"}
    paths = selector.changed_paths(entries)
    for path in paths:
        if selector.matches_any(path, NON_HUB_PATTERNS) is not None:
            reasons.add("blast-radius")
        if not optimistic and selector.matches_any(path, HUB_PATTERNS) is not None:
            reasons.add("hub")
        if selector.matches_any(path, selector.SELECTOR_SELF_PATTERNS) is not None:
            reasons.add("selector-self-change")
        if not path.endswith(".py"):
            continue
        if path.startswith(SOURCE_PREFIX):
            if not optimistic and path in added:
                reasons.add("unknown-module")  # S1c's module-level rule
        elif path.startswith("tests/"):
            if not optimistic and path in present and not selector.is_test_file(path):
                reasons.add("unknown-module")  # S1c's importer hop
        else:
            reasons.add("unknown-module")
    for path, (source, error) in sorted(sources.items()):
        reasons.update(rule for rule, _ in selector.code_findings(path, source, error))
    for path in selector.data_paths(paths):
        rule = selector.classify_data_path(path, index, {}).rule
        if optimistic and rule == "data-read-by-code":
            continue  # S2's open tracking relates it
        if rule:
            reasons.add(rule)
    return tuple(sorted(reasons))


@dataclass(frozen=True)
class Row:
    merge: Merge
    files: int
    ad1270f: tuple[str, ...]
    conservative: tuple[str, ...]
    optimistic: tuple[str, ...]


def measure_merge(
    git: GitObjects,
    merge: Merge,
    measured: frozenset[str],
    cache: dict[str, selector.PathNames | None],
) -> Row:
    """One merge's row: its first-parent diff, classified in three columns."""
    entries = selector.parse_name_status(
        git.text("diff", "--name-status", "-M", "-z", merge.parent, merge.sha)
    )
    tree = git.tree(merge.sha)
    changed = sorted(
        {
            entry.path
            for entry in entries
            if entry.status != "D" and entry.path.endswith(".py")
        }
    )
    if any(path not in tree.blobs for path in changed):
        raise ProbeError(f"the diff of {merge.sha} names a .py file its tree does not hold")
    index, contents = name_index_at(
        git, tree, cache, [tree.blobs[path] for path in changed]
    )
    sources: dict[str, tuple[str | None, str]] = {}
    for path in changed:
        try:
            sources[path] = (_source(contents[tree.blobs[path]]), "")
        except UnicodeDecodeError as exc:
            sources[path] = (None, str(exc))
    return Row(
        merge,
        len(entries),
        ad1270f_reasons(entries, measured),
        s1_reasons(entries, sources, index, optimistic=False),
        s1_reasons(entries, sources, index, optimistic=True),
    )


# ---------------------------------------------------------------------------
# Figures, premises and the decision gate
# ---------------------------------------------------------------------------


def percent(full: int, merges: int) -> str:
    """``full`` of ``merges`` as a percentage, rounded half up to one decimal,
    in integer arithmetic."""
    if merges == 0:
        return "0.0%"
    tenths = (2000 * full + merges) // (2 * merges)
    return f"{tenths // 10}.{tenths % 10}%"


def decision(conservative_full: int, optimistic_full: int, merges: int) -> str:
    """The 70% gate, compared in integers."""
    if 100 * conservative_full <= THRESHOLD_PERCENT * merges:
        return "PROCEED"
    if 100 * optimistic_full > THRESHOLD_PERCENT * merges:
        return "STOP"
    return "INDETERMINATE"


def _ids(reasons: tuple[str, ...]) -> str:
    return ",".join(reasons) or "selectable"


def _reasons_line(column: str, columns: Sequence[tuple[str, ...]]) -> str:
    counts = Counter(rule for reasons in columns for rule in reasons)
    body = " ".join(f"{rule}={counts[rule]}" for rule in sorted(counts))
    return f"reasons {column}: {body or 'none'}"


def report(
    repo: Path, tip: str, since: date, expect: tuple[int, int], min_merges: int
) -> tuple[list[str], int]:
    """The probe's output lines and exit code (module docstring)."""
    if not _FULL_SHA.fullmatch(tip):
        return [f"PREMISE FAILED: tip {tip} is not a full 40-hex commit sha"], 2
    git = GitObjects(repo)
    try:
        git.run("rev-parse", "--verify", "--quiet", f"{tip}^{{commit}}")
    except ProbeError:
        return [f"PREMISE FAILED: tip {tip} is not a commit"], 2
    start = int(
        datetime(since.year, since.month, since.day, tzinfo=timezone.utc).timestamp()
    )
    cache: dict[str, selector.PathNames | None] = {}
    try:
        tip_tree = git.tree(tip)
        measured = frozenset(
            path
            for path in tip_tree.paths
            if path.startswith(SOURCE_PREFIX) and path.endswith(".py")
        )
        rows = [
            measure_merge(git, merge, measured, cache)
            for merge in list_merges(git, tip, start)
        ]
        unparsed = len(name_index_at(git, tip_tree, cache)[0].unreadable())
    except ProbeError as exc:
        return [f"PREMISE FAILED: {exc}"], 2

    count = len(rows)
    full_ad1270f = sum(1 for row in rows if row.ad1270f)
    full_conservative = sum(1 for row in rows if row.conservative)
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

    failed: list[str] = []
    if count < min_merges:
        failed.append(
            f"{count} merges since {since.isoformat()}, fewer than "
            f"--min-merges {min_merges}"
        )
    if (full_ad1270f, count) != expect:
        failed.append(
            f"the ad1270f column reads full {full_ad1270f}/{count}, "
            f"expected {expect[0]}/{expect[1]}"
        )
    if not any(S1_TIER_RULES.intersection(row.conservative) for row in rows):
        failed.append(
            "no merge's conservative reasons hold process-code, storage-code, "
            "data-read-by-code or data-unmapped"
        )
    if not any(not row.optimistic for row in rows):
        failed.append("no merge is selectable under the optimistic figure")
    if failed:
        lines.extend(f"PREMISE FAILED: {reason}" for reason in failed)
        return lines, 2
    lines.append(
        f"DECISION-GATE threshold {THRESHOLD_PERCENT}%: "
        f"{decision(full_conservative, full_optimistic, count)}"
    )
    return lines, 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def _date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {value!r}") from exc


def _figure(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)/(\d+)", value)
    if match is None:
        raise argparse.ArgumentTypeError(f"expected F/M, got {value!r}")
    return int(match.group(1)), int(match.group(2))


def _at_least_one(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {value!r}") from exc
    if number < 1:
        raise argparse.ArgumentTypeError(f"expected at least 1, got {number}")
    return number


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "AD-1391 S1b2: replay past merges through the selector's rules "
            "(read-only)."
        )
    )
    parser.add_argument("--repo", required=True, help="the repository to read")
    parser.add_argument(
        "--tip", required=True, help="a full 40-hex commit sha, never a ref"
    )
    parser.add_argument(
        "--since", required=True, type=_date, help="YYYY-MM-DD, from 00:00:00 UTC"
    )
    parser.add_argument(
        "--expect-ad1270f",
        required=True,
        type=_figure,
        help="F/M: fallback_rate.py's figure for the same tip and window",
    )
    parser.add_argument("--min-merges", type=_at_least_one, default=30)
    return parser


def run(argv: Sequence[str]) -> tuple[bytes, int]:
    """The output (ASCII bytes, newline line ends) and the exit code."""
    arguments = _parser().parse_args(list(argv))
    lines, code = report(
        Path(arguments.repo),
        arguments.tip,
        arguments.since,
        arguments.expect_ad1270f,
        arguments.min_merges,
    )
    return ("\n".join(lines) + "\n").encode("ascii", "backslashreplace"), code


def main(argv: Sequence[str] | None = None) -> int:
    output, code = run(sys.argv[1:] if argv is None else argv)
    sys.stdout.buffer.write(output)
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
```

### Section 2: the tests (`tests/test_ad1391_selection_probe.py`)

**P-2** (`tests/test_ad1391_selection_probe.py`, new file)

CREATE:
```python
"""AD-1391 S1b2 (#1968): the selection probe, on planted merges.

A synthetic repository holds 14 planted ``Merge pull request`` merges, one per
situation the probe's three columns must tell apart, and three commits the
listing must exclude: a direct commit on main, a ``Merge branch`` merge and a
pull request merged one second before ``--since``. The first planted merge is
committed at exactly ``--since``. Commits are built with plumbing
(``write-tree`` and ``commit-tree``) at fixed dates, so nothing is checked out.
Every git process the module starts, the probe's included, reads only the
module's own hostile configuration files and no inherited ``GIT_*`` variable.
"""

from __future__ import annotations

import importlib.util
import os
import stat
import subprocess
import sys
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
PROBE = REPO_ROOT / "scripts" / "selection_probe.py"
SINCE = int(datetime(2026, 11, 10, tzinfo=timezone.utc).timestamp())


def _load_probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("selection_probe", PROBE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def probe() -> ModuleType:
    return _load_probe()


#: Settings a user or a machine may hold, which the tests must override
#: (``init.defaultObjectFormat`` alone broke them before): ``_git`` passes
#: ``core.autocrlf=false`` and ``commit.gpgsign=false``, ``_build`` passes
#: ``--object-format=sha1``, and the probe passes ``--no-show-signature``.
HOSTILE_GLOBAL = (
    "[probos]\n\tisolation = global\n"
    "[init]\n\tdefaultObjectFormat = sha256\n"
    "[commit]\n\tgpgsign = true\n"
    "[gpg]\n\tprogram = probos-no-such-gpg\n"
    "[log]\n\tshowSignature = true\n"
)
HOSTILE_SYSTEM = "[probos]\n\tisolation = system\n[core]\n\tautocrlf = true\n"


@pytest.fixture(scope="module", autouse=True)
def hostile_git_configuration(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """For this module, git reads the two hostile files above as its global
    and system configuration, never the user's or the machine's, and no
    inherited ``GIT_*`` variable reaches git. The probe runs in this process
    (``probe.run``), so the variables are set here, not only in ``_git``."""
    folder = tmp_path_factory.mktemp("gitconfig")
    global_file = folder / "global"
    system_file = folder / "system"
    global_file.write_bytes(HOSTILE_GLOBAL.encode("ascii"))
    system_file.write_bytes(HOSTILE_SYSTEM.encode("ascii"))
    with pytest.MonkeyPatch.context() as patch:
        for key in [key for key in os.environ if key.startswith("GIT_")]:
            patch.delenv(key)
        patch.setenv("GIT_CONFIG_GLOBAL", str(global_file))
        patch.setenv("GIT_CONFIG_SYSTEM", str(system_file))
        yield


def _git(repo: Path, *arguments: str, when: int = SINCE) -> str:
    stamp = f"{when} +0000"
    env = dict(os.environ)  # hostile_git_configuration's: no inherited GIT_* variable
    env.update(
        GIT_AUTHOR_NAME="ProbOS Tests",
        GIT_AUTHOR_EMAIL="tests@probos.invalid",
        GIT_AUTHOR_DATE=stamp,
        GIT_COMMITTER_NAME="ProbOS Tests",
        GIT_COMMITTER_EMAIL="tests@probos.invalid",
        GIT_COMMITTER_DATE=stamp,
    )
    completed = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *arguments],
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def _write(repo: Path, change: dict[str, str | None]) -> None:
    for relative, text in change.items():
        target = repo / relative
        if text is None:
            target.unlink()
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("ascii"))


def _commit(
    repo: Path, change: dict[str, str | None], parents: list[str], message: str, when: int
) -> str:
    _write(repo, change)
    _git(repo, "add", "-A")
    tree = _git(repo, "write-tree")
    arguments = ["commit-tree", tree, "-m", message]
    for parent in parents:
        arguments += ["-p", parent]
    return _git(repo, *arguments, when=when)


def _merge(
    repo: Path, main: str, change: dict[str, str | None], subject: str, when: int
) -> str:
    side = _commit(repo, change, [main], "the change", when)
    tree = _git(repo, "rev-parse", f"{side}^{{tree}}")
    return _git(repo, "commit-tree", tree, "-p", main, "-p", side, "-m", subject, when=when)


def _build(
    repo: Path, base: dict[str, str | None], changes: list[dict[str, str | None]]
) -> tuple[str, list[str]]:
    """Main's first-parent history: ``base``; a pull request merged one second
    before ``--since``; then ``changes`` as pull requests #101 onwards (the
    first at exactly ``--since``), with a direct commit after the fifth and a
    ``Merge branch`` merge after the tenth. Returns the tip and the planted
    merges, oldest first."""
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "--object-format=sha1")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")
    main = _commit(repo, base, [], "initial", SINCE - 86400)
    main = _merge(
        repo, main, {"notes/older.txt": "older\n"},
        "Merge pull request #99 from probos/older", SINCE - 1,
    )
    planted: list[str] = []
    for number, change in enumerate(changes, start=1):
        when = SINCE + 60 * (number - 1)
        main = _merge(
            repo, main, change,
            f"Merge pull request #{100 + number} from probos/change-{number}", when,
        )
        planted.append(main)
        if number == 5:
            main = _commit(
                repo, {"notes/direct.txt": "direct\n"}, [main],
                "Direct commit on main", when + 30,
            )
        if number == 10:
            main = _merge(
                repo, main, {"notes/branch.txt": "branch\n"},
                "Merge branch 'side'", when + 30,
            )
    _git(repo, "update-ref", "refs/heads/main", main)
    return main, planted


SPAWNER = "import subprocess\n\n\ndef run(command):\n    return subprocess.run(command)\n"
STORE = "import sqlite3\n\n\nCONNECT = sqlite3.connect\n"
PLUGIN = (
    "from importlib import import_module\n\n\n"
    "def load(name):\n    return import_module(name)\n"
)

BASE: dict[str, str | None] = {
    "src/probos/alpha.py": "VALUE = 1\n",
    "src/probos/runtime.py": "RUNTIME = 1\n",
    "src/probos/loader.py": 'SETTINGS = "data/settings.json"\n',
    "data/catalog.json": "{}\n",
    "data/settings.json": "{}\n",
    "tests/test_catalog.py": (
        'CATALOG = "data/catalog.json"\n\n\ndef test_catalog():\n    assert CATALOG\n'
    ),
    "tests/test_old.py": "def test_old():\n    pass\n",
    "tests/fixtures/sample.json": "{}\n",
    "tests/fixtures/helper.py": "HELPER = 1\n",
    "PROGRESS.md": "# Progress\n",
    "notes/old.txt": "old\n",
    "scripts/select_tests.py": "SELECTOR = 1\n",
    "scripts/tool.py": "TOOL = 1\n",
    "uv.lock": "lock\n",
}

CHANGES: list[dict[str, str | None]] = [
    {"src/probos/alpha.py": "VALUE = 2\n"},  # 1: a measured module
    {"src/probos/spawner.py": SPAWNER},  # 2: added, process code
    {"src/probos/store.py": STORE},  # 3: added, storage code
    {"src/probos/plugin.py": PLUGIN},  # 4: added, dynamic import
    {"uv.lock": "lock 2\n"},  # 5: always-full since S1a
    {"src/probos/runtime.py": "RUNTIME = 2\n"},  # 6: a hub
    {"data/catalog.json": '{"items": 1}\n'},  # 7: a test names it
    {"data/settings.json": '{"mode": 1}\n'},  # 8: only code names it
    {"PROGRESS.md": "# Progress\n\n- one\n"},  # 9: nothing names it
    {  # 10: rule 4, and a tests/ helper
        "tests/fixtures/sample.json": '{"a": 1}\n',
        "tests/fixtures/helper.py": "HELPER = 2\n",
    },
    {"scripts/select_tests.py": "SELECTOR = 2\n"},  # 11: the selector itself
    {"tests/test_old.py": None},  # 12: a test file deleted
    {"notes/old.txt": None},  # 13: a data file deleted, named by nothing
    {"scripts/tool.py": "TOOL = 2\n"},  # 14: a script
]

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


def _argv(repo: Path, tip: str, *, expect: str = "10/14", min_merges: int = 5) -> list[str]:
    return [
        "--repo", str(repo),
        "--tip", tip,
        "--since", "2026-11-10",
        "--expect-ad1270f", expect,
        "--min-merges", str(min_merges),
    ]


def _lines(output: bytes) -> list[str]:
    return output.decode("ascii").split("\n")


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str, list[str]]:
    repo = tmp_path_factory.mktemp("planted")
    tip, merges = _build(repo, BASE, CHANGES)
    return repo, tip, merges


@pytest.fixture(scope="module")
def planted_run(probe: ModuleType, planted: tuple[Path, str, list[str]]) -> tuple[bytes, int]:
    repo, tip, _ = planted
    return probe.run(_argv(repo, tip))


def test_the_probe_reads_every_planted_merge_exactly(
    probe: ModuleType, planted: tuple[Path, str, list[str]], planted_run: tuple[bytes, int]
) -> None:
    _, tip, merges = planted
    assert len(merges) == len(EXPECTED) == 14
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
    assert planted_run == (("\n".join(expected) + "\n").encode("ascii"), 0)


def test_two_runs_on_the_same_objects_are_byte_identical(
    probe: ModuleType, planted: tuple[Path, str, list[str]], planted_run: tuple[bytes, int]
) -> None:
    repo, tip, _ = planted
    assert probe.run(_argv(repo, tip)) == planted_run


@pytest.mark.parametrize(
    ("conservative", "optimistic", "merges", "reading"),
    [
        (7, 7, 10, "PROCEED"),  # exactly 70% conservative
        (8, 8, 10, "STOP"),
        (8, 7, 10, "INDETERMINATE"),  # exactly 70% optimistic is not STOP
        (7, 8, 10, "PROCEED"),
    ],
)
def test_the_decision_gate_compares_integers(
    probe: ModuleType, conservative: int, optimistic: int, merges: int, reading: str
) -> None:
    assert probe.decision(conservative, optimistic, merges) == reading


@pytest.mark.parametrize(
    ("full", "merges", "text"),
    [
        (10, 14, "71.4%"),
        (7, 14, "50.0%"),
        (1, 16, "6.3%"),  # 6.25 rounds half up
        (79, 79, "100.0%"),
        (0, 0, "0.0%"),
    ],
)
def test_percent_rounds_half_up_in_integers(
    probe: ModuleType, full: int, merges: int, text: str
) -> None:
    assert probe.percent(full, merges) == text


def test_too_few_merges_fails_premise_two(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    output, code = probe.run(_argv(repo, tip, min_merges=15))
    lines = _lines(output)
    assert code == 2
    assert lines[-3:] == [
        "S1 optimistic (hubs measured): full 7/14 (50.0%)",
        "PREMISE FAILED: 14 merges since 2026-11-10, fewer than --min-merges 15",
        "",
    ]
    assert not any(line.startswith("DECISION-GATE") for line in lines)


def test_a_wrong_ad1270f_figure_fails_premise_three(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    output, code = probe.run(_argv(repo, tip, expect="9/14"))
    lines = _lines(output)
    assert code == 2
    assert lines[-2:] == [
        "PREMISE FAILED: the ad1270f column reads full 10/14, expected 9/14",
        "",
    ]
    assert not any(line.startswith("DECISION-GATE") for line in lines)


def test_a_ref_or_a_tree_as_tip_fails_premise_one(
    probe: ModuleType, planted: tuple[Path, str, list[str]]
) -> None:
    repo, tip, _ = planted
    assert probe.run(_argv(repo, "main")) == (
        b"PREMISE FAILED: tip main is not a full 40-hex commit sha\n",
        2,
    )
    tree = _git(repo, "rev-parse", f"{tip}^{{tree}}")
    assert probe.run(_argv(repo, tree)) == (
        f"PREMISE FAILED: tip {tree} is not a commit\n".encode("ascii"),
        2,
    )


def test_a_missing_blob_fails_premise_six(probe: ModuleType, tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    tip, _ = _build(
        repo,
        {"src/probos/alpha.py": "VALUE = 1\n", "src/probos/beta.py": "BETA = 1\n"},
        [{"src/probos/alpha.py": "VALUE = 2\n"}],
    )
    blob = _git(repo, "rev-parse", f"{tip}:src/probos/beta.py")
    loose = repo / ".git" / "objects" / blob[:2] / blob[2:]
    os.chmod(loose, stat.S_IREAD | stat.S_IWRITE)  # Windows: loose objects are read-only
    loose.unlink()
    assert probe.run(_argv(repo, tip, expect="0/1", min_merges=1)) == (
        f"PREMISE FAILED: git cat-file --batch printed missing for {blob}\n".encode("ascii"),
        2,
    )


def test_premises_four_and_five_fail_in_order(probe: ModuleType, tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    tip, _ = _build(repo, {"scripts/tool.py": "TOOL = 1\n"}, [{"scripts/tool.py": "TOOL = 2\n"}])
    output, code = probe.run(_argv(repo, tip, expect="1/1", min_merges=1))
    assert code == 2
    assert _lines(output)[-6:] == [
        "AD-1270f rules: full 1/1",
        "S1 conservative (hubs full): full 1/1 (100.0%)",
        "S1 optimistic (hubs measured): full 1/1 (100.0%)",
        "PREMISE FAILED: no merge's conservative reasons hold process-code, "
        "storage-code, data-read-by-code or data-unmapped",
        "PREMISE FAILED: no merge is selectable under the optimistic figure",
        "",
    ]


def test_premise_five_reads_the_optimistic_column(probe: ModuleType, tmp_path: Path) -> None:
    # Every merge is full under the conservative figure and one is selectable
    # under the optimistic one: a legitimate reading, so the run prints it.
    repo = tmp_path / "repo"
    tip, merges = _build(
        repo,
        {
            "src/probos/loader.py": 'SETTINGS = "data/settings.json"\n',
            "data/settings.json": "{}\n",
            "scripts/tool.py": "TOOL = 1\n",
        },
        [
            {"data/settings.json": '{"mode": 1}\n'},  # only code names it
            {"scripts/tool.py": "TOOL = 2\n"},  # a script
        ],
    )
    expected = [
        f"selection-probe {probe.selector.SELECTOR_VERSION} tip={tip} "
        "since=2026-11-10 merges=2",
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
    assert probe.run(_argv(repo, tip, expect="2/2", min_merges=2)) == (
        ("\n".join(expected) + "\n").encode("ascii"),
        0,
    )


def test_git_reads_only_the_modules_hostile_configuration(tmp_path: Path) -> None:
    # Dropping either variable from hostile_git_configuration lets the user's
    # or the machine's file in, and the marker is not found.
    assert _git(tmp_path, "config", "--global", "--get", "probos.isolation") == "global"
    assert _git(tmp_path, "config", "--system", "--get", "probos.isolation") == "system"
    inherited = sorted(key for key in os.environ if key.startswith("GIT_"))
    assert inherited == ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"]


def test_hub_patterns_are_the_selectors_last_five(probe: ModuleType) -> None:
    # S1c deletes the hubs from the selector; this test and HUB_PATTERNS change then.
    patterns = probe.selector.BLAST_RADIUS_PATTERNS
    assert probe.HUB_PATTERNS == patterns[-5:]
    assert probe.NON_HUB_PATTERNS + probe.HUB_PATTERNS == patterns


@pytest.mark.parametrize(
    "path", ["scripts/selection_probe.py", "tests/test_ad1391_selection_probe.py"]
)
def test_the_selector_treats_the_probe_and_its_tests_as_itself(
    probe: ModuleType, path: str
) -> None:
    patterns = probe.selector.SELECTOR_SELF_PATTERNS
    assert probe.selector.matches_any(path, patterns) == path
```

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_the_probe_reads_every_planted_merge_exactly` | 14 rows, three columns, the summary and the reading, byte for byte; the three excluded commits are absent and the merge at exactly `--since` is present. | M1-M7, M11, M12, M16, M17, M19, M26 |
| `test_two_runs_on_the_same_objects_are_byte_identical` | Determinism: the orchestrator compares sha256. | (control) |
| `test_the_decision_gate_compares_integers` (4 cases) | PROCEED at exactly 70%; STOP only above 70% optimistic. | M8, M9 |
| `test_percent_rounds_half_up_in_integers` (5 cases) | `tenths = (2000 * X + M) // (2 * M)`; zero merges. | M10 |
| `test_too_few_merges_fails_premise_two` | The summary prints, then the premise; no gate line. | M21 |
| `test_a_wrong_ad1270f_figure_fails_premise_three` | Premise 3. | M20 |
| `test_a_ref_or_a_tree_as_tip_fails_premise_one` | A ref and a tree sha are refused, alone. | M22 |
| `test_a_missing_blob_fails_premise_six` | `missing` from `cat-file` stops the run. | M13 |
| `test_premises_four_and_five_fail_in_order` | Both control premises, in order. | M14, M15 |
| `test_premise_five_reads_the_optimistic_column` (round 1) | A window full in every conservative row with one optimistic row selectable prints its reading and exits 0, byte for byte. | M23 |
| `test_git_reads_only_the_modules_hostile_configuration` (round 1) | git's global and system configuration are the module's own files, and no other `GIT_*` variable is inherited. | M24, M25 |
| `test_hub_patterns_are_the_selectors_last_five` | The probe's hubs equal the selector's last five, and the split covers the tuple. | (S1c's tripwire) |
| `test_the_selector_treats_the_probe_and_its_tests_as_itself` (2 cases) | S1b1's `SELECTOR_SELF_PATTERNS` entries match both files. | (consumer check) |

**Why each planted row reads as it does** (shared functions at the base, section 13):

| # | Change | ad1270f | conservative | optimistic |
|---|---|---|---|---|
| 1 | `src/probos/alpha.py` edited | tracked at tip: selectable | modified module, assumed measured | same |
| 2-4 | module added with `subprocess.run` / `import sqlite3` / `import_module(name)` | tracked at tip: selectable | the code rule, and `unknown-module` (added) | the code rule only |
| 5 | `uv.lock` | not in AD-1270f's 15 patterns: `unknown-module` | `blast-radius` (S1a), so `data_paths` skips it | same |
| 6 | `src/probos/runtime.py` | `blast-radius` | `hub` | selectable |
| 7 | `data/catalog.json` | `unknown-module` | `tests/test_catalog.py` names it: selectable | same |
| 8 | `data/settings.json` | `unknown-module` | only `src/probos/loader.py` names it: `data-read-by-code` | selectable |
| 9 | `PROGRESS.md` | `unknown-module` | named by nothing, `data_readers={}`: neutral | same |
| 10 | `tests/fixtures/sample.json` and `tests/fixtures/helper.py` | `unknown-module` (the `.json`) | rule 4 `data-unmapped`; helper is not a test file: `unknown-module` | `data-unmapped` |
| 11 | `scripts/select_tests.py` (stand-in) | `selector-self-change`, `unknown-module` | same | same |
| 12 | `tests/test_old.py` deleted | `change-deleted` | `change-deleted` | both sides under `tests/`: selectable |
| 13 | `notes/old.txt` deleted | `change-deleted`, `unknown-module` | not `.py`: rule 3, neutral | same |
| 14 | `scripts/tool.py` | `unknown-module` | `unknown-module` | same |

**The premise-5 window** (`test_premise_five_reads_the_optimistic_column`, its own repository: `src/probos/loader.py` naming `data/settings.json`, `data/settings.json`, `scripts/tool.py`):

| # | Change | ad1270f | conservative | optimistic |
|---|---|---|---|---|
| 101 | `data/settings.json` | not tracked under `src/probos`, not `tests/`: `unknown-module` | no test names it, `src/probos/loader.py` (non-test code) does: `classify_data_path` returns `data-read-by-code` (`select_tests.py:940-949`) | skipped (`selection_probe.py:365-366`): selectable |
| 102 | `scripts/tool.py` | `unknown-module` | outside `src/probos` and `tests/`: `unknown-module` (`selection_probe.py:359-360`) | same |

Figures: AD-1270f 2/2, conservative 2/2 (100.0%), optimistic 1/2 (50.0%). Premise 4 holds (`data-read-by-code`), premise 5 holds (merge 101 is selectable optimistically), so the run exits 0: `100 * 2 <= 70 * 2` is false and `100 * 1 > 70 * 2` is false, so INDETERMINATE. Under the pre-amendment guard (`row.conservative`), no row is selectable and the run would exit 2; this is the reviewer's case.

**Git isolation** (round 1). `hostile_git_configuration` is module-scoped and autouse, so pytest sets it up before the module's other module-scoped fixtures (`planted`, `planted_run`) and every test. It removes every inherited `GIT_*` variable from the process and points `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM` (git 2.32 and later) at two files it writes. The probe runs in-process, so its `git -C` subprocesses see the same environment as `_git`'s. The files hold the settings that broke or could break the synthetic repositories: `init.defaultObjectFormat = sha256` (the reviewer's reproduction; overridden by `--object-format=sha1`, which git documents as taking precedence), `commit.gpgsign = true` with a missing `gpg.program` (overridden by `-c commit.gpgsign=false`), `core.autocrlf = true` (overridden by `-c core.autocrlf=false`; Git for Windows's own system file sets it), and `log.showSignature = true` (the probe passes `--no-show-signature`). Each file also holds a marker, `probos.isolation`, that the isolation test reads back.

**Focused command** (Builder after section 5, and the orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_selection_probe.py tests/test_ad1270f_impact_selector.py -q -n 0 -p no:randomly
```
Expected: all pass. `tests/test_ad1391_selection_probe.py` collects **21** (13 functions: 10 single, plus 4 + 5 + 2 parametrized cases from three functions; was 19 before review round 1), and the selector's file collects what it did at the S1b1 commit (the Builder records both). This slice adds no test to it.

## 7. Mutation rows

The Architect did not execute these rows (drafting call, no pytest); they are the Builder's targeted campaign, per Testing Standards. Run the baseline first. Mutate each single line in place, keeping a `.mutbak`, run `tests/test_ad1391_selection_probe.py -q -n 0 -p no:randomly`, and restore after each row. At the end `git status` shows only the two new files and no `.mutbak`.

**One campaign of record.** The Builder records `scripts/selection_probe.py`'s and the test file's sha256 first. If the committed files match, the orchestrator does not repeat the campaign. If the probe differs, rerun every row; if only the test file differs, rerun the rows whose killing test changed.

| Row | Mutant (in `scripts/selection_probe.py`, unless the row says the test file) | Expected |
|---|---|---|
| S1b2-M0 | none | All 21 pass (19 before review round 1). |
| S1b2-M1 | `if not optimistic and selector.matches_any(path, HUB_PATTERNS) is not None:` becomes `if False:` | Killed by the exact-rows test (row 6). |
| S1b2-M2 | `if optimistic and rule == "data-read-by-code":` becomes `if False:` | Exact-rows (row 8; optimistic 8/14). |
| S1b2-M3 | `if optimistic and _inside_tests(entry):` becomes `if False:` | Exact-rows (row 12). |
| S1b2-M4 | `if not optimistic and path in added:` becomes `if False:` | Exact-rows (rows 2-4). |
| S1b2-M5 | `if not optimistic and path in present and not selector.is_test_file(path):` becomes `if False:` | Exact-rows (row 10). |
| S1b2-M6 | `rule = selector.classify_data_path(path, index, {}).rule` passes `None` for `{}` | Exact-rows (rows 9 and 13 read `data-unmapped`). |
| S1b2-M7 | `relatable = entry.path in measured or (` becomes `relatable = (` | Exact-rows (rows 1-4 and 6). |
| S1b2-M8 | in `decision`, `<=` becomes `<` | `(7, 7, 10)` case. |
| S1b2-M9 | in `decision`, `>` becomes `>=` | `(8, 7, 10)` case. |
| S1b2-M10 | `tenths = (2000 * full + merges) // (2 * merges)` drops ` + merges` | `(1, 16)` case. |
| S1b2-M11 | in `list_merges`, `int(stamp) < since` becomes `int(stamp) <= since` | Exact-rows (13 merges). |
| S1b2-M12 | `MERGE_PREFIX = "Merge pull request #"` becomes `MERGE_PREFIX = "Merge "` | Exact-rows (the `Merge branch` merge is listed). |
| S1b2-M13 | `if header == [sha, "missing"]:` becomes `if False:` | Premise-six test (the message changes). |
| S1b2-M14 | `if not any(S1_TIER_RULES.intersection(row.conservative) for row in rows):` becomes `if False:` | Premises-four-and-five test. |
| S1b2-M15 | `if not any(not row.optimistic for row in rows):` becomes `if False:` | Premises-four-and-five test. |
| S1b2-M16 | `merges.reverse()` becomes `pass` | Exact-rows (newest first). |
| S1b2-M17 | `reasons.update(rule for rule, _ in selector.code_findings(path, source, error))` becomes `pass` | Exact-rows (rows 2-4). |
| S1b2-M19 | in `ad1270f_reasons`, `if entry.status == "D":` becomes `if False:` | Exact-rows (rows 12 and 13). |
| S1b2-M20 | `if (full_ad1270f, count) != expect:` becomes `if False:` | Premise-three test. |
| S1b2-M21 | `if count < min_merges:` becomes `if False:` | Premise-two test. |
| S1b2-M22 | `if not _FULL_SHA.fullmatch(tip):` becomes `if False:` | Premise-one test (`main` resolves to a commit in the planted repository and the run proceeds). |

(S1b2-M18 is retired: a rename from outside `tests/` into `tests/` has no planted row, so mutating `_inside_tests`'s second condition would survive. It is section 15's blind spot 3.)

**Rows added after review round 1** (section 16):

| Row | Mutant | Expected |
|---|---|---|
| S1b2-M23 | in `scripts/selection_probe.py` `report`, `if not any(not row.optimistic for row in rows):` becomes `if not any(not row.conservative for row in rows):` | Killed by `test_premise_five_reads_the_optimistic_column` (exit 2 and a `PREMISE FAILED` line instead of the gate line). Every other test survives it: the planted window has conservative-selectable rows and the premises-four-and-five window has none in either column. |
| S1b2-M24 | test file, in `hostile_git_configuration`: delete the line `patch.setenv("GIT_CONFIG_GLOBAL", str(global_file))` | Killed by `test_git_reads_only_the_modules_hostile_configuration` (`git config --global --get probos.isolation` reads the user's file and exits 1, or the inherited-variable list differs). |
| S1b2-M25 | test file, in `hostile_git_configuration`: delete the line `patch.setenv("GIT_CONFIG_SYSTEM", str(system_file))` | Killed by the same test (`--system`). |
| S1b2-M26 | test file, in `_build`: `_git(repo, "init", "-q", "--object-format=sha1")` becomes `_git(repo, "init", "-q")` | Killed by `test_the_probe_reads_every_planted_merge_exactly` (the hostile `init.defaultObjectFormat = sha256` makes the tip 64 hex: `PREMISE FAILED: tip ... is not a full 40-hex commit sha`), and by every other test on a synthetic repository. Needs git that reads `init.defaultObjectFormat` (the local 2.53.0 does). On an older git this row survives; record it, it is not a stop. |

Not rows: removing the `GIT_*` deletion loop survives wherever no `GIT_*` variable is inherited (the isolation test's third assertion kills it only under one, for example inside a git hook); `-c core.autocrlf=false` guards ASCII LF content that `autocrlf` leaves unchanged; and whether `git commit-tree` reads `commit.gpgSign` is unverified (its manual names only `--gpg-sign`), so removing `-c commit.gpgsign=false` may survive. All three stay as defence and are not campaign rows.

**Which rows the amended candidate reruns.** The probe is byte-identical (blob `0bee46fb...`), so no probe row's mutant changes. The killing tests of S1b2-M1 to S1b2-M22 are unchanged in body; what changed under them is the environment their synthetic repositories are built and read in. On the campaign machine the old run already produced sha1 repositories and EXPECTED's bytes (its M0 passed), and `_git` still passes the same `-c` overrides, so the outputs the kills compare are the same. Rerun therefore:
- S1b2-M0 (21 pass), which is the evidence that the outputs did not move;
- S1b2-M23 to S1b2-M26 (new).

Do not rerun S1b2-M1 to S1b2-M22. If M0 fails on the amended test file, that is a hard stop for the Architect, not a reason to rerun the old rows.

## 8. Gate and completion

- **Gate.** S1a, S1b1 and S1b2 form one batch under one canonical gate, run after all three reviews converge and the base is merged in:
  - command: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s1 --receipt logs/gates/ad-1391-s1.receipt.json`;
  - workers: the default 12.

  Accept it only with exit 0, `failed_nodeids == []`, and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- **The real-tip run (section 3, step 3) is evidence, not a gate.** Its sha256 is compared on the frozen candidate (step 5). It reads the objects of `D:/ProbOS` at a pinned tip, so merging the base into the branch does not change it unless `scripts/select_tests.py` or the probe changes.
- S1c is its own later batch, `ad-1391-s1c`, and starts only after the Architect reviews the probe's reading and reason table.
- **#1968** stays open. The orchestrator ticks S1b2 on its checklist when the batch merges, and posts the summary block and sha256 there.

## 9. Tracking

Two pairs, applied after section 5 and in this order. Each SEARCH occurs exactly once at the base, and each anchors on S1b1's own text.

**P-3** (`PROGRESS.md`, after the S1b1 bullet)

SEARCH:
```
- **S1b1, rules 3 and 4 for non-`.py` paths (shadow-only).** A changed non-`.py` path selects the test files that open it (the map's new optional `data_readers`, which S2 fills) or name it in a string literal: the exact path, a directory prefix of two or more segments, a glob's directory, or a distinctive basename. A path that only non-test code names fails broad (`data-read-by-code`). A path nothing names fails broad (`data-unmapped`), unless the map's open-tracking evidence shows nothing opens it: then it is neutral and recorded in the selection's details. A deleted or renamed non-`.py` path goes through the same rule instead of `change-deleted`/`change-renamed`. The selection probe and its 70% decision gate follow in S1b2. Contract `prompts/ad-1391-s1b-data-paths-and-probe.md`.
```
REPLACE:
```
- **S1b1, rules 3 and 4 for non-`.py` paths (shadow-only).** A changed non-`.py` path selects the test files that open it (the map's new optional `data_readers`, which S2 fills) or name it in a string literal: the exact path, a directory prefix of two or more segments, a glob's directory, or a distinctive basename. A path that only non-test code names fails broad (`data-read-by-code`). A path nothing names fails broad (`data-unmapped`), unless the map's open-tracking evidence shows nothing opens it: then it is neutral and recorded in the selection's details. A deleted or renamed non-`.py` path goes through the same rule instead of `change-deleted`/`change-renamed`. The selection probe and its 70% decision gate follow in S1b2. Contract `prompts/ad-1391-s1b-data-paths-and-probe.md`.
- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays each first-parent `Merge pull request #` merge of a pinned tip since a date, from git objects alone, through the selector's own rule functions, in three columns: AD-1270f's path rules (frozen, and checked against the orchestrator's `fallback_rate.py` figure), S1 conservative (every map-dependent unknown full, hubs included) and S1 optimistic (map-independent rules only). Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
```

**P-4** (`DECISIONS.md`, after the S1b2 pinning bullet)

SEARCH:
```
- *S1b2: the probe is pinned.* Tip `53fb5cfd` (S1a's base) and a window from 2026-11-10 00:00 UTC: 79 merges. Its AD-1270f column must equal the orchestrator's `fallback_rate.py` figure for the same tip and window, or it exits 2. The conservative figure counts every map-dependent unknown as full, the optimistic none; PROCEED at or below 70% conservative, STOP above 70% optimistic.
```
REPLACE:
```
- *S1b2: the probe is pinned.* Tip `53fb5cfd` (S1a's base) and a window from 2026-11-10 00:00 UTC: 79 merges. Its AD-1270f column must equal the orchestrator's `fallback_rate.py` figure for the same tip and window, or it exits 2. The conservative figure counts every map-dependent unknown as full, the optimistic none; PROCEED at or below 70% conservative, STOP above 70% optimistic.
- *S1b2: the selectability control reads the optimistic figure, and an unreadable tip or object stops the run.* A window in which no merge is selectable under the conservative figure is a STOP or INDETERMINATE reading, not a broken probe, so it must print. The optimistic column fails a merge only on map-independent rules, so a window that holds a docs-only merge (`53fb5cfd`'s holds `664520fe` and `53b90d91`) has a selectable optimistic merge unless the probe is broken. A tip that is not a commit, or a git object the run cannot read, leaves no row to trust: the run prints only the failed premise.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, which must exit 0;
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Expected to move: the `PROGRESS.md:<line>` references that P-3's added line shifts, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

Scope: the two new files and the two tracker hunks (plus the regenerated ledger pair). Properties:
- **(a) Read-only, objects only.** The probe opens no repository file and writes nothing; its only side effects are git subprocesses with the five commands of section 2, under `git -C <repo>`. No `open(`, `read_text`, `write_` or `Path.cwd` in the probe.
- **(b) Rules come from the selector.** The S1 columns call the shared functions named in section 2 and copy none of their logic. The only copied rules are the frozen AD-1270f tuples, which equal `git show 53fb5cfd:scripts/select_tests.py` lines 217-233 and 237-242.
- **(c) The map-dependent table is exact.** Each conservative-only reason matches one row of S1b section 2's table, plus the hub split: `hub`, `data-read-by-code`, a `.py` deleted or renamed inside `tests/`, an added `src/probos` `.py`, and a changed `tests/` `.py` that is not a test file. Everything else applies to both columns.
- **(d) The AD-1270f column reproduces `fallback_rate.py:50-70`.** That means the status letter, the new-side path only, the measured set of `src/probos/**.py` at the **tip**, and `tests/**.py` as relatable.
- **(e) Determinism.** Every printed collection is sorted; there is no timestamp, path, subject or environment-dependent text in the output; percentages and the gate use integers only.
- **(f) Premises.** 1 and 6 print alone; 2 to 5 print after the summary, in order; any failure omits the gate line and exits 2; all premises holding exits 0 whatever the reading. Premise 5 reads the optimistic column, and a test pins it: a window full in every conservative row with one optimistic row selectable exits 0 (round 1).
- **(g) Contents equal the selector's reading.** Blobs are decoded strictly as UTF-8 with universal newlines; an undecodable `.py` is `None` in the index and `code_findings(path, None, error)` for a changed file.
- **(h) Tests are hermetic.** Synthetic repositories under `tmp_path`, initialised with `--object-format=sha1`; fixed dates, `commit.gpgsign=false`, `core.autocrlf=false`; no network, no reads of the live repository's history. For the whole module, every git process (the in-process probe's `git -C` calls as well as `_git`'s) inherits no `GIT_*` variable and reads the module's own global and system configuration files (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`), never the user's or the machine's; those files hold hostile settings the overrides must defeat, and the environment is restored at module teardown (round 1). Residual (not verified): Git for Windows may also read `%PROGRAMDATA%\Git\config` when it exists; the explicit overrides cover the settings named in section 6, not every setting such a file could hold. Recorded, not repaired.
- **(i) Scope.** No change to `scripts/select_tests.py` or any file outside section 2's.

The consumers that must accept the change:
- the selector, whose `SELECTOR_SELF_PATTERNS` already names both files (`select_tests.py:309-310`), so a later change to either is `selector-self-change`;
- S1c, which edits `HUB_PATTERNS` and its alignment test when it deletes the hubs (S1b section 2, seam 6);
- Linux CI (`.github/workflows/ci.yml:47`, Python 3.12), which runs the synthetic-repository tests with git;
- the orchestrator's sha256 comparison (section 3, step 5).

## 11. What this does NOT change

- `scripts/select_tests.py` and its tests, `run_test_gate.py`, the receipt and its readers, `capture_map`, `MAP_VERSION`, `SELECTOR_VERSION`, `BLAST_RADIUS_PATTERNS` (hubs included), and the shadow ledger.
- The module docstring's promotion condition in `select_tests.py`. The selector stays advisory.
- S1c's rules (body-only, module-level, one hop, wide reach, smoke set, drift), S2's audit hook, S3a, S3b, S4 and S5.
- `logs/architect/inputs/fallback_rate.py` (outside the repository's tracked tree).
- Anything under `src/probos`, `config/` or `pyproject.toml`. No vessel restart.

## 12. Acceptance criteria

1. On the S1b1 commit, P-1 and P-2 create the two files; P-3 and P-4 each match once; the ledger regenerates with `--check` exit 0, `tests/test_ad1184_ad_ledger.py` passes, and the pair moved only as section 9 says.
2. The focused command passes; `tests/test_ad1391_selection_probe.py` collects 21.
3. S1b2-M1 to S1b2-M17 and S1b2-M19 to S1b2-M22 are killed as section 7 says (M18 retired; the campaign of record before review round 1). After round 1: M0 passes with 21, and S1b2-M23 to S1b2-M25 are killed; S1b2-M26 is killed where git reads `init.defaultObjectFormat` (recorded either way).
4. The real-tip run is reported in full with its exit code, wall time and sha256, and its header, AD-1270f line and AD-1270f reasons line read as section 3 says. The orchestrator's rerun on the frozen candidate gives the same sha256.
5. No file changes outside `scripts/selection_probe.py`, `tests/test_ad1391_selection_probe.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. No `.mutbak` file and no probe output is left in the worktree.
6. The Diff Reviewer's properties (a) to (i) hold.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `8deda6d9`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:scripts/select_tests.py HEAD:tests/test_ad1270f_impact_selector.py HEAD:PROGRESS.md HEAD:DECISIONS.md` | `8deda6d9...`, `d68daf91...`, `1ec6ab15...`, `e4baf4ee...`, `8d7d982c...`, `882da2ac...` |
| tracker line endings | `git ls-files --eol PROGRESS.md DECISIONS.md scripts/select_tests.py` | `i/lf w/crlf` for all three |
| the selector's imports, `yaml` | read `select_tests.py:118-137` | stdlib imports; `import yaml` at `:137` |
| `_load_gate_timing` pattern | read `:147-169` | `spec_from_file_location(name, path)`; cached-file check; `sys.modules.pop` on failure |
| `SELECTOR_VERSION` | read `:181` | `SELECTOR_VERSION = "ad-1391.1"` |
| hub patterns are the last five | read `:293-300` | `# Hub modules.` then `runtime.py`, `startup/*`, `types.py`, `*protocol*.py`, `*event*.py`, then `)` |
| self patterns name both new files | read `:304-313` | `"scripts/selection_probe.py",` `:309`; `"tests/test_ad1391_selection_probe.py",` `:310` |
| `ChangeEntry` fields | read `:504-511` | `status`, `raw_status`, `path`, `old_path` |
| `parse_name_status(output: str)` | read `:528-554` | `-z` field loop; `status` is the letter; sorted by path |
| `changed_paths(entries)` | read `:557-564` | both sides of a rename |
| `matches_any(path, patterns)` | read `:567-572` | `fnmatch.fnmatchcase`; first match or `None` |
| `code_findings(path, source, error="")` | read `:700-730` | `None` source fires every applicable rule; code rules skip `tests/` |
| `change_findings(entry)` | read `:733-751` | `.py` on either side; `D` and `R`/`C` |
| `is_test_file(path)` | read `:759-768` | `tests/` plus `test_*.py` or `*_test.py` |
| `PathNames`, `path_names(source)` | read `:771-810` | `None` on `SyntaxError`/`ValueError`; glob directory at `:804-809` |
| `NameIndex.namers`, `.unreadable()` | read `:813-851` | `unreadable()` lists `None` entries |
| `name_index(tracked, files)` | read `:854-865` | pure; owners by basename |
| `build_name_index` reads with `read_text` | read `:868-886` | `path_names(target.read_text(encoding="utf-8"))` at `:883` |
| `classify_data_path(path, index, data_readers)` | read `:905-963` | tests, then code (`index.unreadable()` included, `:934-943`), then `tests/`, then `data_readers is None`, then neutral |
| `data_paths(paths)` | read `:966-975` | not `.py`, not `BLAST_RADIUS_PATTERNS`, not `SELECTOR_SELF_PATTERNS` |
| `select()`'s per-path rules the probe mirrors | read `:1356-1427` | `change_findings` per entry; blast and self per path; `unknown-module` for `.py` not measured and not `tests/` (`:1380-1395`); `code_findings` for non-`D` `.py` (`:1397-1409`); rule 3 (`:1413-1427`) |
| `select()` reads with `read_text` | read `:1400-1402` | `source_path.read_text(encoding="utf-8")` |
| the selector decodes git output with `replace` | read `:401-421` | `encoding="utf-8", errors="replace"` |
| AD-1270f's patterns at the pinned tip | `git show 53fb5cfd...:scripts/select_tests.py \| grep -n -A 30 "^BLAST_RADIUS_PATTERNS"` | lines 217-233 (15 entries), 237-242 (4 entries) |
| `matches_any` unchanged since the tip | `git show 53fb5cfd...:scripts/select_tests.py \| grep -n -A 6 "^def matches_any"` | `:447-452`, same body |
| AD-1270f blob at the tip | `git rev-parse 53fb5cfd...:scripts/select_tests.py` | `63580e668094d1ca298e2455a2b1e08373ea4274` (as the orchestrator confirmed) |
| `.py` count at the tip | `git ls-tree -r --name-only 53fb5cfd... \| grep -c "\.py$"` | 3108 |
| `fallback_rate.py`'s rules | read `logs/architect/inputs/fallback_rate.py:36-71` | measured = tip `src/probos` `.py`; status letter `parts[0][0]`; new path `parts[-1]`; relatable = measured or `tests/**.py` |
| the orchestrator's figure | read `logs/architect/inputs/fallback-rate-53fb5cfd.txt:1-4` | 79 merges; 79 of 79 full; `{'unknown-module': 79, 'blast-radius': 30, 'change-deleted': 1}` |
| window size bound | sum of the `files=` column, `fallback-rate-53fb5cfd.txt:7-85` | 1,085 entries |
| docs-only merges in the window | `git diff --name-status -M 664520fe^1 664520fe`; same for `53b90d91` | `A docs/research/platos-key-representation-transfer-absorption.md`; `A prompts/ad-1302-s1-context-claim-currency.md` |
| a prompt merge also changes tests | `git diff --name-status -M 79986971^1 79986971` | 7 entries incl. `A prompts/bf-981-load-flake-premises.md` |
| code names every prompt | grep `["'](\./)?(docs\|prompts)/[^"'\n]*[*?\[]` in `*.py` | `scripts/ad_ceiling.py:108` `"prompts/ad-*.md filenames"`; `tests/test_ad1270f_impact_selector.py:835` (a literal whose glob directory is `GLOB = "prompts`, which names nothing) |
| that code reads prompts | grep in `*.py` | `scripts/ad_ceiling.py:68` `d = _REPO_ROOT / "prompts"` |
| the literal predates the window | `git blame -L 108,108 scripts/ad_ceiling.py` | `3242dd889`, 2026-08-29 |
| CI Python | grep `python-version` in `.github/workflows/ci.yml` | `:47` `'3.12'` |
| tracker anchors | grep -c in `*.md` for `S1b1, rules 3 and 4 for non-` and `the probe is pinned` | `PROGRESS.md:1` (line 5), `DECISIONS.md:1` (line 30) |
| test-file conventions | read `tests/test_ad1270f_impact_selector.py:16-46`, `:79-97` | path-loaded module fixture; `_git` and `_commit` with `-c user.name` |

**Each SEARCH occurs exactly once at the base:**
- P-3: `S1b1, rules 3 and 4 for non-` occurs once in `PROGRESS.md`, at line 5. The block is that one line.
- P-4: `the probe is pinned` occurs once in `DECISIONS.md`, at line 30. The block is that one line.
- P-1 and P-2 create new files (section 14).

**Round 1 amendment (2026-11-30, at the temporary base `2b14dffb`, with the candidate staged).** Line numbers below are the staged `scripts/selection_probe.py` (blob `0bee46fb...`, not changed by this amendment) and this base's `scripts/select_tests.py`.

| Claim | Command | Hit |
|---|---|---|
| premise 5's guard | read `selection_probe.py:521-527` | `:521` premise 4 on `row.conservative`; `:526` `if not any(not row.optimistic for row in rows):` |
| the gate's integers | read `:433-439` | `100 * conservative_full <= THRESHOLD_PERCENT * merges` PROCEED; `100 * optimistic_full > ...` STOP; else INDETERMINATE |
| optimistic skips `data-read-by-code` | read `:363-368` | `if optimistic and rule == "data-read-by-code": continue` |
| a `.py` outside `src/probos` and `tests/` is `unknown-module` in both columns | read `:351-360` | `else: reasons.add("unknown-module")` |
| AD-1270f's `unknown-module` for a non-measured, non-`tests/` path | read `:306-310` | `relatable = entry.path in measured or (...tests/...py)` |
| `S1_TIER_RULES` holds `data-read-by-code` | read `:116-118` | the four ids |
| `pr=#` and merge listing | read `:214-239` | `MERGE_PREFIX = "Merge pull request #"`, `pr` is the subject's next word |
| `classify_data_path`'s code branch | read `select_tests.py:911-969` | tests (`:929-939`), then non-test namers or unreadable: `data-read-by-code` (`:940-949`) |
| `data_paths` admits `data/settings.json` | read `select_tests.py:972-981`; planted row 8 (`data/settings.json`, same `loader.py` literal) reads `data-read-by-code` in the passing exact-rows test | not `.py`, matches neither tuple |
| code rules parse uncached | grep `ast\.parse` in `select_tests.py` | `:629`, `:658`, `:680` (site functions), `:795` (`path_names`); `code_findings` at `:706` |
| `GIT_CONFIG_GLOBAL` / `GIT_CONFIG_SYSTEM` | git-config(1), ENVIRONMENT | "Take the configuration from the given files instead from global or system-level configuration." |
| `--object-format` beats `init.defaultObjectFormat` | git-init(1), CONFIGURATION | "Both the command line option and the `GIT_DEFAULT_HASH` environment variable take precedence over this config." |
| `commit-tree` and `commit.gpgSign` | git-commit-tree(1), OPTIONS | names `--gpg-sign` and `--no-gpg-sign` only; no config named (so removing `-c commit.gpgsign=false` is not a campaign row) |
| no conftest touches `GIT_*` | grep `GIT_\|environ\|setenv\|delenv\|HOME` in `tests/conftest.py` | only `PROBOS_*`, `HF_HUB_OFFLINE`, `PYTHON_KEYRING_BACKEND` |
| the measured cost | the orchestrator's round 1 report | 221 git calls, 5,545 parses (3,525 + 2,020), 94.4 s reviewer, 93.4 s Builder |

## 14. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| the two files and this prompt do not exist yet | `ls scripts/selection_probe.py tests/test_ad1391_selection_probe.py prompts/ad-1391-s1b2-selection-probe.md` | all three "No such file" | yes |
| nothing references the probe except the selector's self patterns | grep `selection_probe\|ad1391_selection_probe` (excluding `logs/`) | `select_tests.py:309`, `:310` | yes |
| no tracked symlink (the probe parses blob bytes, the selector follows links) | `git ls-files -s \| grep -c "^120000"` | 0 | yes |
| no non-`.py` path under `src/probos/startup/` (deviation 8) | Glob `src/probos/startup/*[!y]` | none | yes |
| no literal names `docs/research` or globs `docs/` (so `664520fe`'s path is unnamed) | grep `["'](\./)?docs/research/?["']` and the glob grep above, in `*.py` | none; none under `docs/` | yes |
| no test file names a prompt path by glob | the glob grep above | only `ad_ceiling.py:108` (code) and the `GLOB = "prompts` literal | yes |
| no test-selection row in the reference-projects list | grep -i `test.selection\|testmon\|ekstazi\|RTS` in `docs/research/reference-projects.md` | one hit, `:83`, a speech-synthesis row (the substring is inside another word) | yes |

**Round 1 (2026-11-30):**

| Claim | Run | Found | Holds |
|---|---|---|---|
| before the amendment, no test had a window with every conservative row full and an optimistic row selectable | read P-2's three windows: planted (`EXPECTED`), premise six (1 merge, `src/probos/alpha.py`, conservative selectable), premises four and five (1 merge, `scripts/tool.py`, full in both) | planted has conservative-selectable rows 1, 7, 9, 13; the other two have no optimistic-selectable row with a full conservative column | yes: M23 had no killing test, as the reviewer said |
| the new tests read no live repository, no Windows path and no user configuration | read the two new tests and the fixture | repositories under `tmp_path`; config files under `tmp_path_factory`; `REPO_ROOT` only loads the probe (`PROBE`); no drive letter | yes |

**Not verified (no command was run):**
- that the amended tests pass, and that S1b2-M23 to S1b2-M26 die as section 7 says (drafting call, no pytest);
- that `git config --system` reads `GIT_CONFIG_SYSTEM`'s file on CI's git (documented above; the Builder's M0 run shows it locally);
- that the probe and its tests pass. There was no pytest, and no script was run;
- that every tracked `.py` at the window's merges parses under the venv's Python. The real-tip run's `unparsed .py files at tip` line and S1b1's step 2 measurement report it;
- the real reading and its timing;
- that `git commit-tree` honours `-c commit.gpgsign=false`. It is passed for safety, and the test needs no signature either way.

## 15. Prior Art and Blind Spots

Date used: 2026-11-30. The AD-1391 design consult and S1b's section 15 reviewed regression test selection (pytest-testmon, Ekstazi, GIBstazi, static RTS). `docs/research/reference-projects.md` has no test-selection row (section 14), so no row is overdue for this problem. One targeted search, on replaying history to evaluate selection:

- **Replaying historical builds to evaluate selection.** Zhao's Illinois thesis replays projects' historical Travis builds under RetestAll and three RTS tools, and measures time saved and agreement with the full run ([thesis](https://ideals.illinois.edu/items/107141/bitstreams/349388/data.pdf)). Google's CI study replays the historical sequence of test results to simulate selection, and reports that flaky tests distort such evaluations ([ICSE SEIP 2019](https://mpapad.github.io/publications/pdfs/ICSE-SEIP2019.pdf)). **Adopted in part:** the probe is the same kind of replay, over first-parent merges. It measures **selectability only** (how often the rules fall back to the full suite), not **safety** (whether a selection would have missed a failure), because safety needs a map and test runs for each past merge. Safety is measured later by S3a's serial pass and S4's nightly full run against the selector's shadow verdicts, and the flaky-test effect is BF-1030's flake record.
- **Fallback rate as a named metric.** The search found no study that reports "how often a selector falls back to the full suite" as such; the RTS literature measures safety, precision and time. Considered; nothing to adopt.

**Blind spots (named, not fixed here):**
1. **Selectability is not safety.** A merge the S1 columns call selectable might still have needed tests no map relates (blind spot 1 of S1b, reach through code). The probe bounds the fallback rate, not the miss rate.
2. **The window's merge mix.** 79 merges from one Captain's queue in three weeks. Most carry a prompt and tracker edits, so the conservative figure mostly measures how the repository records its work. A different mix (fewer prompts) reads differently; the reason table shows which rule dominates.
3. **Renames into or out of `tests/`.** `_inside_tests` keeps `change-renamed` in the optimistic column when only one side is under `tests/`, as S1c's narrowing will. No planted row covers it (section 7, M18 retired).
4. **Tip-relative AD-1270f measurement.** The AD-1270f column uses the tip's `src/probos` files as "measured", as `fallback_rate.py` did, so a module added and later deleted reads differently from what AD-1270f would have said at the time. The column reproduces the measurement on purpose; the S1 columns use each merge's own tree.
5. **A merge whose first parent is not main's previous state** (a force-push or an octopus merge) is still diffed against its first parent. None is expected on main's first-parent line; the `files=` counts match `fallback_rate.py`'s through `--expect-ad1270f`.
6. **An inherited repository-redirection variable** (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_OBJECT_DIRECTORY` and the like) makes the probe's `git -C <repo>` calls (`selection_probe.py:148-155`) read another repository and report a false premise failure. Injected-only (review round 1, finding 3); the tests strip such variables for themselves, and the probe's own fix goes on #1968's checklist for S1c or later, because any probe change reruns the whole campaign.

## 16. Review history (append-only)

- **Draft (2026-11-30).** Drafted by `claude-architect` (headless) at the temporary base `8deda6d9` (S1a and S1b1 applied). Builds S1b's section 2 design, with the deviations in section 2. Not run: pytest, the probe, the mutation rows, the real-tip run.
- **Rebased (2026-11-30, orchestrator).** S1a's first review found two defects in S1a and its prompt was amended in place (commit `434eb454`); S1b1's prompt was rebased on the amended S1a. The oracle applied this prompt's P-1 to P-4 to the amended S1a plus S1b1 (temporary commit `895fb0d1ad5160bc28f13c192af232a69b73528d`, tree `5bfceac5483846644946ffe37bbb10837214eca7`, never on a branch): both new files are created and both tracker SEARCHes occur exactly once; the final blobs are `scripts/selection_probe.py` `0bee46fbe83d...` (612 lines), `tests/test_ad1391_selection_probe.py` `6ac38ed0f866...` (396 lines), `PROGRESS.md` `010daff1ba0c...` and `DECISIONS.md` `f70070a9d38e...` (the oracle's JSON holds the full ids). The Base blobs and line citations in this prompt's header and sections 2, 13 and 14 refer to the earlier base. At the rebased base `scripts/select_tests.py` is `8172c4cd044e5a56eee12cbb1a13893ee28c3ee0` and `tests/test_ad1270f_impact_selector.py` `6dd48ea441d093504d416cbfed24ffb1ea56ac94` (S1a's `storage_code_sites` grew by 6 lines, so citations in `select_tests.py` after `:653` move by +6), `PROGRESS.md` `8d7d982c3d8030211fd49e496ca31f7ea694631b` and `DECISIONS.md` `882da2ac46275fe8f5d88ad52bdca7dbd8f5d3a1`. The probe calls `storage_code_sites` only through `code_findings`, which S1a's repair did not change in shape. The counts are unchanged (19 collected cases).
- **Built (2026-11-30, orchestrator).** Base temporary commit `2b14dffb` (main, the amended S1a, the S1b1 oracle result and this prompt). Both new files equal the oracle's blobs (`scripts/selection_probe.py` `0bee46fb...`, 612 lines; `tests/test_ad1391_selection_probe.py` `6ac38ed0...`, 396 lines); 19 collected; the campaign of record killed 21 of 21 rows (S1b2-M1 to S1b2-M17, S1b2-M19 to S1b2-M22). The real-tip run exits 0 and reads conservative 73/79, optimistic 47/79, INDETERMINATE (stdout sha256 `134310e4...`, identical on the orchestrator's rerun); 93.4 s.
- **Review round 1 (2026-11-30, Diff Reviewer gpt-6.1-sol): BLOCKED.** Two P2 findings, both new, neither a regression, and one injected-only finding:
  1. The synthetic repositories depended on the user's git configuration: with `init.defaultObjectFormat=sha256` the tip was 64 hex and the probe failed premise 1 (property (h)). `_git` stripped `GIT_*` but inherited global and system configuration, and the in-process probe's git calls inherited the test process's environment.
  2. No test pinned premise 5's corrected column: reverting `row.optimistic` to `row.conservative` at `selection_probe.py:526` failed no test, and a legitimate window (conservative all full, optimistic not) would then exit 2.
  3. Injected-only, not repaired here: an inherited `GIT_DIR` redirects the probe's git calls (section 15, blind spot 6; on #1968's checklist).

  The reviewer also measured the real window's cost: 221 git calls and 5,545 AST parses (3,525 name-index, 2,020 code-rule), 94.4 s; section 2's "about 4,200 parses" was wrong. Everything else held (sampled real merges agree with the rules and with `fallback_rate.py`; the frozen tuples equal the pinned selector's 15 and 4 patterns; strict UTF-8 and universal newlines; CLI bytes equal `run()`'s; no CR in staged blobs; ledger within its fields).
- **Amended after round 1 (2026-11-30, `claude-architect`, headless).** P-1, P-3, P-4 and every SEARCH are unchanged; the probe stays blob `0bee46fbe83deeeea78b1bba128a32c338440447`. P-2 changes:
  - a module-scoped autouse fixture, `hostile_git_configuration`, removes every inherited `GIT_*` variable and points `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_SYSTEM` at two files it writes, holding `init.defaultObjectFormat = sha256`, `commit.gpgsign = true` with a missing `gpg.program`, `log.showSignature = true`, `core.autocrlf = true` and a `probos.isolation` marker; `_git` now passes that environment (`dict(os.environ)`) instead of stripping `GIT_*` itself (which would strip the two variables); `_build` runs `git init -q --object-format=sha1`;
  - `test_premise_five_reads_the_optimistic_column`: two merges, conservative 2/2, optimistic 1/2, exit 0, INDETERMINATE, byte for byte (section 6);
  - `test_git_reads_only_the_modules_hostile_configuration`: reads the marker back through `--global` and `--system` and checks the inherited `GIT_*` set.

  Counts: 13 functions, 21 collected. New rows S1b2-M23 (premise 5 revert), -M24 and -M25 (isolation), -M26 (object format); rerun M0 and M23 to M26 only (section 7). Prose corrected: section 2's parse cost, sections 6, 7, 10 (f) and (h), 12, 13, 14 and 15. Not run: pytest, the new rows.
- **Rebased again (2026-11-30, orchestrator).** S1b1's first review found four defects; its prompt was amended in place (commit `11e739b606c05e67bfad89ba31e6f7ba6309e9ea`) and its code repaired (a literal that carries a newline anywhere is dropped before it is normalised; two added tests; two corrected statements). The oracle applied this prompt's P-1 to P-4 to the amended S1a plus the repaired S1b1 (temporary commit `d4e639a00e67beb87d15153055a0ed123f19be4b`, tree `a05f158053bab0b903f9702a7e389e58d1a81dd5`, never on a branch): both new files are created and both tracker SEARCHes occur exactly once. The probe stays `0bee46fbe83deeeea78b1bba128a32c338440447` (612 lines), the test file is `2ca1882c16007a5c50829ceff64e1daa792e7819` (479 lines), `PROGRESS.md` stays `010daff1ba0cc4988491efa7c2086b03f2e5cddf`, and `DECISIONS.md` becomes `42e37378200af647a62396ad8f75aace8c3e6aa1` (the earlier `f70070a9d38e...` sat over the unrepaired S1b1, whose `DECISIONS.md` was `882da2ac46275fe8f5d88ad52bdca7dbd8f5d3a1`). At the repaired base `scripts/select_tests.py` is `d37acb9a166b012140938cfe7f1632cf63f8e752` and `tests/test_ad1270f_impact_selector.py` `d65c32d6f87c9fee85bc5d18361c114f84d3d32a`; the S1b1 repair changed three lines of `scripts/select_tests.py` and added none, so every `select_tests.py:` citation in this prompt still points at the same line.
- **Rebuilt (2026-11-30, orchestrator).** The candidate over the repaired S1b1 (temporary base `d4e639a00e67beb87d15153055a0ed123f19be4b`; at the real S1b1 commit `12fa7e6c73c0349e7c3b88e378c73b7512eb6f82` the oracle gives the same four blobs). The Builder applied the five hunks of the amendment's delta to the test file only (blob `2ca1882c16007a5c50829ceff64e1daa792e7819`, 479 lines, 21 collected, 21 passed, also under an external `GIT_CONFIG_GLOBAL` holding `init.defaultObjectFormat = sha256`); the probe is untouched (`0bee46fbe83deeeea78b1bba128a32c338440447`). The orchestrator's focused check on the staged tree: 245 passed, 2 skipped (21 probe, 191 selector, 33 ledger). Delta campaign: S1b2-M0 21 passed; S1b2-M23, -M24, -M25 and -M26 all killed by the tests the rows name (M26 also fails six other tests on `PREMISE FAILED: tip <64 hex>`). Review round 2 (delta, Diff Reviewer gpt-6.1-sol): READY, no must-fix, size findings 0; it ran the real CLI with an inherited `GIT_DIR` (exit 2, `PREMISE FAILED: tip ... is not a commit`), which stays recorded and unrepaired (section 15, blind spot 6; #1968's checklist). It also noted that the committed tests do not assert the environment's restoration after the module (it holds; its own cross-module probe showed it). The real-tip run on the final tree (candidate probe, repaired selector) is byte-identical to the earlier ones: exit 0, sha256 `134310e4e11a012582bd3fd0536ae3892f8eaf76bddcbb9f694d36c5fdbe6cfc`, conservative 73/79 (92.4%), optimistic 47/79 (59.5%), INDETERMINATE: the S1b1 repair moved no real-tip figure (93 to 116 s on a loaded machine). As section 2 requires, the reason table went to the Architect (consult `s1c-reading`); its decisions are recorded on #1968 (comment `7280915042`).
