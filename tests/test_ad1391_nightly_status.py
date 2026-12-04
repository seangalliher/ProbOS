"""AD-1391 S4a (#1968): the nightly record and its merge check (scripts/nightly_status.py).

Every test writes only under tmp_path and passes the state root or the environment
explicitly: none reads the real LOCALAPPDATA, the vessel's data or the network.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_status.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ns = _load("nightly_status", SCRIPT)

COMMIT = "a" * 40
TREE = "b" * 40
RECEIPT_SHA = "c" * 64
NODE_A = "tests/test_a.py::test_one"
NODE_B = "tests/test_b.py::test_two"
FINISHED = "2026-12-01T04:30:00+00:00"
NOW = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """``run_test_gate.py``, loaded under its own name so no other test module's copy moves."""
    name = "ad1391_s4a_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


def _status(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "run_id": "20261201-010000",
        "trigger": "scheduled",
        "verdict": "green",
        "started_at": "2026-12-01T00:00:00+00:00",
        "finished_at": FINISHED,
        "duration_seconds": 1800.0,
        "lock_wait_seconds": 0.0,
        "commit": COMMIT,
        "tree": TREE,
        "gate_ran": True,
        "vouched_from": None,
        "label": "nightly-20261201-010000",
        "wrapper_exit_code": 0,
        "pytest_exit_code": 0,
        "gate_seconds": 1500.0,
        "failed_nodeids": [],
        "flake_listed": [],
        "receipt": "2026-12-01/nightly-20261201-010000.receipt.json",
        "receipt_sha256": RECEIPT_SHA,
        "manifest": "2026-12-01/manifest.json",
        "map": ns.NOT_BUILT,
        "consecutive_skipped": 0,
        "consecutive_error": 0,
        "error": "",
    }
    values.update(changes)
    return ns.NightlyStatus(**values)


def _red(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "red",
        "wrapper_exit_code": 1,
        "pytest_exit_code": 1,
        "failed_nodeids": [NODE_A],
        "flake_listed": [],
        "receipt": None,
        "receipt_sha256": None,
    }
    values.update(changes)
    return _status(**values)


def _skipped(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "skipped",
        "gate_ran": False,
        "lock_wait_seconds": 14400.0,
        "label": None,
        "wrapper_exit_code": None,
        "pytest_exit_code": None,
        "gate_seconds": None,
        "failed_nodeids": None,
        "flake_listed": None,
        "receipt": None,
        "receipt_sha256": None,
        "manifest": None,
        "consecutive_skipped": 1,
    }
    values.update(changes)
    return _status(**values)


def _error(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "error",
        "wrapper_exit_code": 5,
        "receipt": None,
        "receipt_sha256": None,
        "consecutive_error": 1,
        "error": "the gate exited 5: pytest collection omitted required release test files",
    }
    values.update(changes)
    return _status(**values)


def _manifest(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "wrapper_exit_code": 0,
        "pytest_exit_code": 0,
        "interrupted": False,
        "tree_changed": False,
        "error": "",
        "failed_nodeids": [],
    }
    values.update(changes)
    return values


CLASSIFY_CASES = [
    pytest.param(_manifest(), True, "green", "", id="green"),
    pytest.param(_manifest(), False, "error", "without its receipt", id="green-exit-without-receipt"),
    pytest.param(
        _manifest(failed_nodeids=[NODE_A]), True, "error", "records failed nodes",
        id="green-exit-with-failures",
    ),
    pytest.param(
        _manifest(failed_nodeids=None), True, "error", "without its failure record",
        id="green-exit-without-failure-record",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=1, pytest_exit_code=1, failed_nodeids=[NODE_A]),
        False, "red", "pytest exited 1; failed nodes: 1", id="failures",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=1, pytest_exit_code=1, failed_nodeids=None),
        False, "red", "failed nodes: unknown", id="failures-without-record",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=2, pytest_exit_code=2, failed_nodeids=None),
        False, "red", "pytest exited 2", id="collection-error",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=3, pytest_exit_code=3, failed_nodeids=[NODE_A]),
        False, "red", "pytest exited 3; failed nodes: 1", id="internal-error-after-failures",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=5,
            error="pytest collection omitted required release test files: tests/test_a.py",
        ),
        True, "error", "the gate exited 5", id="collection-validation",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=130, pytest_exit_code=1, interrupted=True,
            failed_nodeids=[NODE_A], error="Interrupted",
        ),
        False, "error", "interrupted", id="interrupted",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=3, pytest_exit_code=1, tree_changed=True, failed_nodeids=[NODE_A]
        ),
        False, "error", "tree changed", id="tree-changed",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None,
            error="Another run_test_gate.py invocation owns D:/x/probos-test-gate.lock (pid=7)",
        ),
        False, "busy", "gate lock", id="lock-held",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=2, pytest_exit_code=None, failed_nodeids=None,
            error=(
                "Another pytest process is already running; wait for it to finish: "
                "7 python -m pytest | 8 python -m pytest"
            ),
        ),
        False, "busy", "another pytest", id="pytest-running",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=2, pytest_exit_code=None, failed_nodeids=None,
            error=(
                "Untracked or ignored root Python/pytest inputs can alter collection: x.py | "
                "Another pytest process is already running; wait for it to finish: 7 pytest"
            ),
        ),
        False, "error", "the gate exited 2", id="dirty-and-pytest-running",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None,
            error="Unable to enumerate running pytest processes (exit 1)",
        ),
        False, "error", "the gate exited 4", id="other-refusal",
    ),
]


@pytest.mark.parametrize(("manifest", "receipt", "verdict", "reason"), CLASSIFY_CASES)
def test_classify_reads_each_manifest_outcome(
    manifest: dict[str, Any], receipt: bool, verdict: str, reason: str
) -> None:
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    assert result.verdict == verdict
    assert reason in result.reason


RECORDABLE = [case for case in CLASSIFY_CASES if case.values[2] != "busy"]


@pytest.mark.parametrize(("manifest", "receipt", "verdict", "reason"), RECORDABLE)
def test_every_classified_manifest_can_be_recorded(
    tmp_path: Path, manifest: dict[str, Any], receipt: bool, verdict: str, reason: str
) -> None:
    # AD-1391 S4b-R1 (#1968): every verdict classify_manifest gives is one the record accepts,
    # so the nightly can always write the night it classified.
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    failed = manifest["failed_nodeids"]
    green = result.verdict == "green"
    status = _status(
        verdict=result.verdict,
        wrapper_exit_code=manifest["wrapper_exit_code"],
        pytest_exit_code=manifest["pytest_exit_code"],
        failed_nodeids=failed if isinstance(failed, list) else None,
        receipt=_status().receipt if green else None,
        receipt_sha256=RECEIPT_SHA if green else None,
        consecutive_error=1 if result.verdict == "error" else 0,
        error="" if green else result.reason,
    )
    ns.write_status(tmp_path / ns.STATUS_NAME, status)
    assert ns.read_status(tmp_path / ns.STATUS_NAME) == (status.payload(), [])


def test_the_fields_the_nightly_reads_are_gate_manifest_fields(gate: ModuleType) -> None:
    names = {field.name for field in dataclasses.fields(gate.GateResult)}
    assert ns.MANIFEST_FIELDS <= names, sorted(ns.MANIFEST_FIELDS - names)
    read_by_classify = {
        "wrapper_exit_code", "pytest_exit_code", "interrupted", "tree_changed", "error",
        "failed_nodeids",
    }
    assert read_by_classify <= ns.MANIFEST_FIELDS


def test_the_lock_refusal_text_is_gate_locks(gate: ModuleType, tmp_path: Path) -> None:
    lock = tmp_path / "probos-test-gate.lock"
    with gate.GateLock(lock):
        with pytest.raises(RuntimeError) as refused:
            with gate.GateLock(lock):
                pass
    # The wrapper records this text as the manifest's ``error`` (run_test_gate.py:2160-2162).
    text = gate._exception_text(refused.value)
    assert text.startswith(ns.LOCK_HELD_PREFIX)
    manifest = _manifest(wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None, error=text)
    assert ns.classify_manifest(manifest, receipt_written=False).verdict == "busy"


def test_the_running_pytest_text_is_the_wrappers() -> None:
    # A consumer pin: the wrapper's admission message, which the nightly reads as busy.
    source = GATE_SCRIPT.read_text(encoding="utf-8")
    assert f'"{ns.PYTEST_RUNNING_PREFIX}: "' in source


def test_write_status_replaces_the_whole_record(tmp_path: Path) -> None:
    path = tmp_path / ns.STATUS_NAME
    ns.write_status(path, _status())
    ns.write_status(path, _red(run_id="20261202-010000"))
    payload, problems = ns.read_status(path)
    assert problems == []
    assert payload == json.loads(json.dumps(_red(run_id="20261202-010000").payload()))
    raw = path.read_bytes()
    assert raw.endswith(b"\n") and raw.isascii()
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


@pytest.mark.parametrize(
    ("error", "calls", "pauses"), [(OSError, 1, 0), (PermissionError, 5, 4)]
)
def test_a_failed_replace_keeps_the_old_record(
    tmp_path: Path, error: type[OSError], calls: int, pauses: int
) -> None:
    path = tmp_path / ns.STATUS_NAME
    ns.write_status(path, _status())
    before = path.read_bytes()
    seen: list[Path] = []
    slept: list[float] = []

    def refuse(source: Path, target: Path) -> None:
        seen.append(Path(source))
        raise error("refused")

    with pytest.raises(error):
        ns.write_status(path, _red(), replace=refuse, sleep=slept.append)
    assert len(seen) == calls
    assert len(slept) == pauses
    assert path.read_bytes() == before
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


def test_a_held_status_file_is_retried_without_real_sleep(tmp_path: Path) -> None:
    path = tmp_path / ns.STATUS_NAME
    calls: list[tuple[Path, Path]] = []
    slept: list[float] = []

    def held_twice(source: Path, target: Path) -> None:
        calls.append((Path(source), Path(target)))
        if len(calls) < 3:
            raise PermissionError("a reader holds the file")
        os.replace(source, target)

    ns.write_status(path, _status(), replace=held_twice, sleep=slept.append)
    assert len(calls) == 3
    assert slept == [0.1, 0.1]
    # Same directory as the record, so the replace is a rename, never a copy.
    assert all(source.parent == tmp_path for source, _ in calls)
    assert json.loads(path.read_text(encoding="utf-8"))["verdict"] == "green"
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


def test_an_invalid_status_is_never_written(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="invalid nightly status"):
        ns.write_status(tmp_path / ns.STATUS_NAME, _status(verdict="busy"))
    with pytest.raises(ValueError, match="invalid nightly status"):
        ns.append_ledger(tmp_path / ns.LEDGER_NAME, _status(verdict="busy"))
    assert list(tmp_path.iterdir()) == []


def test_the_ledger_appends_one_line_per_run_and_closes_a_torn_tail(tmp_path: Path) -> None:
    ledger = tmp_path / ns.LEDGER_NAME
    assert ns.read_ledger(ledger) == ([], 0)
    ns.append_ledger(ledger, _status(run_id="20261201-010000"))
    ns.append_ledger(ledger, _red(run_id="20261202-010000"))
    with ledger.open("ab") as handle:
        handle.write(b'{"verdict": "gre')  # a crash mid-append
    ns.append_ledger(ledger, _skipped(run_id="20261203-010000"))
    rows, bad = ns.read_ledger(ledger)
    assert [row["run_id"] for row in rows] == [
        "20261201-010000", "20261202-010000", "20261203-010000",
    ]
    assert bad == 1
    raw = ledger.read_bytes()
    assert raw.endswith(b"\n") and raw.count(b"\n") == 4


def test_last_green_is_the_newest_green_row() -> None:
    rows = [
        _status(run_id="20261201-010000").payload(),
        _red(run_id="20261202-010000").payload(),
        _status(run_id="20261203-010000").payload(),
        _skipped(run_id="20261204-010000").payload(),
    ]
    found = ns.last_green(rows)
    assert found is not None and found["run_id"] == "20261203-010000"
    assert ns.last_green([]) is None
    assert ns.last_green([_red().payload()]) is None


@pytest.mark.parametrize(
    ("previous", "verdict", "expected"),
    [
        (None, "skipped", 1),
        ({"verdict": "skipped", "consecutive_skipped": 1}, "skipped", 2),
        ({"verdict": "skipped", "consecutive_skipped": 2}, "green", 0),
        ({"verdict": "error", "consecutive_skipped": 0}, "skipped", 1),
    ],
)
def test_consecutive_skipped_counts_only_skipped_nights(
    previous: dict[str, Any] | None, verdict: str, expected: int
) -> None:
    assert ns.next_consecutive_skipped(previous, verdict) == expected


@pytest.mark.parametrize(
    ("previous", "verdict", "expected"),
    [
        (None, "error", 1),
        ({"verdict": "error", "consecutive_error": 1}, "error", 2),
        ({"verdict": "error", "consecutive_error": 2}, "skipped", 0),
        ({"verdict": "skipped", "consecutive_skipped": 1, "consecutive_error": 0}, "error", 1),
    ],
)
def test_consecutive_error_counts_only_error_nights(
    previous: dict[str, Any] | None, verdict: str, expected: int
) -> None:
    assert ns.next_consecutive_error(previous, verdict) == expected


#: A VALIDATE_CASES value that deletes the field instead of setting it (S4b-R2).
MISSING = object()
FACTORIES = {"green": _status, "red": _red, "skipped": _skipped, "error": _error}
VALIDATE_CASES = [
    pytest.param("green", "schema_version", 2, "schema_version is not 1", id="schema"),
    pytest.param("green", "verdict", "busy", "verdict 'busy' is not one of", id="verdict"),
    pytest.param("green", "trigger", "cron", "trigger 'cron' is not one of", id="trigger"),
    pytest.param("green", "run_id", "2026-12-01", "run_id is not YYYYMMDD-HHMMSS", id="run-id"),
    pytest.param("skipped", "commit", "abc", "commit is not an object id", id="commit"),
    pytest.param(
        "red", "failed_nodeids", NODE_A, "failed_nodeids is not a list of node ids",
        id="failed-type",
    ),
    pytest.param(
        "green", "finished_at", "2026-12-01T04:30:00",
        "finished_at is not an ISO 8601 time with a zone", id="naive-time",
    ),
    pytest.param(
        "skipped", "consecutive_skipped", 0, "consecutive_skipped does not match the verdict",
        id="skipped-zero",
    ),
    pytest.param(
        "green", "consecutive_skipped", 1, "consecutive_skipped does not match the verdict",
        id="green-counted",
    ),
    pytest.param(
        "error", "consecutive_error", 0, "consecutive_error does not match the verdict",
        id="error-zero",
    ),
    pytest.param(
        "green", "consecutive_error", 1, "consecutive_error does not match the verdict",
        id="green-error-counted",
    ),
    pytest.param(
        "error", "consecutive_error", -1, "consecutive_error is not a count", id="error-count"
    ),
    pytest.param(
        "green", "map", {"status": "maybe", "detail": "", "path": None, "vouched_at": None},
        "map status 'maybe' is not one of", id="map-status",
    ),
    pytest.param(
        "red", "map", {"status": "captured", "detail": "", "path": "m.json", "vouched_at": FINISHED},
        "a map is vouched on a night that is not green", id="map-on-red",
    ),
    pytest.param(
        "green", "failed_nodeids", [NODE_A], "a green night records failed nodes",
        id="green-failures",
    ),
    pytest.param(
        "green", "receipt_sha256", None, "a green night has no receipt sha256", id="green-receipt"
    ),
    pytest.param("red", "commit", None, "a red night names no commit", id="red-commit"),
    pytest.param("green", "error", None, "error is not a string", id="error-type"),
    pytest.param("green", "gate_ran", "yes", "gate_ran is not a boolean", id="gate-ran"),
    # AD-1391 S4b-R2 (#1968): every field is present and holds its type.
    pytest.param("green", "receipt", MISSING, "the record lacks receipt", id="missing-key"),
    pytest.param("green", "schema_version", True, "schema_version is not 1", id="schema-bool"),
    pytest.param(
        "green", "started_at", "not a time", "started_at is not an ISO 8601 time with a zone",
        id="started-at",
    ),
    pytest.param("green", "tree", 17, "tree is not an object id", id="tree"),
    pytest.param(
        "green", "duration_seconds", True, "duration_seconds is not a number of seconds",
        id="duration-bool",
    ),
    pytest.param(
        "skipped", "lock_wait_seconds", -1.0, "lock_wait_seconds is not a number of seconds",
        id="lock-wait-negative",
    ),
    pytest.param(
        "green", "gate_seconds", "1500", "gate_seconds is not a number of seconds",
        id="gate-seconds",
    ),
    pytest.param(
        "green", "wrapper_exit_code", True, "wrapper_exit_code is not an exit code",
        id="wrapper-exit-bool",
    ),
    pytest.param(
        "red", "pytest_exit_code", "1", "pytest_exit_code is not an exit code",
        id="pytest-exit-text",
    ),
    pytest.param(
        "green", "vouched_from", "yesterday", "vouched_from is not a run id", id="vouched-from"
    ),
    pytest.param("green", "label", 7, "label is not a string", id="label"),
    pytest.param("green", "receipt", 7, "receipt is not a string", id="receipt"),
    pytest.param("error", "manifest", ["m.json"], "manifest is not a string", id="manifest"),
    pytest.param("red", "receipt_sha256", "abc", "receipt_sha256 is not a sha256", id="receipt-sha"),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": ""},
        "map is not an object of status, detail, path, vouched_at", id="map-keys",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": None, "path": None, "vouched_at": None},
        "map detail is not a string", id="map-detail",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": "", "path": 7, "vouched_at": None},
        "map path is not a string", id="map-path",
    ),
    pytest.param(
        "green", "map", {"status": "not-built", "detail": "", "path": None, "vouched_at": 7},
        "map vouched_at is not a string", id="map-vouched-at",
    ),
    pytest.param(
        "skipped", "consecutive_skipped", True, "consecutive_skipped is not a count",
        id="streak-bool",
    ),
]


@pytest.mark.parametrize(("base", "field", "value", "fragment"), VALIDATE_CASES)
def test_validate_status_refuses_one_rule_at_a_time(
    base: str, field: str, value: Any, fragment: str
) -> None:
    payload = FACTORIES[base]().payload()
    assert ns.validate_status(payload) == []
    if value is MISSING:
        del payload[field]
    else:
        payload[field] = value
    problems = ns.validate_status(payload)
    assert len(problems) == 1 and fragment in problems[0], problems


WRITERS = {"green": _status, "skipped": _skipped, "error": _error, "red": _red}
CHECK_CASES = [
    pytest.param("green", True, 0, "check-merge: not blocked", id="green"),
    pytest.param("skipped", True, 0, "check-merge: not blocked", id="skipped"),
    pytest.param("error", True, 0, "check-merge: not blocked", id="error"),
    pytest.param("red", True, 3, "check-merge: BLOCKED", id="red"),
    pytest.param("red", False, 0, "nightly: red", id="red-without-check"),
    pytest.param("missing", True, 0, "no status at", id="missing"),
    pytest.param("not-json", True, 2, "NIGHTLY STATUS UNREADABLE", id="not-json"),
    pytest.param("invalid", True, 2, "NIGHTLY STATUS UNREADABLE", id="invalid"),
]


@pytest.mark.parametrize(("kind", "check", "code", "text"), CHECK_CASES)
def test_check_merge_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, check: bool, code: int, text: str
) -> None:
    path = tmp_path / ns.STATUS_NAME
    if kind in WRITERS:
        ns.write_status(path, WRITERS[kind]())
    elif kind == "not-json":
        path.write_text("{", encoding="utf-8")
    elif kind == "invalid":
        path.write_text(json.dumps({**_status().payload(), "verdict": "busy"}), encoding="utf-8")
    arguments = ["--state-root", str(tmp_path)] + (["--check-merge"] if check else [])
    assert ns.main(arguments, environ={}, now=NOW) == code
    out = capsys.readouterr().out
    assert text in out
    if not check:
        assert "check-merge" not in out


def test_two_skipped_nights_are_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["--check-merge", "--state-root", str(tmp_path)]
    ns.write_status(tmp_path / ns.STATUS_NAME, _skipped(consecutive_skipped=1))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    assert "REPORT:" not in capsys.readouterr().out
    ns.write_status(tmp_path / ns.STATUS_NAME, _skipped(consecutive_skipped=2))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    out = capsys.readouterr().out
    assert "REPORT: 2 skipped nights in a row" in out
    assert "check-merge: not blocked" in out


def test_two_error_nights_are_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["--check-merge", "--state-root", str(tmp_path)]
    ns.write_status(tmp_path / ns.STATUS_NAME, _error(consecutive_error=1))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    assert "REPORT:" not in capsys.readouterr().out
    ns.write_status(tmp_path / ns.STATUS_NAME, _error(consecutive_error=2))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    out = capsys.readouterr().out
    assert "REPORT: 2 error nights in a row" in out
    assert "check-merge: not blocked" in out


@pytest.mark.parametrize(("hours", "stale"), [(29, False), (31, True)])
def test_a_stale_status_is_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], hours: int, stale: bool
) -> None:
    ns.write_status(tmp_path / ns.STATUS_NAME, _status())
    now = datetime.fromisoformat(FINISHED) + timedelta(hours=hours)
    assert ns.main(["--check-merge", "--state-root", str(tmp_path)], environ={}, now=now) == 0
    out = capsys.readouterr().out
    assert ("STALE:" in out) is stale
    if stale:
        assert "finished 31 h ago" in out


def test_a_red_night_names_its_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ns.write_status(
        tmp_path / ns.STATUS_NAME, _red(failed_nodeids=[NODE_A, NODE_B], flake_listed=[NODE_B])
    )
    assert ns.main(["--check-merge", "--state-root", str(tmp_path)], environ={}, now=NOW) == 3
    out = capsys.readouterr().out
    assert "failed: 2, flake-listed: 1" in out
    assert f"FAILED {NODE_A}\n" in out
    assert f"FAILED {NODE_B} (flake-listed)" in out
    assert "only a revert of the culprit, or a fix gated full, may merge" in out


def test_the_state_root_defaults_under_localappdata(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "ProbOS-gate" / "nightly"
    assert ns.default_state_root({"LOCALAPPDATA": str(tmp_path)}) == root
    assert ns.default_state_root({}) is None
    assert ns.main(["--check-merge"], environ={}, now=NOW) == 2
    assert "LOCALAPPDATA is not set" in capsys.readouterr().out
    ns.write_status(root / ns.STATUS_NAME, _red())
    assert ns.main(["--check-merge"], environ={"LOCALAPPDATA": str(tmp_path)}, now=NOW) == 3


def test_bf1038_f5_a_writer_without_an_encoding_prints_as_utf_8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #1968 F5 (comment 7400697571), repaired in BF-1038: an in-process caller's writer may have no
    # ``encoding`` attribute; _say takes it as UTF-8 instead of raising AttributeError.
    class WriteOnly:
        def __init__(self) -> None:
            self.text = ""

        def write(self, text: str) -> int:
            self.text += text
            return len(text)

        def flush(self) -> None:
            return None

    root = tmp_path / "state \u2192"
    root.mkdir()
    only = WriteOnly()
    assert not hasattr(only, "encoding"), "premise: this writer has no encoding attribute"
    monkeypatch.setattr(sys, "stdout", only)
    code = ns.main(["--check-merge", "--state-root", str(root)], environ={}, now=NOW)
    assert code == ns.EXIT_OK
    assert only.text == f"nightly: no status at {root / ns.STATUS_NAME} (the nightly has not run); not blocking\n"


ALLOWED_IMPORTS = frozenset(
    {
        "__future__", "argparse", "collections", "dataclasses", "datetime", "json", "os",
        "pathlib", "re", "sys", "time", "typing", "uuid",
    }
)


def test_the_record_imports_only_the_standard_library_it_needs() -> None:
    # No subprocess, network or GitHub client: the record cannot write anywhere but its files.
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= ALLOWED_IMPORTS, sorted(imported - ALLOWED_IMPORTS)


def test_a_ledger_row_missing_a_field_is_not_read(tmp_path: Path) -> None:
    # AD-1391 S4b-R2 (#1968): a row without its receipt used to validate, and a caller that
    # indexed its receipt raised KeyError. It is a bad line now, and last_green skips it.
    path = tmp_path / ns.LEDGER_NAME
    ns.append_ledger(path, _status(run_id="20261130-010000"))
    broken = _status(run_id="20261201-010000").payload()
    del broken["receipt"]
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(broken) + "\n")
    rows, bad = ns.read_ledger(path)
    assert bad == 1 and [row["run_id"] for row in rows] == ["20261130-010000"]
    assert ns.last_green(rows)["receipt"] == _status().receipt


def test_the_record_has_the_schemas_25_fields() -> None:
    names = tuple(field.name for field in dataclasses.fields(ns.NightlyStatus))
    assert ns.RECORD_FIELDS == names and len(names) == 25
    assert ns.MAP_FIELDS == ("status", "detail", "path", "vouched_at")


# BF-1038 (#2040): the merge check reads the ledger's newest row too.
LATER = "2026-12-02T00:00:00+00:00"
LATER_ID = "20261202-010000"


def _later(factory: Any) -> Any:
    """``factory``'s night, one day after the default one."""
    return factory(run_id=LATER_ID, started_at=LATER, finished_at="2026-12-02T04:30:00+00:00")


def _record_both(root: Path, *nights: Any) -> None:
    """Each night as the run stage records it: its ledger line, then status.json."""
    for night in nights:
        ns.append_ledger(root / ns.LEDGER_NAME, night)
        ns.write_status(root / ns.STATUS_NAME, night)


def _ledger_only(root: Path, night: Any) -> None:
    """A night whose status.json write failed: only its ledger line exists."""
    ns.append_ledger(root / ns.LEDGER_NAME, night)


def _ledger_ids(root: Path) -> list[tuple[str, str]]:
    rows, _bad = ns.read_ledger(root / ns.LEDGER_NAME)
    return [(row["run_id"], row["verdict"]) for row in rows]


def _status_id(root: Path) -> tuple[str, str] | None:
    payload, problems = ns.read_status(root / ns.STATUS_NAME)
    assert problems == []
    return None if payload is None else (payload["run_id"], payload["verdict"])


def _run(root: Path, capsys: pytest.CaptureFixture[str], *, check: bool = True) -> tuple[int, str]:
    arguments = ["--state-root", str(root)] + (["--check-merge"] if check else [])
    code = ns.main(arguments, environ={}, now=NOW)
    return code, capsys.readouterr().out


def test_bf1038_a_newer_red_ledger_row_blocks_a_stale_green_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(_red))
    assert _ledger_ids(tmp_path) == [("20261201-010000", "green"), (LATER_ID, "red")], "premise"
    assert _status_id(tmp_path) == ("20261201-010000", "green"), "premise: status.json is behind"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED
    assert f"check-merge: BLOCKED (the ledger's newest night {LATER_ID} is red" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (red) started after" in out
    assert "20261201-010000 (green)" in out and "check-merge: not blocked" not in out


def test_bf1038_a_red_ledger_row_without_a_status_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _ledger_only(tmp_path, _red())
    assert _ledger_ids(tmp_path) == [("20261201-010000", "red")], "premise"
    assert not (tmp_path / ns.STATUS_NAME).exists(), "premise: the first status.json was never written"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED
    assert "check-merge: BLOCKED (the ledger's newest night 20261201-010000 is red" in out
    assert "LEDGER AHEAD: the ledger's newest night 20261201-010000 (red); there is no" in out
    assert "(the nightly has not run)" not in out


@pytest.mark.parametrize(
    ("kind", "code", "text"),
    [
        pytest.param("green", 0, "check-merge: not blocked", id="green"),
        pytest.param("skipped", 0, "check-merge: not blocked", id="skipped"),
        pytest.param("error", 0, "check-merge: not blocked", id="error"),
        pytest.param("red", 3, "check-merge: BLOCKED (the last nightly is red)", id="red"),
    ],
)
def test_bf1038_agreeing_files_behave_as_today(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, code: int, text: str
) -> None:
    # A guard: it passes on main's code too, and must keep passing.
    _record_both(tmp_path, WRITERS[kind]())
    assert _ledger_ids(tmp_path) == [_status_id(tmp_path)], "premise: the two files agree"
    got, out = _run(tmp_path, capsys)
    assert got == code and text in out and "LEDGER AHEAD" not in out


@pytest.mark.parametrize("kind", ["green", "skipped", "error"])
def test_bf1038_a_newer_night_that_is_not_red_does_not_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(WRITERS[kind]))
    assert _ledger_ids(tmp_path)[-1] == (LATER_ID, kind), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_OK and "check-merge: not blocked" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} ({kind}) started after" in out


def test_bf1038_the_ledger_never_lifts_a_red_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _red())
    _ledger_only(tmp_path, _later(_status))
    assert _status_id(tmp_path) == ("20261201-010000", "red"), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_RED and "check-merge: BLOCKED (the last nightly is red)" in out
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (green) started after" in out


def test_bf1038_an_unreadable_ledger_hides_no_red_status_and_never_blocks_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    red_root = tmp_path / "red"
    ns.write_status(red_root / ns.STATUS_NAME, _red())
    (red_root / ns.LEDGER_NAME).mkdir()
    with pytest.raises(OSError):
        ns.read_ledger(red_root / ns.LEDGER_NAME)  # premise: reading it fails
    code, out = _run(red_root, capsys)
    assert code == ns.EXIT_RED and "check-merge: BLOCKED (the last nightly is red)" in out
    assert "nightly: the ledger is unreadable" in out
    empty_root = tmp_path / "empty"
    (empty_root / ns.LEDGER_NAME).mkdir(parents=True)
    code, out = _run(empty_root, capsys)
    assert code == ns.EXIT_OK and "nightly: the ledger is unreadable" in out
    assert "no status at" in out


def test_bf1038_an_unreadable_status_still_exits_2_without_the_ledger(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A guard: exit 2 sends the orchestrator to the ledger by hand (Nightly merge freeze).
    _ledger_only(tmp_path, _later(_red))
    (tmp_path / ns.STATUS_NAME).write_text("{", encoding="utf-8")
    assert _ledger_ids(tmp_path) == [(LATER_ID, "red")], "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_UNREADABLE and "NIGHTLY STATUS UNREADABLE" in out
    assert "LEDGER AHEAD" not in out and "BLOCKED" not in out


def test_bf1038_a_torn_last_line_is_skipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    torn = json.dumps(_later(_red).payload())[:-20]  # an append in progress, or cut short
    agree = tmp_path / "agree"
    _record_both(agree, _status())
    with (agree / ns.LEDGER_NAME).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(torn)
    assert ns.read_ledger(agree / ns.LEDGER_NAME)[1] == 1, "premise: one torn line"
    code, out = _run(agree, capsys)
    assert code == ns.EXIT_OK and "LEDGER AHEAD" not in out
    behind = tmp_path / "behind"
    _record_both(behind, _status())
    _ledger_only(behind, _later(_red))
    with (behind / ns.LEDGER_NAME).open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(torn)
    rows, bad = ns.read_ledger(behind / ns.LEDGER_NAME)
    assert bad == 1 and rows[-1]["run_id"] == LATER_ID, "premise: a complete red line, then a torn one"
    code, out = _run(behind, capsys)
    assert code == ns.EXIT_RED


@pytest.mark.parametrize(
    "ledger_night",
    [
        pytest.param(
            lambda: _red(run_id="20261130-010000", started_at="2026-11-30T00:00:00+00:00"),
            id="older",
        ),
        pytest.param(_red, id="equal-start"),
    ],
)
def test_bf1038_an_older_or_equal_ledger_row_does_not_block(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], ledger_night: Any
) -> None:
    # A guard: the record stands for its own night and for any later one.
    _ledger_only(tmp_path, ledger_night())
    ns.write_status(tmp_path / ns.STATUS_NAME, _status())
    assert _ledger_ids(tmp_path)[-1][1] == "red", "premise: the ledger's only row is red"
    assert _status_id(tmp_path) == ("20261201-010000", "green"), "premise"
    code, out = _run(tmp_path, capsys)
    assert code == ns.EXIT_OK and "LEDGER AHEAD" not in out


def test_bf1038_the_plain_print_names_the_disagreement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record_both(tmp_path, _status())
    _ledger_only(tmp_path, _later(_red))
    code, out = _run(tmp_path, capsys, check=False)
    assert code == ns.EXIT_OK
    assert f"LEDGER AHEAD: the ledger's newest night {LATER_ID} (red)" in out
    assert "check-merge" not in out


def test_bf1038_ledger_ahead_orders_by_the_started_instant() -> None:
    record = _status().payload()
    assert ns.ledger_ahead(record, []) is None and ns.ledger_ahead(None, []) is None
    first, second = _red().payload(), _later(_red).payload()
    assert ns.ledger_ahead(None, [first, second]) is second
    shifted = {**record, "started_at": "2026-12-01T01:00:00+01:00"}
    assert shifted["started_at"] > record["started_at"], "premise: its text sorts later"
    assert ns.ledger_ahead(record, [shifted]) is None  # the same instant in another zone
    assert ns.ledger_ahead(record, [{**record, "started_at": "not a time"}]) is None
