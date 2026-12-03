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
