# AD-1391 S4c (#1968): the nightly launcher and the Captain's document

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01 about 06:15Z, the B2 batching decision (read-only consult b2plan)

**File in the repository:** `prompts/ad-1391-s4c-nightly-launcher.md`. The second and last slice of batch **B2b** of AD-1391 part 1 (S4b2, **S4c**; batch B2a, S4b1 and S3a2, merges first; slicing and B2b's gate: `prompts/ad-1391-s4b-nightly-run-stage.md`, sections 2 and 8).
**Status:** ready to build after S4b2 is committed. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`. **Number:** none allocated.
**Design this builds:** the S4 design's launcher (`prompts/ad-1391-s4-nightly-gate.md`, section 2: *Paths and safety*, the runner's `reexec`; Q4's steps 1 and 2 and the Captain's steps, `logs/architect/inputs/ad1391-design-answer.md:136-171`), with S4b2's deviation 2 (two locks).
**Base:** `526fbb3d8689e5779af9fd2b37533e71bf8ac5c4` plus S4b1 and S3a2 (batch B2a, merged to `main`; B2b's worktree starts from `main` after that merge) and S4b2. Files: `scripts/nightly_gate.py` exactly as S4b2's P-1 creates it (C-1 to C-7); `PROGRESS.md`, `DECISIONS.md` after S4b2 (C-11, C-12). New: `tests/test_ad1391_nightly_launcher.py` (C-8), `docs/development/nightly-gate.md` (C-9).
**Estimated tests:** the new file: 14 functions, **21 collected** (round 1 repair). `tests/test_ad1391_nightly_gate.py` (S4b2) is unchanged here and collects 59 (S4b2's round 1 repair).
**Line endings:** create new files with LF; tracker blocks match after normalising. ASCII only.

---

## 1. Problem

S4b2's run stage runs a night in whatever the nightly worktree holds. Nothing fetches main, creates or checks the worktree, or starts the run stage from main's own copy, and the Captain has no steps to register the task, no red procedure and no bisect written down (Q4, `ad1391-design-answer.md:138-171`; the S4 prompt left all three to S4c).

## 2. Solution

**The launcher** is `nightly_gate.py`'s new default stage, `launch` (`--stage run` stays the run stage):

1. Take `<state root>/launch.lock` (`GateLock`); a second launcher exits 4.
2. `git fetch --quiet origin main` in the main repository (`--repo`, default `D:\ProbOS`), then `git rev-parse --verify --quiet refs/remotes/origin/main^{commit}`.
3. The worktree (`--worktree`, default `D:\ProbOS-worktrees\nightly`): the main checkout itself (equal to `--repo` once both are resolved) is refused before the fetch; **missing** is created with `git worktree add --detach <worktree> <commit>`; **present** must be listed by `git worktree list --porcelain`, have the repository's git common directory (`git rev-parse --git-common-dir` in each, so a separate clone at a registered path is refused and the nightly shares the lanes' gate lock) and have no changes (`git status --porcelain --untracked-files=all`; `logs/` and `__pycache__/` are ignored, `.gitignore:8`, `:121`), then `git checkout --quiet --detach <commit>`.
4. Re-run: `runner.reexec(<worktree>/scripts/nightly_gate.py, ["--stage", "run", "--state-root", ..., "--worktree", ..., "--python", ..., ("--workers", N only when given), "--deadline", HH:MM | "--now"], <state root>/nightly-launch.log)`. The launcher waits and returns the child's exit code. Every path option (`--state-root`, `--repo`, `--worktree`, `--python`) is made absolute where the parser reads it (S4b2's `_path_argument`), so the child, whose working directory is the worktree, receives the launcher's own paths. The child takes `nightly.lock` and records the night (S4b2).
5. A refusal in steps 2 or 3 (`LaunchRefused`, a git `RuntimeError`, an `OSError`) is recorded as an **error night**, `error = "launch: <why>"`, under `nightly.lock`, through S4b2's `_record_under_lock`. So a dirty worktree or a failed fetch counts towards the two-error-night report instead of going unseen. Any other exception is a defect, not a refusal: `main` logs it with its traceback to `nightly-gate.log` and lets it propagate (the task's last result is 1), recording no night.

The launcher's git commands are exactly `fetch`, `rev-parse`, `worktree list`, `worktree add`, `status` and `checkout`; `SystemRunner.git` still refuses `push`, `remote`, `credential` and `config` (S4b2). `reexec` runs `sys.executable` (the task's `pythonw.exe`) with `CREATE_NO_WINDOW`, the child's console going to `nightly-launch.log`, where a crash's traceback lands.

**The document**, `docs/development/nightly-gate.md` (C-9): what runs, where everything is, the Captain's one-time steps (worktree, wake timers, `Register-ScheduledTask`, the first run and how to check it), what to do when the machine slept, the exit codes, `--now`, the red procedure, the manual bisect and removal. A test (C-8) parses its `-Argument` line with the launcher's own parser and pins the paths and settings, so the document cannot drift from the code.

**The task's settings, decided** (decision 3 of the brief; Q4's block, kept): `pythonw.exe` from `D:\ProbOS\.venv\Scripts` (it exists beside `python.exe`; the venv is CPython 3.12.13, `pyvenv.cfg:4`); the script is the worktree's own copy; working directory the worktree; daily at 01:00 local time all year (`New-ScheduledTaskTrigger -At` writes a UTC `StartBoundary`, measured `2026-12-01T08:00:00Z` on this host, which would start the task at 02:00 in summer; the document sets a local one without an offset); `-StartWhenAvailable` (a missed start runs on wake, and S4b2's deviation 3 caps its wait at 4 h); `-WakeToRun`; `-MultipleInstances IgnoreNew`; `-ExecutionTimeLimit` 6 h (4 h of waiting plus a flagged gate of about 40 minutes stays under it; a task started on demand bypasses the limit, [Microsoft](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit)); the Captain's own account, `-LogonType Interactive` (git fetch needs the signed-in session's credentials, and S4U has none), `-RunLevel Limited`; the argument `--workers 8` (S4b2's option, passed on to the run stage; the measured reason and how the Captain changes it are in the document's *Why these settings*).

**Heavier designs rejected:**
- *A task that points at `D:\ProbOS\scripts\nightly_gate.py`.* The main checkout is the Captain's working lane and may be on any branch or dirty; the worktree's copy is main's.
- *The launcher creating the worktree on the very first run.* It does create a missing one, but the task's action runs the script inside the worktree, so the first copy must exist: the Captain's step 1 creates it with two git commands.
- *A PowerShell launcher.* One language and one runner protocol keep the launcher testable with the same fake.
- *Hiding the error night when the launcher refuses.* An unseen dirty worktree would stop every nightly; the error report surfaces it after two nights.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On S4b2's commit, apply C-1 to C-7, create C-8 and C-9. |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7). |
| 4 | Builder | Apply C-11 and C-12, regenerate the ledger pair (S4b1's section 9 steps), commit with explicit paths: `AD-1391 S4c: the nightly launcher and the Captain's steps (Refs #1968)`. `git diff --cached --stat` first. |
| 5 | Orchestrator | Focused check, Diff Reviewer (section 10), then B2b's gate and acceptance (S4b2's section 8). |

## 4. Builder: may and may not

**May:** wrap lines; adjust comment, docstring and document wording keeping every fact, command and setting (the document test pins the commands); order the new tests.

**May not:**
- run the launcher (`nightly_gate.py` without `--stage run`) or any command of the document; create `D:\ProbOS-worktrees\nightly`; register, start or change a scheduled task; touch `%LOCALAPPDATA%\ProbOS-gate`;
- edit `tests/test_ad1391_nightly_gate.py`, any standing order, `.github/`, `scripts/run_test_gate.py`, `scripts/nightly_status.py` or `mkdocs.yml`;
- change a command, setting or path in the document without the matching code (a mismatch is a hard stop for the Architect);
- commit a mutant or a `.mutbak`; stage with `git add -A`.

A SEARCH that does not match once is a hard stop.

## 5. Implementation

### Section 1: the launcher stage (`scripts/nightly_gate.py`)

**C-1** (the module docstring)

SEARCH:
```
The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
``NightlyRunner``, and ``SystemRunner`` is the only implementation that spawns anything; the
archive, the record, the nightly's lock files and the log are file operations under the state root.
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which has no
console, so it never prints: it logs to ``<state root>/nightly-gate.log``.
"""
```
REPLACE:
```
AD-1391 S4c: the default stage, ``launch``, comes first. Holding ``launch.lock``, it fetches
``origin main`` in the main repository, checks that commit out detached in the nightly worktree
(creating the worktree when it is missing, refusing the main checkout itself and one that has
changes or is not the repository's), and re-runs this script from the worktree with
``--stage run``, so every night runs main's own copy of the nightly. A refusal is recorded as an
error night.

The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
``NightlyRunner``, and ``SystemRunner`` is the only implementation that spawns anything; the
archive, the record, the nightly's lock files and the log are file operations under the state root.
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which has no
console, so it never prints: it logs to ``<state root>/nightly-gate.log``.
"""
```

**C-2** (constants)

SEARCH:
```
NIGHTLY_LOCK_NAME = "nightly.lock"
LOG_NAME = "nightly-gate.log"
```
REPLACE:
```
NIGHTLY_LOCK_NAME = "nightly.lock"
LOG_NAME = "nightly-gate.log"
#: AD-1391 S4c: the launcher's own lock (the run stage it starts takes ``nightly.lock``), and the
#: file that takes the run stage's console, where a crash's traceback lands.
LAUNCH_LOCK_NAME = "launch.lock"
LAUNCH_LOG_NAME = "nightly-launch.log"
DEFAULT_REPO = Path(r"D:\ProbOS")
```

**C-3** (the protocol gains `reexec`)

SEARCH:
```
    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        """Run the wrapper's ``argv`` in ``cwd``, its output appended to ``log``: its exit code."""
        ...
```
REPLACE:
```
    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        """Run the wrapper's ``argv`` in ``cwd``, its output appended to ``log``: its exit code."""
        ...

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        """Run ``script`` with this interpreter and ``args``, output appended to ``log``; wait."""
        ...
```

**C-4** (`SystemRunner.reexec`)

SEARCH:
```
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def now(self) -> datetime:
        return datetime.now().astimezone()
```
REPLACE:
```
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("ab") as handle:
            completed = subprocess.run(
                [sys.executable, str(script), *args],
                cwd=script.parent.parent,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                check=False,
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def now(self) -> datetime:
        return datetime.now().astimezone()
```

**C-5** (the launcher's functions, before `_clock_argument`)

SEARCH:
```
def _clock_argument(text: str) -> str:
```
REPLACE:
```
class LaunchRefused(RuntimeError):
    """Why the launcher will not run the night; it is recorded as an error night."""


def _registered(porcelain: str, worktree: Path) -> bool:
    """Whether ``git worktree list --porcelain`` names ``worktree``."""
    target = os.path.normcase(str(worktree.resolve()))
    return any(
        line.startswith("worktree ")
        and os.path.normcase(str(Path(line[len("worktree "):]).resolve())) == target
        for line in porcelain.splitlines()
    )


def prepare_worktree(runner: NightlyRunner, repo: Path, worktree: Path) -> str:
    """Fetch main and check it out detached in the nightly worktree: the commit. Never pushes.

    A missing worktree is created from ``repo``. The main checkout itself, a directory that is not
    one of ``repo``'s worktrees, one whose git common directory is not ``repo``'s (a separate clone
    at a registered path), or a worktree with changes, is refused with ``LaunchRefused``.
    """
    if os.path.normcase(str(worktree.resolve())) == os.path.normcase(str(repo.resolve())):
        raise LaunchRefused(f"the nightly worktree is the main checkout: {worktree}")
    runner.git(repo, ["fetch", "--quiet", "origin", "main"])
    commit = runner.git(
        repo, ["rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"]
    ).strip()
    if not _OBJECT_ID.fullmatch(commit):
        raise LaunchRefused(f"origin/main is not a commit: {commit[:80]!r}")
    if not worktree.exists():
        runner.git(repo, ["worktree", "add", "--detach", str(worktree), commit])
        return commit
    if not _registered(runner.git(repo, ["worktree", "list", "--porcelain"]), worktree):
        raise LaunchRefused(f"{worktree} exists but is not a worktree of {repo}")
    if os.path.normcase(str(gate_lock_path(runner, worktree))) != os.path.normcase(
        str(gate_lock_path(runner, repo))
    ):
        raise LaunchRefused(
            f"{worktree} is a checkout of another repository: its git common directory is not "
            f"{repo}'s"
        )
    changes = runner.git(worktree, ["status", "--porcelain", "--untracked-files=all"]).strip()
    if changes:
        raise LaunchRefused(f"the nightly worktree has changes: {changes.splitlines()[0][:200]}")
    runner.git(worktree, ["checkout", "--quiet", "--detach", commit])
    return commit


def child_arguments(options: NightOptions) -> list[str]:
    """The run stage's arguments: the launcher's own night, passed on whole."""
    arguments = [
        "--stage",
        "run",
        "--state-root",
        str(options.state_root),
        "--worktree",
        str(options.worktree),
        "--python",
        str(options.python),
    ]
    if options.workers is not None:
        arguments += ["--workers", str(options.workers)]
    if options.trigger == "now":
        return [*arguments, "--now"]
    return [*arguments, "--deadline", str(options.deadline)]


def error_night(options: NightOptions, runner: NightlyRunner, error: str) -> ns.NightlyStatus:
    """An error night that ran nothing, when the launcher refused; both counts from the last record."""
    return _record(_begin(options, runner), "error", error=error)


def _launch_stage(options: NightOptions, repo: Path, runner: NightlyRunner) -> int:
    """The launcher: under ``launch.lock``, update the worktree, then run its copy of the run stage."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(options.state_root / LAUNCH_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another launcher holds %s: %s", LAUNCH_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            commit = prepare_worktree(runner, repo, options.worktree)
        except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded as an error night
            LOG.error("the launcher refused the night: %s", exc)
            return _record_under_lock(
                options.state_root, lambda: error_night(options, runner, f"launch: {exc}")
            )
        LOG.info("launching the run stage on %s", commit)
        return runner.reexec(
            options.worktree / "scripts" / "nightly_gate.py",
            child_arguments(options),
            options.state_root / LAUNCH_LOG_NAME,
        )


def _clock_argument(text: str) -> str:
```

`LaunchRefused` is a `RuntimeError`, so the one `except` covers it, a git failure and an `OSError`. The lambda runs inside the `except` block, while `exc` is bound.

**C-6** (the stage choices and `--repo`)

SEARCH:
```
    parser.add_argument(
        "--stage", choices=("run",), default="run", help="run: one night in this worktree"
    )
```
REPLACE:
```
    parser.add_argument(
        "--stage",
        choices=("launch", "run"),
        default="launch",
        help="launch: update the nightly worktree, then run its copy; run: one night in this worktree",
    )
    parser.add_argument(
        "--repo",
        type=_path_argument,
        default=DEFAULT_REPO,
        help="the main repository the launcher fetches in",
    )
```

**C-7** (`main` dispatches)

SEARCH:
```
        return _run_stage(options, runner or SystemRunner(), hook or default_map_hook())
```
REPLACE:
```
        active = runner or SystemRunner()
        if args.stage == "run":
            return _run_stage(options, active, hook or default_map_hook())
        return _launch_stage(options, args.repo, active)
    except Exception:  # propagate, logged: under pythonw.exe nothing else keeps the traceback
        LOG.exception("the %s stage failed unexpectedly", args.stage)
        raise
```

S4b2's tests pass `--stage run` wherever they reach a stage, and its no-state-root test returns before the dispatch, so `tests/test_ad1391_nightly_gate.py` passes unchanged.

### Section 2: the tests (`tests/test_ad1391_nightly_launcher.py`, new, LF)

**C-8** CREATE:
```python
"""AD-1391 S4c (#1968): the nightly launcher (scripts/nightly_gate.py --stage launch) and its document.

A fake runner answers the launcher's git commands and records every call; it refuses any path outside
tmp_path and any git command the nightly must never send. Its re-run either returns a planted exit code
or runs the real run stage in-process with a fake whose gate passes, so one test crosses the seam from
the launcher to a recorded night. The document test parses the task's argument line with the
launcher's own parser.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath
from types import ModuleType
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_gate.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
DOC = REPO_ROOT / "docs" / "development" / "nightly-gate.md"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = _load("ad1391_nightly_launcher_gate", SCRIPT)
ns = ng.ns

COMMIT = "a" * 40
TREE = "b" * 40
START = datetime(2026, 12, 1, 1, 0, tzinfo=timezone(timedelta(hours=1)))


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    name = "ad1391_s4c_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


class LauncherRunner:
    """Answers the launcher's git commands; records every call; ``reexec`` runs ``child``."""

    def __init__(
        self,
        root: Path,
        *,
        changes: str = "",
        registered: bool = True,
        fetch_fails: bool = False,
        foreign: bool = False,
        commit: str = COMMIT,
        child: Callable[[list[str]], int] = lambda args: 0,
    ) -> None:
        self.root = root.resolve()
        self.repo = root / "repo"
        self.worktree = root / "worktree"
        self.changes = changes
        self.registered = registered
        self.fetch_fails = fetch_fails
        self.foreign = foreign
        self.commit = commit
        self.child = child
        self.calls: list[tuple[Any, ...]] = []

    def _inside(self, path: Path) -> None:
        assert Path(path).resolve().is_relative_to(self.root), path

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        self._inside(cwd)
        assert not ng.FORBIDDEN_GIT_WORDS.intersection(args), args
        args = list(args)
        self.calls.append(("git", Path(cwd), *args))
        if args[0] == "fetch":
            if self.fetch_fails:
                raise RuntimeError("git fetch --quiet origin main exited 128: fatal: unable to access")
            return ""
        if args[:2] == ["rev-parse", "--verify"]:
            return f"{self.commit}\n"
        if args == ["rev-parse", "--git-common-dir"]:
            common = "foreign" if self.foreign and Path(cwd) == self.worktree else "common"
            return f"{self.root / common}\n"
        if args[:2] == ["worktree", "list"]:
            listed = [self.repo, *([self.worktree] if self.registered else [])]
            return "".join(f"worktree {path.as_posix()}\nHEAD {COMMIT}\ndetached\n\n" for path in listed)
        if args[:2] == ["worktree", "add"]:
            Path(args[3]).mkdir(parents=True)
            return ""
        if args[0] == "status":
            return self.changes
        if args[0] == "checkout":
            return ""
        raise AssertionError(f"unexpected git {args}")

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        self._inside(script)
        self._inside(log)
        self.calls.append(("reexec", script, *args))
        return self.child(list(args))

    def gate_lock_free(self, lock_path: Path) -> bool:
        raise AssertionError("the launcher never probes the gate lock")

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        raise AssertionError("the launcher never runs the wrapper")

    def now(self) -> datetime:
        return START

    def sleep(self, seconds: float) -> None:
        raise AssertionError("the launcher never sleeps")


class GreenRunner:
    """The run stage's side of a night: the lock is free and the wrapper passes."""

    def __init__(self, gate: ModuleType, root: Path) -> None:
        self.fields = [field.name for field in dataclasses.fields(gate.GateResult)]
        self.root = root.resolve()

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        assert Path(cwd).resolve().is_relative_to(self.root), cwd
        assert not ng.FORBIDDEN_GIT_WORDS.intersection(args), args
        if list(args) == ["rev-parse", "HEAD"]:
            return f"{COMMIT}\n"
        if list(args) == ["rev-parse", "--git-common-dir"]:
            return f"{self.root / 'common'}\n"
        if list(args) == ["rev-parse", "--verify", f"{COMMIT}^{{tree}}"]:
            return f"{TREE}\n"
        raise AssertionError(f"unexpected git {list(args)}")

    def gate_lock_free(self, lock_path: Path) -> bool:
        return True

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        label = argv[list(argv).index("--label") + 1]
        gates = Path(cwd) / "logs" / "gates"
        gates.mkdir(parents=True, exist_ok=True)
        stem = f"20261201T000000.000001Z-{label}-0123456789ab-p4242-00000001"
        (gates / f"{stem}.xml").write_text("<testsuites/>", encoding="utf-8")
        (gates / f"{stem}.collection.json").write_text("{}", encoding="utf-8")
        manifest = dict.fromkeys(self.fields)
        manifest.update(
            label=label, wrapper_exit_code=0, pytest_exit_code=0, interrupted=False,
            tree_changed=False, error="", elapsed_seconds=1800.0, tested_tree=TREE,
            failed_nodeids=[], flake_listed=[], serial_pass={"version": 1, "ran": True, "reason": None},
            junit_path=f"logs/gates/{stem}.xml",
            collection_path=f"logs/gates/{stem}.collection.json",
        )
        (gates / f"{stem}.json").write_text(json.dumps(manifest), encoding="utf-8")
        (Path(cwd) / argv[list(argv).index("--receipt") + 1]).write_bytes(b'{"status": "passed"}\n')
        return 0

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        raise AssertionError("the run stage never re-runs itself")

    def now(self) -> datetime:
        return START

    def sleep(self, seconds: float) -> None:
        raise AssertionError("the gate lock is free")


def _arguments(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "--state-root", str(tmp_path / "state"),
        "--repo", str(tmp_path / "repo"),
        "--worktree", str(tmp_path / "worktree"),
        "--python", str(tmp_path / "python.exe"),
        *extra,
    ]


def _dirs(tmp_path: Path, *, worktree: bool = True) -> None:
    (tmp_path / "repo").mkdir()
    if worktree:
        (tmp_path / "worktree").mkdir()


def _child_tail(tmp_path: Path, *tail: str) -> tuple[Any, ...]:
    return (
        "reexec",
        tmp_path / "worktree" / "scripts" / "nightly_gate.py",
        "--stage", "run",
        "--state-root", str(tmp_path / "state"),
        "--worktree", str(tmp_path / "worktree"),
        "--python", str(tmp_path / "python.exe"),
        *tail,
    )


def test_the_launcher_updates_the_worktree_then_runs_its_copy(tmp_path: Path) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path)

    assert ng.main(_arguments(tmp_path), runner=runner, environ={}) == 0

    repo, worktree = tmp_path / "repo", tmp_path / "worktree"
    assert runner.calls == [
        ("git", repo, "fetch", "--quiet", "origin", "main"),
        ("git", repo, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"),
        ("git", repo, "worktree", "list", "--porcelain"),
        ("git", worktree, "rev-parse", "--git-common-dir"),
        ("git", repo, "rev-parse", "--git-common-dir"),
        ("git", worktree, "status", "--porcelain", "--untracked-files=all"),
        ("git", worktree, "checkout", "--quiet", "--detach", COMMIT),
        _child_tail(tmp_path, "--deadline", "05:00"),
    ]


def test_a_missing_worktree_is_created_detached_at_main(tmp_path: Path) -> None:
    _dirs(tmp_path, worktree=False)
    runner = LauncherRunner(tmp_path)

    assert ng.main(_arguments(tmp_path), runner=runner, environ={}) == 0

    assert runner.calls[2] == ("git", tmp_path / "repo", "worktree", "add", "--detach", str(tmp_path / "worktree"), COMMIT)
    assert [call[0] for call in runner.calls] == ["git", "git", "git", "reexec"]


@pytest.mark.parametrize(
    ("planted", "fragment"),
    [
        ({"changes": " M scripts/x.py\n"}, "launch: the nightly worktree has changes: M scripts/x.py"),
        ({"registered": False}, "exists but is not a worktree of"),
        ({"foreign": True}, "is a checkout of another repository"),
        ({"fetch_fails": True}, "launch: git fetch --quiet origin main exited 128"),
        ({"commit": ""}, "launch: origin/main is not a commit: ''"),
    ],
    ids=["dirty", "not-registered", "foreign", "fetch-fails", "not-a-commit"],
)
def test_a_refused_launch_is_recorded_as_an_error_night(
    tmp_path: Path, planted: dict[str, Any], fragment: str
) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path, **planted)

    assert ng.main(_arguments(tmp_path), runner=runner, environ={}) == ng.EXIT_RECORDED

    status, problems = ns.read_status(tmp_path / "state" / ns.STATUS_NAME)
    assert problems == [] and status["verdict"] == "error" and fragment in status["error"]
    assert (status["consecutive_error"], status["gate_ran"]) == (1, False)
    assert not any(call[0] == "reexec" or "checkout" in call for call in runner.calls)


def test_the_main_checkout_is_never_the_nightly_worktree(tmp_path: Path) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path)
    arguments = _arguments(tmp_path)
    arguments[arguments.index("--worktree") + 1] = str(tmp_path / "worktree" / ".." / "repo")

    assert ng.main(arguments, runner=runner, environ={}) == ng.EXIT_RECORDED

    status, problems = ns.read_status(tmp_path / "state" / ns.STATUS_NAME)
    assert problems == [] and status["verdict"] == "error"
    assert status["error"].startswith("launch: the nightly worktree is the main checkout: ")
    assert runner.calls == []


def test_relative_paths_reach_the_child_absolute(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _dirs(tmp_path)
    monkeypatch.chdir(tmp_path)
    runner = LauncherRunner(tmp_path)
    arguments = ["--state-root", "state", "--repo", "repo", "--worktree", "worktree", "--python", "python.exe"]

    assert ng.main(arguments, runner=runner, environ={}) == 0

    assert runner.calls[0] == ("git", tmp_path / "repo", "fetch", "--quiet", "origin", "main")
    assert runner.calls[-1] == _child_tail(tmp_path, "--deadline", "05:00")


def test_an_unexpected_fault_is_logged_before_it_propagates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path)

    def broken(cwd: Path, args: Sequence[str]) -> str:
        raise ValueError("planted fault")

    monkeypatch.setattr(runner, "git", broken)
    with pytest.raises(ValueError, match="planted fault"):
        ng.main(_arguments(tmp_path), runner=runner, environ={})

    log = (tmp_path / "state" / ng.LOG_NAME).read_text(encoding="utf-8")
    assert "the launch stage failed unexpectedly" in log and "ValueError: planted fault" in log
    assert not (tmp_path / "state" / ns.STATUS_NAME).exists()


def test_a_second_launcher_is_refused_by_the_launch_lock(gate: ModuleType, tmp_path: Path) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path)

    with gate.GateLock(tmp_path / "state" / ng.LAUNCH_LOCK_NAME):
        code = ng.main(_arguments(tmp_path), runner=runner, environ={})

    assert code == ng.EXIT_ALREADY_RUNNING and runner.calls == []


def test_the_launcher_and_its_run_stage_record_one_green_night(gate: ModuleType, tmp_path: Path) -> None:
    _dirs(tmp_path)

    def child(args: list[str]) -> int:
        return ng.main(args, runner=GreenRunner(gate, tmp_path), hook=ng.NoMapHook(), environ={})

    assert ng.main(_arguments(tmp_path), runner=LauncherRunner(tmp_path, child=child), environ={}) == 0

    state = tmp_path / "state"
    status, problems = ns.read_status(state / ns.STATUS_NAME)
    rows, bad = ns.read_ledger(state / ns.LEDGER_NAME)
    assert problems == [] and bad == 0 and rows == [status]
    assert (status["verdict"], status["gate_ran"], status["commit"], status["trigger"]) == (
        "green", True, COMMIT, "scheduled"
    )


def test_the_run_stage_takes_no_launch_lock(gate: ModuleType, tmp_path: Path) -> None:
    _dirs(tmp_path)

    with gate.GateLock(tmp_path / "state" / ng.LAUNCH_LOCK_NAME):
        code = ng.main(["--stage", "run", *_arguments(tmp_path)], runner=GreenRunner(gate, tmp_path), environ={})

    assert code == ng.EXIT_RECORDED
    assert ns.read_status(tmp_path / "state" / ns.STATUS_NAME)[0]["verdict"] == "green"


@pytest.mark.parametrize(
    ("extra", "tail", "child_code"),
    [
        ((), ("--deadline", "05:00"), 0),
        (("--deadline", "04:30"), ("--deadline", "04:30"), 6),
        (("--now",), ("--now",), 4),
        (("--workers", "8"), ("--workers", "8", "--deadline", "05:00"), 0),
    ],
    ids=["scheduled", "deadline", "now", "workers"],
)
def test_the_child_runs_the_launchers_night_and_its_code_is_returned(
    tmp_path: Path, extra: tuple[str, ...], tail: tuple[str, ...], child_code: int
) -> None:
    _dirs(tmp_path)
    runner = LauncherRunner(tmp_path, child=lambda args: child_code)

    assert ng.main(_arguments(tmp_path, *extra), runner=runner, environ={}) == child_code

    assert runner.calls[-1] == _child_tail(tmp_path, *tail)


def test_the_default_stage_is_the_launcher() -> None:
    args = ng._parser().parse_args([])
    assert (args.stage, args.repo, args.worktree) == ("launch", ng.DEFAULT_REPO, ng.DEFAULT_WORKTREE)


def test_the_child_runs_under_this_interpreter_from_the_worktree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, Any] = {}

    def run(argv: list[str], **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        seen.update(argv=argv, cwd=kwargs["cwd"])
        return subprocess.CompletedProcess(argv, 3)

    monkeypatch.setattr(ng.subprocess, "run", run)
    script = tmp_path / "worktree" / "scripts" / "nightly_gate.py"

    assert ng.SystemRunner().reexec(script, ["--stage", "run"], tmp_path / "state" / ng.LAUNCH_LOG_NAME) == 3
    assert seen == {"argv": [sys.executable, str(script), "--stage", "run"], "cwd": tmp_path / "worktree"}


def test_the_document_registers_what_the_launcher_accepts() -> None:
    text = DOC.read_text(encoding="utf-8")
    worktree = PureWindowsPath(str(ng.DEFAULT_WORKTREE))
    assert "$py = 'D:\\ProbOS\\.venv\\Scripts\\pythonw.exe'" in text
    match = re.search(r"-Argument '\"([^\"]+)\" ([^']*)'", text)
    assert match is not None and match.group(1) == str(worktree / "scripts" / "nightly_gate.py")
    args = ng._parser().parse_args(match.group(2).split())
    assert (args.stage, args.deadline, args.now, args.workers) == ("launch", ng.DEFAULT_DEADLINE, False, 8)
    assert f"-WorkingDirectory '{worktree}'" in text
    for setting in (
        "-Daily -At 01:00",
        "$t.StartBoundary = (Get-Date -Hour 1 -Minute 0 -Second 0).ToString(\"yyyy-MM-dd'T'HH:mm:ss\")",
        "-StartWhenAvailable",
        "-WakeToRun",
        "-MultipleInstances IgnoreNew",
        "-ExecutionTimeLimit (New-TimeSpan -Hours 6)",
        "-LogonType Interactive",
        "-RunLevel Limited",
        f"git -C {PureWindowsPath(str(ng.DEFAULT_REPO))} worktree add --detach {worktree} origin/main",
    ):
        assert setting in text, setting
    assert ng.MAX_WAIT + timedelta(hours=1, minutes=45) < timedelta(hours=6), "the time limit outlasts the longest night, at 3 workers too"


def test_the_documents_powershell_blocks_can_be_pasted() -> None:
    """No block holds a <placeholder> (PowerShell reserves '<'); the bisect sets PYTHONPATH and
    answers git from pytest's exit code."""
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"^(?:```|~~~)powershell\n(.*?)^(?:```|~~~)$", text, re.M | re.S)
    assert len(blocks) == 11, len(blocks)
    for block in blocks:
        assert not re.search(r"<[A-Za-z][^>\n]*>", block), block
    joined = "\n".join(blocks)
    assert "$env:PYTHONPATH = 'D:\\ProbOS-worktrees\\bisect\\src'" in joined
    assert "if ($code -eq 0) { git bisect good } elseif ($code -eq 1) { git bisect bad }" in joined
```

### Section 3: the Captain's document (`docs/development/nightly-gate.md`, new, LF)

**C-9** CREATE:
````markdown
# The nightly full gate (AD-1391)

Once a night the canonical gate runs unselected on main, with its serial `process_timing` pass, and records a verdict that every merge can check. This page is the Captain's: how to register the task, what each night does, where everything is, and what to do when a night is red. Design: #1968; contracts `prompts/ad-1391-s4-nightly-gate.md`, `prompts/ad-1391-s4b-nightly-run-stage.md`, `prompts/ad-1391-s4c-nightly-launcher.md`.

## What runs each night

1. At 01:00 the scheduled task starts `D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py` under `pythonw.exe` (no window). That is the **launcher**: it fetches `origin main` in `D:\ProbOS`, checks that commit out detached in `D:\ProbOS-worktrees\nightly`, and re-runs main's own copy of the script with `--stage run`.
2. The **run stage** re-vouches the last green night if main has not moved since it and no red night came after it. Otherwise it waits for the gate lock (shared with every lane that is a worktree of `D:\ProbOS`), checking every 60 seconds until 05:00, or for at most 4 hours when the night started late, then runs `scripts/run_test_gate.py --serial-process-timing --workers 8` (the count the task passes; without `--workers` the wrapper's default of 12 applies). A full gate with the serial pass takes about 42 minutes at 8 workers.
3. It records `green`, `red`, `error` or `skipped` (the lock was never free) in `status.json` and appends the same record to `nightly-ledger.jsonl`. A green night keeps a copy of its receipt, manifest, JUnit report and collection artefact.

It never pushes, never writes to GitHub and never touches the vessel's data. Busy attempts (the lock taken between the check and the start, or another pytest running) are retried and leave a small refused manifest each in `D:\ProbOS-worktrees\nightly\logs\gates`.

Read the latest night at any time:

```powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_status.py
```

`--check-merge` exits 3 when the last night is red; green, skipped, error and no record exit 0; an unreadable record exits 2. It also prints a `REPORT` line after two skipped or two error nights in a row and a `STALE` line when the last night finished more than 30 hours ago. None of those lines blocks.

## Where everything is

| What | Where |
|---|---|
| The record | `%LOCALAPPDATA%\ProbOS-gate\nightly\status.json` and `nightly-ledger.jsonl` |
| Each night's archive | `%LOCALAPPDATA%\ProbOS-gate\nightly\<YYYY-MM-DD>\` (receipt, manifest, JUnit report, collection artefact, the gate's console as `nightly-<run_id>.wrapper.log`) |
| The nightly's log | `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-gate.log` (both stages) |
| A crash of the run stage | `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-launch.log` (its console) |
| The two nightly locks | `launch.lock` (the launcher) and `nightly.lock` (the run stage), beside the record |
| The gate lock | `D:\ProbOS\.git\probos-test-gate.lock`, shared by every worktree of `D:\ProbOS` |

A lane that moves to a separate clone has its own gate lock and no longer waits for the nightly, nor the nightly for it.

## Registering the task (the Captain, once, after AD-1391's S4c merges)

Run these in PowerShell as yourself, not elevated. The Builder and the orchestrator never run them.

**1. Create the worktree and check the interpreter.** The task runs the script inside the worktree, so its first copy must exist. Later nights keep it current themselves.

```powershell
git -C D:\ProbOS fetch origin main
git -C D:\ProbOS worktree add --detach D:\ProbOS-worktrees\nightly origin/main
Test-Path D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py
Test-Path D:\ProbOS\.venv\Scripts\pythonw.exe
Test-Path D:\ProbOS\.venv\Scripts\python.exe
```

All three `Test-Path` lines must print `True`. The task runs `pythonw.exe`; the gate itself runs under `python.exe` beside it.

**2. Let the machine wake for it.** In Power Options, *Change advanced power settings*, *Sleep*, set *Allow wake timers* to *Enable* for the power source the machine is on at night. Without it the task waits for the next wake (see below).

**3. Register the task.**

```powershell
$py = 'D:\ProbOS\.venv\Scripts\pythonw.exe'
$a = New-ScheduledTaskAction -Execute $py -Argument '"D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py" --deadline 05:00 --workers 8' -WorkingDirectory 'D:\ProbOS-worktrees\nightly'
$t = New-ScheduledTaskTrigger -Daily -At 01:00
$t.StartBoundary = (Get-Date -Hour 1 -Minute 0 -Second 0).ToString("yyyy-MM-dd'T'HH:mm:ss")
$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 6) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$p = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'ProbOS nightly gate' -Action $a -Trigger $t -Settings $s -Principal $p -Description 'AD-1391 nightly full gate (#1968)'
```

Why these settings:
- **Interactive logon, your own account.** The task runs only while you are signed in (a locked screen is fine), because `git fetch` needs your signed-in session's credentials. Stay signed in overnight; signing out stops the nightly.
- **`-StartWhenAvailable`.** If the machine was asleep or off at 01:00, the task starts as soon as it can. Such a late night still waits at most 4 hours for the gate lock.
- **The start time is local all year.** `New-ScheduledTaskTrigger -At 01:00` writes the start in UTC, which would start the task at 02:00 by the clock in summer; the `StartBoundary` line replaces it with the same local time without an offset, so the task starts at 01:00 by the wall clock all year. On the night the clocks go forward, the run stage reads its 05:00 deadline at the start's offset, so it stops waiting at 06:00 by the new clock, still 4 hours after the start; on the night they go back, the 4-hour cap ends the wait at 04:00 by the new clock.
- **`-ExecutionTimeLimit` of 6 hours.** The longest night is 4 hours of waiting plus one gate. A task you start by hand is not held to this limit.
- **`-MultipleInstances IgnoreNew`.** A start while a night is still running is dropped; the launcher's own lock refuses one too.
- **`--workers 8`.** The gate's worker count, passed on to `run_test_gate.py`. The Gate workers standing order runs gates at the wrapper's default of 12 and allows a lower count (8, then 3) only with a measured reason recorded. For the nightly, the Architect's ruling on #1968 (comments 7289929587 and 7305668742) sets the count by the commit charge before the gate: at or below 51% of the commit limit, 12; above 51%, 8; above 60%, 3. The measurements behind `--workers 8`: B1's two 8-worker gates on this machine started at 58.0% and 64.7% and peaked at 86.3% and 99.0% (#1968). Near the limit, tests fail with memory errors, and a red night stops merges. Nobody watches at 01:00, so the count is set here. Read *Committed* in Task Manager (*Performance*, *Memory*) at night with your usual programs open: at or below 51%, remove `--workers 8`; above 60%, use `--workers 3` (a gate of roughly 1 h 40 min, estimated, still inside the 6-hour limit). To change it, run step 3 again with `-Force` added to `Register-ScheduledTask`.

**4. Run it once now and check it.**

```powershell
Start-ScheduledTask -TaskName 'ProbOS nightly gate'
```

The night starts at once if the gate lock is free and takes about 40 minutes. While it runs, `Get-ScheduledTaskInfo -TaskName 'ProbOS nightly gate'` shows `LastTaskResult` 267009 (running). When it finishes, `LastTaskResult` is 0 and the status command above prints `nightly: green ... trigger=scheduled ... map=not-built`. A first night that is red follows the red procedure below; an error night prints its reason, and `nightly-gate.log` has the detail.

**The task's last result** is the script's exit code, never the verdict: **0** a night was recorded (read the verdict with the status command), **2** no `LOCALAPPDATA` and no `--state-root`, or a bad argument, **4** another launcher or nightly was running, **6** the record could not be written (see `nightly-gate.log`), **1** an unexpected fault: its traceback is in `nightly-gate.log` once the script has opened it (for the run stage, its console is in `nightly-launch.log` too).

**When the launcher refuses.** A worktree with changes, a path that is not a worktree of `D:\ProbOS` (or is `D:\ProbOS` itself, or a separate clone), or a failed fetch is recorded as an error night whose reason starts with `launch:`. Fix the cause (for changes: `git -C D:\ProbOS-worktrees\nightly status`, then remove them; nothing in that worktree is ever yours to keep) and the next night runs.

## A night on demand (`--now`)

```powershell
D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\nightly_gate.py --now --workers 8
```

This is the same launcher with `trigger = now`; pass the same `--workers` as the task: it fetches main, waits at most 4 hours for the gate lock and records the night. Run it in the background; it holds the gate lock for the length of a full gate. The orchestrator uses it in the red procedure below.

## The red procedure

AD-1391 S5 makes this a standing order; until it merges, it is this page's guidance, and the merge rules in the standing orders are unchanged.

A red night means pytest reported failures on main. While the last night is red, only a revert of the culprit, or a fix gated full, may merge.

1. If every failed node is flake-listed (the status command marks them), run one `--now` night. The record counts it.
2. Otherwise run the failing files serially at the red commit: blocks 1 and 2 of the bisect below make a worktree there and run them. This run is diagnostic only: it is never gate evidence, and a serial pass is not yet a flake. If they pass serially, clean up (bisect block 5) and run one `--now` night, the canonical full gate. If that night is green on the red night's tree (main has not moved: the same `tree` in both records), the pair is flake evidence: `D:\ProbOS\.venv\Scripts\python.exe D:\ProbOS-worktrees\nightly\scripts\gate_flake_record.py --check` lists it, reading the nightly worktree's `logs\gates`. Write the record from a branch lane, never in the nightly worktree (a change there stops the next night): `scripts/gate_flake_record.py --write --gates-dir D:\ProbOS-worktrees\nightly\logs\gates`; the Architect classifies the entry and it lands by pull request (the Flake record standing order). If the `--now` night is red again, go to step 3 and bisect at its worker count.
3. If they fail serially, bisect (below), revert the culprit by pull request through the normal workflow, then run `--now` until a night is green.
4. If two bisect attempts find no culprit, or the revert conflicts, the freeze holds: work goes on on branches without merges, and the Captain is told.
5. Two skipped nights in a row, two error nights in a row, or a `STALE` line: tell the Captain. None of them blocks a merge.

## The manual bisect

Bisect in a worktree of its own, never in the nightly's. Run the blocks below in one PowerShell window, in order: they share its variables. Every pytest command runs with `PYTHONPATH` set to the bisect worktree's `src`, because the venv's editable install points at `D:\ProbOS\src`: without it, pytest would import the main checkout's `probos`, not the commit under test. Block 5 restores `PYTHONPATH`.

**1. The inputs, from the ledger:** the last red night, the last green night and the red night's failing files.

~~~powershell
$rows = Get-Content "$env:LOCALAPPDATA\ProbOS-gate\nightly\nightly-ledger.jsonl" | Where-Object { $_ } | ForEach-Object { $_ | ConvertFrom-Json }
$redNight = $rows | Where-Object verdict -eq 'red' | Select-Object -Last 1
$greenNight = $rows | Where-Object verdict -eq 'green' | Select-Object -Last 1
$red = $redNight.commit
$green = $greenNight.commit
$failing = @(@($redNight.failed_nodeids) | Where-Object { $_ } | ForEach-Object { ($_ -split '::')[0] } | Select-Object -Unique)
"red $($redNight.run_id) $red; green $($greenNight.run_id) $green"
$failing
~~~

Stop if `$failing` is empty or the green night is newer than the red one: there is nothing to bisect.

**2. A worktree at the red commit, and the serial check** (the red procedure's step 2):

~~~powershell
git -C D:\ProbOS worktree add --detach D:\ProbOS-worktrees\bisect $red
Set-Location D:\ProbOS-worktrees\bisect
$savedPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = 'D:\ProbOS-worktrees\bisect\src'
if ($failing.Count) { D:\ProbOS\.venv\Scripts\pytest.exe @failing -q -n 0 -p no:randomly } else { 'no failing files: run block 1' }
~~~

If they pass, go to block 5, then back to the red procedure. If they fail (pytest exits 1), bisect:

**3. Start the bisect** over main's merges between the two nights:

~~~powershell
git log --first-parent --oneline "$green..$red"
git bisect start --first-parent $red $green
~~~

**4. One step.** Paste this block, read git's answer, and paste it again until git prints `... is the first bad commit`:

~~~powershell
if ($failing.Count) { D:\ProbOS\.venv\Scripts\pytest.exe @failing -q -n 0 -p no:randomly; $code = $LASTEXITCODE } else { 'no failing files: run block 1'; $code = $null }
if ($code -eq 0) { git bisect good } elseif ($code -eq 1) { git bisect bad } else { "no answer given to git (pytest exit $code)" }
~~~

Exit 0 answers `good` and exit 1 `bad`. Any other code gives no answer: 4 usually means a failing file does not exist yet at that commit (answer `git bisect skip`); otherwise read pytest's output and answer by hand. About 4 steps cover 12 merges.

**5. Clean up**, when git has named the first bad merge or you stop:

~~~powershell
git bisect reset
$env:PYTHONPATH = $savedPythonPath
Set-Location D:\ProbOS
git -C D:\ProbOS worktree remove D:\ProbOS-worktrees\bisect
~~~

If the files do not fail serially at the red commit, run blocks 2 and 4 with the red night's worker count (its manifest's `collection_totals.workers`; `-n 8` as registered) in place of `-n 0`. If neither reproduces, the failure is not reproducible and step 4 of the red procedure applies. `--first-parent` needs git 2.29 or later.

## Removing it

```powershell
Unregister-ScheduledTask -TaskName 'ProbOS nightly gate' -Confirm:$false
git -C D:\ProbOS worktree remove D:\ProbOS-worktrees\nightly
```

The record under `%LOCALAPPDATA%\ProbOS-gate` stays until you delete it.
````

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_the_launcher_updates_the_worktree_then_runs_its_copy` | the exact git commands and the child's command, in order | M9 |
| `test_a_missing_worktree_is_created_detached_at_main` | `worktree add --detach` at the fetched commit, then the child | M3 |
| `test_a_refused_launch_is_recorded_as_an_error_night` (5) | dirty, not registered, another repository's common directory, failed fetch, not a commit: an error night, no checkout, no child | M1, M2, M4, M8, M14 |
| `test_the_main_checkout_is_never_the_nightly_worktree` | round 1, S4c-1: the main checkout, named through an alias, is refused before any git command; an error night | M13 |
| `test_relative_paths_reach_the_child_absolute` | S4c-3: relative `--state-root`, `--repo`, `--worktree`, `--python` reach git and the child absolute | M15, M16 |
| `test_an_unexpected_fault_is_logged_before_it_propagates` | S4c-8: logged with its traceback in `nightly-gate.log`, propagated, no night recorded | M17 |
| `test_a_second_launcher_is_refused_by_the_launch_lock` | exit 4, nothing runs | M6 |
| `test_the_launcher_and_its_run_stage_record_one_green_night` | the seam: launcher, child run stage, one valid green record | M9 |
| `test_the_run_stage_takes_no_launch_lock` | deviation 2: the child runs while the launcher holds `launch.lock` | (control) |
| `test_the_child_runs_the_launchers_night_and_its_code_is_returned` (4) | the trigger, deadline and worker count passed on; the child's exit code returned | M5, M12 |
| `test_the_default_stage_is_the_launcher` | the task's command reaches the launcher | M7 |
| `test_the_child_runs_under_this_interpreter_from_the_worktree` | `sys.executable`, the script, the worktree as working directory | M10, M11 |
| `test_the_document_registers_what_the_launcher_accepts` | the document's task line parses to the launcher; paths and settings pinned, the local `StartBoundary` included | M7, M20 |
| `test_the_documents_powershell_blocks_can_be_pasted` | S4c-4, S4c-5: 11 blocks, none with a `<...>` placeholder; the bisect sets `PYTHONPATH` and answers git from pytest's exit code | M18, M19 |

Counts: 14 functions; 1 + 1 + 5 + 1 + 1 + 1 + 1 + 1 + 1 + 4 + 1 + 1 + 1 + 1 = **21 collected**.

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_status.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly
```
Expected: all pass; 21, 59 and 101 collected in the first three files.

## 7. Mutation rows

Not run by the Architect. Mutate `scripts/nightly_gate.py` in place (M18 to M20: `docs/development/nightly-gate.md`) (keep a `.mutbak`), run the first two files of the focused command, restore. Round 1 repair: the campaign of record is redone in full, M0 to M20, on the repaired blobs (both fakes changed). Killed by at least the named tests. One campaign of record: the sha256 of `scripts/nightly_gate.py`, the new test file and the document.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S4c-M0 | none | all pass |
| S4c-M1 | `if changes:` becomes `if False:` | `dirty` |
| S4c-M2 | `if not _registered(` becomes `if False and not _registered(` | `not-registered` |
| S4c-M3 | `if not worktree.exists():` becomes `if False:` | the missing-worktree test |
| S4c-M4 | `if not _OBJECT_ID.fullmatch(commit):` in `prepare_worktree` becomes `if False:` | `not-a-commit` |
| S4c-M5 | `if options.trigger == "now":` becomes `if False:` | the `now` case |
| S4c-M6 | `stack.enter_context(_gate_module().GateLock(options.state_root / LAUNCH_LOCK_NAME))` becomes `pass` | the second-launcher test |
| S4c-M7 | `default="launch",` becomes `default="run",` | the default-stage test, the document test |
| S4c-M8 | the refusal's `return _record_under_lock(...)` becomes `return EXIT_RECORDED` | all five refusal cases (no record) |
| S4c-M9 | in `main`, `if args.stage == "run":` becomes `if True:` | the launcher-order test, the seam test |
| S4c-M10 | `[sys.executable, str(script), *args]` becomes `[sys.executable, *args]` | the interpreter test |
| S4c-M11 | `cwd=script.parent.parent,` becomes `cwd=script.parent,` | the interpreter test |
| S4c-M12 | in `child_arguments`, `if options.workers is not None:` becomes `if False:` | the `workers` case |
| S4c-M13 | in `prepare_worktree`, `if os.path.normcase(str(worktree.resolve())) == os.path.normcase(str(repo.resolve())):` becomes `if False:` | the main-checkout test |
| S4c-M14 | `if os.path.normcase(str(gate_lock_path(runner, worktree))) != os.path.normcase(` becomes `if False and os.path.normcase(str(gate_lock_path(runner, worktree))) != os.path.normcase(` | `foreign` |
| S4c-M15 | in `_parser`, the `--repo` option's `type=_path_argument,` becomes `type=Path,` | the relative-paths test (the fetch's directory) |
| S4c-M16 | in `_parser`, `"--state-root", type=_path_argument,` becomes `"--state-root", type=Path,` | the relative-paths test (the child's `--state-root`) |
| S4c-M17 | in `main`, delete `LOG.exception("the %s stage failed unexpectedly", args.stage)` | the unexpected-fault test |
| S4c-M18 | the document, bisect block 2: `worktree add --detach D:\ProbOS-worktrees\bisect $red` becomes `worktree add --detach D:\ProbOS-worktrees\bisect <red commit>` | the blocks test |
| S4c-M19 | the document: delete `$env:PYTHONPATH = 'D:\ProbOS-worktrees\bisect\src'` | the blocks test |
| S4c-M20 | the document: delete the `$t.StartBoundary = ...` line | the document test |

## 8. Gate and completion

This slice belongs to batch B2b (S4b2, then S4c). B2b's gate and acceptance are S4b2's section 8: the gate is one live run of `nightly_gate.py --stage run --now` on B2b's frozen head, which holds this slice. Because S4c is in that head, the live run executes C-6's and C-7's code: `main`'s dispatch sends `--stage run` to the run stage (C-7) in the merged script whose default stage is `launch` (C-6). The launcher stage itself is **not** run before the merge (its fetch would check out a `main` that lacks S4c), so its live proof is the Captain's step 4 after the merge, checked with the status command. **#1968:** S4c is ticked when B2b merges; registering the task is the Captain's required action, reported by the orchestrator after the merge (closure plan: B2a, B2b, then the task).

## 9. Tracking

**C-11** (`PROGRESS.md`, the empty line before the `#1905 F5` heading and that heading)

SEARCH:
```

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```
REPLACE:
```
- **S4c, the nightly launcher and the Captain's steps.** `nightly_gate.py`'s default stage, `launch`, holds `launch.lock`, fetches `origin main` in `D:\ProbOS`, checks it out detached in `D:\ProbOS-worktrees\nightly` (creating a missing worktree, refusing the main checkout itself, one with changes, or one that is not the repository's (unlisted, or with another git common directory), each refusal recorded as an error night), and re-runs the worktree's copy with `--stage run`, returning its exit code; path options reach the child absolute, and an unexpected fault is logged with its traceback and propagates. `docs/development/nightly-gate.md` holds the Captain's `Register-ScheduledTask` steps (01:00 local time daily, `pythonw.exe`, Interactive logon, wake and late-start rules), the exit codes, `--now`, the red procedure and the manual bisect; a test parses the task's argument line with the launcher's parser. The Captain registers the task after the batch merges. Contract `prompts/ad-1391-s4c-nightly-launcher.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```

**C-12** (`DECISIONS.md`)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S4c: every night runs main's own copy of the nightly.* The task starts the worktree's script, whose launcher fetches main, checks it out and re-runs the new copy, so a fix to the nightly takes effect the night after it merges. The launcher and the run stage hold separate locks (`launch.lock`, `nightly.lock`), because a child process cannot hold a lock its parent holds. A launcher that refuses (changes in the worktree, a failed fetch) records an error night, so the two-error-night report surfaces it. An unexpected exception is a defect, not a refusal: it is logged with its traceback and propagates, recording no night (the task's last result and the `STALE` line surface it). The task starts at 01:00 local time all year (a `StartBoundary` without an offset).
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair as S4b1's section 9 says.

## 10. Diff Reviewer: properties to verify

- **(a) No push.** The launcher's git commands are exactly section 2's; `SystemRunner.git` still refuses the four words; nothing writes to `D:\ProbOS`'s checkout beyond `fetch` and `worktree add`.
- **(b) Refusals are recorded.** Every refusal path in `prepare_worktree` reaches `_record_under_lock` with `launch:` in the error; no refusal reaches `reexec` or `checkout`. The main checkout (by resolved path) is refused before the fetch; a worktree whose git common directory is not the repository's is refused before `status` and `checkout`. An unexpected exception is logged with its traceback in `nightly-gate.log` and propagates.
- **(c) Locks.** The launcher holds `launch.lock` across `prepare_worktree` and the child's run; the child takes `nightly.lock` (S4b2) and never `launch.lock`.
- **(d) The child** is `sys.executable <worktree>/scripts/nightly_gate.py --stage run ...` with the launcher's state root, worktree, interpreter and trigger or deadline, every path absolute; its exit code is returned unchanged.
- **(e) The document agrees with the code and the standing orders.** Its task line parses to the launcher; the paths, the time limit and the 4-hour wait agree with `DEFAULT_WORKTREE`, `DEFAULT_REPO` and `MAX_WAIT`; it states that S5 makes the red procedure a standing order and that a serial rerun is diagnostic only (`.github/agents/orchestrator.agent.md`, the gate section); it gives no step to the Builder or the orchestrator that the standing orders forbid. Every PowerShell block pastes as written (no `<...>` placeholder); diagnostic pytest runs set `PYTHONPATH` to the bisect worktree's `src`; the red procedure takes the canonical `--now` night before any flake record and writes the record outside the nightly worktree; the trigger's start is local; the worker thresholds are cited as the Architect's ruling on #1968 and the charge figures as measurements.
- **(f) Hermetic tests.** Every path is under `tmp_path`; no real git, task, sleep or `LOCALAPPDATA`.
- **(g) Scope.** C-1 to C-7 in the script, two new files, two tracker hunks and the ledger pair. `tests/test_ad1391_nightly_gate.py` is unchanged.

Consumers that must accept it: the Captain's scheduled task (the document's command); the orchestrator's `--now` runs; S4b2's run stage as the child; S5, which turns the red procedure into a standing order and rewords the "is to pass it" texts.

## 11. What this does NOT change

The run stage's behaviour (S4b2), the record (S4a, S4b1), the wrapper, the selector; any standing order or `.github/` file (S5); `mkdocs.yml` (the page joins the site's files, as most of `docs/development/` does, without a navigation entry); anything under `src/probos`. No scheduled task is registered and no worktree is created by this slice.

## 12. Acceptance criteria

1. C-1 to C-7, C-11 and C-12 each match once on S4b2's commit; C-8 and C-9 create the two files; the ledger regenerates with `--check` exit 0.
2. The focused command passes; the new file collects 21 and S4b2's file still 59.
3. S4c-M1 to M20 are killed as section 7 says.
4. B2b's section 8 (S4b2's prompt) passes.
5. Section 10's properties hold.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-01, at `526fbb3d`, and S4b2's P-1 text)

| Claim | Command | Hit |
|---|---|---|
| the anchors are S4b2's own text | read `prompts/ad-1391-s4b-nightly-run-stage.md`, P-1 | each C-1 to C-7 SEARCH is a block of P-1 that occurs once in it |
| the venv's interpreters | glob `D:/ProbOS/.venv/Scripts/pythonw.exe`; read `D:/ProbOS/.venv/pyvenv.cfg:1-5` | the file exists; `home = ...cpython-3.12-windows-x86_64-none`, `version_info = 3.12.13` |
| ignored paths in the worktree | grep `.gitignore` | `:8` `__pycache__/`; `:121` `/logs/*` |
| the design's task block | read `logs/architect/inputs/ad1391-design-answer.md:149-161` | `pythonw.exe`, `-Argument '...nightly_gate.py --deadline 05:00'`, `-WorkingDirectory`, `-Daily -At 01:00`, the settings, Interactive, `Register-ScheduledTask`, `Start-ScheduledTask` |
| the red procedure and bisect | read `ad1391-design-answer.md:163-180` | steps 1 to 5; bisect inputs, first-parent merges, serially then at 12 workers |
| the gate standing order | read `.github/agents/orchestrator.agent.md:155-164` (S4a's section 13) | canonical wrapper; "A serial rerun is diagnostic only" |
| docs pages outside the navigation | read `mkdocs.yml:88-98`; glob `docs/development/*.md` | the navigation lists 11 of 52 development pages; no `strict` setting |
| no test scans every development page | grep `"development"\).(r?glob)\|development/\*\.md` in `tests/` | none |
| the retired-name scan does not cover `docs/` | read `tests/test_standing_orders_layout.py:161` | `(".github", "scripts", "src", "tests")` |
| a task started on demand bypasses the time limit | [TaskSettings.ExecutionTimeLimit](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit) | "a task that is started on demand will not be terminated if it exceeds the ExecutionTimeLimit" |

**Each SEARCH occurs exactly once** in S4b2's P-1: C-1 the docstring's last paragraph (`The processes the nightly spawns, ...`, as S4b2's round-1 repair left it); C-2 `NIGHTLY_LOCK_NAME = "nightly.lock"`; C-3 the protocol's `run_wrapper` (the only one with that docstring); C-4 `return completed.returncode` followed by `def now` (the `SystemRunner` block; `git` returns `completed.stdout`); C-5 `def _clock_argument(`; C-6 `choices=("run",)`; C-7 `return _run_stage(options, runner or SystemRunner(), hook or default_map_hook())`. C-11 and C-12: S4b1's section 13 anchors, still once after S4b1 to S4b2.

## 14. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| the two new files do not exist | glob `tests/test_ad1391_nightly_launcher.py`, `docs/development/nightly-gate.md` | none | yes |
| no hook path or post-checkout hook is configured in the repository | grep `post-checkout\|hooksPath` in `scripts/`, `.pre-commit-config.yaml`, `docs/development/contributing.md` | none | yes (the Captain's local `.git/hooks` was not read) |

**Not verified:** the tests and the rows (no pytest); the document's PowerShell commands (never run, by design; their parameters are Q4's, already used by the Captain's two existing tasks per `ad1391-design-answer.md:149`); that `LastTaskResult` reads 267009 while a task runs (documented Task Scheduler code `SCHED_S_TASK_RUNNING`); whether *Allow wake timers* is enabled on this machine.

## 15. Prior Art and Blind Spots

Date used: 2026-12-01. No reference-project row covers schedulers (S4a section 14). Two searches on Task Scheduler semantics; one fact adopted (the on-demand bypass of the time limit). Whether a stopped task's child processes are killed is not documented in what was found, so the design keeps the longest night well inside the limit instead of relying on it.

**Blind spots:**
1. **Signing out** stops the nightly (Interactive logon); the `STALE` line reports it after 30 hours. The document says so.
2. **A post-checkout hook** in `D:\ProbOS\.git\hooks` would run on every nightly checkout; none is configured in the repository (section 14), and the Captain's local hooks were not read.
3. **A fetch racing the main lane's own fetch** can fail on a ref lock; it is recorded as an error night and the next night retries.
4. **An unexpected exception under `pythonw.exe`** has no console: `main` logs it with its traceback to `nightly-gate.log` and propagates (the task's last result is 1); one raised before the log is open (creating the state root) leaves only the last result. The run stage's console goes to `nightly-launch.log`.
5. **A lane in a separate clone** does not share the gate lock (the document says so).

## 16. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless), against S4b2's P-1 text at base `526fbb3d`. Not run: pytest, the mutation rows, any script or PowerShell command.
- **Revision (2026-12-01, about 06:15Z): the B2 batching decision (read-only consult b2plan; recorded on #1968, comment `7302476812`).** Decided: S4c joins S4b2 in batch B2b, whose gate is the live `--stage run --now` run (S4b2's section 8), so the live run covers C-6's and C-7's code (the launcher stage itself still runs only after the merge, the Captain's step 4). Dispositions: the header, section 3's step 5, section 8 and acceptance item 4 name B2b; the C-9 document's heading "after batch B2 merges" becomes "after AD-1391's S4c merges" (C-9 is a new file, so no SEARCH moves; no C-8 test reads that heading, grep `Registering` finds it once). No SEARCH, test, mutation row or tracker hunk changed; C-1 to C-7, C-11 and C-12 are as drafted.
- **Round 1 repair (2026-12-01, about 13:00Z): nine Diff Reviewer findings and one base finding, read-only consult, together with S4b2's round 1.** All repaired. S4c-1: `prepare_worktree` refuses a worktree equal to `--repo` (resolved, case-folded) before the fetch. S4c-2: a present worktree's git common directory must be the repository's (`gate_lock_path` in each). S4c-3: every path option is made absolute where the parser reads it (S4b2's `_path_argument`; C-6's `--repo` uses it). S4c-4 to S4c-7 and S4c-9, the document: the bisect is five blocks fed from the ledger (no placeholders, good/bad answered from pytest's exit code, cleanup separate); every diagnostic pytest runs with `PYTHONPATH` on the bisect worktree's `src`; the red procedure takes the canonical `--now` night before any flake record and writes the record from a branch lane; the trigger's `StartBoundary` is a local time without an offset; the worker thresholds are cited as the Architect's ruling on #1968 and the charge figures as measurements. S4c-8: `main` logs an unexpected exception with its traceback and propagates; it records no night, because such an exception is a defect, not a refusal (C-7). The base finding is S4b2's F4; `GreenRunner` now writes the JUnit report and the collection artefact and answers the tree query (S4b2's F1). C-1 is re-anchored on S4b2's repaired docstring. The bisect's new blocks use `~~~` fences: the oracle's block format cannot carry a bare three-backtick line in a REPLACE. Tests 10/16 to 14/21; rows M13 to M20 new; the campaign of record is redone in full.
- **Round 2 repair (2026-12-01, about 14:05Z): one Diff Reviewer finding, read-only consult.** F1 (P3): C-8's docstring for `test_the_documents_powershell_blocks_can_be_pasted` said "pwsh is not on Linux CI". That was an unproven claim of absence added by the round-1 repair (`.github/workflows/ci.yml` runs on `ubuntu-latest`, and the runner image was not enumerated). Classified as a claim defect introduced by that repair, not a size finding. The sentence is deleted and not replaced, because no claim about CI has been verified. Only the test file's blob changes. No test, count, mutation row, section 6 text or tracker hunk changes. The campaign of record stands: no mutant reads a docstring, so the Builder records the test file's new sha256 beside the old one.
