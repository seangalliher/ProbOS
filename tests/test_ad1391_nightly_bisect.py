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
    working-directory name, or per checkout name when asked with ``--git-dir=<checkout>/.git``.
    ``root`` is the main checkout (the default common directory's parent): as real git does,
    ``worktree remove`` refuses it and any path the fake does not list. ``census_seconds`` is the
    time each census takes; ``fail_add`` plants a failing ``worktree add``: ``"before"`` it
    creates anything, or ``"after"`` it created and registered the worktree (as git does when a
    post-checkout hook fails).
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
        census_seconds: float = 0.0,
        fail_add: str | None = None,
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
        self.census_seconds = census_seconds
        self.fail_add = fail_add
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
        if args[0].startswith("--git-dir="):
            assert args[1:] == ["rev-parse", "--git-common-dir"], args
            checkout = Path(args[0][len("--git-dir="):]).parent
            self._inside(checkout)
            return f"{self.commons.get(checkout.name, self.root / 'common')}\n"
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
            if self.fail_add == "before":
                raise RuntimeError("git worktree add exited 128: planted")
            path.mkdir(parents=True, exist_ok=True)
            self.listed.append(path)
            if self.fail_add == "after":
                raise RuntimeError("git worktree add exited 1: planted post-checkout hook")
            return ""
        if args[:3] == ["worktree", "remove", "--force"]:
            path = Path(args[3])
            self._inside(path)
            if path.resolve() == self.root:
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is a main working tree")
            if not any(entry.resolve() == path.resolve() for entry in self.listed):
                raise RuntimeError(f"git worktree remove exited 128: '{path}' is not a working tree")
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
        self.clock += timedelta(seconds=self.census_seconds)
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
    """Each case is refused by exactly one guard of ``claim_bisect_worktree``, the one its id names.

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
