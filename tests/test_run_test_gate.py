from __future__ import annotations

import importlib.util
import hashlib
import io
import json
import os
import shlex
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"


def _load_gate_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_test_gate", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    return _load_gate_module()


def _git(repo: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def _make_git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    (repo / "tracked.txt").write_text("first\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "initial",
    )
    return repo


def _make_gate_repo(tmp_path: Path) -> Path:
    repo = _make_git_repo(tmp_path)
    (repo / ".gitignore").write_text(
        "/logs/\n__pycache__/\n*.py[cod]\n", encoding="utf-8"
    )
    package = repo / "src" / "probos"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(
        "ORIGIN = 'gate-test-repo'\n", encoding="utf-8"
    )
    (repo / "scripts").mkdir()
    shutil.copy2(
        REPO_ROOT / "scripts" / "_gate_process_supervisor.py",
        repo / "scripts" / "_gate_process_supervisor.py",
    )
    shutil.copy2(
        REPO_ROOT / "scripts" / "_gate_pytest_plugin.py",
        repo / "scripts" / "_gate_pytest_plugin.py",
    )
    (repo / "tests").mkdir()
    _git(
        repo,
        "add",
        ".gitignore",
        "scripts/_gate_pytest_plugin.py",
        "scripts/_gate_process_supervisor.py",
        "src/probos/__init__.py",
    )
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "gate fixture",
    )
    return repo


def _only_manifest(repo: Path) -> dict[str, object]:
    manifests = [
        path
        for path in (repo / "logs" / "gates").glob("*.json")
        if not path.name.endswith(".receipt.json")
        and not path.name.endswith(".collection.json")
    ]
    assert len(manifests) == 1
    return json.loads(manifests[0].read_text(encoding="utf-8"))


def _gate_stub_source(exit_code: int, *, defect: str = "") -> str:
    if exit_code != 0:
        return (
            "from pathlib import Path\n"
            "import sys\n"
            "Path(__file__).with_name('gate-args.txt').write_text(' '.join(sys.argv[1:]))\n"
            f"raise SystemExit({exit_code})\n"
        )
    return f"DEFECT = {defect!r}\n" + """from pathlib import Path
import hashlib
import json
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
Path(__file__).with_name("gate-args.txt").write_text(" ".join(sys.argv[1:]))
label = sys.argv[sys.argv.index("--label") + 1]
receipt_path = Path(sys.argv[sys.argv.index("--receipt") + 1])
receipt_path.parent.mkdir(parents=True, exist_ok=True)
junit_path = receipt_path.with_suffix(".xml")
manifest_path = receipt_path.with_suffix(".manifest.json")
collection_path = receipt_path.with_suffix(".collection.json")
junit = (
    '<testsuites><testsuite tests="1" failures="0" errors="0" skipped="0">'
    '<testcase name="stub" file="tests/test_stub.py" />'
    '</testsuite></testsuites>'
)
junit_path.write_text(junit)
totals = {"tests": 1, "failures": 0, "errors": 0, "skipped": 0, "time_seconds": 0.0, "extra_reports": 0}
collection_totals = {"nodes": 1, "workers": 1, "sha256": "fixture-nodes", "workers_lost": 0}
if DEFECT == "lost-worker":
    collection_totals["workers_lost"] = 1
collection_path.write_text(json.dumps({"collected_nodeids": ["tests/test_stub.py::test_stub"]}))
manifest = {
    "wrapper_exit_code": 0,
    "preflight_exit_code": 0,
    "pytest_exit_code": 0,
    "preflight_only": False,
    "tree_changed": False,
    "junit_totals": totals,
    "collection_path": collection_path.relative_to(root).as_posix(),
    "collection_totals": collection_totals,
    "temp_volume": "C:",
}
manifest_path.write_text(json.dumps(manifest, sort_keys=True))
git = lambda *args: subprocess.check_output(["git", *args], cwd=root, text=True).strip()
status = subprocess.check_output(
    ["git", "status", "--porcelain=v1", "--untracked-files=all"],
    cwd=root,
    text=True,
)
status_hash = hashlib.sha256("\\n".join(status.splitlines()).encode()).hexdigest()
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
receipt = {
    "schema_version": 1,
    "label": label,
    "status": {
        "wrapper_exit_code": 0,
        "preflight_exit_code": 0,
        "pytest_exit_code": 0,
        "preflight_only": False,
        "tree_changed": False,
    },
    "tree": {
        "head": git("rev-parse", "HEAD"),
        "head_tree": git("rev-parse", "HEAD^{tree}"),
        "index_tree": git("write-tree"),
        "status_sha256": status_hash,
    },
    "manifest": {
        "path": manifest_path.relative_to(root).as_posix(),
        "sha256": sha(manifest_path),
    },
    "junit": {
        "path": junit_path.relative_to(root).as_posix(),
        "sha256": sha(junit_path),
        "totals": totals,
    },
    "collection": {
        "path": collection_path.relative_to(root).as_posix(),
        "sha256": sha(collection_path),
        "totals": collection_totals,
    },
    "run": {"temp_volume": "C:"},
}
if DEFECT == "no-run":
    del receipt["run"]
elif DEFECT == "other-volume":
    receipt["run"]["temp_volume"] = "Z:"
elif DEFECT == "case-only-volume":
    receipt["run"]["temp_volume"] = "c:"
elif DEFECT == "selected":
    del receipt["schema_version"]
    receipt["receipt_kind"] = "selected"
receipt_path.write_text(json.dumps(receipt, sort_keys=True))
"""


def test_streaming_command_preserves_failure_exit_and_output(
    gate: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log = io.StringIO()

    exit_code = gate._run_streaming_command(
        [sys.executable, "-c", "import sys; print('gate-canary'); sys.exit(7)"],
        cwd=tmp_path,
        log=log,
        env=os.environ.copy(),
    )

    assert exit_code == 7
    assert "gate-canary" in log.getvalue()
    assert "gate-canary" in capsys.readouterr().out


def test_full_command_uses_stable_parallelism_and_timing_artifacts(
    gate: ModuleType, tmp_path: Path
) -> None:
    junit = tmp_path / "result.xml"

    command = gate._build_full_command(
        repo_root=tmp_path,
        junit_path=junit,
        workers=16,
        distribution="loadfile",
    )

    assert command[:3] == [sys.executable, "-I", "-c"]
    assert "import pytest" in command[3]
    overrides = [
        command[index + 1]
        for index, value in enumerate(command)
        if value == "-o"
    ]
    assert overrides == list(gate._PYTEST_CONFIG_OVERRIDES)
    assert command[command.index("-n") + 1] == "16"
    assert "--dist=loadfile" in command
    assert "--durations=50" in command
    assert f"--junitxml={junit}" in command


def test_the_default_worker_count_is_the_measured_twelve(
    gate: ModuleType, tmp_path: Path
) -> None:
    """BF-1006 slice 2 (#1870): the wrapper's default is the count the Gate workers order names.

    The order's text is read here because the default and the order must change together; a
    measured reason for a new count goes into both.
    """
    assert gate.DEFAULT_WORKERS == 12
    assert gate._parse_args([]).workers == gate.DEFAULT_WORKERS
    assert gate._parse_args(["--workers", "16"]).workers == 16, "an explicit count still wins"
    command = gate._build_full_command(
        repo_root=tmp_path,
        junit_path=tmp_path / "result.xml",
        workers=gate._parse_args([]).workers,
        distribution="loadfile",
    )
    assert command[command.index("-n") + 1] == str(gate.DEFAULT_WORKERS), "the default must reach pytest's -n"
    order = (REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md").read_text(encoding="utf-8")
    assert "the wrapper's default of 12 workers" in order, "the Gate workers order names another count"
    # A root that is not a Git worktree: if the refusal ever regressed, main would end in another
    # SystemExit instead of reaching the gate lock, the logs or the pytest run.
    with pytest.raises(SystemExit, match="at least 1"):
        gate.main(["--repo-root", str(tmp_path), "--workers", "0"])


def test_preflight_contains_import_origin_generated_and_compile_checks(
    gate: ModuleType, tmp_path: Path
) -> None:
    (tmp_path / "src").mkdir()
    _git(tmp_path, "init", "-q")
    specs = gate._preflight_specs(tmp_path)
    flattened = [item for spec in specs for item in spec.command]

    assert [spec.name for spec in specs] == [
        "import-origin",
        "config-reference",
        "config-profiles",
        "config-facade",
        "ad-ledger",
        "seam-contracts",
        "architecture-fitness",
        "store-registry",
        "store-traces",
        "compile",
    ]
    assert "scripts/gen_config_reference.py" in flattened
    assert "scripts/check_config_profiles.py" in flattened
    assert "scripts/check_config_facade.py" in flattened
    assert "scripts/gen_ad_ledger.py" in flattened
    assert "scripts/check_seam_contracts.py" in flattened
    assert "scripts/check_architecture_principles.py" in flattened
    assert "scripts/check_store_registry.py" in flattened
    assert "scripts/check_store_traces.py" in flattened
    assert "compileall" in flattened
    assert "probos.__file__" in " ".join(specs[0].command)


def test_worktree_check_rejects_unstaged_then_accepts_staged_change(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    (repo / "tracked.txt").write_text("changed\n", encoding="utf-8")

    errors = gate._blocking_worktree_errors(repo)
    assert any("unstaged" in error.lower() for error in errors)

    _git(repo, "add", "tracked.txt")
    assert gate._blocking_worktree_errors(repo) == []


def test_worktree_check_rejects_untracked_test_but_not_unrelated_note(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    (repo / "notes.txt").write_text("local note\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_new.py").write_text(
        "def test_new():\n    assert True\n", encoding="utf-8"
    )

    errors = gate._blocking_worktree_errors(repo)

    assert len(errors) == 1
    assert "tests/test_new.py" in errors[0]
    assert "notes.txt" not in errors[0]


def test_worktree_check_rejects_unicode_untracked_test(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    (repo / "tests").mkdir()
    (repo / "tests" / "test_tést.py").write_text(
        "def test_unicode():\n    assert True\n", encoding="utf-8"
    )

    errors = gate._blocking_worktree_errors(repo)

    assert len(errors) == 1
    assert "tests/test_tést.py" in errors[0]


@pytest.mark.parametrize(
    "name",
    [
        ".pytest.ini",
        "conftest.py",
        "pytest.py",
        "sitecustomize.py",
        "usercustomize.py",
    ],
)
def test_worktree_check_rejects_untracked_root_startup_customization(
    gate: ModuleType, tmp_path: Path, name: str
) -> None:
    repo = _make_git_repo(tmp_path)
    (repo / name).write_text("raise RuntimeError('must not load')\n", encoding="utf-8")

    errors = gate._blocking_worktree_errors(repo)

    assert len(errors) == 1
    assert name in errors[0]


def test_worktree_check_rejects_ignored_root_pytest_config(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    (repo / ".gitignore").write_text(".pytest.ini\n", encoding="utf-8")
    (repo / ".pytest.ini").write_text(
        "[pytest]\naddopts = --ignore=tests\n", encoding="utf-8"
    )

    errors = gate._blocking_worktree_errors(repo)

    assert any(".pytest.ini" in error for error in errors)


def test_worktree_check_rejects_ignored_nested_conftest(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    tests = repo / "tests"
    tests.mkdir()
    (repo / ".gitignore").write_text("tests/conftest.py\n", encoding="utf-8")
    (tests / "conftest.py").write_text(
        "def pytest_collection_modifyitems(items):\n    items.clear()\n",
        encoding="utf-8",
    )

    errors = gate._blocking_worktree_errors(repo)

    assert any("tests/conftest.py" in error for error in errors)


def test_gate_lock_rejects_overlap_and_cleans_up(
    gate: ModuleType, tmp_path: Path
) -> None:
    lock_path = tmp_path / "gate.lock"

    with gate.GateLock(lock_path):
        assert lock_path.exists()
        with pytest.raises(RuntimeError, match="Another run_test_gate.py"):
            with gate.GateLock(lock_path):
                pass
    first_size = lock_path.stat().st_size

    with gate.GateLock(lock_path):
        assert lock_path.exists()
    assert lock_path.stat().st_size == first_size
    assert lock_path.read_bytes().count(b"pid=") == 1


def test_linked_worktrees_share_one_gate_lock(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_git_repo(tmp_path)
    linked = tmp_path / "linked"
    _git(repo, "worktree", "add", "--detach", "-q", str(linked), "HEAD")

    main_lock = gate._gate_lock_path(repo)
    linked_lock = gate._gate_lock_path(linked)

    assert linked_lock == main_lock
    with gate.GateLock(main_lock):
        with pytest.raises(RuntimeError, match="Another run_test_gate.py"):
            with gate.GateLock(linked_lock):
                pass


def test_parse_pytest_process_lines_filters_noise_and_own_process(
    gate: ModuleType,
) -> None:
    output = (
        "not-a-pid\tpython.exe\tpytest ignored\n"
        "40\tpython.exe\tpython.exe worker.py --note pytest documentation\n"
        "41\tpython.exe\tpython.exe worker.py --label notpytest\n"
        "42\tpython.exe\tpython.exe -m pytest tests/test_one.py\n"
        "43\tpytest.exe\tD:\\ProbOS\\.venv\\Scripts\\pytest.exe tests/ -q\n"
        "44\tpy.test.exe\tpy.test tests/ -q\n"
        "45\tpython.exe\tpython.exe -m py.test tests/\n"
        "46\tpython.exe\tpython.exe -m pytest tests/\n"
        "47\tpython3.12\tpython3.12 -m pytest tests/\n"
    )

    processes = gate._parse_pytest_process_lines(output, own_pid=42)

    assert processes == [
        "pid=43 name=pytest.exe command=D:\\ProbOS\\.venv\\Scripts\\pytest.exe tests/ -q",
        "pid=44 name=py.test.exe command=py.test tests/ -q",
        "pid=45 name=python.exe command=python.exe -m py.test tests/",
        "pid=46 name=python.exe command=python.exe -m pytest tests/",
        "pid=47 name=python3.12 command=python3.12 -m pytest tests/",
    ]


def test_subprocess_env_strips_hidden_pytest_controls(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in gate._PYTEST_CONTROL_ENV:
        monkeypatch.setenv(name, "hostile")

    env = gate._subprocess_env(tmp_path)

    assert gate._PYTEST_CONTROL_ENV.isdisjoint(env)
    assert env["PYTHONPATH"] == str((tmp_path / "src").resolve())
    assert "PYTHONHOME" not in env
    assert env["PYTHONNOUSERSITE"] == "1"


def test_subprocess_env_prevents_pythonoptimize_false_green(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONOPTIMIZE", "1")

    completed = subprocess.run(
        [sys.executable, "-P", "-c", "assert False, 'must execute'"],
        cwd=tmp_path,
        env=gate._subprocess_env(tmp_path),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode != 0
    assert "must execute" in completed.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_resolver_finds_common_repo_venv_from_linked_worktree(tmp_path: Path) -> None:
    repo = _make_git_repo(tmp_path)
    linked = tmp_path / "linked"
    _git(repo, "worktree", "add", "--detach", "-q", str(linked), "HEAD")
    expected = repo / ".venv" / "Scripts" / "python.exe"
    expected.parent.mkdir(parents=True)
    expected.write_text("fixture\n", encoding="utf-8")
    resolver = REPO_ROOT / "scripts" / "resolve-python.ps1"
    command = (
        f". '{resolver}'; "
        f"Resolve-ProbOSPython -RepoRoot '{linked}'"
    )
    env = os.environ.copy()
    env.pop("PROBOS_PYTHON", None)

    completed = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert Path(completed.stdout.strip()) == expected.resolve()


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_resolver_rejects_invalid_explicit_interpreter(tmp_path: Path) -> None:
    resolver = REPO_ROOT / "scripts" / "resolve-python.ps1"
    command = (
        f". '{resolver}'; Resolve-ProbOSPython -RepoRoot '{tmp_path}'"
    )
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = str(tmp_path / "missing-python")

    completed = subprocess.run(
        ["pwsh", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )

    assert completed.returncode != 0
    assert "PROBOS_PYTHON does not name an existing file" in completed.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
@pytest.mark.parametrize(
    "helper_body",
    ["raise SystemExit(7)\n", "print('not-json')\n"],
)
def test_phantom_wrapper_fails_closed_when_helper_fails(
    tmp_path: Path, helper_body: str
) -> None:
    repo = tmp_path / "phantom-repo"
    scripts = repo / "scripts"
    (repo / "src" / "probos").mkdir(parents=True)
    scripts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "phantom-api-precheck.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (scripts / "phantom_api_ast_helper.py").write_text(
        helper_body, encoding="utf-8"
    )
    prompt = repo / "prompt.md"
    prompt.write_text("```python\nruntime.foo()\n```\n", encoding="utf-8")
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = sys.executable

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "phantom-api-precheck.ps1"),
            str(prompt),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )

    assert completed.returncode == 2, completed.stdout + completed.stderr
    assert "AST helper failed" in completed.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_phantom_wrapper_missing_requested_prompt_is_operational_failure(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing-prompt.md"

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(REPO_ROOT / "scripts" / "phantom-api-precheck.ps1"),
            str(missing),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 2
    assert "Prompt path(s) not found" in completed.stderr


@pytest.mark.skipif(
    os.name != "nt" or shutil.which("powershell.exe") is None,
    reason="Windows PowerShell unavailable",
)
def test_phantom_wrapper_rejects_windows_powershell_5(tmp_path: Path) -> None:
    prompt = tmp_path / "prompt.md"
    prompt.write_text("# prompt\n", encoding="utf-8")

    completed = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(REPO_ROOT / "scripts" / "phantom-api-precheck.ps1"),
            str(prompt),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 2
    assert "requires PowerShell 7" in completed.stderr


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("AD-1295 / BF-687", "ad-1295-bf-687"),
        ("  ", "gate"),
        ("x" * 80, "x" * 48),
    ],
)
def test_slugify_label_is_stable_and_bounded(
    gate: ModuleType, raw: str, expected: str
) -> None:
    assert gate._slugify_label(raw) == expected


def test_extract_summary_returns_last_completed_pytest_summary(gate: ModuleType) -> None:
    log = "1 failed, 4 passed in 2.00s\nnoise\n10 passed, 2 skipped in 3.25s\n"

    assert gate._extract_summary(log) == "10 passed, 2 skipped in 3.25s"


def test_parse_junit_requires_executed_tests_and_returns_totals(
    gate: ModuleType, tmp_path: Path
) -> None:
    junit = tmp_path / "result.xml"
    junit.write_text(
        '<testsuites><testsuite tests="3" failures="0" errors="0" '
        'skipped="1" time="1.25"><testcase name="one" />'
        '<testcase name="two"><skipped /></testcase>'
        '<testcase name="three" /></testsuite></testsuites>',
        encoding="utf-8",
    )

    totals = gate._parse_junit(junit)

    assert totals == gate.JUnitTotals(
        tests=3, failures=0, errors=0, skipped=1, time_seconds=1.25
    )

    junit.write_text(
        '<testsuites><testsuite tests="0" failures="0" errors="0" /></testsuites>',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="zero executed tests"):
        gate._parse_junit(junit)

    junit.write_text(
        '<testsuites><testsuite tests="2" failures="0" errors="0" skipped="2">'
        '<testcase name="one"><skipped /></testcase>'
        '<testcase name="two"><skipped /></testcase>'
        '</testsuite></testsuites>',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="zero executed tests"):
        gate._parse_junit(junit)

    junit.write_text(
        '<testsuites><testsuite tests="2" failures="1" errors="1" '
        'skipped="1"><testcase name="one"><failure /></testcase>'
        '<testcase name="two"><error /></testcase></testsuite></testsuites>',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="categories exceed"):
        gate._parse_junit(junit)

    junit.write_text(
        '<testsuites><testsuite tests="2" failures="0" errors="0" skipped="0">'
        '<testcase name="only" /></testsuite></testsuites>',
        encoding="utf-8",
    )
    assert gate._parse_junit(junit) == gate.JUnitTotals(
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
        time_seconds=0.0,
        extra_reports=1,
    )

    junit.write_text(
        '<testsuites><testsuite tests="1" failures="0" errors="0" skipped="0">'
        '<testcase name="one" /><testcase name="two" />'
        '</testsuite></testsuites>',
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="declared 1 tests but contains 2"):
        gate._parse_junit(junit)


def test_parse_junit_accepts_report_emitted_by_pytest(
    gate: ModuleType, tmp_path: Path
) -> None:
    test_file = tmp_path / "test_sample.py"
    test_file.write_text(
        "import pytest\n\n"
        "def test_passes():\n    assert True\n\n"
        "def test_skips():\n    pytest.skip('fixture')\n",
        encoding="utf-8",
    )
    junit = tmp_path / "pytest.xml"

    completed = subprocess.run(
        [
            sys.executable,
            "-P",
            "-m",
            "pytest",
            str(test_file),
            "-q",
            "-n",
            "0",
            "-p",
            "no:randomly",
            f"--junitxml={junit}",
        ],
        cwd=tmp_path,
        env=gate._subprocess_env(tmp_path),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert gate._parse_junit(junit) == gate.JUnitTotals(
        tests=2,
        failures=0,
        errors=0,
        skipped=1,
        time_seconds=pytest.approx(0.0, abs=1.0),
    )


def test_artifact_paths_are_unique_for_same_second_and_head(
    gate: ModuleType, tmp_path: Path
) -> None:
    first = gate._artifact_paths(tmp_path, label="same", head="abc123")
    second = gate._artifact_paths(tmp_path, label="same", head="abc123")

    assert set(first).isdisjoint(second)


def test_preflight_import_origin_resolves_selected_worktree(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_gate_repo(tmp_path)
    import_origin = gate._preflight_specs(repo)[0]

    completed = subprocess.run(
        import_origin.command,
        cwd=repo,
        env=gate._subprocess_env(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert str((repo / "src" / "probos" / "__init__.py").resolve()) in completed.stdout


def test_main_preflight_failure_starts_no_full_gate_and_records_phase(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [
            gate.PhaseSpec(
                "failing-preflight",
                [sys.executable, "-c", "import sys; sys.exit(7)"],
            )
        ],
    )

    exit_code = gate.main(["--repo-root", str(repo), "--label", "preflight-red"])
    manifest = _only_manifest(repo)

    assert exit_code == 7
    assert manifest["wrapper_exit_code"] == 7
    assert manifest["preflight_exit_code"] == 7
    assert manifest["pytest_exit_code"] is None
    assert manifest["command"] is None
    assert manifest["phases"][0]["name"] == "failing-preflight"


def test_main_records_preflight_infrastructure_failure_truthfully(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("infra-preflight", ["missing-command"])],
    )

    def fail_to_start(*_args: object, **_kwargs: object) -> int:
        raise RuntimeError("process creation failed")

    monkeypatch.setattr(gate, "_run_streaming_command", fail_to_start)

    exit_code = gate.main(
        ["--repo-root", str(repo), "--preflight-only", "--label", "infra-red"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 5
    assert manifest["wrapper_exit_code"] == 5
    assert manifest["preflight_exit_code"] == 5
    assert manifest["pytest_exit_code"] is None
    assert manifest["phases"][0]["exit_code"] == 5
    assert manifest["error"] == "process creation failed"


def test_main_records_distinct_pytest_failure_and_summary(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [
            gate.PhaseSpec("preflight", [sys.executable, "-c", "print('ok')"])
        ],
    )
    monkeypatch.setattr(
        gate,
        "_build_full_command",
        lambda **_kwargs: [
            sys.executable,
            "-c",
            "import sys; print('1 failed, 1 passed in 0.01s'); sys.exit(9)",
        ],
    )

    exit_code = gate.main(["--repo-root", str(repo), "--label", "pytest-red"])
    manifest = _only_manifest(repo)

    assert exit_code == 9
    assert manifest["wrapper_exit_code"] == 9
    assert manifest["preflight_exit_code"] == 0
    assert manifest["pytest_exit_code"] == 9
    assert manifest["summary"] == "1 failed, 1 passed in 0.01s"
    assert manifest["tree_changed"] is False


def test_main_refuses_false_green_without_junit(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    monkeypatch.setenv("PYTEST_PLUGINS", "hostile_plugin")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )
    monkeypatch.setattr(
        gate,
        "_build_full_command",
        lambda **_kwargs: [sys.executable, "-c", "print('1 passed in 0.01s')"],
    )

    exit_code = gate.main(["--repo-root", str(repo), "--label", "no-junit"])
    manifest = _only_manifest(repo)

    assert exit_code == 5
    assert manifest["pytest_exit_code"] == 0
    assert manifest["junit_totals"] is None
    assert "without creating" in manifest["error"]
    assert {
        "PYTEST_ADDOPTS",
        "PYTEST_PLUGINS",
    } <= set(manifest["sanitized_pytest_environment"])


def test_main_accepts_green_only_with_valid_nonempty_junit(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    def full_command(**kwargs: object) -> list[str]:
        junit = Path(str(kwargs["junit_path"]))
        code = (
            "from pathlib import Path; "
            f"Path({str(junit)!r}).write_text("
            "'<testsuites><testsuite tests=\"2\" failures=\"0\" errors=\"0\" "
            "skipped=\"1\" time=\"0.02\"><testcase name=\"one\" />"
            "<testcase name=\"two\"><skipped /></testcase>"
            "</testsuite></testsuites>'); "
            "print('1 passed, 1 skipped in 0.02s')"
        )
        return [sys.executable, "-c", code]

    monkeypatch.setattr(gate, "_build_full_command", full_command)

    def collection_validation(
        _directory: Path,
        artifact: Path,
        **_kwargs: object,
    ) -> object:
        artifact.write_text("{}\n", encoding="utf-8")
        return gate.CollectionTotals(nodes=2, workers=16, sha256="fixture", workers_lost=0)

    monkeypatch.setattr(
        gate, "_validate_collection_manifests", collection_validation
    )

    exit_code = gate.main(["--repo-root", str(repo), "--label", "green-junit"])
    manifest = _only_manifest(repo)

    assert exit_code == 0
    assert manifest["pytest_exit_code"] == 0
    assert manifest["junit_totals"] == {
        "errors": 0,
        "extra_reports": 0,
        "failures": 0,
        "skipped": 1,
        "tests": 2,
        "time_seconds": 0.02,
    }


def test_main_repository_addopts_cannot_deselect_failure(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\naddopts = "-k selected"\n',
        encoding="utf-8",
    )
    (repo / "tests" / "test_selection.py").write_text(
        "def test_selected():\n    assert True\n\n"
        "def test_must_fail():\n    assert False, 'must execute'\n",
        encoding="utf-8",
    )
    _git(repo, "add", "pyproject.toml", "tests/test_selection.py")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "selection exploit",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "1", "--label", "addopts"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 1
    assert manifest["pytest_exit_code"] == 1
    assert manifest["junit_totals"]["tests"] == 2
    assert manifest["junit_totals"]["failures"] == 1


@pytest.mark.parametrize(
    ("config_line", "test_files"),
    [
        (
            'python_files = ["test_selected.py"]',
            {
                "tests/test_selected.py": "def test_passes():\n    assert True\n",
                "tests/test_hidden.py": "def test_fails():\n    assert False\n",
            },
        ),
        (
            'python_classes = ["TestSelected"]',
            {
                "tests/test_classes.py": (
                    "class TestSelected:\n"
                    "    def test_passes(self):\n        assert True\n\n"
                    "class TestHidden:\n"
                    "    def test_fails(self):\n        assert False\n"
                )
            },
        ),
        (
            'python_functions = ["test_selected"]',
            {
                "tests/test_functions.py": (
                    "def test_selected():\n    assert True\n\n"
                    "def test_hidden():\n    assert False\n"
                )
            },
        ),
        (
            'norecursedirs = ["hidden"]',
            {
                "tests/test_visible.py": "def test_passes():\n    assert True\n",
                "tests/hidden/test_hidden.py": "def test_fails():\n    assert False\n",
            },
        ),
    ],
)
def test_main_repository_collection_selectors_cannot_hide_failures(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    config_line: str,
    test_files: dict[str, str],
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "pyproject.toml").write_text(
        f"[tool.pytest.ini_options]\n{config_line}\n", encoding="utf-8"
    )
    for relative, content in test_files.items():
        path = repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", "pyproject.toml", *test_files)
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "collection selector exploit",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "1", "--label", "selectors"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 1
    assert manifest["pytest_exit_code"] == 1
    assert manifest["junit_totals"]["tests"] == 2
    assert manifest["junit_totals"]["failures"] == 1


def test_main_collection_hook_cannot_remove_one_failing_node(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "conftest.py").write_text(
        "def pytest_collection_modifyitems(items):\n"
        "    items[:] = [item for item in items if item.name != 'test_hidden_failure']\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_nodes.py").write_text(
        "def test_visible_pass():\n    assert True\n\n"
        "def test_hidden_failure():\n    assert False\n",
        encoding="utf-8",
    )
    _git(repo, "add", "tests/conftest.py", "tests/test_nodes.py")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "node deselection exploit",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )
    receipt = repo / "logs" / "gates" / "nodes.receipt.json"

    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--workers",
            "1",
            "--label",
            "node-deselection",
            "--receipt",
            str(receipt),
        ]
    )
    manifest = _only_manifest(repo)

    assert exit_code != 0
    assert "canonical gate forbids collection item changes" in manifest["error"]
    assert "test_hidden_failure" in manifest["error"]
    assert not receipt.exists()


def test_release_census_matches_default_ablation_collection_policy(
    gate: ModuleType,
) -> None:
    census = gate._tracked_test_census(REPO_ROOT)

    assert gate._RELEASE_TEST_FILE_EXCLUSIONS == {
        "tests/ablation/test_ad1320_budget_awareness_ablation.py",
        "tests/ablation/test_ad1322_economic_judgment_ablation.py",
        "tests/ablation/test_ad1324_tier_choice_ablation.py",
        "tests/ablation/test_sigma_ablation.py",
        "tests/ablation/test_sigma_harness_structural.py",
    }
    assert gate._RELEASE_TEST_FILE_EXCLUSIONS.isdisjoint(census)
    assert all((REPO_ROOT / path).is_file() for path in gate._RELEASE_TEST_FILE_EXCLUSIONS)
    env = os.environ.copy()
    env.pop("PROBOS_ABLATION", None)
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "-o",
            "addopts=",
            "-p",
            "no:cacheprovider",
            "tests/ablation",
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 5
    assert "test_ad1320_budget_awareness_ablation" not in completed.stdout
    assert "test_ad1322_economic_judgment_ablation" not in completed.stdout
    assert "test_sigma_ablation" not in completed.stdout
    assert "test_sigma_harness_structural" not in completed.stdout


def test_main_rejects_junit_omitting_tracked_test_file_census(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    for name in ("test_one.py", "test_two.py"):
        (repo / "tests" / name).write_text(
            f"def {name.removesuffix('.py')}():\n    assert True\n",
            encoding="utf-8",
        )
    _git(repo, "add", "tests/test_one.py", "tests/test_two.py")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "census fixture",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    def incomplete_command(**kwargs: object) -> list[str]:
        junit = Path(str(kwargs["junit_path"]))
        xml = (
            '<testsuites><testsuite tests="1" failures="0" errors="0" '
            'skipped="0"><testcase name="test_one" file="tests/test_one.py" />'
            "</testsuite></testsuites>"
        )
        return [
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(junit)!r}).write_text({xml!r})",
        ]

    monkeypatch.setattr(gate, "_build_full_command", incomplete_command)

    exit_code = gate.main(["--repo-root", str(repo), "--label", "census"])
    manifest = _only_manifest(repo)

    assert exit_code == 5
    assert "tests/test_two.py" in manifest["error"]


def test_main_rejects_junit_outcome_counter_contradiction(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    def contradictory_command(**kwargs: object) -> list[str]:
        junit = Path(str(kwargs["junit_path"]))
        xml = (
            '<testsuites><testsuite tests="1" failures="0" errors="0" '
            'skipped="0"><testcase name="forged"><failure /></testcase>'
            "</testsuite></testsuites>"
        )
        return [
            sys.executable,
            "-c",
            f"from pathlib import Path; Path({str(junit)!r}).write_text({xml!r})",
        ]

    monkeypatch.setattr(gate, "_build_full_command", contradictory_command)

    exit_code = gate.main(["--repo-root", str(repo), "--label", "contradiction"])
    manifest = _only_manifest(repo)

    assert exit_code == 5
    assert "outcome counters disagree" in manifest["error"]


def test_main_selected_source_cannot_impersonate_pytest(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "src" / "pytest.py").write_text(
        "from pathlib import Path\n"
        "import sys\n"
        "junit = next(value.split('=', 1)[1] for value in sys.argv "
        "if value.startswith('--junitxml='))\n"
        "Path(junit).write_text('<testsuites><testsuite tests=\"1\" failures=\"0\" "
        "errors=\"0\" skipped=\"0\"><testcase name=\"forged\" />"
        "</testsuite></testsuites>')\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_failure.py").write_text(
        "def test_must_fail():\n    assert False, 'real pytest ran'\n",
        encoding="utf-8",
    )
    _git(repo, "add", "src/pytest.py", "tests/test_failure.py")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "runner shadow exploit",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "1", "--label", "runner-origin"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 1
    assert manifest["pytest_exit_code"] == 1
    assert manifest["junit_totals"]["tests"] == 1
    assert manifest["junit_totals"]["failures"] == 1


def test_main_materializes_staged_tree_before_source_mutate_restore(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    tracked = repo / "tracked.txt"
    tracked.write_text("staged\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt")
    marker = tmp_path / "source-mutated.txt"
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    mutation = (
        "from pathlib import Path; "
        f"path=Path({str(tracked)!r}); original=path.read_bytes(); "
        "path.write_text('transient\\n'); "
        f"Path({str(marker)!r}).write_text('observed'); "
        "path.write_bytes(original)"
    )
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [
            gate.PhaseSpec(
                "materialized-staged-tree",
                [
                    sys.executable,
                    "-c",
                    "from pathlib import Path; "
                    "assert Path('tracked.txt').read_text() == 'staged\\n'; "
                    + mutation,
                ],
            )
        ],
    )

    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--preflight-only",
            "--label",
            "materialized",
        ]
    )
    manifest = _only_manifest(repo)

    assert marker.read_text() == "observed"
    assert tracked.read_text() == "staged\n"
    assert exit_code == 0
    assert manifest["tree_changed"] is False


def test_main_full_gate_rejects_staged_tree_that_push_would_not_send(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_staged.py").write_text(
        "def test_only_in_index():\n    assert True\n", encoding="utf-8"
    )
    _git(repo, "add", "tests/test_staged.py")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])

    receipt = repo / "logs" / "gates" / "staged.receipt.json"
    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--label",
            "staged-release",
            "--receipt",
            str(receipt),
        ]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 2
    assert manifest["preflight_exit_code"] is None
    assert manifest["pytest_exit_code"] is None
    assert "requires a committed tree" in manifest["error"]
    assert not receipt.exists()


def test_main_success_receipt_binds_committed_tree_manifest_and_junit(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_receipt.py").write_text(
        "def test_receipt():\n    assert True\n", encoding="utf-8"
    )
    _git(repo, "add", "tests/test_receipt.py")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "receipt fixture",
    )
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )
    receipt_path = repo / "logs" / "gates" / "caller.receipt.json"

    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--workers",
            "1",
            "--label",
            "receipt",
            "--receipt",
            str(receipt_path),
        ]
    )
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    manifest_path = repo / receipt["manifest"]["path"]
    junit_path = repo / receipt["junit"]["path"]
    collection_path = repo / receipt["collection"]["path"]

    assert exit_code == 0
    assert receipt["schema_version"] == 1
    assert receipt["status"] == {
        "preflight_exit_code": 0,
        "preflight_only": False,
        "pytest_exit_code": 0,
        "tree_changed": False,
        "wrapper_exit_code": 0,
    }
    assert receipt["tree"]["head"] == subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert receipt["tree"]["head_tree"] == receipt["tree"]["index_tree"]
    assert receipt["manifest"]["sha256"] == gate._sha256_file(manifest_path)
    assert receipt["junit"]["sha256"] == gate._sha256_file(junit_path)
    assert receipt["junit"]["totals"]["tests"] == 1
    assert receipt["junit"]["totals"]["failures"] == 0
    assert receipt["junit"]["totals"]["errors"] == 0
    assert receipt["collection"]["sha256"] == gate._sha256_file(collection_path)
    assert receipt["collection"]["totals"]["nodes"] == 1
    assert receipt["collection"]["totals"]["workers"] == 1
    # BF-1006 (#1870): a real one-worker run through the wrapper's plugin. The controller wrote the worker-exit log,
    # the validation read it, and the receipt records no lost worker and the TEMP volume.
    assert receipt["collection"]["totals"]["workers_lost"] == 0
    assert receipt["run"] == {"temp_volume": gate._volume_of(gate.tempfile.gettempdir())}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["temp_volume"] == receipt["run"]["temp_volume"]
    exit_log = repo / manifest["worker_exit_log_path"]
    downs = [
        record
        for record in map(json.loads, exit_log.read_text(encoding="utf-8").splitlines())
        if record["event"] == "down"
    ]
    assert [(record["worker"], record["error"], record["exitstatus"]) for record in downs] == [
        ("gw0", None, 0)
    ]


def test_materialized_gate_tree_retries_and_verifies_cleanup(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    expected = gate._snapshot_tree(repo)
    real_run = subprocess.run
    remove_calls = 0

    def flaky_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess:
        nonlocal remove_calls
        command = args[0]
        if isinstance(command, list) and command[:3] == ["git", "worktree", "remove"]:
            remove_calls += 1
            if remove_calls == 1:
                return subprocess.CompletedProcess(
                    command, 1, stdout="", stderr="injected cleanup failure"
                )
        return real_run(*args, **kwargs)

    monkeypatch.setattr(gate.subprocess, "run", flaky_run)

    with gate._materialized_gate_tree(repo, expected) as materialized:
        materialized_path = materialized
        assert materialized.is_dir()

    assert remove_calls == 2
    assert not materialized_path.exists()
    listing = subprocess.check_output(
        ["git", "worktree", "list", "--porcelain"], cwd=repo, text=True
    )
    assert str(materialized_path) not in listing


def test_materialized_gate_tree_attaches_cleanup_failure_to_primary_error(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    expected = gate._snapshot_tree(repo)
    real_remove = gate._remove_materialized_gate_tree

    def cleanup_then_report(repo_root: Path, gate_root: Path) -> str:
        assert real_remove(repo_root, gate_root) is None
        return "injected cleanup failure"

    monkeypatch.setattr(gate, "_remove_materialized_gate_tree", cleanup_then_report)

    with pytest.raises(ValueError, match="primary") as raised:
        with gate._materialized_gate_tree(repo, expected):
            raise ValueError("primary")

    assert raised.value.__notes__ == [
        "Unable to remove materialized gate tree: injected cleanup failure"
    ]
    assert "injected cleanup failure" in gate._exception_text(raised.value)


def test_main_invalidates_persistent_source_change_outside_materialized_tree(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    tracked = repo / "tracked.txt"
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    mutation = (
        "from pathlib import Path; "
        f"Path({str(tracked)!r}).write_text('persistent\\n')"
    )
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("source-mutation", [sys.executable, "-c", mutation])],
    )

    exit_code = gate.main(
        ["--repo-root", str(repo), "--preflight-only", "--label", "source-change"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 3
    assert manifest["tree_changed"] is True


def test_main_invalidates_gate_when_preflight_changes_tracked_tree(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [
            gate.PhaseSpec(
                "mutating-preflight",
                [
                    sys.executable,
                    "-c",
                    "from pathlib import Path; Path('tracked.txt').write_text('changed\\n')",
                ],
            )
        ],
    )
    full_command_calls: list[dict[str, object]] = []

    def full_command(**kwargs: object) -> list[str]:
        full_command_calls.append(kwargs)
        return [sys.executable, "-c", "raise AssertionError('must not run')"]

    monkeypatch.setattr(gate, "_build_full_command", full_command)

    exit_code = gate.main(["--repo-root", str(repo), "--label", "tree-change"])
    manifest = _only_manifest(repo)

    assert exit_code == 3
    assert manifest["preflight_exit_code"] == 0
    assert manifest["pytest_exit_code"] is None
    assert manifest["command"] is None
    assert manifest["tree_changed"] is True
    assert full_command_calls == []


def test_main_records_interruption_as_non_success(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [
            gate.PhaseSpec("interrupt", [sys.executable, "-c", "print('unused')"])
        ],
    )

    def interrupt(*_args: object, **_kwargs: object) -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(gate, "_run_streaming_command", interrupt)

    exit_code = gate.main(
        ["--repo-root", str(repo), "--preflight-only", "--label", "interrupted"]
    )
    manifest = _only_manifest(repo)

    assert exit_code == 130
    assert manifest["wrapper_exit_code"] == 130
    assert manifest["preflight_exit_code"] == 130
    assert manifest["interrupted"] is True
    assert manifest["error"] == "Interrupted"
    assert manifest["phases"][0]["exit_code"] == 130


_PROBE_TIMEOUT_S = 30


def _process_exists(process_id: int) -> bool:
    """Whether *process_id* exists. On Windows a PowerShell probe answers, bounded at 30 s.

    BF-1030 S1c (#1967): a probe that times out raises ``AssertionError`` naming the pid and the seconds; it never
    returns False, so ``assert not _process_exists(pid)`` cannot pass on a probe that gave no answer. In a wait loop
    the raise ends the wait as a failure; a cleanup that must go on catches it.
    """
    if os.name == "nt":
        command = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            f"if (Get-Process -Id {process_id} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}",
        ]
        try:
            completed = subprocess.run(command, check=False, capture_output=True, timeout=_PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"liveness probe of pid {process_id}: no answer within {_PROBE_TIMEOUT_S} s") from None
        return completed.returncode == 0
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.skipif(os.name != "nt", reason="the PowerShell probe is the Windows branch")
def test_a_liveness_probe_that_times_out_raises_instead_of_reading_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    """BF-1030 S1c (#1967): the probe passes its timeout, and a probe that times out fails; it never reads as gone."""
    seen: dict[str, object] = {}

    def stalled(command: list[str], **kwargs: object) -> object:
        seen.update(kwargs)
        raise subprocess.TimeoutExpired(command, 0)

    monkeypatch.setattr(subprocess, "run", stalled)

    with pytest.raises(AssertionError, match=r"pid 4242: no answer within 30 s"):
        _process_exists(4242)
    assert seen.get("timeout") == 30


def test_terminate_process_tree_reaps_child_and_grandchild(
    gate: ModuleType, tmp_path: Path
) -> None:
    pid_file = tmp_path / "pids.txt"
    child_code = "import time; time.sleep(60)"
    parent_code = (
        "from pathlib import Path; import os, subprocess, sys, time; "
        f"child=subprocess.Popen([sys.executable, '-c', {child_code!r}]); "
        f"Path({str(pid_file)!r}).write_text(f'{{os.getpid()}},{{child.pid}}'); "
        "print('ready', flush=True); time.sleep(60)"
    )
    kwargs: dict[str, object] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    process = subprocess.Popen([sys.executable, "-c", parent_code], **kwargs)
    try:
        assert process.stdout is not None
        assert process.stdout.readline().strip() == "ready"
        parent_id, child_id = [int(value) for value in pid_file.read_text().split(",")]

        gate._terminate_process_tree(process)

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and (
            _process_exists(parent_id) or _process_exists(child_id)
        ):
            time.sleep(0.05)
        assert not _process_exists(parent_id)
        assert not _process_exists(child_id)
    finally:
        if process.poll() is None:
            gate._terminate_process_tree(process)


@pytest.mark.parametrize(
    ("returncode", "missing_at", "expected_signals", "expected_elapsed"),
    [
        pytest.param(0, None, [9], 0.0, id="completed-owned-group"),
        pytest.param(0, "kill", [9], 0.0, id="completed-missing-group"),
        pytest.param(None, None, [15, 9], 5.0, id="live-resistant-group"),
        pytest.param(None, "term", [15], 0.0, id="live-missing-group"),
        pytest.param(None, "probe", [15], 0.1, id="live-graceful-exit"),
        pytest.param(None, "kill", [15, 9], 5.0, id="live-escalation-race"),
    ],
)
def test_supervisor_terminate_child_tree_posix_lifecycle(
    monkeypatch: pytest.MonkeyPatch,
    returncode: int | None,
    missing_at: str | None,
    expected_signals: list[int],
    expected_elapsed: float,
) -> None:
    supervisor_path = REPO_ROOT / "scripts" / "_gate_process_supervisor.py"
    spec = importlib.util.spec_from_file_location("gate_supervisor_test", supervisor_path)
    assert spec is not None and spec.loader is not None
    supervisor = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, supervisor)
    spec.loader.exec_module(supervisor)
    assert Path(supervisor.__file__).resolve() == supervisor_path.resolve()
    ticks = 0
    poll_calls: list[int | None] = []
    signals: list[tuple[int, float]] = []
    probes: list[float] = []

    def poll() -> int | None:
        poll_calls.append(returncode)
        return returncode

    def monotonic() -> float:
        return ticks * 0.05

    def sleep(seconds: float) -> None:
        nonlocal ticks
        assert seconds == 0.05
        ticks += 1
        assert ticks <= 100, "termination exceeded the five-second grace budget"

    process = SimpleNamespace(pid=43210, returncode=returncode, poll=poll)

    def killpg(process_id: int, signum: int) -> None:
        assert process_id == process.pid, "termination targeted an unowned group"
        assert signum in (0, 9, 15)
        if signum == 0:
            probes.append(monotonic())
        else:
            signals.append((signum, monotonic()))
        if (
            (missing_at == "term" and signum == 15)
            or (missing_at == "probe" and signum == 0 and ticks >= 2)
            or (missing_at == "kill" and signum == 9)
        ):
            raise ProcessLookupError(process_id)

    monkeypatch.setattr(supervisor, "os", SimpleNamespace(name="posix", killpg=killpg))
    monkeypatch.setattr(supervisor, "signal", SimpleNamespace(SIGTERM=15, SIGKILL=9))
    monkeypatch.setattr(supervisor, "time", SimpleNamespace(monotonic=monotonic, sleep=sleep))
    assert supervisor.os.name == "posix"
    assert process.poll() == returncode
    assert signals == [] and probes == [] and ticks == 0

    supervisor._terminate_child_tree(process)

    assert [signum for signum, _when in signals] == expected_signals
    assert monotonic() == pytest.approx(expected_elapsed)
    assert signals[0][1] == 0.0
    if returncode is not None:
        assert len(poll_calls) >= 2, "the helper must observe the completed leader"
        assert probes == []
        assert ticks == 0
    elif missing_at != "term":
        assert probes, "the live group must be checked during grace"
        if expected_signals[-1] == 9:
            assert signals[-1][1] == pytest.approx(5.0)


def test_streaming_supervisor_kills_resistant_orphan_after_leader_exits(
    gate: ModuleType, tmp_path: Path
) -> None:
    pid_file = tmp_path / "orphan-pid.txt"
    ready_file = tmp_path / "orphan-ready.txt"
    leader_exit_file = tmp_path / "leader-exit-time.txt"
    orphan_code = (
        "from pathlib import Path\n"
        "import signal,time\n"
        "signal.signal(signal.SIGTERM, lambda *_: None)\n"
        f"with Path({str(ready_file)!r}).open('w') as ready:\n"
        "    print('ready', file=ready, flush=True)\n"
        "time.sleep(60)\n"
    )
    leader_code = (
        "from pathlib import Path\n"
        "import subprocess,sys,time\n"
        f"child=subprocess.Popen([sys.executable, '-c', {orphan_code!r}])\n"
        "try:\n"
        f"    ready = Path({str(ready_file)!r})\n"
        "    deadline = time.monotonic() + 30.0\n"
        "    while not ready.exists() or ready.read_text().strip() != 'ready':\n"
        "        assert child.poll() is None, 'orphan exited before readiness'\n"
        "        assert time.monotonic() < deadline, 'orphan readiness timed out'\n"
        "        time.sleep(0.01)\n"
        "    assert child.poll() is None, 'ready orphan must still be alive'\n"
        "    print('child-ready', flush=True)\n"
        f"    Path({str(pid_file)!r}).write_text(str(child.pid))\n"
        f"    Path({str(leader_exit_file)!r}).write_text(str(time.monotonic()))\n"
        "    print('leader-exit', flush=True)\n"
        "except BaseException:\n"
        "    child.kill()\n"
        "    child.wait(timeout=5)\n"
        "    raise\n"
    )
    log = io.StringIO()

    started = time.monotonic()
    try:
        exit_code = gate._run_streaming_command(
            [sys.executable, "-c", leader_code],
            cwd=tmp_path,
            log=log,
            env=os.environ.copy(),
        )
        finished = time.monotonic()

        assert exit_code == 0, log.getvalue()
        assert ready_file.read_text().strip() == "ready"
        assert log.getvalue().splitlines()[-2:] == ["child-ready", "leader-exit"]
        orphan_pid = int(pid_file.read_text())
        leader_exiting = float(leader_exit_file.read_text())
        assert started <= leader_exiting <= finished
        # BF-1105 (#2230): only the cleanup, from the leader's exit to the return, is bounded. Three interpreter
        # starts and the orphan's readiness come before it, and a loaded host took more than 5 s for them. 30 s is
        # below the orphan's 60 s sleep, so a supervisor that waits for the orphan instead of killing it still fails.
        cleanup = finished - leader_exiting
        assert cleanup < 30, f"startup={leader_exiting - started:.3f}s, cleanup={cleanup:.3f}s"
        assert not _process_exists(orphan_pid)
    finally:
        if pid_file.exists():
            orphan_pid = int(pid_file.read_text())
            # BF-1030 S1c (#1967): no liveness probe here. A probe that times out raises, which would skip the
            # kill; killing a pid that is already gone is harmless (taskkill reports it, ProcessLookupError is caught).
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(orphan_pid), "/T", "/F"],
                    check=False,
                    capture_output=True,
                )
            else:
                try:
                    os.kill(orphan_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def test_supervisor_parent_death_terminates_child(tmp_path: Path) -> None:
    """The supervisor ends its command when the process it watches dies, and returns only after joining it.

    BF-1030 (#1967). The old test started a parent script that started the supervisor, so it held a handle on neither
    the supervisor nor the child. It gave the child 5 s to start and the supervisor 5 s to notice, and lost that clock
    on a loaded host (2026-09-06: the child still existed). Here the test starts the supervisor itself and gives it the
    pid of a watched process it also owns, which stands in for the parent. Once the child has written its pid, the test
    kills and reaps the watched process (on POSIX an unreaped zombie still passes the supervisor's ``os.kill(pid, 0)``
    probe), requires ``sup.wait(timeout=30) == 125``, and then requires the child to be gone. 125 is the parent-death
    path, which ends the child and waits for it before it returns (``scripts/_gate_process_supervisor.py:217-220``).
    The refusals that also return 125 (``:169-184``) start no child, so the pid-file premise fails before them.

    Modelling: the watched process is not the supervisor's OS parent; this test is. The supervisor never uses its OS
    parentage. It detects the death only through ``_parent_is_alive(parent_pid)`` (``:217``, a pid probe at
    ``:48-74``), and it reads stdin once, for the ``G`` release (``:181-184``). The wrapper passes its own pid as
    ``--parent-pid`` (``scripts/run_test_gate.py:985``).

    Cleanup. The ``finally`` creates a stop file that the child polls every 0.1 s, kills and reaps the watched
    process, closes the supervisor's stdin and gives the supervisor 10 s to return, then terminates it and waits 10 s,
    then kills it and waits 10 s. Then it looks at the child, whatever happened before: it reads the child's pid file
    and polls that pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight
    is not cut short. Each probe is bounded at 30 s; one that times out raises, ending the observation with a note,
    so the observation ends within about 40 s. The poll only looks; it never sends a signal. Each of these
    operations catches ``Exception`` and records a note. Building a note can itself still raise, and an interruption
    such as ``KeyboardInterrupt`` propagates and ends the cleanup. The notes are attached to the test's own failure, or
    fail the test when there is none. A child still alive after the poll is reported as a survivor, not prevented. On
    an unmodified supervisor that takes two faults: a supervisor ended without joining its child (killed, or
    terminated on Windows) and a stop file that could not be created. The child then lives until about 120 s after
    it published its pid (its own deadline, checked before each 0.1 s sleep), and the test reports it.
    """
    pid_file = tmp_path / "liveness-child.txt"
    stop_file = tmp_path / "stop-child.txt"
    child_code = (
        "import os, time\n"
        "from pathlib import Path\n"
        f"pid_file = Path({str(pid_file)!r})\n"
        "staging = pid_file.with_name(pid_file.name + '.tmp')\n"
        "staging.write_text(str(os.getpid()))\n"
        "os.replace(staging, pid_file)\n"
        f"stop = Path({str(stop_file)!r})\n"
        "end = time.monotonic() + 120\n"
        "while not stop.exists() and time.monotonic() < end:\n"
        "    time.sleep(0.1)\n"
    )
    supervisor = REPO_ROOT / "scripts" / "_gate_process_supervisor.py"
    watched = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    sup: subprocess.Popen[bytes] | None = None
    primary: BaseException | None = None
    try:
        sup = subprocess.Popen(
            [
                sys.executable,
                str(supervisor),
                "--parent-pid",
                str(watched.pid),
                "--",
                sys.executable,
                "-c",
                child_code,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        assert sup.stdin is not None
        sup.stdin.write(b"G")
        sup.stdin.close()
        deadline = time.monotonic() + 60
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.exists(), "premise: the supervised child never wrote its pid file within 60 s"
        child_pid = int(pid_file.read_text())

        watched.kill()
        watched.wait(timeout=10)
        try:
            exit_code: int | None = sup.wait(timeout=30)
        except subprocess.TimeoutExpired:
            exit_code = None
        assert exit_code == 125, (
            f"the supervisor {sup.pid} did not end and join its child {child_pid} within 30 s of the watched "
            f"process's death (wait returned {exit_code!r}; None is a timeout)"
        )
        assert not _process_exists(child_pid), (
            f"the supervised child {child_pid} still exists after the supervisor returned 125"
        )
    except BaseException as error:
        primary = error
        raise
    finally:
        problems: list[str] = []
        try:
            stop_file.write_text("")
        except Exception as fault:
            problems.append(f"the stop file could not be created: {fault!r}")
        try:
            if watched.poll() is None:
                watched.kill()
            watched.wait(timeout=10)
        except Exception as fault:
            problems.append(f"the watched process {watched.pid} was not reaped: {fault!r}")
        if sup is not None:
            try:
                if sup.stdin is not None:
                    sup.stdin.close()  # an unreleased supervisor reads EOF and refuses (125) without a child
            except Exception as fault:
                problems.append(f"the supervisor's stdin could not be closed: {fault!r}")
            try:
                try:
                    sup.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    sup.terminate()
                    try:
                        sup.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        sup.kill()
                        sup.wait(timeout=10)
            except Exception as fault:
                problems.append(f"the supervisor {sup.pid} was not reaped: {fault!r}")
        # Look, do not infer: whatever path ended the supervisor, the child's own pid says whether it is gone.
        try:
            if pid_file.exists():
                observed_pid = int(pid_file.read_text())
                deadline = time.monotonic() + 10
                alive = _process_exists(observed_pid)
                while alive and time.monotonic() < deadline:
                    time.sleep(0.2)
                    alive = _process_exists(observed_pid)
                if alive:
                    problems.append(f"survivor: child {observed_pid} still exists 10 s after cleanup")
            else:
                problems.append("child never wrote its pid; not observable")
        except Exception as fault:
            problems.append(f"the supervised child could not be observed: {fault!r}")
        if problems:
            if primary is not None:
                for problem in problems:
                    primary.add_note(f"BF-1030 cleanup: {problem}")
            else:
                pytest.fail("BF-1030 cleanup: " + "; ".join(problems))


def _worktree_listing(repo: Path) -> str | None:
    """``git worktree list --porcelain`` in *repo*; None when git could not read it, which a poll treats as not yet.

    BF-981: on Windows a listing that runs while ``git worktree add`` creates a worktree can exit 128 with "failed
    to read .../locked: Permission denied" (reproduced with git alone, #1815). The wrapper's own listing in
    ``_remove_materialized_gate_tree`` reads it with ``check=False`` too.
    """
    listed = subprocess.run(
        ["git", "worktree", "list", "--porcelain"], cwd=repo, capture_output=True, text=True, check=False,
    )
    return listed.stdout if listed.returncode == 0 else None


def test_wrapper_hard_death_cleans_command_worktree_registration_and_lock(
    gate: ModuleType, tmp_path: Path
) -> None:
    repo = _make_gate_repo(tmp_path)
    phase_pid_file = tmp_path / "hard-death-phase-pid.txt"
    (repo / "scripts" / "gen_config_reference.py").write_text(
        "from pathlib import Path\n"
        "import os, time\n"
        f"Path({str(phase_pid_file)!r}).write_text(str(os.getpid()))\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    (repo / "scripts" / "gen_ad_ledger.py").write_text(
        "raise SystemExit(0)\n", encoding="utf-8"
    )
    _git(
        repo,
        "add",
        "scripts/gen_config_reference.py",
        "scripts/gen_ad_ledger.py",
    )
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "hard death fixture",
    )
    wrapper_code = (
        "import importlib.util, sys\n"
        f"spec=importlib.util.spec_from_file_location('hard_death_gate', {str(SCRIPT)!r})\n"
        "module=importlib.util.module_from_spec(spec)\n"
        "sys.modules[spec.name]=module\n"
        "spec.loader.exec_module(module)\n"
        "module._running_pytest_processes=lambda: []\n"
        f"raise SystemExit(module.main(['--repo-root', {str(repo)!r}, "
        "'--preflight-only', '--label', 'hard-death']))\n"
    )
    wrapper = subprocess.Popen(
        [sys.executable, "-c", wrapper_code],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    gate_root: Path | None = None
    try:
        # BF-981: 60 s (was 15 s) for the wrapper to start, materialize its tree and start the phase. This is a premise,
        # and it was among #1815's failures at 16 workers; the cleanup's 20 s below is the behaviour, unchanged.
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            listing = _worktree_listing(repo)
            worktrees = [
                Path(line.removeprefix("worktree "))
                for line in (listing or "").splitlines()
                if line.startswith("worktree ")
                and ".probos-gate-" in line
            ]
            if phase_pid_file.exists() and worktrees:
                gate_root = worktrees[0]
                break
            time.sleep(0.05)
        assert gate_root is not None, "wrapper never entered its materialized preflight"
        phase_pid = int(phase_pid_file.read_text())

        wrapper.kill()
        wrapper.wait(timeout=10)

        deadline = time.monotonic() + 20
        listing = None
        while time.monotonic() < deadline:
            listing = _worktree_listing(repo)
            if (
                listing is not None
                and not _process_exists(phase_pid)
                and not gate_root.exists()
                and str(gate_root) not in listing
            ):
                break
            time.sleep(0.1)
        assert not _process_exists(phase_pid)
        assert not gate_root.exists()
        assert listing is not None, "the last poll could not list the worktrees, so the registration is unknown"
        assert str(gate_root) not in listing
        with gate.GateLock(gate._gate_lock_path(repo)):
            pass
    finally:
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()
        if gate_root is not None and gate_root.exists():
            gate._remove_materialized_gate_tree(repo, gate_root)


@pytest.mark.skipif(os.name == "nt", reason="POSIX signal semantics only")
def test_supervisor_posix_signal_terminates_command_and_descendant(
    tmp_path: Path,
) -> None:
    pid_file = tmp_path / "signal-pids.txt"
    descendant_code = "import time; time.sleep(60)"
    command_code = (
        "from pathlib import Path; import os,subprocess,sys,time; "
        f"child=subprocess.Popen([sys.executable, '-c', {descendant_code!r}]); "
        f"Path({str(pid_file)!r}).write_text(f'{{os.getpid()}},{{child.pid}}'); "
        "time.sleep(60)"
    )
    supervisor = REPO_ROOT / "scripts" / "_gate_process_supervisor.py"
    process = subprocess.Popen(
        [
            sys.executable,
            str(supervisor),
            "--parent-pid",
            str(os.getpid()),
            "--",
            sys.executable,
            "-c",
            command_code,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        assert process.stdin is not None
        process.stdin.write(b"G")
        process.stdin.close()
        deadline = time.monotonic() + 5
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.exists(), "the supervised POSIX process tree never started"
        command_pid, descendant_pid = [
            int(value) for value in pid_file.read_text().split(",")
        ]

        os.kill(process.pid, signal.SIGTERM)
        assert process.wait(timeout=10) == 128 + signal.SIGTERM

        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and (
            _process_exists(command_pid) or _process_exists(descendant_pid)
        ):
            time.sleep(0.05)
        assert not _process_exists(command_pid)
        assert not _process_exists(descendant_pid)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
@pytest.mark.parametrize("gate_exit", [0, 7])
def test_wave_orchestrator_verify_propagates_canonical_gate_exit(
    tmp_path: Path, gate_exit: int
) -> None:
    repo = tmp_path / f"orchestrator-{gate_exit}"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (scripts / "run_test_gate.py").write_text(
        _gate_stub_source(gate_exit),
        encoding="utf-8",
    )
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n  - id: test-wave\n    kind: main\n    status: pending\n",
        encoding="utf-8",
    )
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": "verify_build",
                "history": [],
                "verify_build_receipt": {
                    "wave_id": "stale-wave",
                    "tree": {
                        "head": "stale",
                        "index_tree": "stale",
                        "status_sha256": "stale",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(
        "/logs/\n/prompts/wave-orchestrator-state.json\n/scripts/gate-args.txt\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )

    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env["PROBOS_PYTHON"] = sys.executable
    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "verify",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )

    assert completed.returncode == gate_exit, completed.stdout + completed.stderr
    gate_arguments = (scripts / "gate-args.txt").read_text(encoding="utf-8")
    assert gate_arguments.startswith("--label wave-test-wave --receipt ")
    assert Path(gate_arguments.split("--receipt ", 1)[1]).is_file() == (
        gate_exit == 0
    )
    state = json.loads(
        (prompts / "wave-orchestrator-state.json").read_text(encoding="utf-8-sig")
    )
    if gate_exit == 0:
        assert state["verify_build_receipt"]["wave_id"] == "test-wave"
        completed = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(scripts / "wave-orchestrator.ps1"),
                "advance",
            ],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
            env=env,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        state = json.loads(
            (prompts / "wave-orchestrator-state.json").read_text(
                encoding="utf-8-sig"
            )
        )
        assert state["current_stage"] == "gate_2"
    else:
        assert "verify_build_receipt" not in state


_BF1006_REFUSALS = {
    "lost-worker": "lost a worker",
    "no-run": "TEMP volume",
    "other-volume": "TEMP volume",
    # #1876 R2-6: the manifest says "C:"; the wrapper writes one upper-cased string to both, so a case-only
    # difference is no honest receipt.
    "case-only-volume": "TEMP volume",
    # AD-1391 S3b (#1968): a selected receipt is refused by name, before its missing schema_version is read.
    "selected": "selected-subset receipt",
}


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
@pytest.mark.parametrize("defect", sorted(_BF1006_REFUSALS))
def test_wave_orchestrator_verify_refuses_a_receipt_with_a_lost_worker_or_no_temp_volume(
    tmp_path: Path, defect: str
) -> None:
    """BF-1006 (#1870): the receipt validator checks the new fields; seeing them written is not enough. AD-1391 S3b
    (#1968) adds the selected receipt, which the validator refuses by name."""
    repo = tmp_path / f"orchestrator-{defect}"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (scripts / "run_test_gate.py").write_text(
        _gate_stub_source(0, defect=defect), encoding="utf-8"
    )
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n  - id: test-wave\n    kind: main\n    status: pending\n",
        encoding="utf-8",
    )
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": "verify_build",
                "history": [],
                "verify_build_receipt": {
                    "wave_id": "stale-wave",
                    "tree": {
                        "head": "stale",
                        "index_tree": "stale",
                        "status_sha256": "stale",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(
        "/logs/\n/prompts/wave-orchestrator-state.json\n/scripts/gate-args.txt\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )
    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env["PROBOS_PYTHON"] = sys.executable

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "verify",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )

    assert completed.returncode == 5, completed.stdout + completed.stderr
    assert "receipt validation failed" in completed.stderr
    assert _BF1006_REFUSALS[defect] in completed.stderr
    gate_arguments = (scripts / "gate-args.txt").read_text(encoding="utf-8")
    assert not Path(gate_arguments.split("--receipt ", 1)[1]).exists(), "a refused receipt is removed"


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_rejects_zero_exit_without_gate_artifacts(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "orchestrator-no-artifacts"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (scripts / "run_test_gate.py").write_text(
        "raise SystemExit(0)\n", encoding="utf-8"
    )
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n  - id: test-wave\n    kind: main\n    status: pending\n",
        encoding="utf-8",
    )
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": "verify_build",
                "history": [],
            }
        ),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(
        "/logs/\n/prompts/wave-orchestrator-state.json\n", encoding="utf-8"
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = sys.executable

    completed = _run_orchestrator(repo, env, "verify")
    state = json.loads(
        (prompts / "wave-orchestrator-state.json").read_text(encoding="utf-8-sig")
    )

    assert completed.returncode == 5
    assert "did not create" in completed.stderr.lower()
    assert "verify_build_receipt" not in state


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_rejects_staged_index_before_full_gate(
    tmp_path: Path,
) -> None:
    repo, _remote, env = _make_push_orchestrator_repo(tmp_path)
    (repo / "staged.txt").write_text("not committed\n", encoding="utf-8")
    _git(repo, "add", "staged.txt")

    completed = _run_orchestrator(repo, env, "verify")
    state = json.loads(
        (repo / "prompts" / "wave-orchestrator-state.json").read_text(
            encoding="utf-8-sig"
        )
    )

    assert completed.returncode == 2
    assert "index to equal the committed head tree" in completed.stderr.lower()
    assert "verify_build_receipt" not in state
    assert not (repo / "scripts" / "gate-args.txt").exists()


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_rejects_tampered_gate_artifact_before_advance(
    tmp_path: Path,
) -> None:
    repo, _remote, env = _make_push_orchestrator_repo(tmp_path)
    assert _run_orchestrator(repo, env, "verify").returncode == 0
    state_path = repo / "prompts" / "wave-orchestrator-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    receipt_path = repo / state["verify_build_receipt"]["artifact"]["path"]
    receipt_path.write_text("{}\n", encoding="utf-8")

    completed = _run_orchestrator(repo, env, "advance")

    assert completed.returncode == 2
    assert "artifact hash changed" in completed.stderr.lower()
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    assert state["current_stage"] == "verify_build"


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_rejects_inconsistent_junit_extra_reports(
    tmp_path: Path,
) -> None:
    repo, _remote, env = _make_push_orchestrator_repo(tmp_path)
    assert _run_orchestrator(repo, env, "verify").returncode == 0
    state_path = repo / "prompts" / "wave-orchestrator-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    receipt_path = repo / state["verify_build_receipt"]["artifact"]["path"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["junit"]["totals"]["extra_reports"] = 999
    receipt_path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
    state["verify_build_receipt"]["artifact"]["sha256"] = hashlib.sha256(
        receipt_path.read_bytes()
    ).hexdigest()
    state_path.write_text(json.dumps(state), encoding="utf-8")

    completed = _run_orchestrator(repo, env, "advance")

    assert completed.returncode == 2
    assert "junit totals are absent, red, or inconsistent" in completed.stderr.lower()
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    assert state["current_stage"] == "verify_build"


def _make_push_orchestrator_repo(tmp_path: Path) -> tuple[Path, Path, dict[str, str]]:
    repo = tmp_path / "orchestrator-push"
    remote = tmp_path / "remote.git"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (scripts / "run_test_gate.py").write_text(
        _gate_stub_source(0), encoding="utf-8"
    )
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n  - id: test-wave\n    kind: main\n    status: pending\n",
        encoding="utf-8",
    )
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": "verify_build",
                "history": [],
            }
        ),
        encoding="utf-8",
    )
    (repo / ".gitignore").write_text(
        "/logs/\n/prompts/wave-orchestrator-state.json\n/scripts/gate-args.txt\n",
        encoding="utf-8",
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )
    subprocess.run(
        ["git", "init", "--bare", "-q", str(remote)],
        check=True,
        capture_output=True,
    )
    _git(repo, "remote", "add", "origin", str(remote))
    _git(repo, "push", "-q", "-u", "origin", "HEAD")
    env = os.environ.copy()
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    env["PROBOS_PYTHON"] = sys.executable
    return repo, remote, env


def _run_orchestrator(
    repo: Path, env: dict[str, str], command: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(repo / "scripts" / "wave-orchestrator.ps1"),
            command,
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_push_requires_matching_receipt_and_remote_commit(
    tmp_path: Path,
) -> None:
    repo, _remote, env = _make_push_orchestrator_repo(tmp_path)
    state_path = repo / "prompts" / "wave-orchestrator-state.json"

    assert _run_orchestrator(repo, env, "verify").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    assert state["current_stage"] == "push"
    assert state["verify_build_receipt"]["wave_id"] == "test-wave"

    blocked = _run_orchestrator(repo, env, "advance")
    assert blocked.returncode == 2
    assert "push receipt" in blocked.stderr.lower()

    pushed = _run_orchestrator(repo, env, "verify")
    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    upstream = subprocess.check_output(
        ["git", "rev-parse", "@{upstream}"], cwd=repo, text=True
    ).strip()
    assert state["push_receipt"]["commit"] == head == upstream

    advanced = _run_orchestrator(repo, env, "advance")
    assert advanced.returncode == 0, advanced.stdout + advanced.stderr
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    assert state["current_stage"] == "gate_3"


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_push_rejects_commit_created_after_gate(
    tmp_path: Path,
) -> None:
    repo, _remote, env = _make_push_orchestrator_repo(tmp_path)

    assert _run_orchestrator(repo, env, "verify").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    upstream_before = subprocess.check_output(
        ["git", "rev-parse", "@{upstream}"], cwd=repo, text=True
    ).strip()
    (repo / "ungated.txt").write_text("ungated\n", encoding="utf-8")
    _git(repo, "add", "ungated.txt")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "ungated",
    )

    blocked = _run_orchestrator(repo, env, "verify")

    assert blocked.returncode == 2
    assert "gate receipt is stale" in blocked.stderr.lower()
    assert subprocess.check_output(
        ["git", "rev-parse", "@{upstream}"], cwd=repo, text=True
    ).strip() == upstream_before
    assert subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip() != upstream_before


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_push_race_cannot_publish_concurrent_commit(
    tmp_path: Path,
) -> None:
    repo, remote, env = _make_push_orchestrator_repo(tmp_path)
    assert _run_orchestrator(repo, env, "verify").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    gated_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    branch = subprocess.check_output(
        ["git", "branch", "--show-current"], cwd=repo, text=True
    ).strip()
    remote_ref = subprocess.check_output(
        ["git", "config", "--get", f"branch.{branch}.merge"], cwd=repo, text=True
    ).strip()
    assert remote_ref.startswith("refs/heads/")
    assert subprocess.check_output(
        ["git", "--git-dir", str(remote), "rev-parse", remote_ref], text=True
    ).strip() == gated_commit
    real_git = shutil.which("git")
    assert real_git is not None
    interceptor_marker = repo / ".git" / "race-interceptor-executed"
    commit_marker = repo / ".git" / "race-committed"
    push_marker = repo / ".git" / "race-push-exit"
    wrapper_dir = tmp_path / "git-wrapper"
    wrapper_dir.mkdir()
    wrapper_script = wrapper_dir / "push_race.py"
    wrapper_script.write_text(
        "from pathlib import Path\n"
        "import os, subprocess, sys\n"
        "repo = Path(os.environ['RACE_REPO'])\n"
        "git = os.environ['REAL_GIT']\n"
        "arguments = sys.argv[1:]\n"
        "if os.name == 'nt':\n"
        "    arguments = ['HEAD^{tree}' if argument == 'HEAD{tree}' else argument "
        "for argument in arguments]\n"
        "is_push = arguments[:1] == ['-C'] and arguments[2:3] == ['push']\n"
        "marker = repo / '.git' / 'race-interceptor-executed'\n"
        "if is_push and not marker.exists():\n"
        "    marker.write_text('started', encoding='utf-8')\n"
        "    (repo / 'concurrent.txt').write_text('concurrent\\n', encoding='utf-8')\n"
        "    subprocess.run([git, '-C', str(repo), 'add', 'concurrent.txt'], check=True)\n"
        "    subprocess.run([git, '-C', str(repo), '-c', 'user.name=ProbOS Tests', "
        "'-c', 'user.email=tests@probos.invalid', 'commit', '-q', '-m', "
        "'concurrent'], check=True)\n"
        "    commit = subprocess.check_output([git, '-C', str(repo), 'rev-parse', 'HEAD'], "
        "text=True).strip()\n"
        "    (repo / '.git' / 'race-committed').write_text(commit, encoding='utf-8')\n"
        "completed = subprocess.run([git, *arguments])\n"
        "if is_push:\n"
        "    (repo / '.git' / 'race-push-exit').write_text("
        "str(completed.returncode), encoding='utf-8')\n"
        "raise SystemExit(completed.returncode)\n",
        encoding="utf-8",
        newline="\n",
    )
    if os.name == "nt":
        (wrapper_dir / "git.cmd").write_text(
            f'@echo off\n"{sys.executable}" "%~dp0push_race.py" %*\n'
            'exit /b %errorlevel%\n',
            encoding="utf-8",
            newline="\n",
        )
    else:
        wrapper = wrapper_dir / "git"
        wrapper.write_text(
            "#!/bin/sh\n"
            f"exec {shlex.quote(sys.executable)} "
            f'{shlex.quote(str(wrapper_script))} "$@"\n',
            encoding="utf-8",
            newline="\n",
        )
        wrapper.chmod(0o755)
    env["PATH"] = str(wrapper_dir) + os.pathsep + env.get("PATH", "")
    env["REAL_GIT"] = real_git
    env["RACE_REPO"] = str(repo)

    pushed = _run_orchestrator(repo, env, "verify")

    assert interceptor_marker.is_file(), pushed.stdout + pushed.stderr
    assert commit_marker.is_file(), pushed.stdout + pushed.stderr
    assert push_marker.is_file(), pushed.stdout + pushed.stderr
    assert push_marker.read_text(encoding="utf-8") == "0"
    local_commit = subprocess.check_output(
        [real_git, "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    assert local_commit != gated_commit
    assert commit_marker.read_text(encoding="utf-8") == local_commit
    remote_commit = subprocess.check_output(
        [real_git, "--git-dir", str(remote), "rev-parse", remote_ref], text=True
    ).strip()
    assert pushed.returncode == 3, pushed.stdout + pushed.stderr
    assert "git tree changed" in pushed.stderr.lower()
    state = json.loads(
        (repo / "prompts" / "wave-orchestrator-state.json").read_text(
            encoding="utf-8-sig"
        )
    )
    assert state.get("push_receipt") is None
    assert remote_commit == gated_commit
    assert remote_commit != local_commit


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_push_ignores_remote_push_refspec_redirect(
    tmp_path: Path,
) -> None:
    repo, remote, env = _make_push_orchestrator_repo(tmp_path)
    assert _run_orchestrator(repo, env, "verify").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    (repo / "committed.txt").write_text("gated\n", encoding="utf-8")
    _git(repo, "add", "committed.txt")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "gated commit",
    )
    state_path = repo / "prompts" / "wave-orchestrator-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8-sig"))
    state["current_stage"] = "verify_build"
    state.pop("verify_build_receipt", None)
    state_path.write_text(json.dumps(state), encoding="utf-8")
    assert _run_orchestrator(repo, env, "verify").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    assert _run_orchestrator(repo, env, "advance").returncode == 0
    _git(repo, "config", "remote.origin.push", "HEAD:refs/heads/other")

    pushed = _run_orchestrator(repo, env, "verify")

    assert pushed.returncode == 0, pushed.stdout + pushed.stderr
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    merge_ref = subprocess.check_output(
        [
            "git",
            "config",
            "--get",
            f"branch.{subprocess.check_output(['git', 'branch', '--show-current'], cwd=repo, text=True).strip()}.merge",
        ],
        cwd=repo,
        text=True,
    ).strip()
    main = subprocess.check_output(
        ["git", "--git-dir", str(remote), "rev-parse", merge_ref],
        text=True,
    ).strip()
    other = subprocess.run(
        ["git", "--git-dir", str(remote), "rev-parse", "refs/heads/other"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert main == head
    assert other.returncode != 0


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
@pytest.mark.parametrize("receipt", [None, "stale"])
def test_wave_orchestrator_advance_rejects_missing_or_stale_gate_receipt(
    tmp_path: Path, receipt: str | None
) -> None:
    repo = tmp_path / f"orchestrator-receipt-{receipt}"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n  - id: test-wave\n    kind: main\n    status: pending\n",
        encoding="utf-8",
    )
    state: dict[str, object] = {
        "current_wave": "test-wave",
        "current_stage": "verify_build",
        "history": [],
    }
    if receipt is not None:
        state["verify_build_receipt"] = {
            "wave_id": "test-wave",
            "tree": {
                "head": "stale",
                "index_tree": "stale",
                "status_sha256": "stale",
            },
        }
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(state), encoding="utf-8"
    )
    (repo / ".gitignore").write_text(
        "/prompts/wave-orchestrator-state.json\n", encoding="utf-8"
    )
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = sys.executable

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "advance",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )

    assert completed.returncode == 2
    assert "receipt" in completed.stderr.lower()
    persisted = json.loads(
        (prompts / "wave-orchestrator-state.json").read_text(encoding="utf-8-sig")
    )
    assert persisted["current_stage"] == "verify_build"


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_precheck_rejects_each_missing_prompt_pattern(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "orchestrator-missing-pattern"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (prompts / "present.md").write_text("present\n", encoding="utf-8")
    (prompts / "wave-plan.yaml").write_text(
        "waves:\n"
        "  - id: test-wave\n"
        "    kind: main\n"
        "    status: pending\n"
        "    prompt_paths:\n"
        "      - prompts/present.md\n"
        "      - prompts/missing.md\n",
        encoding="utf-8",
    )
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": "precheck",
                "history": [],
            }
        ),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = sys.executable

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "verify",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env=env,
    )

    assert completed.returncode == 2
    assert "prompts/missing.md" in completed.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
def test_wave_orchestrator_verify_without_active_wave_is_nonzero(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "orchestrator-no-wave"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {"current_wave": None, "current_stage": "idle", "history": []}
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "verify",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert completed.returncode == 2
    assert "No active wave" in completed.stderr


@pytest.mark.skipif(shutil.which("pwsh") is None, reason="PowerShell unavailable")
@pytest.mark.parametrize(
    ("plan", "stage", "expected_message"),
    [
        ("waves: []\n", "verify_outputs", "absent from wave-plan.yaml"),
        (
            "waves:\n  - id: test-wave\n    kind: meta\n    status: pending\n",
            "verify_outputs",
            "no expected outputs",
        ),
        ("not: [valid\n", "verify_outputs", "parser failed"),
    ],
)
def test_wave_orchestrator_verify_fails_closed_on_invalid_plan_state(
    tmp_path: Path, plan: str, stage: str, expected_message: str
) -> None:
    repo = tmp_path / "orchestrator-invalid"
    scripts = repo / "scripts"
    prompts = repo / "prompts"
    scripts.mkdir(parents=True)
    prompts.mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "wave-orchestrator.ps1", scripts)
    shutil.copy2(REPO_ROOT / "scripts" / "resolve-python.ps1", scripts)
    (prompts / "wave-plan.yaml").write_text(plan, encoding="utf-8")
    (prompts / "wave-orchestrator-state.json").write_text(
        json.dumps(
            {
                "current_wave": "test-wave",
                "current_stage": stage,
                "history": [],
            }
        ),
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PROBOS_PYTHON"] = sys.executable

    completed = subprocess.run(
        [
            "pwsh",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(scripts / "wave-orchestrator.ps1"),
            "verify",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )

    assert completed.returncode != 0
    assert expected_message.lower() in (completed.stdout + completed.stderr).lower()


# ---------------------------------------------------------------------------
# Report-only duration budget (P0.5 timing / P3.1): measurement, never authority.
#
# The budget lives in the manifest, so the receipt's manifest hash covers it like
# any other manifest field. What it must not change is the outcome: no exit code,
# not the manifest's ``error`` or ``summary``, not whether a receipt is issued,
# and not the receipt's own keys, status semantics or validation.
# ---------------------------------------------------------------------------

_BUDGET_LINE = "DURATION BUDGET (report-only):"
_RECEIPT_KEYS = {
    "schema_version",
    "label",
    "finished_at",
    "status",
    "tree",
    "manifest",
    "junit",
    "collection",
    "run",  # BF-1006 (#1870): the TEMP volume
}
_CLEAN_RECEIPT_STATUS = {
    "preflight_exit_code": 0,
    "preflight_only": False,
    "pytest_exit_code": 0,
    "tree_changed": False,
    "wrapper_exit_code": 0,
}
_COLLECTION_ARTIFACT_KEYS = {
    "schema_version",
    "collection_count",
    "collection_sha256",
    "collected_nodeids",
    "collected_files",
    "executed_nodeids",
    "worker_execution_counts",
}


def _commit_paths(repo: Path, *paths: str, message: str) -> None:
    _git(repo, "add", *paths)
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "commit",
        "-q",
        "-m",
        message,
    )


def _budget_console_lines(console: str) -> list[str]:
    return [line for line in console.splitlines() if line.startswith(_BUDGET_LINE)]


def _assert_budget_line_is_clean(
    gate: ModuleType, console: str, manifest: dict[str, object], repo: Path
) -> str:
    lines = console.splitlines()
    budget_lines = _budget_console_lines(console)
    assert len(budget_lines) == 1, "exactly one budget line"
    final = [index for index, line in enumerate(lines) if line.startswith("Gate exit=")]
    assert len(final) == 1 and lines.index(budget_lines[0]) < final[0]
    log_text = (repo / str(manifest["log_path"])).read_text(encoding="utf-8")
    assert _BUDGET_LINE not in log_text, "the budget line is console-only"
    assert gate._SUMMARY_RE.search(budget_lines[0]) is None
    return budget_lines[0]


def test_main_reports_a_duration_budget_without_changing_the_gate_outcome(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_budget_probe.py").write_text(
        "import time\n\n\n"
        "def test_sleeps_past_the_lowered_budget():\n    time.sleep(0.9)\n\n\n"
        "def test_is_quick():\n    assert True\n",
        encoding="utf-8",
    )
    _commit_paths(repo, "tests/test_budget_probe.py", message="budget probe")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )
    helper = gate._load_gate_timing()
    monkeypatch.setattr(helper, "_DURATION_BUDGET_TEST_SECONDS", 0.5)
    monkeypatch.setattr(helper, "_DURATION_BUDGET_FILE_SECONDS", 0.6)
    receipt_path = repo / "logs" / "gates" / "budget.receipt.json"

    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--workers",
            "1",
            "--label",
            "budget",
            "--receipt",
            str(receipt_path),
        ]
    )
    console = capsys.readouterr().out
    gates_dir = repo / "logs" / "gates"
    manifest = _only_manifest(repo)
    manifest_path = next(
        path
        for path in gates_dir.glob("*.json")
        if not path.name.endswith((".receipt.json", ".collection.json"))
    )
    worker_dirs = list(gates_dir.glob("*.collection-workers"))
    assert len(worker_dirs) == 1 and (worker_dirs[0] / "gw0.json").is_file()
    worker = json.loads((worker_dirs[0] / "gw0.json").read_text(encoding="utf-8"))
    budget = manifest["duration_budget"]

    # The outcome fields are what they would be without a budget. The manifest (and
    # so the manifest hash the receipt records) legitimately carries the budget.
    assert exit_code == 0
    assert manifest["wrapper_exit_code"] == 0 and manifest["error"] == ""
    assert str(manifest["summary"]).startswith("2 passed")
    assert manifest["duration_budget_skipped"] is None
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == _RECEIPT_KEYS
    assert receipt["status"] == _CLEAN_RECEIPT_STATUS
    assert receipt["manifest"]["sha256"] == gate._sha256_file(manifest_path)
    assert "duration_budget" not in receipt_path.read_text(encoding="utf-8")
    collection = json.loads((repo / receipt["collection"]["path"]).read_text("utf-8"))
    assert set(collection) == _COLLECTION_ARTIFACT_KEYS

    # The measurement happened, and the breach it found is only reported.
    assert worker["schema_version"] == 1 and worker["timing"]["version"] == 1
    assert set(worker["timing"]["files"]) == {"tests/test_budget_probe.py"}
    assert isinstance(budget, dict) and budget["error"] is None
    assert budget["report_only"] is True and budget["busy_source"] == "timestamps"
    assert budget["thresholds"]["test_seconds"] == 0.5
    assert [item["id"] for item in budget["slow_tests"]["items"]] == [
        "tests/test_budget_probe.py::test_sleeps_past_the_lowered_budget"
    ]
    assert budget["slow_files"]["count"] == 1
    flagged = budget["slow_files"]["items"][0]
    assert flagged["file"] == "tests/test_budget_probe.py"
    assert flagged["over_file_seconds"] is True
    assert budget["critical_path"]["worker"] == "gw0"
    assert budget["critical_path"]["file"] == "tests/test_budget_probe.py"

    line = _assert_budget_line_is_clean(gate, console, manifest, repo)
    assert "1 test(s) over 0.5s" in line and "critical path gw0" in line

    if shutil.which("pwsh") is not None:
        parsed = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "$m = Get-Content -Raw -LiteralPath "
                f"'{manifest_path}' | ConvertFrom-Json -AsHashtable; "
                "[string]$m.duration_budget.slow_tests.count",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert parsed.stdout.strip() == "1", parsed.stderr


_STUB_JUNIT = (
    '<testsuites><testsuite tests="2" failures="0" errors="0" skipped="1" '
    'time="0.02"><testcase name="one" /><testcase name="two"><skipped /></testcase>'
    "</testsuite></testsuites>"
)


def _stub_gate(
    gate: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    *,
    pytest_exit: int = 0,
    validation_fails: bool = False,
    write_junit: bool = True,
) -> None:
    """A gate whose pytest phase and collection validation are stubs (no real run)."""
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate,
        "_preflight_specs",
        lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])],
    )

    def full_command(**kwargs: object) -> list[str]:
        junit = Path(str(kwargs["junit_path"]))
        write = (
            f"Path({str(junit)!r}).write_text({_STUB_JUNIT!r}); " if write_junit else ""
        )
        code = (
            "import sys; from pathlib import Path; "
            f"{write}print('1 passed, 1 skipped in 0.02s'); sys.exit({pytest_exit})"
        )
        return [sys.executable, "-c", code]

    def collection_validation(
        _directory: Path, artifact: Path, **_kwargs: object
    ) -> object:
        if validation_fails:
            raise RuntimeError("pytest collection evidence is incomplete")
        artifact.write_text("{}\n", encoding="utf-8")
        return gate.CollectionTotals(nodes=2, workers=16, sha256="fixture", workers_lost=0)

    monkeypatch.setattr(gate, "_build_full_command", full_command)
    monkeypatch.setattr(gate, "_validate_collection_manifests", collection_validation)


class _Unprintable(Exception):
    """An exception whose ``str()`` fails, as a broken ``__str__`` does."""

    def __str__(self) -> str:
        raise RuntimeError("str() of this exception raises")


class _UnprintableExit(Exception):
    def __str__(self) -> str:
        raise SystemExit(9)


@pytest.mark.parametrize(
    "failure", ["inner-raises", "system-exit", "unprintable-exception"]
)
def test_main_duration_budget_failure_leaves_every_outcome_field_unchanged(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    failure: str,
) -> None:
    repo = _make_gate_repo(tmp_path)
    _stub_gate(gate, monkeypatch)
    helper = gate._load_gate_timing()

    def raising(error: BaseException) -> object:
        def build(*_args: object, **_kwargs: object) -> dict[str, object]:
            raise error

        return build

    if failure == "inner-raises":
        monkeypatch.setattr(helper, "build_duration_budget", raising(RuntimeError("budget exploded")))
        expected_error = "RuntimeError: budget exploded"
    elif failure == "system-exit":
        monkeypatch.setattr(helper, "build_duration_budget", raising(SystemExit(3)))
        expected_error = "SystemExit: 3"
    else:
        monkeypatch.setattr(helper, "build_duration_budget", raising(_Unprintable()))
        expected_error = "_Unprintable: <unprintable>"
    receipt_path = repo / "logs" / "gates" / "isolated.receipt.json"

    exit_code = gate.main(
        [
            "--repo-root",
            str(repo),
            "--label",
            "isolated",
            "--receipt",
            str(receipt_path),
        ]
    )
    console = capsys.readouterr().out
    manifest = _only_manifest(repo)

    assert exit_code == 0 and manifest["wrapper_exit_code"] == 0
    assert manifest["error"] == ""
    assert manifest["summary"] == "1 passed, 1 skipped in 0.02s"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == _RECEIPT_KEYS
    assert receipt["status"] == _CLEAN_RECEIPT_STATUS
    assert "duration_budget" not in receipt_path.read_text(encoding="utf-8")
    budget = manifest["duration_budget"]
    assert isinstance(budget, dict)
    assert set(budget) == {"version", "report_only", "error"}
    assert budget["version"] == 1 and budget["report_only"] is True
    assert str(budget["error"]).startswith(expected_error)
    line = _assert_budget_line_is_clean(gate, console, manifest, repo)
    assert "unavailable" in line


@pytest.mark.parametrize(
    "failure",
    [
        "inner-raises",
        "not-strict-json",
        "helper-cannot-load",
        "system-exit",
        "generator-exit",
        "unprintable-exception",
        "unprintable-system-exit",
    ],
)
def test_every_failure_shape_becomes_an_error_record_not_an_exception(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    helper = gate._load_gate_timing()
    errors: dict[str, BaseException] = {
        "inner-raises": RuntimeError("budget exploded"),
        "system-exit": SystemExit(3),
        "generator-exit": GeneratorExit(),
        "unprintable-exception": _Unprintable(),
        "unprintable-system-exit": _UnprintableExit(),
    }
    expected = {
        "inner-raises": "RuntimeError: budget exploded",
        "system-exit": "SystemExit: 3",
        "generator-exit": "GeneratorExit: ",
        "unprintable-exception": "_Unprintable: <unprintable>",
        "unprintable-system-exit": "_UnprintableExit: <unprintable>",
        "not-strict-json": "ValueError: ",
        "helper-cannot-load": "FileNotFoundError: gate timing helper vanished",
    }[failure]
    if failure in errors:

        def build(*_args: object, **_kwargs: object) -> dict[str, object]:
            raise errors[failure]

        monkeypatch.setattr(helper, "build_duration_budget", build)
    elif failure == "not-strict-json":
        monkeypatch.setattr(
            helper,
            "build_duration_budget",
            lambda *_a, **_k: {"version": 1, "seconds": float("nan")},
        )
    else:

        def cannot_load() -> ModuleType:
            raise FileNotFoundError("gate timing helper vanished")

        monkeypatch.setattr(gate, "_load_gate_timing", cannot_load)

    budget = gate._compute_duration_budget(
        Path("run.xml"), Path("workers"), expected_workers=1
    )

    assert set(budget) == {"version", "report_only", "error"}
    assert budget["version"] == 1 and budget["report_only"] is True
    assert str(budget["error"]).startswith(expected)


def test_the_receipt_keeps_its_keys_and_status_and_its_manifest_hash_covers_the_budget(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The budget is in the manifest, so the receipt's manifest hash covers it like
    any other manifest field. The receipt itself is the same either way."""
    _stub_gate(gate, monkeypatch)
    arguments = ["--label", "hash", "--workers", "16"]
    (tmp_path / "with").mkdir()
    (tmp_path / "without").mkdir()
    with_budget = _make_gate_repo(tmp_path / "with")
    without_budget = _make_gate_repo(tmp_path / "without")
    receipts: dict[str, dict] = {}
    manifests: dict[str, Path] = {}
    for name, repo in (("with", with_budget), ("without", without_budget)):
        if name == "without":
            monkeypatch.setattr(
                gate,
                "_duration_budget_outcome",
                lambda **_kwargs: (None, "left out for this comparison"),
            )
        receipt_path = repo / "logs" / "gates" / f"{name}.receipt.json"
        code = gate.main(
            ["--repo-root", str(repo), *arguments, "--receipt", str(receipt_path)]
        )
        assert code == 0, name
        receipts[name] = json.loads(receipt_path.read_text(encoding="utf-8"))
        manifests[name] = repo / receipts[name]["manifest"]["path"]
    budgeted = json.loads(manifests["with"].read_text(encoding="utf-8"))
    bare = json.loads(manifests["without"].read_text(encoding="utf-8"))
    assert isinstance(budgeted["duration_budget"], dict), "premise: a budget was written"
    assert bare["duration_budget"] is None, "premise: none was written"

    # Same receipt shape, status semantics and evidence totals either way.
    assert set(receipts["with"]) == set(receipts["without"]) == _RECEIPT_KEYS
    assert receipts["with"]["status"] == receipts["without"]["status"] == _CLEAN_RECEIPT_STATUS
    assert receipts["with"]["junit"]["totals"] == receipts["without"]["junit"]["totals"]
    assert receipts["with"]["collection"]["totals"] == receipts["without"]["collection"]["totals"]

    # The hash is the manifest's hash, budget included: change only the budget and
    # the receipt no longer matches.
    scratch = tmp_path / "scratch.json"

    def manifest_hash(payload: dict) -> str:
        scratch.write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        return gate._sha256_file(scratch)

    recorded = receipts["with"]["manifest"]["sha256"]
    assert gate._sha256_file(manifests["with"]) == recorded
    assert manifest_hash(budgeted) == recorded, "premise: a faithful round trip"
    budgeted["duration_budget"] = None
    assert manifest_hash(budgeted) != recorded


@pytest.mark.parametrize(
    ("mode", "reason", "exit_code"),
    [
        ("preflight-only", "preflight-only run", 0),
        ("no-junit-report", "pytest produced no JUnit report", 5),
        ("validation-failed", "collection validation did not succeed", 5),
        ("pytest-red", "collection validation did not succeed", 1),
    ],
    ids=["preflight-only", "no-junit-report", "validation-failed", "pytest-red"],
)
def test_main_duration_budget_is_null_with_a_reason_unless_validation_succeeded(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
    reason: str,
    exit_code: int,
) -> None:
    repo = _make_gate_repo(tmp_path)
    _stub_gate(
        gate,
        monkeypatch,
        pytest_exit=1 if mode == "pytest-red" else 0,
        validation_fails=mode == "validation-failed",
        write_junit=mode != "no-junit-report",
    )
    helper = gate._load_gate_timing()
    reads: list[str] = []

    def reading(name: str) -> object:
        def read(*_args: object, **_kwargs: object) -> object:
            reads.append(name)
            raise AssertionError(f"{name} ran although validation did not succeed")

        return read

    monkeypatch.setattr(helper, "build_duration_budget", reading("build_duration_budget"))
    monkeypatch.setattr(helper, "load_worker_evidence", reading("load_worker_evidence"))
    arguments = ["--repo-root", str(repo), "--label", mode]
    if mode == "preflight-only":
        arguments.append("--preflight-only")

    code = gate.main(arguments)
    console = capsys.readouterr().out
    manifest = _only_manifest(repo)

    assert code == exit_code and manifest["wrapper_exit_code"] == exit_code
    if mode == "no-junit-report":
        assert manifest["junit_path"] is None, "premise: no JUnit report exists"
    elif mode != "preflight-only":
        assert manifest["junit_path"] is not None, "premise: a JUnit report exists"
    assert "duration_budget" in manifest and manifest["duration_budget"] is None
    assert manifest["duration_budget_skipped"] == reason
    assert reads == [], "the workers directory is not read without a validated collection"
    assert _budget_console_lines(console) == []
    assert "Gate exit=" in console


def test_main_stops_the_gate_clock_before_the_advisory_budget_runs(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime, timedelta, timezone

    repo = _make_gate_repo(tmp_path)
    _stub_gate(gate, monkeypatch)

    def slow_budget(*_args: object, **_kwargs: object) -> dict[str, object]:
        time.sleep(1.2)
        return {"version": 1, "report_only": True, "error": None}

    monkeypatch.setattr(gate, "_compute_duration_budget", slow_budget)
    started = time.monotonic()

    code = gate.main(["--repo-root", str(repo), "--label", "clock"])
    wall = time.monotonic() - started
    finished = datetime.now(timezone.utc)
    manifest = _only_manifest(repo)

    assert code == 0 and isinstance(manifest["duration_budget"], dict), "premise: the slow budget ran"
    assert float(manifest["elapsed_seconds"]) + 1.0 <= wall
    recorded = datetime.fromisoformat(str(manifest["finished_at"]))
    assert finished - recorded >= timedelta(seconds=1.0)


def test_safe_exception_text_never_raises_and_is_capped(gate: ModuleType) -> None:
    assert gate._safe_exception_text(ValueError("bad value")) == "ValueError: bad value"
    assert gate._safe_exception_text(SystemExit(3)) == "SystemExit: 3"
    assert gate._safe_exception_text(_Unprintable()) == "_Unprintable: <unprintable>"
    assert gate._safe_exception_text(_UnprintableExit()) == "_UnprintableExit: <unprintable>"
    long = gate._safe_exception_text(ValueError("x" * 5000))
    assert len(long) == gate._DURATION_BUDGET_ERROR_LIMIT and long.startswith("ValueError: xxx")


def test_a_keyboard_interrupt_is_never_turned_into_an_error_record(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    helper = gate._load_gate_timing()

    class InterruptedWhilePrinting(Exception):
        def __str__(self) -> str:
            raise KeyboardInterrupt

    def interrupted(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise KeyboardInterrupt

    def interrupted_while_printing(*_args: object, **_kwargs: object) -> dict[str, object]:
        raise InterruptedWhilePrinting()

    for build in (interrupted, interrupted_while_printing):
        monkeypatch.setattr(helper, "build_duration_budget", build)
        with pytest.raises(KeyboardInterrupt):
            gate._compute_duration_budget(Path("run.xml"), Path("workers"), expected_workers=1)


def test_the_budget_is_built_from_exactly_the_validated_worker_files(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    helper = gate._load_gate_timing()
    seen: list[object] = []

    def build(junit: Path, directory: Path, worker_ids: object = None) -> dict[str, object]:
        seen.append(worker_ids)
        return {"version": 1}

    monkeypatch.setattr(helper, "build_duration_budget", build)

    gate._compute_duration_budget(Path("run.xml"), Path("workers"), expected_workers=3)

    assert seen == [["gw0", "gw1", "gw2"]]


def test_gate_result_ends_with_eight_trailing_optional_fields(gate: ModuleType) -> None:
    """Formerly ``test_gate_result_ends_with_seven_trailing_optional_fields`` (before that ``..._four_...``). BF-1006
    (#1870) added ``temp_volume`` and ``worker_exit_log_path`` after the two duration-budget fields; BF-1030 (#1967)
    adds the flake record's three inputs after them; AD-1391 S3a1 (#1968) adds ``serial_pass``, the serial pass's
    record, last. Every earlier field stays required, so no existing constructor changes."""
    import dataclasses

    fields = dataclasses.fields(gate.GateResult)

    assert all(field.default is dataclasses.MISSING for field in fields[:-8])
    assert [field.name for field in fields[-8:]] == [
        "duration_budget",
        "duration_budget_skipped",
        "temp_volume",
        "worker_exit_log_path",
        "tested_tree",
        "failed_nodeids",
        "flake_listed",
        "serial_pass",
    ]
    assert [field.default for field in fields[-8:]] == [None] * 8


def test_read_failed_nodeids_tells_no_record_from_no_failure(gate: ModuleType, tmp_path: Path) -> None:
    """BF-1030 (#1967): only a file the controller wrote says what failed; anything else is unknown (None)."""
    path = tmp_path / "run.failures.jsonl"
    assert gate._read_failed_nodeids(path) is None, "no file is no record, never 'none failed'"
    path.write_text("", encoding="utf-8")
    assert gate._read_failed_nodeids(path) == []
    path.write_text(
        '{"nodeid": "tests/b.py::t"}\n{"nodeid": "tests/a.py::t"}\n{"nodeid": "tests/b.py::t"}\n', encoding="utf-8"
    )
    assert gate._read_failed_nodeids(path) == ["tests/a.py::t", "tests/b.py::t"]
    path.write_text('{"nodeid": "tests/a.py::t"}\nnot json\n', encoding="utf-8")
    assert gate._read_failed_nodeids(path) is None
    path.write_text('{"node": "tests/a.py::t"}\n', encoding="utf-8")
    assert gate._read_failed_nodeids(path) is None


def test_the_wrapper_readers_take_json_too_deep_to_parse_for_no_record(gate: ModuleType, tmp_path: Path) -> None:
    """BF-1030 (#1967), S2b review round 1 (F2): valid JSON nested past the parser's recursion limit raises
    RecursionError, not ValueError. Both new readers return None, so the exit code and receipt never depend on it."""
    too_deep = "[" * 100_000 + "]" * 100_000
    failures = tmp_path / "run.failures.jsonl"
    failures.write_text(too_deep + "\n", encoding="utf-8")
    record = tmp_path / "docs" / "development" / "gate-flake-record.json"
    record.parent.mkdir(parents=True)
    record.write_text(too_deep, encoding="utf-8")

    assert gate._read_failed_nodeids(failures) is None
    assert gate._flake_listed(tmp_path, ["tests/a.py::t"]) is None


def _manifest_path(repo: Path) -> Path:
    return next(
        path
        for path in (repo / "logs" / "gates").glob("*.json")
        if not path.name.endswith((".receipt.json", ".collection.json"))
    )


def _passed_nodeids(repo: Path) -> list[str]:
    """The node ids the gate plugin's controller wrote to ``<stem>.passed.jsonl``."""
    text = _manifest_path(repo).with_suffix(".passed.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def _head_tree(repo: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip()


def test_main_records_the_tested_tree_and_no_failure_on_a_green_full_gate(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_green.py").write_text("def test_green():\n    assert True\n", encoding="utf-8")
    _commit_paths(repo, "tests/test_green.py", message="green fixture")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    receipt_path = repo / "logs" / "gates" / "green.receipt.json"

    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "1", "--label", "green", "--receipt", str(receipt_path)]
    )
    manifest = _only_manifest(repo)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))

    assert exit_code == 0
    assert manifest["tested_tree"] == _head_tree(repo)
    assert manifest["failed_nodeids"] == []
    assert manifest["flake_listed"] is None, "the fixture repository has no flake record"
    assert _passed_nodeids(repo) == ["tests/test_green.py::test_green"]
    assert set(receipt) == _RECEIPT_KEYS, "the receipt is unchanged"


def test_main_records_exactly_the_failed_nodes_and_which_the_record_lists(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_mixed.py").write_text(
        "import pytest\n\n\n"
        "def test_ok():\n    assert True\n\n\n"
        "def test_listed_failure():\n    assert False, 'bf1030 planted listed'\n\n\n"
        "def test_new_failure():\n    assert False, 'bf1030 planted new'\n\n\n"
        "@pytest.mark.skip(reason='bf1030 planted skip')\n"
        "def test_skipped():\n    pass\n",
        encoding="utf-8",
    )
    record = repo / "docs" / "development" / "gate-flake-record.json"
    record.parent.mkdir(parents=True)
    record.write_text(
        json.dumps({"schema_version": 1, "entries": [{"nodeid": "tests/test_mixed.py::test_listed_failure"}]}),
        encoding="utf-8",
    )
    _commit_paths(repo, "tests/test_mixed.py", "docs/development/gate-flake-record.json", message="mixed fixture")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )

    exit_code = gate.main(["--repo-root", str(repo), "--workers", "1", "--label", "mixed"])
    console = capsys.readouterr().out
    manifest = _only_manifest(repo)
    failures = [
        json.loads(line)
        for line in _manifest_path(repo).with_suffix(".failures.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert exit_code == 1
    assert manifest["tested_tree"] == _head_tree(repo)
    assert manifest["failed_nodeids"] == [
        "tests/test_mixed.py::test_listed_failure",
        "tests/test_mixed.py::test_new_failure",
    ]
    assert manifest["flake_listed"] == ["tests/test_mixed.py::test_listed_failure"]
    assert [(failure["nodeid"], failure["when"]) for failure in failures] == [
        ("tests/test_mixed.py::test_listed_failure", "call"),
        ("tests/test_mixed.py::test_new_failure", "call"),
    ]
    assert "bf1030 planted listed" in failures[0]["message"]
    assert _passed_nodeids(repo) == ["tests/test_mixed.py::test_ok"], "a skipped node is not a pass (review round 1, F1)"
    assert "Flake record: 2 failed, 1 listed in docs/development/gate-flake-record.json" in console


def test_a_preflight_only_run_records_the_staged_tree_it_tested(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tracked.txt").write_text("staged for bf1030\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )

    exit_code = gate.main(["--repo-root", str(repo), "--preflight-only", "--label", "staged-tree"])
    manifest = _only_manifest(repo)
    index_tree = subprocess.check_output(["git", "write-tree"], cwd=repo, text=True).strip()

    assert exit_code == 0
    assert index_tree != _head_tree(repo), "premise: the staged change is part of the tested tree"
    assert manifest["tested_tree"] == index_tree
    assert manifest["failed_nodeids"] is None and manifest["flake_listed"] is None


def test_gate_timing_loader_registers_before_exec_and_is_reused(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "_gate_timing", None)

    first = gate._load_gate_timing()

    assert sys.modules["_gate_timing"] is first
    assert gate._load_gate_timing() is first
    assert Path(first.__file__).resolve() == (
        REPO_ROOT / "scripts" / "_gate_timing.py"
    ).resolve()
    # Building a dataclass needs the module to be registered while it executes.
    assert first.JUnitTimes(0, 0, (), {}, {}).testcase_count == 0


def test_a_helper_that_fails_to_import_is_contained_and_not_left_registered(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "_gate_timing.py").write_text(
        "raise RuntimeError('broken at import')\n", encoding="utf-8"
    )
    monkeypatch.setattr(gate, "__file__", str(tmp_path / "run_test_gate.py"))
    monkeypatch.setitem(sys.modules, "_gate_timing", None)

    budget = gate._compute_duration_budget(
        tmp_path / "run.xml", tmp_path / "workers", expected_workers=1
    )

    assert budget == {
        "version": 1,
        "report_only": True,
        "error": "RuntimeError: broken at import",
    }
    assert sys.modules.get("_gate_timing") is None


def test_duration_budget_line_is_one_summary_safe_line_and_never_raises(
    gate: ModuleType,
) -> None:
    budget = {
        "thresholds": {"test_seconds": 10.0, "file_seconds": 120.0, "mean_busy_share": 0.5},
        "slow_tests": {"count": 2},
        "slow_files": {"count": 3},
        "critical_path": {
            "worker": "gw3",
            "busy_seconds": 906.44,
            "file": "tests/error/test_failed_in_ci.py",
            "file_seconds": 868.06,
        },
    }

    line = gate._duration_budget_line(budget)

    assert line == (
        "DURATION BUDGET (report-only): 2 test(s) over 10s; 3 file(s) over 120s "
        "or 50% of mean busy time; critical path gw3 906.4s at "
        "tests/error/test_failed_in_ci.py (868.1s)\n"
    )
    assert gate._SUMMARY_RE.search(line) is None
    assert gate._duration_budget_line({**budget, "critical_path": None}).endswith(
        "critical path unavailable\n"
    )
    assert gate._duration_budget_line(
        {"version": 1, "report_only": True, "error": "ValueError: in 5s"}
    ) == "DURATION BUDGET (report-only): unavailable; see duration_budget.error in the manifest\n"
    assert gate._duration_budget_line({**budget, "slow_tests": {}}) == (
        "DURATION BUDGET (report-only): unavailable; see duration_budget in the manifest\n"
    )


# --- AD-1391 S7 (#1968): the host's live kernel token count, printed once per run ---------------------------------


def _pool_tag_entry(tag: bytes, allocations: int, frees: int) -> bytes:
    """One 40-byte pool tag entry, 64-bit layout; the non-paged fields hold other values on purpose."""
    return (
        tag
        + allocations.to_bytes(4, "little")
        + frees.to_bytes(4, "little")
        + bytes(4)
        + (123456).to_bytes(8, "little")
        + (70).to_bytes(4, "little")
        + (1).to_bytes(4, "little")
        + (999).to_bytes(8, "little")
    )


def _pool_tag_table(*entries: bytes) -> bytes:
    """A SystemPoolTagInformation buffer: a ULONG count, four bytes of padding, then the entries."""
    return len(entries).to_bytes(4, "little") + bytes(4) + b"".join(entries)


def test_host_token_count_reads_the_tag_entry_at_its_stride(gate: ModuleType) -> None:
    decoy = _pool_tag_entry(b"Abcd", int.from_bytes(b"Toke", "little"), 0)
    raw = _pool_tag_table(decoy, _pool_tag_entry(b"SeAt", 50, 10), _pool_tag_entry(b"Toke", 10, 4))
    assert len(raw) == 8 + 3 * 40, "premise: the 64-bit layout"
    assert raw.find(b"Toke") == 12, "premise: the decoy's allocation field spells the tag off the stride"

    assert gate._pool_tag_live_count(raw) == 6


def test_host_token_count_is_taken_modulo_two_to_the_32(gate: ModuleType) -> None:
    wrapped = _pool_tag_table(_pool_tag_entry(b"Toke", 5, 2**32 - 3))
    assert gate._pool_tag_live_count(wrapped) == 8, "allocations wrapped past 2**32 before frees did"
    assert gate._pool_tag_live_count(_pool_tag_table(_pool_tag_entry(b"Toke", 10, 4))) == 6


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (b"", "holds no entry count"),
        (b"\x01\x00\x00\x00", "holds no entry count"),
        ((2).to_bytes(4, "little") + bytes(4) + _pool_tag_entry(b"Toke", 10, 4), "shorter than its 2 entries"),
        (_pool_tag_table(_pool_tag_entry(b"SeAt", 1, 0)), "no Toke tag"),
    ],
    ids=["empty", "count-only", "fewer-entries-than-counted", "no-toke-tag"],
)
def test_host_token_count_refuses_a_short_or_tagless_buffer(gate: ModuleType, raw: bytes, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        gate._pool_tag_live_count(raw)


@pytest.mark.parametrize(
    ("count", "expected"),
    [
        (0, "HOST TOKENS: 0 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n"),
        (
            3_000_000,
            "HOST TOKENS: 3,000,000 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n",
        ),
        (
            3_000_001,
            "HOST TOKENS: 3,000,001 live kernel token objects (pool tag Toke), above 3,000,000: "
            "a host restart is due (#1968).\n",
        ),
    ],
    ids=["none", "at-the-threshold", "above-the-threshold"],
)
def test_host_token_line_states_the_count_and_when_a_restart_is_due(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, count: int, expected: str
) -> None:
    assert gate.HOST_TOKEN_RESTART_DUE == 3_000_000
    monkeypatch.setattr(gate, "_read_host_token_count", lambda: count)

    line = gate._host_token_line()

    assert line == expected
    assert line.isascii() and line.count("\n") == 1
    assert gate._SUMMARY_RE.search(line) is None, "the line can never be taken for a pytest summary"


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        (OSError("not a Windows host"), "OSError: not a Windows host"),
        (ValueError("no Toke tag in the pool tag table"), "ValueError: no Toke tag in the pool tag table"),
        (RuntimeError("two\nlines: 3 errors in 5s"), "RuntimeError: two lines: 3 errors in 5s"),
        (_Unprintable(), "_Unprintable: <unprintable>"),
    ],
    ids=["off-windows", "no-tag", "multi-line", "unprintable"],
)
def test_host_token_line_reads_unavailable_with_a_one_line_reason(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, failure: Exception, reason: str
) -> None:
    def fail() -> int:
        raise failure

    monkeypatch.setattr(gate, "_read_host_token_count", fail)

    line = gate._host_token_line()

    assert line == f"HOST TOKENS: unavailable ({reason}).\n"
    assert line.count("\n") == 1 and gate._SUMMARY_RE.search(line) is None


def test_host_token_line_lets_a_keyboard_interrupt_through(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def interrupt() -> int:
        raise KeyboardInterrupt

    monkeypatch.setattr(gate, "_read_host_token_count", interrupt)
    with pytest.raises(KeyboardInterrupt):
        gate._host_token_line()


def test_host_token_reader_off_windows_raises_before_importing_ctypes(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "os", SimpleNamespace(name="posix"))
    monkeypatch.setitem(sys.modules, "ctypes", None)  # an import of ctypes would raise ImportError, not OSError
    with pytest.raises(OSError, match="not a Windows host"):
        gate._read_host_token_count()


_NT_MISMATCH = 0xC0000004 - 2**32  # STATUS_INFO_LENGTH_MISMATCH as the signed value ctypes returns
_NT_ACCESS_VIOLATION = 0xC0000005 - 2**32


class _FakePoolTagBuffer:
    def __init__(self, size: int) -> None:
        self.size = size
        self.content = b""

    @property
    def raw(self) -> bytes:
        return self.content + bytes(self.size - len(self.content))


class _FakeULong:
    def __init__(self, value: int = 0) -> None:
        self.value = value


class _FakeQuery:
    """NtQuerySystemInformation: each call takes the next reply, and the last reply repeats."""

    def __init__(self, replies: list[tuple[int, int, bytes]]) -> None:
        self.replies = list(replies)
        self.sizes: list[int] = []
        self.classes: list[int] = []
        self.restype: object = None

    def __call__(
        self, info_class: int, buffer: _FakePoolTagBuffer, length: _FakeULong, returned: _FakeULong
    ) -> int:
        self.classes.append(info_class)
        self.sizes.append(length.value)
        status, needed, content = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        returned.value = needed
        buffer.content = content
        return status


def _fake_ctypes(query: _FakeQuery, *, pointer_bytes: int) -> SimpleNamespace:
    return SimpleNamespace(
        c_void_p=object(),
        c_long=object(),
        c_ulong=_FakeULong,
        sizeof=lambda _kind: pointer_bytes,
        create_string_buffer=_FakePoolTagBuffer,
        byref=lambda value: value,
        WinDLL=lambda _name: SimpleNamespace(NtQuerySystemInformation=query),
    )


@pytest.mark.parametrize("case", ["grows-then-reads", "status-failure", "keeps-growing", "over-the-limit", "32-bit"])
def test_host_token_reader_grows_its_buffer_and_refuses_what_it_cannot_read(
    gate: ModuleType, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    start, limit = gate._POOL_TAG_BUFFER_START, gate._POOL_TAG_BUFFER_LIMIT
    table = _pool_tag_table(_pool_tag_entry(b"Toke", 10, 4))
    needed = 2 * start + 75_000
    replies = {
        "grows-then-reads": [(_NT_MISMATCH, needed, b""), (0, len(table), table)],
        "status-failure": [(_NT_ACCESS_VIOLATION, 0, b"")],
        "keeps-growing": [(_NT_MISMATCH, 0, b"")],
        "over-the-limit": [(_NT_MISMATCH, limit, b"")],
        "32-bit": [(0, len(table), table)],
    }[case]
    query = _FakeQuery(replies)
    monkeypatch.setattr(gate, "os", SimpleNamespace(name="nt"))
    monkeypatch.setitem(sys.modules, "ctypes", _fake_ctypes(query, pointer_bytes=4 if case == "32-bit" else 8))

    if case == "grows-then-reads":
        assert gate._read_host_token_count() == 6
        assert query.sizes == [start, needed + 65536], "the second buffer holds what the first call asked for"
        assert query.classes == [22, 22]
        return
    message, sizes = {
        "status-failure": ("status 0xC0000005", [start]),
        "keeps-growing": ("kept growing", [start * 2**k for k in range(gate._POOL_TAG_ATTEMPTS)]),
        "over-the-limit": ("needs more than", [start]),
        "32-bit": ("64-bit", []),
    }[case]
    with pytest.raises(OSError, match=message):
        gate._read_host_token_count()
    assert query.sizes == sizes


@pytest.mark.parametrize("mode", ["preflight-only", "full"])
def test_main_prints_the_host_token_line_once_and_changes_no_outcome(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mode: str,
) -> None:
    _stub_gate(gate, monkeypatch)

    def unavailable() -> int:
        raise OSError("not a Windows host")

    results: dict[str, tuple[int, set[str], str, str]] = {}
    for name in ("count", "unavailable", "none"):
        if name == "count":
            monkeypatch.setattr(gate, "_read_host_token_count", lambda: 4_000_000)
        elif name == "unavailable":
            monkeypatch.setattr(gate, "_read_host_token_count", unavailable)
        else:
            monkeypatch.setattr(gate, "_host_token_line", lambda: "")
        (tmp_path / name).mkdir()
        repo = _make_gate_repo(tmp_path / name)
        arguments = ["--repo-root", str(repo), "--label", f"s7-{name}"]
        receipt_path: Path | None = None
        if mode == "preflight-only":
            arguments.append("--preflight-only")
        else:
            receipt_path = repo / "logs" / "gates" / f"s7-{name}.receipt.json"
            arguments += ["--workers", "16", "--receipt", str(receipt_path)]

        exit_code = gate.main(arguments)
        console = capsys.readouterr().out
        manifest = _only_manifest(repo)
        log_text = (repo / str(manifest["log_path"])).read_text(encoding="utf-8")
        if receipt_path is not None:
            assert set(json.loads(receipt_path.read_text(encoding="utf-8"))) == _RECEIPT_KEYS, name
        results[name] = (exit_code, set(manifest), console, log_text)

    assert {name: result[0] for name, result in results.items()} == {"count": 0, "unavailable": 0, "none": 0}
    assert results["count"][1] == results["unavailable"][1] == results["none"][1], "the line adds no manifest key"
    expected = {
        "count": "HOST TOKENS: 4,000,000 live kernel token objects (pool tag Toke), above 3,000,000: "
        "a host restart is due (#1968).\n",
        "unavailable": "HOST TOKENS: unavailable (OSError: not a Windows host).\n",
    }
    for name, line in expected.items():
        _code, _keys, console, log_text = results[name]
        assert console.count("HOST TOKENS:") == 1 and line in console, name
        assert log_text.count("HOST TOKENS:") == 1 and line in log_text, name
        assert log_text.index("HOST TOKENS:") < log_text.index("$ "), f"{name}: printed before the preflight commands"
    assert "HOST TOKENS:" not in results["none"][2] + results["none"][3], "premise: the comparison run prints none"


def test_main_prints_the_host_token_line_when_admission_refuses_the_run(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _stub_gate(gate, monkeypatch)
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: ["pid=1 name=python.exe command=pytest"])
    monkeypatch.setattr(gate, "_read_host_token_count", lambda: 12)
    repo = _make_gate_repo(tmp_path)

    exit_code = gate.main(["--repo-root", str(repo), "--preflight-only", "--label", "s7-refused"])
    console = capsys.readouterr().out

    assert exit_code == 2
    line = "HOST TOKENS: 12 live kernel token objects (pool tag Toke); a host restart is due above 3,000,000.\n"
    assert console.count("HOST TOKENS:") == 1 and line in console
    assert console.index("HOST TOKENS:") < console.index("PREFLIGHT FAIL:"), "after the checks, before their report"
