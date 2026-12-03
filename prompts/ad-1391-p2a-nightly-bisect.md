# AD-1391 P2a (#1968): the nightly bisect

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02. **Revised by:** the orchestrator, 2026-12-02 (one test assertion; see section 16).
**Revised by:** claude-architect, 2026-12-02 (P2a campaign survivor)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (amendment A2: the round-1 review's five findings; section 5, Section 8)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (amendment A17: S2b-F's 8-hour task limit; section 16)

**File in the repository:** `prompts/ad-1391-p2a-nightly-bisect.md`. The second slice of batch **B4a** of AD-1391 (S2b, then **P2a**, under one gate: the Architect's ruling of 2026-12-02, consult-next). P2a is closure-list row 3's missing piece (#1968 comment 7293813809: "the nightly ... bisects"; the Tests: "the nightly bisect finds a planted failing commit"). S5 stays in B5.
**Status:** ready to build after S2b is committed. **Owning issue:** #1968. Commit and PR text say `Refs #1968`, no `Closes` or `Fixes`. **Number:** none allocated (a slice of AD-1391; no new AD or BF is needed).
**Design this builds:** the design answer's decisions 2, 6 and 7 (#1968 comment 7269153503: "the automated bisect and the week report are part 2"; "P2a bisect" is its own slice; an escape is "a red night whose failing nodes were not in the culprit's selection", so P2b needs a named culprit), and the manual bisect of S4c (`docs/development/nightly-gate.md:104-160`), which this slice automates and keeps as the fall-back.
**Base:** `origin/main` `6b30f771c9f0f73b2c056ce3fa791ed83b01539f` plus S2b's commit (S2b's prompt is not drafted at this base; section 3 says how the two meet). Files: `scripts/nightly_bisect.py` (new), `scripts/nightly_gate.py`, `scripts/nightly_status.py`, `scripts/run_test_gate.py`, `docs/development/nightly-gate.md`, `tests/test_ad1391_nightly_bisect.py` (new), `tests/test_ad1391_nightly_bisect_scratch.py` (new), `tests/test_ad1391_nightly_launcher.py` (one line), `PROGRESS.md`, `DECISIONS.md`, and the AD ledger pair (regenerated).
**Estimated tests:** `tests/test_ad1391_nightly_bisect.py` 47 functions, **122 collected** (45 and 116 before amendment A2); `tests/test_ad1391_nightly_bisect_scratch.py` 3 functions, **4 collected**; the launcher file still 21.
**Line endings:** LF in new files; ASCII only. Existing files may be checked out with CRLF (this worktree's `docs/development/nightly-gate.md` is): every SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

A red night blocks every merge (`scripts/nightly_status.py:536-538`, `--check-merge` exits 3), and the only way out is "a revert of the culprit, or a fix gated full" (`nightly_status.py:480`). Nothing finds the culprit. `scripts/` holds no bisect (section 14), the S4 contract left it to this slice ("no bisect (P2a)", `prompts/ad-1391-s4-nightly-gate.md:155`), and the red procedure sends a person through eleven pasted PowerShell blocks at whatever hour the night went red (`docs/development/nightly-gate.md:92-160`). P2b's week report cannot count escapes without a named culprit (design decision 2).

## 2. Solution and decisions

**What triggers it.** The run stage records the night first (ledger, then `status.json`, under `nightly.lock`: `nightly_gate.py:722-738`), so the merge freeze holds before anything else happens. Then, only when the recorded verdict is `red`, `_run_stage` calls `bisect_after_red`. Nothing the bisect does changes the night's record or the stage's exit code: a fault in it is an `error` bisect record, or (if even that fails) a log line. `--stage bisect` runs one by hand: the newest red night, or explicit `--good`, `--bad` and `--nodeid` (the live acceptance uses these, so it never writes the real nightly ledger).

**Inputs, from the nightly ledger** (`nightly_bisect.choose_range`, pure). The red row is the named one or the newest red row; *bad* is its commit; *good* is the commit of the newest green row before it in ledger order (a green or re-vouched night: either names a commit that passed the full gate). The targets are its failed nodes that are not flake-listed; the files are their `tests/**.py` paths. Refusals, recorded with no run: no red row or no green row before it, or the same commit (`no-range`); no failed node or no test file (`no-targets`); every failed node flake-listed (`flake-listed`, the red procedure's step 1). Then git: the candidates are `git rev-list --first-parent --reverse good..bad`, accepted only when the line ends at *bad* and its first commit's first parent is *good* (otherwise `no-range`).

**Where it runs.** Its own worktree beside the nightly's: `bisect_worktree_for(worktree)`, `D:\ProbOS-worktrees\nightly-bisect` (the manual bisect keeps `D:\ProbOS-worktrees\bisect`). `claim_bisect_worktree` (amendment A2; `open_bisect_worktree` before it) refuses (`BisectRefused`, an `error` record) the main checkout (the git common directory's parent), the nightly worktree, any path inside the common directory, a directory that is not one of the repository's worktrees, and one whose common directory differs. A leftover registered one is removed with `git worktree remove --force` first; whether it belongs to this repository is asked from the nightly worktree (`git --git-dir=<path>/.git rev-parse --git-common-dir`: git reads a `.git` file named this way as the worktree's own, [setup.c `setup_explicit_git_dir` at v2.53.0](https://github.com/git/git/blob/v2.53.0/setup.c), "gitfile = (char*)read_gitfile(gitdirenv);"), so no git command runs in a leftover (amendment A2). `claim_bisect_worktree` makes every refusal check and removes the leftover; then `open_bisect_worktree` runs `git worktree add --detach <path> <red commit>`; each question is `git checkout --quiet --detach --force <commit>` there. Once every refusal check has passed the path is the bisect's own, before the add: a failed add may leave the worktree registered (git keeps a worktree whose post-checkout hook failed and still returns the failure: [builtin/worktree.c at v2.53.0.windows.1](https://github.com/git-for-windows/git/blob/v2.53.0.windows.1/builtin/worktree.c), "Hook failure does not warrant worktree deletion"). The `finally` then removes it whenever `git worktree list` names it, and **never** a refused path or one git does not list. Git words: `rev-parse` (once with `--git-dir`), `rev-list`, `worktree list|add|remove`, `checkout` (bisect worktree only), `ls-tree`; `SystemRunner.git` still refuses `push`, `remote`, `credential`, `config`. Nothing touches `D:\ProbOS`'s files, the nightly worktree, GitHub or `%LOCALAPPDATA%\ProbOS\data`.

**One answer** (`_Prober`, I/O; `nightly_bisect.classify_run`, pure). At a commit, the target files that exist there (`git ls-tree --name-only <commit> -- <files>`; none: *good* with no run, because a test that does not exist cannot fail) run as `python -m pytest <files> -q --rootdir=<bisect worktree> --junitxml=<archive>/NN-<sha12>.junit.xml -o <each of the wrapper's PYTEST_CONFIG_OVERRIDES>`. `-o addopts=` clears `-n 16 --dist=loadfile` (`pyproject.toml:196`), so the run is serial, as the manual bisect's `-n 0`. The environment is the wrapper's own (`run_test_gate.subprocess_env`: the bisect worktree's `src` first on `PYTHONPATH`, which wins over the venv's editable `D:\ProbOS\src` path entry, pytest's control variables removed), with `PROBOS_PYTHON` set to the interpreter that runs pytest, not the task's `pythonw.exe`. The verdict:

| pytest exit (`_pytest/config/__init__.py:107-117`) | JUnit shows a target failed (a `failure` or `error` child), or its file did not collect | Answer |
|---|---|---|
| 0, 5 | n/a | good |
| 1 | yes / no | bad / good (another test in those files failed) |
| 2 | yes / no | bad / unclear |
| 1 or 2 with no readable report; 3, 4, any other code; a timeout | n/a | unclear |

Exits 0 and 5 answer from the exit code alone: no test failed, or none was collected, so the report is not read (the Architect's ruling of 2026-12-02 on round 1's finding 4: the table stands; the docstring and property (e) are narrowed to it). The report is read only to tell which tests failed under 1 and 2, and those without a readable report are unclear.

A target is matched by the JUnit `(classname, name)` that pytest gives its node id (`junit_key`, the same steps as `_pytest/junitxml.py:447-455` and `:123-124`; a test pins it to that function). `--rootdir` keeps node ids relative to the worktree root when an ini file above the worktree would otherwise be the rootdir: pytest takes the directory of the nearest `pytest.ini`, `pyproject.toml`, `tox.ini` or `setup.cfg` at or above the files' common directory (`_pytest/config/findpaths.py:313-316`, `:181-199`), and only with none the common ancestor of the working directory and the files (`:326-330`), which is the worktree already. The scratch test plants a `pytest.ini` above its worktrees, so it fails without `--rootdir` (row P2a-M46).

**Host safety.** Each run holds the gate lock (the one the lanes' wrappers and the nightly take: `gate_lock_path`, `nightly_gate.py:313-319`) and starts only when the wrapper's own census (`run_test_gate.running_pytest_processes`) finds no other pytest; otherwise it releases the lock, sleeps 60 s and looks again. The census runs again after the run, still under the lock: a *bad* answer from a run that another pytest overlapped is asked once more, and a second contested *bad* is *unclear*. An *unclear* answer is asked once more; a second one stands. The lock is held for one run at a time, never across the search, so a lane's gate waits at most one run. The runs are diagnostic, never gate evidence (the Gate workers standing order: "A rerun of selected tests outside the wrapper, serial or parallel, stays diagnostic"). The record keeps the TEMP volume (`run_test_gate.temp_volume`, BF-1006's `_volume_of`).

**Time budget.** The deadline is the earlier of 2 h after the bisect begins (`BISECT_BUDGET`) and 5 h 30 min after the night began (`NIGHT_LIMIT`, inside the `-ExecutionTimeLimit` the task is registered with). No run starts with less than 60 s left, and a bisect waiting for the lock or the census stops at that floor without taking the lock; the time left is read again after the lock and the census (the census took 1.2 s on the Captain's host, round 1), and a run's timeout is `min(1200 s, time left)` at that reading (amendment A2); a run past it is ended with its process tree (`run_test_gate.terminate_process_tree`). Git, the worktree's removal and the record's write come after the last run and are outside this bound. Past the deadline the answer is `stopped`, and the record is `out-of-budget` with the commits still in doubt.

**The search** (`nightly_bisect.search`, pure, over an injected probe). The red commit first (`reproduce`: good means `not-reproduced`, a failure that does not reproduce serially, the red procedure's flake path); the green commit next (`baseline`: bad means `good-fails`, nothing between the nights caused it); then a binary search over the candidates, skipping a commit that gives no answer for its nearest unskipped neighbour (all skipped: `inconclusive`); then the culprit and the commit before it once more (`confirm`). A confirmation that contradicts is `unstable` (the culprit is a flake; none is named); one with no answer is `inconclusive`. Only when both repeat is the outcome `culprit`.

**Where the result goes.** `nightly_status.BisectRecord`, one line per bisect in `<state root>/bisect-ledger.jsonl` (append-only, validated whole before it is written and when it is read, like the nightly ledger: S4b1's rule). Its JUnit reports and console go to `<state root>/<YYYY-MM-DD>/bisect-<id>/`. The red-night report: `nightly_status.py` prints, under a red night, the newest bisect whose `red_run_id` is that night's, with the next step (`BISECT_NEXT`), the suspects when there is no culprit, or `none recorded for this night yet`. An unreadable bisect ledger is printed as such and never changes the exit code. The nightly record (`NightlyStatus`, 25 fields) does not change.

**Concurrency.** `bisect.lock` beside the record: two bisects never run at once (exit 4 for the second). The scheduled launcher holds `launch.lock` across its child (`nightly_gate.py:818-838`), so a `--now` night is refused while the bisect runs; the red procedure waits for the record first anyway.

**Decisions taken here (in the envelope; none widens authority or weakens a control):**
1. **Its own search, not `git bisect`.** `git bisect run` counts any exit code from 1 to 127 except 125 as bad ([git-bisect at v2.53.0](https://github.com/git/git/blob/v2.53.0/Documentation/git-bisect.adoc): "exit with a code between 1 and 127 (inclusive), except 125, if the current source code is bad/new"), so pytest's usage or internal error would answer "bad", and it keeps state in the repository. A pure function over the first-parent line is testable without git.
2. **Files, judged by the targets.** Running the node ids fails with a usage error wherever a test was added after the green night; running the files and reading the targets from JUnit does not.
3. **No worker-count retry.** The manual bisect's "run at the red night's worker count" (`nightly-gate.md:160`) stays manual: an xdist run would need the wrapper's tree guard, and a failure that only full-suite load shows does not reproduce on a few files either. `not-reproduced` sends the night to the flake path, which is where such a failure belongs.
4. **2 h budget.** About 3 + log2(n) runs of a few files; 2 h covers a contested host without holding the night past the task limit.

**Heavier designs rejected:**
- *A full gate per step* (about 42 minutes each at 8 workers): hours per bisect for a question a few files answer.
- *The bisect inside the night, before the record:* it would delay the merge freeze by up to 2 h.
- *A `bisect` field in `NightlyStatus`:* the record is written before the bisect and ledger lines are never rewritten; a schema change would invalidate every existing row (`validate_status` refuses a row that lacks a field, `nightly_status.py:257-259`).
- *Flake-aware Bayesian culprit finding* (section 15): built for thousands of breakages a day; one red night needs one repeat.
- *One shared lock helper for `_record_under_lock` and `_bisect_under_lock`:* their records, appenders and log lines differ; a callback-based helper is more code than the duplication.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On S2b's commit, check that every SEARCH block below matches exactly once **before applying any** (S2b changes `default_map_hook`'s body, which no P2a block names). A block that does not match once is a hard stop for the Architect. |
| 2 | Builder | Apply R-1 (`run_test_gate.py`), S-1 to S-5 (`nightly_status.py`), create B-1 (`nightly_bisect.py`), apply G-1 to G-9 (`nightly_gate.py`), D-1 to D-9 (the document), L-1 (the launcher test); create T-1 and T-2. Then amendment A2 (section 5, Section 8), in order: A2-B1, A2-G1 to A2-G4, A2-D1, A2-D2, A2-T1 to A2-T9. On the round-1 candidate (`59ebbac6`) only the A2 blocks are applied; each matches once there, and once after everything before it on S2b's commit. |
| 3 | Builder | Run the focused command (section 6). |
| 4 | Builder | Run the mutation campaign (section 7). |
| 5 | Builder | Apply C-1 and C-2, regenerate the AD ledger pair (section 9), `git diff --cached --stat`, commit with explicit paths: `AD-1391 P2a: the nightly bisect (Refs #1968)`. |
| 6 | Orchestrator | Consolidated focused check, Diff Reviewer (section 10), the live acceptance (section 8), then B4a's gate. |

## 4. Builder: may and may not

**May:** wrap lines; adjust comment, docstring and log wording keeping every fact; order the new tests; rename a local variable.

**May not:**
- run `nightly_gate.py` in any stage outside the tests; create `D:\ProbOS-worktrees\nightly-bisect` or any worktree; touch `%LOCALAPPDATA%` (`ProbOS-gate` or `ProbOS\data`); register or start a scheduled task;
- change a constant (`BISECT_BUDGET`, `NIGHT_LIMIT`, `BISECT_RUN_TIMEOUT`, `BISECT_MIN_RUN_SECONDS`, `POLL_SECONDS`), an outcome word, a git command or the pytest command;
- edit `tests/test_ad1391_nightly_gate.py`, `tests/test_ad1391_nightly_status.py`, `tests/test_run_test_gate.py`, any line of the launcher test except L-1, any standing order, `.github/`, `mkdocs.yml` or anything under `src/`;
- change `NightlyStatus`, `validate_status`, `classify_manifest`, the launcher, `wrapper_command` or any behaviour of `run_test_gate.py` beyond R-1's public names;
- commit a mutant or a `.mutbak`; stage with `git add -A`.

## 5. Implementation

### Section 1: the wrapper's public names (`scripts/run_test_gate.py`)

**R-1** (before `_parse_args`; the SEARCH is `run_test_gate.py:2364-2367`)

SEARCH:
```
    return exit_code


def _parse_args(arguments: Sequence[str] | None = None) -> argparse.Namespace:
```
REPLACE:
```
    return exit_code


# AD-1391 P2a (#1968): the nightly bisect runs the failing test files outside the wrapper, under the
# wrapper's own rules. These public names stand over the private ones, so a test that patches a
# private name governs both, and no caller reaches a private name across the module boundary.
PYTEST_CONFIG_OVERRIDES: tuple[str, ...] = _PYTEST_CONFIG_OVERRIDES


def subprocess_env(repo_root: Path) -> dict[str, str]:
    """The environment the wrapper gives a command in ``repo_root``: its ``src`` on ``PYTHONPATH``,
    pytest's control variables and ``PYTHONHOME`` removed, bytecode and the user site off."""
    return _subprocess_env(repo_root)


def running_pytest_processes() -> list[str]:
    """The admission check's census: every pytest process on the host but this one."""
    return _running_pytest_processes()


def temp_volume() -> str:
    """BF-1006: the volume of the TEMP directory a child process inherits."""
    return _volume_of(tempfile.gettempdir())


def terminate_process_tree(process: subprocess.Popen[Any]) -> None:
    """End ``process`` and every descendant, as the wrapper ends its own commands."""
    _terminate_process_tree(process)


def _parse_args(arguments: Sequence[str] | None = None) -> argparse.Namespace:
```

### Section 2: the bisect record and the red-night report (`scripts/nightly_status.py`)

**S-1** (the module docstring, `nightly_status.py:13-16`)

SEARCH:
```
* ``read_status``, ``read_ledger``, ``last_green`` and ``validate_status`` read them back.
* The command line prints the latest record. With ``--check-merge`` it exits 3 when the last
```
REPLACE:
```
* ``read_status``, ``read_ledger``, ``last_green`` and ``validate_status`` read them back.
* AD-1391 P2a: ``BisectRecord`` is the bisect that follows a red night, one line per bisect in
  ``bisect-ledger.jsonl`` beside the ledger (``append_bisect``, ``read_bisects``,
  ``validate_bisect``). Under a red night the command line also prints its newest bisect
  (``bisect_lines``); that never changes the exit code.
* The command line prints the latest record. With ``--check-merge`` it exits 3 when the last
```

**S-2** (`append_ledger`, `nightly_status.py:383-398`: the line writer is shared)

SEARCH:
```
def append_ledger(path: Path, status: NightlyStatus) -> None:
    """Append ``status`` as one line of the ledger, fsynced. Lines are never rewritten."""
    payload = _checked_payload(status)
    line = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
```
REPLACE:
```
def append_ledger(path: Path, status: NightlyStatus) -> None:
    """Append ``status`` as one line of the ledger, fsynced. Lines are never rewritten."""
    _append_line(path, _checked_payload(status))


def _append_line(path: Path, payload: Mapping[str, Any]) -> None:
    """Append ``payload`` as one JSON line, fsynced (both ledgers). Lines are never rewritten."""
    line = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
```

**S-3** (`read_ledger`, `nightly_status.py:419-422`: the row reader is shared)

SEARCH:
```
def read_ledger(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The valid rows in file order, and how many non-blank lines are not valid rows."""
    try:
```
REPLACE:
```
def read_ledger(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The valid rows in file order, and how many non-blank lines are not valid rows."""
    return _read_rows(path, validate_status)


def _read_rows(
    path: Path, validate: Callable[[object], list[str]]
) -> tuple[list[dict[str, Any]], int]:
    """A JSON-lines ledger's rows that ``validate`` passes, in file order, and how many non-blank
    lines it does not pass (both ledgers)."""
    try:
```

**S-4** (`nightly_status.py:435`, inside the moved body)

SEARCH:
```
        if validate_status(row):
            bad += 1
            continue
        rows.append(row)
```
REPLACE:
```
        if validate(row):
            bad += 1
            continue
        rows.append(row)
```

**S-5** (after `last_green`, `nightly_status.py:442-447`, and the red report in `main`, `:534-536`; two hunks)

SEARCH:
```
def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None
```
REPLACE:
```
def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None


# ---------------------------------------------------------------------------
# AD-1391 P2a (#1968): the bisect record
# ---------------------------------------------------------------------------

#: One line per bisect, beside the nightly ledger. ``nightly_gate.py`` appends it after a red night
#: (or a manual ``--stage bisect``); the command line prints the newest one of a red night.
BISECT_LEDGER_NAME = "bisect-ledger.jsonl"
BISECT_SCHEMA_VERSION = 1
BISECT_TRIGGERS: tuple[str, ...] = ("red-night", "manual")
#: ``nightly_bisect.py``'s OUTCOMES, PHASES and VERDICTS; a test pins the three pairs equal.
BISECT_OUTCOMES: tuple[str, ...] = (
    "culprit",
    "not-reproduced",
    "good-fails",
    "unstable",
    "inconclusive",
    "out-of-budget",
    "no-range",
    "no-targets",
    "flake-listed",
    "error",
)
BISECT_PHASES: tuple[str, ...] = ("reproduce", "baseline", "search", "confirm")
BISECT_VERDICTS: tuple[str, ...] = ("good", "bad", "unclear", "stopped")
BISECT_STEP_FIELDS: tuple[str, ...] = (
    "commit", "phase", "verdict", "exit_code", "seconds", "failed", "detail"
)
#: What each outcome asks of whoever reads the red night (the red procedure,
#: docs/development/nightly-gate.md).
BISECT_NEXT: dict[str, str] = {
    "culprit": "revert that merge by pull request, then run --now nights until one is green",
    "not-reproduced": "the failing tests passed serially at the red commit: run one --now night",
    "good-fails": (
        "they fail at the green night's commit too, so no merge between the nights caused it: "
        "run one --now night"
    ),
    "unstable": "an answer did not repeat (a flake): run one --now night",
    "flake-listed": "every failed node is flake-listed: run one --now night",
    "inconclusive": "commits gave no answer: the manual bisect over the suspects",
    "out-of-budget": "the time ran out: the manual bisect over the suspects",
    "no-range": "nothing to search between the nights: the manual bisect",
    "no-targets": "the red night names no failed test file: read its wrapper log, then the manual bisect",
    "error": "the bisect failed (nightly-gate.log): the manual bisect",
}


@dataclass(frozen=True)
class BisectRecord:
    """One bisect: which red night it answers, what it asked and what it found.

    ``culprit`` is named only when ``outcome`` is ``culprit``; ``suspects`` are the commits still in
    doubt otherwise. ``steps`` holds one object per answer (``BISECT_STEP_FIELDS``). ``detail`` says
    why the outcome; ``error`` holds a fault, or a bisect worktree that was not removed.
    """

    bisect_id: str
    trigger: str
    red_run_id: str | None
    outcome: str
    good: str | None
    bad: str | None
    culprit: str | None
    suspects: list[str]
    targets: list[str]
    files: list[str]
    steps: list[dict[str, Any]]
    started_at: str
    finished_at: str
    detail: str
    temp_volume: str | None
    error: str
    schema_version: int = BISECT_SCHEMA_VERSION

    def payload(self) -> dict[str, Any]:
        """The record as JSON-ready data."""
        return asdict(self)


BISECT_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(BisectRecord))


def _is_strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _step_problems(step: object) -> list[str]:
    """Every rule one step breaks."""
    if not (isinstance(step, dict) and set(step) == set(BISECT_STEP_FIELDS)):
        return [f"not an object of {', '.join(BISECT_STEP_FIELDS)}"]
    problems: list[str] = []
    if not _is_object_id(step["commit"]):
        problems.append("commit is not an object id")
    if step["phase"] not in BISECT_PHASES:
        problems.append(f"phase {step['phase']!r} is not one of {', '.join(BISECT_PHASES)}")
    if step["verdict"] not in BISECT_VERDICTS:
        problems.append(f"verdict {step['verdict']!r} is not one of {', '.join(BISECT_VERDICTS)}")
    if step["exit_code"] is not None and type(step["exit_code"]) is not int:
        problems.append("exit_code is not an exit code")
    if not _is_seconds(step["seconds"]):
        problems.append("seconds is not a number of seconds")
    if not _is_strings(step["failed"]):
        problems.append("failed is not a list of node ids")
    if not isinstance(step["detail"], str):
        problems.append("detail is not a string")
    return problems


def validate_bisect(payload: object) -> list[str]:
    """Every rule a bisect record breaks, one line each; [] when it is valid.

    As ``validate_status``: a record that lacks a field is refused on that alone, and every field
    must hold its type.
    """
    if not isinstance(payload, dict):
        return ["the bisect record is not a JSON object"]
    missing = [name for name in BISECT_FIELDS if name not in payload]
    if missing:
        return [f"the bisect record lacks {', '.join(missing)}"]
    problems: list[str] = []
    schema = payload["schema_version"]
    if type(schema) is not int or schema != BISECT_SCHEMA_VERSION:
        problems.append(f"schema_version is not {BISECT_SCHEMA_VERSION}")
    bisect_id = payload["bisect_id"]
    if not (isinstance(bisect_id, str) and _RUN_ID.fullmatch(bisect_id)):
        problems.append("bisect_id is not YYYYMMDD-HHMMSS")
    trigger = payload["trigger"]
    if trigger not in BISECT_TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(BISECT_TRIGGERS)}")
    red = payload["red_run_id"]
    if red is not None and not (isinstance(red, str) and _RUN_ID.fullmatch(red)):
        problems.append("red_run_id is not a run id")
    elif red is None and trigger == "red-night":
        problems.append("a red-night bisect names no red night")
    outcome = payload["outcome"]
    if outcome not in BISECT_OUTCOMES:
        problems.append(f"outcome {outcome!r} is not one of {', '.join(BISECT_OUTCOMES)}")
    for name in ("good", "bad", "culprit"):
        if payload[name] is not None and not _is_object_id(payload[name]):
            problems.append(f"{name} is not an object id")
    if (outcome == "culprit") != _is_object_id(payload["culprit"]):
        problems.append("culprit is named exactly when the outcome is culprit")
    for name in ("suspects", "targets", "files"):
        if not _is_strings(payload[name]):
            problems.append(f"{name} is not a list of strings")
    if _is_strings(payload["suspects"]) and not all(map(_is_object_id, payload["suspects"])):
        problems.append("suspects are not object ids")
    for name in ("started_at", "finished_at"):
        if _parse_time(payload[name]) is None:
            problems.append(f"{name} is not an ISO 8601 time with a zone")
    for name in ("detail", "error"):
        if not isinstance(payload[name], str):
            problems.append(f"{name} is not a string")
    volume = payload["temp_volume"]
    if volume is not None and not isinstance(volume, str):
        problems.append("temp_volume is not a string")
    steps = payload["steps"]
    if not isinstance(steps, list):
        problems.append("steps is not a list")
    else:
        for index, step in enumerate(steps):
            problems.extend(f"step {index}: {problem}" for problem in _step_problems(step))
    return problems


def append_bisect(path: Path, record: BisectRecord) -> None:
    """Append ``record`` as one line of the bisect ledger, fsynced; an invalid record is refused."""
    payload = record.payload()
    problems = validate_bisect(payload)
    if problems:
        raise ValueError("refusing an invalid bisect record: " + "; ".join(problems))
    _append_line(path, payload)


def read_bisects(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The bisect ledger's valid rows in file order, and how many non-blank lines are not."""
    return _read_rows(path, validate_bisect)


def bisect_lines(rows: Sequence[Mapping[str, Any]], run_id: str) -> list[str]:
    """The red-night report's lines for the red night ``run_id``: its newest bisect."""
    row = next((row for row in reversed(rows) if row.get("red_run_id") == run_id), None)
    if row is None:
        return [
            "  bisect: none recorded for this night yet "
            "(it runs after the night is recorded; see nightly-gate.log)"
        ]
    outcome = row["outcome"]
    head = f"  bisect {row['bisect_id']}: {outcome}"
    if outcome == "culprit":
        head += f" {row['culprit']}"
    lines = [
        f"{head} ({len(row['steps'])} answers)",
        f"  next: {BISECT_NEXT[outcome]} (the red procedure, docs/development/nightly-gate.md)",
    ]
    suspects = row["suspects"]
    if outcome != "culprit" and suspects:
        lines.append(f"  suspects: {len(suspects)}")
        lines.extend(f"  SUSPECT {commit}" for commit in suspects[:_LISTED_NODES])
        if len(suspects) > _LISTED_NODES:
            lines.append(f"  ... and {len(suspects) - _LISTED_NODES} more")
    if row["error"]:
        lines.append(f"  bisect error: {row['error']}")
    return lines


def _bisect_report(root: Path, run_id: str) -> list[str]:
    """A red night's bisect lines; an unreadable bisect ledger is reported, never fatal."""
    try:
        rows, _unreadable = read_bisects(root / BISECT_LEDGER_NAME)
    except OSError as exc:  # log-and-degrade: the merge check reads status.json, not this ledger
        return [f"  bisect: the bisect ledger is unreadable: {exc}"]
    return bisect_lines(rows, run_id)
```

SEARCH (second hunk, `main`):
```
    for line in describe(payload, now=now or datetime.now(timezone.utc)):
        _say(line)
    if args.check_merge and payload["verdict"] == "red":
```
REPLACE:
```
    for line in describe(payload, now=now or datetime.now(timezone.utc)):
        _say(line)
    if payload["verdict"] == "red":
        for line in _bisect_report(root, payload["run_id"]):
            _say(line)
    if args.check_merge and payload["verdict"] == "red":
```

### Section 3: the search (`scripts/nightly_bisect.py`, new, LF)

**B-1**

```
"""AD-1391 P2a (#1968): the nightly bisect's search, as pure functions.

After a red night, ``scripts/nightly_gate.py`` asks which merge on main's first-parent line first
made the red night's failing tests fail. This module holds what needs no process, file or clock:
the range and the targets from the nightly ledger's rows (``choose_range``), the test files to run
(``target_files``), what one run answered from pytest's exit code and its JUnit report
(``classify_run``), and the search over an injected probe (``search``). ``nightly_gate.py`` owns
the worktree, the gate lock, the runs and the record. Standard library only.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

#: What a bisect can find; ``nightly_status.BISECT_OUTCOMES`` holds the same words (a test pins it).
OUTCOMES: tuple[str, ...] = (
    "culprit",
    "not-reproduced",
    "good-fails",
    "unstable",
    "inconclusive",
    "out-of-budget",
    "no-range",
    "no-targets",
    "flake-listed",
    "error",
)
#: Why a commit was asked: the red commit, the green commit, the search, the repeat.
PHASES: tuple[str, ...] = ("reproduce", "baseline", "search", "confirm")
#: What a commit answered; ``stopped`` is the time budget, not an answer.
VERDICTS: tuple[str, ...] = ("good", "bad", "unclear", "stopped")
#: The pytest exit codes the search reads (``_pytest/config/__init__.py:107-117``, pytest 9.0.3):
#: all passed, tests failed, interrupted (a collection error gives it), nothing collected.
EXIT_OK = 0
EXIT_FAILED = 1
EXIT_INTERRUPTED = 2
EXIT_NO_TESTS = 5
_TEST_FILE = re.compile(r"tests/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.py")


@dataclass(frozen=True)
class Answer:
    """What one probe of a commit answered; ``exit_code`` None: no run, or a timeout."""

    verdict: str
    exit_code: int | None = None
    seconds: float = 0.0
    failed: tuple[str, ...] = ()
    detail: str = ""


@dataclass(frozen=True)
class Step:
    """One question the search asked."""

    commit: str
    phase: str
    answer: Answer


@dataclass(frozen=True)
class Plan:
    """A bisect to run: ``good`` passed a green night, ``bad`` is the red night's commit."""

    red_run_id: str | None
    good: str
    bad: str
    targets: tuple[str, ...]


@dataclass(frozen=True)
class Refusal:
    """Why no bisect runs: ``outcome`` is ``no-range``, ``no-targets`` or ``flake-listed``."""

    outcome: str
    detail: str
    red_run_id: str | None = None
    good: str | None = None
    bad: str | None = None
    targets: tuple[str, ...] = ()


@dataclass(frozen=True)
class Result:
    """What the search found; ``culprit`` only for the ``culprit`` outcome."""

    outcome: str
    culprit: str | None
    suspects: tuple[str, ...]
    steps: tuple[Step, ...]
    detail: str


def target_files(nodeids: Sequence[str]) -> list[str]:
    """The test files of ``nodeids``, each once, in first-seen order.

    Only a repository-relative ``tests/**.py`` path counts: an absolute path, a backslash, a
    ``.`` or ``..`` part, or a path outside ``tests/`` is dropped.
    """
    files: list[str] = []
    for nodeid in nodeids:
        path = nodeid.split("::", 1)[0]
        parts = set(path.split("/"))
        if _TEST_FILE.fullmatch(path) and not parts & {".", ".."} and path not in files:
            files.append(path)
    return files


def junit_key(nodeid: str) -> tuple[str, str]:
    """The ``(classname, name)`` pytest's JUnit report gives ``nodeid``.

    The steps of pytest's ``mangle_test_address`` (``_pytest/junitxml.py:447-455``, pytest 9.0.3),
    joined as its ``record_testreport`` joins them (``:123-124``); a test pins it to that function.
    """
    path, bracket, params = nodeid.partition("[")
    names = path.split("::")
    names[0] = re.sub(r"\.py$", "", names[0].replace("/", "."))
    names[-1] += bracket + params
    return ".".join(names[:-1]), names[-1]


def junit_failures(report: bytes, targets: Sequence[str]) -> list[str] | None:
    """The targets the report shows failed, in ``targets``' order; None when it cannot be parsed.

    A testcase failed when it has a ``failure`` or ``error`` child. A target whose file did not
    collect (its file's own testcase failed) counts as failed.
    """
    try:
        root = ET.fromstring(report)
    except (ET.ParseError, ValueError):
        return None
    failed = {
        (case.get("classname", ""), case.get("name", ""))
        for case in root.iter("testcase")
        if any(child.tag in ("failure", "error") for child in case)
    }
    return [
        nodeid
        for nodeid in targets
        if junit_key(nodeid) in failed or junit_key(nodeid.split("::", 1)[0]) in failed
    ]


def classify_run(
    exit_code: int | None, report: bytes | None, targets: Sequence[str]
) -> tuple[str, tuple[str, ...], str]:
    """One run's verdict, the targets it shows failed, and why.

    0 (all passed) and 5 (nothing collected) are good. 1 (tests failed) and 2 (interrupted, which
    a collection error gives) are bad when the report shows a target, or its file, failed; 1
    without one is good (another test in those files failed) and 2 without one is unclear. Any
    other code, a timeout (None) or a missing or unreadable report is unclear: a host fault never
    answers.
    """
    if exit_code in (EXIT_OK, EXIT_NO_TESTS):
        return "good", (), f"pytest exited {exit_code}"
    if exit_code in (EXIT_FAILED, EXIT_INTERRUPTED):
        failed = junit_failures(report, targets) if report is not None else None
        if failed is None:
            return "unclear", (), f"pytest exited {exit_code} and left no readable JUnit report"
        if failed:
            return "bad", tuple(failed), f"pytest exited {exit_code}; {len(failed)} target(s) failed"
        if exit_code == EXIT_FAILED:
            return "good", (), "pytest exited 1, but no target failed"
        return "unclear", (), "pytest exited 2 and no target failed"
    if exit_code is None:
        return "unclear", (), "the run timed out"
    return "unclear", (), f"pytest exited {exit_code}"


def choose_range(rows: Sequence[Mapping[str, Any]], red_run_id: str | None = None) -> Plan | Refusal:
    """The bisect a red night asks for, from the nightly ledger's valid rows in file order.

    The red row is the one whose ``run_id`` is ``red_run_id``, or the newest red row. ``bad`` is its
    commit and ``good`` the commit of the newest green row before it; the targets are its failed
    nodes that are not flake-listed.
    """
    index = None
    for position in range(len(rows) - 1, -1, -1):
        row = rows[position]
        if row.get("verdict") == "red" and red_run_id in (None, row.get("run_id")):
            index = position
            break
    if index is None:
        return Refusal("no-range", "the ledger holds no such red night", red_run_id=red_run_id)
    red = rows[index]
    run_id, bad = red.get("run_id"), red.get("commit")
    failed = red.get("failed_nodeids") or []
    if not failed:
        return Refusal("no-targets", "the red night names no failed node", red_run_id=run_id, bad=bad)
    listed = set(red.get("flake_listed") or [])
    targets = tuple(node for node in failed if node not in listed)
    if not targets:
        return Refusal(
            "flake-listed",
            "every failed node of the red night is flake-listed",
            red_run_id=run_id,
            bad=bad,
            targets=tuple(failed),
        )
    good = None
    for position in range(index - 1, -1, -1):
        if rows[position].get("verdict") == "green":
            good = rows[position].get("commit")
            break
    if good is None:
        return Refusal(
            "no-range", "no green night came before the red one", red_run_id=run_id, bad=bad,
            targets=targets,
        )
    if good == bad:
        return Refusal(
            "no-range", "the red night's commit had a green night before it", red_run_id=run_id,
            good=good, bad=bad, targets=targets,
        )
    return Plan(run_id, good, bad, targets)


def _next_index(low: int, high: int, skipped: set[int]) -> int | None:
    """The middle of (low, high), or the nearest index to it not skipped; None when none is left."""
    middle = (low + high) // 2
    for distance in range(high - low):
        for index in (middle - distance, middle + distance):
            if low < index < high and index not in skipped:
                return index
    return None


def search(good: str, candidates: Sequence[str], probe: Callable[[str, str], Answer]) -> Result:
    """The first commit of ``candidates`` at which the targets fail.

    ``candidates`` is main's first-parent line after ``good``, oldest first, ending at the red
    commit. The red commit is asked first (``reproduce``) and ``good`` second (``baseline``); then
    a binary search that skips a commit giving no answer; then the culprit and the commit before it
    are asked once more (``confirm``), so a culprit whose answers do not repeat is ``unstable`` and
    never named. A ``stopped`` answer ends the search with the commits still in doubt.
    """
    steps: list[Step] = []

    def ask(commit: str, phase: str) -> Answer:
        answer = probe(commit, phase)
        steps.append(Step(commit, phase, answer))
        return answer

    def end(outcome: str, suspects: Sequence[str], detail: str, culprit: str | None = None) -> Result:
        return Result(outcome, culprit, tuple(suspects), tuple(steps), detail)

    if not candidates:
        return end("no-range", (), "no commit between the green night and the red one")
    first = ask(candidates[-1], "reproduce")
    if first.verdict == "stopped":
        return end("out-of-budget", candidates, first.detail)
    if first.verdict == "good":
        return end("not-reproduced", (), "the targets passed at the red commit")
    if first.verdict == "unclear":
        return end("inconclusive", candidates, f"the red commit gave no answer: {first.detail}")
    base = ask(good, "baseline")
    if base.verdict == "stopped":
        return end("out-of-budget", candidates, base.detail)
    if base.verdict == "bad":
        return end("good-fails", (), "the targets fail at the green night's commit too")
    if base.verdict == "unclear":
        return end("inconclusive", candidates, f"the green commit gave no answer: {base.detail}")
    low, high = -1, len(candidates) - 1
    skipped: set[int] = set()
    while high - low > 1:
        index = _next_index(low, high, skipped)
        if index is None:
            return end(
                "inconclusive", candidates[low + 1 : high + 1],
                "every commit left in the range gave no answer",
            )
        answer = ask(candidates[index], "search")
        if answer.verdict == "stopped":
            return end("out-of-budget", candidates[low + 1 : high + 1], answer.detail)
        if answer.verdict == "bad":
            high = index
        elif answer.verdict == "good":
            low = index
        else:
            skipped.add(index)
    culprit = candidates[high]
    parent = good if low < 0 else candidates[low]
    for commit, expected in ((culprit, "bad"), (parent, "good")):
        answer = ask(commit, "confirm")
        if answer.verdict == "stopped":
            return end("out-of-budget", (culprit,), answer.detail)
        if answer.verdict == "unclear":
            return end("inconclusive", (culprit,), f"a confirmation gave no answer: {answer.detail}")
        if answer.verdict != expected:
            return end("unstable", (culprit,), f"{commit[:12]} answered {answer.verdict} on its second run")
    return end("culprit", (culprit,), "", culprit=culprit)
```

### Section 4: the bisect stage (`scripts/nightly_gate.py`)

**G-1** (the module docstring, `nightly_gate.py:24-26`)

SEARCH:
```
error night.

The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
```
REPLACE:
```
error night.

AD-1391 P2a: after a red night is recorded, the run stage runs its bisect (``run_bisect``). In its
own worktree beside the nightly's, created at the red commit and removed at the end, it asks
commits on main's first-parent line between the last green night and the red one whether the red
night's failing tests fail there, running their files serially, one run at a time under the gate
lock while no other pytest runs, and appends what it found to ``bisect-ledger.jsonl``
(``nightly_status.py``). The search itself is ``nightly_bisect.py``; ``--stage bisect`` runs one by
hand. The bisect never changes the night's record or the stage's exit code.

The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
```

**G-2** (`nightly_gate.py:75`)

SEARCH:
```
ns = _load("_nightly_gate_status", _SCRIPTS / "nightly_status.py")
```
REPLACE:
```
ns = _load("_nightly_gate_status", _SCRIPTS / "nightly_status.py")
#: AD-1391 P2a: the bisect's search, pure functions.
nb = _load("_nightly_gate_bisect", _SCRIPTS / "nightly_bisect.py")
```

**G-3** (`nightly_gate.py:109-110`)

SEARCH:
```
_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
```
REPLACE:
```
_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
#: AD-1391 P2a: the bisect starts no run after the earlier of ``BISECT_BUDGET`` after it begins and
#: ``NIGHT_LIMIT`` after its night began (inside the ExecutionTimeLimit the task
#: is registered with, docs/development/nightly-gate.md). A run is ended at ``BISECT_RUN_TIMEOUT``
#: or at that deadline, and none starts with less than ``BISECT_MIN_RUN_SECONDS`` left.
BISECT_BUDGET = timedelta(hours=2)
NIGHT_LIMIT = timedelta(hours=5, minutes=30)
BISECT_RUN_TIMEOUT = 1200.0
BISECT_MIN_RUN_SECONDS = 60.0
#: The bisect's own lock beside the record (two bisects never run at once), and the console file
#: in each bisect's archive directory.
BISECT_LOCK_NAME = "bisect.lock"
BISECT_LOG_NAME = "bisect.log"
```

**G-4** (`NightlyRunner`, `nightly_gate.py:139-141`)

SEARCH:
```
    def sleep(self, seconds: float) -> None:
        """Wait."""
        ...
```
REPLACE:
```
    def sleep(self, seconds: float) -> None:
        """Wait."""
        ...

    def gate_lock(self, lock_path: Path) -> contextlib.AbstractContextManager[Any]:
        """AD-1391 P2a: the gate lock, held for a ``with`` block; ``RuntimeError`` on entry when held."""
        ...

    def pytest_processes(self) -> list[str]:
        """AD-1391 P2a: the other pytest processes on the host (the wrapper's admission census)."""
        ...

    def run_pytest(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str], log: Path, timeout: float
    ) -> int | None:
        """AD-1391 P2a: run ``argv`` in ``cwd`` with ``env``, output appended to ``log``: its exit
        code, or None when it ran past ``timeout`` seconds (its process tree is then ended)."""
        ...
```

**G-5** (`SystemRunner`, `nightly_gate.py:240-241`)

SEARCH:
```
    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)
```
REPLACE:
```
    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def gate_lock(self, lock_path: Path) -> contextlib.AbstractContextManager[Any]:
        return _gate_module().GateLock(lock_path)

    def pytest_processes(self) -> list[str]:
        return _gate_module().running_pytest_processes()

    def run_pytest(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str], log: Path, timeout: float
    ) -> int | None:
        log.parent.mkdir(parents=True, exist_ok=True)
        group: dict[str, Any] = {}
        if os.name == "nt":
            group["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | _NO_WINDOW
        else:
            group["start_new_session"] = True
        with log.open("ab") as handle:
            process = subprocess.Popen(
                list(argv),
                cwd=cwd,
                env=dict(env),
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                **group,
            )
            try:
                return process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                _gate_module().terminate_process_tree(process)
                return None
```
(The process-group choice is the wrapper's own, `run_test_gate.py:619-622` and `:1014-1017`.)

**G-6** (`_run_stage` and the bisect, `nightly_gate.py:741-746`)

SEARCH:
```
def _run_stage(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> int:
    """The run stage: one night, recorded under ``nightly.lock``."""
    return _record_under_lock(options.state_root, lambda: run_night(options, runner, hook))


class LaunchRefused(RuntimeError):
```
REPLACE:
```
def _run_stage(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> int:
    """The run stage: one night, recorded under ``nightly.lock``; then, after a recorded red night,
    its bisect (AD-1391 P2a), which never changes the exit code: the night is recorded already."""
    recorded: list[ns.NightlyStatus] = []

    def night() -> ns.NightlyStatus:
        status = run_night(options, runner, hook)
        recorded.append(status)
        return status

    code = _record_under_lock(options.state_root, night)
    if code == EXIT_RECORDED and recorded and recorded[0].verdict == "red":
        try:
            bisect_after_red(options, runner, recorded[0])
        except Exception:  # log-and-degrade: the red night is recorded and blocks merges already
            LOG.exception("the bisect after night %s failed", recorded[0].run_id)
    return code


# ---------------------------------------------------------------------------
# AD-1391 P2a: the bisect
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BisectOptions:
    """One bisect's inputs.

    ``worktree`` is a worktree of the repository where git runs (the nightly's);
    ``bisect_worktree`` is created at the red commit, checked out at each commit asked and
    removed; ``deadline`` (UTC) is when the bisect stops starting runs. ``good``, ``bad`` and
    ``nodeids`` are a manual run's explicit inputs; otherwise the ledger's red night decides.
    """

    state_root: Path
    worktree: Path
    bisect_worktree: Path
    python: Path
    trigger: str
    deadline: datetime
    red_run_id: str | None = None
    good: str | None = None
    bad: str | None = None
    nodeids: tuple[str, ...] = ()


class BisectRefused(RuntimeError):
    """A bisect worktree path the bisect may not use; recorded as an ``error`` bisect."""


def bisect_worktree_for(worktree: Path) -> Path:
    """The bisect's worktree beside ``worktree``: ``D:\\ProbOS-worktrees\\nightly-bisect``."""
    return worktree.with_name(f"{worktree.name}-bisect")


def bisect_command(python: Path, worktree: Path, files: Sequence[str], junit: Path) -> list[str]:
    """One run of the target files: serial (``addopts`` cleared, so no ``-n``), the wrapper's
    collection settings, node ids relative to ``worktree``, and the JUnit report it is read from."""
    command = [
        str(python), "-m", "pytest", *files, "-q", f"--rootdir={worktree}", f"--junitxml={junit}",
    ]
    for override in _gate_module().PYTEST_CONFIG_OVERRIDES:
        command += ["-o", override]
    return command


def bisect_environment(worktree: Path, python: Path) -> dict[str, str]:
    """The wrapper's environment for ``worktree`` (its ``src`` first on ``PYTHONPATH``, pytest's
    control variables removed), with ``PROBOS_PYTHON`` the interpreter that runs pytest."""
    env = _gate_module().subprocess_env(worktree)
    env["PROBOS_PYTHON"] = str(python)
    return env


def _same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(str(left.resolve())) == os.path.normcase(str(right.resolve()))


def open_bisect_worktree(runner: NightlyRunner, options: BisectOptions, commit: str) -> None:
    """Create the bisect worktree detached at ``commit``, removing a leftover one first.

    ``BisectRefused`` before any change: the main checkout (the git common directory's parent),
    the nightly worktree, a path inside the git common directory, a directory that is not one of
    the repository's worktrees, or a worktree of another repository.
    """
    path, worktree = options.bisect_worktree, options.worktree
    lock = gate_lock_path(runner, worktree)
    common = lock.parent
    if (
        _same_path(path, worktree)
        or _same_path(path, common.parent)
        or path.resolve().is_relative_to(common)
    ):
        raise BisectRefused(f"the bisect may not use {path}")
    listed = _registered(runner.git(worktree, ["worktree", "list", "--porcelain"]), path)
    if path.exists():
        if not listed:
            raise BisectRefused(f"{path} exists but is not a worktree of this repository")
        if not _same_path(gate_lock_path(runner, path), lock):
            raise BisectRefused(f"{path} is a checkout of another repository")
    if listed:
        runner.git(worktree, ["worktree", "remove", "--force", str(path)])
    runner.git(worktree, ["worktree", "add", "--detach", str(path), commit])


def close_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> str:
    """Remove the bisect worktree: "" or why not (the next bisect removes a leftover one first)."""
    try:
        runner.git(
            options.worktree, ["worktree", "remove", "--force", str(options.bisect_worktree)]
        )
    except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded in the bisect's error
        LOG.warning("the bisect worktree was not removed: %s", exc)
        return f"the bisect worktree was not removed: {exc}"
    return ""


def _commit(runner: NightlyRunner, worktree: Path, name: str | None) -> str:
    """``name`` as a full commit id; ``ValueError`` for a missing or option-like name."""
    if not name or name.startswith("-"):
        raise ValueError(f"not a commit name: {name!r}")
    resolved = runner.git(
        worktree, ["rev-parse", "--verify", "--quiet", f"{name}^{{commit}}"]
    ).strip()
    if not _OBJECT_ID.fullmatch(resolved):
        raise ValueError(f"not a commit: {name!r}")
    return resolved


def bisect_plan(options: BisectOptions, runner: NightlyRunner) -> Any:
    """The bisect to run (``nightly_bisect.Plan``) or why none runs (``Refusal``): from a manual
    run's explicit inputs, or from the nightly ledger's red night."""
    if options.good is not None or options.bad is not None or options.nodeids:
        good = _commit(runner, options.worktree, options.good)
        bad = _commit(runner, options.worktree, options.bad)
        if good == bad:
            return nb.Refusal(
                "no-range", "the good and bad commits are the same", good=good, bad=bad,
                targets=tuple(options.nodeids),
            )
        return nb.Plan(None, good, bad, tuple(options.nodeids))
    rows, unreadable = ns.read_ledger(options.state_root / ns.LEDGER_NAME)
    if unreadable:
        LOG.warning("the ledger has %d unreadable line(s); they are skipped", unreadable)
    return nb.choose_range(rows, options.red_run_id)


def candidates_between(
    runner: NightlyRunner, worktree: Path, good: str, bad: str
) -> list[str] | None:
    """Main's first-parent commits after ``good`` up to ``bad``, oldest first; None unless the line
    ends at ``bad`` and its first commit's first parent is ``good``."""
    line = runner.git(
        worktree, ["rev-list", "--first-parent", "--reverse", f"{good}..{bad}"]
    ).split()
    if not line or line[-1] != bad:
        return None
    try:
        parent = runner.git(worktree, ["rev-parse", "--verify", f"{line[0]}^1"]).strip()
    except RuntimeError:  # a root commit has no first parent: good is not on the line
        return None
    return line if parent == good else None


class _Prober:
    """Answers ``nightly_bisect.search``'s question for one commit: does a target fail there?

    It checks the commit out in the bisect worktree and runs the target files present there,
    holding the gate lock and only while no other pytest runs, within the deadline. An unclear
    answer is asked once more, and so is a bad one from a run another pytest overlapped; a second
    contested bad is unclear. A host fault never answers.
    """

    def __init__(
        self,
        runner: NightlyRunner,
        options: BisectOptions,
        archive: Path,
        files: Sequence[str],
        targets: Sequence[str],
    ) -> None:
        self.runner = runner
        self.options = options
        self.archive = archive
        self.files = list(files)
        self.targets = tuple(targets)
        self.lock_path = gate_lock_path(runner, options.worktree)
        self.runs = 0

    def __call__(self, commit: str, phase: str) -> Any:
        answer, contested = self._attempt(commit)
        if answer.verdict == "unclear" or (answer.verdict == "bad" and contested):
            LOG.info("bisect %s %s: %s; asking again", phase, commit[:12], answer.detail)
            answer, contested = self._attempt(commit)
            if answer.verdict == "bad" and contested:
                answer = nb.Answer(
                    "unclear", answer.exit_code, answer.seconds, answer.failed,
                    "another pytest ran beside both runs that failed",
                )
        LOG.info("bisect %s %s: %s (%s)", phase, commit[:12], answer.verdict, answer.detail)
        return answer

    def _attempt(self, commit: str) -> tuple[Any, bool]:
        runner, path = self.runner, self.options.bisect_worktree
        runner.git(path, ["checkout", "--quiet", "--detach", "--force", commit])
        listed = set(runner.git(path, ["ls-tree", "--name-only", commit, "--", *self.files]).splitlines())
        present = [name for name in self.files if name in listed]
        if not present:
            return nb.Answer("good", detail="no target file exists at this commit"), False
        while True:
            remaining = (self.options.deadline - runner.now()).total_seconds()
            if remaining < BISECT_MIN_RUN_SECONDS:
                return nb.Answer("stopped", detail="the bisect's time budget ran out"), False
            with contextlib.ExitStack() as stack:
                try:
                    stack.enter_context(runner.gate_lock(self.lock_path))
                except RuntimeError as exc:
                    LOG.info("the bisect waits for the gate lock: %s", exc)
                else:
                    others = runner.pytest_processes()
                    if not others:
                        return self._run(commit, present, min(BISECT_RUN_TIMEOUT, remaining))
                    LOG.info("the bisect waits: another pytest is running: %s", others[0][:200])
            runner.sleep(POLL_SECONDS)

    def _run(self, commit: str, present: Sequence[str], timeout: float) -> tuple[Any, bool]:
        runner, options = self.runner, self.options
        self.runs += 1
        junit = self.archive / f"{self.runs:02d}-{commit[:12]}.junit.xml"
        started = runner.now()
        code = runner.run_pytest(
            bisect_command(options.python, options.bisect_worktree, present, junit),
            options.bisect_worktree,
            bisect_environment(options.bisect_worktree, options.python),
            self.archive / BISECT_LOG_NAME,
            timeout,
        )
        seconds = _seconds(started, runner.now())
        contested = bool(runner.pytest_processes())
        report = junit.read_bytes() if junit.is_file() else None
        verdict, failed, detail = nb.classify_run(code, report, self.targets)
        return nb.Answer(verdict, code, seconds, failed, detail), contested


def _step_payload(step: Any) -> dict[str, Any]:
    answer = step.answer
    return {
        "commit": step.commit,
        "phase": step.phase,
        "verdict": answer.verdict,
        "exit_code": answer.exit_code,
        "seconds": answer.seconds,
        "failed": list(answer.failed),
        "detail": answer.detail,
    }


def _temp_volume() -> str | None:
    try:
        return _gate_module().temp_volume()
    except OSError:  # log-and-degrade: the volume is a note in the record, not its evidence
        LOG.exception("the TEMP volume could not be read")
        return None


def run_bisect(options: BisectOptions, runner: NightlyRunner) -> ns.BisectRecord:
    """One bisect's record. A fault is an ``error`` bisect, never a missing one. The bisect worktree
    is removed on every path after it was created, and never when it was refused."""
    started = runner.now()
    bisect_id = started.strftime("%Y%m%d-%H%M%S")
    archive = options.state_root / started.strftime("%Y-%m-%d") / f"bisect-{bisect_id}"
    values: dict[str, Any] = {
        "bisect_id": bisect_id,
        "trigger": options.trigger,
        "red_run_id": options.red_run_id,
        "outcome": "error",
        "good": None,
        "bad": None,
        "culprit": None,
        "suspects": [],
        "targets": [],
        "files": [],
        "steps": [],
        "started_at": started.isoformat(),
        "detail": "",
        "temp_volume": _temp_volume(),
        "error": "",
    }
    opened = False
    try:
        plan = bisect_plan(options, runner)
        values.update(
            red_run_id=plan.red_run_id, good=plan.good, bad=plan.bad, targets=list(plan.targets)
        )
        if isinstance(plan, nb.Refusal):
            values.update(outcome=plan.outcome, detail=plan.detail)
        else:
            files = nb.target_files(plan.targets)
            values["files"] = files
            line = candidates_between(runner, options.worktree, plan.good, plan.bad)
            if not files:
                values.update(outcome="no-targets", detail="no failed node is in a tests/ .py file")
            elif line is None:
                values.update(
                    outcome="no-range",
                    detail="the green night's commit is not on the red commit's first-parent line",
                )
            else:
                open_bisect_worktree(runner, options, plan.bad)
                opened = True
                result = nb.search(
                    plan.good, line, _Prober(runner, options, archive, files, plan.targets)
                )
                values.update(
                    outcome=result.outcome,
                    culprit=result.culprit,
                    suspects=list(result.suspects),
                    steps=[_step_payload(step) for step in result.steps],
                    detail=result.detail,
                )
    except Exception as exc:  # log-and-degrade: a fault is an error bisect, never a missing one
        LOG.exception("bisect %s failed", bisect_id)
        values.update(
            outcome="error", culprit=None, suspects=[], steps=[],
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        if opened:
            removal = close_bisect_worktree(runner, options)
            if removal:
                values["error"] = f"{values['error']}; {removal}" if values["error"] else removal
    values["finished_at"] = runner.now().isoformat()
    return ns.BisectRecord(**values)


def _bisect_under_lock(state_root: Path, bisect: Callable[[], ns.BisectRecord]) -> int:
    """Run a bisect and append its record while holding ``bisect.lock``: the exit code."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(state_root / BISECT_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another bisect holds %s: %s", BISECT_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            record = bisect()
            ns.append_bisect(state_root / ns.BISECT_LEDGER_NAME, record)
        except Exception:  # propagate, at the top: logged with its traceback, exit 6
            LOG.exception("the bisect could not be recorded")
            return EXIT_RECORD_FAILED
    LOG.info("bisect %s: %s %s", record.bisect_id, record.outcome, record.culprit or "")
    return EXIT_RECORDED


def bisect_after_red(options: NightOptions, runner: NightlyRunner, status: ns.NightlyStatus) -> int:
    """The bisect a recorded red night starts: its exit code, which the run stage only logs."""
    night_started = datetime.fromisoformat(status.started_at)
    deadline = min(runner.now() + BISECT_BUDGET, night_started + NIGHT_LIMIT)
    bisect = BisectOptions(
        state_root=options.state_root,
        worktree=options.worktree,
        bisect_worktree=bisect_worktree_for(options.worktree),
        python=options.python,
        trigger="red-night",
        deadline=deadline.astimezone(timezone.utc),
        red_run_id=status.run_id,
    )
    code = _bisect_under_lock(options.state_root, lambda: run_bisect(bisect, runner))
    if code != EXIT_RECORDED:
        LOG.warning("the bisect after night %s exited %d", status.run_id, code)
    return code


def _bisect_arguments(args: argparse.Namespace) -> bool:
    """Whether any of ``--stage bisect``'s own options was given."""
    return any(
        value is not None for value in (args.good, args.bad, args.nodeid, args.bisect_worktree)
    )


def _bisect_stage(options: NightOptions, args: argparse.Namespace, runner: NightlyRunner) -> int:
    """``--stage bisect``: one bisect by hand, of the newest red night or of explicit inputs."""
    explicit = (args.good, args.bad, args.nodeid)
    if any(explicit) and not all(explicit):
        LOG.error("--good, --bad and --nodeid go together")
        return EXIT_USAGE
    bisect = BisectOptions(
        state_root=options.state_root,
        worktree=options.worktree,
        bisect_worktree=args.bisect_worktree or bisect_worktree_for(options.worktree),
        python=options.python,
        trigger="manual",
        deadline=(runner.now() + BISECT_BUDGET).astimezone(timezone.utc),
        good=args.good,
        bad=args.bad,
        nodeids=tuple(args.nodeid or ()),
    )
    return _bisect_under_lock(options.state_root, lambda: run_bisect(bisect, runner))


class LaunchRefused(RuntimeError):
```

**G-7** (`_parser`, `nightly_gate.py:874-879`; the `default="launch",` line is S4c-M7's and stays)

SEARCH:
```
        choices=("launch", "run"),
        default="launch",
        help="launch: update the nightly worktree, then run its copy; run: one night in this worktree",
```
REPLACE:
```
        choices=("launch", "run", "bisect"),
        default="launch",
        help=(
            "launch: update the nightly worktree, then run its copy; run: one night in this "
            "worktree; bisect: one bisect of the newest red night, or of --good, --bad, --nodeid"
        ),
```

**G-8** (`nightly_gate.py:900`)

SEARCH:
```
    when = parser.add_mutually_exclusive_group()
```
REPLACE:
```
    parser.add_argument(
        "--bisect-worktree",
        type=_path_argument,
        help="--stage bisect: its worktree (default: the --worktree path with -bisect added)",
    )
    parser.add_argument("--good", help="--stage bisect: a commit the targets pass at")
    parser.add_argument("--bad", help="--stage bisect: a later commit they fail at")
    parser.add_argument(
        "--nodeid", action="append", help="--stage bisect: a failing test's node id (repeatable)"
    )
    when = parser.add_mutually_exclusive_group()
```

**G-9** (`main`'s dispatch, `nightly_gate.py:946-949`; the `if args.stage == "run":` line is S4c-M9's and stays)

SEARCH:
```
        active = runner or SystemRunner()
        if args.stage == "run":
            return _run_stage(options, active, hook or default_map_hook())
        return _launch_stage(options, args.repo, active)
```
REPLACE:
```
        active = runner or SystemRunner()
        if args.stage != "bisect" and _bisect_arguments(args):
            LOG.error("--good, --bad, --nodeid and --bisect-worktree belong to --stage bisect")
            return EXIT_USAGE
        if args.stage == "bisect":
            return _bisect_stage(options, args, active)
        if args.stage == "run":
            return _run_stage(options, active, hook or default_map_hook())
        return _launch_stage(options, args.repo, active)
```

### Section 5: the document (`docs/development/nightly-gate.md`)

Replacement rule (the Architect's ruling of 2026-12-02 on C2b): in the text this slice writes or edits, a sentence about another project's behaviour (git, pytest, Task Scheduler, PowerShell) is deleted or cut to the conclusion this repository depends on, with a pinned citation. D-8 deletes the pytest paraphrase from the manual bisect, D-7 and D-9 pin the two git sentences, and D-5 pins the editable-install sentence to the venv's own file and drops the PowerShell-variable aside. D-1 to D-9 do not touch *Registering the task*. The removed "the venv's editable install points at" clause was checked by reading the `.pth` file (section 13).

**D-1** (line 3: the contracts)

SEARCH:
```
Once a night the canonical gate runs unselected on main, with its serial `process_timing` pass, and records a verdict that every merge can check. This page is the Captain's: how to register the task, what each night does, where everything is, and what to do when a night is red. Design: #1968; contracts `prompts/ad-1391-s4-nightly-gate.md`, `prompts/ad-1391-s4b-nightly-run-stage.md`, `prompts/ad-1391-s4c-nightly-launcher.md`.
```
REPLACE:
```
Once a night the canonical gate runs unselected on main, with its serial `process_timing` pass, and records a verdict that every merge can check. This page is the Captain's: how to register the task, what each night does, where everything is, and what to do when a night is red. Design: #1968; contracts `prompts/ad-1391-s4-nightly-gate.md`, `prompts/ad-1391-s4b-nightly-run-stage.md`, `prompts/ad-1391-s4c-nightly-launcher.md`, `prompts/ad-1391-p2a-nightly-bisect.md` (the bisect).
```

**D-2** (line 9: what runs)

SEARCH:
```
3. It records `green`, `red`, `error` or `skipped` (the lock was never free) in `status.json` and appends the same record to `nightly-ledger.jsonl`. A green night keeps a copy of its receipt, manifest, JUnit report and collection artefact.
```
REPLACE:
```
3. It records `green`, `red`, `error` or `skipped` (the lock was never free) in `status.json` and appends the same record to `nightly-ledger.jsonl`. A green night keeps a copy of its receipt, manifest, JUnit report and collection artefact.
4. After a **red** night is recorded, the **bisect** looks for the merge that made its failing tests fail (*The automated bisect*, below). The night's record and the merge check never wait for it.
```

**D-3** (line 29: where everything is)

SEARCH:
```
| The two nightly locks | `launch.lock` (the launcher) and `nightly.lock` (the run stage), beside the record |
```
REPLACE:
```
| The two nightly locks | `launch.lock` (the launcher) and `nightly.lock` (the run stage), beside the record |
| The bisect's record | `%LOCALAPPDATA%\ProbOS-gate\nightly\bisect-ledger.jsonl`, one line per bisect; each bisect's JUnit reports and console in `<YYYY-MM-DD>\bisect-<id>\` beside the night's archive |
| The bisect's worktree and lock | `D:\ProbOS-worktrees\nightly-bisect` (created for each bisect, removed after it) and `bisect.lock` beside the record |
```

**D-4** (the red procedure, lines 99-102; step 1 at line 98 stays)

SEARCH:
```
2. Otherwise run the failing files serially at the red commit: blocks 1 and 2 of the bisect below make a worktree there and run them. This run is diagnostic only: it is never gate evidence, and a serial pass is not yet a flake. If they pass serially, clean up (bisect block 5) and run one `--now` night, the canonical full gate. If that night is green on the red night's tree (main has not moved: the same `tree` in both records), the pair is flake evidence: `D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\gate_flake_record.py --check` lists it, reading the nightly worktree's `logs\gates`. Write the record from a branch lane, never in the nightly worktree (a change there stops the next night): `scripts/gate_flake_record.py --write --gates-dir D:\ProbOS-worktrees\nightly\logs\gates`; the Architect classifies the entry and it lands by pull request (the Flake record standing order). If the `--now` night is red again, go to step 3 and bisect at its worker count.
3. If they fail serially, bisect (below), revert the culprit by pull request through the normal workflow, then run `--now` until a night is green.
4. If two bisect attempts find no culprit, or the revert conflicts, the freeze holds: work goes on on branches without merges, and the Captain is told.
5. Two skipped nights in a row, two error nights in a row, or a `STALE` line: tell the Captain. None of them blocks a merge.
```
REPLACE:
```
2. Otherwise read the bisect lines the status command prints under the red night (*The automated bisect*, below). Until the bisect has recorded they read `none recorded for this night yet`; it ends at most 2 hours after the night is recorded, and the launcher refuses a `--now` night (exit 4) while it runs.
   - `culprit`: revert that merge by pull request through the normal workflow, then run `--now` until a night is green.
   - `not-reproduced`, `good-fails` or `unstable`: run one `--now` night, the canonical full gate. If that night is green on the red night's tree (main has not moved: the same `tree` in both records), the pair is flake evidence: `D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\gate_flake_record.py --check` lists it, reading the nightly worktree's `logs\gates`. Write the record from a branch lane, never in the nightly worktree (a change there stops the next night): `scripts/gate_flake_record.py --write --gates-dir D:\ProbOS-worktrees\nightly\logs\gates`; the Architect classifies the entry and it lands by pull request (the Flake record standing order). If the `--now` night is red again, its own bisect runs: read it as this step says.
   - Any other outcome: the manual bisect (below), over the suspects the status command lists when it lists any.
3. If two bisects find no culprit, or the revert conflicts, the freeze holds: work goes on on branches without merges, and the Captain is told.
4. Two skipped nights in a row, two error nights in a row, or a `STALE` line: tell the Captain. None of them blocks a merge.
```

**D-5** (the automated bisect, before the manual one; lines 104-106)

SEARCH:
```
## The manual bisect

Bisect in a worktree of its own, never in the nightly's. Run the blocks below in one PowerShell window, in order: they share its variables. Every pytest command runs with `PYTHONPATH` set to the bisect worktree's `src`, because the venv's editable install points at `D:\ProbOS\src`: without it, pytest would import the main checkout's `probos`, not the commit under test. Block 5 restores `PYTHONPATH`.
```
REPLACE:
```
## The automated bisect

After the run stage records a red night, it bisects (AD-1391 P2a). The red night is recorded first, so `--check-merge` blocks before the bisect starts, and nothing the bisect does changes the night's record or the task's exit code.

1. **Inputs, from the ledger.** The red night's commit is *bad*; the commit of the newest green night before it is *good*; the targets are the red night's failed nodes that are not flake-listed, and the files that hold them.
2. **Where.** Its own worktree, `D:\ProbOS-worktrees\nightly-bisect`, created detached at the red commit, checked out at each commit it asks and removed at the end (a leftover one is removed first). It never runs in `D:\ProbOS` or in the nightly worktree, and never pushes.
3. **One answer.** At a commit it runs the target files that exist there, serially, with `python -m pytest`, the gate's collection settings and `PYTHONPATH` set to the bisect worktree's `src`, holding the gate lock and only while no other pytest process runs (otherwise it waits 60 seconds and looks again). A target that fails, or whose file does not collect, answers *bad*; a run in which none fails answers *good*, and so does a commit where no target file exists yet; a timeout, a crash or any other pytest exit is no answer. No answer is asked once more, then the commit is skipped; a *bad* answer from a run that another pytest overlapped is asked once more too. These runs are diagnostic, never gate evidence.
4. **The search.** The red commit first (does the failure reproduce serially?), the green commit next (does it pass there?), then a binary search over main's first-parent merges between them, then the culprit and the merge before it once more each.
5. **Time.** It starts no run later than 2 hours after it began or 5 h 30 min after the night began, which keeps a scheduled night inside the task's limit (step 3 of *Registering the task*); one run is stopped after 20 minutes.
6. **The record.** One line per bisect in `bisect-ledger.jsonl`; the status command prints the newest one under the red night, with what to do next.

| Outcome | Means | Next (the red procedure) |
|---|---|---|
| `culprit` | that merge answered *bad* twice and the merge before it *good* twice | revert it |
| `not-reproduced` | the targets passed serially at the red commit | one `--now` night |
| `good-fails` | they fail at the green commit too | one `--now` night |
| `unstable` | an answer did not repeat | one `--now` night |
| `flake-listed` | every failed node is flake-listed | one `--now` night (step 1) |
| `inconclusive`, `out-of-budget` | commits gave no answer, or the time ran out; the suspects are listed | the manual bisect |
| `no-range`, `no-targets`, `error` | nothing to search, or the bisect failed (`nightly-gate.log`) | the manual bisect |

To run it again by hand, on the newest red night (`--good`, `--bad` and one or more `--nodeid` name other inputs; a second bisect is refused while one runs):

~~~powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py --stage bisect
~~~

## The manual bisect

Use it when the automated bisect's outcome calls for it (the table above). Bisect in a worktree of its own, never in the nightly's. Run the blocks below in one PowerShell window, in order. Every pytest command runs with `PYTHONPATH` set to the bisect worktree's `src`, because the venv's editable install puts `D:\ProbOS\src` on the path (`D:\ProbOS\.venv\Lib\site-packages\__editable__.probos-0.1.0.pth`, line 1) and the main checkout's `probos` is not the commit under test. Block 5 restores `PYTHONPATH`.
```

**D-6** (line 123)

SEARCH:
```
**2. A worktree at the red commit, and the serial check** (the red procedure's step 2):
```
REPLACE:
```
**2. A worktree at the red commit, and the serial check** (the automated bisect's first question, asked by hand):
```

**D-7** (line 142: pinned)

SEARCH:
```
**4. One step.** Paste this block, read git's answer, and paste it again until git prints `... is the first bad commit`:
```
REPLACE:
```
**4. One step.** Paste this block, read git's answer, and paste it again until git names the first bad commit ([git-bisect](https://git-scm.com/docs/git-bisect)):
```

D-7 stays as built; amendment A2's A2-D2 replaces its floating link with the one pinned at git's v2.53.0 tag (round 1, finding 5).

**D-8** (line 149: the pytest paraphrase deleted)

SEARCH:
```
Exit 0 answers `good` and exit 1 `bad`. Any other code gives no answer: 4 usually means a failing file does not exist yet at that commit (answer `git bisect skip`); otherwise read pytest's output and answer by hand. About 4 steps cover 12 merges.
```
REPLACE:
```
Exit 0 answers `good` and exit 1 `bad`. Any other code gives no answer: read pytest's output, then answer by hand or with `git bisect skip`. About 4 steps cover 12 merges.
```

**D-9** (line 160: the red procedure's renumbered step, and the version pinned)

SEARCH:
```
If the files do not fail serially at the red commit, run blocks 2 and 4 with the red night's worker count (its manifest's `collection_totals.workers`; `-n 8` as registered) in place of `-n 0`. If neither reproduces, the failure is not reproducible and step 4 of the red procedure applies. `--first-parent` needs git 2.29 or later.
```
REPLACE:
```
If the files do not fail serially at the red commit, run blocks 2 and 4 with the red night's worker count (its manifest's `collection_totals.workers`; `-n 8` as registered) in place of `-n 0`. If neither reproduces, the failure is not reproducible and step 3 of the red procedure applies. Block 3's `--first-parent` needs git 2.29 or later ([release notes](https://github.com/git/git/blob/v2.29.0/Documentation/RelNotes/2.29.0.txt)).
```

### Section 6 (code): the launcher test's block count (`tests/test_ad1391_nightly_launcher.py:414`)

**L-1** (a `?raw`-style source scan: it pins the document's PowerShell block count; D-5 adds the twelfth block, so the count changes, with the reason inline)

SEARCH:
```
    assert len(blocks) == 11, len(blocks)
```
REPLACE:
```
    # AD-1391 P2a (#1968): the twelfth block runs the automated bisect by hand.
    assert len(blocks) == 12, len(blocks)
```

### Section 7 (code): the tests

**T-1** (`tests/test_ad1391_nightly_bisect.py`, new, LF)

```
"""AD-1391 P2a (#1968): the nightly bisect.

``scripts/nightly_bisect.py`` (the search and the classification, pure), ``scripts/nightly_gate.py``
(``--stage bisect``, the bisect after a red night, its worktree, lock, census and budget) and
``scripts/nightly_status.py`` (the bisect record and the red-night report). The I/O runs on a fake
runner: it records every call, refuses any path outside tmp_path and any git word the nightly never
sends, answers git from a planted first-parent line and pytest from a planted culprit, and its
sleep moves its own clock. ``test_ad1391_nightly_bisect_scratch.py`` runs real git and pytest.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import math
import re
import shutil
import sys
import tempfile
from collections.abc import Iterator, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from _pytest.junitxml import mangle_test_address

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_gate.py"
BISECT_SCRIPT = REPO_ROOT / "scripts" / "nightly_bisect.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
DOC = REPO_ROOT / "docs" / "development" / "nightly-gate.md"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = _load("ad1391_p2a_nightly_gate", SCRIPT)
ns = ng.ns
nb = ng.nb

GOOD = "1" * 40
LINE = [str(digit) * 40 for digit in range(2, 10)]  # main's first-parent line after GOOD
TARGET = "tests/test_a.py::TestA::test_one[x-1]"
OTHER = "tests/test_a.py::test_other"
FILE = "tests/test_a.py"
SUB = "tests/sub/test_b.py"
START = datetime(2026, 12, 2, 1, 0, tzinfo=timezone(timedelta(hours=-7)))
RED_ID = "20261202-010000"
GREEN_ID = "20261201-010000"


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """``run_test_gate.py`` under its own name, so no other module's copy moves."""
    name = "ad1391_p2a_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


def _junit(failed: Sequence[str] = (), passed: Sequence[str] = (), kind: str = "failure") -> bytes:
    """A JUnit report as pytest writes one: classname and name by pytest's own mangling."""
    cases = []
    for nodeid, child in [*((node, kind) for node in failed), *((node, None) for node in passed)]:
        names = mangle_test_address(nodeid)
        body = f'<{child} message="m">trace</{child}>' if child else ""
        cases.append(
            f'<testcase classname="{".".join(names[:-1])}" name="{names[-1]}" time="0.1">'
            f"{body}</testcase>"
        )
    return (
        '<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest">'
        + "".join(cases)
        + "</testsuite></testsuites>"
    ).encode("utf-8")


def _night(verdict: str, run_id: str, commit: str, **changes: Any) -> Any:
    """A valid nightly record."""
    green = verdict == "green"
    values: dict[str, Any] = {
        "run_id": run_id, "trigger": "scheduled", "verdict": verdict,
        "started_at": "2026-12-02T01:00:00-07:00", "finished_at": "2026-12-02T01:40:00-07:00",
        "duration_seconds": 2400.0, "lock_wait_seconds": 0.0, "commit": commit, "tree": "b" * 40,
        "gate_ran": True, "vouched_from": None, "label": f"nightly-{run_id}",
        "wrapper_exit_code": 0 if green else 1, "pytest_exit_code": 0 if green else 1,
        "gate_seconds": 1800.0, "failed_nodeids": [] if green else [TARGET], "flake_listed": [],
        "receipt": f"x/nightly-{run_id}.receipt.json" if green else None,
        "receipt_sha256": "c" * 64 if green else None, "manifest": None, "map": ns.NOT_BUILT,
        "consecutive_skipped": 0, "consecutive_error": 0, "error": "",
    }
    values.update(changes)
    return ns.NightlyStatus(**values)


def _seed(state: Path, *rows: Any) -> None:
    for row in rows:
        ns.append_ledger(state / ns.LEDGER_NAME, row)


def _step(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "commit": LINE[3], "phase": "search", "verdict": "bad", "exit_code": 1, "seconds": 12.5,
        "failed": [TARGET], "detail": "pytest exited 1; 1 target(s) failed",
    }
    values.update(changes)
    return values


def _record(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "bisect_id": "20261202-054000", "trigger": "red-night", "red_run_id": RED_ID,
        "outcome": "culprit", "good": GOOD, "bad": LINE[-1], "culprit": LINE[3],
        "suspects": [LINE[3]], "targets": [TARGET], "files": [FILE], "steps": [_step()],
        "started_at": "2026-12-02T05:40:00-07:00", "finished_at": "2026-12-02T05:52:00-07:00",
        "detail": "", "temp_volume": "G:", "error": "",
    }
    values.update(changes)
    return ns.BisectRecord(**values)


# ---------------------------------------------------------------------------
# The search and the classification (pure)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "nodeid", [TARGET, OTHER, FILE, "tests/sub/test_b.py::test_c[a::b]", "tests/test_d.py::TestD::test_e"]
)
def test_junit_key_is_pytests_own_mangling(nodeid: str) -> None:
    names = mangle_test_address(nodeid)
    assert nb.junit_key(nodeid) == (".".join(names[:-1]), names[-1])


def test_target_files_keep_each_test_file_once_in_order() -> None:
    nodeids = [
        TARGET, f"{SUB}::test_c", OTHER, "tests/../x.py::t", "tests/./test_e.py::t",
        "C:/abs/tests/test_f.py::t", "tests\\test_g.py::t", "src/probos/x.py::t",
        "tests/test_h.txt::t", "tests/test_i.py",
    ]
    assert nb.target_files(nodeids) == [FILE, SUB, "tests/test_i.py"]


CLASSIFY = [
    pytest.param(0, None, "good", (), id="passed"),
    pytest.param(5, None, "good", (), id="nothing-collected"),
    pytest.param(1, _junit([TARGET], [OTHER]), "bad", (TARGET,), id="target-failed"),
    pytest.param(1, _junit([TARGET], kind="error"), "bad", (TARGET,), id="target-errored"),
    pytest.param(1, _junit([OTHER], [TARGET]), "good", (), id="another-test-failed"),
    pytest.param(2, _junit([FILE], kind="error"), "bad", (TARGET,), id="file-did-not-collect"),
    pytest.param(2, _junit([OTHER]), "unclear", (), id="interrupted-without-target"),
    pytest.param(1, None, "unclear", (), id="no-report"),
    pytest.param(1, b"<testsuites><testcase", "unclear", (), id="broken-report"),
    pytest.param(3, _junit([TARGET]), "unclear", (), id="internal-error"),
    pytest.param(4, None, "unclear", (), id="usage-error"),
    pytest.param(None, None, "unclear", (), id="timed-out"),
    pytest.param(3221225477, None, "unclear", (), id="access-violation"),
]


@pytest.mark.parametrize(("code", "report", "verdict", "failed"), CLASSIFY)
def test_a_run_answers_from_its_exit_code_and_its_targets(
    code: int | None, report: bytes | None, verdict: str, failed: tuple[str, ...]
) -> None:
    assert nb.classify_run(code, report, [TARGET])[:2] == (verdict, failed)


def test_the_search_and_the_record_share_their_words() -> None:
    assert nb.OUTCOMES == ns.BISECT_OUTCOMES
    assert nb.PHASES == ns.BISECT_PHASES and nb.VERDICTS == ns.BISECT_VERDICTS
    assert set(ns.BISECT_NEXT) == set(ns.BISECT_OUTCOMES)


def _r(verdict: str, run_id: str, commit: str | None, failed: Any = None, listed: Any = None) -> dict[str, Any]:
    return {"verdict": verdict, "run_id": run_id, "commit": commit, "failed_nodeids": failed, "flake_listed": listed}


RANGES = [
    pytest.param(
        [_r("green", "a", GOOD), _r("red", "b", LINE[-1], [TARGET, OTHER], [OTHER])], None,
        ("plan", "b", GOOD, LINE[-1], (TARGET,)), id="newest-green-before-newest-red",
    ),
    pytest.param(
        [_r("green", "a", "e" * 40), _r("green", "b", GOOD), _r("skipped", "c", None),
         _r("red", "d", LINE[-1], [TARGET], []), _r("green", "e", LINE[-1])], None,
        ("plan", "d", GOOD, LINE[-1], (TARGET,)), id="a-green-after-the-red-is-not-its-base",
    ),
    pytest.param(
        [_r("green", "a", GOOD), _r("red", "b", LINE[2], [TARGET], []), _r("red", "c", LINE[-1], [OTHER], [])],
        "b", ("plan", "b", GOOD, LINE[2], (TARGET,)), id="the-named-red-night",
    ),
    pytest.param([_r("red", "b", LINE[-1], [TARGET], [])], None, ("no-range",), id="no-green-before"),
    pytest.param(
        [_r("green", "a", LINE[-1]), _r("red", "b", LINE[-1], [TARGET], [])], None, ("no-range",),
        id="same-commit",
    ),
    pytest.param([_r("green", "a", GOOD), _r("red", "b", LINE[-1])], None, ("no-targets",), id="unknown-failures"),
    pytest.param(
        [_r("green", "a", GOOD), _r("red", "b", LINE[-1], [TARGET], [TARGET])], None, ("flake-listed",),
        id="all-flake-listed",
    ),
    pytest.param([_r("green", "a", GOOD)], None, ("no-range",), id="no-red-night"),
    pytest.param(
        [_r("green", "a", GOOD), _r("red", "b", LINE[-1], [TARGET], [])], "zz", ("no-range",),
        id="no-such-red-night",
    ),
]


@pytest.mark.parametrize(("rows", "red_run_id", "expected"), RANGES)
def test_the_range_is_the_red_night_and_the_newest_green_before_it(
    rows: list[dict[str, Any]], red_run_id: str | None, expected: tuple[Any, ...]
) -> None:
    result = nb.choose_range(rows, red_run_id)
    if isinstance(result, nb.Plan):
        assert ("plan", result.red_run_id, result.good, result.bad, result.targets) == expected
    else:
        assert (result.outcome,) == expected


def _planted(culprit: int, overrides: dict[tuple[str, str], list[str]] | None = None) -> Any:
    """A probe whose commits at or after LINE[culprit] fail; ``overrides`` plants answers by
    (commit, phase), used in order."""
    asked: list[tuple[str, str]] = []
    planted = {key: list(value) for key, value in (overrides or {}).items()}

    def probe(commit: str, phase: str) -> Any:
        asked.append((commit, phase))
        if planted.get((commit, phase)):
            return nb.Answer(planted[(commit, phase)].pop(0), detail="planted")
        bad = commit != GOOD and LINE.index(commit) >= culprit
        return nb.Answer("bad" if bad else "good")

    return probe, asked


@pytest.mark.parametrize("length", range(1, len(LINE) + 1))
def test_the_search_names_every_planted_culprit_in_logarithmic_steps(length: int) -> None:
    line = LINE[:length]
    for culprit in range(length):
        probe, asked = _planted(culprit)
        result = nb.search(GOOD, line, probe)
        assert (result.outcome, result.culprit, result.suspects) == ("culprit", line[culprit], (line[culprit],))
        assert [(step.commit, step.phase) for step in result.steps] == asked
        phases = [phase for _, phase in asked]
        assert phases[:2] == ["reproduce", "baseline"]
        assert asked[-2:] == [(line[culprit], "confirm"), (line[culprit - 1] if culprit else GOOD, "confirm")]
        assert phases.count("search") <= math.ceil(math.log2(length))


OUTCOMES = [
    pytest.param({(LINE[-1], "reproduce"): ["good"]}, "not-reproduced", (), id="passes-at-the-red-commit"),
    pytest.param({(GOOD, "baseline"): ["bad"]}, "good-fails", (), id="fails-at-the-green-commit"),
    pytest.param({(LINE[-1], "reproduce"): ["unclear"]}, "inconclusive", tuple(LINE), id="no-answer-at-the-red-commit"),
    pytest.param({(GOOD, "baseline"): ["unclear"]}, "inconclusive", tuple(LINE), id="no-answer-at-the-green-commit"),
    pytest.param({(LINE[-1], "reproduce"): ["stopped"]}, "out-of-budget", tuple(LINE), id="budget-before-anything"),
    pytest.param({(LINE[3], "confirm"): ["good"]}, "unstable", (LINE[3],), id="culprit-passes-on-rerun"),
    pytest.param({(LINE[2], "confirm"): ["bad"]}, "unstable", (LINE[3],), id="parent-fails-on-rerun"),
    pytest.param({(LINE[3], "confirm"): ["unclear"]}, "inconclusive", (LINE[3],), id="no-answer-on-rerun"),
    pytest.param({(LINE[1], "search"): ["stopped"]}, "out-of-budget", tuple(LINE[:4]), id="budget-mid-search"),
]


@pytest.mark.parametrize(("overrides", "outcome", "suspects"), OUTCOMES)
def test_the_search_names_no_culprit_it_cannot_stand_behind(
    overrides: dict[tuple[str, str], list[str]], outcome: str, suspects: tuple[str, ...]
) -> None:
    probe, _ = _planted(3, overrides)
    result = nb.search(GOOD, LINE, probe)
    assert (result.outcome, result.culprit, result.suspects) == (outcome, None, suspects)


def test_a_commit_without_an_answer_is_skipped_for_its_neighbour() -> None:
    probe, asked = _planted(5, {(LINE[3], "search"): ["unclear"]})
    result = nb.search(GOOD, LINE, probe)
    assert (result.outcome, result.culprit) == ("culprit", LINE[5])
    assert [commit for commit, phase in asked if phase == "search"] == [LINE[3], LINE[2], LINE[4], LINE[5]]


def test_a_range_left_without_answers_is_inconclusive() -> None:
    probe, _ = _planted(3, {(commit, "search"): ["unclear"] for commit in LINE})
    result = nb.search(GOOD, LINE, probe)
    assert (result.outcome, result.culprit, result.suspects) == ("inconclusive", None, tuple(LINE))


def test_an_empty_line_is_no_range() -> None:
    probe, asked = _planted(0)
    assert nb.search(GOOD, [], probe).outcome == "no-range" and asked == []


def test_the_search_imports_only_the_standard_library_it_needs() -> None:
    tree = ast.parse(BISECT_SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= {"__future__", "collections", "dataclasses", "re", "typing", "xml"}, imported


# ---------------------------------------------------------------------------
# The record and the red-night report (nightly_status.py)
# ---------------------------------------------------------------------------


def test_a_bisect_record_round_trips_through_its_ledger(tmp_path: Path) -> None:
    path = tmp_path / ns.BISECT_LEDGER_NAME
    first = _record()
    second = _record(bisect_id="20261202-060000", outcome="not-reproduced", culprit=None, suspects=[])
    ns.append_bisect(path, first)
    ns.append_bisect(path, second)
    rows, bad = ns.read_bisects(path)
    assert bad == 0 and rows == [first.payload(), second.payload()]
    assert ns.BISECT_FIELDS[-1] == "schema_version" and rows[0]["schema_version"] == 1


INVALID = [
    pytest.param({"outcome": "found"}, "outcome 'found' is not one of", id="outcome"),
    pytest.param({"culprit": None}, "culprit is named exactly when the outcome is culprit", id="culprit-missing"),
    pytest.param({"outcome": "unstable"}, "culprit is named exactly when the outcome is culprit", id="culprit-without-outcome"),
    pytest.param({"red_run_id": None}, "a red-night bisect names no red night", id="red-night-without-run"),
    pytest.param({"trigger": "cron"}, "trigger 'cron' is not one of", id="trigger"),
    pytest.param({"suspects": ["abc"]}, "suspects are not object ids", id="suspect"),
    pytest.param({"steps": [_step(verdict="maybe")]}, "step 0: verdict 'maybe' is not one of", id="step-verdict"),
    pytest.param({"steps": [{"commit": LINE[3]}]}, "step 0: not an object of", id="step-fields"),
    pytest.param({"steps": [_step(seconds=True)]}, "step 0: seconds is not a number of seconds", id="step-seconds"),
    pytest.param({"schema_version": True}, "schema_version is not 1", id="schema-bool"),
    pytest.param({"started_at": "05:40"}, "started_at is not an ISO 8601 time with a zone", id="time"),
]


@pytest.mark.parametrize(("change", "problem"), INVALID)
def test_an_invalid_bisect_record_is_refused(tmp_path: Path, change: dict[str, Any], problem: str) -> None:
    problems = ns.validate_bisect({**_record().payload(), **change})
    assert any(line.startswith(problem) for line in problems), problems
    with pytest.raises(ValueError, match="refusing an invalid bisect record"):
        ns.append_bisect(tmp_path / ns.BISECT_LEDGER_NAME, _record(**change))
    assert not (tmp_path / ns.BISECT_LEDGER_NAME).exists()


def test_a_bisect_line_missing_a_field_or_torn_is_not_read(tmp_path: Path) -> None:
    path = tmp_path / ns.BISECT_LEDGER_NAME
    partial = {key: value for key, value in _record().payload().items() if key != "steps"}
    path.write_text(json.dumps(partial) + "\n" + '{"bisect_id": "2026', encoding="utf-8")
    ns.append_bisect(path, _record())
    rows, bad = ns.read_bisects(path)
    assert bad == 2 and rows == [_record().payload()]


@pytest.mark.parametrize("outcome", ns.BISECT_OUTCOMES)
def test_each_outcome_reports_its_next_step(outcome: str) -> None:
    named = outcome == "culprit"
    row = _record(outcome=outcome, culprit=LINE[3] if named else None,
                  suspects=[LINE[3]] if named else [LINE[2], LINE[3]]).payload()
    lines = ns.bisect_lines([row], RED_ID)
    assert lines[0].startswith(f"  bisect 20261202-054000: {outcome}")
    assert (LINE[3] in lines[0]) == named
    assert lines[1].startswith(f"  next: {ns.BISECT_NEXT[outcome]}")
    assert (f"  SUSPECT {LINE[2]}" in lines) == (not named)


def test_the_red_report_prints_the_newest_bisect_of_that_night(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state = tmp_path / "state"
    ns.write_status(state / ns.STATUS_NAME, _night("red", RED_ID, LINE[-1]))
    path = state / ns.BISECT_LEDGER_NAME
    ns.append_bisect(path, _record(outcome="inconclusive", culprit=None, suspects=[LINE[2]]))
    ns.append_bisect(path, _record(bisect_id="20261202-070000", trigger="manual"))
    ns.append_bisect(path, _record(bisect_id="20261202-080000", red_run_id="20261130-010000",
                                   outcome="no-range", culprit=None, suspects=[]))
    code = ns.main(["--state-root", str(state), "--check-merge"], environ={})
    out = capsys.readouterr().out
    assert code == ns.EXIT_RED and "check-merge: BLOCKED" in out
    assert f"  bisect 20261202-070000: culprit {LINE[3]}" in out
    assert "20261202-054000" not in out and "20261202-080000" not in out


def test_a_red_night_without_a_readable_bisect_still_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    state = tmp_path / "state"
    ns.write_status(state / ns.STATUS_NAME, _night("red", RED_ID, LINE[-1]))
    assert ns.main(["--state-root", str(state)], environ={}) == ns.EXIT_OK
    assert "bisect: none recorded for this night yet" in capsys.readouterr().out
    (state / ns.BISECT_LEDGER_NAME).mkdir()
    assert ns.main(["--state-root", str(state), "--check-merge"], environ={}) == ns.EXIT_RED
    assert "bisect: the bisect ledger is unreadable" in capsys.readouterr().out


def test_a_green_night_prints_no_bisect_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    state = tmp_path / "state"
    ns.write_status(state / ns.STATUS_NAME, _night("green", GREEN_ID, GOOD))
    assert ns.main(["--state-root", str(state), "--check-merge"], environ={}) == ns.EXIT_OK
    assert "bisect" not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# The bisect's I/O (nightly_gate.py), on a fake runner
# ---------------------------------------------------------------------------


class _Refusing:
    """A gate lock that another process holds: entering it raises, as GateLock's does."""

    def __enter__(self) -> None:
        raise RuntimeError("Another run_test_gate.py invocation owns X (pid=7)")

    def __exit__(self, *exc: object) -> bool:
        return False


class FakeRunner:
    """git from LINE; pytest fails TARGET at LINE[culprit] and after; records every call.

    ``lock`` plants gate-lock entries (False: held), ``census`` the other-pytest lists (one per
    call), ``codes`` per-commit (exit code, failing node or None) runs, ``absent`` the target files
    missing at a commit, ``listed`` the registered worktrees, ``commons`` a git common directory per
    working-directory name. ``root`` is the main checkout (the default common directory's parent):
    as real git does, ``worktree remove`` refuses it.
    """

    def __init__(
        self,
        root: Path,
        *,
        culprit: int = 3,
        lock: Sequence[bool] = (),
        census: Sequence[list[str]] = (),
        codes: dict[str, list[tuple[int | None, str | None]]] | None = None,
        absent: dict[str, set[str]] | None = None,
        listed: Sequence[Path] = (),
        commons: dict[str, Path] | None = None,
        parent_of_first: str | None = None,
        fail_remove: bool = False,
        run_seconds: float = 30.0,
    ) -> None:
        self.root = root.resolve()
        self.culprit = culprit
        self.lock = list(lock)
        self.census = [list(entry) for entry in census]
        self.codes = {key: list(value) for key, value in (codes or {}).items()}
        self.absent = absent or {}
        self.listed = [Path(path) for path in listed]
        self.commons = commons or {}
        self.parent_of_first = parent_of_first
        self.fail_remove = fail_remove
        self.run_seconds = run_seconds
        self.clock = START
        self.calls: list[tuple[Any, ...]] = []
        self.envs: list[dict[str, str]] = []
        self.head: str | None = None
        self.holding = False

    def _inside(self, path: Path) -> None:
        assert Path(path).resolve().is_relative_to(self.root), path

    def _bad(self, commit: str | None) -> bool:
        return commit in LINE and LINE.index(commit) >= self.culprit

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        self._inside(cwd)
        args = list(args)
        assert not ng.FORBIDDEN_GIT_WORDS.intersection(args), args
        self.calls.append(("git", Path(cwd).name, *args))
        if args == ["rev-parse", "--git-common-dir"]:
            return f"{self.commons.get(Path(cwd).name, self.root / 'common')}\n"
        if args[:3] == ["rev-list", "--first-parent", "--reverse"]:
            return "".join(f"{commit}\n" for commit in LINE)
        if args[:3] == ["rev-parse", "--verify", "--quiet"]:
            return f"{args[3].split('^')[0]}\n"
        if args[:2] == ["rev-parse", "--verify"] and args[2].endswith("^1"):
            index = LINE.index(args[2][:-2])
            if index == 0:
                return f"{self.parent_of_first or GOOD}\n"
            return f"{LINE[index - 1]}\n"
        if args == ["worktree", "list", "--porcelain"]:
            return "".join(f"worktree {path}\nHEAD {GOOD}\ndetached\n\n" for path in self.listed)
        if args[:3] == ["worktree", "add", "--detach"]:
            path = Path(args[3])
            self._inside(path)
            path.mkdir(parents=True, exist_ok=True)
            self.listed.append(path)
            return ""
        if args[:3] == ["worktree", "remove", "--force"]:
            path = Path(args[3])
            self._inside(path)
            if path.resolve() == self.root:
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is a main working tree")
            if self.fail_remove:
                raise RuntimeError("git worktree remove exited 128: planted")
            shutil.rmtree(path, ignore_errors=True)
            self.listed = [entry for entry in self.listed if entry.resolve() != path.resolve()]
            return ""
        if args[:4] == ["checkout", "--quiet", "--detach", "--force"]:
            self.head = args[4]
            return ""
        if args[:2] == ["ls-tree", "--name-only"]:
            missing = self.absent.get(args[2], set())
            return "".join(f"{name}\n" for name in args[4:] if name not in missing)
        raise AssertionError(f"unexpected git {args}")

    @contextlib.contextmanager
    def _held(self) -> Iterator[None]:
        self.holding = True
        try:
            yield
        finally:
            self.holding = False

    def gate_lock(self, lock_path: Path) -> Any:
        self._inside(lock_path)
        if self.lock and not self.lock.pop(0):
            self.calls.append(("lock-held",))
            return _Refusing()
        self.calls.append(("lock",))
        return self._held()

    def pytest_processes(self) -> list[str]:
        self.calls.append(("census", self.holding))
        return self.census.pop(0) if self.census else []

    def run_pytest(
        self, argv: Sequence[str], cwd: Path, env: dict[str, str], log: Path, timeout: float
    ) -> int | None:
        self._inside(cwd)
        self._inside(log)
        assert self.holding, "a run holds the gate lock"
        junit = Path(next(arg for arg in argv if arg.startswith("--junitxml="))[len("--junitxml="):])
        self._inside(junit)
        self.calls.append(("pytest", self.head, tuple(argv), timeout))
        self.envs.append(dict(env))
        self.clock += timedelta(seconds=self.run_seconds)
        planted = self.codes.get(self.head or "")
        if planted:
            code, failing = planted.pop(0)
        else:
            code, failing = (1, TARGET) if self._bad(self.head) else (0, None)
        if code in (0, 1, 2):
            junit.parent.mkdir(parents=True, exist_ok=True)
            junit.write_bytes(_junit([failing] if failing else [], [] if failing else [TARGET]))
        return code

    def now(self) -> datetime:
        return self.clock

    def sleep(self, seconds: float) -> None:
        self.calls.append(("sleep", seconds, self.holding))
        self.clock += timedelta(seconds=seconds)


def _options(tmp_path: Path, **changes: Any) -> Any:
    values: dict[str, Any] = {
        "state_root": tmp_path / "state",
        "worktree": tmp_path / "worktree",
        "bisect_worktree": tmp_path / "worktree-bisect",
        "python": tmp_path / "python.exe",
        "trigger": "red-night",
        "deadline": (START + ng.BISECT_BUDGET).astimezone(timezone.utc),
        "red_run_id": RED_ID,
    }
    values.update(changes)
    return ng.BisectOptions(**values)


def _ledger(tmp_path: Path, **red: Any) -> None:
    _seed(tmp_path / "state", _night("green", GREEN_ID, GOOD), _night("red", RED_ID, LINE[-1], **red))


def _paths(tmp_path: Path) -> list[str]:
    return [
        "--state-root", str(tmp_path / "state"), "--worktree", str(tmp_path / "worktree"),
        "--python", str(tmp_path / "python.exe"),
    ]


def _runs(runner: FakeRunner) -> list[tuple[Any, ...]]:
    return [call for call in runner.calls if call[0] == "pytest"]


def test_the_bisect_names_the_planted_culprit_and_leaves_no_worktree(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path)
    record = ng.run_bisect(_options(tmp_path), runner)
    assert ns.validate_bisect(record.payload()) == []
    assert (record.outcome, record.culprit, record.good, record.bad) == ("culprit", LINE[3], GOOD, LINE[-1])
    assert (record.targets, record.files, record.red_run_id) == ([TARGET], [FILE], RED_ID)
    assert ("git", "worktree", "worktree", "add", "--detach", str(tmp_path / "worktree-bisect"), LINE[-1]) in runner.calls
    assert not (tmp_path / "worktree-bisect").exists() and runner.listed == []


def test_the_bisect_runs_only_its_git_commands_and_only_in_its_two_worktrees(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path)
    ng.run_bisect(_options(tmp_path), runner)
    allowed = {"rev-parse", "rev-list", "worktree list", "worktree add", "worktree remove", "checkout", "ls-tree"}
    for call in runner.calls:
        if call[0] != "git":
            continue
        cwd, args = call[1], call[2:]
        word = " ".join(args[:2]) if args[0] == "worktree" else args[0]
        assert word in allowed, args
        assert cwd == ("worktree-bisect" if args[0] in ("checkout", "ls-tree") else "worktree"), call
        if args[0] == "worktree" and args[1] == "remove":
            assert args[3] == str(tmp_path / "worktree-bisect")


def test_each_run_holds_the_gate_lock_after_an_empty_census_and_waits_without_it(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, lock=[False, False, True], census=[["pid=7 pytest"]])
    record = ng.run_bisect(_options(tmp_path), runner)
    first = next(index for index, call in enumerate(runner.calls) if call[0] == "pytest")
    waits = [call for call in runner.calls[:first] if call[0] in ("lock-held", "lock", "census", "sleep")]
    assert waits == [
        ("lock-held",), ("sleep", ng.POLL_SECONDS, False), ("lock-held",), ("sleep", ng.POLL_SECONDS, False),
        ("lock",), ("census", True), ("sleep", ng.POLL_SECONDS, False), ("lock",), ("census", True),
    ]
    assert all(call[2] is False for call in runner.calls if call[0] == "sleep")
    assert record.outcome == "culprit"


def test_a_bad_answer_beside_another_pytest_is_asked_again(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, census=[[], ["pid=8 pytest"], [], []])
    record = ng.run_bisect(_options(tmp_path), runner)
    runs = _runs(runner)
    assert runs[0][1] == runs[1][1] == LINE[-1]
    assert record.steps[0]["verdict"] == "bad" and record.outcome == "culprit"


def test_two_contested_bad_answers_are_no_answer(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, census=[[], ["pid=8 pytest"], [], ["pid=9 pytest"]])
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.steps[0]["verdict"] == "unclear" and record.outcome == "inconclusive"


@pytest.mark.parametrize(
    ("planted", "verdict", "outcome"),
    [
        pytest.param([(3221225477, None), (1, TARGET)], "bad", "culprit", id="second-run-answers"),
        pytest.param([(None, None), (4, None)], "unclear", "inconclusive", id="no-answer-twice"),
    ],
)
def test_an_unclear_run_is_asked_once_more(
    tmp_path: Path, planted: list[tuple[int | None, str | None]], verdict: str, outcome: str
) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, codes={LINE[-1]: planted})
    record = ng.run_bisect(_options(tmp_path), runner)
    assert [run[1] for run in _runs(runner)][:2] == [LINE[-1], LINE[-1]]
    assert (record.steps[0]["verdict"], record.outcome) == (verdict, outcome)


def test_the_budget_ends_the_bisect_with_the_commits_in_doubt(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, run_seconds=1500.0)
    deadline = (START + timedelta(minutes=60)).astimezone(timezone.utc)
    record = ng.run_bisect(_options(tmp_path, deadline=deadline), runner)
    assert [run[3] for run in _runs(runner)] == [ng.BISECT_RUN_TIMEOUT, ng.BISECT_RUN_TIMEOUT, 600.0]
    assert (record.outcome, record.culprit, record.suspects) == ("out-of-budget", None, LINE[:4])
    assert record.steps[-1]["verdict"] == "stopped"


def test_the_bisect_after_a_red_night_stops_inside_the_tasks_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Any] = []

    def fake_run_bisect(options: Any, runner: Any) -> Any:
        seen.append(options)
        return _record()

    monkeypatch.setattr(ng, "run_bisect", fake_run_bisect)
    night = ng.NightOptions(tmp_path / "state", tmp_path / "worktree", tmp_path / "python.exe", "scheduled", "05:00")
    status = _night("red", RED_ID, LINE[-1], started_at=START.isoformat())
    runner = FakeRunner(tmp_path)
    runner.clock = START + timedelta(hours=4, minutes=45)
    assert ng.bisect_after_red(night, runner, status) == ng.EXIT_RECORDED
    runner.clock = START + timedelta(minutes=50)
    assert ng.bisect_after_red(night, runner, status) == ng.EXIT_RECORDED
    assert seen[0].deadline == (START + ng.NIGHT_LIMIT).astimezone(timezone.utc)
    assert seen[1].deadline == (START + timedelta(minutes=50) + ng.BISECT_BUDGET).astimezone(timezone.utc)
    assert (seen[0].bisect_worktree, seen[0].trigger, seen[0].red_run_id) == (tmp_path / "worktree-bisect", "red-night", RED_ID)


def test_a_run_is_the_target_files_serially_under_the_wrappers_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gate: ModuleType
) -> None:
    monkeypatch.setenv("PYTEST_ADDOPTS", "-n 16")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path / "elsewhere"))
    _ledger(tmp_path, failed_nodeids=[TARGET, f"{SUB}::test_c"])
    runner = FakeRunner(tmp_path, absent={GOOD: {SUB}})
    ng.run_bisect(_options(tmp_path), runner)
    bisect = tmp_path / "worktree-bisect"
    first = list(_runs(runner)[0][2])
    assert first[:6] == [str(tmp_path / "python.exe"), "-m", "pytest", FILE, SUB, "-q"]
    assert first[6] == f"--rootdir={bisect}" and first[7].startswith("--junitxml=")
    assert first[8:] == [token for override in gate.PYTEST_CONFIG_OVERRIDES for token in ("-o", override)]
    assert "addopts=" in first and "-n" not in first
    assert Path(first[7][len("--junitxml="):]).parent == tmp_path / "state" / "2026-12-02" / "bisect-20261202-010000"
    baseline = next(run for run in _runs(runner) if run[1] == GOOD)
    assert list(baseline[2])[3:5] == [FILE, "-q"]
    env = runner.envs[0]
    assert env["PYTHONPATH"] == str((bisect / "src").resolve()) and "PYTEST_ADDOPTS" not in env
    assert env["PROBOS_PYTHON"] == str(tmp_path / "python.exe")


def test_a_commit_without_any_target_file_answers_good_without_a_run(tmp_path: Path) -> None:
    _ledger(tmp_path)
    absent = {commit: {FILE} for commit in [GOOD, *LINE[:3]]}
    runner = FakeRunner(tmp_path, absent=absent)
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.culprit == LINE[3]
    assert {run[1] for run in _runs(runner)}.isdisjoint(absent)
    assert all(step["exit_code"] is None for step in record.steps if step["commit"] in absent)


@pytest.mark.parametrize(
    "where", ["main-checkout", "nightly-worktree", "inside-common", "unregistered", "another-repository"]
)
def test_a_bisect_worktree_it_may_not_use_is_refused_and_never_removed(tmp_path: Path, where: str) -> None:
    """Each case is refused by exactly one guard of ``open_bisect_worktree``, the one its id names.

    As real git does, ``worktree list`` always names the main checkout (``tmp_path``, the common
    directory's parent) and the nightly worktree, so neither is refused as unregistered:
    main-checkout by the common directory's parent (P2a-M19), nightly-worktree by the nightly path
    (M20), inside-common by the common directory (M48; the path does not exist), unregistered by
    ``if not listed:`` (M21; it exists and is not listed), another-repository by the common
    directory compare (M49; it exists and is listed).
    """
    _ledger(tmp_path)
    paths = {
        "main-checkout": tmp_path, "nightly-worktree": tmp_path / "worktree",
        "inside-common": tmp_path / "common" / "x", "unregistered": tmp_path / "stray",
        "another-repository": tmp_path / "other",
    }
    path = paths[where]
    if where in ("unregistered", "another-repository"):
        path.mkdir()
    registered = [tmp_path, tmp_path / "worktree"]
    runner = FakeRunner(
        tmp_path,
        listed=[*registered, path] if where == "another-repository" else registered,
        commons={"other": tmp_path / "othercommon"},
    )
    record = ng.run_bisect(_options(tmp_path, bisect_worktree=path), runner)
    assert record.outcome == "error" and record.error.startswith("BisectRefused:")
    changed = [call for call in runner.calls if call[0] == "git" and call[2] in ("checkout", "worktree") and call[3] != "list"]
    assert changed == [] and _runs(runner) == []


def test_a_leftover_bisect_worktree_is_removed_before_the_new_one(tmp_path: Path) -> None:
    _ledger(tmp_path)
    leftover = tmp_path / "worktree-bisect"
    leftover.mkdir()
    runner = FakeRunner(tmp_path, listed=[leftover])
    record = ng.run_bisect(_options(tmp_path), runner)
    moves = [call[3:5] for call in runner.calls if call[0] == "git" and call[2] == "worktree" and call[3] in ("add", "remove")]
    assert moves[:2] == [("remove", "--force"), ("add", "--detach")] and moves[-1] == ("remove", "--force")
    assert record.outcome == "culprit"


def test_the_bisect_worktree_is_removed_when_the_search_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(good: str, line: Sequence[str], probe: Any) -> Any:
        probe(line[-1], "reproduce")
        raise RuntimeError("planted")

    monkeypatch.setattr(ng.nb, "search", broken)
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path)
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.outcome == "error" and record.error == "RuntimeError: planted"
    assert runner.calls[-1][2:4] == ("worktree", "remove") and not (tmp_path / "worktree-bisect").exists()
    assert ns.validate_bisect(record.payload()) == []


def test_a_worktree_that_cannot_be_removed_is_named_in_the_record(tmp_path: Path) -> None:
    _ledger(tmp_path)
    record = ng.run_bisect(_options(tmp_path), FakeRunner(tmp_path, fail_remove=True))
    assert record.outcome == "culprit"
    assert record.error.startswith("the bisect worktree was not removed: ")


@pytest.mark.parametrize(
    ("red", "runner_changes", "outcome"),
    [
        pytest.param({"failed_nodeids": None}, {}, "no-targets", id="unknown-failures"),
        pytest.param({"failed_nodeids": ["src/x.py::t"]}, {}, "no-targets", id="no-test-file"),
        pytest.param({"flake_listed": [TARGET]}, {}, "flake-listed", id="flake-listed"),
        pytest.param({}, {"parent_of_first": "e" * 40}, "no-range", id="off-the-first-parent-line"),
        pytest.param(None, {}, "no-range", id="no-green-night"),
    ],
)
def test_a_bisect_with_nothing_to_search_runs_nothing(
    tmp_path: Path, red: dict[str, Any] | None, runner_changes: dict[str, Any], outcome: str
) -> None:
    if red is None:
        _seed(tmp_path / "state", _night("red", RED_ID, LINE[-1]))
    else:
        _ledger(tmp_path, **red)
    runner = FakeRunner(tmp_path, **runner_changes)
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.outcome == outcome and record.red_run_id == RED_ID
    assert not [call for call in runner.calls if call[0] == "git" and call[2] in ("worktree", "checkout")]
    assert _runs(runner) == [] and ns.validate_bisect(record.payload()) == []


def test_a_recorded_red_night_starts_its_bisect_after_the_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = tmp_path / "state"
    _seed(state, _night("green", GREEN_ID, GOOD))
    red = _night("red", RED_ID, LINE[-1], started_at=START.isoformat())
    monkeypatch.setattr(ng, "run_night", lambda options, runner, hook: red)
    runner = FakeRunner(tmp_path)
    seen: list[str] = []
    real_git = runner.git

    def git(cwd: Path, args: Sequence[str]) -> str:
        if list(args)[:1] == ["rev-list"]:
            seen.append(ns.read_status(state / ns.STATUS_NAME)[0]["verdict"])
        return real_git(cwd, args)

    runner.git = git  # type: ignore[method-assign]
    code = ng.main(["--stage", "run", *_paths(tmp_path)], runner=runner, hook=ng.NoMapHook(), environ={})
    rows, bad = ns.read_bisects(state / ns.BISECT_LEDGER_NAME)
    assert code == ng.EXIT_RECORDED and seen == ["red"] and bad == 0
    assert [(row["trigger"], row["red_run_id"], row["outcome"], row["culprit"]) for row in rows] == [
        ("red-night", RED_ID, "culprit", LINE[3])
    ]


@pytest.mark.parametrize(
    ("verdict", "changes"),
    [("green", {}), ("error", {"consecutive_error": 1, "error": "x"}), ("skipped", {"consecutive_skipped": 1})],
)
def test_a_night_that_is_not_red_starts_no_bisect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, verdict: str, changes: dict[str, Any]
) -> None:
    status = _night(verdict, RED_ID, LINE[-1], **changes)
    monkeypatch.setattr(ng, "run_night", lambda options, runner, hook: status)
    runner = FakeRunner(tmp_path)
    code = ng.main(["--stage", "run", *_paths(tmp_path)], runner=runner, hook=ng.NoMapHook(), environ={})
    assert code == ng.EXIT_RECORDED and runner.calls == []
    assert not (tmp_path / "state" / ns.BISECT_LEDGER_NAME).exists()


def test_a_bisect_that_raises_leaves_the_nights_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    red = _night("red", RED_ID, LINE[-1])
    monkeypatch.setattr(ng, "run_night", lambda options, runner, hook: red)

    def boom(*args: Any) -> int:
        raise ValueError("planted")

    monkeypatch.setattr(ng, "bisect_after_red", boom)
    code = ng.main(["--stage", "run", *_paths(tmp_path)], runner=FakeRunner(tmp_path), hook=ng.NoMapHook(), environ={})
    state = tmp_path / "state"
    assert code == ng.EXIT_RECORDED and ns.read_status(state / ns.STATUS_NAME)[0]["verdict"] == "red"
    assert f"the bisect after night {RED_ID} failed" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_a_second_bisect_is_refused_by_the_bisect_lock(tmp_path: Path, gate: ModuleType) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path)
    with gate.GateLock(tmp_path / "state" / ng.BISECT_LOCK_NAME):
        code = ng.main(["--stage", "bisect", *_paths(tmp_path)], runner=runner, environ={})
    assert code == ng.EXIT_ALREADY_RUNNING and runner.calls == []


@pytest.mark.parametrize("extra", [["--good", GOOD], ["--good", GOOD, "--bad", LINE[-1]], ["--nodeid", TARGET]])
def test_explicit_inputs_go_together(tmp_path: Path, extra: list[str]) -> None:
    runner = FakeRunner(tmp_path)
    assert ng.main(["--stage", "bisect", *_paths(tmp_path), *extra], runner=runner, environ={}) == ng.EXIT_USAGE
    assert runner.calls == []


def test_the_bisect_options_belong_to_the_bisect_stage(tmp_path: Path) -> None:
    runner = FakeRunner(tmp_path)
    code = ng.main(["--stage", "run", *_paths(tmp_path), "--good", GOOD], runner=runner, environ={})
    assert code == ng.EXIT_USAGE and runner.calls == []
    assert not (tmp_path / "state" / ns.STATUS_NAME).exists()


def test_the_bisect_stage_bisects_explicit_inputs_as_a_manual_run(tmp_path: Path) -> None:
    extra = ["--good", GOOD, "--bad", LINE[-1], "--nodeid", TARGET]
    code = ng.main(["--stage", "bisect", *_paths(tmp_path), *extra], runner=FakeRunner(tmp_path), environ={})
    rows, _ = ns.read_bisects(tmp_path / "state" / ns.BISECT_LEDGER_NAME)
    assert code == ng.EXIT_RECORDED
    assert [(row["trigger"], row["red_run_id"], row["culprit"]) for row in rows] == [("manual", None, LINE[3])]
    assert not (tmp_path / "state" / ns.LEDGER_NAME).exists(), "a bisect never writes the nightly ledger"


def test_the_bisect_stage_reads_the_newest_red_night(tmp_path: Path) -> None:
    _ledger(tmp_path)
    code = ng.main(["--stage", "bisect", *_paths(tmp_path)], runner=FakeRunner(tmp_path), environ={})
    rows, _ = ns.read_bisects(tmp_path / "state" / ns.BISECT_LEDGER_NAME)
    assert code == ng.EXIT_RECORDED
    assert [(row["trigger"], row["red_run_id"], row["outcome"]) for row in rows] == [("manual", RED_ID, "culprit")]


def test_the_wrappers_public_helpers_stand_over_its_private_ones(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: ["pid=9 pytest"])
    assert gate.running_pytest_processes() == ["pid=9 pytest"]
    assert gate.subprocess_env(tmp_path) == gate._subprocess_env(tmp_path)
    assert gate.PYTEST_CONFIG_OVERRIDES is gate._PYTEST_CONFIG_OVERRIDES
    assert gate.temp_volume() == gate._volume_of(tempfile.gettempdir())
    ended: list[Any] = []
    monkeypatch.setattr(gate, "_terminate_process_tree", ended.append)
    gate.terminate_process_tree("process")
    assert ended == ["process"]


def test_the_system_runner_ends_a_run_past_its_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    ended: list[Any] = []

    class Process:
        def __init__(self, code: int | None) -> None:
            self.code = code

        def wait(self, timeout: float) -> int:
            seen["timeout"] = timeout
            if self.code is None:
                raise ng.subprocess.TimeoutExpired("pytest", timeout)
            return self.code

    monkeypatch.setattr(ng._gate_module(), "terminate_process_tree", ended.append)
    for code in (3, None):
        def popen(argv: list[str], **kwargs: Any) -> Process:
            seen["kwargs"] = kwargs
            return Process(code)

        monkeypatch.setattr(ng.subprocess, "Popen", popen)
        result = ng.SystemRunner().run_pytest(["python"], tmp_path, {"A": "1"}, tmp_path / "logs" / "bisect.log", 5.0)
        assert result == code
    assert len(ended) == 1 and seen["timeout"] == 5.0
    kwargs = seen["kwargs"]
    assert (kwargs["cwd"], kwargs["env"], kwargs["stdin"]) == (tmp_path, {"A": "1"}, ng.subprocess.DEVNULL)


def test_the_system_runner_takes_the_wrappers_lock_and_census(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ng._gate_module(), "running_pytest_processes", lambda: ["pid=5 pytest"])
    runner = ng.SystemRunner()
    assert runner.pytest_processes() == ["pid=5 pytest"]
    lock = tmp_path / "gate.lock"
    with runner.gate_lock(lock):
        with pytest.raises(RuntimeError, match="Another run_test_gate.py invocation owns"):
            with runner.gate_lock(lock):
                pass


def test_the_documents_bisect_command_reaches_the_bisect_stage() -> None:
    text = DOC.read_text(encoding="utf-8")
    match = re.search(
        r"^D:\\ProbOS\\\.venv\\Scripts\\python\.exe D:\\ProbOS-worktrees\\nightly\\scripts\\nightly_gate\.py (--stage bisect.*)$",
        text,
        re.M,
    )
    assert match is not None
    args = ng._parser().parse_args(match.group(1).split())
    assert (args.stage, args.good, args.bad, args.nodeid) == ("bisect", None, None, None)
```

**T-2** (`tests/test_ad1391_nightly_bisect_scratch.py`, new, LF): the planted-failure acceptance test

```
"""AD-1391 P2a (#1968): the nightly bisect finds a planted failing commit.

A scratch repository under tmp_path holds a tiny package (``src/calc.py``) and its tests, a linked
"nightly" worktree, and a nightly ledger whose green night is the base commit and whose red night
is the tip. ``nightly_gate.py --stage bisect`` runs with the real ``SystemRunner``: real git, real
pytest processes, the real gate lock in the scratch repository. Only the census of other pytest
processes is replaced, because this test itself runs under pytest. Git reads two empty
configuration files and no inherited ``GIT_`` variable, here and inside the runner.

The repository has no pytest configuration of its own, and an empty ``pytest.ini`` sits in tmp_path,
above every worktree. Without ``--rootdir`` pytest would take tmp_path as the rootdir (the nearest
ini file at or above the files), the node ids would read ``nightly-bisect/tests/...``, no target
would match and the red commit would answer good (row P2a-M46). With no ini file at all the rootdir
is the bisect worktree anyway, so the planted file is what makes ``--rootdir`` observable here.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = _load("ad1391_p2a_scratch_nightly_gate", REPO_ROOT / "scripts" / "nightly_gate.py")
ns = ng.ns

ADD = "tests/test_calc.py::test_add"
MUL = "tests/test_calc.py::test_mul"
NEW = "tests/test_new.py::test_new"
SOURCE = "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n    return a * b\n"
TESTS = (
    "from calc import add, mul\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\n"
    "def test_mul():\n    assert mul(2, 3) == 6\n"
)


@pytest.fixture(autouse=True)
def hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path_factory.mktemp("gitconfig")
    for name in ("global", "system"):
        (folder / name).write_bytes(b"")
    for key in [key for key in os.environ if key.startswith("GIT_")]:
        monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(folder / "global"))
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(folder / "system"))


class QuietRunner(ng.SystemRunner):
    """The real runner, except its census of other pytest processes: this test runs under pytest."""

    def pytest_processes(self) -> list[str]:
        return []


def _git(repo: Path, *arguments: str) -> str:
    env = dict(os.environ)
    env.update(
        GIT_AUTHOR_NAME="ProbOS Tests", GIT_AUTHOR_EMAIL="tests@probos.invalid",
        GIT_COMMITTER_NAME="ProbOS Tests", GIT_COMMITTER_EMAIL="tests@probos.invalid",
    )
    completed = subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *arguments],
        cwd=repo, env=env, check=True, capture_output=True, text=True, encoding="utf-8",
    )
    return completed.stdout.strip()


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for relative, text in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    _git(repo, "add", "--", *files)
    _git(repo, "commit", "--quiet", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _scratch(tmp_path: Path, plant: str) -> tuple[Path, Path, str, str, str]:
    """The repository, its nightly worktree, the base, the planted commit and the tip."""
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8", newline="\n")
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "--quiet")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")  # whatever the default branch name
    base = _commit(repo, "base", {"src/calc.py": SOURCE, "tests/test_calc.py": TESTS})
    _commit(repo, "one", {"README.md": "one\n"})
    if plant == "merge-changes-source":
        _git(repo, "checkout", "--quiet", "-b", "feature")
        _commit(repo, "planted", {"src/calc.py": SOURCE.replace("a + b", "a - b")})
        _git(repo, "checkout", "--quiet", "main")
        _git(repo, "merge", "--quiet", "--no-ff", "-m", "merge feature", "feature")
        planted = _git(repo, "rev-parse", "HEAD")
    else:
        planted = _commit(repo, "planted", {"tests/test_new.py": "def test_new():\n    assert False\n"})
    _commit(repo, "three", {"README.md": "three\n"})
    tip = _commit(repo, "four", {"docs.txt": "four\n"})
    nightly = tmp_path / "nightly"
    _git(repo, "worktree", "add", "--quiet", "--detach", str(nightly), tip)
    return repo, nightly, base, planted, tip


def _night(verdict: str, run_id: str, commit: str, failed: list[str]) -> Any:
    green = verdict == "green"
    return ns.NightlyStatus(
        run_id=run_id, trigger="scheduled", verdict=verdict,
        started_at="2026-12-02T01:00:00+00:00", finished_at="2026-12-02T01:40:00+00:00",
        duration_seconds=2400.0, lock_wait_seconds=0.0, commit=commit, tree=None, gate_ran=True,
        vouched_from=None, label=f"nightly-{run_id}", wrapper_exit_code=0 if green else 1,
        pytest_exit_code=0 if green else 1, gate_seconds=1800.0,
        failed_nodeids=[] if green else failed, flake_listed=[],
        receipt=f"r/{run_id}.receipt.json" if green else None,
        receipt_sha256=hashlib.sha256(b"r").hexdigest() if green else None, manifest=None,
        map=ns.NOT_BUILT, consecutive_skipped=0, consecutive_error=0, error="",
    )


def _bisect(tmp_path: Path, nightly: Path, base: str, tip: str, target: str) -> dict[str, Any]:
    state = tmp_path / "state"
    ns.append_ledger(state / ns.LEDGER_NAME, _night("green", "20261201-010000", base, []))
    ns.append_ledger(state / ns.LEDGER_NAME, _night("red", "20261202-010000", tip, [target]))
    code = ng.main(
        ["--stage", "bisect", "--state-root", str(state), "--worktree", str(nightly), "--python", sys.executable],
        runner=QuietRunner(),
        environ={},
    )
    rows, bad = ns.read_bisects(state / ns.BISECT_LEDGER_NAME)
    log = (state / ng.LOG_NAME).read_text(encoding="utf-8")
    assert code == ng.EXIT_RECORDED and bad == 0 and len(rows) == 1, log
    assert not (state / ns.STATUS_NAME).exists(), "a bisect never writes the night's status"
    return rows[0]


@pytest.mark.parametrize(("plant", "target"), [("merge-changes-source", ADD), ("adds-failing-test", NEW)])
def test_the_nightly_bisect_finds_a_planted_failing_commit(tmp_path: Path, plant: str, target: str) -> None:
    repo, nightly, base, planted, tip = _scratch(tmp_path, plant)
    repo_head, nightly_head = _git(repo, "rev-parse", "HEAD"), _git(nightly, "rev-parse", "HEAD")

    record = _bisect(tmp_path, nightly, base, tip, target)

    assert (record["outcome"], record["culprit"], record["good"], record["bad"]) == ("culprit", planted, base, tip), record
    assert [step["phase"] for step in record["steps"]] == [
        "reproduce", "baseline", "search", "search", "confirm", "confirm"
    ]
    assert _git(repo, "rev-parse", "HEAD") == repo_head and _git(repo, "status", "--porcelain") == ""
    assert _git(nightly, "rev-parse", "HEAD") == nightly_head and _git(nightly, "status", "--porcelain") == ""
    assert not (tmp_path / "nightly-bisect").exists()
    listed = [line for line in _git(repo, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
    assert len(listed) == 2, listed
    assert _git(repo, "for-each-ref", "refs/bisect") == ""


def test_a_failure_that_does_not_reproduce_names_no_culprit(tmp_path: Path) -> None:
    _repo, nightly, base, _planted, tip = _scratch(tmp_path, "merge-changes-source")
    record = _bisect(tmp_path, nightly, base, tip, MUL)
    assert (record["outcome"], record["culprit"]) == ("not-reproduced", None)
    # test_add, planted in the same file, fails: pytest exits 1 while the target passes
    assert [(step["phase"], step["verdict"], step["exit_code"]) for step in record["steps"]] == [("reproduce", "good", 1)]


def test_a_leftover_bisect_worktree_is_replaced(tmp_path: Path) -> None:
    repo, nightly, base, planted, tip = _scratch(tmp_path, "adds-failing-test")
    leftover = tmp_path / "nightly-bisect"
    _git(repo, "worktree", "add", "--quiet", "--detach", str(leftover), base)
    (leftover / "stray.txt").write_text("left over\n", encoding="utf-8")
    record = _bisect(tmp_path, nightly, base, tip, NEW)
    assert (record["outcome"], record["culprit"]) == ("culprit", planted)
    assert not leftover.exists()
```

### Section 8 (amendment A2, 2026-12-02): the round-1 repairs

Applied after everything above, in this order. Each SEARCH is P2a's own text (none is text S2b writes) and occurs once in the round-1 candidate (`59ebbac6`); the blocks above stay as built. Findings: 1, the budget read before the lock and the census (A2-G2, A2-D1, A2-T6, A2-T9); 2, no cleanup after a failed `worktree add` (A2-G1, A2-G3, A2-G4, A2-T4, A2-T5, A2-T9); 3, the identity query ran in the leftover (A2-G1, A2-T3, A2-T7); 4, the docstring contradicted the table (A2-B1); 5, the floating citation (A2-D2).

**A2-B1** (`scripts/nightly_bisect.py`, `classify_run`'s docstring: finding 4; the table stands)

SEARCH:
```
    0 (all passed) and 5 (nothing collected) are good. 1 (tests failed) and 2 (interrupted, which
    a collection error gives) are bad when the report shows a target, or its file, failed; 1
    without one is good (another test in those files failed) and 2 without one is unclear. Any
    other code, a timeout (None) or a missing or unreadable report is unclear: a host fault never
    answers.
```
REPLACE:
```
    0 (all passed) and 5 (nothing collected) are good from the exit code alone: no test failed,
    so the report is not read. 1 (tests failed) and 2 (interrupted, which a collection error
    gives) are bad when the report shows a target, or its file, failed; 1 without one is good
    (another test in those files failed) and 2 without one is unclear; 1 or 2 with a missing or
    unreadable report is unclear. Any other code or a timeout (None) is unclear: a host fault
    never answers.
```

**A2-G1** (`scripts/nightly_gate.py`: the refusals and the leftover's removal become `claim_bisect_worktree`, its identity query runs in the nightly worktree through `--git-dir`, the add is `open_bisect_worktree` alone, and the removal removes only what git lists: findings 2 and 3)

SEARCH:
```
def open_bisect_worktree(runner: NightlyRunner, options: BisectOptions, commit: str) -> None:
    """Create the bisect worktree detached at ``commit``, removing a leftover one first.

    ``BisectRefused`` before any change: the main checkout (the git common directory's parent),
    the nightly worktree, a path inside the git common directory, a directory that is not one of
    the repository's worktrees, or a worktree of another repository.
    """
    path, worktree = options.bisect_worktree, options.worktree
    lock = gate_lock_path(runner, worktree)
    common = lock.parent
    if (
        _same_path(path, worktree)
        or _same_path(path, common.parent)
        or path.resolve().is_relative_to(common)
    ):
        raise BisectRefused(f"the bisect may not use {path}")
    listed = _registered(runner.git(worktree, ["worktree", "list", "--porcelain"]), path)
    if path.exists():
        if not listed:
            raise BisectRefused(f"{path} exists but is not a worktree of this repository")
        if not _same_path(gate_lock_path(runner, path), lock):
            raise BisectRefused(f"{path} is a checkout of another repository")
    if listed:
        runner.git(worktree, ["worktree", "remove", "--force", str(path)])
    runner.git(worktree, ["worktree", "add", "--detach", str(path), commit])


def close_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> str:
    """Remove the bisect worktree: "" or why not (the next bisect removes a leftover one first)."""
    try:
        runner.git(
            options.worktree, ["worktree", "remove", "--force", str(options.bisect_worktree)]
        )
    except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded in the bisect's error
        LOG.warning("the bisect worktree was not removed: %s", exc)
        return f"the bisect worktree was not removed: {exc}"
    return ""
```
REPLACE:
```
def _checkout_common_dir(runner: NightlyRunner, cwd: Path, checkout: Path) -> Path:
    """``checkout``'s git common directory, asked from ``cwd`` through ``checkout``'s ``.git``
    entry (git resolves a ``.git`` file given as ``--git-dir``), so no git command runs inside
    ``checkout``."""
    raw = runner.git(
        cwd, [f"--git-dir={checkout / '.git'}", "rev-parse", "--git-common-dir"]
    ).strip()
    path = Path(raw)
    if not path.is_absolute():
        path = cwd / path
    return path.resolve()


def claim_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> None:
    """Check that the bisect may use its worktree path, and remove a leftover bisect worktree.

    ``BisectRefused`` before any change: the main checkout (the git common directory's parent),
    the nightly worktree, a path inside the git common directory, a directory that is not one of
    the repository's worktrees, or a worktree of another repository. Every git command runs in
    the nightly worktree.
    """
    path, worktree = options.bisect_worktree, options.worktree
    lock = gate_lock_path(runner, worktree)
    common = lock.parent
    if (
        _same_path(path, worktree)
        or _same_path(path, common.parent)
        or path.resolve().is_relative_to(common)
    ):
        raise BisectRefused(f"the bisect may not use {path}")
    listed = _registered(runner.git(worktree, ["worktree", "list", "--porcelain"]), path)
    if path.exists():
        if not listed:
            raise BisectRefused(f"{path} exists but is not a worktree of this repository")
        if not _same_path(_checkout_common_dir(runner, worktree, path), common):
            raise BisectRefused(f"{path} is a checkout of another repository")
    if listed:
        runner.git(worktree, ["worktree", "remove", "--force", str(path)])


def open_bisect_worktree(runner: NightlyRunner, options: BisectOptions, commit: str) -> None:
    """Create the bisect worktree detached at ``commit``, after ``claim_bisect_worktree``.

    A failed add may still leave the worktree registered (git keeps one whose post-checkout hook
    failed), so the caller owns the path from before this call (``close_bisect_worktree``).
    """
    runner.git(
        options.worktree, ["worktree", "add", "--detach", str(options.bisect_worktree), commit]
    )


def close_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> str:
    """Remove the bisect worktree if git lists it: "" or why not (the next bisect removes a
    leftover one first). A path git does not list is never removed."""
    path = options.bisect_worktree
    try:
        if not _registered(
            runner.git(options.worktree, ["worktree", "list", "--porcelain"]), path
        ):
            return ""
        runner.git(options.worktree, ["worktree", "remove", "--force", str(path)])
    except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded in the bisect's error
        LOG.warning("the bisect worktree was not removed: %s", exc)
        return f"the bisect worktree was not removed: {exc}"
    return ""
```

**A2-G2** (`nightly_gate.py`, `_Prober._attempt`: the time left is read again after the lock and the census; finding 1)

SEARCH:
```
                else:
                    others = runner.pytest_processes()
                    if not others:
                        return self._run(commit, present, min(BISECT_RUN_TIMEOUT, remaining))
                    LOG.info("the bisect waits: another pytest is running: %s", others[0][:200])
```
REPLACE:
```
                else:
                    others = runner.pytest_processes()
                    if not others:
                        # The lock and the census take time (the census took 1.2 s on the
                        # Captain's host): the floor and the timeout use the time left after both.
                        left = (self.options.deadline - runner.now()).total_seconds()
                        if left < BISECT_MIN_RUN_SECONDS:
                            return (
                                nb.Answer("stopped", detail="the bisect's time budget ran out"),
                                False,
                            )
                        return self._run(commit, present, min(BISECT_RUN_TIMEOUT, left))
                    LOG.info("the bisect waits: another pytest is running: %s", others[0][:200])
```

**A2-G3** (`nightly_gate.py`, `run_bisect`'s docstring)

SEARCH:
```
    """One bisect's record. A fault is an ``error`` bisect, never a missing one. The bisect worktree
    is removed on every path after it was created, and never when it was refused."""
```
REPLACE:
```
    """One bisect's record. A fault is an ``error`` bisect, never a missing one. Once every refusal
    check has passed, the bisect worktree is removed on every path whenever git lists it, also
    after a failed ``worktree add`` that created it; a refused path is never removed."""
```

**A2-G4** (`nightly_gate.py`, `run_bisect`: ownership starts after the refusals and before the add; finding 2)

SEARCH:
```
            else:
                open_bisect_worktree(runner, options, plan.bad)
                opened = True
                result = nb.search(
```
REPLACE:
```
            else:
                claim_bisect_worktree(runner, options)
                # Every refusal passed: the path is the bisect's own from here, before the add,
                # because a failed add may leave the worktree registered.
                opened = True
                open_bisect_worktree(runner, options, plan.bad)
                result = nb.search(
```

**A2-D1** (`docs/development/nightly-gate.md`, the red procedure's step 2: finding 1's document half)

SEARCH:
```
2. Otherwise read the bisect lines the status command prints under the red night (*The automated bisect*, below). Until the bisect has recorded they read `none recorded for this night yet`; it ends at most 2 hours after the night is recorded, and the launcher refuses a `--now` night (exit 4) while it runs.
```
REPLACE:
```
2. Otherwise read the bisect lines the status command prints under the red night (*The automated bisect*, below). Until the bisect has recorded they read `none recorded for this night yet`; its last run is stopped at the latest 2 hours after the night is recorded (removing its worktree and writing its record follow), and the launcher refuses a `--now` night (exit 4) while it runs.
```

**A2-D2** (`docs/development/nightly-gate.md`, the manual bisect's block 4: the citation pinned; finding 5)

SEARCH:
```
**4. One step.** Paste this block, read git's answer, and paste it again until git names the first bad commit ([git-bisect](https://git-scm.com/docs/git-bisect)):
```
REPLACE:
```
**4. One step.** Paste this block, read git's answer, and paste it again until git names the first bad commit ([git-bisect, git 2.53.0](https://github.com/git/git/blob/v2.53.0/Documentation/git-bisect.adoc)):
```

**A2-T1** (`tests/test_ad1391_nightly_bisect.py`, `FakeRunner`'s docstring)

SEARCH:
```
    working-directory name. ``root`` is the main checkout (the default common directory's parent):
    as real git does, ``worktree remove`` refuses it.
    """
```
REPLACE:
```
    working-directory name, or per checkout name when asked with ``--git-dir=<checkout>/.git``.
    ``root`` is the main checkout (the default common directory's parent): as real git does,
    ``worktree remove`` refuses it and any path the fake does not list. ``census_seconds`` is the
    time each census takes; ``fail_add`` plants a failing ``worktree add``: ``"before"`` it
    creates anything, or ``"after"`` it created and registered the worktree (as git does when a
    post-checkout hook fails).
    """
```

**A2-T2** (`FakeRunner.__init__`: two parameters)

SEARCH:
```
        fail_remove: bool = False,
        run_seconds: float = 30.0,
    ) -> None:
```
REPLACE:
```
        fail_remove: bool = False,
        run_seconds: float = 30.0,
        census_seconds: float = 0.0,
        fail_add: str | None = None,
    ) -> None:
```

**A2-T3** (`FakeRunner.__init__`'s assignments and `git`'s `--git-dir` identity query)

SEARCH:
```
        self.fail_remove = fail_remove
        self.run_seconds = run_seconds
```
REPLACE:
```
        self.fail_remove = fail_remove
        self.run_seconds = run_seconds
        self.census_seconds = census_seconds
        self.fail_add = fail_add
```

SEARCH:
```
        self.calls.append(("git", Path(cwd).name, *args))
        if args == ["rev-parse", "--git-common-dir"]:
```
REPLACE:
```
        self.calls.append(("git", Path(cwd).name, *args))
        if args[0].startswith("--git-dir="):
            assert args[1:] == ["rev-parse", "--git-common-dir"], args
            checkout = Path(args[0][len("--git-dir="):]).parent
            self._inside(checkout)
            return f"{self.commons.get(checkout.name, self.root / 'common')}\n"
        if args == ["rev-parse", "--git-common-dir"]:
```

**A2-T4** (`FakeRunner.git`: a failing `worktree add`)

SEARCH:
```
        if args[:3] == ["worktree", "add", "--detach"]:
            path = Path(args[3])
            self._inside(path)
            path.mkdir(parents=True, exist_ok=True)
            self.listed.append(path)
            return ""
```
REPLACE:
```
        if args[:3] == ["worktree", "add", "--detach"]:
            path = Path(args[3])
            self._inside(path)
            if self.fail_add == "before":
                raise RuntimeError("git worktree add exited 128: planted")
            path.mkdir(parents=True, exist_ok=True)
            self.listed.append(path)
            if self.fail_add == "after":
                raise RuntimeError("git worktree add exited 1: planted post-checkout hook")
            return ""
```

**A2-T5** (`FakeRunner.git`: as real git does, `worktree remove` refuses a path it does not list)

SEARCH:
```
            if path.resolve() == self.root:
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is a main working tree")
            if self.fail_remove:
```
REPLACE:
```
            if path.resolve() == self.root:
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is a main working tree")
            if not any(entry.resolve() == path.resolve() for entry in self.listed):
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is not a working tree")
            if self.fail_remove:
```

**A2-T6** (`FakeRunner.pytest_processes`: the census takes time)

SEARCH:
```
    def pytest_processes(self) -> list[str]:
        self.calls.append(("census", self.holding))
        return self.census.pop(0) if self.census else []
```
REPLACE:
```
    def pytest_processes(self) -> list[str]:
        self.calls.append(("census", self.holding))
        self.clock += timedelta(seconds=self.census_seconds)
        return self.census.pop(0) if self.census else []
```

**A2-T7** (the working-directory test, fresh and leftover: finding 3; kills P2a-M52)

SEARCH:
```
def test_the_bisect_runs_only_its_git_commands_and_only_in_its_two_worktrees(tmp_path: Path) -> None:
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path)
    ng.run_bisect(_options(tmp_path), runner)
    allowed = {"rev-parse", "rev-list", "worktree list", "worktree add", "worktree remove", "checkout", "ls-tree"}
    for call in runner.calls:
        if call[0] != "git":
            continue
        cwd, args = call[1], call[2:]
        word = " ".join(args[:2]) if args[0] == "worktree" else args[0]
        assert word in allowed, args
        assert cwd == ("worktree-bisect" if args[0] in ("checkout", "ls-tree") else "worktree"), call
        if args[0] == "worktree" and args[1] == "remove":
            assert args[3] == str(tmp_path / "worktree-bisect")
```
REPLACE:
```
@pytest.mark.parametrize("leftover", [False, True], ids=["fresh", "leftover"])
def test_the_bisect_runs_only_its_git_commands_and_only_in_its_two_worktrees(
    tmp_path: Path, leftover: bool
) -> None:
    """Every git command but ``checkout`` and ``ls-tree`` runs in the nightly worktree, also a
    leftover's identity query, which names the leftover with ``--git-dir`` (P2a-M52)."""
    _ledger(tmp_path)
    bisect = tmp_path / "worktree-bisect"
    if leftover:
        bisect.mkdir()
    runner = FakeRunner(tmp_path, listed=[bisect] if leftover else [])
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.outcome == "culprit"
    allowed = {"rev-parse", "rev-list", "worktree list", "worktree add", "worktree remove", "checkout", "ls-tree"}
    identity = [f"--git-dir={bisect / '.git'}", "rev-parse", "--git-common-dir"]
    asked = 0
    for call in runner.calls:
        if call[0] != "git":
            continue
        cwd, args = call[1], list(call[2:])
        if args[0].startswith("--git-dir="):
            assert (cwd, args) == ("worktree", identity), call
            asked += 1
            continue
        word = " ".join(args[:2]) if args[0] == "worktree" else args[0]
        assert word in allowed, args
        assert cwd == ("worktree-bisect" if args[0] in ("checkout", "ls-tree") else "worktree"), call
        if args[0] == "worktree" and args[1] == "remove":
            assert args[3] == str(bisect)
    assert asked == int(leftover)
```

**A2-T8** (the refusal test's docstring names the function that now holds the guards)

SEARCH:
```
    """Each case is refused by exactly one guard of ``open_bisect_worktree``, the one its id names.
```
REPLACE:
```
    """Each case is refused by exactly one guard of ``claim_bisect_worktree``, the one its id names.
```

**A2-T9** (two new tests: the budget read again, findings 1, and a failed add, finding 2)

SEARCH:
```
    assert [run[3] for run in _runs(runner)] == [ng.BISECT_RUN_TIMEOUT, ng.BISECT_RUN_TIMEOUT, 600.0]
    assert (record.outcome, record.culprit, record.suspects) == ("out-of-budget", None, LINE[:4])
    assert record.steps[-1]["verdict"] == "stopped"
```
REPLACE:
```
    assert [run[3] for run in _runs(runner)] == [ng.BISECT_RUN_TIMEOUT, ng.BISECT_RUN_TIMEOUT, 600.0]
    assert (record.outcome, record.culprit, record.suspects) == ("out-of-budget", None, LINE[:4])
    assert record.steps[-1]["verdict"] == "stopped"


@pytest.mark.parametrize(
    ("seconds_left", "lock", "waits", "first_timeout"),
    [
        pytest.param(700, [], [("lock",), ("census", True)], [695.0], id="run-shortened"),
        pytest.param(62, [], [("lock",), ("census", True)], [], id="no-run-left"),
        pytest.param(
            120,
            [False, False, False],
            [("lock-held",), ("sleep", ng.POLL_SECONDS, False), ("lock-held",), ("sleep", ng.POLL_SECONDS, False)],
            [],
            id="waits-past-the-deadline",
        ),
    ],
)
def test_the_budget_is_read_again_after_the_lock_and_the_census(
    tmp_path: Path,
    seconds_left: int,
    lock: list[bool],
    waits: list[tuple[Any, ...]],
    first_timeout: list[float],
) -> None:
    """The census takes 5 s here: the floor and the run's timeout use the time left after the lock
    and the census (P2a-M50, M51), and a bisect waiting for the lock stops at the floor without
    taking it (M25)."""
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, lock=lock, census_seconds=5.0)
    deadline = (START + timedelta(seconds=seconds_left)).astimezone(timezone.utc)
    record = ng.run_bisect(_options(tmp_path, deadline=deadline), runner)
    end = next((index for index, call in enumerate(runner.calls) if call[0] == "pytest"), len(runner.calls))
    assert [call for call in runner.calls[:end] if call[0] in ("lock-held", "lock", "census", "sleep")] == waits
    assert [run[3] for run in _runs(runner)][:1] == first_timeout
    if not first_timeout:
        assert (record.outcome, record.suspects) == ("out-of-budget", LINE)
        assert record.steps[-1]["verdict"] == "stopped"
```

SEARCH:
```
    assert record.outcome == "error" and record.error == "RuntimeError: planted"
    assert runner.calls[-1][2:4] == ("worktree", "remove") and not (tmp_path / "worktree-bisect").exists()
    assert ns.validate_bisect(record.payload()) == []
```
REPLACE:
```
    assert record.outcome == "error" and record.error == "RuntimeError: planted"
    assert runner.calls[-1][2:4] == ("worktree", "remove") and not (tmp_path / "worktree-bisect").exists()
    assert ns.validate_bisect(record.payload()) == []


@pytest.mark.parametrize(
    ("fail_add", "removes"),
    [
        pytest.param("after", 1, id="hook-failed-after-creating"),
        pytest.param("before", 0, id="nothing-created"),
    ],
)
def test_a_failed_worktree_add_is_removed_only_when_git_lists_it(
    tmp_path: Path, fail_add: str, removes: int
) -> None:
    """Git keeps a worktree whose post-checkout hook failed and still fails the add: the bisect
    owns the path once its refusals passed, so it removes what git lists (P2a-M53) and nothing git
    does not list (M54)."""
    _ledger(tmp_path)
    runner = FakeRunner(tmp_path, fail_add=fail_add)
    record = ng.run_bisect(_options(tmp_path), runner)
    assert record.outcome == "error" and record.error.startswith("RuntimeError: git worktree add exited")
    assert "not removed" not in record.error and _runs(runner) == []
    removed = [call for call in runner.calls if call[0] == "git" and call[2:4] == ("worktree", "remove")]
    assert len(removed) == removes
    assert not (tmp_path / "worktree-bisect").exists() and runner.listed == []
    assert ns.validate_bisect(record.payload()) == []
```

After A2: T-1 has 47 functions and collects 122 (116, plus one for the working-directory test's second case, three and two for the new tests); T-2 is unchanged (3 functions, 4 collected), and its `test_a_leftover_bisect_worktree_is_replaced` now runs the `--git-dir` identity query against real git (a wrong reading of git's answer refuses the leftover as another repository, and the test fails).

## 6. Tests (named) and the focused command

`tests/test_ad1391_nightly_bisect.py` (47 functions, 122 collected after amendment A2):

| Test | Property | Kills |
|---|---|---|
| `test_junit_key_is_pytests_own_mangling` (5) | the key equals pytest's `mangle_test_address` | M5 |
| `test_target_files_keep_each_test_file_once_in_order` | only `tests/**.py`, once, in order | M6 |
| `test_a_run_answers_from_its_exit_code_and_its_targets` (13) | section 2's verdict table | M1-M4 |
| `test_the_search_and_the_record_share_their_words` | one vocabulary in both modules | (control) |
| `test_the_range_is_the_red_night_and_the_newest_green_before_it` (9) | inputs and refusals from the ledger | M7-M9 |
| `test_the_search_names_every_planted_culprit_in_logarithmic_steps` (8) | every culprit position, lengths 1-8; reproduce, baseline first; confirm last; at most ceil(log2 n) searches | M12-M14 |
| `test_the_search_names_no_culprit_it_cannot_stand_behind` (9) | not-reproduced, good-fails, inconclusive, out-of-budget, unstable | M10-M13 |
| `test_a_commit_without_an_answer_is_skipped_for_its_neighbour` | the skip order | M15 |
| `test_a_range_left_without_answers_is_inconclusive` | all skipped | M15 |
| `test_an_empty_line_is_no_range` | no question asked | (control) |
| `test_the_search_imports_only_the_standard_library_it_needs` | pure module | (control) |
| `test_a_bisect_record_round_trips_through_its_ledger` | append, read, schema last | (control) |
| `test_an_invalid_bisect_record_is_refused` (11) | validation, refused before writing | M38, M39, M44 |
| `test_a_bisect_line_missing_a_field_or_torn_is_not_read` | whole-record rule, torn line | (control) |
| `test_each_outcome_reports_its_next_step` (10) | the report line and next step per outcome | (control) |
| `test_the_red_report_prints_the_newest_bisect_of_that_night` | newest, of that night only; exit 3 kept | M40 |
| `test_a_red_night_without_a_readable_bisect_still_reports` | none recorded; unreadable ledger degrades | M42 |
| `test_a_green_night_prints_no_bisect_line` | only under red | M41 |
| `test_the_bisect_names_the_planted_culprit_and_leaves_no_worktree` | the I/O path end to end; worktree at the red commit, removed | M45 |
| `test_the_bisect_runs_only_its_git_commands_and_only_in_its_two_worktrees` (2: `fresh`, `leftover`) | git words and working directories; a leftover's identity query runs in the nightly worktree with `--git-dir` | M52 (`leftover`) |
| `test_each_run_holds_the_gate_lock_after_an_empty_census_and_waits_without_it` | lock, census, sleep without the lock | M23, M24 |
| `test_a_bad_answer_beside_another_pytest_is_asked_again` | contested bad re-asked | M27, M37 |
| `test_two_contested_bad_answers_are_no_answer` | second contested bad is unclear | M28 |
| `test_an_unclear_run_is_asked_once_more` (2) | unclear re-asked once | (control) |
| `test_the_budget_ends_the_bisect_with_the_commits_in_doubt` | deadline, timeouts, narrowed suspects | M26 |
| `test_the_budget_is_read_again_after_the_lock_and_the_census` (3, A2) | the floor and the timeout use the time left after the lock and a 5 s census; a waiting bisect stops at the floor without taking the lock | M51 (`run-shortened`; M26 too), M50 (`no-run-left`), M25 (`waits-past-the-deadline`) |
| `test_the_bisect_after_a_red_night_stops_inside_the_tasks_limit` | the deadline's two bounds | M30 |
| `test_a_run_is_the_target_files_serially_under_the_wrappers_environment` | the command, the environment, the archive path, absent files not passed | M31, M32, M46 |
| `test_a_commit_without_any_target_file_answers_good_without_a_run` | no run where no target file exists | M29 |
| `test_a_bisect_worktree_it_may_not_use_is_refused_and_never_removed` (5) | refusals before any change; each case refused by the one guard its id names (the fake lists the main checkout and the nightly worktree, as real git does) | M18 (`main-checkout`, `nightly-worktree`, `another-repository`: the listed paths; after A2 the removal skips a path git does not list, so `inside-common` and `unregistered` no longer see M18), M19 `main-checkout`, M20 `nightly-worktree`, M48 `inside-common`, M21 `unregistered`, M49 `another-repository` |
| `test_a_leftover_bisect_worktree_is_removed_before_the_new_one` | leftover removed first | M22 |
| `test_the_bisect_worktree_is_removed_when_the_search_fails` | removal in `finally` | M45 |
| `test_a_failed_worktree_add_is_removed_only_when_git_lists_it` (2, A2) | a failed add that left the worktree registered is removed; one that left nothing is not touched and adds no removal error | M53 (`hook-failed-after-creating`), M54 (`nothing-created`), M45 |
| `test_a_worktree_that_cannot_be_removed_is_named_in_the_record` | removal failure recorded, outcome kept | (control) |
| `test_a_bisect_with_nothing_to_search_runs_nothing` (5) | refusals run nothing | M33 |
| `test_a_recorded_red_night_starts_its_bisect_after_the_record` | the seam: red recorded, then bisected | M16 |
| `test_a_night_that_is_not_red_starts_no_bisect` (3) | green, error, skipped | M16 |
| `test_a_bisect_that_raises_leaves_the_nights_exit_code` | log-and-degrade | M17 |
| `test_a_second_bisect_is_refused_by_the_bisect_lock` | exit 4 | M34 |
| `test_explicit_inputs_go_together` (3) | all or none | M35 |
| `test_the_bisect_options_belong_to_the_bisect_stage` | refused for other stages | M36 |
| `test_the_bisect_stage_bisects_explicit_inputs_as_a_manual_run` | manual record, nightly ledger untouched | (control) |
| `test_the_bisect_stage_reads_the_newest_red_night` | default inputs | (control) |
| `test_the_wrappers_public_helpers_stand_over_its_private_ones` | R-1 delegates | M43 |
| `test_the_system_runner_ends_a_run_past_its_timeout` | timeout ends the tree; Popen arguments | (control) |
| `test_the_system_runner_takes_the_wrappers_lock_and_census` | `GateLock`, census | (control) |
| `test_the_documents_bisect_command_reaches_the_bisect_stage` | the document's command parses | M47 |

`tests/test_ad1391_nightly_bisect_scratch.py` (3 functions, 4 collected): `test_the_nightly_bisect_finds_a_planted_failing_commit` (2: a merge that changes the source, a commit that adds a failing test; culprit named, six answers in order, the repository, its branch and the nightly worktree unchanged, the bisect worktree gone, no `refs/bisect`, no night status written), `test_a_failure_that_does_not_reproduce_names_no_culprit`, `test_a_leftover_bisect_worktree_is_replaced` (real `git worktree list --porcelain` parsing, the leftover's identity query through `git --git-dir=<leftover>/.git rev-parse --git-common-dir` after amendment A2, and `remove --force` with an untracked file). `_scratch` plants an empty `pytest.ini` in `tmp_path`, above every worktree and with none inside the repository, so only `--rootdir` keeps the node ids at `tests/...`: kills M46 (both planted-commit cases and the leftover test: the red commit answers good, `not-reproduced`).

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_bisect.py tests/test_ad1391_nightly_bisect_scratch.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_status.py tests/test_run_test_gate.py -q -n 0 -p no:randomly
```
Expected: all pass; 122 and 4 collected in the two new files (116 and 4 before amendment A2), 21 in the launcher file. The existing files' counts do not change.

## 7. Mutation rows

Not run by the Architect. Mutate in place (keep a `.mutbak`), run the first two files of the focused command (M43: add `tests/test_run_test_gate.py`; M47: the document), restore. One campaign of record: the sha256 of every file in section 3's step 2. Killed by at least the named tests.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| P2a-M0 | none | all pass |
| P2a-M1 | `if exit_code in (EXIT_OK, EXIT_NO_TESTS):` becomes `if exit_code in (EXIT_OK,):` | classify `nothing-collected` |
| P2a-M2 | `if exit_code == EXIT_FAILED:` becomes `if True:` | classify `interrupted-without-target` |
| P2a-M3 | in `junit_failures`, delete ` or junit_key(nodeid.split("::", 1)[0]) in failed` | classify `file-did-not-collect` |
| P2a-M4 | `child.tag in ("failure", "error")` becomes `child.tag == "failure"` | classify `target-errored` |
| P2a-M5 | in `junit_key`, delete `names[-1] += bracket + params` | the junit-key test |
| P2a-M6 | in `target_files`, `not parts & {".", ".."}` becomes `True` | the target-files test |
| P2a-M7 | `if node not in listed` becomes `if True` | ranges `newest-green-before-newest-red`, `all-flake-listed` |
| P2a-M8 | `for position in range(index - 1, -1, -1):` becomes `for position in range(len(rows) - 1, -1, -1):` | ranges `a-green-after-the-red-is-not-its-base` |
| P2a-M9 | `if good == bad:` becomes `if False:` | ranges `same-commit` |
| P2a-M10 | delete the `if first.verdict == "good":` branch (both lines) | outcomes `passes-at-the-red-commit` |
| P2a-M11 | delete the `if base.verdict == "bad":` branch | outcomes `fails-at-the-green-commit` |
| P2a-M12 | delete the whole `for commit, expected in ...` confirmation loop | the logarithmic test, outcomes `culprit-passes-on-rerun` |
| P2a-M13 | `parent = good if low < 0 else candidates[low]` becomes `parent = good` | outcomes `parent-fails-on-rerun` |
| P2a-M14 | in `_next_index`, `middle = (low + high) // 2` becomes `middle = low + 1` | the logarithmic test |
| P2a-M15 | `skipped.add(index)` becomes `low = index` | the skip test |
| P2a-M16 | in `_run_stage`, `recorded[0].verdict == "red"` becomes `recorded[0].verdict != "red"` | the red-seam test, the not-red test |
| P2a-M17 | in `_run_stage`, replace the `try:`/`except` around `bisect_after_red` with the bare call | the raises test |
| P2a-M18 | in `run_bisect`, move `opened = True` above `claim_bisect_worktree(runner, options)` (amendment A2; before it, above `open_bisect_worktree(...)`) | the refusal test's listed cases `main-checkout`, `nightly-worktree`, `another-repository` (a `worktree remove` call) |
| P2a-M19 | `or _same_path(path, common.parent)` becomes `or False` | refusal `main-checkout` (listed, so `if not listed:` cannot refuse it; the fake's `worktree remove` of the main checkout fails as real git's does) |
| P2a-M20 | `_same_path(path, worktree)` (first operand of the refusal) becomes `False` | refusal `nightly-worktree` |
| P2a-M21 | `if not listed:` becomes `if False:` | refusal `unregistered` |
| P2a-M22 | `if listed:` becomes `if False:` | the leftover test |
| P2a-M23 | `if not others:` becomes `if True:` | the lock/census test |
| P2a-M24 | indent the final `runner.sleep(POLL_SECONDS)` of `_attempt` into the `with` block | the lock/census test (a sleep holding the lock) |
| P2a-M25 | `if remaining < BISECT_MIN_RUN_SECONDS:` (the loop's first check, before the lock) becomes `if False:` | after A2: the budget-again test `waits-past-the-deadline` (the check under the lock catches it otherwise, so the older budget test no longer kills it) |
| P2a-M26 | `min(BISECT_RUN_TIMEOUT, left)` becomes `BISECT_RUN_TIMEOUT` (before A2: `min(BISECT_RUN_TIMEOUT, remaining)`) | the budget test |
| P2a-M27 | in `__call__`, delete ` or (answer.verdict == "bad" and contested)` | the asked-again test |
| P2a-M28 | delete the `if answer.verdict == "bad" and contested:` block after the second attempt | the two-contested test |
| P2a-M29 | `if not present:` becomes `if False:` | the no-target-file test |
| P2a-M30 | `min(runner.now() + BISECT_BUDGET, night_started + NIGHT_LIMIT)` becomes `runner.now() + BISECT_BUDGET` | the task-limit test |
| P2a-M31 | delete `env["PROBOS_PYTHON"] = str(python)` | the command/environment test |
| P2a-M32 | delete the `for override in ...PYTEST_CONFIG_OVERRIDES:` loop | the command/environment test |
| P2a-M33 | `return line if parent == good else None` becomes `return line` | nothing-to-search `off-the-first-parent-line` |
| P2a-M34 | in `_bisect_under_lock`, the `stack.enter_context(...GateLock(...BISECT_LOCK_NAME))` line becomes `pass` | the bisect-lock test |
| P2a-M35 | `if any(explicit) and not all(explicit):` becomes `if False:` | the inputs test |
| P2a-M36 | `if args.stage != "bisect" and _bisect_arguments(args):` becomes `if False:` | the options-belong test |
| P2a-M37 | in `_run`, `contested = bool(runner.pytest_processes())` becomes `contested = False` | the asked-again test |
| P2a-M38 | in `validate_bisect`, `if (outcome == "culprit") != _is_object_id(payload["culprit"]):` becomes `if False:` | invalid `culprit-missing`, `culprit-without-outcome` |
| P2a-M39 | `elif red is None and trigger == "red-night":` becomes `elif False:` | invalid `red-night-without-run` |
| P2a-M40 | in `bisect_lines`, `reversed(rows)` becomes `rows` | the newest-bisect test |
| P2a-M41 | in `main`, `if payload["verdict"] == "red":` (the bisect report) becomes `if True:` | the green-night test |
| P2a-M42 | in `_bisect_report`, `except OSError as exc:` becomes `except ValueError as exc:` | the unreadable-ledger test |
| P2a-M43 | `return _running_pytest_processes()` in `running_pytest_processes` becomes `return []` | the public-helpers test |
| P2a-M44 | in `_step_problems`, `if not _is_seconds(step["seconds"]):` becomes `if False:` | invalid `step-seconds` |
| P2a-M45 | in `run_bisect`'s `finally`, `if opened:` becomes `if False:` | the planted-culprit test (worktree gone), the search-fails test |
| P2a-M46 | in `bisect_command`, delete `f"--rootdir={worktree}",` | the command test; the scratch planted-commit test (both cases: the planted `tmp_path/pytest.ini` becomes the rootdir, node ids read `nightly-bisect/tests/...`, the red commit answers good) and the scratch leftover test |
| P2a-M47 | the document: `nightly_gate.py --stage bisect` becomes `nightly_gate.py --stage run` | the document-command test |
| P2a-M48 | `or path.resolve().is_relative_to(common)` becomes `or False` | refusal `inside-common` |
| P2a-M49 | `if not _same_path(_checkout_common_dir(runner, worktree, path), common):` becomes `if False:` (before A2: `if not _same_path(gate_lock_path(runner, path), lock):`) | refusal `another-repository` |
| P2a-M50 | in `_attempt`, `if left < BISECT_MIN_RUN_SECONDS:` becomes `if False:` | the budget-again test `no-run-left` (a run would start with 57 s left) |
| P2a-M51 | `min(BISECT_RUN_TIMEOUT, left)` becomes `min(BISECT_RUN_TIMEOUT, remaining)` (the value read before the lock and the census) | the budget-again test `run-shortened` (700, not 695) |
| P2a-M52 | in `claim_bisect_worktree`, `_checkout_common_dir(runner, worktree, path)` becomes `gate_lock_path(runner, path).parent` (the query in the leftover, as before A2) | the working-directory test `leftover` |
| P2a-M53 | in `run_bisect`, move `opened = True` below `open_bisect_worktree(runner, options, plan.bad)` (the order before A2) | the failed-add test `hook-failed-after-creating` (the worktree stays) |
| P2a-M54 | in `close_bisect_worktree`, `if not _registered(` becomes `if False and not _registered(` | the failed-add test `nothing-created` (a removal of an unlisted path, and its error in the record) |

**Rows to rerun after the 2026-12-02 amendment** (T-1's refusal test and fake, T-2's `_scratch` changed): P2a-M0 (baseline), M18, M19, M20, M21, M48, M49 (the refusal test's rows), M46 (its scratch killers changed). The fake's new branch (removing the main checkout fails) is reached only when a mutant lets the main checkout through; no other test removes it, so every other row's named killer is unchanged and the campaign of record keeps its result, although the T-1 and T-2 file hashes change (record the new sha256 of both with the reruns).

**Rows to run after amendment A2** (on the A2 candidate; record the sha256 of every file A2 changes: `nightly_bisect.py`, `nightly_gate.py`, the document, T-1): P2a-M0 (baseline), the new rows M50 to M54, and the rows whose code or killer changed: M18 (new anchor, three killer cases), M19, M20, M21, M22, M48, M49 (their guards moved into `claim_bisect_worktree`, and the fake's `--git-dir` and unlisted-removal branches are new), M23, M24, M25, M26 (the `_attempt` block changed; M25's killer moved), M45 (the removal now lists first). A2-B1 changes only a docstring of `nightly_bisect.py`, so M1 to M15 keep their result; M16, M17, M27 to M44, M46 and M47 touch no changed code or killer and keep theirs. The document's hash changes only in two sentences M47 does not read.

## 8. Gate, live acceptance and completion

**B4a's gate** is the batch's one receipted canonical gate on the frozen head that holds S2b and P2a: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-b4a --receipt logs/gates/ad-1391-b4a.receipt.json`, at the worker count the Gate workers standing order and the Architect's charge thresholds on #1968 give, with anything S2b's contract adds for its half. P2a adds no gate step.

**Live acceptance (the orchestrator, after the Diff Reviewer and before the gate; it changes no tracked file of the frozen head).** Run it when no gate holds the lock (it takes the real gate lock per run and waits on the real census). `$W` is B4a's worktree, `$H` its frozen head:

1. `git -C $W worktree add -b scratch/ad1391-p2a-accept D:\ProbOS-worktrees\p2a-accept $H`. In `D:\ProbOS-worktrees\p2a-accept`, three commits on that branch: `scratch-a.txt` (any text); `tests/test_ad1391_p2a_planted.py` holding `def test_planted():` / `    assert False` (record its id as `$B`); `scratch-c.txt` (record as `$C`). Never push the branch.
2. Note `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-ledger.jsonl`'s line count and `status.json`'s modification time (if they exist), and `git -C D:\ProbOS status --porcelain`.
3. Run: `D:\ProbOS\.venv\Scripts\python.exe $W\scripts\nightly_gate.py --stage bisect --state-root $env:LOCALAPPDATA\ProbOS-gate\p2a-accept --worktree D:\ProbOS-worktrees\p2a-accept --python D:\ProbOS\.venv\Scripts\python.exe --good $H --bad $C --nodeid tests/test_ad1391_p2a_planted.py::test_planted`.
4. Accept when: exit 0; `$env:LOCALAPPDATA\ProbOS-gate\p2a-accept\bisect-ledger.jsonl` holds one record with `outcome` `culprit`, `culprit` = `$B`, `trigger` `manual`, steps `reproduce, baseline, search, search, confirm, confirm` (three of them with a pytest exit code: `$C`, `$B`, `$B`); `D:\ProbOS-worktrees\p2a-accept-bisect` does not exist and `git -C $W worktree list` does not list it; step 2's three readings are unchanged; nothing under `%LOCALAPPDATA%\ProbOS\data` is named in `nightly-gate.log` or the record.
5. Clean up: `git -C $W worktree remove D:\ProbOS-worktrees\p2a-accept`, `git -C $W branch -D scratch/ad1391-p2a-accept`; copy the record into the gate report, then delete `%LOCALAPPDATA%\ProbOS-gate\p2a-accept`.

A failure in step 4 is a hard stop for the Architect with the record and `nightly-gate.log`. The automated path after a real red night is proven by `test_a_recorded_red_night_starts_its_bisect_after_the_record` only: no red night is planted on main.

**#1968:** closure row 3's P2a is ticked when B4a merges; the status comment's P2a line names this contract.

## 9. Tracking

**C-1** (`PROGRESS.md`, the end of AD-1391's entry). The SEARCH is the entry's own last bullet. At this base that is S1c1's bullet, line 48 (below). If S2b's commit has added its bullet after it, the SEARCH is S2b's bullet line as committed instead (it occurs once), and the REPLACE is that line followed by the P2a bullet; either way the P2a bullet ends the entry.

SEARCH:
```
- **S1c1, changed modules and test-side files hop once to their importers; the drift and smoke sets (shadow-only).** An added or modified `src/probos` module, measured or not, and every changed test file or `tests/` helper keep their own evidence and add one hop of importers: the test files that import it, every test under a `conftest.py` that imports it, the map's tests of a measured module that imports it; a `tests/` helper is followed to its own importers. An edit inside function bodies hops too: a module may call its own functions at import, and the map keeps no import-time lines, so body-only narrowing waits for a capture that keeps them. The import graph follows `import`, `from` (relative ones resolved as Python does) and loader calls with a constant name (`name=`, a relative name with a constant `package`, a constant `fromlist`): `import_module` and the builtin loader under any of its three spellings, through every binding a name has in any scope (imports and assignments of a loader); a wildcard import (`from m import *`, or `"*"` in a `fromlist`), a constant-name call it cannot resolve exactly, or a file it cannot parse, makes every hop full, and a computed name or a loader passed around as a value is not followed. A file whose dotted name is ambiguous (two tracked files share it, or a proper prefix of it names a tracked file that is not an `__init__.py`, as `plain/child.py` beside `plain.py`) is no target and is listed in `ambiguous`; while any tracked file is ambiguous, every hop is doubt (`unknown-module`), whatever other evidence a path has. An importer that cannot be related (a script, an unmeasured module, a helper from which no test file, `conftest.py` or measured module is reachable, as in a closed import cycle) makes the run full. Test files changed since the map's base are always selected, and a stale context is dropped only when exactly one test file owns it and that file changed (above 150 changed, `map-stale`); `tests/test_config.py` and `tests/test_events.py` join every selected run. The hub patterns, `wide-reach` and the narrowed deletion and rename rules (S1c2) are not built; each only keeps runs fuller. Contract `prompts/ad-1391-s1c1-module-level-edits.md`.
```
REPLACE: the same line, then:
```
- **P2a, the nightly bisect.** After a red night is recorded, the run stage looks for the merge that made its failing tests fail (those not flake-listed), between the newest green night before it and the red commit on main's first-parent line. In its own worktree beside the nightly's (`nightly-bisect`, created at the red commit and removed after; never the main checkout or the nightly worktree), it runs the target files serially (`python -m pytest`, the wrapper's collection settings, `--rootdir` the worktree, `PYTHONPATH` its `src`), one run at a time under the gate lock and only while no other pytest runs. It asks the red commit, then the green one, then a binary search that skips a commit giving no answer, then the culprit and the merge before it again; a contested or unclear answer is asked once more, a host fault never answers, and it starts no run after 2 h or 5 h 30 min after the night began. The outcome (`culprit`, `not-reproduced`, `good-fails`, `unstable`, `inconclusive`, `out-of-budget`, `no-range`, `no-targets`, `flake-listed`, `error`) is one line of `bisect-ledger.jsonl` beside the nightly ledger; the status command prints the newest one under the red night with the next step. The night's record, its exit code and the merge check never wait for it or change. `--stage bisect` runs one by hand (the newest red night, or `--good`, `--bad`, `--nodeid`). `run_test_gate.py` gains five public names over its private helpers; the red procedure in `docs/development/nightly-gate.md` reads the bisect first and keeps the manual bisect as the fall-back. A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
```

**C-2** (`DECISIONS.md:124`; the SEARCH occurs once, and stays once after S2b if S2b inserts before it too)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *P2a: the bisect runs after the red night is recorded, never before.* The merge freeze takes effect the moment the night is red; the bisect only names what to revert. A fault in it is an `error` bisect or a log line, never a change to the night's record or exit code.
- *P2a: one answer is the failing files, serially, outside the wrapper.* A full gate per step would take about 42 minutes each; the files' run is diagnostic, never gate evidence. It takes the gate lock for each run and starts only while no other pytest runs, so it never shares the host with a gate or a lane's tests; a failing answer from a run that another pytest overlapped is asked again.
- *P2a: no culprit without a repeat.* The culprit and the merge before it are asked a second time; an answer that does not repeat is `unstable`. A host fault (a pytest exit other than 0, 1, 2 and 5, a timeout, or exit 1 or 2 without a readable report) is never an answer, and a commit without one is skipped. A failure that does not reproduce serially at the red commit, or that fails at the green commit too, names no culprit and goes to the flake path.
- *P2a: its own search, not `git bisect`.* `git bisect run` counts any exit code from 1 to 127 except 125 as bad ([git-bisect at v2.53.0](https://github.com/git/git/blob/v2.53.0/Documentation/git-bisect.adoc)), so a pytest usage or internal error would answer "bad", and it keeps state in the repository. The search is a pure function over main's first-parent line with an injected probe; the record is its own ledger, because ledger lines are never rewritten and the night is recorded first.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

**The AD ledger pair** is regenerated, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: the `PROGRESS.md:<line>` references C-1 shifts, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else is a hard stop. `docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

- **(a) No push, no foreign tree.** The bisect's git commands are exactly section 2's; `checkout` and `ls-tree` run only in the bisect worktree, every other command in the nightly worktree, including a leftover's identity query (`--git-dir=<bisect worktree>/.git rev-parse --git-common-dir`); `SystemRunner.git` still refuses the four words. `worktree remove --force` names only the bisect path and runs only after every refusal check passed: for a leftover, or in the `finally` when `git worktree list` names the path (also after a failed `worktree add` that created it); never for a refused path or a path git does not list.
- **(b) The night first.** `_run_stage` records the night under `nightly.lock` before any bisect call; only a recorded `red` verdict starts one; the stage's exit code is the record's, whatever the bisect does.
- **(c) Host safety.** Every `run_pytest` call happens inside the gate lock, after an empty census; every sleep happens outside it; the census runs again under the lock after the run; a contested bad and an unclear answer are each asked once more, and a second contested bad is unclear.
- **(d) Budget.** No run starts with less than `BISECT_MIN_RUN_SECONDS` before the deadline, read after the gate lock is taken and the census has run; each timeout is at most the time left at that reading; a bisect waiting for the lock or the census stops at the floor without taking the lock; the document claims no bound for git, the worktree's removal or the record's write after the last run; after a red night the deadline is at most `NIGHT_LIMIT` after the night's start.
- **(e) Answers.** `classify_run` matches section 2's table, and its docstring says the same; a timeout or a crash code never answers good or bad, and neither does exit 1 or 2 with a missing or unreadable report (exits 0 and 5 answer good from the exit code alone, without the report); a target is matched by pytest's own JUnit mangling.
- **(f) Records.** `BisectRecord` validates whole on append and on read; both ledgers share one append and one read path and stay append-only; `NightlyStatus`, `validate_status` and `--check-merge`'s exit codes are unchanged; the report prints the newest bisect of that red night only, and an unreadable bisect ledger never changes the exit code.
- **(g) Wrapper.** R-1 adds names that delegate to the private ones and changes no behaviour of `run_test_gate.py`.
- **(h) Hermetic tests.** T-1 writes only under `tmp_path` and runs no real git, pytest or sleep; T-2 runs real git with empty configuration files and no inherited `GIT_` variable, and real pytest only on the scratch repository; neither reads `LOCALAPPDATA`.
- **(i) The document agrees with the code.** Paths (`nightly-bisect`, `bisect-ledger.jsonl`, `bisect.lock`), times (2 h, 5 h 30 min, 20 minutes, 60 seconds), the outcome table and the hand command match the code; the red procedure's steps and the manual bisect's references to them are numbered consistently; every sentence it adds or edits about git, pytest or Python carries a pinned citation or is deleted (section 5's rule).
- **(j) Scope.** The files in the header's list and the ledger pair; L-1 is the launcher test's only change.

Consumers that must accept it: the scheduled task's run stage (S4b2, through S4c's launcher); `nightly_status.py --check-merge` before every merge (exit codes unchanged); S5, which turns the red procedure into a standing order; P2b's hand-compiled week report (the culprit per red night); S2b in the same batch (no shared line).

## 11. What this does NOT change

The nightly record and its schema, `classify_manifest`, the re-vouch, the launcher and its locks, the wrapper's behaviour, the selector, the map hook (S2b), the flake record and `gate_flake_record.py`, the task registration, any standing order or `.github/` file (S5), `mkdocs.yml`, anything under `src/`. No worktree, branch, scheduled task or `%LOCALAPPDATA%` file is created by the Builder.

## 12. Acceptance criteria

1. R-1, S-1 to S-5, G-1 to G-9, D-1 to D-9, L-1, C-1 and C-2 each match once on S2b's commit; B-1, T-1 and T-2 create the three files; amendment A2's blocks (A2-B1, A2-G1 to A2-G4, A2-D1, A2-D2, A2-T1 to A2-T9) each match once after them, and once on the round-1 candidate `59ebbac6`; the ledger regenerates with `--check` exit 0.
2. The focused command passes; the new files collect 122 and 4, the launcher file 21.
3. P2a-M1 to M54 are killed as section 7 says (the campaign of record, with the reruns after the first amendment and the rows to run after A2).
4. Section 8's live acceptance passes, run by the orchestrator; B4a's gate is green.
5. Section 10's properties hold.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-02, at `6b30f771`)

`git rev-parse HEAD` = `6b30f771c9f0f73b2c056ce3fa791ed83b01539f`; `git status --short` empty; the last commit touching `nightly_gate.py`, `nightly_status.py`, `run_test_gate.py`, the document and the launcher test is `045de54d`.

| Claim | Command | Hit |
|---|---|---|
| the run stage records before anything else, under `nightly.lock` | read `scripts/nightly_gate.py:716-743` | `record_night` ledger then status; `_record_under_lock`; `_run_stage` one line |
| G-1, G-2, G-3 anchors | read `nightly_gate.py:23-26`, `:75`, `:109-110` | `error night.` / blank / `The processes the nightly spawns...`; `ns = _load(...)`; `_CLOCK`, `_NO_WINDOW` |
| G-4, G-5 anchors (each once) | read `nightly_gate.py:139-141`, `:240-241` | Protocol `sleep` with `"""Wait."""` and `...`; `SystemRunner.sleep` with `time.sleep(seconds)` |
| `gate_lock_path`, `_seconds`, `_registered`, `POLL_SECONDS`, `_OBJECT_ID` exist | grep `^def \|^[A-Z_]+ = ` `nightly_gate.py` | `:313`, `:373`, `:750`, `:85`, `:108` |
| G-6, G-7, G-8, G-9 anchors | read `nightly_gate.py:741-746`, `:874-879`, `:900`, `:946-949` | `_run_stage`, `class LaunchRefused`; `choices=("launch", "run")`; `when = parser.add_mutually_exclusive_group()`; the dispatch |
| the imports the new code uses are present; the import pin | read `nightly_gate.py:33-52`; `tests/test_ad1391_nightly_gate.py:796-819` | `argparse`, `contextlib`, `os`, `subprocess`, `datetime`, `timezone`, `Mapping`, `Any`; no import added; no `print` |
| no new `manifest.get` | `tests/test_ad1391_nightly_gate.py:780-793` | the bisect reads no manifest |
| no existing test records a red night through `main` | grep `ng\.main\(` in `tests/test_ad1391_nightly*.py` | gate test `:317`, `:682`, `:701`, `:715`, `:729` green; `:660`, `:670` parse errors; `:738` no state root; launcher tests `GreenRunner`/`LauncherRunner` |
| the record's schema, writers and readers | read `scripts/nightly_status.py:96-147`, `:248-338`, `:383-447`, `:505-541` | 25 fields; `validate_status`; `append_ledger`, `read_ledger`, `last_green`; `main` |
| S-1 to S-5 anchors | read `nightly_status.py:13-16`, `:383-386`, `:419-421`, `:435-438`, `:442-447`, `:534-536` | each block's text; `if validate_status(row):` occurs once |
| `_RUN_ID`, `_is_object_id`, `_parse_time`, `_is_seconds`, `_LISTED_NODES` | read `nightly_status.py:88-93`, `:224-245` | present |
| the record imports pin | `tests/test_ad1391_nightly_status.py:652-661` | S-5 adds no import |
| the wrapper's private helpers | read `scripts/run_test_gate.py:70-99`, `:239-305`, `:861-871`, `:936-978`, `:1085-1112`, `:1300-1316` | `_PYTEST_CONTROL_ENV`, `_PYTEST_CONFIG_OVERRIDES` (`addopts=` first, `junit_family=legacy`), `GateLock` (raises `RuntimeError("Another run_test_gate.py invocation owns ...")`), `_subprocess_env`, `_running_pytest_processes`, `_terminate_process_tree`, `_volume_of` |
| R-1 anchor; `tempfile`, `Any`, `subprocess` imported | read `run_test_gate.py:2356-2367`, `:1-30` | `return exit_code` then `def _parse_args`; imports at `:17`, `:20`, `:30` |
| the process-group pattern | read `run_test_gate.py:619-622`, `:1014-1017` | `CREATE_NEW_PROCESS_GROUP` / `start_new_session` |
| the wrapper's temp volume precedent | read `run_test_gate.py:2407-2409` | `_volume_of(tempfile.gettempdir())` |
| "a rerun outside the wrapper stays diagnostic" | grep `.github/agents/orchestrator.agent.md:162` | "A rerun of selected tests outside the wrapper, serial or parallel, stays diagnostic" |
| `addopts` holds the worker count | grep `pyproject.toml` | `:196` `addopts = "-n 16 --dist=loadfile"` |
| the editable install is a path entry | read `D:/ProbOS/.venv/Lib/site-packages/__editable__.probos-0.1.0.pth` | line 1 `D:\ProbOS\src` |
| pytest's exit codes | grep `d:/ProbOS/.venv/Lib/site-packages/_pytest/config/__init__.py` | `:107` OK 0, `:109` TESTS_FAILED 1, `:111` INTERRUPTED 2, `:113` INTERNAL_ERROR 3, `:115` USAGE_ERROR 4, `:117` NO_TESTS_COLLECTED 5; pytest 9.0.3 (`pytest-9.0.3.dist-info`) |
| pytest's rootdir without `--rootdir` (2026-12-02 amendment) | read `d:/ProbOS/.venv/Lib/site-packages/_pytest/config/findpaths.py:158-202`, `:278-342` | `locate_config` walks `(argpath, *argpath.parents)` for `pytest.ini` etc. and returns the first one's directory; `pytest.ini` counts even when empty (`:75-76`); with none and no `setup.py`, `rootdir = get_common_ancestor(invocation_dir, [invocation_dir, ancestor])` (`:326-328`); `--rootdir` replaces it (`:331-332`). `_Prober` runs pytest with `cwd` the bisect worktree (contract `run_pytest(..., options.bisect_worktree, ...)`), so with no ini file the rootdir is already that worktree |
| JUnit naming | read `_pytest/junitxml.py:116-124`, `:447-455`; `_pytest/nodes.py:52` | `mangle_test_address`; `classname` joined, `name` last; `SEP = "/"` |
| a collection error is a JUnit `error` on the file's testcase | read `_pytest/junitxml.py:209-212`, `:623-629` | `append_collect_error` adds `error` "collection failure" |
| the document's anchors | read `docs/development/nightly-gate.md:3`, `:9`, `:29`, `:96-106`, `:123`, `:142`, `:149`, `:160` | each block's text |
| the document test counts 11 blocks | read `tests/test_ad1391_nightly_launcher.py:409-419` | `assert len(blocks) == 11, len(blocks)` (`:414`); the bisect lines it pins stay |
| the task's time limit | read `nightly-gate.md:59` | `-ExecutionTimeLimit (New-TimeSpan -Hours 6)` |
| tracker anchors | read `PROGRESS.md:37-48`; grep `DECISIONS.md` | AD-1391's entry ends with S1c1's bullet (`:48`); `- *Shadow-only.* ...` once (`:124`) |
| design and closure text | `gh issue view 1968 --comments` | decisions 2, 6, 7 (comment 7269153503); closure row 3 and "P2a is required" (comment 7293813809); the B4a order (the 2026-12-02 "Needs the Captain" comment) |

**Amendment A2 (2026-12-02, at the round-1 candidate `59ebbac64fabb4b0c1a27c99730990f0b3315610`, read in the read-only review worktree that holds exactly it).**

| Claim | Command | Hit |
|---|---|---|
| finding 1: `remaining` is read before the lock and the census and passed as the timeout | read `scripts/nightly_gate.py:1029-1043` | `remaining = (self.options.deadline - runner.now()).total_seconds()` (`:1030`), `runner.gate_lock(...)` (`:1035`), `runner.pytest_processes()` (`:1039`), `min(BISECT_RUN_TIMEOUT, remaining)` (`:1041`); A2-G2's SEARCH is `:1038-1042` |
| finding 1: the document's claim | read `docs/development/nightly-gate.md:105` | "it ends at most 2 hours after the night is recorded" (A2-D1's SEARCH) |
| finding 2: ownership starts after the add | read `nightly_gate.py:1108`, `:1127-1130`, `:1146-1150` | `opened = False`; `open_bisect_worktree(runner, options, plan.bad)` then `opened = True`; `finally: if opened: removal = close_bisect_worktree(...)` |
| finding 2: git keeps a worktree whose post-checkout hook failed, and fails | WebFetch `https://raw.githubusercontent.com/git-for-windows/git/v2.53.0.windows.1/builtin/worktree.c` (`add_worktree`) | `is_junk = 0;` before `ret = run_hooks_opt(the_repository, "post-checkout", &opt);`, then `return ret;`; comment "Hook failure does not warrant worktree deletion" (line numbers from the fetch are approximate; the reviewer cites `:561-597`) |
| finding 2: `SystemRunner.git` raises on a nonzero exit | read `nightly_gate.py:229-247` | `if completed.returncode != 0: raise RuntimeError(...)` |
| finding 3: the identity query ran in the leftover | read `nightly_gate.py:392-398`, `:918` | `gate_lock_path` runs `rev-parse --git-common-dir` with `cwd` its argument; `:918` passes `path` |
| finding 3: git resolves a `.git` file given as `--git-dir` | WebFetch `https://raw.githubusercontent.com/git/git/v2.53.0/setup.c` (`setup_explicit_git_dir`) | `gitfile = (char*)read_gitfile(gitdirenv);` then `gitdirenv = gitfile;`; the real-git witness is T-2's leftover test |
| finding 3: the cwd test covers a fresh path only | read `tests/test_ad1391_nightly_bisect.py:603-616` | `runner = FakeRunner(tmp_path)` (no leftover); A2-T7's SEARCH |
| finding 4: the docstring against the table | read `scripts/nightly_bisect.py:153-160`; tests `:154-156` | "a missing or unreadable report is unclear" (`:156`); `if exit_code in (EXIT_OK, EXIT_NO_TESTS): return "good"` (`:159-160`); params `passed` `(0, None)` and `nothing-collected` `(5, None)` good |
| finding 5: the floating link and its pin | read `nightly-gate.md:177`; WebFetch `https://raw.githubusercontent.com/git/git/v2.53.0/Documentation/git-bisect.adoc` | `([git-bisect](https://git-scm.com/docs/git-bisect))`; "exit with a code between 1 and 127 (inclusive), except 125, if the current source code is bad/new." |
| the fake's anchors (A2-T1 to A2-T6) | read `tests/test_ad1391_nightly_bisect.py:424-561` | docstring `:430-432`; parameters `:446-448`; assignments `:458-459`; `git` `:476-477`, add `:490-495`, remove `:499-501`; census `:530-532` |
| A2-T8, A2-T9 anchors | read `tests/test_ad1391_nightly_bisect.py:671-673`, `:734`, `:786-788` | the budget test's last three lines; the refusal docstring; the search-fails test's last three lines |
| the constants the new tests rely on | grep `^(POLL_SECONDS\|BISECT_MIN_RUN_SECONDS\|BISECT_RUN_TIMEOUT)` `nightly_gate.py` | `:96` 60.0; `:129` 60.0; `:128` 1200.0 |
| a stopped reproduce answer is `out-of-budget` over every candidate | read `scripts/nightly_bisect.py:255-256` | `if first.verdict == "stopped": return end("out-of-budget", candidates, first.detail)` |
| `LINE` is a list of eight; `START`; `timedelta`, `timezone`, `Any` imported in T-1 | read `tests/test_ad1391_nightly_bisect.py:23`, `:26`, `:52`, `:57` | present |
| `_Refusing` raises on entry | read `tests/test_ad1391_nightly_bisect.py:414-418` | `raise RuntimeError("Another run_test_gate.py invocation owns X (pid=7)")` |

## 14. Absence Verified (2026-12-02)

| Claim | Run | Found | Holds |
|---|---|---|---|
| no bisect exists in `scripts/` | Grep `(?i)bisect` in `scripts/` | no matches | yes |
| R-1's five names are new | Grep `^def (running_pytest_processes\|subprocess_env\|temp_volume\|terminate_process_tree)\b\|^PYTEST_CONFIG_OVERRIDES` in `run_test_gate.py` | 0 | yes |
| the new files do not exist | Glob `{scripts/nightly_bisect.py,tests/test_ad1391_nightly_bisect*.py,prompts/ad-1391-p2a*.md}` | none | yes |
| S2b's prompt is not drafted | Glob `prompts/ad-1391-s*.md` | s1, s1b, s1b2, s1c1, s2a, s3a, s3a2, s4, s4b, s4b1, s4c | yes: no `s2b` |
| the nightly reads no bisect ledger today | Grep `bisect` in `scripts/` (above) | none | yes |
| `pytest-randomly` is not installed (the command adds no `-p no:randomly`) | Glob `pytest_randomly*/**` in `D:/ProbOS/.venv/Lib/site-packages` | none | yes (the venv on this host; CI installs from `pyproject.toml`, unchecked) |
| A2: nothing but `run_bisect` calls `open_bisect_worktree` or `close_bisect_worktree`, and no name `claim_bisect_worktree` or `_checkout_common_dir` exists (candidate `59ebbac6`) | Grep `open_bisect_worktree\|close_bisect_worktree\|claim_bisect_worktree\|_checkout_common_dir` in `scripts/`, `tests/`, `docs/` of the review worktree | `nightly_gate.py:898`, `:925` (definitions), `:1128`, `:1148` (`run_bisect`); `tests/test_ad1391_nightly_bisect.py:734` (a docstring, A2-T8) | yes |
| A2: no test or script pins the two document sentences A2 edits | Grep `git-scm\|ends at most 2 hours` in `tests/`, `scripts/`, `docs/` of the review worktree | `docs/development/nightly-gate.md:105`, `:177` only | yes |

## 15. Prior Art and Blind Spots

**Internal.** The manual bisect (`nightly-gate.md:104-160`, S4c) is the procedure automated here: the same worktree-per-bisect rule, `PYTHONPATH` at the worktree's `src`, first-parent merges, serial first. BF-1030's flake record (`DECISIONS.md:128-130`: same tree, no flake-specific retry) is why the bisect's repeat is a confirmation that names no culprit, not a retry that makes a red night green. The design answer (comment 7269153503) asks for the culprit so P2b can count escapes. `docs/research/reference-projects.md` (read 2026-12-02): no listed project concerns CI culprit finding, so none was examined; none is overdue for this topic.

**External (bounded: two searches, two fetches).**
- *Flake-aware culprit finding* (Henderson et al., ICST 2023, [Google Research](https://research.google/pubs/flake-aware-culprit-finding/); abstract only): bisection without flakiness handling names wrong culprits; they use Bayesian noisy binary search. **Adapted:** the confirmation of the culprit and its parent; **rejected:** the Bayesian search (built for thousands of breakages; one red night a day needs one repeat).
- *git-bisect* ([documentation at v2.53.0](https://github.com/git/git/blob/v2.53.0/Documentation/git-bisect.adoc)): `run` counts 1 to 127 except 125 as bad. **Rejected** as the driver (decision 1); kept for the manual bisect.
- *V8 flake bisect* ([v8.dev](https://v8.dev/docs/flake-bisect)), considered, deferred: repeating a test many times per commit to bisect a flake rate is P2b's or a later item's question, not this slice's.

**Blind spots (named; none is a regression, the nightly and the manual bisect stay the backstop).**
1. A failure that only full-suite parallel load shows reads `not-reproduced` (decision 3).
2. A renamed or moved test file is absent before the rename, so the rename merge can be named.
3. A node id with a character JUnit escapes (`bin_xml_escape`, `junitxml.py:124`) never matches; such a target reads good.
4. A strict XPASS is a `skipped` element in JUnit (`junitxml.py:195-196`), so it never answers bad.
5. Another lane's pytest that starts and ends inside one run is not seen by either census; the confirmation repeat is the mitigation.
6. A registered bisect worktree whose directory is gone: `worktree remove --force` may fail and the bisect is an `error` (the Captain prunes by hand).
7. A test that depends on the date or the host fails at the green commit too: `good-fails`, correctly no culprit.
8. A failure caused by two merges together is named at the later one (the first bad commit).
9. `candidates_between` reads any git failure of `rev-parse <first>^1` as `no-range`.
10. A directory left at the bisect path that git does not list (A2: the removal skips it) is never removed by the bisect; the next bisect refuses it as `unregistered`, and the Captain removes it by hand.

## 16. Review history (append-only)

- 2026-12-02: drafted (`claude-architect`, writable call). Not yet reviewed.
- 2026-12-02: the orchestrator applied sections 5 and 9 with an independent oracle (31 edits, 3 new files, every SEARCH once; applied after S2b's 28 edits, all still once) and ran the two new test files with the existing nightly tests on that tree (300 passed, 1 failed). The one failure was this prompt's own `test_a_failure_that_does_not_reproduce_names_no_culprit`: it expected pytest's exit code 0 for the reproduce step, but the planted source change leaves `test_add` failing in the same file, so pytest exits 1 while the target `test_mul` passes (the run's log: "good (pytest exited 1, but no target failed)", which is the designed answer). The assertion now expects 1; no code of the slice changes.
- 2026-12-02 (P2a campaign survivor; `claude-architect`, writable call). The orchestrator's three lanes ran 47 rows on `80b67610`: 46 killed, **M19 survived**, and M46's scratch killer did not kill. *M19:* confirmed from the code (`open_bisect_worktree`, section 5 G-block): the `main-checkout` case's `tmp_path` exists and the fake listed no worktree, so `if not listed:` refused it with or without the `common.parent` guard, and the same case hid M21. Real git always lists the main checkout first, so T-1's refusal test now lists `tmp_path` and the nightly worktree in every case, and the fake's `worktree remove` refuses the main checkout as real git does (so a mutant cannot make the fake delete the test's own directory). Each case is now refused by exactly one guard: `main-checkout` by `common.parent` (M19), `nightly-worktree` by the nightly path (M20), `inside-common` by the common directory (new row **M48**), `unregistered` by `if not listed:` (M21), `another-repository` by the common-directory compare (new row **M49**). No test function or case added: 45 functions, 116 collected; the scratch file stays 3 and 4. *M46:* chose **strengthen**, not correct. pytest 9.0.3's `determine_setup` (`findpaths.py:313-330`) takes the nearest ini file at or above the files and, with none, the common ancestor of the working directory and the files; the bisect runs pytest in the bisect worktree, so in the scratch repository (no ini file anywhere) the rootdir was the worktree with or without `--rootdir`, and the row's claim was false. `--rootdir` matters only when an ini file sits above the worktree; `_scratch` now plants an empty `tmp_path/pytest.ini`, real git and real pytest unchanged, so without `--rootdir` the node ids read `nightly-bisect/tests/...`, no target matches, and both planted-commit cases and the leftover test fail (`not-reproduced`). Section 2's sentence, section 6's table and paragraph, row M46 and section 13 now say so. Rerun: M0, M18, M19, M20, M21, M46, M48, M49 (section 7). Not verified by running (no tests in this call): the reruns' outcomes, and that the inner pytest under the planted `pytest.ini` gives the same node ids and answers as before (expected from `--rootdir`'s override at `findpaths.py:331-332`).
- 2026-12-02 (amendment A2, round-1 triage; `claude-architect`, writable call). The round-1 Diff Reviewer (gpt-6.1-sol) returned BLOCKED on `59ebbac6` with five findings, none a regression; it ran nothing. Rulings: (1) P2, ordinary reach: **repaired** (A2-G2 reads the time left again after the lock and the census and applies the floor there; A2-D1 drops the document's "ends at most 2 hours" for the bound that holds; new rows M50, M51; M25's killer moved to the new `waits-past-the-deadline` case). (2) P2, injected-only (a failing post-checkout hook; none on this host): **repaired** rather than recorded, because the contract's own docstring and property (a) claimed the cleanup and the repair is local: A2-G1 splits the refusals and the leftover's removal (`claim_bisect_worktree`) from the add (`open_bisect_worktree`), A2-G4 marks the path owned between them, and the removal now removes only what `git worktree list` names, so a path git does not list is never removed (new rows M53, M54; M18's killers narrow to the three listed refusal cases). (3) P3, ordinary: **repaired** in the code, not by narrowing property (a): the identity query names the leftover with `--git-dir=<path>/.git` from the nightly worktree (A2-G1, row M52; T-2's leftover test is the real-git witness). (4) P3, a contradiction in the contract: **design ruling, the table stands**: exits 0 and 5 answer from the exit code alone, because pytest's code already says no test failed; the docstring (A2-B1), section 2, property (e) and C-2 now say the report requirement applies to exits 1 and 2; no code, test or row changes. (5) P3, ordinary: **repaired**: the git-bisect citation is pinned at git's v2.53.0 tag in section 2's decision 1, C-2, section 15 and, through A2-D2, the document (D-7 stays as built). Tests: T-1 47 functions, 122 collected; T-2 unchanged. Rows to run: section 7's A2 paragraph. Nothing recorded on #1968 (no finding deferred). Not verified by running (no tests in this call): every A2 block's match on `59ebbac6` (checked by reading the lines named in section 13's A2 table), the new tests' outcomes, the mutation rows, and real git's output form for `--git-dir=<gitfile> rev-parse --git-common-dir` (relative or absolute: the code accepts both; the reviewer's read-only probe saw it work).
- 2026-12-03 (amendment A17; `claude-architect`, writable call). S2b-F registers the task with `-ExecutionTimeLimit (New-TimeSpan -Hours 8)` (`nightly-gate.md:62` on S2b-F's content). Three present-tense statements named the 6-hour limit; each loses words only: section 2's *Time budget* drops "half an hour", "6-hour" and the citation `nightly-gate.md:59`; G-3's comment drops "half an hour" and "6-hour"; D-5's step 5 drops "6-hour". Nothing else changes: no constant, test, mutation row or count (the bisect starts no run after `NIGHT_LIMIT`, 5 h 30 min, which is inside 8 hours as it was inside 6). Line citations and section 13's table stay as dated records at their base. Not verified by running (no tests in this call): the delta's application and result blobs (the orchestrator's oracle).

