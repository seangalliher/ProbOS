"""AD-1391 S4b (#1968): the nightly run stage (scripts/nightly_gate.py).

A fake runner stands in for git, the gate lock, the wrapper and the clock. It records every call,
refuses any path outside tmp_path and any git command the nightly must never send, and its sleep
moves its own clock, so no test waits. Its wrapper writes a manifest whose keys are exactly
run_test_gate.GateResult's fields, under the wrapper's own file-name pattern.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import importlib.util
import json
import logging
import sys
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from types import ModuleType
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_gate.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = _load("ad1391_nightly_gate", SCRIPT)
ns = ng.ns

COMMIT = "a" * 40
OTHER = "d" * 40
TREE = "b" * 40
OTHER_TREE = "c" * 40
NODE = "tests/test_a.py::test_one"
START = datetime(2026, 12, 1, 1, 0, tzinfo=timezone(timedelta(hours=1)))
RUN_ID = "20261201-010000"
LABEL = f"nightly-{RUN_ID}"
RECEIPT = b'{"status": "passed"}\n'
RECEIPT_SHA = hashlib.sha256(RECEIPT).hexdigest()
SERIAL = {
    "version": 1, "marker": "process_timing", "ran": True, "reason": None, "nodes": 41,
    "files": ["tests/test_t.py"], "seconds": 300.0, "exit_code": 0, "junit_path": None,
    "failed_nodeids": [],
}
OUTCOMES: dict[str, dict[str, Any]] = {
    "green": {},
    "red": {"wrapper_exit_code": 1, "pytest_exit_code": 1, "failed_nodeids": [NODE], "flake_listed": [NODE]},
    "error": {"wrapper_exit_code": 5, "error": "serial pass collected a different node set from the marked files"},
    "lock-held": {
        "wrapper_exit_code": 4, "pytest_exit_code": None, "failed_nodeids": None, "flake_listed": None,
        "serial_pass": None, "tested_tree": None, "elapsed_seconds": 1.0,
        "error": "Another run_test_gate.py invocation owns X/probos-test-gate.lock (pid=7)",
    },
    "pytest-running": {
        "wrapper_exit_code": 2, "pytest_exit_code": None, "failed_nodeids": None, "flake_listed": None,
        "serial_pass": None, "tested_tree": None, "elapsed_seconds": 1.0,
        "error": "Another pytest process is already running; wait for it to finish: 7 pytest",
    },
    "not-requested": {"serial_pass": {**SERIAL, "ran": False, "reason": "not requested"}},
    "no-serial-block": {"serial_pass": None},
    "other-tree": {"tested_tree": OTHER_TREE},
    "red-other-tree": {
        "wrapper_exit_code": 1, "pytest_exit_code": 1, "failed_nodeids": [NODE], "flake_listed": [NODE],
        "tested_tree": OTHER_TREE,
    },
    "no-junit": {"junit_path": "logs/gates/missing.xml"},
    "no-collection": {"collection_path": "logs/gates/missing.collection.json"},
}


class _Mountain(tzinfo):
    """A zone with clock changes, as zoneinfo's are, without tzdata on Windows: America/Denver's
    rules for the nights the tests use, by the wall clock: -06:00 from 2026-03-08 03:00 to
    2026-11-01 02:00 and from 2027-03-14 03:00, -07:00 otherwise."""

    def utcoffset(self, dt: datetime | None) -> timedelta:
        if dt is None:
            return timedelta(hours=-7)
        wall = dt.replace(tzinfo=None)
        summer = (
            datetime(2026, 3, 8, 3) <= wall < datetime(2026, 11, 1, 2)
            or wall >= datetime(2027, 3, 14, 3)
        )
        return timedelta(hours=-6 if summer else -7)

    def dst(self, dt: datetime | None) -> timedelta:
        return self.utcoffset(dt) - timedelta(hours=-7)

    def tzname(self, dt: datetime | None) -> str:
        return "MDT" if self.dst(dt) else "MST"


MOUNTAIN = _Mountain()


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """run_test_gate.py under its own name, so no other test module's copy moves."""
    name = "ad1391_s4b_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


class FakeRunner:
    """Records every call; refuses paths outside ``root`` and unsafe git; ``sleep`` moves its clock."""

    def __init__(
        self,
        gate: ModuleType,
        root: Path,
        *,
        outcomes: Sequence[str] = (),
        lock: Sequence[bool] = (),
        commit: str = COMMIT,
        wrapper_exit: int | None = None,
    ) -> None:
        self.fields = [field.name for field in dataclasses.fields(gate.GateResult)]
        self.root = root.resolve()
        self.outcomes = list(outcomes)
        self.lock = list(lock)
        self.commit = commit
        self.wrapper_exit = wrapper_exit
        self.clock = START
        self.calls: list[tuple[Any, ...]] = []
        self.runs = 0

    def _inside(self, path: Path) -> None:
        assert Path(path).resolve().is_relative_to(self.root), path

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        self._inside(cwd)
        assert not ng.FORBIDDEN_GIT_WORDS.intersection(args), args
        self.calls.append(("git", *args))
        if list(args) == ["rev-parse", "HEAD"]:
            return f"{self.commit}\n"
        if list(args) == ["rev-parse", "--git-common-dir"]:
            return f"{self.root / 'common'}\n"
        if list(args) == ["rev-parse", "--verify", f"{self.commit}^{{tree}}"]:
            return f"{TREE}\n"
        raise AssertionError(f"unexpected git {list(args)}")

    def gate_lock_free(self, lock_path: Path) -> bool:
        self._inside(lock_path)
        self.calls.append(("probe",))
        return self.lock.pop(0) if self.lock else True

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        self._inside(cwd)
        self._inside(log)
        self.calls.append(("wrapper", *argv))
        kind = self.outcomes.pop(0)
        self.runs += 1
        if kind == "no-manifest":
            return 5
        label = argv[list(argv).index("--label") + 1]
        gates = Path(cwd) / "logs" / "gates"
        gates.mkdir(parents=True, exist_ok=True)
        stem = f"20261201T000000.{self.runs:06d}Z-{label}-0123456789ab-p4242-{self.runs:08x}"
        (gates / f"{stem}.xml").write_text("<testsuites/>", encoding="utf-8")
        (gates / f"{stem}.collection.json").write_text("{}", encoding="utf-8")
        values = {
            "wrapper_exit_code": 0, "pytest_exit_code": 0, "interrupted": False, "tree_changed": False,
            "error": "", "elapsed_seconds": 1800.0, "tested_tree": TREE, "failed_nodeids": [],
            "flake_listed": [], "serial_pass": SERIAL, "log_path": f"logs/gates/{stem}.log",
            "junit_path": f"logs/gates/{stem}.xml",
            "collection_path": f"logs/gates/{stem}.collection.json", **OUTCOMES[kind],
        }
        manifest = dict.fromkeys(self.fields)
        manifest.update(values, label=label)
        assert set(manifest) == set(self.fields), "the fake writes only GateResult's fields"
        (gates / f"{stem}.json").write_text(json.dumps(manifest), encoding="utf-8")
        if values["wrapper_exit_code"] == 0:
            (Path(cwd) / argv[list(argv).index("--receipt") + 1]).write_bytes(RECEIPT)
        self.clock += timedelta(seconds=values["elapsed_seconds"])
        return values["wrapper_exit_code"] if self.wrapper_exit is None else self.wrapper_exit

    def now(self) -> datetime:
        return self.clock

    def sleep(self, seconds: float) -> None:
        self.calls.append(("sleep", seconds))
        self.clock += timedelta(seconds=seconds)


class RecordingHook:
    """A map hook that records its calls and raises or returns what the test plants."""

    def __init__(self, outcome: Any = None, error: Exception | None = None) -> None:
        self.outcome = ns.NOT_BUILT if outcome is None else outcome
        self.error = error
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def capture(self, **kwargs: Any) -> Any:
        self.calls.append(("capture", kwargs))
        if self.error is not None:
            raise self.error
        return self.outcome

    def revouch(self, **kwargs: Any) -> Any:
        self.calls.append(("revouch", kwargs))
        return self.outcome


def _options(tmp_path: Path, **changes: Any) -> Any:
    values: dict[str, Any] = {
        "state_root": tmp_path / "state",
        "worktree": tmp_path / "worktree",
        "python": tmp_path / "python.exe",
        "trigger": "scheduled",
        "deadline": "05:00",
    }
    values.update(changes)
    return ng.NightOptions(**values)


def _row(verdict: str, run_id: str, *, commit: str = COMMIT, **changes: Any) -> Any:
    """An earlier night's record, valid for its verdict."""
    ran = verdict != "skipped"
    values: dict[str, Any] = {
        "run_id": run_id,
        "trigger": "scheduled",
        "verdict": verdict,
        "started_at": "2026-11-30T01:00:00+01:00",
        "finished_at": "2026-11-30T01:40:00+01:00",
        "duration_seconds": 2400.0,
        "lock_wait_seconds": 0.0,
        "commit": commit,
        "tree": TREE,
        "gate_ran": ran,
        "vouched_from": None,
        "label": f"nightly-{run_id}" if ran else None,
        "wrapper_exit_code": {"green": 0, "red": 1, "error": 5}.get(verdict),
        "pytest_exit_code": {"green": 0, "red": 1, "error": 0}.get(verdict),
        "gate_seconds": 1800.0 if ran else None,
        "failed_nodeids": {"green": [], "red": [NODE], "error": []}.get(verdict),
        "flake_listed": [] if ran else None,
        "receipt": f"2026-11-30/nightly-{run_id}.receipt.json" if verdict == "green" else None,
        "receipt_sha256": RECEIPT_SHA if verdict == "green" else None,
        "manifest": None,
        "map": ns.NOT_BUILT,
        "consecutive_skipped": 1 if verdict == "skipped" else 0,
        "consecutive_error": 1 if verdict == "error" else 0,
        "error": "planted" if verdict in ("error", "skipped") else "",
    }
    values.update(changes)
    return ns.NightlyStatus(**values)


def _seed(state: Path, *rows: Any) -> None:
    """Earlier nights: each in the ledger (a green that ran, with its archived receipt), the last as status."""
    for row in rows:
        if row.verdict == "green" and row.gate_ran:
            path = state / row.receipt
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(RECEIPT)
        ns.append_ledger(state / ns.LEDGER_NAME, row)
    ns.write_status(state / ns.STATUS_NAME, rows[-1])


def _main_args(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "--stage", "run",
        "--state-root", str(tmp_path / "state"),
        "--worktree", str(tmp_path / "worktree"),
        "--python", str(tmp_path / "python.exe"),
        *extra,
    ]


# ---------------------------------------------------------------------------
# What the nightly spawns and finds: pinned against the wrapper itself
# ---------------------------------------------------------------------------


def test_the_nightly_spawns_the_full_gate_with_the_serial_pass(tmp_path: Path) -> None:
    python, worktree = tmp_path / "python.exe", tmp_path / "worktree"
    assert ng.wrapper_command(python, worktree, RUN_ID) == [
        str(python),
        str(worktree / "scripts" / "run_test_gate.py"),
        "--serial-process-timing",
        "--label",
        LABEL,
        "--receipt",
        f"logs/gates/{LABEL}.receipt.json",
    ]


def test_the_wrapper_accepts_the_nightly_command(gate: ModuleType) -> None:
    args = gate._parse_args(ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID)[2:])
    assert args.serial_process_timing is True and args.preflight_only is False
    assert args.workers == gate.DEFAULT_WORKERS and args.label == LABEL
    assert args.receipt == Path(f"logs/gates/{LABEL}.receipt.json")
    assert gate._slugify_label(LABEL) == LABEL, "the wrapper keeps the label, so its files carry it"


def test_a_worker_count_reaches_the_wrapper_only_when_given(gate: ModuleType, tmp_path: Path) -> None:
    default = ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID)
    counted = ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID, 8)
    assert "--workers" not in default and counted == [*default, "--workers", "8"]
    assert gate._parse_args(counted[2:]).workers == 8
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    code = ng.main(_main_args(tmp_path, "--workers", "8"), runner=runner, hook=RecordingHook(), environ={})

    spawned = [call for call in runner.calls if call[0] == "wrapper"]
    assert code == ng.EXIT_RECORDED and len(spawned) == 1
    assert list(spawned[0][1:]) == ng.wrapper_command(tmp_path / "python.exe", tmp_path / "worktree", RUN_ID, 8)


def test_the_manifest_name_is_the_wrappers(gate: ModuleType, tmp_path: Path) -> None:
    log, junit, manifest = gate._artifact_paths(tmp_path, label=LABEL, head="0123456789ab")
    pattern = ng.manifest_pattern(LABEL)
    assert pattern.fullmatch(manifest.name)
    for other in (
        log.name,
        junit.name,
        junit.with_suffix(".collection.json").name,
        f"{LABEL}.receipt.json",
        manifest.name.replace(LABEL, "nightly-20261201-010001"),
    ):
        assert not pattern.fullmatch(other), other


def test_the_gate_lock_is_the_wrappers(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "_git_common_dir", lambda _root: tmp_path.resolve() / "common")
    runner = FakeRunner(gate, tmp_path)
    assert ng.gate_lock_path(runner, tmp_path / "worktree") == gate._gate_lock_path(tmp_path / "worktree")


def test_the_serial_pass_texts_are_the_wrappers(gate: ModuleType) -> None:
    assert ng.SERIAL_NOT_REQUESTED == gate._SERIAL_NOT_REQUESTED


# ---------------------------------------------------------------------------
# One night
# ---------------------------------------------------------------------------


def test_a_green_night_is_archived_and_recorded(gate: ModuleType, tmp_path: Path) -> None:
    runner, hook, options = FakeRunner(gate, tmp_path, outcomes=["green"]), RecordingHook(), _options(tmp_path)

    status = ng.run_night(options, runner, hook)

    archive = options.state_root / "2026-12-01"
    assert (status.verdict, status.gate_ran, status.commit, status.tree) == ("green", True, COMMIT, TREE)
    assert (status.label, status.wrapper_exit_code, status.gate_seconds) == (LABEL, 0, 1800.0)
    assert (status.failed_nodeids, status.lock_wait_seconds, status.error) == ([], 0.0, "")
    assert status.receipt == f"2026-12-01/{LABEL}.receipt.json"
    assert status.receipt_sha256 == RECEIPT_SHA
    assert (options.state_root / status.manifest).is_file() and len(list(archive.iterdir())) == 4
    assert status.map == ns.NOT_BUILT and ns.validate_status(status.payload()) == []
    assert hook.calls == [
        ("capture", {"commit": COMMIT, "tree": TREE, "receipt": archive / f"{LABEL}.receipt.json", "archive_dir": archive})
    ]
    assert runner.calls == [
        ("git", "rev-parse", "HEAD"),
        ("git", "rev-parse", "--git-common-dir"),
        ("git", "rev-parse", "--verify", f"{COMMIT}^{{tree}}"),
        ("probe",),
        ("wrapper", *ng.wrapper_command(options.python, options.worktree, RUN_ID)),
    ]


def test_a_red_night_names_its_failures_and_captures_no_map(gate: ModuleType, tmp_path: Path) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["red"]), hook)

    assert (status.verdict, status.failed_nodeids, status.flake_listed) == ("red", [NODE], [NODE])
    assert (status.receipt, status.receipt_sha256) == (None, None) and status.manifest is not None
    assert status.map == ns.NOT_BUILT and hook.calls == []


def test_the_lock_is_polled_every_minute_without_sleeping(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"], lock=[False, False])

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert [call for call in runner.calls if call[0] in ("probe", "sleep")] == [
        ("probe",), ("sleep", 60.0), ("probe",), ("sleep", 60.0), ("probe",),
    ]
    assert status.verdict == "green" and status.lock_wait_seconds == 120.0


@pytest.mark.parametrize("kind", ["lock-held", "pytest-running"])
def test_a_busy_run_is_polled_again(gate: ModuleType, tmp_path: Path, kind: str) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=[kind, "green"])

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert status.verdict == "green" and status.lock_wait_seconds == 61.0
    assert [call[0] for call in runner.calls].count("wrapper") == 2 and ("sleep", 60.0) in runner.calls


@pytest.mark.parametrize(("previous", "count"), [(None, 1), ("skipped", 2)])
def test_no_admitted_run_before_the_deadline_is_skipped(
    gate: ModuleType, tmp_path: Path, previous: str | None, count: int
) -> None:
    if previous is not None:
        _seed(tmp_path / "state", _row(previous, "20261130-010000"))
    runner = FakeRunner(gate, tmp_path, lock=[False] * 1000)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.gate_ran, status.label, status.commit) == ("skipped", False, None, COMMIT)
    assert status.lock_wait_seconds == 14400.0 and status.consecutive_skipped == count
    assert runner.calls.count(("probe",)) == 240 and not any(call[0] == "wrapper" for call in runner.calls)


def test_an_error_night_keeps_its_reason_and_counts(gate: ModuleType, tmp_path: Path) -> None:
    _seed(tmp_path / "state", _row("error", "20261130-010000"))

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["error"]), RecordingHook())

    assert (status.verdict, status.consecutive_error, status.consecutive_skipped) == ("error", 2, 0)
    assert "serial pass collected a different node set" in status.error and status.gate_ran is True


# ---------------------------------------------------------------------------
# Re-vouch
# ---------------------------------------------------------------------------


def test_an_unmoved_main_revouches_the_last_green_receipt(gate: ModuleType, tmp_path: Path) -> None:
    _seed(tmp_path / "state", _row("green", "20261130-010000"))
    runner, hook = FakeRunner(gate, tmp_path), RecordingHook()

    status = ng.run_night(_options(tmp_path), runner, hook)

    assert (status.verdict, status.gate_ran, status.vouched_from) == ("green", False, "20261130-010000")
    assert (status.receipt, status.receipt_sha256) == ("2026-11-30/nightly-20261130-010000.receipt.json", RECEIPT_SHA)
    assert runner.calls == [("git", "rev-parse", "HEAD")]
    assert hook.calls == [
        ("revouch", {"commit": COMMIT, "receipt_sha256": RECEIPT_SHA, "vouched_from": "20261130-010000"})
    ]
    assert ns.validate_status(status.payload()) == []


def test_a_revouch_names_the_run_that_ran_the_gate(gate: ModuleType, tmp_path: Path) -> None:
    first = _row("green", "20261130-010000")
    again = _row(
        "green", "20261130-120000", gate_ran=False, vouched_from="20261130-010000", label=None,
        wrapper_exit_code=None, pytest_exit_code=None, gate_seconds=None, receipt=first.receipt,
    )
    _seed(tmp_path / "state", first, again)

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path), RecordingHook())

    assert (status.gate_ran, status.vouched_from) == (False, "20261130-010000")


@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_the_gate_runs_when_the_archived_receipt_is_gone(gate: ModuleType, tmp_path: Path, damage: str) -> None:
    row = _row("green", "20261130-010000")
    _seed(tmp_path / "state", row)
    receipt = tmp_path / "state" / row.receipt
    if damage == "missing":
        receipt.unlink()
    else:
        receipt.write_bytes(b"{}\n")

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["green"]), RecordingHook())

    assert (status.gate_ran, status.vouched_from) == (True, None)


@pytest.mark.parametrize(
    ("rows", "trigger"),
    [
        ([("green", COMMIT), ("red", COMMIT)], "scheduled"),
        ([("green", COMMIT), ("red", COMMIT)], "now"),
        ([("green", OTHER)], "scheduled"),
    ],
    ids=["red-after-green", "now-after-red", "moved"],
)
def test_a_red_night_or_a_moved_main_runs_the_gate(
    gate: ModuleType, tmp_path: Path, rows: list[tuple[str, str]], trigger: str
) -> None:
    _seed(tmp_path / "state", *(_row(verdict, f"2026113{index}-010000", commit=commit) for index, (verdict, commit) in enumerate(rows)))
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    status = ng.run_night(_options(tmp_path, trigger=trigger, deadline=None if trigger == "now" else "05:00"), runner, RecordingHook())

    assert (status.verdict, status.gate_ran, status.vouched_from) == ("green", True, None)
    assert any(call[0] == "wrapper" for call in runner.calls)


# ---------------------------------------------------------------------------
# What turns a run into an error, and what does not change a verdict
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hook", "detail"),
    [
        (RecordingHook(error=RuntimeError("boom")), "RuntimeError: boom"),
        (RecordingHook(outcome="captured"), "the map hook returned no valid outcome"),
    ],
    ids=["raises", "invalid"],
)
def test_a_map_hook_fault_is_a_map_error_not_a_verdict(
    gate: ModuleType, tmp_path: Path, hook: RecordingHook, detail: str
) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["green"]), hook)

    assert status.verdict == "green" and (status.map.status, status.map.detail) == ("error", detail)


@pytest.mark.parametrize(
    ("kind", "error"),
    [
        ("not-requested", "the gate ran without --serial-process-timing"),
        ("no-serial-block", "the green gate's manifest has no serial_pass block"),
    ],
)
def test_a_green_run_without_the_serial_pass_is_an_error(
    gate: ModuleType, tmp_path: Path, kind: str, error: str
) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), RecordingHook())

    assert (status.verdict, status.error, status.receipt) == ("error", error, None)


def test_a_wrapper_exit_that_disagrees_with_its_manifest_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"], wrapper_exit=1)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.error) == ("error", "the wrapper exited 1 but its manifest records 0")


@pytest.mark.parametrize("kind", ["other-tree", "red-other-tree"])
def test_a_run_of_another_tree_is_an_error(gate: ModuleType, tmp_path: Path, kind: str) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), hook)

    assert (status.verdict, status.commit, status.receipt) == ("error", COMMIT, None)
    assert status.error == f"the gate tested tree {OTHER_TREE}, not commit {COMMIT}'s tree {TREE}"
    assert hook.calls == []


@pytest.mark.parametrize("kind", ["no-junit", "no-collection"])
def test_a_green_run_missing_an_archive_input_is_an_error(
    gate: ModuleType, tmp_path: Path, kind: str
) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), hook)

    assert (status.verdict, status.receipt, status.receipt_sha256) == ("error", None, None)
    assert status.error == (
        "the green run could not be archived: "
        "the manifest's JUnit report or collection artefact is not a file under logs/gates"
    )
    assert hook.calls == []


def test_a_busy_manifest_whose_exit_disagrees_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["lock-held", "green"], wrapper_exit=0)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.error) == ("error", "the wrapper exited 0 but its manifest records 4")
    assert [call[0] for call in runner.calls].count("wrapper") == 1


@pytest.mark.parametrize("fault", ["not-a-commit", "git-fails"])
def test_a_fault_in_the_night_is_an_error_night(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    runner = FakeRunner(gate, tmp_path, commit="HEAD")
    if fault == "git-fails":

        def refuse(cwd: Path, args: Sequence[str]) -> str:
            raise RuntimeError("git rev-parse HEAD exited 128: fatal")

        monkeypatch.setattr(runner, "git", refuse)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    expected = {
        "not-a-commit": "the nightly worktree's HEAD is not a commit: 'HEAD'",
        "git-fails": "RuntimeError: git rev-parse HEAD exited 128: fatal",
    }[fault]
    assert (status.verdict, status.error, status.commit, status.gate_ran) == ("error", expected, None, False)


def test_a_run_that_leaves_no_manifest_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["no-manifest"]), RecordingHook())

    assert (status.verdict, status.gate_ran, status.wrapper_exit_code) == ("error", True, 5)
    assert status.error == f"the gate run left 0 manifests named for {LABEL}"


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "clock", "deadline"),
    [
        (START, "05:00", START.replace(hour=5)),
        (START.replace(hour=3, minute=30), "05:00", START.replace(hour=5)),
        (START.replace(hour=6), "05:00", START.replace(hour=10)),
        (START, None, START.replace(hour=5)),
    ],
    ids=["night", "late-night", "missed-start", "now"],
)
def test_the_deadline_is_the_next_clock_time_within_four_hours(
    start: datetime, clock: str | None, deadline: datetime
) -> None:
    assert ng.deadline_for(start, clock) == deadline


@pytest.mark.parametrize(
    ("start", "deadline"),
    [
        (datetime(2027, 3, 14, 0, 30, tzinfo=MOUNTAIN), datetime(2027, 3, 14, 11, 0, tzinfo=timezone.utc)),
        (datetime(2026, 11, 1, 1, 0, tzinfo=MOUNTAIN), datetime(2026, 11, 1, 11, 0, tzinfo=timezone.utc)),
        (
            datetime(2027, 3, 14, 1, 0, tzinfo=timezone(timedelta(hours=-7))),
            datetime(2027, 3, 14, 12, 0, tzinfo=timezone.utc),
        ),
    ],
    ids=["spring-zone", "fall-zone", "spring-fixed-offset"],
)
def test_the_four_hour_cap_is_real_time_across_a_clock_change(start: datetime, deadline: datetime) -> None:
    """spring-zone: 05:00 by the new clock, 3.5 h; fall-zone: the cap, 04:00 by the new clock;
    spring-fixed-offset (SystemRunner's clock): 06:00 by the new clock, the documented case."""
    found = ng.deadline_for(start, "05:00")
    assert found == deadline and found - start <= ng.MAX_WAIT


def test_elapsed_time_is_real_time_across_a_clock_change() -> None:
    start = datetime(2026, 11, 1, 1, 0, tzinfo=MOUNTAIN)
    assert ng._seconds(start, datetime(2026, 11, 1, 5, 0, tzinfo=MOUNTAIN)) == 18000.0


def test_a_bad_clock_is_refused_before_anything_runs(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path)
    with pytest.raises(SystemExit) as refused:
        ng.main(_main_args(tmp_path, "--deadline", "25:00"), runner=runner, environ={})
    assert refused.value.code == 2 and runner.calls == []


@pytest.mark.parametrize("count", ["0", "-1", "eight"])
def test_a_bad_worker_count_is_refused_before_anything_runs(
    gate: ModuleType, tmp_path: Path, count: str
) -> None:
    runner = FakeRunner(gate, tmp_path)
    with pytest.raises(SystemExit) as refused:
        ng.main(_main_args(tmp_path, "--workers", count), runner=runner, environ={})
    assert refused.value.code == 2 and runner.calls == []
    assert not (tmp_path / "state").exists(), "refused before the state root is made"


def test_relative_paths_are_resolved_where_the_parser_reads_them(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])
    arguments = ["--stage", "run", "--state-root", "state", "--worktree", "worktree", "--python", "python.exe"]

    code = ng.main(arguments, runner=runner, hook=RecordingHook(), environ={})

    spawned = [call for call in runner.calls if call[0] == "wrapper"]
    assert code == ng.EXIT_RECORDED and len(spawned) == 1
    assert spawned[0][1:3] == (
        str(tmp_path / "python.exe"),
        str(tmp_path / "worktree" / "scripts" / "run_test_gate.py"),
    )
    assert (tmp_path / "state" / ns.STATUS_NAME).is_file()


# ---------------------------------------------------------------------------
# The command line: the lock, the record, the exit codes
# ---------------------------------------------------------------------------


def test_main_records_the_night_in_the_ledger_then_the_status(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    code = ng.main(_main_args(tmp_path), runner=runner, hook=RecordingHook(), environ={})

    state = tmp_path / "state"
    status, problems = ns.read_status(state / ns.STATUS_NAME)
    rows, bad = ns.read_ledger(state / ns.LEDGER_NAME)
    assert code == ng.EXIT_RECORDED and problems == [] and bad == 0 and rows == [status]
    assert f"night {RUN_ID}: green" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_a_second_nightly_is_refused_by_the_nightly_lock(gate: ModuleType, tmp_path: Path) -> None:
    state = tmp_path / "state"
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    with gate.GateLock(state / ng.NIGHTLY_LOCK_NAME):
        code = ng.main(_main_args(tmp_path), runner=runner, hook=RecordingHook(), environ={})

    assert code == ng.EXIT_ALREADY_RUNNING and runner.calls == []
    assert not (state / ns.STATUS_NAME).exists()


def test_a_record_that_cannot_be_written_exits_6_and_keeps_the_ledger_row(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path, status: Any, **kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(ns, "write_status", refuse)

    code = ng.main(_main_args(tmp_path), runner=FakeRunner(gate, tmp_path, outcomes=["green"]), hook=RecordingHook(), environ={})

    state = tmp_path / "state"
    assert code == ng.EXIT_RECORD_FAILED and not (state / ns.STATUS_NAME).exists()
    assert len(ns.read_ledger(state / ns.LEDGER_NAME)[0]) == 1, "the ledger is written first"
    assert "the night could not be recorded" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_bf1038_a_red_night_whose_status_write_fails_still_blocks_merges(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # BF-1038 (#2040): the probe's four steps through the real writers and the real retry loop.
    state = tmp_path / "state"
    green = _row("green", "20261201-010000", started_at="2026-12-01T01:00:00+01:00",
                 finished_at="2026-12-01T01:40:00+01:00")
    red = _row("red", "20261202-010000", started_at="2026-12-02T01:00:00+01:00",
               finished_at="2026-12-02T01:40:00+01:00")
    check = ["--check-merge", "--state-root", str(state)]
    ng.record_night(state, green)
    assert ns.read_status(state / ns.STATUS_NAME)[0]["run_id"] == green.run_id, "premise 1"
    assert ns.main(check, environ={}) == ns.EXIT_OK, "premise 1: a green night does not block"
    capsys.readouterr()

    attempts: list[Path] = []
    real_write = ns.write_status

    def denied(source: Path, target: Path) -> None:
        attempts.append(target)
        raise PermissionError(13, "the replace is denied")

    def write_denied(path: Path, status: Any) -> None:
        real_write(path, status, replace=denied, sleep=lambda _seconds: None)

    monkeypatch.setattr(ns, "write_status", write_denied)
    code = ng._record_under_lock(state, lambda: red)
    assert len(attempts) == ns._REPLACE_ATTEMPTS, "premise 2: write_status's retry loop ran"
    assert code == ng.EXIT_RECORD_FAILED, "premise 2: the run stage reports exit 6"
    rows, bad = ns.read_ledger(state / ns.LEDGER_NAME)
    assert bad == 0 and [(row["run_id"], row["verdict"]) for row in rows] == [
        (green.run_id, "green"), (red.run_id, "red")
    ], "premise 2: the ledger holds the red night"
    assert ns.read_status(state / ns.STATUS_NAME)[0]["run_id"] == green.run_id, "premise 2"

    code = ns.main(check, environ={})  # step 3: main's code exits 0 here
    out = capsys.readouterr().out
    assert code == ns.EXIT_RED
    assert f"check-merge: BLOCKED (the ledger's newest night {red.run_id} is red" in out
    assert f"LEDGER AHEAD: the ledger's newest night {red.run_id} (red) started after" in out

    monkeypatch.undo()
    control = tmp_path / "control"  # step 4: both writes succeed
    ng.record_night(control, green)
    ng.record_night(control, red)
    assert ns.main(["--check-merge", "--state-root", str(control)], environ={}) == ns.EXIT_RED
    out = capsys.readouterr().out
    assert "check-merge: BLOCKED (the last nightly is red)" in out and "LEDGER AHEAD" not in out


def test_without_a_state_root_the_nightly_does_not_start() -> None:
    assert ng.main([], environ={}) == ng.EXIT_USAGE


@pytest.mark.parametrize("word", ["config", "credential", "push", "remote"])
def test_the_system_runner_refuses_unsafe_git_before_spawning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, word: str
) -> None:
    def spawned(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("git was spawned")

    monkeypatch.setattr(ng.subprocess, "run", spawned)
    with pytest.raises(ValueError, match=word):
        ng.SystemRunner().git(tmp_path, [word, "origin"])
    assert ng.FORBIDDEN_GIT_WORDS == {"push", "remote", "credential", "config"}


def test_a_held_gate_lock_is_logged_and_reads_as_not_free(
    gate: ModuleType, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=ng.LOG.name)
    lock = tmp_path / ng.GATE_LOCK_NAME

    with gate.GateLock(lock):
        held = ng.SystemRunner().gate_lock_free(lock)

    messages = [record.getMessage() for record in caplog.records if record.name == ng.LOG.name]
    assert held is False and len(messages) == 1 and messages[0].startswith("the gate lock is held: ")
    assert ng.SystemRunner().gate_lock_free(lock) is True


def test_the_wrapper_runs_under_the_console_interpreter(tmp_path: Path) -> None:
    scripts = tmp_path / "Scripts"
    assert ng.default_python(str(scripts / "pythonw.exe")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "PythonW.EXE")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "python.exe")) == scripts / "python.exe"


def test_the_run_stage_hands_its_python_to_the_map_hook(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """BF-1045: without a hook, the run stage builds the map hook with the wrapper's interpreter."""
    given: list[Any] = []

    def hook_for(python: Any) -> RecordingHook:
        given.append(python)
        return RecordingHook()

    monkeypatch.setattr(ng, "default_map_hook", hook_for)

    code = ng.main(_main_args(tmp_path), runner=FakeRunner(gate, tmp_path, outcomes=["green"]), environ={})

    assert code == ng.EXIT_RECORDED and given == [tmp_path / "python.exe"]


# ---------------------------------------------------------------------------
# What the script may read, import and print
# ---------------------------------------------------------------------------


def test_the_nightly_reads_only_pinned_manifest_fields() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    read = {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "manifest"
        and node.args
        and isinstance(node.args[0], ast.Constant)
    }
    assert "serial_pass" in read and read <= ns.MANIFEST_FIELDS, sorted(read - ns.MANIFEST_FIELDS)


NIGHTLY_IMPORTS = frozenset(
    {
        "__future__", "argparse", "collections", "contextlib", "dataclasses", "datetime", "hashlib",
        "importlib", "json", "logging", "os", "pathlib", "re", "shutil", "subprocess", "sys", "time",
        "types", "typing",
    }
)


def test_the_nightly_imports_no_network_module_and_never_prints() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= NIGHTLY_IMPORTS, sorted(imported - NIGHTLY_IMPORTS)
    printed = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
    ]
    assert printed == [], "pythonw.exe may have no console: the nightly logs, it never prints"
