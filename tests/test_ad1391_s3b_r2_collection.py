"""AD-1391 S3b-R2 (#1968): a selected gate passes tests/ and the gate plugin ignores what its targets do not need.

S3b passed the selected files to pytest as arguments in one ``@`` file. pytest collects the parent directory of each
file argument again, outside its collection cache, so each argument in tests/ cost a pass over about 2,000 entries:
about one second per file in one process, and 1,771 to 1,784 s per worker for A2's 559 files with 12 workers
(2026-12-08). A selected run now passes tests/ and names its targets file in PROBOS_GATE_TARGETS_PATH; the plugin's
pytest_ignore_collect keeps the listed files and the directories that hold them, and the proof refuses a selected run
whose collected files are not its targets. One real collection per form shows that both forms collect the same nodes.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
# A planted project: two targets (one in a subdirectory, one with a class), a test file beside them, a package with a
# test (as tests/benchmarks is) and a directory whose module raises on import, which no selected run may import.
PROJECT: dict[str, str] = {
    "pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n',
    "tests/__init__.py": "",
    "tests/conftest.py": "import pytest\n\n\n@pytest.fixture\ndef answer():\n    return 42\n",
    "tests/test_kept.py": (
        "def test_kept(answer):\n    assert answer == 42\n\n\n"
        "class TestKept:\n    def test_method(self):\n        assert True\n"
    ),
    "tests/test_dropped.py": "def test_dropped():\n    assert True\n",
    "tests/deep/__init__.py": "",
    "tests/deep/test_deep.py": (
        "import pytest\n\n\n@pytest.mark.parametrize('value', [1, 2])\ndef test_deep(value):\n    assert value\n"
    ),
    "tests/benchmarks/__init__.py": "",
    "tests/benchmarks/test_bench.py": "def test_bench():\n    assert True\n",
    "tests/research/test_unimported.py": (
        "raise RuntimeError('no selected run imports this file')\n\n\ndef test_never():\n    pass\n"
    ),
}
TARGETS = ("tests/deep/test_deep.py", "tests/test_kept.py")
EXPECTED_NODES = (
    "tests/deep/test_deep.py::test_deep[1]",
    "tests/deep/test_deep.py::test_deep[2]",
    "tests/test_kept.py::TestKept::test_method",
    "tests/test_kept.py::test_kept",
)
# case: (the path under the root, what the hook returns)
HOOK_CASES: dict[str, tuple[str, bool | None]] = {
    "a-target": ("tests/test_kept.py", None),
    "a-target-in-a-subdirectory": ("tests/deep/test_deep.py", None),
    "the-directory-holding-it": ("tests/deep", None),
    "tests": ("tests", None),
    "another-test-file": ("tests/test_dropped.py", True),
    "benchmarks": ("tests/benchmarks", True),
    "research": ("tests/research", True),
    # A package's __init__ is imported by its Package collector and a conftest loads with its directory
    # (_pytest/runner.py), not through this hook; neither matches python_files.
    "the-package-init": ("tests/__init__.py", True),
    "the-conftest": ("tests/conftest.py", True),
    "outside-tests": ("src", True),
}
TARGETS_FAULTS: dict[str, bytes | None] = {
    "missing": None,
    "empty": b"",
    "blank-lines": b"\n   \n\t\n",
    "not-utf-8": b"\xff\xfetests/test_kept.py\n",
}
COLLECTED = ("tests/test_a.py::test_a", "tests/test_b.py::test_b")
# case: (the targets of a selected run, or None for a full run; the refusal's detail, or None when the proof passes)
PROOF_CASES: dict[str, tuple[tuple[str, ...] | None, str | None]] = {
    "equal": (("tests/test_a.py", "tests/test_b.py"), None),
    "outside": (("tests/test_a.py",), "outside=['tests/test_b.py'] missing=[]"),
    "missing": (("tests/test_a.py", "tests/test_b.py", "tests/test_c.py"), "outside=[] missing=['tests/test_c.py']"),
    "full-run": (None, None),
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
    return _load("ad1391_s3b_r2_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture()
def plugin() -> ModuleType:
    """A fresh plugin module per test, so one test's targets never reach another."""
    return _load("ad1391_s3b_r2_gate_plugin", SCRIPTS / "_gate_pytest_plugin.py")


def _targets_file(directory: Path) -> Path:
    path = directory / "run-targets.txt"
    path.write_text("".join(f"{target}\n" for target in TARGETS), encoding="utf-8")
    return path


def _project(directory: Path) -> Path:
    project = directory / "project"
    for relative, text in PROJECT.items():
        path = project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (project / "scripts").mkdir()
    shutil.copy2(SCRIPTS / "_gate_pytest_plugin.py", project / "scripts" / "_gate_pytest_plugin.py")
    return project


def test_the_hook_collects_exactly_what_the_argument_file_collected(gate: ModuleType, tmp_path: Path) -> None:
    """One real collection per form over the planted project, through the wrapper's own census command and
    environment: the S3b form (the targets as one @ argument file) and the S3b-R2 form (tests/ with the targets file
    named to the plugin) collect the same node ids and files, and neither imports a file outside the targets."""
    project = _project(tmp_path)
    targets = _targets_file(tmp_path)
    censuses: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {}
    for form in ("argument-file", "ignore-hook"):
        census = tmp_path / f"{form}.collection.json"
        command = gate._build_census_command(repo_root=project)
        assert command[4] == "tests/", "premise: the census passes tests/"
        env = gate._census_subprocess_env(project, census)
        if form == "argument-file":
            command[4] = f"@{targets.resolve()}"
        else:
            env[gate._TARGETS_ENV] = str(targets.resolve())
        completed = subprocess.run(
            command, cwd=project, env=env, capture_output=True, text=True, timeout=300, check=False
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        censuses[form] = gate._read_census(census)
    assert censuses["argument-file"] == censuses["ignore-hook"] == (EXPECTED_NODES, TARGETS, "")


@pytest.mark.parametrize("case", sorted(HOOK_CASES))
def test_the_hook_keeps_the_targets_and_their_directories_and_ignores_the_rest(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relative, expected = HOOK_CASES[case]
    root = tmp_path / "root"
    monkeypatch.setenv(plugin._TARGETS_ENV, str(_targets_file(tmp_path)))
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    assert plugin.pytest_ignore_collect(collection_path=root / relative) is expected


def test_without_the_variable_the_hook_decides_nothing(
    plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    monkeypatch.setenv(plugin._TARGETS_ENV, str(_targets_file(tmp_path)))
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    assert plugin.pytest_ignore_collect(collection_path=root / "tests" / "test_dropped.py") is True, "premise"
    monkeypatch.delenv(plugin._TARGETS_ENV)
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    for relative in ("tests/test_dropped.py", "tests/benchmarks", "tests/test_kept.py", "src"):
        assert plugin.pytest_ignore_collect(collection_path=root / relative) is None, relative


@pytest.mark.parametrize("case", sorted(TARGETS_FAULTS))
def test_a_targets_file_that_is_unreadable_or_lists_nothing_stops_the_session(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "run-targets.txt"
    body = TARGETS_FAULTS[case]
    if body is not None:
        path.write_bytes(body)
    monkeypatch.setenv(plugin._TARGETS_ENV, str(path))
    with pytest.raises(pytest.UsageError, match=plugin._TARGETS_ENV):
        plugin.pytest_configure(SimpleNamespace(rootpath=tmp_path))


def _one_worker(gate: ModuleType, directory: Path, nodeids: list[str]) -> None:
    directory.mkdir()
    collected = sorted(nodeids)
    digest = gate._node_digest(collected)
    payload = {
        "schema_version": 1,
        "worker_id": "gw0",
        "exitstatus": 0,
        "collection_count": len(collected),
        "collection_sha256": digest,
        "final_count": len(collected),
        "final_sha256": digest,
        "removed_nodeids": [],
        "added_nodeids": [],
        "executed_nodeids": collected,
        "collected_nodeids": collected,
        "collected_files": sorted({nodeid.split("::", 1)[0] for nodeid in collected}),
    }
    (directory / "gw0.json").write_text(json.dumps(payload), encoding="utf-8")


@pytest.mark.parametrize("case", sorted(PROOF_CASES))
def test_the_proof_refuses_a_selected_collection_that_is_not_its_targets(
    case: str, gate: ModuleType, tmp_path: Path
) -> None:
    targets, refusal = PROOF_CASES[case]
    workers = tmp_path / "workers"
    _one_worker(gate, workers, list(COLLECTED))
    log = tmp_path / "run.workers.jsonl"
    log.write_text(json.dumps({"event": "down", "worker": "gw0", "error": None}) + "\n", encoding="utf-8")
    artefact = tmp_path / "run.collection.json"
    arguments: dict[str, Any] = {
        "expected_workers": 1,
        "required_test_files": set(),
        "junit_totals": gate.JUnitTotals(tests=len(COLLECTED), failures=0, errors=0, skipped=0, time_seconds=0.1),
        "worker_exit_log": log,
        "selected_targets": targets,
    }
    if refusal is None:
        totals = gate._validate_collection_manifests(workers, artefact, **arguments)
        assert totals.nodes == len(COLLECTED) and artefact.exists()
        return
    with pytest.raises(RuntimeError, match="does not equal its targets") as refused:
        gate._validate_collection_manifests(workers, artefact, **arguments)
    assert refusal in str(refused.value)
    assert not artefact.exists(), "a refused proof writes no artefact"


def test_only_a_selected_run_names_its_targets_file_to_pytest(
    gate: ModuleType, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    targets = tmp_path / "run-targets.txt"
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={})
    assert gate._run_targets_path(None, targets) is None
    assert gate._run_targets_path(fallback, targets) is None
    assert gate._run_targets_path(selected, targets) == targets
    assert gate._TARGETS_ENV == plugin._TARGETS_ENV == "PROBOS_GATE_TARGETS_PATH"
    monkeypatch.setenv(gate._TARGETS_ENV, "hostile")
    workers, log = tmp_path / "workers", tmp_path / "run.workers.jsonl"
    full = gate._pytest_subprocess_env(tmp_path, workers, worker_exit_log=log)
    assert gate._TARGETS_ENV not in full, "an inherited value never reaches a full run"
    assert gate._TARGETS_ENV not in gate._census_subprocess_env(tmp_path, tmp_path / "x-census.collection.json")
    run = gate._pytest_subprocess_env(tmp_path, workers, worker_exit_log=log, targets_path=targets)
    assert run[gate._TARGETS_ENV] == str(targets.resolve())
