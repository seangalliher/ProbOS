"""AD-1391 S3b (#1968): the selected gate, ``run_test_gate.py --select``, and every reader's refusal of its evidence.

A --select run reads the vouched test map, takes a --collect-only census of the tested tree and runs only the test
files scripts/select_tests.py relates to the change, or the full suite when it cannot. A selected run writes
``<name>.selected.receipt.json`` and marks its manifest and collection artefact with ``selection``; a fall-back
writes today's schema-1 receipt and a ``selection_fallback`` block, and counts toward #1967's watch. The real-run
tests drive the wrapper over a planted repository with a planted, vouched map in a temporary store, as
tests/test_ad1391_serial_pass.py does; nothing here reads or writes %LOCALAPPDATA%\\ProbOS-gate.
"""

from __future__ import annotations

import dataclasses
import hashlib
import importlib.metadata
import importlib.util
import inspect
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
COPIED = ("scripts/_gate_pytest_plugin.py", "scripts/_gate_process_supervisor.py")
BASE_REF = "main-base"
TESTS: dict[str, str] = {
    "tests/test_alpha.py": "from probos.s3b_alpha import double\n\n\ndef test_double():\n    assert double(2) == 4\n",
    "tests/test_beta.py": "from probos.s3b_beta import triple\n\n\ndef test_triple():\n    assert triple(2) == 6\n",
    "tests/test_config.py": "def test_config_smoke():\n    assert True\n",
    "tests/test_events.py": "def test_events_smoke():\n    assert True\n",
    "tests/test_gamma.py": "def test_gamma():\n    assert True\n",
    "tests/test_delta.py": "def test_delta():\n    assert True\n",
    "tests/test_epsilon.py": "def test_epsilon():\n    assert True\n",
    "tests/test_zeta.py": "def test_zeta():\n    assert True\n",
}
BASE: dict[str, str] = {
    ".gitignore": "/logs/\n__pycache__/\n*.py[cod]\n",
    "pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n',
    "docs/development/seams/p0.yaml": "seams: []\n",
    "src/probos/__init__.py": "ORIGIN = 'ad1391-s3b'\n",
    "src/probos/s3b_alpha.py": "def double(value):\n    return value * 2\n",
    "src/probos/s3b_beta.py": "def triple(value):\n    return value * 3\n",
    **TESTS,
}
# The measured file each test ran at the capture; every other test ran only the package's __init__.
COVERED = {"tests/test_alpha.py": "src/probos/s3b_alpha.py", "tests/test_beta.py": "src/probos/s3b_beta.py"}
MEASURED = ["src/probos/__init__.py", "src/probos/s3b_alpha.py", "src/probos/s3b_beta.py"]
ALPHA_COMMENT = {"src/probos/s3b_alpha.py": "def double(value):\n    # an S3b planted change\n    return value * 2\n"}
ALPHA_RED = {"src/probos/s3b_alpha.py": "def double(value):\n    return value * 3\n"}
PYPROJECT_CHANGE = {"pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n# an S3b planted change\n'}
# The change to s3b_alpha.py selects its map test (and its one importer, the same file) and the smoke set.
SELECTED = ["tests/test_alpha.py", "tests/test_config.py", "tests/test_events.py"]
CENSUS_THEN_EXIT_4 = (
    "import json, os\n"
    "with open(os.environ['PROBOS_GATE_CENSUS_PATH'], 'w', encoding='utf-8') as handle:\n"
    "    json.dump({'schema_version': 1, 'exitstatus': 0, 'collected_nodeids': ['tests/test_alpha.py::test_double'],"
    " 'collected_files': ['tests/test_alpha.py']}, handle)\n"
    "raise SystemExit(4)\n"
)


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module", autouse=True)
def hermetic_git(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Every git these tests and the wrapper start reads empty global and system configuration."""
    folder = tmp_path_factory.mktemp("gitconfig")
    for name in ("global", "system"):
        (folder / name).write_bytes(b"")
    with pytest.MonkeyPatch.context() as patch:
        for key in [key for key in os.environ if key.startswith("GIT_")]:
            patch.delenv(key)
        patch.setenv("GIT_CONFIG_GLOBAL", str(folder / "global"))
        patch.setenv("GIT_CONFIG_SYSTEM", str(folder / "system"))
        yield


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    return _load("ad1391_s3b_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture(scope="module")
def selector(gate: ModuleType) -> ModuleType:
    """The selector module the wrapper itself loads, so a test that patches it patches the wrapper's."""
    return gate._load_selector()


@pytest.fixture(scope="module")
def flake() -> ModuleType:
    return _load("ad1391_s3b_gate_flake_record", SCRIPTS / "gate_flake_record.py")


@pytest.fixture(scope="module")
def testmap_store() -> ModuleType:
    return _load("ad1391_s3b_testmap_store", SCRIPTS / "testmap_store.py")


@pytest.fixture()
def plugin() -> ModuleType:
    return _load("ad1391_s3b_gate_plugin", SCRIPTS / "_gate_pytest_plugin.py")


def _git(repo: Path, *arguments: str) -> str:
    completed = subprocess.run(
        [
            "git", "-c", "user.name=ProbOS Tests", "-c", "user.email=tests@probos.invalid",
            "-c", "commit.gpgsign=false", *arguments,
        ],
        cwd=repo, check=True, capture_output=True, text=True,
    )
    return completed.stdout.strip()


def _write(repo: Path, files: dict[str, str]) -> None:
    for relative, text in files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _commit(repo: Path, files: dict[str, str], message: str) -> str:
    _write(repo, files)
    _git(repo, "add", "--", *files)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _context(test_file: str) -> str:
    function = TESTS[test_file].split("def ", 1)[1].split("(", 1)[0]
    return f"{test_file[: -len('.py')].replace('/', '.')}.{function}"


def _map(selector: ModuleType, commit: str, tree: str) -> dict[str, Any]:
    return {
        "schema_version": selector.SCHEMA_VERSION,
        "selector_version": selector.SELECTOR_VERSION,
        "map_version": selector.MAP_VERSION,
        "base_commit": commit,
        "base_tree": tree,
        "contexts": {_context(name): [COVERED.get(name, "src/probos/__init__.py")] for name in TESTS},
        "measured_files": MEASURED,
        "uncontexted_tests": [],
        "data_readers": {},
        "data_readers_cover_children": True,
        "data_doubt": [],
    }


@dataclasses.dataclass(frozen=True)
class Planted:
    repo: Path
    store: Path
    base: str
    diff_base: str
    head: str


def _planted(
    root: Path,
    selector: ModuleType,
    testmap_store: ModuleType,
    *,
    work: dict[str, str],
    on_base_ref: dict[str, str] | None = None,
    vouch_age: timedelta | None = timedelta(0),
) -> Planted:
    """A repository whose map is captured on its first commit; ``on_base_ref`` lands on the base ref after the
    capture, and ``work`` is the change under test. ``vouch_age`` None leaves the store empty."""
    repo = root / "repo"
    (repo / "scripts").mkdir(parents=True)
    _git(repo, "init", "-q")
    _write(repo, BASE)
    for relative in COPIED:
        shutil.copy2(REPO_ROOT / relative, repo / relative)
    _git(repo, "add", "--", *BASE, *COPIED)
    _git(repo, "commit", "-q", "-m", "base")
    base = _git(repo, "rev-parse", "HEAD")
    diff_base = _commit(repo, on_base_ref, "merged after the capture") if on_base_ref else base
    _git(repo, "branch", BASE_REF)
    head = _commit(repo, work, "the change")
    store = root / "store"
    if vouch_age is not None:
        tree = _git(repo, "rev-parse", f"{base}^{{tree}}")
        source = root / "map.json"
        source.write_text(json.dumps(_map(selector, base, tree)), encoding="utf-8")
        receipt = root / "vouched.receipt.json"
        receipt.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "status": {"wrapper_exit_code": 0, "pytest_exit_code": 0, "preflight_only": False},
                    "tree": {"head": base, "head_tree": tree},
                }
            ),
            encoding="utf-8",
        )
        testmap_store.publish(
            store, map_source=source, commit=base, tree=tree, receipt=receipt,
            now=datetime.now(timezone.utc) - vouch_age,
        )
    return Planted(repo=repo, store=store, base=base, diff_base=diff_base, head=head)


@dataclasses.dataclass(frozen=True)
class GateRun:
    code: int
    manifest: dict[str, Any]
    manifest_path: Path
    receipt: Path
    selected_receipt: Path
    gates: Path
    planted: Planted


def _run(
    gate: ModuleType, planted: Planted, patch: pytest.MonkeyPatch, label: str, *, select: bool = True
) -> GateRun:
    """Run the full gate at two workers over the planted repository, with or without --select."""
    patch.setattr(gate, "_running_pytest_processes", lambda: [])
    patch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    gates = planted.repo / "logs" / "gates"
    receipt = gates / f"{label}.receipt.json"
    flags = ["--select", "--map-store", str(planted.store), "--base-ref", BASE_REF] if select else []
    code = gate.main(
        ["--repo-root", str(planted.repo), "--workers", "2", "--label", label, "--receipt", str(receipt), *flags]
    )
    manifests = [
        path for path in gates.glob("*.json") if not path.name.endswith((".receipt.json", ".collection.json"))
    ]
    assert len(manifests) == 1, [path.name for path in manifests]
    return GateRun(
        code=code,
        manifest=json.loads(manifests[0].read_text(encoding="utf-8")),
        manifest_path=manifests[0],
        receipt=receipt,
        selected_receipt=gates / f"{label}.selected.receipt.json",
        gates=gates,
        planted=planted,
    )


def _junit_files(run: GateRun) -> set[str]:
    root = ET.parse(run.planted.repo / run.manifest["junit_path"]).getroot()
    return {case.attrib["file"].replace("\\", "/") for case in root.iter("testcase")}


def _phases(run: GateRun) -> list[str]:
    return [phase["name"] for phase in run.manifest["phases"]]


# ---------------------------------------------------------------------------
# A selected run, end to end (one real run, read by three tests)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def selected_run(
    hermetic_git: None,
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path_factory: pytest.TempPathFactory,
) -> GateRun:
    planted = _planted(tmp_path_factory.mktemp("selected"), selector, testmap_store, work=ALPHA_COMMENT)
    with pytest.MonkeyPatch.context() as patch:
        return _run(gate, planted, patch, "s3b-selected")


def test_a_one_module_change_selects_its_map_tests_and_the_smoke_set(selected_run: GateRun) -> None:
    run = selected_run
    assert run.code == 0, run.manifest["error"]
    assert "selection_fallback" not in run.manifest
    selection = run.manifest["selection"]
    assert selection["kind"] == "selected" and selection["targets"] == SELECTED
    assert selection["changed_paths"] == ["src/probos/s3b_alpha.py"]
    assert (selection["base_ref"], selection["diff_base"], selection["map_base_commit"]) == (
        BASE_REF, run.planted.diff_base, run.planted.base
    )
    assert (selection["full_node_count"], selection["collected_file_count"]) == (len(TESTS), len(TESTS))
    assert _junit_files(run) == set(SELECTED), "only the selected files ran"
    assert _phases(run) == ["preflight", "pytest-collect", "pytest-full"]
    # AD-1391 S3b-R2 (#1968): the run passes tests/ and the plugin keeps only the files its targets file lists.
    assert run.manifest["command"][4] == "tests/"
    assert not any(token.startswith("@") for token in run.manifest["command"])
    junit = run.planted.repo / run.manifest["junit_path"]
    targets = junit.with_name(f"{junit.stem}-targets.txt")
    assert targets.read_text(encoding="utf-8").splitlines() == SELECTED


def test_a_selected_run_writes_a_selected_receipt_and_marks_its_evidence(selected_run: GateRun) -> None:
    run = selected_run
    assert not run.receipt.exists(), "a selected run never writes the full receipt's name"
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert "schema_version" not in receipt and receipt["receipt_kind"] == "selected"
    assert receipt["selection"] == run.manifest["selection"]
    assert receipt["tree"]["head"] == run.planted.head
    assert receipt["manifest"]["sha256"] == hashlib.sha256(run.manifest_path.read_bytes()).hexdigest()
    assert receipt["collection"]["totals"]["nodes"] == len(SELECTED)
    artefact = json.loads((run.planted.repo / run.manifest["collection_path"]).read_text(encoding="utf-8"))
    assert artefact["schema_version"] == 1 and artefact["collection_count"] == len(SELECTED)
    assert artefact["selection"]["kind"] == "selected" and artefact["selection"]["full_node_count"] == len(TESTS)


def test_a_selected_run_records_each_workers_collection_seconds(selected_run: GateRun, gate: ModuleType) -> None:
    """AD-1391 S3b-R3 (#1968): the record holds each worker's collection seconds and the versions behind them; the
    manifest's block is what _run_collection computes from the run's own worker files, and the receipt carries it."""
    run = selected_run
    assert run.code == 0, run.manifest["error"]
    block = run.manifest["selection"]["run_collection"]
    assert (block["pytest"], block["xdist"]) == (
        importlib.metadata.version("pytest"),
        importlib.metadata.version("pytest-xdist"),
    )
    assert block["error"] is None
    seconds = block["worker_collection_seconds"]
    assert sorted(seconds) == ["gw0", "gw1"]
    assert all(isinstance(value, float) and value >= 0.0 for value in seconds.values()), seconds
    junit = run.planted.repo / run.manifest["junit_path"]
    assert gate._run_collection(junit.with_suffix(".collection-workers"), expected_workers=2) == block
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert receipt["selection"]["run_collection"] == block
    artefact = json.loads((run.planted.repo / run.manifest["collection_path"]).read_text(encoding="utf-8"))
    assert "run_collection" not in artefact["selection"], "the collection artefact keeps its keys"


def test_every_full_reader_refuses_the_selected_runs_evidence(
    selected_run: GateRun,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
) -> None:
    run = selected_run
    durations = _load("ad1391_s3b_gen_file_durations", SCRIPTS / "gen_file_durations.py")
    collection = run.planted.repo / run.manifest["collection_path"]
    assert flake.load_run(run.manifest_path) is None, "a selected run never counts toward the record or the watch"
    assert flake.manifest_paths(run.gates) == [run.manifest_path], "the receipt and both artefacts are not manifests"
    nodes, errors = selector.load_collection(collection)
    assert nodes == () and "selected gate" in errors[0]
    with pytest.raises(durations.DurationRefusal, match="selected gate"):
        durations.collected_node_ids(collection)
    head_tree = _git(run.planted.repo, "rev-parse", "HEAD^{tree}")
    assert selector.receipt_problems(run.selected_receipt, commit=run.planted.head, tree=head_tree) == [
        f"{run.selected_receipt}: not a schema-1 full-gate receipt"
    ]
    base_tree = _git(run.planted.repo, "rev-parse", f"{run.planted.base}^{{tree}}")
    source = tmp_path / "map.json"
    source.write_text(json.dumps(_map(selector, run.planted.base, base_tree)), encoding="utf-8")
    with pytest.raises(ValueError, match="not a schema-1 full-gate receipt"):
        testmap_store.publish(
            tmp_path / "store", map_source=source, commit=run.planted.base, tree=base_tree,
            receipt=run.selected_receipt, now=datetime.now(timezone.utc),
        )


# ---------------------------------------------------------------------------
# Every fall-back is the full suite with today's receipt, and counts
# ---------------------------------------------------------------------------

# case: (the reason the manifest records, whether the census ran)
FALLBACKS: dict[str, tuple[str, bool]] = {
    "map-missing": ("map-missing", False),
    "vouch-too-old": ("map-missing", False),
    "map-stale": ("map-stale", True),
    "blast-radius": ("blast-radius", True),
    "collection-failed": ("collection-failed", True),
    "collection-exit": ("collection-failed", True),
    "selector-error": ("selector-error", True),
    "selection-empty": ("selection-empty", True),
    "selection-too-wide": ("selection-too-wide", True),
}


def _arrange(
    case: str,
    root: Path,
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> Planted:
    if case == "map-missing":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, vouch_age=None)
    if case == "vouch-too-old":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, vouch_age=timedelta(hours=29))
    if case == "map-stale":
        return _planted(root, selector, testmap_store, work=ALPHA_COMMENT, on_base_ref=PYPROJECT_CHANGE)
    if case == "blast-radius":
        return _planted(root, selector, testmap_store, work=PYPROJECT_CHANGE)
    planted = _planted(root, selector, testmap_store, work=ALPHA_COMMENT)
    if case == "collection-failed":
        census_env = gate._census_subprocess_env
        monkeypatch.setattr(
            gate,
            "_census_subprocess_env",
            lambda repo_root, path: census_env(repo_root, path.with_name("elsewhere.collection.json")),
        )
    elif case == "collection-exit":
        monkeypatch.setattr(
            gate, "_build_census_command", lambda *, repo_root: [sys.executable, "-c", CENSUS_THEN_EXIT_4]
        )
    elif case == "selector-error":
        def broken(**_kwargs: Any) -> Any:
            raise RuntimeError("a planted selector fault")

        monkeypatch.setattr(selector, "select", broken)
    elif case == "selection-empty":
        def empty(**kwargs: Any) -> Any:
            return selector.SelectionResult(
                verdict="selected", reasons=(), details=(), nodes=(), full_nodes=tuple(kwargs["full_nodes"])
            )

        monkeypatch.setattr(selector, "select", empty)
    elif case == "selection-too-wide":
        monkeypatch.setattr(gate, "_SELECTED_FILE_SHARE_PERCENT", 10)
    return planted


@pytest.mark.parametrize("case", sorted(FALLBACKS))
def test_each_fall_back_runs_the_full_suite_and_writes_a_counted_schema_1_receipt(
    case: str,
    gate: ModuleType,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    reason, census = FALLBACKS[case]
    planted = _arrange(case, tmp_path, gate, selector, testmap_store, monkeypatch)
    run = _run(gate, planted, monkeypatch, f"s3b-{case}")
    assert run.code == 0, run.manifest["error"]
    assert "selection" not in run.manifest, "a fall-back never carries the key the flake record excludes on"
    fallback = run.manifest["selection_fallback"]
    assert reason in fallback["reasons"] and fallback["details"], fallback
    # AD-1391 S3b-R3 (#1968): a fall-back records the collection seconds of its full run's workers. Its schema-1
    # receipt carries no selection (below), so the block is in the manifest only.
    collection = fallback["run_collection"]
    assert collection["error"] is None and sorted(collection["worker_collection_seconds"]) == ["gw0", "gw1"]
    assert all(value >= 0.0 for value in collection["worker_collection_seconds"].values()), collection
    receipt = json.loads(run.receipt.read_text(encoding="utf-8"))
    assert receipt["schema_version"] == 1 and "receipt_kind" not in receipt and "selection" not in receipt
    assert not run.selected_receipt.exists()
    assert run.manifest["command"][4] == "tests/"
    assert not any(token.startswith("@") for token in run.manifest["command"])
    assert _junit_files(run) == set(TESTS), "the full suite ran"
    assert ("pytest-collect" in _phases(run)) is census
    counted = flake.load_run(run.manifest_path)
    assert counted is not None and counted.green, "a fall-back is a full run: it counts"
    assert "SELECTION (AD-1391 S3b): the full suite (fall-back: " in capsys.readouterr().out


def test_a_red_selected_run_writes_no_receipt_and_never_counts(
    gate: ModuleType,
    selector: ModuleType,
    flake: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_RED)
    run = _run(gate, planted, monkeypatch, "s3b-red")
    assert run.code == 1
    assert run.manifest["selection"]["targets"] == SELECTED
    assert run.manifest["failed_nodeids"] == ["tests/test_alpha.py::test_double"]
    assert run.manifest["selection"]["run_collection"] is None, "a red run's worker files were never validated"
    assert not run.receipt.exists() and not run.selected_receipt.exists()
    assert flake.load_run(run.manifest_path) is None, "a red selected run never pairs in the record"


def test_a_selected_run_whose_collection_is_not_its_targets_is_refused(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AD-1391 S3b-R2 (#1968): the run's plugin is not told the targets, so every worker collects the whole suite."""
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)
    pytest_env = gate._pytest_subprocess_env

    def unfiltered(
        repo_root: Path, collection_dir: Path, *, worker_exit_log: Path, targets_path: Path | None = None
    ) -> dict[str, str]:
        return pytest_env(repo_root, collection_dir, worker_exit_log=worker_exit_log)

    monkeypatch.setattr(gate, "_pytest_subprocess_env", unfiltered)
    run = _run(gate, planted, monkeypatch, "s3b-r2-unfiltered")
    assert run.code == 5
    assert "a selected run's collection does not equal its targets" in run.manifest["error"]
    assert run.manifest["selection"]["run_collection"] is None, "the proof refused the run"
    assert _junit_files(run) == set(TESTS), "premise: without the variable the run collected every test file"
    assert not run.receipt.exists() and not run.selected_receipt.exists()


def test_a_fault_while_adding_the_record_leaves_the_run_its_manifest_and_receipt(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AD-1391 S3b-R3 (#1968): the record is report-only. A fault in adding it to the plan costs a passing run
    neither its exit code, its manifest nor its selected receipt; the record is left as it was."""
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)
    replace = gate.replace
    faults: list[str] = []

    def broken(plan: Any, **changes: Any) -> Any:
        if isinstance(plan, gate.SelectionPlan) and gate._RUN_COLLECTION_KEY in changes.get("record", {}):
            faults.append("planted")
            raise RuntimeError("a planted fault")
        return replace(plan, **changes)

    monkeypatch.setattr(gate, "replace", broken)
    run = _run(gate, planted, monkeypatch, "s3b-r3-fault")
    assert faults == ["planted"], "premise: the run reached the assembly and the fault fired once"
    assert run.code == 0, run.manifest["error"]
    assert run.manifest["selection"]["targets"] == SELECTED
    assert "run_collection" not in run.manifest["selection"]
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert receipt["selection"] == run.manifest["selection"]


def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)

    def refuse() -> ModuleType:
        raise AssertionError("a run without --select loaded the selector")

    monkeypatch.setattr(gate, "_load_selector", refuse)
    run = _run(gate, planted, monkeypatch, "s3b-off", select=False)
    assert run.code == 0, run.manifest["error"]
    assert set(run.manifest) == {field.name for field in dataclasses.fields(gate.GateResult)}
    assert _phases(run) == ["preflight", "pytest-full"]
    assert run.manifest["command"][4] == "tests/"
    assert json.loads(run.receipt.read_text(encoding="utf-8"))["schema_version"] == 1
    assert _junit_files(run) == set(TESTS)
    assert not list(run.gates.glob("*-census*")) and not list(run.gates.glob("*-targets*"))


# ---------------------------------------------------------------------------
# The flake record reads the key's presence
# ---------------------------------------------------------------------------


def _flake_manifest(gates: Path, name: str, **extra: Any) -> Path:
    payload = {
        "label": "s3b", "started_at": "2026-12-03T00:00:00+00:00", "wrapper_exit_code": 0, "preflight_only": False,
        "snapshot_before": {"head": "c" * 40}, "command": ["python", "-n", "2"], "failed_nodeids": [],
        "tested_tree": "a" * 40, **extra,
    }
    gates.mkdir(parents=True, exist_ok=True)
    path = gates / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "value",
    [{}, {"kind": "selected"}, None, 0, "", False, []],
    ids=["empty-object", "object", "null", "zero", "empty-string", "false", "empty-list"],
)
def test_the_flake_record_excludes_a_selected_manifest_whatever_the_key_holds(
    flake: ModuleType, tmp_path: Path, value: Any
) -> None:
    assert flake.load_run(_flake_manifest(tmp_path, "selected", selection=value)) is None


def test_a_fall_back_manifest_counts_toward_the_flake_record(flake: ModuleType, tmp_path: Path) -> None:
    run = flake.load_run(_flake_manifest(tmp_path, "fallback", selection_fallback={"reasons": ["map-missing"]}))
    assert run is not None and run.tested_tree == "a" * 40 and run.green


# ---------------------------------------------------------------------------
# The wrapper's arguments
# ---------------------------------------------------------------------------

REFUSALS: dict[str, tuple[list[str], str]] = {
    "serial": (["--select", "--serial-process-timing"], "--serial-process-timing"),
    "preflight-only": (["--select", "--preflight-only"], "--preflight-only"),
    "map-store-alone": (["--map-store", "store"], "require --select"),
    "base-ref-alone": (["--base-ref", "main"], "require --select"),
    "receipt-name": (["--select", "--receipt", "logs/gates/x.json"], "--receipt named"),
    "selected-receipt-name": (["--select", "--receipt", "logs/gates/x.selected.receipt.json"], "--receipt named"),
    "selected-receipt-exists": (["--select", "--receipt", "logs/gates/x.receipt.json"], "Selected receipt already"),
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_the_wrapper_refuses_select_with_an_incompatible_option(case: str, gate: ModuleType, tmp_path: Path) -> None:
    arguments, message = REFUSALS[case]
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "empty")
    gates = repo / "logs" / "gates"
    planted = ["x.selected.receipt.json"] if case == "selected-receipt-exists" else []
    for name in planted:
        gates.mkdir(parents=True, exist_ok=True)
        (gates / name).write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit) as refused:
        gate.main(["--repo-root", str(repo), *arguments])
    assert message in str(refused.value)
    left = sorted(path.name for path in gates.glob("*")) if gates.is_dir() else []
    assert left == planted, "a refusal writes no artefact"


# ---------------------------------------------------------------------------
# The census: the plugin's writer and the wrapper's reader
# ---------------------------------------------------------------------------

# case: (collect-only, the census path set, a worker, written)
CENSUS_CASES: dict[str, tuple[bool, bool, bool, bool]] = {
    "controller": (True, True, False, True),
    "worker": (True, True, True, False),
    "not-collect-only": (False, True, False, False),
    "no-path": (True, False, False, False),
}


@pytest.mark.parametrize("case", sorted(CENSUS_CASES))
def test_the_census_is_written_only_by_a_collect_only_controller_asked_for_it(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect_only, asked, worker, written = CENSUS_CASES[case]
    target = tmp_path / "census.collection.json"
    monkeypatch.delenv("PROBOS_GATE_COLLECTION_DIR", raising=False)
    if asked:
        monkeypatch.setenv(plugin._CENSUS_ENV, str(target))
    else:
        monkeypatch.delenv(plugin._CENSUS_ENV, raising=False)
    nodes = ("tests/test_a.py::test_a", "tests/test_b.py::test_b")
    monkeypatch.setattr(plugin, "_COLLECTION_NODES", nodes)
    monkeypatch.setattr(plugin, "_COLLECTION_FILES", ("tests/test_a.py", "tests/test_b.py"))
    config = SimpleNamespace(getoption=lambda name: collect_only if name == "collectonly" else None)
    if worker:
        config.workerinput = {"workerid": "gw0"}
    plugin.pytest_sessionfinish(SimpleNamespace(config=config), 0)
    if not written:
        assert not target.exists()
        return
    assert json.loads(target.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "exitstatus": 0,
        "collected_nodeids": list(nodes),
        "collected_files": ["tests/test_a.py", "tests/test_b.py"],
    }


def test_a_census_fault_leaves_no_file(plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "missing-directory" / "census.collection.json"
    monkeypatch.setenv(plugin._CENSUS_ENV, str(target))
    monkeypatch.delenv("PROBOS_GATE_COLLECTION_DIR", raising=False)
    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace(getoption=lambda name: True)), 0)
    assert not target.parent.exists()


VALID_CENSUS: dict[str, Any] = {
    "schema_version": 1,
    "exitstatus": 0,
    "collected_nodeids": ["tests/test_a.py::test_a", "tests/test_b.py::test_b"],
    "collected_files": ["tests/test_b.py", "tests\\test_a.py"],
}
CENSUS_FAULTS: dict[str, Any] = {
    "missing": None,
    "not-json": "{",
    "not-an-object": [],
    "schema-2": {**VALID_CENSUS, "schema_version": 2},
    "schema-true": {**VALID_CENSUS, "schema_version": True},
    "exit-2": {**VALID_CENSUS, "exitstatus": 2},
    "unsorted": {**VALID_CENSUS, "collected_nodeids": ["tests/test_b.py::test_b", "tests/test_a.py::test_a"]},
    "duplicate": {**VALID_CENSUS, "collected_nodeids": ["tests/test_a.py::test_a", "tests/test_a.py::test_a"]},
    "no-nodes": {**VALID_CENSUS, "collected_nodeids": []},
    "non-string-node": {**VALID_CENSUS, "collected_nodeids": [1]},
    "no-files": {**VALID_CENSUS, "collected_files": []},
}


@pytest.mark.parametrize("case", ["valid", *sorted(CENSUS_FAULTS)])
def test_read_census_accepts_only_a_clean_schema_1_census(case: str, gate: ModuleType, tmp_path: Path) -> None:
    path = tmp_path / "census.collection.json"
    body = VALID_CENSUS if case == "valid" else CENSUS_FAULTS[case]
    if body is not None:
        path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
    nodes, files, problem = gate._read_census(path)
    if case == "valid":
        assert (nodes, files, problem) == (
            ("tests/test_a.py::test_a", "tests/test_b.py::test_b"), ("tests/test_a.py", "tests/test_b.py"), ""
        )
    else:
        assert (nodes, files) == ((), ()) and problem


# ---------------------------------------------------------------------------
# Small rules, pinned
# ---------------------------------------------------------------------------


def test_the_selection_share_rule_counts_files_without_rounding(gate: ModuleType) -> None:
    assert gate._SELECTED_FILE_SHARE_PERCENT == 60
    cases = [(0, 8), (3, 5), (60, 100), (61, 100), (1, 1)]
    assert [gate._too_wide(selected, collected) for selected, collected in cases] == [False, False, False, True, True]


def test_the_s3b_names_agree_with_the_selector_and_the_plugin(
    gate: ModuleType, selector: ModuleType, plugin: ModuleType
) -> None:
    assert set(gate._GATE_FALLBACK_REASONS).isdisjoint(selector.FAIL_BROAD_RULES)
    assert gate._DEFAULT_BASE_REF == selector.DEFAULT_BASE_REF
    assert gate._CENSUS_ENV == plugin._CENSUS_ENV
    assert gate._CENSUS_ENV in gate._PYTEST_CONTROL_ENV, "an inherited census path is removed from every child"
    args = gate._parse_args([])
    assert (args.select, args.map_store, args.base_ref) == (False, None, None)


def test_the_census_command_collects_only_with_the_runs_settings(gate: ModuleType, tmp_path: Path) -> None:
    census = gate._build_census_command(repo_root=tmp_path)
    full = gate._build_full_command(repo_root=tmp_path, junit_path=tmp_path / "x.xml", workers=12, distribution="loadfile")
    assert census[:4] == full[:4], "the same interpreter and bootstrap"
    assert census[4:9] == ["tests/", "-qq", "--collect-only", "-p", "scripts._gate_pytest_plugin"]
    assert census[9:] == [token for override in gate._PYTEST_CONFIG_OVERRIDES for token in ("-o", override)]
    assert "-n" not in census and not any(token.startswith("--junitxml") for token in census)


def test_every_run_passes_tests_and_the_declared_floors_hold(gate: ModuleType) -> None:
    default = inspect.signature(gate._build_full_command).parameters["targets"].default
    assert default == ("tests/",)
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={"a": 1})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"b": 2})
    assert fallback.manifest_keys() == {"selection_fallback": {"a": 1}}
    assert selected.manifest_keys() == {"selection": {"b": 2}}
    # Amendment 3 (RV1-F1) raised both dev floors to pytest 8.2 for the @ argument file the selected run then passed.
    # AD-1391 S3b-R2 (#1968): every run now passes tests/ (the plugin reads a selected run's targets file), and the
    # floors stay as declared: this slice changes no dependency.
    import tomllib

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    declared = [*pyproject["project"]["optional-dependencies"]["dev"], *pyproject["dependency-groups"]["dev"]]
    floors = [item for item in declared if isinstance(item, str) and item.split(">=")[0].strip() == "pytest"]
    assert floors == ["pytest>=8.2", "pytest>=8.2"]
    # #1905 C3, amendment 3 (#1968 F1): pytest-asyncio 0.23.0 to 0.23.5 fail with pytest 8.2 on a package whose
    # tests use an async setup function (0.23.6 and 0.23.7 pass; #1968 comment 7387125143), so both dev
    # declarations require 0.23.6. The lock resolves a later release; this pins the declared floor.
    asyncio_floors = [
        item for item in declared if isinstance(item, str) and item.split(">=")[0].strip() == "pytest-asyncio"
    ]
    assert asyncio_floors == ["pytest-asyncio>=0.23.6", "pytest-asyncio>=0.23.6"]


def test_the_manifest_extra_never_replaces_a_gate_result_field(gate: ModuleType, tmp_path: Path) -> None:
    result = gate.GateResult(**{field.name: None for field in dataclasses.fields(gate.GateResult)})
    path = tmp_path / "manifest.json"
    with pytest.raises(ValueError, match="replace GateResult fields"):
        gate._write_manifest(path, result, {"label": "planted"})
    assert not path.exists()
    gate._write_manifest(path, result, {"selection": {"kind": "selected"}})
    assert json.loads(path.read_text(encoding="utf-8"))["selection"] == {"kind": "selected"}
