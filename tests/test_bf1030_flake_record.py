"""BF-1030 (#1967): the flake record -- the gate plugin's failures file, the record script and the committed record."""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "gate_flake_record.py"
PLUGIN = REPO_ROOT / "scripts" / "_gate_pytest_plugin.py"
RECORD = REPO_ROOT / "docs" / "development" / "gate-flake-record.json"
TREE_A = "a" * 40
TREE_B = "b" * 40
HEAD = "c" * 40
NODE = "tests/test_x.py::test_flaky"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def flake() -> ModuleType:
    return _load("gate_flake_record_under_test", SCRIPT)


def _manifest(
    gates: Path, name: str, *, green: bool, failed: list[str] | None, started_at: str,
    tree: str = TREE_A, legacy: bool = False, passed: list[str] | None = None, **extra: Any,
) -> Path:
    payload: dict[str, Any] = {
        "label": "bf1030-test",
        "started_at": started_at,
        "wrapper_exit_code": 0 if green else 1,
        "preflight_only": False,
        "snapshot_before": {"head": HEAD},
        "command": ["python", "-I", "-c", "import pytest", "-n", "12"],
        "failed_nodeids": failed,
        **extra,
    }
    if not legacy:
        payload["tested_tree"] = tree
    gates.mkdir(parents=True, exist_ok=True)
    path = gates / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    if passed is not None:
        # The controller's record of the nodes it saw pass (scripts/_gate_pytest_plugin.py), one JSON string per line.
        path.with_suffix(".passed.jsonl").write_text("".join(json.dumps(node) + "\n" for node in passed), encoding="utf-8")
    return path


TOO_DEEP = "[" * 100_000 + "]" * 100_000  # valid JSON nested past the parser's recursion limit: RecursionError, not ValueError


def _record(path: Path, entries: list[dict[str, Any]] | None = None) -> Path:
    payload = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": entries or []}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _check(flake: ModuleType, record: Path, gates: Path, mode: str = "--check") -> int:
    return flake.main([mode, "--record", str(record), "--gates-dir", str(gates)])


def _side(manifest: str, **extra: Any) -> dict[str, Any]:
    return {
        "manifest": manifest, "label": "bf1030-test", "started_at": "2026-12-01T00:00:00+00:00",
        "head": HEAD, "workers": 12, **extra,
    }


VALID_ENTRY: dict[str, Any] = {
    "nodeid": NODE, "status": "watch", "class": "B", "marked": True, "repaired_by": [], "issue": 1967,
    "mechanism": "a planted mechanism",
    "evidence": [{"tree": TREE_A, "failed": _side("red.json", message="AssertionError: late"), "passed": _side("green.json")}],
}


# --- the record script -------------------------------------------------------------------------


def test_a_failure_and_a_green_run_on_one_tree_is_new_evidence_and_write_records_it(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    red = _manifest(gates, "20261201T000000Z-red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    red.with_suffix(".failures.jsonl").write_text(
        json.dumps({"nodeid": NODE, "when": "call", "message": "AssertionError: late"}) + "\n", encoding="utf-8"
    )
    green = _manifest(
        gates, "20261201T010000Z-green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE]
    )
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates) == 1
    assert f"NEW {NODE} tree={TREE_A}" in capsys.readouterr().out
    assert _check(flake, record, gates, "--write") == 0

    written = json.loads(record.read_text(encoding="utf-8"))
    assert flake.validate_record(written) == []
    [entry] = written["entries"]
    assert (entry["nodeid"], entry["status"], entry["class"], entry["marked"], entry["issue"]) == (
        NODE, "open", "R", False, None
    )
    assert entry["evidence"] == [
        {
            "tree": TREE_A,
            "failed": {
                "manifest": red.name, "label": "bf1030-test", "started_at": "2026-12-01T00:00:00+00:00",
                "head": HEAD, "workers": 12, "message": "AssertionError: late",
            },
            "passed": {
                "manifest": green.name, "label": "bf1030-test", "started_at": "2026-12-01T01:00:00+00:00",
                "head": HEAD, "workers": 12,
            },
        }
    ]
    assert _check(flake, record, gates) == 0, "the written evidence is known"


def test_failures_on_another_tree_of_the_same_head_are_not_a_pair(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00", tree=TREE_A)
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", tree=TREE_B, passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_two_red_runs_of_one_tree_are_not_a_pair(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red-1", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    # NODE passed in red-2 (it failed for another node), so only the green-run rule refuses the pair.
    _manifest(
        gates, "red-2", green=False, failed=["tests/test_y.py::test_other"], started_at="2026-12-01T01:00:00+00:00",
        passed=[NODE],
    )

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_manifests_before_bf1030_preflight_runs_and_selected_runs_are_skipped(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "legacy-red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00", legacy=True)
    _manifest(gates, "preflight-red", green=False, failed=[NODE], started_at="2026-12-01T00:10:00+00:00", preflight_only=True)
    _manifest(gates, "selected-red", green=False, failed=[NODE], started_at="2026-12-01T00:20:00+00:00", selection={"nodes": 3})
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0
    assert "1 run(s) with a tested tree, 3 skipped, 0 unreadable" in capsys.readouterr().out


def test_an_unreadable_or_contradictory_manifest_is_reported_and_the_check_goes_on(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    (gates / "broken.json").parent.mkdir(parents=True, exist_ok=True)
    (gates / "broken.json").write_text("{not json", encoding="utf-8")
    _manifest(gates, "green-with-failures", green=True, failed=[NODE], started_at="2026-12-01T00:30:00+00:00")
    _manifest(gates, "short-tree", green=False, failed=[NODE], started_at="2026-12-01T00:40:00+00:00", tree="abc")
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 1
    out = capsys.readouterr().out
    assert "3 unreadable" in out
    assert "UNREADABLE broken.json: unreadable" in out
    assert "UNREADABLE green-with-failures.json: a green run records failed nodes" in out
    assert "UNREADABLE short-tree.json: tested_tree is not a tree id" in out
    assert f"NEW {NODE}" in out


def test_a_red_run_without_a_failure_record_contributes_no_failure(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red-no-record", green=False, failed=None, started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_a_listed_node_gains_the_new_pair_and_keeps_its_classification(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    red = _manifest(gates, "red-again", green=False, failed=[NODE], started_at="2026-12-02T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-02T01:00:00+00:00", passed=[NODE])
    record = _record(tmp_path / "record.json", [copy.deepcopy(VALID_ENTRY)])

    assert _check(flake, record, gates) == 1
    assert f"LISTED (watch) {NODE}" in capsys.readouterr().out
    assert _check(flake, record, gates, "--write") == 0

    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    assert (entry["status"], entry["class"], entry["marked"]) == ("watch", "B", True)
    assert [pair["failed"]["manifest"] for pair in entry["evidence"]] == ["red.json", red.name]
    assert entry["evidence"][1]["failed"]["message"] == "", "the failures file is gone, so the text is empty"


def test_a_green_run_passes_a_node_only_when_its_passed_record_lists_it(flake: ModuleType, tmp_path: Path) -> None:
    """Review round 1 (F1): the earlier green run skipped NODE, so it is not NODE's pass; the later one passed it."""
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(
        gates, "green-skipped-it", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00",
        passed=["tests/test_x.py::test_other"],
    )
    passed = _manifest(
        gates, "green-passed-it", green=True, failed=[], started_at="2026-12-01T02:00:00+00:00", passed=[NODE]
    )
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates, "--write") == 0
    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    assert [pair["passed"]["manifest"] for pair in entry["evidence"]] == [passed.name]


def test_a_green_run_without_a_passed_record_is_no_evidence(flake: ModuleType, tmp_path: Path) -> None:
    """Review round 1 (F1): a green run whose controller left no passed file passes no node."""
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green-no-record", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00")

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_json_too_deep_to_parse_is_unreadable_never_a_crash(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review round 1 (F2): each planted file is valid JSON that only the parser's recursion limit refuses.

    A manifest is reported unreadable, a failures line is skipped, a passed file is no evidence and a record is
    invalid (exit 2); none of them raises.
    """
    gates = tmp_path / "gates"
    gates.mkdir()
    (gates / "deep.json").write_text(TOO_DEEP, encoding="utf-8")
    red = _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    red.with_suffix(".failures.jsonl").write_text(
        TOO_DEEP + "\n" + json.dumps({"nodeid": NODE, "when": "call", "message": "AssertionError: late"}) + "\n",
        encoding="utf-8",
    )
    early = _manifest(gates, "green-early", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00")
    early.with_suffix(".passed.jsonl").write_text(TOO_DEEP + "\n", encoding="utf-8")
    late = _manifest(gates, "green-late", green=True, failed=[], started_at="2026-12-01T02:00:00+00:00", passed=[NODE])
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates, "--write") == 0
    assert "UNREADABLE deep.json: unreadable" in capsys.readouterr().out
    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    [pair] = entry["evidence"]
    assert (pair["passed"]["manifest"], pair["failed"]["message"]) == (late.name, "AssertionError: late")

    deep_record = tmp_path / "deep-record.json"
    deep_record.write_text(TOO_DEEP, encoding="utf-8")
    assert _check(flake, deep_record, gates) == 2
    assert "FLAKE RECORD INVALID" in capsys.readouterr().out


def test_the_report_escapes_what_the_console_cannot_encode(
    flake: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review round 1 (F3): a cp1252 console (Windows, UTF-8 mode off) gets an escape; the record keeps the text."""
    node = "tests/test_café.py::test_中文"
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[node], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[node])
    record = _record(tmp_path / "record.json")
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)

    assert _check(flake, record, gates) == 1
    assert _check(flake, record, gates, "--write") == 0

    console.flush()
    out = console.buffer.getvalue().decode("cp1252")
    assert "NEW tests/test_café.py::test_\\u4e2d\\u6587 tree=" in out
    assert json.loads(record.read_text(encoding="utf-8"))["entries"][0]["nodeid"] == node


def test_the_valid_control_record_passes(flake: ModuleType, tmp_path: Path) -> None:
    record = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": [copy.deepcopy(VALID_ENTRY)]}
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    assert flake.validate_record(record) == []
    assert _check(flake, path, tmp_path / "no-gates") == 0


INVALID: dict[str, Callable[[dict[str, Any]], object]] = {
    "schema-version": lambda record: record.update(schema_version=2),
    # status "fixed" is what an unmarked class B entry implies, so only the class B rule refuses this record; a
    # status of "watch" would also trip the status rule, and a mutant that dropped the class B rule would survive.
    "class-b-unmarked": lambda record: record["entries"][0].update(marked=False, status="fixed"),
    "status-not-implied": lambda record: record["entries"][0].update({"class": "R", "status": "fixed"}),
    "repair-unnamed": lambda record: record["entries"][0].update({"class": "C", "marked": False, "status": "fixed"}),
    "duplicate-node": lambda record: record["entries"].append(copy.deepcopy(record["entries"][0])),
    "no-evidence": lambda record: record["entries"][0].update(evidence=[]),
    "short-head": lambda record: record["entries"][0]["evidence"][0]["failed"].update(head="abc"),
    "no-message": lambda record: record["entries"][0]["evidence"][0]["failed"].pop("message"),
    # Review round 1 (F5): an unhashable class or status is refused by its own rule alone, with exit 2, not TypeError.
    "class-list": lambda record: record["entries"][0].update({"class": []}),
    "class-dict": lambda record: record["entries"][0].update({"class": {}}),
    "status-list": lambda record: record["entries"][0].update(status=[]),
    "status-dict": lambda record: record["entries"][0].update(status={}),
}


@pytest.mark.parametrize("name", sorted(INVALID))
def test_an_invalid_record_is_refused_with_exit_2(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    record = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": [copy.deepcopy(VALID_ENTRY)]}
    INVALID[name](record)
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    assert flake.validate_record(record) != []
    assert _check(flake, path, tmp_path / "no-gates") == 2
    assert "FLAKE RECORD INVALID" in capsys.readouterr().out


def test_the_committed_record_is_valid_canonical_and_holds_the_seed(flake: ModuleType) -> None:
    text = RECORD.read_text(encoding="utf-8")
    record = json.loads(text)
    entries = record["entries"]

    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 23 and sum(len(entry["evidence"]) for entry in entries) == 29
    assert [entry["nodeid"] for entry in entries] == sorted(entry["nodeid"] for entry in entries)
    assert all(entry["issue"] is not None for entry in entries if entry["status"] == "open")
    assert record["watch"]["issue"] == 1967 and record["watch"]["required_consecutive_runs"] == 20


# --- the gate plugin's failures file -------------------------------------------------------------


def _report(
    nodeid: str, *, when: str = "call", failed: bool = False, skipped: bool = False, longrepr: Any = None, **extra: Any
) -> Any:
    return SimpleNamespace(
        nodeid=nodeid, when=when, failed=failed, skipped=skipped, passed=not (failed or skipped),
        duration=0.1, longrepr=longrepr, **extra,
    )


class _FaultingReport:
    """A call report whose outcome cannot be read."""

    nodeid = "t/test_x.py::test_faulting"
    when = "call"
    duration = 0.1
    longrepr = None

    @property
    def failed(self) -> bool:
        raise RuntimeError("bf1030 planted report fault")


def test_the_controller_writes_each_failed_node_once_with_its_crash_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _load("gate_plugin_bf1030_controller", PLUGIN)
    workers = tmp_path / "run.collection-workers"
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(workers))
    crash = SimpleNamespace(reprcrash=SimpleNamespace(message="AssertionError: boom"))
    for report in (
        _report("t/test_x.py::test_ok"),
        _report("t/test_x.py::test_bad", failed=True, longrepr=crash),
        _report("t/test_x.py::test_bad", when="teardown", failed=True, longrepr="teardown also failed"),
        _report("t/test_x.py::test_crash", when="???", failed=True,
                longrepr="worker 'gw0' crashed while running 't/test_x.py::test_crash'"),
        _report("t/test_x.py::test_skip", when="setup", skipped=True, longrepr=("t/test_x.py", 1, "skipped")),
    ):
        plugin.pytest_runtest_logreport(report)

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {"message": "AssertionError: boom", "nodeid": "t/test_x.py::test_bad", "when": "call"},
        {"message": "worker 'gw0' crashed while running 't/test_x.py::test_crash'", "nodeid": "t/test_x.py::test_crash",
         "when": "???"},
    ]
    assert not workers.exists(), "the controller writes no worker file"


def test_a_controller_with_no_failure_writes_an_empty_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_clean", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_ok"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 0)

    assert (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8") == "", "an empty file is 'none failed'"


def test_a_worker_writes_no_failures_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_worker", PLUGIN)
    workers = tmp_path / "run.collection-workers"
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(workers))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace(workerinput={"workerid": "gw0"})), 1)

    assert (workers / "gw0.json").is_file()
    assert not (tmp_path / "run.failures.jsonl").exists()
    assert not (tmp_path / "run.passed.jsonl").exists()


def test_the_controller_writes_the_nodes_it_saw_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review round 1 (F1): only a call that passed without an xfail mark, in a node with no failed or skipped phase."""
    plugin = _load("gate_plugin_bf1030_passed", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    xfail = {"wasxfail": "bf1030 planted xfail"}
    for report in (
        _report("t/test_x.py::test_ok", when="setup"),
        _report("t/test_x.py::test_ok"),
        _report("t/test_x.py::test_ok", when="teardown"),
        _report("t/test_x.py::test_setup_skip", when="setup", skipped=True, longrepr=("t/test_x.py", 1, "skipped")),
        _report("t/test_x.py::test_call_skip", skipped=True, longrepr=("t/test_x.py", 2, "skipped")),
        _report("t/test_x.py::test_xfailed", skipped=True, longrepr="xfailed", **xfail),
        _report("t/test_x.py::test_xpassed", **xfail),
        _report("t/test_x.py::test_teardown_fails"),
        _report("t/test_x.py::test_teardown_fails", when="teardown", failed=True, longrepr="teardown failed"),
        _report("t/test_x.py::test_bad", failed=True, longrepr="boom"),
    ):
        plugin.pytest_runtest_logreport(report)

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.passed.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == ["t/test_x.py::test_ok"]


def test_a_fault_while_recording_outcomes_withholds_the_passed_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review round 1 (F1): a fault is no evidence, never a partial pass record."""
    plugin = _load("gate_plugin_bf1030_outcome_fault", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_ok"))
    plugin.pytest_runtest_logreport(_FaultingReport())

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 0)

    assert not (tmp_path / "run.passed.jsonl").exists()


class _UnrenderableCrash:
    """A failure representation whose crash text cannot be rendered."""

    @property
    def reprcrash(self) -> Any:
        raise RuntimeError("bf1030 planted render fault")


def test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1c (F8): the node and its phase stay in the record, and the message names the exception type."""
    plugin = _load("gate_plugin_bf1030_unrenderable", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(
        _report("t/test_x.py::test_unrenderable", when="setup", failed=True, longrepr=_UnrenderableCrash())
    )
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {"message": "boom", "nodeid": "t/test_x.py::test_bad", "when": "call"},
        {"message": "failure text not rendered: RuntimeError", "nodeid": "t/test_x.py::test_unrenderable",
         "when": "setup"},
    ]


def test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1c (F8): a report that may have failed but cannot be read is no record, never a shorter list of failures."""
    plugin = _load("gate_plugin_bf1030_failure_fault", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))
    plugin.pytest_runtest_logreport(_FaultingReport())

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    assert not (tmp_path / "run.failures.jsonl").exists()


def test_an_unwritable_destination_never_fails_the_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_unwritable", PLUGIN)
    blocker = tmp_path / "a-file"
    blocker.write_text("not a directory", encoding="utf-8")
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(blocker / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    assert blocker.read_text(encoding="utf-8") == "not a directory"
