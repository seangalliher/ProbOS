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
selector = _load("ad1391_nightly_launcher_selector", REPO_ROOT / "scripts" / "select_tests.py")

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
        "-ExecutionTimeLimit (New-TimeSpan -Hours 8)",
        "-LogonType Interactive",
        "-RunLevel Limited",
        f"git -C {PureWindowsPath(str(ng.DEFAULT_REPO))} worktree add --detach {worktree} origin/main",
    ):
        assert setting in text, setting
    longest = ng.MAX_WAIT + timedelta(hours=1, minutes=45) + timedelta(seconds=selector.CAPTURE_TIMEOUT_SECONDS)
    assert longest < timedelta(hours=8), "the time limit outlasts the longest night: the wait, a 3-worker gate and the map's capture"


def test_the_documents_powershell_blocks_can_be_pasted() -> None:
    """No block holds a <placeholder> (PowerShell reserves '<'); the bisect sets PYTHONPATH and
    answers git from pytest's exit code."""
    text = DOC.read_text(encoding="utf-8")
    blocks = re.findall(r"^(?:```|~~~)powershell\n(.*?)^(?:```|~~~)$", text, re.M | re.S)
    # AD-1391 P2a (#1968): the twelfth block runs the automated bisect by hand.
    assert len(blocks) == 12, len(blocks)
    for block in blocks:
        assert not re.search(r"<[A-Za-z][^>\n]*>", block), block
    joined = "\n".join(blocks)
    assert "$env:PYTHONPATH = 'D:\\ProbOS-worktrees\\bisect\\src'" in joined
    assert "if ($code -eq 0) { git bisect good } elseif ($code -eq 1) { git bisect bad }" in joined
