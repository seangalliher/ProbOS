"""AD-1391 S3b-R3 (#1968): a --select run records each worker's collection seconds and the versions behind them.

A2 (2026-12-08) was diagnosed by reading each worker's gwN.json by hand: the manifest recorded no per-worker
collection time. A --select run's selection or selection_fallback record now holds run_collection: the pytest and
xdist versions the interpreter's site-packages records (a version only when its records agree on one) and, for each
of gw0..gwN-1, collection_finished minus session_start on that worker's monotonic clock, from the worker files the
proof accepted. It is report-only: a worker without that evidence maps to None and the error text says why, a fault
in building the record becomes an error text, and a fault in adding it to the plan leaves the plan as it was. The
real-run rows are in tests/test_ad1391_selected_gate.py.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
EVENTS = (
    "plugin_loaded",
    "session_start",
    "collection_finished",
    "first_test_start",
    "last_test_end",
    "session_finish",
)
# case: (gw1's seconds in the record; a text the error holds, or None when the record has no error)
RECORD_CASES: dict[str, tuple[float | None, str | None]] = {
    "valid": (0.25, None),
    "no-timing": (None, "no collection seconds for gw1"),
    "null-stamp": (None, "no collection seconds for gw1"),
    "rejected-timing": (None, "gw1: unsupported timing version 2"),
    "missing-file": (None, "missing worker evidence gw1.json"),
    "not-json": (None, "unreadable worker evidence gw1.json"),
}
FAULTS: dict[str, type[BaseException]] = {
    "runtime-error": RuntimeError,
    "system-exit": SystemExit,
    "keyboard-interrupt": KeyboardInterrupt,
}
# case: (the pytest records planted in site-packages as (directory, metadata file, version); the versions read; the
# record's pytest value; a text its error holds, or None). One pytest-xdist record, 3.2.1, is planted in every case.
VERSION_CASES: dict[str, tuple[list[tuple[str, str, str]], tuple[str, ...], str | None, str | None]] = {
    "agree": (
        [("pytest-8.1.1.dist-info", "METADATA", "8.1.1"), ("pytest-8.1.1-py3.12.egg-info", "PKG-INFO", "8.1.1")],
        ("8.1.1",),
        "8.1.1",
        None,
    ),
    "disagree": (
        [("pytest-8.1.1.dist-info", "METADATA", "8.1.1"), ("pytest-0.1.0.dist-info", "METADATA", "0.1.0")],
        ("0.1.0", "8.1.1"),
        None,
        "pytest has several versions in this interpreter's site-packages: 0.1.0, 8.1.1",
    ),
}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    return _load("ad1391_s3b_r3_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture(scope="module")
def timing(gate: ModuleType) -> ModuleType:
    """The timing helper the wrapper itself loads."""
    return gate._load_gate_timing()


def _stamp(monotonic: float) -> dict[str, float]:
    return {"monotonic": monotonic, "wall": 1_800_000_000.0 + monotonic}


def _timing_block(start: float, finished: float | None) -> dict[str, Any]:
    """A version-1 timing block of a worker that ran no test; plugin_loaded is one second before session_start."""
    events: dict[str, Any] = dict.fromkeys(EVENTS)
    events["plugin_loaded"] = _stamp(start - 1.0)
    events["session_start"] = _stamp(start)
    events["collection_finished"] = None if finished is None else _stamp(finished)
    return {"version": 1, "events": events, "files": {}}


def _worker_text(worker_id: str, block: dict[str, Any] | None) -> str:
    payload: dict[str, Any] = {"schema_version": 1, "worker_id": worker_id, "exitstatus": 0, "executed_nodeids": []}
    if block is not None:
        payload["timing"] = block
    return json.dumps(payload)


def _gw1(case: str) -> str | None:
    """gw1's file for one case of RECORD_CASES; None leaves it unwritten."""
    if case == "missing-file":
        return None
    if case == "not-json":
        return "{"
    if case == "no-timing":
        return _worker_text("gw1", None)
    if case == "null-stamp":
        return _worker_text("gw1", _timing_block(200.0, None))
    if case == "rejected-timing":
        return _worker_text("gw1", {**_timing_block(200.0, 200.2504), "version": 2})
    return _worker_text("gw1", _timing_block(200.0, 200.2504))


def _workers(directory: Path, gw1: str | None) -> Path:
    workers = directory / "run.collection-workers"
    workers.mkdir()
    (workers / "gw0.json").write_text(_worker_text("gw0", _timing_block(100.0, 101.5)), encoding="utf-8")
    if gw1 is not None:
        (workers / "gw1.json").write_text(gw1, encoding="utf-8")
    return workers


def _site_packages(root: Path, pytest_records: list[tuple[str, str, str]]) -> Path:
    """A site-packages directory holding the given pytest records and one pytest-xdist record (3.2.1)."""
    purelib = root / "purelib"
    purelib.mkdir()
    records = [(folder, header, "pytest", version) for folder, header, version in pytest_records]
    records.append(("pytest_xdist-3.2.1.dist-info", "METADATA", "pytest-xdist", "3.2.1"))
    for folder, header, name, version in records:
        (purelib / folder).mkdir()
        (purelib / folder / header).write_text(
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8"
        )
    return purelib


def test_collection_seconds_is_the_span_from_session_start_to_collection_finished(timing: ModuleType) -> None:
    assert timing.EVENT_NAMES == EVENTS, "premise: the planted blocks hold every event"
    events = _timing_block(100.0, 101.5)["events"]

    def worker(block: Any) -> Any:
        return timing.WorkerEvidence(worker="gw0", index=0, exitstatus=0, executed_nodeids=(), timing=block)

    assert timing.collection_seconds(worker(timing.WorkerTiming(events=events, file_seconds={}))) == 1.5
    assert timing.collection_seconds(worker(None)) is None
    unfinished = timing.WorkerTiming(events={**events, "collection_finished": None}, file_seconds={})
    assert timing.collection_seconds(worker(unfinished)) is None


@pytest.mark.parametrize("case", sorted(RECORD_CASES))
def test_the_record_holds_each_workers_collection_seconds_or_says_why_not(
    case: str, gate: ModuleType, tmp_path: Path
) -> None:
    gw1_seconds, text = RECORD_CASES[case]
    block = gate._run_collection(_workers(tmp_path, _gw1(case)), expected_workers=2)
    assert (block["pytest"], block["xdist"]) == (
        importlib.metadata.version("pytest"),
        importlib.metadata.version("pytest-xdist"),
    )
    assert block["worker_collection_seconds"] == {"gw0": 1.5, "gw1": gw1_seconds}
    if text is None:
        assert block["error"] is None
        return
    assert block["error"].startswith("no collection seconds for gw1") and text in block["error"], block["error"]


@pytest.mark.parametrize("case", sorted(FAULTS))
def test_a_fault_while_recording_becomes_an_error_block_and_ctrl_c_propagates(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kind = FAULTS[case]

    def broken() -> ModuleType:
        raise kind("a planted fault")

    monkeypatch.setattr(gate, "_load_gate_timing", broken)
    if kind is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            gate._run_collection(tmp_path, expected_workers=2)
        return
    assert gate._run_collection(tmp_path, expected_workers=2) == {
        "pytest": None,
        "xdist": None,
        "worker_collection_seconds": None,
        "error": f"{kind.__name__}: a planted fault",
    }


def test_a_distribution_missing_from_site_packages_is_recorded_by_name(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        gate, "_installed_versions", lambda distribution: () if distribution == "pytest-xdist" else ("9.9.9",)
    )
    workers = _workers(tmp_path, _worker_text("gw1", _timing_block(200.0, 201.5)))
    assert gate._run_collection(workers, expected_workers=2) == {
        "pytest": "9.9.9",
        "xdist": None,
        "worker_collection_seconds": {"gw0": 1.5, "gw1": 1.5},
        "error": "no pytest-xdist distribution in this interpreter's site-packages",
    }


def test_the_versions_are_those_installed_in_this_interpreters_site_packages(gate: ModuleType) -> None:
    assert gate._RUN_COLLECTION_DISTRIBUTIONS == (("pytest", "pytest"), ("xdist", "pytest-xdist"))
    assert gate._installed_versions("pytest") == (importlib.metadata.version("pytest"),)
    assert gate._installed_versions("pytest-xdist") == (importlib.metadata.version("pytest-xdist"),)
    assert gate._installed_versions("probos-s3b-r3-no-such-distribution") == ()


@pytest.mark.parametrize("case", sorted(VERSION_CASES))
def test_a_version_is_recorded_only_when_the_site_packages_records_agree(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A record is not the import: a site-packages that records pytest under two versions leaves the version out of
    the block and names both, and one that records it twice under one version records it."""
    records, versions, recorded, text = VERSION_CASES[case]
    purelib = _site_packages(tmp_path, records)
    monkeypatch.setattr(gate.sysconfig, "get_paths", lambda *_args, **_kwargs: {"purelib": str(purelib)})
    assert gate._installed_versions("pytest") == versions, "premise: the planted records name these versions"
    workers = _workers(tmp_path, _worker_text("gw1", _timing_block(200.0, 201.5)))
    assert gate._run_collection(workers, expected_workers=2) == {
        "pytest": recorded,
        "xdist": "3.2.1",
        "worker_collection_seconds": {"gw0": 1.5, "gw1": 1.5},
        "error": text,
    }


@pytest.mark.parametrize("case", sorted(FAULTS))
def test_a_fault_while_adding_the_record_leaves_the_plan_as_it_was_and_ctrl_c_propagates(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kind = FAULTS[case]
    plan = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"kind": "selected"})

    def add() -> Any:
        return gate._plan_with_run_collection(plan, collection_dir=tmp_path, collection_totals=None, expected_workers=2)

    assert add().record == {"kind": "selected", "run_collection": None}, "premise: unfaulted, the record gains the key"
    assert plan.record == {"kind": "selected"}, "premise: the plan the caller holds is not changed in place"

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise kind("a planted fault")

    monkeypatch.setattr(gate, "replace", broken)
    if kind is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            add()
        return
    assert add() is plan
