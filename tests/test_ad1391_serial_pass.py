"""AD-1391 S3a (#1968): the full gate runs process_timing tests in a serial pass after its parallel run, when called
with --serial-process-timing.

Without the flag (the default) the gate runs today's command and today's proof, and the marked nodes run in the
parallel run. With it, the parallel run deselects the marked nodes (``-m "not process_timing"``); the serial pass
runs only them, on one worker, over the files that hold them. The partition proof requires every collected node to run exactly once across
the two runs, and the success receipt keeps its keys: its JUnit report and collection artefact describe the whole
run. The real-run tests drive scripts/run_test_gate.py over a planted repository, as tests/test_run_test_gate.py
does; the proof tests hand the validator planted worker files, each broken in exactly one way.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
PLUGIN = REPO_ROOT / "scripts" / "_gate_pytest_plugin.py"
# The success receipt's and the collection artefact's keys as tests/test_run_test_gate.py pins them
# (_RECEIPT_KEYS, _COLLECTION_ARTIFACT_KEYS): the serial pass changes neither.
RECEIPT_KEYS = {"schema_version", "label", "finished_at", "status", "tree", "manifest", "junit", "collection", "run"}
COLLECTION_ARTIFACT_KEYS = {
    "schema_version",
    "collection_count",
    "collection_sha256",
    "collected_nodeids",
    "collected_files",
    "executed_nodeids",
    "worker_execution_counts",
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
    return _load("ad1391_run_test_gate", SCRIPT)


# ---------------------------------------------------------------------------
# Real runs of the wrapper over a planted repository
# ---------------------------------------------------------------------------

PYPROJECT = '[tool.pytest.ini_options]\nmarkers = ["process_timing(reason): planted for AD-1391 S3a"]\n'
PLAIN = {"tests/test_plain.py": "def test_plain_one():\n    assert True\n\n\ndef test_plain_two():\n    assert True\n"}
PLAIN_RED = {
    "tests/test_plain.py": "def test_plain_one():\n    assert True\n\n\ndef test_plain_two():\n    assert False, 'planted'\n"
}
# A marked test asserts that it runs on the serial pass's one worker: the parallel run has two.
TIMED = {
    "tests/test_timed.py": (
        "import os\n\nimport pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
# Without the flag the same marked test runs in the parallel run, on one of its two workers.
TIMED_PARALLEL = {
    "tests/test_timed.py": (
        "import os\n\nimport pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '2'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
TIMED_RED = {
    "tests/test_timed.py": (
        "import pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert False, 'planted'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
WHOLE = {
    "tests/test_whole.py": (
        "import os\n\nimport pytest\n\n"
        "pytestmark = pytest.mark.process_timing(reason='a planted module bound')\n\n\n"
        "def test_whole_one():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n\n\n"
        "def test_whole_two():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n"
    )
}
ALL_NODES = [
    "tests/test_plain.py::test_plain_one",
    "tests/test_plain.py::test_plain_two",
    "tests/test_timed.py::test_timed_marked",
    "tests/test_timed.py::test_timed_plain",
    "tests/test_whole.py::test_whole_one",
    "tests/test_whole.py::test_whole_two",
]
MARKED_FILES = ["tests/test_timed.py", "tests/test_whole.py"]


def _git(repo: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def _planted_repo(tmp_path: Path, *bodies: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    for directory in ("scripts", "src/probos", "tests"):
        (repo / directory).mkdir(parents=True)
    files = {
        ".gitignore": "/logs/\n__pycache__/\n*.py[cod]\n",
        "pyproject.toml": PYPROJECT,
        "src/probos/__init__.py": "ORIGIN = 'ad1391-serial-pass'\n",
    }
    for body in bodies:
        files.update(body)
    for relative, text in files.items():
        (repo / relative).write_text(text, encoding="utf-8")
    copied = ["scripts/_gate_pytest_plugin.py", "scripts/_gate_process_supervisor.py"]
    for relative in copied:
        shutil.copy2(REPO_ROOT / relative, repo / relative)
    _git(repo, "init", "-q")
    _git(repo, "add", "--", *files, *copied)
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-q",
        "-m",
        "serial pass fixture",
    )
    return repo


def _run_gate(
    gate: ModuleType, repo: Path, monkeypatch: pytest.MonkeyPatch, label: str, *, serial: bool
) -> tuple[int, Path, Path, dict[str, Any]]:
    """Run the full gate at two workers, with or without the flag: exit code, receipt path, manifest path, manifest."""
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    receipt = repo / "logs" / "gates" / f"{label}.receipt.json"
    flags = ["--serial-process-timing"] if serial else []
    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "2", "--label", label, "--receipt", str(receipt), *flags]
    )
    manifests = [
        path
        for path in (repo / "logs" / "gates").glob("*.json")
        if not path.name.endswith((".receipt.json", ".collection.json"))
    ]
    assert len(manifests) == 1, "the serial pass adds no file a manifest reader would take for a manifest"
    return exit_code, receipt, manifests[0], json.loads(manifests[0].read_text(encoding="utf-8"))


def _flag(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def _lines(path: Path) -> list[Any]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _serial_paths(manifest_path: Path) -> list[str]:
    """The run's own ``<stem>-serial*`` names, matched by prefix on the run's stem as the wrapper matches them
    (``_stray_serial_evidence``). A label may itself hold ``-serial``, so a glob would match the run's every file."""
    stem = manifest_path.name[: -len(".json")]
    return sorted(path.name for path in manifest_path.parent.iterdir() if path.name.startswith(f"{stem}-serial"))


def _not_run(reason: str, nodes: int, files: list[str]) -> dict[str, Any]:
    return {
        "version": 1,
        "marker": "process_timing",
        "ran": False,
        "reason": reason,
        "nodes": nodes,
        "files": files,
        "seconds": None,
        "exit_code": None,
        "junit_path": None,
        "failed_nodeids": None,
    }


def test_the_serial_pass_runs_the_marked_nodes_once_on_one_worker_after_the_parallel_run(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-green", serial=True)
    console = capsys.readouterr().out

    assert exit_code == 0, manifest["error"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == RECEIPT_KEYS and receipt["schema_version"] == 1
    assert receipt["junit"]["totals"]["tests"] == receipt["collection"]["totals"]["nodes"] == 6
    assert receipt["collection"]["totals"]["workers"] == 2
    assert receipt["manifest"]["sha256"] == gate._sha256_file(manifest_path)
    assert gate._parse_junit(repo / receipt["junit"]["path"]).tests == 6, "the receipt's report is the whole run"
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection) == COLLECTION_ARTIFACT_KEYS
    assert collection["executed_nodeids"] == collection["collected_nodeids"] == ALL_NODES
    counts = collection["worker_execution_counts"]
    assert counts["serial:gw0"] == 3 and sum(counts.values()) == 6

    serial = manifest["serial_pass"]
    assert {key: serial[key] for key in ("version", "marker", "ran", "reason", "nodes", "files", "exit_code")} == {
        "version": 1,
        "marker": "process_timing",
        "ran": True,
        "reason": None,
        "nodes": 3,
        "files": MARKED_FILES,
        "exit_code": 0,
    }
    assert serial["failed_nodeids"] == [] and serial["seconds"] > 0
    assert serial["junit_path"].replace("\\", "/").endswith("-serial.xml")
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full", "pytest-serial"]
    parallel, serial_command = manifest["phases"][1]["command"], manifest["phases"][2]["command"]
    assert parallel[4] == "tests/" and _flag(parallel, "-m") == "not process_timing" and _flag(parallel, "-n") == "2"
    assert serial_command[4:6] == MARKED_FILES and "tests/" not in serial_command
    assert _flag(serial_command, "-m") == "process_timing" and _flag(serial_command, "-n") == "1"

    stem = manifest_path.name[: -len(".json")]
    assert f"{stem}-serial.xml" in _serial_paths(manifest_path), "the prefix match sees the serial pass's own files"
    assert _lines(manifest_path.with_name(f"{stem}.passed.jsonl")) == ALL_NODES, "the record covers both runs"
    assert manifest_path.with_name(f"{stem}.failures.jsonl").read_text(encoding="utf-8") == ""
    assert manifest["failed_nodeids"] == []
    assert " | serial pass: 3 passed" in manifest["summary"]
    assert "SERIAL PASS: 3 process_timing node(s) in 2 file(s), exit 0," in console


def test_a_marked_node_that_fails_in_the_serial_pass_fails_the_gate_and_is_recorded(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED_RED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-red", serial=True)

    failing = ["tests/test_timed.py::test_timed_marked"]
    assert exit_code == 1 and not receipt_path.exists()
    assert manifest["pytest_exit_code"] == 1 and manifest["wrapper_exit_code"] == 1
    assert manifest["failed_nodeids"] == failing
    assert manifest["serial_pass"]["ran"] is True and manifest["serial_pass"]["exit_code"] == 1
    assert manifest["serial_pass"]["failed_nodeids"] == failing
    assert manifest["junit_totals"]["tests"] == 6 and manifest["junit_totals"]["failures"] == 1
    stem = manifest_path.name[: -len(".json")]
    assert [record["nodeid"] for record in _lines(manifest_path.with_name(f"{stem}.failures.jsonl"))] == failing


def test_a_red_parallel_run_skips_the_serial_pass_and_names_what_it_did_not_run(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN_RED, TIMED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "parallel-red", serial=True)

    assert exit_code == 1 and not receipt_path.exists()
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    assert manifest["serial_pass"] == _not_run("the parallel run did not pass", 3, MARKED_FILES)
    assert manifest["failed_nodeids"] == ["tests/test_plain.py::test_plain_two"]
    assert manifest["junit_totals"]["tests"] == 3, "the red run keeps its JUnit totals"
    assert "omitted" not in manifest["error"]
    assert _serial_paths(manifest_path) == []


def test_a_run_with_no_marked_node_has_no_serial_pass(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN)

    exit_code, receipt_path, _manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "nothing-marked", serial=True
    )

    assert exit_code == 0, manifest["error"]
    assert manifest["serial_pass"] == _not_run("no process_timing node was collected", 0, [])
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection["worker_execution_counts"]) == {"gw0", "gw1"}
    assert "serial pass" not in manifest["summary"]


def test_without_the_flag_the_gate_runs_todays_command_and_no_serial_pass(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED_PARALLEL)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-off", serial=False)
    console = capsys.readouterr().out

    assert exit_code == 0, manifest["error"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == RECEIPT_KEYS and receipt["schema_version"] == 1
    assert receipt["junit"]["totals"]["tests"] == receipt["collection"]["totals"]["nodes"] == 4
    assert manifest["command"][4] == "tests/" and "-m" not in manifest["command"], "today's command"
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    assert manifest["serial_pass"] == {
        **_not_run("not requested", 1, ["tests/test_timed.py"]),
        "failed_nodeids": [],
    }
    stem = manifest_path.name[: -len(".json")]
    gw0 = json.loads((manifest_path.with_name(f"{stem}.collection-workers") / "gw0.json").read_text(encoding="utf-8"))
    assert gw0["marked_nodeids"] == ["tests/test_timed.py::test_timed_marked"] and gw0["removed_nodeids"] == []
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection["worker_execution_counts"]) == {"gw0", "gw1"}
    assert _serial_paths(manifest_path) == [], "no serial artefact without the flag"
    assert "serial pass" not in manifest["summary"] and "SERIAL PASS" not in console


def test_without_the_flag_serial_evidence_beside_the_run_is_refused(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN)
    real_execute = gate._execute_phase

    def execute_then_plant(spec: Any, **kwargs: Any) -> int:
        exit_code = real_execute(spec, **kwargs)
        if spec.name == "pytest-full":
            junit = Path(next(part for part in spec.command if part.startswith("--junitxml="))[len("--junitxml=") :])
            junit.with_name(f"{junit.stem}-serial.xml").write_text("<testsuites />", encoding="utf-8")
        return exit_code

    monkeypatch.setattr(gate, "_execute_phase", execute_then_plant)

    exit_code, receipt_path, _manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-stray", serial=False)

    assert exit_code == 5 and not receipt_path.exists()
    assert manifest["pytest_exit_code"] == 0 and manifest["failed_nodeids"] == []
    assert "serial pass evidence exists but the serial pass was not requested" in manifest["error"]
    assert "-serial.xml" in manifest["error"]


@pytest.mark.parametrize(
    ("raised", "wrapper_exit", "phase_exit"),
    [(KeyboardInterrupt, 130, 130), (OSError, 5, 5)],
    ids=["interrupted", "faulted"],
)
def test_a_serial_pass_that_raises_leaves_its_block_and_no_controller_record(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raised: type[BaseException],
    wrapper_exit: int,
    phase_exit: int,
) -> None:
    # Review round 1, finding 1: the serial pass runs to its end, then the exception arrives through the real
    # phase recorder (_execute_phase records the phase with exit 130 or 5 and re-raises).
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)
    real_run = gate._run_streaming_command

    def run_then_raise(command: list[str], **kwargs: Any) -> int:
        exit_code = real_run(command, **kwargs)
        if any(part.startswith("--junitxml=") and part.endswith("-serial.xml") for part in command):
            raise raised("planted")
        return exit_code

    monkeypatch.setattr(gate, "_run_streaming_command", run_then_raise)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "serial-raised", serial=True
    )

    assert exit_code == wrapper_exit and not receipt_path.exists()
    assert manifest["interrupted"] is (raised is KeyboardInterrupt)
    assert manifest["pytest_exit_code"] == phase_exit
    assert [(phase["name"], phase["exit_code"]) for phase in manifest["phases"]] == [
        ("preflight", 0),
        ("pytest-full", 0),
        ("pytest-serial", phase_exit),
    ]
    assert manifest["serial_pass"] == _not_run("the serial pass did not complete", 3, MARKED_FILES)
    stem = manifest_path.name[: -len(".json")]
    for suffix in (".passed.jsonl", ".failures.jsonl"):
        record = manifest_path.with_name(f"{stem}{suffix}")
        assert not record.exists(), "the parallel run's record alone is not the run's"
    assert _lines(manifest_path.with_name(f"{stem}-serial.passed.jsonl")) == [
        "tests/test_timed.py::test_timed_marked",
        "tests/test_whole.py::test_whole_one",
        "tests/test_whole.py::test_whole_two",
    ], "the serial pass ran to its end before the exception"


@pytest.mark.parametrize(
    ("raised", "wrapper_exit", "error"),
    [(KeyboardInterrupt, 130, "Interrupted"), (OSError, 5, "OSError: planted")],
    ids=["interrupted", "faulted"],
)
def test_a_failing_record_removal_keeps_the_serial_pass_exception(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raised: type[BaseException],
    wrapper_exit: int,
    error: str,
) -> None:
    # AD-1391 S4b-R4 (#1968): removing the controller records is best-effort. An unlink that fails while the
    # serial pass's exception propagates must not replace that exception: the run keeps its exit code and its
    # error, tries both records and writes no receipt.
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)
    real_run = gate._run_streaming_command
    real_discard = gate._discard_controller_records
    attempts: list[int] = []

    def run_then_raise(command: list[str], **kwargs: Any) -> int:
        exit_code = real_run(command, **kwargs)
        if any(part.startswith("--junitxml=") and part.endswith("-serial.xml") for part in command):
            raise raised("planted")
        return exit_code

    def discard_with_a_failing_unlink(collection_dir: Path) -> None:
        with mock.patch.object(Path, "unlink", side_effect=OSError) as unlink:
            real_discard(collection_dir)
        attempts.append(unlink.call_count)

    monkeypatch.setattr(gate, "_run_streaming_command", run_then_raise)
    monkeypatch.setattr(gate, "_discard_controller_records", discard_with_a_failing_unlink)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "unlink-fails", serial=True
    )

    assert attempts == [2], "both records were tried, the second after the first unlink failed"
    assert exit_code == wrapper_exit and not receipt_path.exists()
    assert (manifest["wrapper_exit_code"], manifest["pytest_exit_code"]) == (wrapper_exit, wrapper_exit)
    assert manifest["interrupted"] is (raised is KeyboardInterrupt)
    assert manifest["error"] == error
    stem = manifest_path.name[: -len(".json")]
    assert manifest_path.with_name(f"{stem}.passed.jsonl").exists(), "a record it could not remove stays"


# ---------------------------------------------------------------------------
# The partition proof, on planted worker files
# ---------------------------------------------------------------------------

A1 = "tests/test_a.py::test_1"
A2 = "tests/test_a.py::test_2"
B3 = "tests/test_b.py::test_3"
C4 = "tests/test_c.py::test_4"
COLLECTED = [A1, A2, B3, C4]
MARKED = [A2, B3]


def _write_worker(
    gate: ModuleType,
    directory: Path,
    worker_id: str,
    *,
    collected: list[str],
    final: list[str],
    executed: list[str],
    marked: list[str],
) -> None:
    """A worker file as scripts/_gate_pytest_plugin.py writes it."""
    directory.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "schema_version": 1,
        "worker_id": worker_id,
        "exitstatus": 0,
        "collection_count": len(collected),
        "collection_sha256": gate._node_digest(collected),
        "final_count": len(final),
        "final_sha256": gate._node_digest(sorted(final)),
        "removed_nodeids": sorted(set(collected) - set(final)),
        "added_nodeids": sorted(set(final) - set(collected)),
        "executed_nodeids": sorted(executed),
        "marked_nodeids": marked,
    }
    if worker_id == "gw0":
        payload["collected_nodeids"] = collected
        payload["collected_files"] = sorted({node.split("::", 1)[0] for node in collected})
    (directory / f"{worker_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def _exit_log(path: Path, *workers: str, error: str | None = None) -> Path:
    path.write_text(
        "".join(json.dumps({"event": "down", "worker": worker, "error": error}) + "\n" for worker in workers),
        encoding="utf-8",
    )
    return path


def _spec() -> dict[str, Any]:
    """A valid two-run gate: gw0 and gw1 run A1 and C4; the serial pass collects files a and b and runs A2, B3."""
    return {
        "parallel": {
            "gw0": {"final": [A1, C4], "executed": [A1], "marked": list(MARKED)},
            "gw1": {"final": [A1, C4], "executed": [C4], "marked": list(MARKED)},
        },
        "serial": {"collected": [A1, A2, B3], "final": list(MARKED), "executed": list(MARKED), "marked": list(MARKED)},
        "requested": True,
        "serial_given": True,
        "serial_extra_worker": False,
        "serial_lost": False,
        "serial_junit": 2,
        "merged_junit": 4,
    }


def _totals(gate: ModuleType, tests: int) -> Any:
    return gate.JUnitTotals(tests=tests, failures=0, errors=0, skipped=0, time_seconds=0.1)


def _validate(
    gate: ModuleType,
    tmp_path: Path,
    spec: dict[str, Any],
    *,
    plant: Callable[[Path], object] | None = None,
) -> Any:
    parallel = tmp_path / "run.collection-workers"
    for worker_id, worker in spec["parallel"].items():
        _write_worker(gate, parallel, worker_id, collected=COLLECTED, **worker)
    serial_dir = tmp_path / "run-serial.collection-workers"
    _write_worker(gate, serial_dir, "gw0", **spec["serial"])
    if spec["serial_extra_worker"]:
        _write_worker(gate, serial_dir, "gw1", **spec["serial"])
    serial_log = _exit_log(
        tmp_path / "run-serial.workers.jsonl", "gw0", error="Not properly terminated" if spec["serial_lost"] else None
    )
    serial = (
        gate.SerialEvidence(
            collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=_totals(gate, spec["serial_junit"])
        )
        if spec["serial_given"]
        else None
    )
    worker_exit_log = _exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1")
    if plant is not None:
        plant(tmp_path)  # AD-1391 S4b-R3: break one evidence file of an otherwise valid run
    return gate._validate_collection_manifests(
        parallel,
        tmp_path / "run.collection.json",
        expected_workers=2,
        required_test_files=set(),
        junit_totals=_totals(gate, spec["merged_junit"]),
        worker_exit_log=worker_exit_log,
        serial=serial,
        serial_process_timing=spec["requested"],
    )


def test_the_partition_proof_accepts_exactly_once_across_the_two_runs(gate: ModuleType, tmp_path: Path) -> None:
    totals = _validate(gate, tmp_path, _spec())

    assert totals == gate.CollectionTotals(nodes=4, workers=2, sha256=gate._node_digest(COLLECTED), workers_lost=0)
    artifact = json.loads((tmp_path / "run.collection.json").read_text(encoding="utf-8"))
    assert artifact["executed_nodeids"] == COLLECTED
    assert artifact["worker_execution_counts"] == {"gw0": 1, "gw1": 1, "serial:gw0": 2}


def _each_parallel(spec: dict[str, Any], **changes: Any) -> None:
    for worker in spec["parallel"].values():
        worker.update(changes)


def _off(spec: dict[str, Any]) -> None:
    """The same run without the flag: nothing deselected, the marked nodes run in the parallel run, no serial pass."""
    spec.update(requested=False, serial_given=False)
    spec["parallel"]["gw0"].update(final=list(COLLECTED), executed=[A1, A2])
    spec["parallel"]["gw1"].update(final=list(COLLECTED), executed=[B3, C4])


def test_without_the_flag_the_partition_proof_is_todays_rule(gate: ModuleType, tmp_path: Path) -> None:
    spec = _spec()
    _off(spec)

    totals = _validate(gate, tmp_path, spec)

    assert totals == gate.CollectionTotals(nodes=4, workers=2, sha256=gate._node_digest(COLLECTED), workers_lost=0)
    artifact = json.loads((tmp_path / "run.collection.json").read_text(encoding="utf-8"))
    assert artifact["executed_nodeids"] == COLLECTED
    assert artifact["worker_execution_counts"] == {"gw0": 2, "gw1": 2}, "the workers name marks; nothing else changes"


# Each case breaks one premise, and the rule that names it must be the one that refuses (hard stop 3).
_REFUSALS: dict[str, tuple[Callable[[dict[str, Any]], None], str]] = {
    "no-serial-evidence": (lambda spec: spec.update(serial_given=False), "but no serial pass evidence was given"),
    "unmarked-removal": (
        lambda spec: _each_parallel(spec, final=[A1]),
        "forbids collection item changes: worker=gw0 removed=['tests/test_c.py::test_4']",
    ),
    "kept-marked": (
        lambda spec: _each_parallel(spec, final=[A1, A2, C4]),
        "kept_marked=['tests/test_a.py::test_2']",
    ),
    "workers-disagree-on-marks": (
        lambda spec: spec["parallel"]["gw1"].update(marked=[B3]),
        "pytest worker gw1 marked a different process_timing set",
    ),
    "marked-outside-collection": (
        lambda spec: _each_parallel(spec, marked=sorted([*MARKED, "tests/test_z.py::test_9"])),
        "marked process_timing nodes outside its collection: tests/test_z.py::test_9",
    ),
    "parallel-ran-a-marked-node": (
        lambda spec: spec["parallel"]["gw0"].update(executed=[A1, A2]),
        "pytest execution does not match protected collection",
    ),
    "serial-without-marks": (
        lambda spec: (
            _each_parallel(spec, final=list(COLLECTED), marked=[]),
            spec["parallel"]["gw0"].update(executed=[A1, A2]),
            spec["parallel"]["gw1"].update(executed=[B3, C4]),
        ),
        "serial pass evidence was given but no node is marked process_timing",
    ),
    "serial-two-workers": (lambda spec: spec.update(serial_extra_worker=True), "serial pass evidence has unexpected workers"),
    "serial-collected-other": (
        lambda spec: spec["serial"].update(collected=[A1, A2, B3, C4]),
        "serial pass collected a different node set from the marked files",
    ),
    "serial-selected-extra": (
        lambda spec: spec["serial"].update(final=[A1, A2, B3]),
        "serial pass selected nodes other than the process_timing nodes",
    ),
    "serial-ran-unmarked": (
        lambda spec: spec["serial"].update(executed=[A1, A2, B3]),
        "serial pass execution does not match the process_timing nodes",
    ),
    "serial-junit-short": (lambda spec: spec.update(serial_junit=1), "serial pass JUnit total does not match"),
    "serial-worker-lost": (lambda spec: spec.update(serial_lost=True), "serial pass lost its worker"),
    "merged-junit-short": (
        lambda spec: spec.update(merged_junit=3),
        "pytest JUnit total does not match protected collection",
    ),
    # Without the flag: the deselection the flag allows is refused by today's rule, and serial evidence is refused.
    "off-deselected-marked": (
        lambda spec: spec.update(requested=False, serial_given=False),
        "forbids collection item changes: worker=gw0 removed=['tests/test_a.py::test_2', 'tests/test_b.py::test_3']",
    ),
    "off-serial-evidence": (
        lambda spec: (_off(spec), spec.update(serial_given=True)),
        "serial pass evidence was given but the serial pass was not requested",
    ),
}


@pytest.mark.parametrize("case", sorted(_REFUSALS))
def test_the_partition_proof_refuses_each_broken_premise(gate: ModuleType, tmp_path: Path, case: str) -> None:
    breaks, message = _REFUSALS[case]
    spec = _spec()
    breaks(spec)

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, spec)

    assert message in str(refused.value), str(refused.value)


# AD-1391 S4b-R3 (#1968): worker evidence that cannot be decoded or parsed is refused as RuntimeError, never by
# the decoder's own exception. Each case: (the planted file, its bytes, the head of the refusal).
_TOO_DEEP = b"[" * 100_000 + b"\n"
_UNDECODABLE_LOG = b'{"event": "down", "worker": "gw0", "error": null}\n\xff\xfe\n'
_EVIDENCE_FAULTS: dict[str, tuple[str, bytes, str]] = {
    "worker-file-undecodable": (
        "run.collection-workers/gw1.json",
        b"\xff\xfe",
        "pytest collection evidence is unreadable",
    ),
    "worker-file-too-deep": ("run.collection-workers/gw1.json", _TOO_DEEP, "pytest collection evidence is unreadable"),
    "exit-log-undecodable": ("run.workers.jsonl", _UNDECODABLE_LOG, "pytest wrote no readable worker exit log"),
    "exit-log-too-deep": ("run.workers.jsonl", _TOO_DEEP, "worker exit log line 1 is not JSON"),
    "serial-exit-log-undecodable": (
        "run-serial.workers.jsonl",
        _UNDECODABLE_LOG,
        "pytest wrote no readable worker exit log",
    ),
}


@pytest.mark.parametrize("case", sorted(_EVIDENCE_FAULTS))
def test_undecodable_worker_evidence_is_refused_as_a_runtime_error(
    gate: ModuleType, tmp_path: Path, case: str
) -> None:
    relative, content, message = _EVIDENCE_FAULTS[case]

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, _spec(), plant=lambda root: (root / relative).write_bytes(content))

    assert str(refused.value).startswith(message), str(refused.value)
    assert Path(relative).name in str(refused.value)


@pytest.mark.parametrize(
    ("removed", "named"),
    [
        ([C4, A1], "removed=['tests/test_c.py::test_4', 'tests/test_a.py::test_1']"),
        (C4, "removed=tests/test_c.py::test_4"),
    ],
    ids=["as-written", "not-a-list"],
)
def test_without_the_flag_a_removal_is_refused_with_the_base_text(
    gate: ModuleType, tmp_path: Path, removed: Any, named: str
) -> None:
    # Review round 1, finding 4: the base's refusal (blob 062d5a55, :1384-1387) byte for byte, the removal named
    # as the worker wrote it, unsorted or not a list (property (0)).
    parallel = tmp_path / "run.collection-workers"
    for worker_id in ("gw0", "gw1"):
        _write_worker(
            gate, parallel, worker_id, collected=COLLECTED, final=[A1, A2, B3], executed=[], marked=list(MARKED)
        )
        worker_file = parallel / f"{worker_id}.json"
        payload = json.loads(worker_file.read_text(encoding="utf-8"))
        payload["removed_nodeids"] = removed
        worker_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(RuntimeError) as refused:
        gate._validate_collection_manifests(
            parallel,
            tmp_path / "run.collection.json",
            expected_workers=2,
            required_test_files=set(),
            junit_totals=_totals(gate, 3),
            worker_exit_log=_exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1"),
        )

    assert str(refused.value) == f"canonical gate forbids collection item changes: worker=gw0 {named} added=[]"


# ---------------------------------------------------------------------------
# The merges, the command, the marker and the summary
# ---------------------------------------------------------------------------


def _junit(path: Path, *cases: tuple[str, str | None]) -> Path:
    body = "".join(
        f'<testcase classname="tests.test_x" name="{name}" file="tests/test_x.py" time="0.1">'
        + (f"<{outcome} />" if outcome else "")
        + "</testcase>"
        for name, outcome in cases
    )
    failures = sum(1 for _, outcome in cases if outcome == "failure")
    skipped = sum(1 for _, outcome in cases if outcome == "skipped")
    path.write_text(
        f'<testsuites><testsuite name="pytest" tests="{len(cases)}" failures="{failures}" errors="0" '
        f'skipped="{skipped}" time="0.3">{body}</testsuite></testsuites>',
        encoding="utf-8",
    )
    return path


def test_the_serial_report_is_appended_to_the_parallel_report(gate: ModuleType, tmp_path: Path) -> None:
    parallel = _junit(tmp_path / "run.xml", ("test_a", None), ("test_b", "skipped"))
    serial = _junit(tmp_path / "run-serial.xml", ("test_c", "failure"))

    gate._merge_junit(parallel, serial)

    totals = gate._parse_junit(parallel)
    assert (totals.tests, totals.failures, totals.skipped) == (3, 1, 1)
    root = ET.parse(parallel).getroot()
    assert root.tag == "testsuites" and len(list(root)) == 2
    assert gate._parse_junit(serial).tests == 1, "the serial report stays as it was"


_PASSED_A = '"tests/test_a.py::test_1"'
_PASSED_B = '"tests/test_b.py::test_2"'
_PASSED_C = '"tests/test_c.py::test_3"'
_FAILED_A = '{"message": "boom", "nodeid": "tests/test_a.py::test_1", "when": "call"}'
_FAILED_C = '{"message": "late", "nodeid": "tests/test_c.py::test_3", "when": "call"}'
# (record kind, parallel file text or None, serial file text or None, merged lines or None for "no record").
# Each kind keeps only the lines the plugin writes for it (review round 1, finding 2).
_RECORDS: dict[str, tuple[str, str | None, str | None, list[str] | None]] = {
    "passed-both": (
        "passed",
        f"{_PASSED_B}\n{_PASSED_A}\n",
        f"{_PASSED_C}\n",
        [_PASSED_A, _PASSED_B, _PASSED_C],
    ),
    "failures-both": ("failures", f"{_FAILED_C}\n", f"{_FAILED_A}\n", [_FAILED_A, _FAILED_C]),
    "serial-missing": ("passed", f"{_PASSED_A}\n", None, None),
    "parallel-missing": ("passed", None, f"{_PASSED_C}\n", None),
    "serial-malformed": ("passed", f"{_PASSED_A}\n", '{"not": "a node"}\n', None),
    "passed-holds-a-failure": ("passed", f"{_PASSED_A}\n", f"{_FAILED_C}\n", None),
    "failures-holds-a-pass": ("failures", f"{_FAILED_A}\n", f"{_PASSED_C}\n", None),
    "failures-without-message": (
        "failures",
        f"{_FAILED_A}\n",
        '{"nodeid": "tests/test_c.py::test_3", "when": "call"}\n',
        None,
    ),
    "failures-with-a-null-message": (
        "failures",
        f"{_FAILED_A}\n",
        '{"message": null, "nodeid": "tests/test_c.py::test_3", "when": "call"}\n',
        None,
    ),
}


@pytest.mark.parametrize("case", sorted(_RECORDS))
def test_the_controller_records_merge_only_whole(gate: ModuleType, tmp_path: Path, case: str) -> None:
    kind, parallel_text, serial_text, merged = _RECORDS[case]
    primary, serial = tmp_path / f"run.{kind}.jsonl", tmp_path / f"run-serial.{kind}.jsonl"
    for path, text in ((primary, parallel_text), (serial, serial_text)):
        if text is not None:
            path.write_text(text, encoding="utf-8")

    gate._merge_controller_record(primary, serial)

    if merged is None:
        assert not primary.exists(), "a run with a missing or malformed half has no record"
    else:
        assert primary.read_text(encoding="utf-8").splitlines() == merged


def test_the_default_command_is_the_base_command(gate: ModuleType, tmp_path: Path) -> None:
    # The literal list _build_full_command returned before S3a (scripts/run_test_gate.py blob 062d5a55, :1178-1221,
    # with _PYTEST_CONFIG_OVERRIDES at :92-99): every caller without --serial-process-timing runs exactly this.
    junit = tmp_path / "run.xml"
    gate_root = json.dumps(str(tmp_path.resolve()))
    source_root = json.dumps(str((tmp_path / "src").resolve()))
    bootstrap = (
        "import sys, sysconfig\n"
        "from pathlib import Path\n"
        "trusted_roots = (Path(sys.base_prefix).resolve(), Path(sys.prefix).resolve())\n"
        "sys.path[:] = [entry for entry in sys.path if entry and any("
        "Path(entry).resolve().is_relative_to(root) for root in trusted_roots)]\n"
        "import pytest\n"
        "origin = Path(pytest.__file__).resolve()\n"
        "site_packages = Path(sysconfig.get_paths()['purelib']).resolve()\n"
        "print(f'pytest import: {origin}')\n"
        "if not origin.is_relative_to(site_packages):\n"
        "    print('pytest did not resolve from the selected interpreter site-packages', "
        "file=sys.stderr)\n"
        "    raise SystemExit(5)\n"
        f"sys.path[:0] = [{gate_root}, {source_root}]\n"
        "raise SystemExit(pytest.console_main())\n"
    )

    assert gate._build_full_command(repo_root=tmp_path, junit_path=junit, workers=12, distribution="loadfile") == [
        sys.executable,
        "-I",
        "-c",
        bootstrap,
        "tests/",
        "-q",
        "-p",
        "scripts._gate_pytest_plugin",
        "-n",
        "12",
        "--dist=loadfile",
        "--durations=50",
        f"--junitxml={junit}",
        "-o",
        "addopts=",
        "-o",
        "python_files=test_*.py *_test.py",
        "-o",
        "python_classes=Test*",
        "-o",
        "python_functions=test_*",
        "-o",
        "norecursedirs=",
        "-o",
        "junit_family=legacy",
    ]


def test_the_serial_command_targets_the_marked_files_on_one_worker(gate: ModuleType, tmp_path: Path) -> None:
    serial = gate._build_full_command(
        repo_root=tmp_path,
        junit_path=tmp_path / "run-serial.xml",
        workers=1,
        distribution="loadfile",
        marker_expression="process_timing",
        targets=["tests/test_b.py", "tests/test_a.py"],
    )

    assert serial[4:6] == ["tests/test_b.py", "tests/test_a.py"] and "tests/" not in serial
    assert _flag(serial, "-m") == "process_timing" and _flag(serial, "-n") == "1"
    assert f"--junitxml={tmp_path / 'run-serial.xml'}" in serial


def test_the_wrapper_and_the_plugin_name_the_registered_marker(gate: ModuleType) -> None:
    plugin = _load("ad1391_gate_pytest_plugin", PLUGIN)
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    names = [line.split(":", 1)[0].split("(", 1)[0].strip() for line in config["tool"]["pytest"]["ini_options"]["markers"]]

    assert gate._SERIAL_MARKER == plugin._SERIAL_MARKER == "process_timing"
    assert gate._SERIAL_MARKER in names


def test_the_summary_names_both_runs(gate: ModuleType) -> None:
    parallel = "= 3 passed in 1.00s =\n"
    serial = "= 1 passed in 0.50s =\n"

    assert gate._gate_summary(parallel) == "3 passed in 1.00s"
    assert gate._gate_summary(parallel + gate._SERIAL_LOG_MARKER + serial) == (
        "3 passed in 1.00s | serial pass: 1 passed in 0.50s"
    )
