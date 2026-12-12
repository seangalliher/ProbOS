"""AD-1391 S2b (#1968): the map capture, its audit hook, the host store and vouch, and the nightly's map hook.

Section 6 of ``prompts/ad-1391-s2b-capture-and-measurement.md``. The audit hook's pure functions run in this
process and nothing is installed here (an audit hook cannot be removed); the installed hook runs in child
processes. The planted captures run ``select_tests.capture_map`` over synthetic repositories under ``tmp_path``
only, never over this repository, and every store, map, census and records path below is under ``tmp_path``.
A "W" row of the prompt holds only on win32 (a skipped parameter, or a branch on the platform).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "scripts"
ON_WINDOWS = sys.platform == "win32"
WINDOWS_ONLY = pytest.mark.skipif(not ON_WINDOWS, reason="a Windows-only row (W)")


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


select_tests = _load("ad1391_s2b_select_tests", SCRIPTS / "select_tests.py")
_capture_audit_under_test = _load("ad1391_s2b_capture_audit", SCRIPTS / "_capture_audit.py")
_capture_plugin_under_test = _load("ad1391_s2b_capture_plugin", SCRIPTS / "_capture_pytest_plugin.py")
_testmap_store_under_test = _load("ad1391_s2b_testmap_store", SCRIPTS / "testmap_store.py")
nightly_gate = _load("ad1391_s2b_nightly_gate", SCRIPTS / "nightly_gate.py")
_run_test_gate_under_test = _load("ad1391_s2b_run_test_gate", SCRIPTS / "run_test_gate.py")

COMMIT = "a" * 40
TREE = "b" * 40
OTHER_COMMIT = "c" * 40
OTHER_TREE = "d" * 40
FIXED = datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)
ABSENT = object()
CALM = 10.0

#: The files of the synthetic repositories that the selector tests (29 to 33, 37 and 38) commit as "main".
BASE_FILES = {
    "src/probos/alpha.py": "VALUE = 1\n",
    "tests/test_alpha.py": "def test_one():\n    pass\n",
    "docs/old.md": "old\n",
}
FULL_NODES = ("tests/test_alpha.py::test_one",)

# No sys.path insertion: the planted tests import probos.alpha only through the capture's own PYTHONPATH,
# whose second entry is <repo>/src (S2b D13), so a planted capture crosses that seam.
PLANTED_CONFTEST = '''\
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent


@pytest.fixture(scope="session")
def shared_text():
    with open(ROOT / "docs" / "c.md") as handle:
        return handle.read()
'''
PLANTED_TEST_A = '''\
from pathlib import Path

import pytest

from probos import alpha

ROOT = Path(__file__).resolve().parents[1]
open(ROOT / "docs" / "b.md").close()


@pytest.fixture
def reads_on_teardown():
    yield
    open(ROOT / "docs" / "d.md").close()


def test_reads():
    open(ROOT / "docs" / "a.md").close()
    assert alpha.value() == 1


def test_uses_shared(shared_text):
    assert alpha.value() == 1


def test_teardown_reads(reads_on_teardown):
    pass
'''
PLANTED_TEST_T = '''\
from pathlib import Path

import pytest

from probos import alpha

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.process_timing(reason="planted")
def test_timing():
    assert alpha.value() == 1
    open(ROOT / "docs" / "e.md").close()
'''
PLANTED_FILES = {
    "conftest.py": PLANTED_CONFTEST,
    "src/probos/__init__.py": "",
    "src/probos/alpha.py": "def value():\n    return 1\n",
    "docs/a.md": "a\n",
    "docs/b.md": "b\n",
    "docs/c.md": "c\n",
    "docs/d.md": "d\n",
    "docs/e.md": "e\n",
    "tests/test_a.py": PLANTED_TEST_A,
    "tests/test_t.py": PLANTED_TEST_T,
}


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def hermetic_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Git reads no configuration file and no inherited ``GIT_*`` variable, for this test."""
    empty = tmp_path / "gitconfig-empty"
    empty.write_bytes(b"")
    keep = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"}
    for name in [name for name in os.environ if name.startswith("GIT_") and name not in keep]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(empty))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    bare = tmp_path / "gitconfig-bare"
    bare.mkdir()
    listing = subprocess.run(
        ["git", "config", "--list", "--show-origin"],
        cwd=bare,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert [line for line in listing.stdout.splitlines() if line.startswith("file:")] == []


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def _git(repo: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments], cwd=repo, check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return completed.stdout.strip()


def _commit(repo: Path, message: str) -> str:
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
        message,
    )
    return _git(repo, "rev-parse", "HEAD")


def _init_repo(
    tmp_path: Path, files: dict[str, str], *, name: str = "repo"
) -> tuple[Path, str, str]:
    """A repository holding ``files`` at one commit, which ``origin/main`` also names: the repository,
    its commit and its tree."""
    repo = tmp_path / name
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    for relative, text in files.items():
        _write(repo / relative, text)
    _git(repo, "add", "-A")
    commit = _commit(repo, "initial")
    _git(repo, "update-ref", "refs/remotes/origin/main", commit)
    return repo, commit, _git(repo, "rev-parse", "HEAD^{tree}")


@pytest.fixture
def planted_repo(tmp_path: Path, hermetic_git: None) -> Path:
    repo, _commit_id, _tree_id = _init_repo(tmp_path, PLANTED_FILES)
    return repo


def _write_receipt(
    path: Path,
    *,
    commit: str,
    tree: str,
    wrapper_exit_code: Any = 0,
    pytest_exit_code: Any = 0,
    preflight_only: bool = False,
) -> Path:
    """The schema-1 full-gate receipt that ``select_tests.receipt_problems`` reads."""
    payload = {
        "schema_version": 1,
        "status": {
            "wrapper_exit_code": wrapper_exit_code,
            "pytest_exit_code": pytest_exit_code,
            "preflight_only": preflight_only,
        },
        "tree": {"head": commit, "head_tree": tree},
    }
    _write(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def _write_map(path: Path, *, commit: str, tree: str, **overrides: Any) -> Path:
    """A valid version-2 map of ``commit``, without evidence of any test."""
    payload: dict[str, Any] = {
        "schema_version": select_tests.SCHEMA_VERSION,
        "selector_version": select_tests.SELECTOR_VERSION,
        "map_version": select_tests.MAP_VERSION,
        "base_commit": commit,
        "base_tree": tree,
        "targets": ["tests"],
        "measured_files": [],
        "contexts": {},
        "uncontexted_tests": [],
        "data_doubt": [],
        "data_readers_cover_children": False,
        "data_readers": {},
    }
    payload.update(overrides)
    _write(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def _map_of(commit: str, tree: str, **overrides: Any) -> Any:
    payload: dict[str, Any] = {
        "schema_version": select_tests.SCHEMA_VERSION,
        "selector_version": select_tests.SELECTOR_VERSION,
        "map_version": select_tests.MAP_VERSION,
        "base_commit": commit,
        "base_tree": tree,
        "contexts": {"tests.test_alpha.test_one": ("src/probos/alpha.py",)},
        "measured_files": ("src/probos/alpha.py",),
        "uncontexted_tests": (),
        "data_readers": {},
    }
    payload.update(overrides)
    return select_tests.TestMap(**payload)


def _select(repo: Path, test_map: Any) -> Any:
    seams = repo / "docs" / "development" / "seams"
    seams.mkdir(parents=True, exist_ok=True)
    return select_tests.select(
        repo_root=repo,
        test_map=test_map,
        map_errors=[],
        full_nodes=FULL_NODES,
        seams_dir=seams,
    )


def _line(kind: str, token: str, **fields: object) -> str:
    return json.dumps({"k": kind, "t": token, **fields}, separators=(",", ":"))


def _start(token: str, parent: str) -> str:
    return _line("start", token, p=parent, pid=1)


def _open(token: str, reader: str, path: str) -> str:
    return _line("open", token, r=reader, f=path)


def _spawn(token: str, program: str) -> str:
    return _line("spawn", token, e="_winapi.CreateProcess", prog=program)


def _failure(token: str) -> str:
    return _line("error", token, x="OSError: planted")


def _records(directory: Path, files: dict[str, Sequence[str]]) -> Path:
    """One ``<token>.jsonl`` per entry of ``files``, one record per line."""
    directory.mkdir(parents=True, exist_ok=True)
    for token, lines in files.items():
        (directory / f"{token}.jsonl").write_bytes("".join(f"{line}\n" for line in lines).encode("ascii"))
    return directory


def _evidence(
    directory: Path,
    files: dict[str, Sequence[str]],
    *,
    passes: Sequence[str] = ("pass-1",),
    tracked: Sequence[str] = ("docs/a.md",),
    windows: bool = True,
) -> Any:
    return select_tests.read_audit_records(
        _records(directory, files), passes=list(passes), tracked=list(tracked), windows=windows
    )


def _read_records(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_bytes().decode("ascii").splitlines()]


def _run_child(code: str, environment: dict[str, str], cwd: Path) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=environment,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    return completed


def _has_pair(command: Sequence[str], first: str, second: str) -> bool:
    return any(command[index] == first and command[index + 1] == second for index in range(len(command) - 1))


def _planted_capture(repo: Path, tmp_path: Path, *, workers: int) -> tuple[Path | None, list[str], Path, Path]:
    """A capture of a synthetic repository, with a steady commit charge and a bound on a hang."""
    output = tmp_path / "map.json"
    census = tmp_path / "census.json"
    destination, errors = select_tests.capture_map(
        repo_root=repo,
        targets=["tests"],
        output=output,
        census=census,
        workers=workers,
        limits=select_tests.CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0),
        charge=lambda: CALM,
    )
    return destination, errors, output, census


class _RecordingLock:
    """A gate lock that notes when it is entered and left, in the events the capture also notes."""

    def __init__(self, events: list[str]) -> None:
        self._events = events

    def __enter__(self) -> _RecordingLock:
        self._events.append("lock-enter")
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self._events.append("lock-exit")


class _Published:
    """A store holding one published map and its vouch, written by ``testmap_store.publish`` at ``FIXED``."""

    def __init__(self, tmp_path: Path) -> None:
        self.store = tmp_path / "store"
        self.receipt = _write_receipt(tmp_path / "receipt.json", commit=COMMIT, tree=TREE)
        source = _write_map(tmp_path / "source-map.json", commit=COMMIT, tree=TREE)
        self.map_path, self.vouched_at = _testmap_store_under_test.publish(
            self.store, map_source=source, commit=COMMIT, tree=TREE, receipt=self.receipt, now=FIXED
        )
        self.vouch_path = self.store / "current.json"

    def vouch(self) -> dict[str, Any]:
        return json.loads(self.vouch_path.read_text(encoding="utf-8"))

    def edit_vouch(self, **changes: Any) -> None:
        payload = self.vouch()
        payload.update(changes)
        _write(self.vouch_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")

    def rewrite_receipt(self, **fields: Any) -> None:
        fields.setdefault("commit", COMMIT)
        fields.setdefault("tree", TREE)
        _write_receipt(self.receipt, **fields)


def _snapshot(store: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted(store.iterdir())}


# ---------------------------------------------------------------------------
# The hook's pure functions (in-process, nothing installed)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("command_line", "expected"),
    [
        pytest.param('"C:\\a b\\python.exe" -c pass', "C:\\a b\\python.exe", id="quoted"),
        pytest.param("git status", "git", id="plain"),
        pytest.param("  ", "", id="blank"),
        pytest.param('"unterminated', "unterminated", id="unterminated-quote"),
    ],
)
def test_first_word_reads_a_windows_command_line(command_line: str, expected: str) -> None:
    assert _capture_audit_under_test.first_word(command_line) == expected


@pytest.mark.parametrize(
    ("event", "arguments", "expected"),
    [
        pytest.param(
            "_winapi.CreateProcess", ("C:\\x\\Python.EXE", "\x02", None), "python", id="cp-application"
        ),
        # D15: the command-line argument of _winapi.CreateProcess is never read (on CPython 3.12.13 it is
        # not the command line).
        pytest.param(
            "_winapi.CreateProcess",
            (None, '"C:\\venv\\Scripts\\python.exe" -m pytest', None),
            "?",
            id="cp-command-line",
        ),
        pytest.param("_winapi.CreateProcess", (None, "\x02", None), "?", id="cp-garbled"),
        pytest.param(
            "subprocess.Popen",
            (None, '"C:\\a b\\python.exe" -c pass', None, None),
            "python",
            id="popen-quoted",
        ),
        pytest.param(
            "subprocess.Popen",
            (
                "C:\\Windows\\System32\\cmd.exe",
                'C:\\Windows\\System32\\cmd.exe /c "git status"',
                None,
                None,
            ),
            "cmd",
            id="popen-executable",
        ),
        pytest.param("subprocess.Popen", (None, ["git", "status"], None, None), "git", id="popen-list"),
        pytest.param("subprocess.Popen", (None, None, None, None), "?", id="popen-empty"),
        pytest.param("os.system", ("dir",), "cmd", id="system"),
        pytest.param("os.spawn", (0, "C:\\g\\git.exe", [], None), "git", id="spawn"),
        pytest.param("os.exec", ("/usr/bin/node", [], {}), "node", id="exec"),
        pytest.param("os.startfile", (), "?", id="startfile-without-arguments"),
        pytest.param("os.exec", (object(),), "?", id="not-a-path"),
    ],
)
def test_program_name_reads_each_spawn_event(
    event: str, arguments: tuple[object, ...], expected: str
) -> None:
    assert _capture_audit_under_test.program_name(event, arguments) == expected


@pytest.mark.parametrize(
    ("context", "expected"),
    [
        pytest.param("tests/test_a.py::test_x|setup", "tests/test_a.py", id="setup"),
        pytest.param("tests/test_a.py::test_x|run", "tests/test_a.py", id="run"),
        pytest.param("tests/test_a.py::test_x|teardown", "", id="teardown"),
        pytest.param("", "", id="empty"),
        pytest.param("tests/test_a.py|run", "", id="no-node-separator"),
        pytest.param("tests\\test_a.py::C::t[1|2]|run", "tests/test_a.py", id="windows-path-and-pipe-in-parameter"),
    ],
)
def test_reader_is_the_test_file_only_in_setup_and_run(context: str, expected: str) -> None:
    assert _capture_audit_under_test.reader_of(context) == expected


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        pytest.param(lambda root: str(root / "docs" / "a.md"), "docs/a.md", id="data-file"),
        pytest.param(lambda root: str(root / "src" / "x.py"), None, id="python-source"),
        pytest.param(lambda root: str(root / "pkg" / "__pycache__" / "m.txt"), None, id="pycache"),
        pytest.param(lambda root: str(root / ".git" / "HEAD"), None, id="git-directory"),
        pytest.param(lambda root: str(root.parent / "elsewhere" / "docs" / "a.md"), None, id="outside"),
        pytest.param(
            lambda root: str(root) + "-sibling" + os.sep + "docs" + os.sep + "a.md", None, id="sibling-prefix"
        ),
        pytest.param(lambda root: 3, None, id="descriptor"),
        pytest.param(lambda root: os.fsencode(str(root / "docs" / "a.md")), "docs/a.md", id="bytes"),
        pytest.param(lambda root: root / "docs" / "a.md", "docs/a.md", id="path-object"),
        pytest.param(lambda root: os.path.join("docs", "a.md"), "docs/a.md", id="relative"),
        pytest.param(
            lambda root: str(root / "DOCS" / "A.md"), "DOCS/A.md", marks=WINDOWS_ONLY, id="windows-case-kept"
        ),
        pytest.param(
            lambda root: "\\\\?\\" + str(root / "docs" / "a.md"),
            "docs/a.md",
            marks=WINDOWS_ONLY,
            id="windows-long-prefix",
        ),
        pytest.param(
            lambda root: str(root).upper() + "\\Docs\\A.md",
            "Docs/A.md",
            marks=WINDOWS_ONLY,
            id="windows-root-in-other-case",
        ),
    ],
)
def test_relative_path_keeps_repository_data_paths_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make: Callable[[Path], object],
    expected: str | None,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert _capture_audit_under_test.relative_path(make(tmp_path), str(tmp_path)) == expected


def test_the_capture_variables_agree() -> None:
    for name in ("CONTEXT_VARIABLE", "RECORDS_VARIABLE", "TOKEN_VARIABLE"):
        assert getattr(_capture_plugin_under_test, name) == getattr(_capture_audit_under_test, name)
    assert select_tests.CAPTURE_PYTEST_OVERRIDES == _run_test_gate_under_test._PYTEST_CONFIG_OVERRIDES
    assert select_tests.GATE_LOCK_NAME == nightly_gate.GATE_LOCK_NAME
    assert "subprocess.Popen" not in _capture_audit_under_test.SPAWN_EVENTS
    assert _capture_audit_under_test.POPEN_EVENT == "subprocess.Popen"


# ---------------------------------------------------------------------------
# The installed hook (child processes)
# ---------------------------------------------------------------------------


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_an_installed_hook_records_its_start_opens_and_spawns(tmp_path: Path) -> None:
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "a.md").write_bytes(b"a\n")
    records = tmp_path / "rec"
    records.mkdir()
    environment = select_tests.capture_environment(
        os.environ, hook_dir=hook_dir, records=records, repo_root=root, pass_name="pass-1"
    )
    target = str((root / "docs" / "a.md").resolve())
    code = "; ".join(
        [
            "import os, subprocess, sys",
            f"path = {target!r}",
            "os.environ['PROBOS_CAPTURE_CONTEXT'] = 'tests/test_x.py::test_y|run'",
            "open(path).close()",
            "open(path).close()",
            "os.environ['PROBOS_CAPTURE_CONTEXT'] = ''",
            "open(path).close()",
            "subprocess.run([sys.executable, '-c', 'pass'], check=True)",
            "subprocess.run(['git', '--version'], check=True, capture_output=True)",
        ]
    )
    _run_child(code, environment, tmp_path)

    files = sorted(records.glob("*.jsonl"))
    assert len(files) == 2
    rows = {path.stem: _read_records(path) for path in files}
    child = [token for token, entries in rows.items() if entries[0].get("p") == "pass-1"]
    assert len(child) == 1
    (grandchild,) = [token for token in rows if token != child[0]]
    assert rows[child[0]][0]["k"] == "start" and rows[child[0]][0]["t"] == child[0]
    assert rows[grandchild][0]["k"] == "start" and rows[grandchild][0]["p"] == child[0]
    opens = [(row["r"], row["f"]) for row in rows[child[0]] if row["k"] == "open"]
    assert opens == [("tests/test_x.py", "docs/a.md"), ("", "docs/a.md")]
    assert [row for row in rows[grandchild] if row["k"] == "open"] == []

    evidence = select_tests.read_audit_records(
        records, passes=["pass-1"], tracked=["docs/a.md"], windows=ON_WINDOWS
    )
    assert evidence.data_readers == {"docs/a.md": ("tests/test_x.py",)}
    assert evidence.data_doubt == ("docs/a.md",)
    spawns = [row for row in rows[child[0]] if row["k"] == "spawn"]
    if ON_WINDOWS:
        # D15: each spawn is named through the subprocess.Popen event raised just before its
        # _winapi.CreateProcess, whose own command-line argument is not read. git needs no hooked child.
        assert [(row["e"], row["prog"]) for row in spawns] == [
            ("_winapi.CreateProcess", "python"),
            ("_winapi.CreateProcess", "git"),
        ]
        assert evidence.census["programs"] == {"git": 1, "python": 1}
        assert evidence.cover_children is True
    else:
        assert evidence.cover_children is False


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_a_nested_capture_reports_its_root_to_every_outer_records(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir, root = tmp_path / "hook", tmp_path / "repo"
    outer, inner = tmp_path / "outer", tmp_path / "inner"
    for folder in (root, outer, inner):
        folder.mkdir()
    select_tests.write_capture_hook(hook_dir)
    # The base keeps its own records variable and token: under a real capture the real capture is told too.
    base = dict(os.environ)
    base[audit.OUTER_VARIABLE] = json.dumps([[str(outer), "outer-token"]])
    environment = select_tests.capture_environment(
        base, hook_dir=hook_dir, records=inner, repo_root=root, pass_name="pass-1"
    )
    completed = _run_child(
        "import os; print(os.environ.get('PROBOS_CAPTURE_OUTER', ''))", environment, tmp_path
    )

    assert completed.stdout.strip() == ""
    inner_files, outer_files = sorted(inner.glob("*.jsonl")), sorted(outer.glob("*.jsonl"))
    assert len(inner_files) == 1 and len(outer_files) == 1
    token = inner_files[0].stem
    assert outer_files[0].stem == token
    assert [(row["k"], row["p"], row["t"]) for row in _read_records(inner_files[0])] == [
        ("start", "pass-1", token)
    ]
    assert [(row["k"], row["p"], row["t"]) for row in _read_records(outer_files[0])] == [
        ("start", "outer-token", token)
    ]
    listed = json.loads(environment[audit.OUTER_VARIABLE])
    real_records = os.environ.get(audit.RECORDS_VARIABLE, "")
    real_token = os.environ.get(audit.TOKEN_VARIABLE, "")
    if real_records and real_token:
        assert listed[-1] == [real_records, real_token]
    else:
        assert listed == [[str(outer), "outer-token"]]


def test_the_capture_environment_prepends_the_hook_and_drops_hidden_options(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir, records, root = tmp_path / "hook", tmp_path / "rec", tmp_path / "repo"
    root.mkdir()
    hidden = {
        "PYTEST_ADDOPTS": "-k a",
        "PYTEST_XDIST_WORKER": "gw3",
        "PYTEST_CURRENT_TEST": "t",
        "COV_CORE_SOURCE": "s",
        audit.CONTEXT_VARIABLE: "c",
    }
    fresh = select_tests.capture_environment(
        {"PYTHONPATH": "X", "KEPT": "kept", **hidden},
        hook_dir=hook_dir,
        records=records,
        repo_root=root,
        pass_name="pass-1",
    )
    # The hook directory, then the checkout's own src (S2b D13), then the caller's entries.
    source = str((root / "src").resolve())
    assert fresh["PYTHONPATH"] == os.pathsep.join([str(hook_dir), source, "X"])
    assert fresh["KEPT"] == "kept"
    assert not set(hidden) & set(fresh)
    assert fresh[audit.TOKEN_VARIABLE] == "pass-1"
    assert fresh[audit.RECORDS_VARIABLE] == str(records)
    assert fresh[audit.ROOT_VARIABLE] == str(root.resolve())
    assert audit.OUTER_VARIABLE not in fresh

    unset = select_tests.capture_environment(
        {"KEPT": "kept"}, hook_dir=hook_dir, records=records, repo_root=root, pass_name="pass-1"
    )
    assert unset["PYTHONPATH"] == os.pathsep.join([str(hook_dir), source])

    nested = {audit.RECORDS_VARIABLE: "R", audit.TOKEN_VARIABLE: "T"}
    extended = select_tests.capture_environment(
        {**nested, audit.OUTER_VARIABLE: '[["Q","U"]]'},
        hook_dir=hook_dir,
        records=records,
        repo_root=root,
        pass_name="pass-1",
    )
    assert json.loads(extended[audit.OUTER_VARIABLE]) == [["Q", "U"], ["R", "T"]]
    broken = select_tests.capture_environment(
        {**nested, audit.OUTER_VARIABLE: "not json"},
        hook_dir=hook_dir,
        records=records,
        repo_root=root,
        pass_name="pass-1",
    )
    assert json.loads(broken[audit.OUTER_VARIABLE]) == [["R", "T"]]


# ---------------------------------------------------------------------------
# The records analysis (synthetic record files)
# ---------------------------------------------------------------------------


def test_an_open_outside_a_test_is_doubt(tmp_path: Path) -> None:
    """S2a-C2: an open with no test running is doubt, never a reader."""
    evidence = _evidence(
        tmp_path / "rec",
        {
            "root": [
                _start("root", "pass-1"),
                _open("root", "", "docs/a.md"),
                _open("root", "tests/test_b.py", "docs/b.md"),
            ]
        },
        tracked=["docs/a.md", "docs/b.md"],
    )
    assert evidence.data_doubt == ("docs/a.md",)
    assert evidence.data_readers == {"docs/b.md": ("tests/test_b.py",)}


def test_an_unreadable_record_voids_the_evidence(tmp_path: Path) -> None:
    records = tmp_path / "rec"
    records.mkdir()
    truncated = _start("root", "pass-1") + "\n" + '{"k":"open","t":"root","r":"","f":"docs/a'
    (records / "root.jsonl").write_bytes(truncated.encode("ascii"))
    evidence = select_tests.read_audit_records(
        records, passes=["pass-1"], tracked=["docs/a.md"], windows=True
    )
    assert evidence.data_readers is None
    assert evidence.data_doubt == ()
    assert evidence.cover_children is False
    assert evidence.census["problem_count"] == 1


def test_an_error_record_voids_the_evidence(tmp_path: Path) -> None:
    evidence = _evidence(
        tmp_path / "rec",
        {"root": [_start("root", "pass-1"), _open("root", "tests/test_a.py", "docs/a.md"), _failure("root")]},
    )
    assert evidence.data_readers is None
    assert evidence.data_doubt == ()
    assert evidence.cover_children is False
    assert evidence.census["problem_count"] == 1


@pytest.mark.parametrize(
    "lines",
    [
        pytest.param([_start("root", "pass-1"), _start("root", "pass-1")], id="late-start"),
        pytest.param([_start("root", "pass-1"), _open("other", "", "docs/a.md")], id="foreign-token"),
        pytest.param([_open("root", "", "docs/a.md"), _start("root", "pass-1")], id="first-record-not-start"),
    ],
)
def test_a_late_start_or_a_foreign_record_voids_the_evidence(tmp_path: Path, lines: list[str]) -> None:
    evidence = _evidence(tmp_path / "rec", {"root": lines})
    assert evidence.data_readers is None
    assert evidence.data_doubt == ()
    assert evidence.cover_children is False
    assert evidence.census["problem_count"] >= 1


def test_a_deficit_clears_the_flag(tmp_path: Path) -> None:
    evidence = _evidence(
        tmp_path / "rec",
        {
            "p0": [_start("p0", "pass-1"), _spawn("p0", "python"), _spawn("p0", "python")],
            "c1": [_start("c1", "p0")],
        },
    )
    assert evidence.cover_children is False
    assert evidence.census["deficit_tokens"] == 1
    assert evidence.data_readers == {}


def test_a_surplus_clears_the_flag(tmp_path: Path) -> None:
    evidence = _evidence(
        tmp_path / "rec",
        {"p0": [_start("p0", "pass-1")], "c1": [_start("c1", "p0")]},
    )
    assert evidence.cover_children is False
    assert evidence.census["surplus_tokens"] == 1
    assert evidence.data_readers == {}


@pytest.mark.parametrize(
    ("program", "covered"),
    [
        pytest.param("git", True, id="git"),
        pytest.param("?", False, id="unknown-program"),
    ],
)
def test_non_python_programs_need_no_child(tmp_path: Path, program: str, covered: bool) -> None:
    evidence = _evidence(tmp_path / "rec", {"p0": [_start("p0", "pass-1"), _spawn("p0", program)]})
    assert evidence.cover_children is covered
    assert evidence.census["programs"] == {program: 1}


@pytest.mark.parametrize(
    ("passes", "files", "covered"),
    [
        pytest.param(("pass-1",), {"p0": [_start("p0", "pass-1")]}, True, id="one-root"),
        pytest.param(("pass-1", "pass-2"), {"p0": [_start("p0", "pass-1")]}, False, id="no-root-for-pass-2"),
        pytest.param(
            ("pass-1",),
            {"p0": [_start("p0", "pass-1")], "p1": [_start("p1", "pass-1")]},
            False,
            id="two-roots-for-pass-1",
        ),
        pytest.param(
            ("pass-1",),
            {"p0": [_start("p0", "pass-1")], "p1": [_start("p1", "ghost")]},
            False,
            id="unknown-parent",
        ),
    ],
)
def test_each_pass_needs_exactly_one_root(
    tmp_path: Path, passes: tuple[str, ...], files: dict[str, list[str]], covered: bool
) -> None:
    evidence = _evidence(tmp_path / "rec", files, passes=passes)
    assert evidence.cover_children is covered
    assert evidence.data_readers == {}


def test_the_flag_needs_windows(tmp_path: Path) -> None:
    balanced = {"p0": [_start("p0", "pass-1"), _spawn("p0", "git")]}
    assert _evidence(tmp_path / "windows", balanced, windows=True).cover_children is True
    assert _evidence(tmp_path / "posix", balanced, windows=False).cover_children is False


@pytest.mark.parametrize(
    ("opened", "tracked", "windows", "readers", "doubt", "unresolved", "ambiguous"),
    [
        pytest.param("docs/a.md", ["docs/a.md"], False, {"docs/a.md": ("tests/test_a.py",)}, (), 0, 0, id="exact"),
        pytest.param("docs/x.md", ["docs/a.md"], False, {}, (), 1, 0, id="untracked"),
        pytest.param("src/x.py", ["src/x.py"], False, {}, (), 1, 0, id="tracked-python"),
        pytest.param(
            "DOCS/A.md", ["docs/a.md"], True, {"docs/a.md": ("tests/test_a.py",)}, (), 0, 0, id="windows-case"
        ),
        pytest.param(
            "DOCS/a.MD",
            ["docs/a.md", "docs/A.md"],
            True,
            {},
            ("docs/A.md", "docs/a.md"),
            0,
            1,
            id="windows-ambiguous-case",
        ),
        pytest.param("DOCS/A.md", ["docs/a.md"], False, {}, (), 1, 0, id="posix-case"),
    ],
)
def test_opens_resolve_to_tracked_data_paths(
    tmp_path: Path,
    opened: str,
    tracked: list[str],
    windows: bool,
    readers: dict[str, tuple[str, ...]],
    doubt: tuple[str, ...],
    unresolved: int,
    ambiguous: int,
) -> None:
    evidence = _evidence(
        tmp_path / "rec",
        {"root": [_start("root", "pass-1"), _open("root", "tests/test_a.py", opened)]},
        tracked=tracked,
        windows=windows,
    )
    assert evidence.data_readers == readers
    assert evidence.data_doubt == doubt
    assert evidence.census["unresolved_opens"] == unresolved
    assert evidence.census["ambiguous_opens"] == ambiguous


def test_collected_nodes_keep_deselected_only_when_never_run(tmp_path: Path) -> None:
    records = tmp_path / "rec"
    _write(
        records / "collected-a.txt",
        "+tests/test_a.py::test_x\n-tests/test_t.py::test_timing\n-tests/test_a.py::test_y\n",
    )
    _write(records / "collected-b.txt", "+tests/test_a.py::test_y\n-tests/test_t.py::test_timing\n")
    collected, deselected = select_tests.collected_nodes(records)
    assert collected == ("tests/test_a.py::test_x", "tests/test_a.py::test_y")
    assert deselected == ("tests/test_t.py::test_timing",)


def test_the_census_counts_every_record_file(tmp_path: Path) -> None:
    evidence = _evidence(
        tmp_path / "rec",
        {
            "root": [_start("root", "pass-1")],
            "worker": [_start("worker", "root")],
            "empty": [],
        },
    )
    assert evidence.census["record_files"] == 3
    assert evidence.census["empty_record_files"] == 1
    assert evidence.census["problem_count"] == 0


# ---------------------------------------------------------------------------
# Coverage, commands and the stop rules
# ---------------------------------------------------------------------------


def test_contexts_are_read_by_the_recorded_name(tmp_path: Path) -> None:
    """S1c1-F4: coverage is asked by the name it recorded (backslashes); only the map's name is normalised."""
    import coverage

    data_file = tmp_path / "pass-1.coverage"
    data = coverage.CoverageData(basename=str(data_file))
    data.set_context("tests/test_a.py::test_x[1]|run")
    data.add_lines({"src\\probos\\alpha.py": [1, 2], "tests\\test_a.py": [1, 2]})
    # Round 2 (A5): the unparametrized ``test_y|setup`` context is the one that separates the node id
    # from the recorded context name: in ``test_x[1]|run`` the ``[`` cut of ``context_for_node`` already
    # removes the phase suffix, so a mutant that read the node id passed this test on M3.
    data.set_context("tests/test_a.py::TestK::test_y|setup")
    data.add_lines({"src\\probos\\alpha.py": [3]})
    data.set_context("")
    data.add_lines({"src\\probos\\beta.py": [1]})
    data.write()
    data.close()

    contexts, measured = select_tests.contexts_from_coverage(data_file, tmp_path)
    assert contexts == {
        "tests.test_a.test_x": {"src/probos/alpha.py"},
        "tests.test_a.TestK.test_y": {"src/probos/alpha.py"},
    }
    assert measured == {"src/probos/alpha.py", "src/probos/beta.py"}


def test_the_two_pass_commands(tmp_path: Path) -> None:
    rc_file = tmp_path / "pass.coveragerc"
    first = select_tests.capture_command(
        targets=["tests"], rc_file=rc_file, workers=12, marker="not process_timing"
    )
    assert _has_pair(first, "-m", "not process_timing")
    assert _has_pair(first, "-n", "12") and "--dist=loadfile" in first
    for token in ("--cov=src/probos", "--cov-context=test", "--cov-report="):
        assert token in first
    assert _has_pair(first, "-p", "_probos_capture_plugin")
    for override in select_tests.CAPTURE_PYTEST_OVERRIDES:
        assert _has_pair(first, "-o", override)

    second = select_tests.capture_command(
        targets=["tests/test_t.py"], rc_file=rc_file, workers=None, marker="process_timing"
    )
    assert _has_pair(second, "-m", "process_timing")
    assert _has_pair(second, "-n", "0")
    assert not any(item.startswith("--dist") for item in second)


# BF-1045 (#2087): the interpreter each pass's pytest and its supervisor run under.


def test_the_pass_command_runs_under_the_given_python(tmp_path: Path) -> None:
    rc_file = tmp_path / "pass.coveragerc"
    for given in (tmp_path / "venv" / "Scripts" / "python.exe", tmp_path / "other" / "pythonw.exe"):
        for form in (given, str(given)):
            command = select_tests.capture_command(
                targets=["tests"], rc_file=rc_file, workers=None, marker="process_timing", python=form
            )
            assert command[:3] == [str(given), "-m", "pytest"]


@pytest.mark.parametrize(
    ("name", "expected"),
    [pytest.param("pythonw.exe", "python.exe", id="pythonw"), pytest.param("python.exe", "python.exe", id="python")],
)
def test_the_pass_command_defaults_to_the_console_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, expected: str
) -> None:
    scripts = tmp_path / "Scripts"
    monkeypatch.setattr(sys, "executable", str(scripts / name))
    command = select_tests.capture_command(
        targets=["tests"], rc_file=tmp_path / "pass.coveragerc", workers=None, marker="process_timing"
    )
    assert command[0] == str(scripts / expected)


@pytest.mark.parametrize(
    "name",
    [
        pytest.param("pythonw.exe", id="pythonw"),
        pytest.param("PythonW.EXE", id="pythonw-capitals"),
        pytest.param("python.exe", id="python"),
        pytest.param("python3", id="no-exe"),
    ],
)
def test_the_console_interpreter_is_the_nightly_s_rule(tmp_path: Path, name: str) -> None:
    executable = tmp_path / "Scripts" / name
    expected = nightly_gate.default_python(str(executable))
    assert select_tests.console_interpreter(executable) == expected
    assert select_tests.console_interpreter(str(executable)) == expected


class _Launched(Exception):
    """Raised by the recording ``Popen`` once it has the supervisor's launch; no process starts."""


def _supervisor_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, base: Path
) -> tuple[list[str], dict[str, Any], list[str]]:
    """The argv and keyword arguments ``run_capture_pass`` hands to ``Popen`` when ``base`` is
    ``sys._base_executable``, and the pass's command."""
    monkeypatch.setattr(sys, "_base_executable", str(base), raising=False)
    seen: list[tuple[list[str], dict[str, Any]]] = []

    def record(argv: Sequence[str], **kwargs: Any) -> Any:
        seen.append((list(argv), kwargs))
        raise _Launched

    monkeypatch.setattr(select_tests.subprocess, "Popen", record)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    watch = select_tests._Watch(
        deadline=time.monotonic() + 600,
        limits=select_tests.CaptureLimits(),
        scratch=scratch,
        charge=lambda: None,
    )
    command = [str(tmp_path / "venv" / "Scripts" / "python.exe"), "-c", "pass"]
    with pytest.raises(_Launched):
        select_tests.run_capture_pass(
            command, cwd=tmp_path, environment={}, log=tmp_path / "pass.log", watch=watch
        )
    (launch,) = seen
    return launch[0], launch[1], command


@pytest.mark.parametrize("name", [pytest.param("pythonw.exe", id="pythonw"), pytest.param("python.exe", id="python")])
def test_the_supervisor_runs_on_the_console_base_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    base = tmp_path / "base"
    argv, _kwargs, command = _supervisor_launch(tmp_path, monkeypatch, base / name)
    assert argv[:2] == [str(base / "python.exe"), "-I"]
    assert argv[argv.index("--") + 1 :] == command


def test_the_supervisor_starts_without_a_window_in_its_own_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _argv, kwargs, _command = _supervisor_launch(tmp_path, monkeypatch, tmp_path / "base" / "python.exe")
    if ON_WINDOWS:
        assert kwargs["creationflags"] == subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        assert "start_new_session" not in kwargs
    else:
        assert kwargs["start_new_session"] is True and "creationflags" not in kwargs


def test_each_pass_runs_under_the_capture_s_python(
    planted_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    seen: list[tuple[str, Any]] = []

    def fake_pass(name: str, **arguments: Any) -> dict[str, Any]:
        seen.append((name, arguments["python"]))
        return {
            "name": name,
            "workers": arguments["workers"],
            "targets": len(arguments["targets"]),
            "exit_code": 0 if len(seen) == 1 else 1,
            "stopped": "",
            "seconds": 0.0,
            "data_file": "unused",
        }

    monkeypatch.setattr(select_tests, "_capture_pass", fake_pass)
    monkeypatch.setattr(select_tests, "collected_nodes", lambda records: ((), ("tests/test_t.py::test_x",)))
    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=tmp_path / "map.json",
        census=None,
        workers=1,
        charge=lambda: CALM,
        python=python,
    )
    assert destination is None and len(errors) == 1
    assert seen == [(select_tests.CAPTURE_PASSES[0], python), (select_tests.CAPTURE_PASSES[1], python)]


def test_a_pass_command_names_the_capture_s_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[list[str]] = []

    def fake_run(command: Sequence[str], **kwargs: Any) -> tuple[int | None, str]:
        commands.append(list(command))
        return 0, ""

    monkeypatch.setattr(select_tests, "run_capture_pass", fake_run)
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    watch = select_tests._Watch(
        deadline=time.monotonic() + 600, limits=select_tests.CaptureLimits(), scratch=scratch, charge=lambda: None
    )
    select_tests._capture_pass(
        select_tests.CAPTURE_PASSES[1],
        targets=["tests/test_t.py"],
        workers=None,
        marker="process_timing",
        scratch=scratch,
        hook_dir=tmp_path / "hook",
        records=tmp_path / "rec",
        repo_root=tmp_path,
        watch=watch,
        python=python,
    )
    assert [command[:3] for command in commands] == [[str(python), "-m", "pytest"]]


@pytest.mark.parametrize(
    ("charge", "workers"),
    [
        pytest.param(40, 8, id="low"),
        pytest.param(51.0, 8, id="old-first-bound"),
        pytest.param(58.0, 8, id="the-bound"),
        pytest.param(58.01, None, id="above-the-bound"),
        pytest.param(60.0, None, id="old-second-bound"),
        pytest.param(None, None, id="unreadable"),
    ],
)
def test_capture_workers_follow_the_commit_charge(charge: float | None, workers: int | None) -> None:
    assert select_tests.capture_workers(charge) == workers


@pytest.mark.process_timing(reason="a stopped pass's process tree must be killed and reaped within 30 s")
@pytest.mark.parametrize(
    ("limits", "charge", "scratch_bytes", "reason", "charge_peak", "scratch_peak"),
    [
        pytest.param(
            select_tests.CaptureLimits(
                timeout_seconds=1.0, max_scratch_bytes=10**9, max_commit_percent=92.0, poll_seconds=0.2
            ),
            CALM,
            0,
            "ran past",
            CALM,
            0,
            id="timeout",
        ),
        pytest.param(
            select_tests.CaptureLimits(
                timeout_seconds=25.0, max_scratch_bytes=10, max_commit_percent=92.0, poll_seconds=0.2
            ),
            CALM,
            11,
            "scratch directory",
            CALM,
            11,
            id="scratch",
        ),
        pytest.param(
            select_tests.CaptureLimits(
                timeout_seconds=25.0, max_scratch_bytes=10**9, max_commit_percent=92.0, poll_seconds=0.2
            ),
            92.0,
            0,
            "commit charge",
            92.0,
            0,
            id="charge",
        ),
    ],
)
def test_a_pass_stops_at_each_limit(
    tmp_path: Path,
    limits: Any,
    charge: float,
    scratch_bytes: int,
    reason: str,
    charge_peak: float,
    scratch_peak: int,
) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    if scratch_bytes:
        (scratch / "weight.bin").write_bytes(b"x" * scratch_bytes)
    watch = select_tests._Watch(
        deadline=time.monotonic() + limits.timeout_seconds,
        limits=limits,
        scratch=scratch,
        charge=lambda: charge,
    )
    started = time.monotonic()
    code, stopped = select_tests.run_capture_pass(
        [sys.executable, "-c", "import time; time.sleep(120)"],
        cwd=tmp_path,
        environment=dict(os.environ),
        log=tmp_path / "pass.log",
        watch=watch,
    )
    assert time.monotonic() - started < 30
    assert code is None
    assert reason in stopped
    assert watch.charge_peak == charge_peak
    assert watch.scratch_peak == scratch_peak


def test_the_capture_refuses_without_a_worker_count(planted_repo: Path, tmp_path: Path) -> None:
    output, census = tmp_path / "map.json", tmp_path / "census.json"
    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=output,
        census=census,
        charge=lambda: 75.0,
    )
    assert destination is None
    assert len(errors) == 1 and errors[0].startswith(select_tests.CAPTURE_REFUSED_PREFIX)
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert figures["workers"] is None
    assert not output.exists()


# ---------------------------------------------------------------------------
# The planted capture (the seam: plugin -> hook -> passes -> map)
# ---------------------------------------------------------------------------


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
def test_a_planted_capture_writes_contexts_readers_and_doubt(planted_repo: Path, tmp_path: Path) -> None:
    destination, errors, output, census = _planted_capture(planted_repo, tmp_path, workers=2)

    assert errors == [], errors
    assert destination == output
    test_map, load_errors = select_tests.load_map(output)
    assert load_errors == [] and test_map is not None
    assert test_map.map_version == select_tests.MAP_VERSION == "2"
    for context in ("tests.test_a.test_reads", "tests.test_a.test_uses_shared", "tests.test_t.test_timing"):
        assert test_map.contexts[context] == ("src/probos/alpha.py",)
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["data_readers"] == {"docs/a.md": ["tests/test_a.py"], "docs/e.md": ["tests/test_t.py"]}
    assert payload["data_doubt"] == ["docs/b.md", "docs/c.md", "docs/d.md"]
    assert payload["data_readers_cover_children"] is ON_WINDOWS
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert [item["exit_code"] for item in figures["passes"]] == [0, 0]
    assert figures["counts"]["collected"] == 4
    # S2b P-16: each pass that ran leaves its log beside the census.
    for index, name in enumerate(("pass-1", "pass-2")):
        kept = tmp_path / f"census-{name}.log"
        assert figures["passes"][index]["log"] == kept.as_posix()
        assert kept.is_file()
    assert b"3 passed" in (tmp_path / "census-pass-1.log").read_bytes()
    assert b"1 passed" in (tmp_path / "census-pass-2.log").read_bytes()


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
def test_a_red_pass_writes_no_map(planted_repo: Path, tmp_path: Path) -> None:
    _write(planted_repo / "tests" / "test_red.py", "def test_red():\n    assert False\n")
    _git(planted_repo, "add", "tests/test_red.py")
    _commit(planted_repo, "a red test")

    destination, errors, output, census = _planted_capture(planted_repo, tmp_path, workers=2)

    assert destination is None
    assert len(errors) == 1 and "instrumented run exited 1 in pass-1" in errors[0]
    assert not output.exists()
    # S2b P-16: the red pass's log names its failed node, and no second pass ran.
    log = tmp_path / "census-pass-1.log"
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert len(figures["passes"]) == 1 and figures["passes"][0]["log"] == log.as_posix()
    kept = log.read_bytes()
    assert b"FAILED tests/test_red.py::test_red" in kept
    assert b"1 failed" in kept
    assert not (tmp_path / "census-pass-2.log").exists()


def test_the_cli_capture_holds_the_gate_lock(
    planted_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(select_tests, "_REPO_ROOT", planted_repo)
    lock_path = select_tests.gate_lock_path(planted_repo)
    assert lock_path is not None
    output, census = tmp_path / "map.json", tmp_path / "census.json"

    with _run_test_gate_under_test.GateLock(lock_path):
        code = select_tests.main(["--capture-map", "--output", str(output), "--census", str(census)])

    assert code == select_tests.EXIT_LOCK_HELD
    assert "the gate lock is held" in capsys.readouterr().err
    assert not output.exists() and not census.exists()


# ---------------------------------------------------------------------------
# Rule 3 and the map (synthetic repositories)
# ---------------------------------------------------------------------------


def test_a_doubted_path_is_unmapped_even_when_a_test_names_it() -> None:
    index = select_tests.name_index(
        ("docs/a.md", "tests/test_a.py"),
        {"tests/test_a.py": select_tests.path_names('P = "docs/a.md"\n')},
    )
    readers = {"docs/a.md": ("tests/test_a.py",)}

    named = select_tests.classify_data_path("docs/a.md", index, readers)
    assert named.rule == "" and named.evidence == ("tests/test_a.py",)

    doubted = select_tests.classify_data_path("docs/a.md", index, readers, doubted=True)
    assert doubted.rule == "data-unmapped"
    assert "outside any test's setup or call" in doubted.detail


@pytest.mark.parametrize(
    ("covered", "named", "control_verdict", "control_reasons", "added_reasons"),
    [
        pytest.param(False, False, "selected", (), ("data-unmapped",), id="no-flag-unnamed"),
        pytest.param(True, False, "selected", (), ("data-unmapped",), id="flag-unnamed"),
        pytest.param(True, True, "selected", (), ("data-unmapped",), id="flag-named-by-code"),
        pytest.param(
            False,
            True,
            "fail-broad",
            ("data-read-by-code",),
            ("data-read-by-code",),
            id="no-flag-named-by-code",
        ),
    ],
)
def test_a_path_absent_at_the_map_base_is_never_neutral(
    hermetic_git: None,
    tmp_path: Path,
    covered: bool,
    named: bool,
    control_verdict: str,
    control_reasons: tuple[str, ...],
    added_reasons: tuple[str, ...],
) -> None:
    """S2a-C3: the capture could not have seen a test open a path that was not in the map's base."""
    files = dict(BASE_FILES)
    if named:
        files["src/probos/loader.py"] = 'PATHS = ("docs/new.md", "docs/old.md")\n'
    repo, base, tree = _init_repo(tmp_path, files)
    test_map = _map_of(base, tree, data_readers={}, data_readers_cover_children=covered)

    # The control: a path present at the base and changed.
    _write(repo / "docs" / "old.md", "old, revised\n")
    control = _select(repo, test_map)
    assert (control.verdict, control.reasons) == (control_verdict, control_reasons)
    if control_verdict == "selected":
        assert [d for d in control.details if d.startswith("neutral: docs/old.md: ")]

    # A path added after the base is never neutral.
    _write(repo / "docs" / "new.md", "new\n")
    _git(repo, "add", "docs/new.md")
    added = _select(repo, test_map)
    assert added.verdict == "fail-broad"
    assert added.reasons == added_reasons
    if added_reasons == ("data-unmapped",):
        assert any(
            d.startswith("data-unmapped: docs/new.md: absent at the map's base") for d in added.details
        )
        assert not [d for d in added.details if d.startswith("neutral: docs/new.md")]


@pytest.mark.parametrize(
    ("doubt", "readers_kept", "expected"),
    [
        pytest.param(ABSENT, True, (), id="absent"),
        pytest.param(["docs\\b.md", "docs/a.md"], True, ("docs/a.md", "docs/b.md"), id="slashed-and-sorted"),
        pytest.param("docs/a.md", False, (), id="not-a-list"),
        pytest.param([1], False, (), id="not-strings"),
    ],
)
def test_load_map_reads_the_doubt_list(
    tmp_path: Path, doubt: object, readers_kept: bool, expected: tuple[str, ...]
) -> None:
    payload: dict[str, Any] = {
        "schema_version": select_tests.SCHEMA_VERSION,
        "contexts": {},
        "data_readers": {"docs/a.md": ["tests/test_a.py"]},
        "data_readers_cover_children": True,
    }
    if doubt is not ABSENT:
        payload["data_doubt"] = doubt
    path = tmp_path / "map.json"
    _write(path, json.dumps(payload))

    test_map, errors = select_tests.load_map(path)

    assert errors == [] and test_map is not None
    assert test_map.data_doubt == expected
    if readers_kept:
        assert test_map.data_readers == {"docs/a.md": ("tests/test_a.py",)}
        assert test_map.data_readers_cover_children is True
    else:
        assert test_map.data_readers is None
        assert test_map.data_readers_cover_children is False


def test_the_map_version_names_the_s2b_capture(hermetic_git: None, tmp_path: Path) -> None:
    assert select_tests.MAP_VERSION == "2"
    repo, commit, tree = _init_repo(tmp_path, BASE_FILES)

    current = select_tests.validate_map(_map_of(commit, tree), repo)
    stale = select_tests.validate_map(_map_of(commit, tree, map_version="1"), repo)

    assert current == []
    assert [rule for rule, _detail in stale] == ["map-schema"]


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("scripts/_capture_audit.py", id="capture-audit"),
        pytest.param("scripts/_capture_pytest_plugin.py", id="capture-plugin"),
        pytest.param("scripts/testmap_store.py", id="testmap-store"),
        pytest.param("tests/test_ad1391_map_capture.py", id="this-test"),
    ],
)
def test_the_selector_treats_the_capture_files_as_itself(
    hermetic_git: None, tmp_path: Path, path: str
) -> None:
    repo, commit, tree = _init_repo(tmp_path, {**BASE_FILES, path: "X = 1\n"})
    _write(repo / path, "X = 2\n")

    result = _select(repo, _map_of(commit, tree))

    assert result.verdict == "fail-broad"
    assert "selector-self-change" in result.reasons
    assert f"selector-self-change: {path} matches {path}" in result.details


# ---------------------------------------------------------------------------
# The store, the vouch and the hook (stores under tmp_path)
# ---------------------------------------------------------------------------


def _remove_vouch(published: _Published) -> None:
    published.vouch_path.unlink()


def _schema_two(published: _Published) -> None:
    published.edit_vouch(schema_version=2)


def _change_map_bytes(published: _Published) -> None:
    published.map_path.write_bytes(published.map_path.read_bytes() + b" ")


def _change_receipt_bytes(published: _Published) -> None:
    published.receipt.write_bytes(published.receipt.read_bytes() + b" ")


def _red_pytest_exit(published: _Published) -> None:
    published.rewrite_receipt(pytest_exit_code=1)


def _false_wrapper_exit(published: _Published) -> None:
    published.rewrite_receipt(wrapper_exit_code=False)


def _preflight_receipt(published: _Published) -> None:
    published.rewrite_receipt(preflight_only=True)


def _receipt_of_another_commit(published: _Published) -> None:
    published.rewrite_receipt(commit=OTHER_COMMIT)


def _selected_receipt(published: _Published) -> None:
    payload = {
        "receipt_kind": "selected",
        "status": {"wrapper_exit_code": 0, "pytest_exit_code": 0, "preflight_only": False},
        "tree": {"head": COMMIT, "head_tree": TREE},
    }
    _write(published.receipt, json.dumps(payload, indent=2, sort_keys=True) + "\n")


def _map_of_another_base(published: _Published) -> None:
    # The map changes, and the vouch's digest of it follows, so only the base binding is left to refuse it.
    _write_map(published.map_path, commit=OTHER_COMMIT, tree=TREE)
    published.edit_vouch(map_sha256=hashlib.sha256(published.map_path.read_bytes()).hexdigest())


def _unchanged(published: _Published) -> None:
    return None


@pytest.mark.parametrize(
    ("mutate", "age", "refusal"),
    [
        pytest.param(_unchanged, timedelta(0), None, id="fresh"),
        pytest.param(_unchanged, timedelta(hours=28), None, id="exactly-28h"),
        pytest.param(_unchanged, timedelta(hours=28, seconds=1), "more than 28 h", id="older-than-28h"),
        pytest.param(_unchanged, timedelta(seconds=-1), "after now", id="future"),
        pytest.param(_remove_vouch, timedelta(0), "no readable vouch", id="no-vouch"),
        pytest.param(_schema_two, timedelta(0), "schema_version is missing or invalid", id="schema-2"),
        pytest.param(_change_map_bytes, timedelta(0), "not the vouched one", id="map-changed"),
        pytest.param(_change_receipt_bytes, timedelta(0), "receipt is not the vouched one", id="receipt-changed"),
        pytest.param(_red_pytest_exit, timedelta(0), "not green", id="exit-1"),
        pytest.param(_false_wrapper_exit, timedelta(0), "not green", id="exit-false"),
        pytest.param(_preflight_receipt, timedelta(0), "preflight-only", id="preflight"),
        pytest.param(_receipt_of_another_commit, timedelta(0), "is for commit", id="other-commit"),
        pytest.param(_selected_receipt, timedelta(0), "not a schema-1", id="selected-receipt"),
        pytest.param(_map_of_another_base, timedelta(0), "is not the vouched commit", id="base"),
    ],
)
def test_a_fresh_vouched_map_loads_and_each_broken_binding_refuses(
    tmp_path: Path,
    mutate: Callable[[_Published], None],
    age: timedelta,
    refusal: str | None,
) -> None:
    published = _Published(tmp_path)
    mutate(published)

    test_map, problems, path = select_tests.load_vouched_map(published.store, now=FIXED + age)

    if refusal is None:
        assert problems == []
        assert test_map is not None and test_map.base_commit == COMMIT
        assert path == published.map_path
    else:
        assert test_map is None
        assert any(refusal in problem for problem in problems), problems


def test_publish_stores_then_vouches_and_keeps_the_newest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish = _testmap_store_under_test.publish
    receipt = _write_receipt(tmp_path / "receipt.json", commit=COMMIT, tree=TREE)
    source = _write_map(tmp_path / "source-map.json", commit=COMMIT, tree=TREE)
    store = tmp_path / "store"

    names: list[str] = []
    moment = ""
    for hour in range(4):
        stored, moment = publish(
            store,
            map_source=source,
            commit=COMMIT,
            tree=TREE,
            receipt=receipt,
            now=FIXED + timedelta(hours=hour),
        )
        names.append(stored.name)
    assert len(set(names)) == 4
    assert sorted(path.name for path in store.glob("testmap-*.json")) == sorted(names[1:])
    vouch = json.loads((store / "current.json").read_text(encoding="utf-8"))
    assert vouch["map"] == names[-1]
    assert vouch["vouched_at"] == moment == (FIXED + timedelta(hours=3)).isoformat(timespec="seconds")
    assert (vouch["commit"], vouch["tree"]) == (COMMIT, TREE)
    assert vouch["map_sha256"] == hashlib.sha256((store / names[-1]).read_bytes()).hexdigest()

    before = _snapshot(store)
    with monkeypatch.context() as patch:
        patch.setattr(_testmap_store_under_test.selector, "MAP_MAX_BYTES", 10)
        with pytest.raises(ValueError, match="over 10"):
            publish(
                store,
                map_source=source,
                commit=COMMIT,
                tree=TREE,
                receipt=receipt,
                now=FIXED + timedelta(hours=9),
            )
    assert _snapshot(store) == before
    other = _write_map(tmp_path / "other-map.json", commit=OTHER_COMMIT, tree=OTHER_TREE)
    with pytest.raises(ValueError, match="not the night's commit"):
        publish(
            store,
            map_source=other,
            commit=COMMIT,
            tree=TREE,
            receipt=receipt,
            now=FIXED + timedelta(hours=9),
        )
    assert _snapshot(store) == before

    # The map just vouched is never pruned, even when its capture time sorts before every stored map.
    earliest, _moment = publish(
        store,
        map_source=source,
        commit=COMMIT,
        tree=TREE,
        receipt=receipt,
        now=FIXED - timedelta(hours=1),
    )
    assert earliest.is_file()
    assert sorted(path.name for path in store.glob("testmap-*.json")) == sorted([*names[1:], earliest.name])
    assert json.loads((store / "current.json").read_text(encoding="utf-8"))["map"] == earliest.name


@pytest.mark.parametrize(
    ("commit", "receipt_sha256", "published", "refusal"),
    [
        pytest.param(None, None, True, None, id="same"),
        pytest.param(OTHER_COMMIT, None, True, f"not {OTHER_COMMIT}", id="other-commit"),
        pytest.param(None, "0" * 64, True, "not the night's receipt", id="other-receipt"),
        pytest.param(None, None, False, "no readable vouch", id="no-vouch"),
    ],
)
def test_revouch_renews_only_the_same_commit_and_receipt(
    tmp_path: Path,
    commit: str | None,
    receipt_sha256: str | None,
    published: bool,
    refusal: str | None,
) -> None:
    store = tmp_path / "store"
    store.mkdir()
    receipt = _write_receipt(tmp_path / "receipt.json", commit=COMMIT, tree=TREE)
    if published:
        source = _write_map(tmp_path / "source-map.json", commit=COMMIT, tree=TREE)
        _testmap_store_under_test.publish(
            store, map_source=source, commit=COMMIT, tree=TREE, receipt=receipt, now=FIXED
        )
    vouch_path = store / "current.json"
    before_bytes = vouch_path.read_bytes() if vouch_path.exists() else None
    renewed_at = FIXED + timedelta(hours=30)
    arguments = {
        "commit": commit or COMMIT,
        "receipt_sha256": receipt_sha256 or hashlib.sha256(receipt.read_bytes()).hexdigest(),
        "now": renewed_at,
    }

    if refusal is None:
        before = json.loads(before_bytes.decode("utf-8"))
        path, moment = _testmap_store_under_test.revouch(store, **arguments)
        after = json.loads(vouch_path.read_text(encoding="utf-8"))
        assert moment == renewed_at.isoformat(timespec="seconds") != before["vouched_at"]
        assert path == store / before["map"]
        assert after == {**before, "vouched_at": moment}
    else:
        with pytest.raises(ValueError) as caught:
            _testmap_store_under_test.revouch(store, **arguments)
        assert refusal in str(caught.value)
        assert (vouch_path.read_bytes() if vouch_path.exists() else None) == before_bytes


@pytest.mark.parametrize(
    ("case", "status", "detail", "capture_calls"),
    [
        pytest.param("no-store", "refused", "LOCALAPPDATA is not set", 0, id="no-store"),
        pytest.param("no-tree", "refused", "no tree", 0, id="no-tree"),
        pytest.param("other-commit", "refused", "not the night's commit", 0, id="other-commit"),
        pytest.param("red-receipt", "refused", "not green", 0, id="red-receipt"),
        pytest.param("lock-held", "refused", "the gate lock is held", 0, id="lock-held"),
        pytest.param("capture-refused", "refused", "capture refused: planted", 1, id="capture-refused"),
        pytest.param("capture-failed", "error", "instrumented run exited 1", 1, id="capture-failed"),
    ],
)
def test_the_capture_hook_refuses_before_capturing(
    hermetic_git: None, tmp_path: Path, case: str, status: str, detail: str, capture_calls: int
) -> None:
    repo, commit, tree = _init_repo(tmp_path, BASE_FILES)
    receipt = _write_receipt(tmp_path / "receipt.json", commit=commit, tree=tree)
    store: Path | None = tmp_path / "store"
    night_commit: str = commit
    night_tree: str | None = tree
    lock_error: Exception | None = None
    result: tuple[Path | None, list[str]] = (None, ["capture refused: planted"])
    if case == "no-store":
        store = None
    elif case == "no-tree":
        night_tree = None
    elif case == "other-commit":
        # A green receipt of the night's commit, for a checkout that is at another commit.
        night_commit, night_tree = OTHER_COMMIT, OTHER_TREE
        _write_receipt(receipt, commit=OTHER_COMMIT, tree=OTHER_TREE)
    elif case == "red-receipt":
        _write_receipt(receipt, commit=commit, tree=tree, pytest_exit_code=1)
    elif case == "lock-held":
        lock_error = RuntimeError("planted: another gate owns the lock")
    elif case == "capture-failed":
        result = (None, ["instrumented run exited 1 in pass-1; a map captured from a red tree is not usable"])

    calls: list[dict[str, Any]] = []
    events: list[str] = []

    def capture(**arguments: Any) -> tuple[Path | None, list[str]]:
        calls.append(arguments)
        return result

    def lock_factory(path: Path) -> _RecordingLock:
        if lock_error is not None:
            raise lock_error
        return _RecordingLock(events)

    hook = _testmap_store_under_test.CaptureHook(
        repo_root=repo,
        store=store,
        outcome=nightly_gate.ns.MapOutcome,
        lock_factory=lock_factory,
        capture=capture,
        clock=lambda: FIXED,
    )

    outcome = hook.capture(
        commit=night_commit, tree=night_tree, receipt=receipt, archive_dir=tmp_path / "archive"
    )

    assert isinstance(outcome, nightly_gate.ns.MapOutcome)
    assert outcome.status == status
    assert detail in outcome.detail
    assert outcome.path is None and outcome.vouched_at is None
    assert len(calls) == capture_calls
    assert store is None or not (store / "current.json").exists()


def test_a_captured_map_is_what_the_selector_selects_from(hermetic_git: None, tmp_path: Path) -> None:
    """The chain: the hook locks, captures and publishes; the selector reads only through the vouch; a later
    re-vouch renews it."""
    repo, commit, tree = _init_repo(tmp_path, BASE_FILES)
    receipt = _write_receipt(tmp_path / "receipt.json", commit=commit, tree=tree)
    store = tmp_path / "store"
    events: list[str] = []
    lock_paths: list[Path] = []
    clock = [FIXED]

    def lock_factory(path: Path) -> _RecordingLock:
        lock_paths.append(path)
        return _RecordingLock(events)

    def capture(
        *, repo_root: Path, targets: list[str], output: Path, census: Path, python: Path | str | None = None
    ) -> tuple[Path | None, list[str]]:
        # BF-1045: the hook hands its python to the capture; this hook was built without one.
        assert python is None
        events.append("capture")
        _write_map(
            output,
            commit=commit,
            tree=tree,
            contexts={"tests.test_alpha.test_one": ["src/probos/alpha.py"]},
            measured_files=["src/probos/alpha.py"],
            data_readers={},
        )
        return output, []

    hook = _testmap_store_under_test.CaptureHook(
        repo_root=repo,
        store=store,
        outcome=nightly_gate.ns.MapOutcome,
        lock_factory=lock_factory,
        capture=capture,
        clock=lambda: clock[0],
    )

    outcome = hook.capture(commit=commit, tree=tree, receipt=receipt, archive_dir=tmp_path / "archive")

    assert outcome.status == "captured"
    assert outcome.vouched_at == FIXED.isoformat(timespec="seconds")
    assert events == ["lock-enter", "capture", "lock-exit"]
    assert lock_paths == [select_tests.gate_lock_path(repo)]

    test_map, problems, path = select_tests.load_vouched_map(store, now=FIXED + timedelta(hours=1))
    assert problems == [] and test_map is not None
    assert str(path) == outcome.path
    _write(repo / "docs" / "old.md", "old, revised\n")
    result = _select(repo, test_map)
    assert result.verdict == "selected"
    assert [detail for detail in result.details if detail.startswith("neutral: ")] == [
        "neutral: docs/old.md: open-tracking evidence shows no test opens it and no tracked .py file names it"
    ]

    stale, stale_problems, _path = select_tests.load_vouched_map(store, now=FIXED + timedelta(hours=50))
    assert stale is None and any("more than 28 h" in problem for problem in stale_problems)
    clock[0] = FIXED + timedelta(hours=30)
    renewed = hook.revouch(
        commit=commit,
        receipt_sha256=hashlib.sha256(receipt.read_bytes()).hexdigest(),
        vouched_from="r",
    )
    assert renewed.status == "revouched"
    assert renewed.vouched_at == clock[0].isoformat(timespec="seconds")
    later, later_problems, _path = select_tests.load_vouched_map(store, now=FIXED + timedelta(hours=50))
    assert later_problems == [] and later is not None


def test_default_map_hook_is_the_capture_hook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))

    hook = nightly_gate.default_map_hook()

    # nightly_gate loads the store module itself, under its own name: the class is that module's.
    store_module = sys.modules[type(hook).__module__]
    assert type(hook).__name__ == "CaptureHook"
    assert isinstance(hook, store_module.CaptureHook)
    assert Path(store_module.__file__).resolve() == (SCRIPTS / "testmap_store.py").resolve()
    assert hook.outcome is nightly_gate.ns.MapOutcome
    assert hook.repo_root == SCRIPTS.parent
    assert hook.store == tmp_path / "local" / "ProbOS-gate" / "maps"
    assert hook.python is None


def test_default_map_hook_hands_on_the_nightly_s_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    assert nightly_gate.default_map_hook(python).python == python


def test_the_capture_hook_hands_its_python_to_the_capture(hermetic_git: None, tmp_path: Path) -> None:
    repo, commit, tree = _init_repo(tmp_path, BASE_FILES)
    receipt = _write_receipt(tmp_path / "receipt.json", commit=commit, tree=tree)
    python = tmp_path / "venv" / "Scripts" / "python.exe"
    calls: list[dict[str, Any]] = []

    def capture(**arguments: Any) -> tuple[Path | None, list[str]]:
        calls.append(arguments)
        return None, ["planted: no map"]

    hook = _testmap_store_under_test.CaptureHook(
        repo_root=repo,
        store=tmp_path / "store",
        outcome=nightly_gate.ns.MapOutcome,
        lock_factory=lambda path: _RecordingLock([]),
        capture=capture,
        python=python,
    )

    outcome = hook.capture(commit=commit, tree=tree, receipt=receipt, archive_dir=tmp_path / "archive")

    assert outcome.status == "error"
    assert [call["python"] for call in calls] == [python]


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
def test_a_capture_without_contexts_writes_no_map(hermetic_git: None, tmp_path: Path) -> None:
    idle = {
        "conftest.py": PLANTED_CONFTEST,
        "src/probos/__init__.py": "",
        "src/probos/alpha.py": "VALUE = 1\n",
        "docs/c.md": "c\n",
        "tests/test_idle.py": (
            "from probos import alpha\n\n\ndef test_idle():\n    assert alpha.VALUE == 1\n"
        ),
    }
    repo, _commit_id, _tree_id = _init_repo(tmp_path, idle)

    destination, errors, output, _census = _planted_capture(repo, tmp_path, workers=1)

    assert destination is None
    assert len(errors) == 1 and "no test context" in errors[0]
    assert not output.exists()


# ---------------------------------------------------------------------------
# The pass logs kept beside the census (S2b P-16)
# ---------------------------------------------------------------------------


def _numbered_lines(size: int) -> bytes:
    """``size`` bytes of numbered lines, so a cut keeps lines that say where it fell."""
    lines = b"".join(f"line {number:08d}\n".encode("ascii") for number in range(size // 14 + 1))
    return lines[:size]


class _Charges:
    """A commit-charge stub: 40.0 on its first call and 95.0 on every later one."""

    def __init__(self) -> None:
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        return 40.0 if self.calls == 1 else 95.0


@pytest.mark.parametrize(
    "size",
    [
        pytest.param(100, id="short"),
        pytest.param(select_tests.PASS_LOG_KEPT_BYTES, id="exactly-the-bound"),
        pytest.param(select_tests.PASS_LOG_KEPT_BYTES + 1000, id="long"),
        pytest.param(None, id="missing"),
    ],
)
def test_a_pass_log_is_kept_whole_or_cut_to_its_head_and_tail(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], size: int | None
) -> None:
    log = tmp_path / "scratch" / "pass-1.log"
    kept = tmp_path / "archive" / "night" / "census-pass-1.log"  # neither directory exists yet
    data = b""
    if size is not None:
        data = _numbered_lines(size)
        log.parent.mkdir()
        log.write_bytes(data)

    result = select_tests.keep_pass_log(log, kept)

    if size is None:
        assert result is None
        assert not kept.exists()
        assert str(log) in capsys.readouterr().err
    else:
        head, bound = select_tests.PASS_LOG_HEAD_BYTES, select_tests.PASS_LOG_KEPT_BYTES
        if size <= bound:
            expected = data
        else:
            expected = data[:head] + b"\n[... 1000 bytes omitted ...]\n" + data[-(bound - head) :]
        assert result == kept.as_posix()
        assert kept.read_bytes() == expected


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
def test_a_stopped_pass_keeps_its_log(planted_repo: Path, tmp_path: Path) -> None:
    output, census = tmp_path / "map.json", tmp_path / "census.json"

    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=output,
        census=census,
        workers=1,
        limits=select_tests.CaptureLimits(poll_seconds=0.2),
        charge=_Charges(),
    )

    assert destination is None
    assert len(errors) == 1
    assert errors[0].startswith(select_tests.CAPTURE_STOPPED_PREFIX) and "commit charge" in errors[0]
    log = tmp_path / "census-pass-1.log"
    assert log.is_file()  # a pass stopped soon after it started may have printed nothing yet
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert figures["passes"][0]["log"] == log.as_posix()
    assert not output.exists()


# ---------------------------------------------------------------------------
# Spawn names (S2b P-17, D15)
# ---------------------------------------------------------------------------

#: Distinct sentinels standing for frames: the hook passes the frame object that raised the event.
_FRAMES: dict[str | None, object] = {"A": object(), "A2": object(), "B": object(), None: None}
_CREATE_PROCESS = "_winapi.CreateProcess"
_POPEN = "subprocess.Popen"
_GIT_POPEN = (None, "git status", None, None)
_GARBLED = (None, "\x02", None)


def _spawn_programs_in_a_new_thread(
    steps: Sequence[tuple[str, tuple[object, ...], str | None]],
) -> list[str | None]:
    """What ``spawn_program`` returns for each step, all on one fresh thread: its state starts empty."""
    found: list[str | None] = []

    def run() -> None:
        for event, arguments, frame in steps:
            found.append(_capture_audit_under_test.spawn_program(event, arguments, _FRAMES[frame]))

    thread = threading.Thread(target=run)
    thread.start()
    # A7 (round-4 finding 1): no deadline of its own. A hang is stopped by the
    # repository's pytest timeout (``timeout`` in pyproject.toml), never judged here.
    thread.join()
    return found


@pytest.mark.parametrize(
    ("threads", "expected"),
    [
        pytest.param(
            [[(_POPEN, _GIT_POPEN, "A"), (_CREATE_PROCESS, _GARBLED, "A")]],
            [[None, "git"]],
            id="same-frame",
        ),
        pytest.param(
            [[(_POPEN, _GIT_POPEN, "A"), (_CREATE_PROCESS, _GARBLED, "B"), (_CREATE_PROCESS, _GARBLED, "A")]],
            [[None, "?", "?"]],
            id="other-frame",
        ),
        pytest.param(
            [[(_CREATE_PROCESS, ("C:\\x\\python.exe", "\x02", None), "B")]],
            [["python"]],
            id="application",
        ),
        pytest.param(
            [
                [
                    (_POPEN, _GIT_POPEN, "A"),
                    (_POPEN, (None, "python -c pass", None, None), "A2"),
                    (_CREATE_PROCESS, _GARBLED, "A2"),
                ]
            ],
            [[None, None, "python"]],
            id="overwritten",
        ),
        pytest.param(
            [[(_POPEN, _GIT_POPEN, "A")], [(_CREATE_PROCESS, _GARBLED, "A")]],
            [[None], ["?"]],
            id="other-thread",
        ),
        pytest.param(
            [[(_POPEN, _GIT_POPEN, None), (_CREATE_PROCESS, _GARBLED, None)]],
            [[None, "?"]],
            id="no-caller",
        ),
    ],
)
def test_a_popen_name_is_taken_only_by_its_own_frame(
    threads: list[list[tuple[str, tuple[object, ...], str | None]]],
    expected: list[list[str | None]],
) -> None:
    assert [_spawn_programs_in_a_new_thread(steps) for steps in threads] == expected


def _run_hooked(
    tmp_path: Path, code_of: Callable[[Path], str]
) -> tuple[Path, dict[str, list[dict[str, Any]]]]:
    """``code_of(root)`` in a child under the capture's hook, as test 6 runs it (root ``tmp_path/repo`` holding
    ``docs/a.md`` and ``docs/b.md``, records ``tmp_path/rec``, pass ``pass-1``): the records directory and each
    process's records by token."""
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    for name in ("a.md", "b.md"):
        (root / "docs" / name).write_bytes(b"x\n")
    records = tmp_path / "rec"
    records.mkdir()
    environment = select_tests.capture_environment(
        os.environ, hook_dir=hook_dir, records=records, repo_root=root, pass_name="pass-1"
    )
    _run_child(code_of(root.resolve()), environment, tmp_path)
    return records, {path.stem: _read_records(path) for path in sorted(records.glob("*.jsonl"))}


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@WINDOWS_ONLY
def test_a_multiprocessing_child_is_named_by_its_application(tmp_path: Path) -> None:
    code = "\n".join(
        [
            "import multiprocessing, os, sys",
            "if __name__ == '__main__':",
            "    process = multiprocessing.get_context('spawn').Process(target=os.getpid)",
            "    process.start()",
            "    process.join()",
            "    sys.exit(process.exitcode)",
        ]
    )

    records, rows = _run_hooked(tmp_path, lambda root: code)

    assert len(rows) == 2
    (child,) = [token for token, entries in rows.items() if entries[0].get("p") == "pass-1"]
    (grandchild,) = [token for token in rows if token != child]
    # No subprocess.Popen precedes it: multiprocessing names the interpreter as the application.
    assert [(row["e"], row["prog"]) for row in rows[child] if row["k"] == "spawn"] == [
        ("_winapi.CreateProcess", "python")
    ]
    assert rows[grandchild][0]["k"] == "start" and rows[grandchild][0]["p"] == child
    evidence = select_tests.read_audit_records(records, passes=["pass-1"], tracked=[], windows=True)
    assert evidence.cover_children is True


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@WINDOWS_ONLY
def test_os_open_os_system_and_os_spawn_are_recorded(tmp_path: Path) -> None:
    """The evidence on this host for the arguments of three events whose C sources are not pinned."""

    def code_of(root: Path) -> str:
        return "; ".join(
            [
                "import os, shutil",
                f"path = {str(root / 'docs' / 'b.md')!r}",
                "os.environ['PROBOS_CAPTURE_CONTEXT'] = 'tests/test_x.py::test_y|run'",
                "os.close(os.open(path, os.O_RDONLY))",
                "os.system('exit 0')",
                "os.spawnv(os.P_WAIT, shutil.which('git'), ['git', '--version'])",
            ]
        )

    _records, rows = _run_hooked(tmp_path, code_of)

    (child,) = rows
    assert [(row["r"], row["f"]) for row in rows[child] if row["k"] == "open"] == [
        ("tests/test_x.py", "docs/b.md")
    ]
    assert [(row["e"], row["prog"]) for row in rows[child] if row["k"] == "spawn"] == [
        ("os.system", "cmd"),
        ("os.spawn", "git"),
    ]


# ---------------------------------------------------------------------------
# Round-1 repairs (S2b P-18 to P-19; D16 to D19)
# ---------------------------------------------------------------------------


class _CalmThen:
    """A commit-charge stub: ``CALM`` on its first call and ``later`` on every later one."""

    def __init__(self, later: float) -> None:
        self.later = later
        self.calls = 0

    def __call__(self) -> float:
        self.calls += 1
        return CALM if self.calls == 1 else self.later


@pytest.mark.process_timing(reason="a pass's child must start and exit inside one poll interval")
@pytest.mark.parametrize(
    ("limits", "later", "never_launched", "reason", "charge_peak"),
    [
        pytest.param(
            select_tests.CaptureLimits(timeout_seconds=0.0, poll_seconds=0.2),
            CALM,
            True,
            "ran past",
            CALM,
            id="before-launch",
        ),
        pytest.param(
            select_tests.CaptureLimits(timeout_seconds=60.0, poll_seconds=30.0),
            95.0,
            False,
            "commit charge",
            95.0,
            id="after-exit",
        ),
    ],
)
def test_a_pass_is_judged_before_launch_and_after_exit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limits: Any,
    later: float,
    never_launched: bool,
    reason: str,
    charge_peak: float,
) -> None:
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    watch = select_tests._Watch(
        deadline=time.monotonic() + limits.timeout_seconds,
        limits=limits,
        scratch=scratch,
        charge=_CalmThen(later),
    )
    launched: list[Any] = []

    def refuse(*args: Any, **kwargs: Any) -> Any:
        launched.append(args)
        raise AssertionError("a pass was launched after its deadline")

    # Round 2 (A5): [before-launch] used to plant a marker file that the child had to create; on M3 the
    # 0.2 s poll killed a launched child before it wrote the marker in 1 of 6 mutant runs. With the spy no
    # process starts in this case under the contract or any mutant, so the case cannot race.
    if never_launched:
        monkeypatch.setattr(select_tests.subprocess, "Popen", refuse)
    started = time.monotonic()
    result_code, stopped = select_tests.run_capture_pass(
        [sys.executable, "-c", "pass"],
        cwd=tmp_path,
        environment=dict(os.environ),
        log=tmp_path / "pass.log",
        watch=watch,
    )
    # The pass of [after-exit] ends before the first 30 s poll: only the check after its exit saw the charge.
    assert time.monotonic() - started < 25
    assert result_code is None
    assert reason in stopped
    assert watch.charge_peak == charge_peak
    assert launched == []


@pytest.mark.parametrize(
    ("expired", "charge", "reason", "walks", "charge_peak"),
    [
        pytest.param(True, CALM, "ran past", 0, CALM, id="deadline"),
        pytest.param(False, 92.0, "commit charge", 0, 92.0, id="charge"),
        pytest.param(False, CALM, "", 1, CALM, id="calm"),
    ],
)
def test_the_stop_rules_judge_time_and_charge_before_the_scratch_walk(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    expired: bool,
    charge: float,
    reason: str,
    walks: int,
    charge_peak: float,
) -> None:
    calls: list[Path] = []

    def walk(path: Path, check: Callable[[], str] | None = None) -> tuple[int, str]:
        # Round 2: the signature of P-21a; the earlier ``walk(path) -> 0`` fails on P-21b's call.
        calls.append(path)
        return 0, ""

    monkeypatch.setattr(select_tests, "directory_bytes", walk)
    watch = select_tests._Watch(
        # A6: a deadline already past or never reached, so no clock gap can change the verdict.
        deadline=float("-inf") if expired else float("inf"),
        limits=select_tests.CaptureLimits(max_scratch_bytes=10, max_commit_percent=92.0),
        scratch=tmp_path,
        charge=lambda: charge,
    )

    stopped = watch.stop_reason()

    if reason:
        assert reason in stopped
    else:
        assert stopped == ""
    assert len(calls) == walks
    assert watch.charge_peak == charge_peak


_HOLDER = '''\
import importlib.util
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("ad1391_s2b_holder_gate", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules["ad1391_s2b_holder_gate"] = module
spec.loader.exec_module(module)
with module.GateLock(Path(sys.argv[2])):
    Path(sys.argv[3]).write_bytes(b"ready")
    stop = Path(sys.argv[4])
    deadline = time.monotonic() + 120
    while not stop.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
'''
_HOLDER_ROOT = '''\
import subprocess
import sys
import time
from pathlib import Path

holder, gate, lock, ready, stop, mode = sys.argv[1:7]
subprocess.Popen(
    [sys.executable, holder, gate, lock, ready, stop],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
deadline = time.monotonic() + 60
while not Path(ready).exists() and time.monotonic() < deadline:
    time.sleep(0.05)
if mode == "stopped":
    time.sleep(120)
'''


@pytest.mark.process_timing(reason="a pass's descendants must be dead within 10 s of its end")
@pytest.mark.parametrize("mode", ["exited", "stopped"])
def test_a_pass_ends_with_its_whole_tree(tmp_path: Path, mode: str) -> None:
    holder, root = tmp_path / "holder.py", tmp_path / "root.py"
    _write(holder, _HOLDER)
    _write(root, _HOLDER_ROOT)
    lock, ready, stop = tmp_path / "gate.lock", tmp_path / "ready", tmp_path / "stop"
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    limits = select_tests.CaptureLimits(timeout_seconds=60.0, poll_seconds=0.2)
    charge = (lambda: 95.0 if ready.exists() else CALM) if mode == "stopped" else (lambda: CALM)
    watch = select_tests._Watch(
        deadline=time.monotonic() + limits.timeout_seconds, limits=limits, scratch=scratch, charge=charge
    )
    entered: Any = None
    try:
        code, stopped = select_tests.run_capture_pass(
            [sys.executable, str(root), str(holder), str(SCRIPTS / "run_test_gate.py"), str(lock),
             str(ready), str(stop), mode],
            cwd=tmp_path,
            environment=dict(os.environ),
            log=tmp_path / "pass.log",
            watch=watch,
        )
        if mode == "exited":
            assert (code, stopped) == (0, "")
        else:
            assert code is None and "commit charge" in stopped
        assert ready.exists()
        # The holder is a descendant of the pass (in [exited], one that outlived its root): the lock it held
        # is free within 10 s of the pass's end only if the whole tree was ended.
        deadline = time.monotonic() + 10
        while entered is None:
            candidate = _run_test_gate_under_test.GateLock(lock)
            try:
                candidate.__enter__()
            except RuntimeError:
                assert time.monotonic() < deadline, "the holder outlived its pass by more than 10 s"
                time.sleep(0.1)
            else:
                entered = candidate
    finally:
        stop.write_bytes(b"stop")
        if entered is not None:
            entered.__exit__(None, None, None)


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
def test_a_hook_that_cannot_install_ends_its_process(tmp_path: Path) -> None:
    audit = _capture_audit_under_test
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
    root = tmp_path / "repo"
    root.mkdir()
    records = tmp_path / "rec"
    records.mkdir()
    environment = select_tests.capture_environment(
        os.environ, hook_dir=hook_dir, records=records, repo_root=root, pass_name="pass-1"
    )
    # At the END of the list: under a real capture the capture's own pair comes first and still receives
    # this child's start, so the real capture stays balanced.
    outers = json.loads(environment.get(audit.OUTER_VARIABLE, "[]"))
    outers.append([str(tmp_path / "missing"), "missing-token"])
    environment[audit.OUTER_VARIABLE] = json.dumps(outers)

    completed = subprocess.run(
        [sys.executable, "-c", "print('ran')"],
        env=environment,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    assert completed.returncode == audit.INSTALL_FAILED_EXIT
    assert "ran" not in completed.stdout
    assert "the audit hook was not installed" in completed.stderr
    assert "FileNotFoundError" in completed.stderr
    (record_file,) = sorted(records.glob("*.jsonl"))
    rows = _read_records(record_file)
    assert [row["k"] for row in rows] == ["start", "error"]
    assert rows[0]["p"] == "pass-1"
    assert rows[1]["x"].startswith("install: FileNotFoundError")
    evidence = select_tests.read_audit_records(records, passes=["pass-1"], tracked=[], windows=ON_WINDOWS)
    assert evidence.data_readers is None
    assert evidence.data_doubt == ()
    assert evidence.cover_children is False
    assert evidence.census["problem_count"] == 1


_PLANTED_MOVE = '''\
import subprocess


def test_move():
    subprocess.run(
        ["git", "-c", "user.name=planted", "-c", "user.email=planted@example.invalid",
         "commit", "--allow-empty", "-q", "-m", "moved"],
        check=True,
    )
'''
_PLANTED_EDIT = '''\
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_edit():
    with open(ROOT / "docs" / "a.md", "w") as handle:
        handle.write("edited\\n")
'''


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
@pytest.mark.parametrize("case", ["charge-after-analysis", "head-moved", "tracked-edited"])
def test_a_capture_is_judged_again_after_its_analysis(
    planted_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    analysed = {"done": False}
    charge: Callable[[], float] = lambda: CALM
    if case == "charge-after-analysis":
        original = select_tests.read_audit_records

        def wrapper(*arguments: Any, **keywords: Any) -> Any:
            result = original(*arguments, **keywords)
            analysed["done"] = True
            return result

        monkeypatch.setattr(select_tests, "read_audit_records", wrapper)
        charge = lambda: 95.0 if analysed["done"] else CALM
    else:
        name, text = (
            ("tests/test_move.py", _PLANTED_MOVE) if case == "head-moved" else ("tests/test_edit.py", _PLANTED_EDIT)
        )
        _write(planted_repo / name, text)
        _git(planted_repo, "add", name)
        _commit(planted_repo, f"a test that changes the checkout: {case}")
    output, census = tmp_path / "map.json", tmp_path / "census.json"

    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=output,
        census=census,
        workers=1,
        limits=select_tests.CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0),
        charge=charge,
    )

    assert destination is None
    assert len(errors) == 1, errors
    (message,) = errors
    if case == "charge-after-analysis":
        assert message.startswith(select_tests.CAPTURE_STOPPED_PREFIX)
        assert "after the analysis" in message and "commit charge" in message
    elif case == "head-moved":
        assert "moved during the capture" in message
    else:
        assert "changed during the capture" in message and "docs/a.md" in message
    assert not output.exists()
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert "audit" in figures


def _scratch_tree(root: Path) -> Path:
    """15 bytes in 7 directory entries (5 files, 2 directories): ``a`` (1), ``b`` (2), ``sub/c`` (3),
    ``sub/d`` (4) and ``sub/deeper/e`` (5)."""
    for name, size in (("a", 1), ("b", 2), ("sub/c", 3), ("sub/d", 4), ("sub/deeper/e", 5)):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)
    return root


def _swap_on_second_read(
    monkeypatch: pytest.MonkeyPatch, target: Path, replacement: Path
) -> Callable[[], int]:
    """Make ``replacement`` replace ``target`` just before ``target`` is opened for reading a second time;
    the returned callable gives the number of times ``target`` has been opened for reading."""
    original = Path.open
    key = os.path.normcase(os.path.abspath(target))
    counts: dict[str, int] = {}

    def swapping(self: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if "r" in mode:
            name = os.path.normcase(os.path.abspath(self))
            counts[name] = counts.get(name, 0) + 1
            if name == key and counts[name] == 2:
                os.replace(replacement, target)
        return original(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", swapping)
    return lambda: counts.get(key, 0)


@pytest.mark.process_timing(reason="a planted capture's pytest processes must finish inside its 450 s limit")
@pytest.mark.timeout(600)
def test_the_rules_after_the_analysis_are_read_before_the_scratch_is_deleted(
    planted_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[Path] = []
    original = select_tests.read_audit_records

    def wrapper(*arguments: Any, **keywords: Any) -> Any:
        seen.append(Path(arguments[0]))
        return original(*arguments, **keywords)

    monkeypatch.setattr(select_tests, "read_audit_records", wrapper)
    # It crosses only once the scratch directory is gone: a rule read after the deletion would stop the capture.
    charge: Callable[[], float] = lambda: 95.0 if seen and not seen[0].exists() else CALM
    output, census = tmp_path / "map.json", tmp_path / "census.json"

    destination, errors = select_tests.capture_map(
        repo_root=planted_repo,
        targets=["tests"],
        output=output,
        census=census,
        workers=1,
        limits=select_tests.CaptureLimits(timeout_seconds=450.0, poll_seconds=2.0),
        charge=charge,
    )

    assert (destination, errors) == (output, [])
    assert output.is_file()
    figures = json.loads(census.read_text(encoding="utf-8"))
    assert figures["charge_peak"] == CALM


@pytest.mark.process_timing(reason="a child process must start and exit inside its 120 s timeout")
@pytest.mark.parametrize("refused", [pytest.param(True, id="refused"), pytest.param(False, id="accepted")])
def test_a_refused_hook_registration_ends_its_process(tmp_path: Path, refused: bool) -> None:
    audit = _capture_audit_under_test
    hook_dir = tmp_path / "hook"
    select_tests.write_capture_hook(hook_dir)
    root = tmp_path / "repo"
    root.mkdir()
    records = tmp_path / "rec"
    records.mkdir()
    environment = select_tests.capture_environment(
        os.environ, hook_dir=hook_dir, records=records, repo_root=root, pass_name="pass-1"
    )
    first_hook = (
        "def first(event, args):\n    if event == 'sys.addaudithook':\n        raise RuntimeError('refused by policy')\n"
        if refused
        else "def first(event, args):\n    return None\n"
    )
    module = select_tests.CAPTURE_AUDIT_MODULE
    code = f"import sys\n{first_hook}sys.addaudithook(first)\nimport {module}\n{module}.install()\nprint('ran')\n"

    completed = subprocess.run(
        [sys.executable, "-S", "-c", code],
        env=environment,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )

    (record_file,) = sorted(records.glob("*.jsonl"))
    rows = _read_records(record_file)
    if refused:
        assert completed.returncode == audit.INSTALL_FAILED_EXIT
        assert "ran" not in completed.stdout
        assert "the audit hook was not installed" in completed.stderr
        assert [row["k"] for row in rows] == ["start", "error"]
        assert rows[0]["p"] == "pass-1"
        # The acknowledgement fired, not the refusal itself: CPython suppressed that (D19).
        assert rows[1]["x"].startswith("install: RuntimeError")
        assert "did not add the hook" in rows[1]["x"]
        evidence = select_tests.read_audit_records(records, passes=["pass-1"], tracked=[], windows=ON_WINDOWS)
        assert evidence.data_readers is None
        assert evidence.census["problem_count"] == 1
    else:
        assert completed.returncode == 0, completed.stderr
        assert "ran" in completed.stdout
        assert [row["k"] for row in rows] == ["start"]


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("complete", id="complete"),
        pytest.param("stopped", id="stopped"),
        pytest.param("no-check", id="no-check"),
        pytest.param("missing", id="missing"),
        pytest.param("directories", id="directories"),
    ],
)
def test_the_scratch_walk_counts_every_file_and_stops_on_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2)
    scratch = _scratch_tree(tmp_path / "scratch")
    calls: list[int] = []

    def check() -> str:
        calls.append(1)
        return "stop" if case == "stopped" else ""

    # P-25a counts root's one directory name (1), its two files (2: a check, 3),
    # sub's one directory name (4: a check), sub's two files (5, 6: a check) and
    # deeper's file (7): three checks, the first before any file is measured.
    if case == "complete":
        assert select_tests.directory_bytes(scratch, check) == (15, "")
        assert len(calls) == 3
    elif case == "stopped":
        size, reason = select_tests.directory_bytes(scratch, check)
        assert reason == "stop"
        assert size < 15
        assert len(calls) == 1
    elif case == "no-check":
        assert select_tests.directory_bytes(scratch) == (15, "")
    elif case == "directories":
        # Three directory names and no file: only the check after a directory's
        # subdirectories are counted reaches entry 2.
        bare = tmp_path / "directories"
        for name in ("d1", "d2", "d3"):
            (bare / name).mkdir(parents=True)
        assert select_tests.directory_bytes(bare, check) == (0, "")
        assert len(calls) == 1
    else:
        assert select_tests.directory_bytes(tmp_path / "absent", check) == (0, "")
        assert calls == []


@pytest.mark.parametrize(
    ("crosses", "reason", "charge_calls"),
    [
        pytest.param(True, "commit charge", 2, id="during-walk"),
        pytest.param(False, "", 4, id="calm"),
    ],
)
def test_a_limit_crossed_during_the_scratch_walk_is_judged_in_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, crosses: bool, reason: str, charge_calls: int
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2)
    calls: list[int] = []

    def stub() -> float:
        calls.append(1)
        return 95.0 if crosses and len(calls) > 1 else CALM

    watch = select_tests._Watch(
        # A6: the deadline is never reached, so no clock gap can change the verdict.
        deadline=float("inf"),
        limits=select_tests.CaptureLimits(max_scratch_bytes=1_000_000, max_commit_percent=92.0),
        scratch=_scratch_tree(tmp_path / "scratch"),
        charge=stub,
    )

    stopped = watch.stop_reason()

    assert len(calls) == charge_calls
    if crosses:
        assert reason in stopped
        assert watch.charge_peak == 95.0
        assert watch.scratch_peak < 15
    else:
        assert stopped == ""
        assert watch.scratch_peak == 15


@pytest.mark.parametrize("swapped", ["map-swapped", "receipt-swapped"])
def test_the_vouched_map_is_judged_and_parsed_from_one_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, swapped: str
) -> None:
    published = _Published(tmp_path)
    if swapped == "map-swapped":
        replacement = _write_map(
            tmp_path / "swap.json",
            commit=COMMIT,
            tree=TREE,
            contexts={"tests.test_a.test_x": ["src/probos/alpha.py"]},
        )
        target = published.map_path
    else:
        replacement = _write_receipt(
            tmp_path / "swap.json", commit=COMMIT, tree=TREE, pytest_exit_code=1
        )
        target = published.receipt
    count = _swap_on_second_read(monkeypatch, target, replacement)

    test_map, errors, _path = select_tests.load_vouched_map(published.store, now=FIXED)

    # Before P-22 the map was hashed and then parsed from a second read (the swapped map loaded under the
    # first map's vouch) and the receipt was hashed and then judged from a second read (the store was refused).
    assert errors == []
    assert test_map is not None and test_map.contexts == {}
    assert count() == 1


@pytest.mark.parametrize("bytes_case", ["other-bytes", "same-bytes"])
def test_a_stored_map_name_is_written_once(tmp_path: Path, bytes_case: str) -> None:
    published = _Published(tmp_path)
    before = _snapshot(published.store)
    publish = _testmap_store_under_test.publish
    if bytes_case == "other-bytes":
        other = _write_map(
            tmp_path / "other.json",
            commit=COMMIT,
            tree=TREE,
            contexts={"tests.test_a.test_x": ["src/probos/alpha.py"]},
        )
        with pytest.raises(ValueError, match="already holds another map"):
            publish(
                published.store,
                map_source=other,
                commit=COMMIT,
                tree=TREE,
                receipt=published.receipt,
                now=FIXED,
            )
    else:
        result = publish(
            published.store,
            map_source=tmp_path / "source-map.json",
            commit=COMMIT,
            tree=TREE,
            receipt=published.receipt,
            now=FIXED,
        )
        assert result == (published.map_path, published.vouched_at)
    assert _snapshot(published.store) == before


@pytest.mark.parametrize("swapped", ["map-source-swapped", "receipt-swapped"])
def test_publish_validates_stores_and_hashes_the_bytes_of_one_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, swapped: str
) -> None:
    receipt = _write_receipt(tmp_path / "receipt.json", commit=COMMIT, tree=TREE)
    source = _write_map(tmp_path / "source-map.json", commit=COMMIT, tree=TREE)
    if swapped == "map-source-swapped":
        target = source
        replacement = _write_map(tmp_path / "swap.json", commit=OTHER_COMMIT, tree=OTHER_TREE)
    else:
        target = receipt
        replacement = _write_receipt(
            tmp_path / "swap.json", commit=COMMIT, tree=TREE, pytest_exit_code=1
        )
    expected = target.read_bytes()
    count = _swap_on_second_read(monkeypatch, target, replacement)

    stored, _moment = _testmap_store_under_test.publish(
        tmp_path / "store", map_source=source, commit=COMMIT, tree=TREE, receipt=receipt, now=FIXED
    )

    vouch = json.loads((tmp_path / "store" / "current.json").read_text(encoding="utf-8"))
    if swapped == "map-source-swapped":
        assert stored.read_bytes() == expected
        assert vouch["map_sha256"] == hashlib.sha256(expected).hexdigest()
    else:
        assert vouch["receipt_sha256"] == hashlib.sha256(expected).hexdigest()
    assert count() == 1


def test_a_map_that_is_not_utf8_is_map_missing(tmp_path: Path) -> None:
    path = tmp_path / "map.json"
    path.write_bytes(b'{"contexts": {"\xff": []}}')

    for loaded, errors in (select_tests.load_map(path), select_tests.parse_map(path.read_bytes(), path)):
        # Before P-22a, ``load_map`` raised ``UnicodeDecodeError``.
        assert loaded is None
        assert len(errors) == 1 and "unreadable test map" in errors[0]


def test_a_file_removed_during_the_scratch_walk_is_not_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 1)
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    gone = scratch / "a-gone"
    gone.write_bytes(b"x" * 123)
    (scratch / "b-kept").write_bytes(b"xx")
    calls: list[int] = []

    def check() -> str:
        # The first call comes after the listing named both files and before either is measured.
        calls.append(1)
        gone.unlink(missing_ok=True)
        return ""

    # Before P-25a, on Windows, the listing's cached size counted the removed file (125).
    assert select_tests.directory_bytes(scratch, check) == (2, "")
    assert len(calls) == 2
    assert not gone.exists()


class _ListingThatFails:
    """An ``os.scandir`` listing whose ``fail_at``-th ``next`` raises ``PermissionError``."""

    def __init__(self, listing: Any, fail_at: int) -> None:
        self._listing = listing
        self._fail_at = fail_at
        self._count = 0

    def __enter__(self) -> _ListingThatFails:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._listing.close()

    def __iter__(self) -> _ListingThatFails:
        return self

    def __next__(self) -> Any:
        self._count += 1
        if self._count == self._fail_at:
            raise PermissionError("listing became unreadable")
        return next(self._listing)

    def close(self) -> None:
        self._listing.close()


def _scandir_failing_in_sub(original: Callable[..., Any]) -> Callable[..., Any]:
    """``os.scandir`` through ``original``, whose listing of a directory named ``sub`` fails at its
    second ``next``. A file descriptor (an ``int``: ``shutil.rmtree`` lists through one on Linux,
    also in a teardown that runs while this fake is installed) names no directory and goes to
    ``original`` untouched (BF-1044)."""

    def scandir(path: Any = ".") -> Any:
        if isinstance(path, int):
            return original(path)
        listing = original(path)
        if os.path.basename(os.fspath(path)) == "sub":
            return _ListingThatFails(listing, fail_at=2)
        return listing

    return scandir


def test_a_directory_whose_listing_fails_is_skipped_as_os_walk_skips_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scratch = _scratch_tree(tmp_path / "scratch")
    monkeypatch.setattr(os, "scandir", _scandir_failing_in_sub(os.scandir))

    # The premise: os.walk (which calls the module's scandir) drops the whole of sub, c, d and deeper/e.
    assert [os.path.basename(root) for root, _directories, _files in os.walk(scratch)] == ["scratch"]
    # Before P-25a the error escaped from directory_bytes; now a and b remain.
    assert select_tests.directory_bytes(scratch) == (3, "")


@WINDOWS_ONLY
def test_a_junction_in_the_scratch_is_not_followed(tmp_path: Path) -> None:
    import _winapi

    scratch = _scratch_tree(tmp_path / "scratch")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "big").write_bytes(b"x" * 100)
    link = scratch / "link"
    _winapi.CreateJunction(str(outside), str(link))
    try:
        # The premise: a junction, not a link, which os.walk(followlinks=False) descends on 3.12.
        assert os.path.isjunction(link) and not os.path.islink(link)
        assert str(link) in [root for root, _directories, _files in os.walk(scratch)]
        assert select_tests.directory_bytes(scratch) == (15, "")
    finally:
        os.rmdir(link)
    assert (outside / "big").exists()


def _scandir_recording_below(original: Callable[..., Any], inside: str, listings: list[str]) -> Callable[..., Any]:
    """``os.scandir`` through ``original`` that appends to ``listings`` each path whose normcased
    form starts with ``inside``. A file descriptor (an ``int``: ``shutil.rmtree`` lists through
    one on Linux, also in a teardown that runs while this fake is installed) is not recorded
    and goes to ``original`` untouched (BF-1044)."""

    def scandir(path: Any = ".") -> Any:
        if not isinstance(path, int) and os.path.normcase(os.fspath(path)).startswith(inside):
            listings.append(os.fspath(path))
        return original(path)

    return scandir


def test_the_failing_listing_fake_hands_a_file_descriptor_to_the_original() -> None:
    """BF-1044 (#2081), every host: the original is a recorder, so no descriptor is opened."""
    received: list[Any] = []
    listing = object()

    def original(path: Any = ".") -> Any:
        received.append(path)
        return listing

    scandir = _scandir_failing_in_sub(original)
    assert scandir(7) is listing
    sub, other = os.path.join("scratch", "sub"), os.path.join("scratch", "a")
    assert isinstance(scandir(sub), _ListingThatFails)
    assert scandir(other) is listing
    assert received == [7, sub, other]


def test_the_recording_fake_hands_a_file_descriptor_to_the_original_unrecorded(tmp_path: Path) -> None:
    """BF-1044 (#2081), every host: the original is a recorder, so no descriptor is opened."""
    received: list[Any] = []
    listing = object()

    def original(path: Any = ".") -> Any:
        received.append(path)
        return listing

    listings: list[str] = []
    below, elsewhere = str(tmp_path / "wide" / "d0000"), str(tmp_path / "elsewhere")
    scandir = _scandir_recording_below(original, os.path.normcase(str(tmp_path / "wide")), listings)
    assert scandir(7) is listing
    assert listings == []
    assert scandir(below) is listing
    assert scandir(elsewhere) is listing
    assert listings == [below]
    assert received == [7, below, elsewhere]


@pytest.mark.parametrize("stops", [pytest.param(True, id="stopped"), pytest.param(False, id="continued")])
def test_a_wide_directory_is_judged_before_os_walk_resumes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stops: bool
) -> None:
    # A7 (round-4 finding 2): 2,501 empty subdirectories and no file. At an
    # interval of 2,501 the count reaches the check only once every
    # subdirectory name is counted.
    monkeypatch.setattr(select_tests, "SCRATCH_WALK_CHECK_ENTRIES", 2_501)
    wide = tmp_path / "wide"
    for number in range(2_501):
        (wide / f"d{number:04d}").mkdir(parents=True)
    inside = os.path.normcase(str(wide))
    listings: list[str] = []
    link_tests: list[str] = []
    original_islink = os.path.islink
    scandir = _scandir_recording_below(os.scandir, inside, listings)

    def islink(path: Any) -> bool:
        if os.path.normcase(os.fspath(path)).startswith(inside):
            link_tests.append(os.fspath(path))
        return original_islink(path)

    # os.walk calls the module's scandir and binds os.path.islink when it starts (Lib/os.py:349, :366).
    monkeypatch.setattr(os, "scandir", scandir)
    monkeypatch.setattr(os.path, "islink", islink)
    seen: list[tuple[int, int]] = []

    def check() -> str:
        seen.append((len(listings), len(link_tests)))
        return "stop" if stops else ""

    result = select_tests.directory_bytes(wide, check)

    # One call, after the one listing and before os.walk resumes: no link test, no second listing.
    assert seen == [(1, 0)]
    if stops:
        assert result == (0, "stop")
        assert (len(listings), len(link_tests)) == (1, 0)
    else:
        # The premise the stated bound rests on: once resumed, os.walk tests each
        # subdirectory for a link and lists each, with no call between (Lib/os.py:425-432).
        assert result == (0, "")
        assert (len(listings), len(link_tests)) == (2_502, 2_501)
