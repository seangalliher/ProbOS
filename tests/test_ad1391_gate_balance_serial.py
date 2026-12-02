"""AD-1391 S3a2 (#1968): --gate-balance reads a gate run with --serial-process-timing as one gate.

The serial pass's one worker is counted in the collection artifact as ``serial:gw0`` and keeps its
worker file in ``<stem>-serial.collection-workers``. The report checks it with the parallel workers,
draws the busy time and the spread from the parallel workers only, and reports the serial pass on
its own. A run without the flag reads as before. Every path is under tmp_path.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SELECTOR = REPO_ROOT / "scripts" / "select_tests.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
STEM = "20261201T010000.000000Z-nightly-20261201-010000-0123456789ab-p1-deadbeef"
#: node -> (JUnit seconds, the worker that ran it); "serial" is the serial pass's worker.
NODES: dict[str, tuple[float, str]] = {
    "tests/test_a.py::test_0": (10.0, "gw0"),
    "tests/test_a.py::test_1": (10.0, "gw0"),
    "tests/test_b.py::test_0": (5.0, "gw1"),
    "tests/test_c.py::test_0": (8.0, "serial"),
}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def selector() -> Iterator[ModuleType]:
    name = "ad1391_s3a2_select_tests"
    module = _load(name, SELECTOR)
    yield module
    sys.modules.pop(name, None)


def _worker(directory: Path, worker_id: str, executed: list[str]) -> None:
    """A worker file as the gate plugin writes the fields --gate-balance reads."""
    directory.mkdir(exist_ok=True)
    payload = {
        "schema_version": 1,
        "worker_id": worker_id,
        "exitstatus": 0,
        "executed_nodeids": sorted(executed),
    }
    (directory / f"{worker_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def _case(node: str) -> str:
    file, name = node.split("::")
    classname = file.removesuffix(".py").replace("/", ".")
    return f'<testcase classname="{classname}" name="{name}" file="{file}" time="{NODES[node][0]}"/>'


def _planted(tmp_path: Path, *, serial: bool = True) -> tuple[Path, Path]:
    """A gate run's artifact, JUnit report and worker files, named as the wrapper names them."""
    ran = {node: owner for node, (_, owner) in NODES.items() if serial or owner != "serial"}
    counts: dict[str, int] = {}
    for owner in ran.values():
        key = "serial:gw0" if owner == "serial" else owner
        counts[key] = counts.get(key, 0) + 1
    collection = tmp_path / f"{STEM}.collection.json"
    collection.write_text(
        json.dumps({"collected_nodeids": sorted(ran), "worker_execution_counts": counts}),
        encoding="utf-8",
    )
    junit = tmp_path / f"{STEM}.xml"
    junit.write_text(
        '<?xml version="1.0"?><testsuites><testsuite name="pytest" '
        f'tests="{len(ran)}">{"".join(_case(node) for node in sorted(ran))}</testsuite></testsuites>',
        encoding="utf-8",
    )
    parallel = tmp_path / f"{STEM}.collection-workers"
    for worker_id in ("gw0", "gw1"):
        _worker(parallel, worker_id, [node for node, owner in ran.items() if owner == worker_id])
    if serial:
        _worker(
            tmp_path / f"{STEM}-serial.collection-workers",
            "gw0",
            [node for node, owner in ran.items() if owner == "serial"],
        )
    return collection, junit


def test_a_flagged_run_reads_as_one_gate(selector: ModuleType, tmp_path: Path) -> None:
    collection, junit = _planted(tmp_path)

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["warnings"] == []
    assert report["union_equal"] is True
    assert report["worker_execution_counts"] == {"gw0": 2, "gw1": 1, "serial:gw0": 1}
    assert (report["worker_total"], report["worker_total_matches_collection"]) == (4, True)
    assert (report["worker_count"], report["worker_min"], report["worker_max"]) == (2, 1, 2)
    busy = report["busy"]
    assert [worker["worker"] for worker in busy["workers"]] == ["gw0", "gw1"]
    assert busy["critical_path"]["worker"] == "gw0"
    assert busy["unattributed_junit_seconds"] == 8.0, "the serial node's time is the serial pass's"
    assert report["serial_pass"] == {
        "worker": "serial:gw0",
        "workers_dir": (tmp_path / f"{STEM}-serial.collection-workers").as_posix(),
        "executed_count": 1,
        "junit_seconds": 8.0,
    }


def test_a_run_without_the_flag_reads_as_before(selector: ModuleType, tmp_path: Path) -> None:
    collection, junit = _planted(tmp_path, serial=False)
    # A stray serial directory beside an unflagged run is not read: nothing counts it.
    _worker(tmp_path / f"{STEM}-serial.collection-workers", "gw0", ["tests/test_x.py::test_stray"])

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["serial_pass"] is None
    assert report["worker_execution_counts"] == {"gw0": 2, "gw1": 1}
    assert report["worker_count"] == 2 and report["busy"]["unattributed_junit_seconds"] == 0.0


SERIAL_FAULTS = {
    "missing-directory": "there is no serial pass evidence at",
    "no-evidence-at-all": "there is no serial pass evidence at",
    "unreadable-file": "serial pass: unreadable worker evidence gw0.json",
    "unexpected-worker": "serial pass evidence has unexpected workers: ['gw1.json']",
    "other-nodes": "executed by more than one worker",
    # S3a2-R1 (AD-1391 S2a): valid serial evidence, no parallel evidence.
    "missing-parallel": "missing ['gw0', 'gw1'], unexpected []",
}


@pytest.mark.parametrize("case", sorted(SERIAL_FAULTS))
def test_a_counted_serial_worker_needs_its_evidence(
    selector: ModuleType, tmp_path: Path, case: str
) -> None:
    collection, junit = _planted(tmp_path)
    serial_dir = tmp_path / f"{STEM}-serial.collection-workers"
    if case == "missing-directory":
        shutil.rmtree(serial_dir)
    elif case == "no-evidence-at-all":
        # A damaged artifact: without parallel evidence the parallel side is only the
        # warning an older gate gets, but the counted serial worker is still checked.
        shutil.rmtree(serial_dir)
        shutil.rmtree(tmp_path / f"{STEM}.collection-workers")
    elif case == "unreadable-file":
        (serial_dir / "gw0.json").write_bytes(b"\xff\xfe")
    elif case == "unexpected-worker":
        # Beside the real gw0.json; the wrapper's proof refuses this directory.
        _worker(serial_dir, "gw1", [])
    elif case == "missing-parallel":
        # The serial worker's own evidence is valid; the counted parallel
        # workers have none, so the check names them missing.
        shutil.rmtree(tmp_path / f"{STEM}.collection-workers")
    else:
        _worker(serial_dir, "gw0", ["tests/test_a.py::test_0"])

    report = selector.gate_balance(collection, junit)

    assert any(SERIAL_FAULTS[case] in error for error in report["errors"]), report["errors"]
    assert report["busy"] is None and report["serial_pass"] is None


def test_the_serial_key_and_directory_are_the_wrappers(selector: ModuleType, tmp_path: Path) -> None:
    name = "ad1391_s3a2_run_test_gate"
    gate = _load(name, GATE_SCRIPT)
    try:
        assert selector.GATE_SERIAL_WORKER_KEY == gate._SERIAL_WORKER_KEY
        _log, junit_path, _manifest = gate._artifact_paths(
            tmp_path, label="nightly-20261201-010000", head="0123456789ab"
        )
        # The wrapper's own names: main's collection_path (junit_path.with_suffix(".collection.json"))
        # and _run_serial_pass's serial_dir (junit_path.with_name(f"{junit_path.stem}-serial...")).
        expected = junit_path.with_name(f"{junit_path.stem}-serial.collection-workers")
        assert selector._serial_workers_dir(junit_path.with_suffix(".collection.json")) == expected
    finally:
        sys.modules.pop(name, None)


def test_the_cli_prints_the_serial_pass_after_the_critical_path(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    collection, junit = _planted(tmp_path)

    assert selector.main(["--gate-balance", str(collection), str(junit)]) == 0

    assert capsys.readouterr().out.splitlines() == [
        "gate balance: 4 collected, union_equal=True, workers=2, min=1, max=2, spread=2.0x",
        "critical path: gw0 busy=20.0s at tests/test_a.py (20.0s); "
        "mean=12.5s min=5.0s max=20.0s source=junit",
        "serial pass: 1 node(s) on serial:gw0, 8.0s JUnit time, "
        "run after the parallel workers (not in the critical path)",
    ]
