#!/usr/bin/env python3
"""Run the ProbOS Python gate only after cheap deterministic preflight checks."""

from __future__ import annotations

import argparse
import ast
import fnmatch
import hashlib
import importlib.metadata
import importlib.util
import json
import locale
import os
import re
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, BinaryIO, Iterator, Sequence, TextIO


_BLOCKING_UNTRACKED_PREFIXES = (
    ".github/",
    "config/",
    "desktop/src/",
    "scripts/",
    "src/",
    "tests/",
    "ui/src/",
)
_BLOCKING_UNTRACKED_FILES = frozenset(
    {
        "conftest.py",
        "pyproject.toml",
        "pytest.ini",
        "setup.cfg",
        "sitecustomize.py",
        "tox.ini",
        "usercustomize.py",
    }
)
_BLOCKING_UNTRACKED_PYTHON_SUFFIXES = frozenset(
    {".py", ".pyc", ".pyd", ".pyw", ".so"}
)
_IGNORED_EXECUTABLE_ROOTS = ("scripts/", "src/", "tests/")
_ROOT_PYTEST_CONTROL_NAMES = frozenset(
    {
        ".pytest.ini",
        "conftest.py",
        "pyproject.toml",
        "pytest.ini",
        "setup.cfg",
        "sitecustomize.py",
        "tox.ini",
        "usercustomize.py",
    }
)
_MUTATION_BACKUP_SUFFIXES = (".mutbak", ".mut_bak", ".mut.bak")
_PYTEST_CONTROL_ENV = frozenset(
    {
        "PROBOS_GATE_CENSUS_PATH",
        "PROBOS_GATE_COLLECTION_DIR",
        "PROBOS_GATE_TARGETS_PATH",
        "PROBOS_GATE_WORKER_EXIT_LOG",
        "PYTEST_ADDOPTS",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD",
        "PYTEST_PLUGINS",
        "PYTHONPYCACHEPREFIX",
        "PYTHONOPTIMIZE",
    }
)
_PYTEST_EXECUTABLE_NAMES = frozenset(
    {"py.test", "py.test.exe", "pytest", "pytest.exe"}
)
_PYTHON_EXECUTABLE_RE = re.compile(
    r"^(?:py|python(?:\d+(?:\.\d+)*)?)(?:\.exe)?$", re.IGNORECASE
)
_SUMMARY_RE = re.compile(
    r"^(?:=+\s*)?(?P<summary>.*\b(?:passed|failed|error|errors)\b.*\bin\s+"
    r"(?:\d+(?:\.\d+)?s|(?:\d+:)?\d{1,2}:\d{2}(?:\.\d+)?))(?:\s*=+)?$",
    re.IGNORECASE | re.MULTILINE,
)
_PYTEST_CONFIG_OVERRIDES = (
    "addopts=",
    "python_files=test_*.py *_test.py",
    "python_classes=Test*",
    "python_functions=test_*",
    "norecursedirs=",
    "junit_family=legacy",
)
_RELEASE_TEST_FILE_EXCLUSIONS = frozenset(
    {
        "tests/ablation/test_ad1320_budget_awareness_ablation.py",
        "tests/ablation/test_ad1322_economic_judgment_ablation.py",
        "tests/ablation/test_ad1324_tier_choice_ablation.py",
        "tests/ablation/test_sigma_ablation.py",
        "tests/ablation/test_sigma_harness_structural.py",
    }
)
_DURATION_BUDGET_ERROR_LIMIT = 500
# BF-1006 slice 2 (#1870): the measured default on the Captain's host (Ryzen 9 7950X3D, 16 cores,
# 63.6 GB RAM, 2026-11-28). 12 workers took as long as 16 and kept the commit charge at 83.8-86.2%
# of the limit against 93.6-95.6% observed at 16. The Gate workers standing order in
# .github/agents/orchestrator.agent.md governs any other count.
DEFAULT_WORKERS = 12
# AD-1391 S3a (#1968): a test marked process_timing (BF-1030) has a verdict the host's scheduler decides. Called
# with --serial-process-timing (off by default; the AD-1391 nightly passes it), the full gate deselects those
# tests from its parallel run and runs them afterwards on one worker, with the host otherwise idle. Without the flag
# they run in the parallel run, as before. scripts/_gate_pytest_plugin.py names the same marker, and pyproject.toml
# registers it.
_SERIAL_MARKER = "process_timing"
_SERIAL_PHASE = "pytest-serial"
_PYTEST_PHASES = ("pytest-full", _SERIAL_PHASE)
# The collection artefact's count key for the serial pass's one worker, beside the parallel run's gw0..gwN-1.
_SERIAL_WORKER_KEY = "serial:gw0"
# Written to the gate log between the two runs, so the summary names each run's own pytest summary line.
_SERIAL_LOG_MARKER = "\n=== AD-1391 serial process_timing pass ===\n"
_SERIAL_NOT_REQUESTED = "not requested"
_SERIAL_NOTHING_MARKED = "no process_timing node was collected"
_SERIAL_PARALLEL_FAILED = "the parallel run did not pass"
# Set by main before the serial pass runs; kept in the manifest when the pass raises (an interruption or a fault).
_SERIAL_INCOMPLETE = "the serial pass did not complete"
# AD-1391 S3b (#1968): --select. The run reads the vouched test map, takes a --collect-only census of the tested tree
# and runs only the test files scripts/select_tests.py relates to the change, or falls back to the full suite. A
# selected run writes <name>.selected.receipt.json (receipt_kind "selected", no schema_version) and its manifest carries
# "selection"; a fall-back writes today's schema-1 receipt and its manifest carries "selection_fallback", never
# "selection". Without --select neither key is written and none of this runs.
_SELECTION_KEY = "selection"
_FALLBACK_KEY = "selection_fallback"
_RECEIPT_SUFFIX = ".receipt.json"
_SELECTED_RECEIPT_SUFFIX = ".selected.receipt.json"
_SELECTED_RECEIPT_KIND = "selected"
# AD-1391 S3b-R3 (#1968): the key of a --select run's selection or selection_fallback record that holds its run's
# per-worker collection seconds and the pytest and xdist versions they were measured under (_run_collection). The
# receipt's "collection" names the collection artefact and the record's "collect_seconds" the census, hence the name.
_RUN_COLLECTION_KEY = "run_collection"
# (the block's key, the distribution importlib.metadata finds it under)
_RUN_COLLECTION_DISTRIBUTIONS: tuple[tuple[str, str], ...] = (("pytest", "pytest"), ("xdist", "pytest-xdist"))
_DEFAULT_BASE_REF = "origin/main"
_COLLECT_PHASE = "pytest-collect"
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"
# AD-1391 S3b-R2 (#1968): names a selected run's targets file to scripts/_gate_pytest_plugin.py, which then collects
# only the files it lists. Only a selected run's pytest-full phase sets it (_run_targets_path); _PYTEST_CONTROL_ENV
# strips an inherited value from every child.
_TARGETS_ENV = "PROBOS_GATE_TARGETS_PATH"
# A selection naming more than this percentage of the collected test files runs the full suite (design decision 1).
_SELECTED_FILE_SHARE_PERCENT = 60
# The wrapper's own fall-back reasons, beside the selector's rule ids (select_tests.FAIL_BROAD_RULES); never shared.
_GATE_FALLBACK_REASONS: tuple[str, ...] = (
    "collection-failed",
    "selector-error",
    "selection-empty",
    "selection-too-wide",
)


@dataclass(frozen=True)
class TreeSnapshot:
    """Identity of the source tree a gate actually read."""

    head: str
    status_sha256: str
    staged_diff_sha256: str


@dataclass(frozen=True)
class PhaseSpec:
    """One named command in the preflight or full-gate pipeline."""

    name: str
    command: list[str]


@dataclass(frozen=True)
class PhaseResult:
    """Result of one command, retained even when a later phase fails."""

    name: str
    command: list[str]
    elapsed_seconds: float
    exit_code: int


@dataclass(frozen=True)
class JUnitTotals:
    """Validated execution totals from pytest's JUnit report."""

    tests: int
    failures: int
    errors: int
    skipped: int
    time_seconds: float
    extra_reports: int = 0


@dataclass(frozen=True)
class CollectionTotals:
    """Validated collection and execution identity totals."""

    nodes: int
    workers: int
    sha256: str
    # BF-1006 (#1870): workers the worker-exit log shows going down with an error; a validated run has 0.
    workers_lost: int


@dataclass(frozen=True)
class SerialEvidence:
    """AD-1391 S3a (#1968): what the serial process_timing pass left for the partition proof."""

    collection_dir: Path
    worker_exit_log: Path
    junit_totals: JUnitTotals


@dataclass(frozen=True)
class SelectionPlan:
    """AD-1391 S3b (#1968): what a ``--select`` run runs, and the block its manifest keeps.

    A selected plan runs only ``targets`` (test files) and writes a selected receipt. Any other plan is a fall-back:
    the full suite (``targets`` is ``("tests/",)``) and today's schema-1 receipt. ``record`` is the manifest's
    ``selection`` block when selected and its ``selection_fallback`` block otherwise; a fall-back never carries
    ``selection``, so the flake record and #1967's watch count it as the full run it is.
    """

    selected: bool
    targets: tuple[str, ...]
    reasons: tuple[str, ...]
    record: dict[str, object]

    def manifest_keys(self) -> dict[str, object]:
        return {(_SELECTION_KEY if self.selected else _FALLBACK_KEY): self.record}


@dataclass(frozen=True)
class GateResult:
    """Machine-readable record for one preflight or full gate attempt."""

    label: str
    started_at: str
    finished_at: str
    elapsed_seconds: float
    wrapper_exit_code: int
    preflight_exit_code: int | None
    pytest_exit_code: int | None
    preflight_only: bool
    interrupted: bool
    error: str
    tree_changed: bool
    snapshot_before: TreeSnapshot | None
    snapshot_after: TreeSnapshot | None
    command: list[str] | None
    phases: list[PhaseResult]
    sanitized_pytest_environment: list[str]
    summary: str
    log_path: str
    junit_path: str | None
    junit_totals: JUnitTotals | None
    collection_path: str | None
    collection_totals: CollectionTotals | None
    # Report-only: the budget, or why there is none (see _compute_duration_budget).
    duration_budget: dict[str, object] | None = None
    duration_budget_skipped: str | None = None
    # BF-1006 (#1870): the volume of the TEMP directory pytest inherits, and the worker-exit log, for every run.
    # A failed run has no receipt, and its triage starts from these.
    temp_volume: str | None = None
    worker_exit_log_path: str | None = None
    # BF-1030 (#1967): the flake record's inputs. ``tested_tree`` is the tree object the run tested
    # (``git write-tree`` in the materialized root). ``failed_nodeids`` lists the node ids the pytest
    # controller saw fail, sorted: null when pytest did not run or left no record, [] when none failed.
    # ``flake_listed`` lists those of them that docs/development/gate-flake-record.json holds (null when
    # either side is unavailable). The success receipt records none of the three.
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    flake_listed: list[str] | None = None
    # AD-1391 S3a (#1968): the serial process_timing pass (_serial_block): whether it ran and why not, its nodes,
    # files, seconds, exit code, JUnit report and failed node ids. None when pytest never ran.
    serial_pass: dict[str, object] | None = None


class GateLock:
    """Hold an OS lock that the kernel releases if this process dies."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._handle: BinaryIO | None = None

    @staticmethod
    def _lock(handle: BinaryIO) -> None:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return

        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    @staticmethod
    def _unlock(handle: BinaryIO) -> None:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            return

        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

    def __enter__(self) -> "GateLock":
        self._path.parent.mkdir(parents=True, exist_ok=True)
        try:
            handle = self._path.open("x+b")
            handle.write(b"\0")
            handle.flush()
        except FileExistsError:
            handle = self._path.open("r+b")
            if self._path.stat().st_size == 0:
                handle.write(b"\0")
                handle.flush()
        try:
            self._lock(handle)
        except OSError as exc:
            handle.seek(1)
            owner = handle.read().decode("utf-8", errors="replace").strip("\0\r\n ")
            handle.close()
            raise RuntimeError(
                f"Another run_test_gate.py invocation owns {self._path} ({owner})"
            ) from exc
        metadata = f"pid={os.getpid()} started={_utc_now()}\n".encode("utf-8")
        handle.seek(1)
        handle.write(metadata)
        handle.truncate()
        handle.flush()
        os.fsync(handle.fileno())
        self._handle = handle
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self._handle is not None:
            self._unlock(self._handle)
            self._handle.close()
            self._handle = None


class _WindowsJob:
    """Kill-on-close Windows Job assigned before the supervised command starts."""

    _KILL_ON_CLOSE = 0x00002000
    _EXTENDED_LIMIT_INFORMATION = 9

    def __init__(self, process: subprocess.Popen[str]) -> None:
        import ctypes
        from ctypes import wintypes

        class _BasicLimitInformation(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", ctypes.c_longlong),
                ("PerJobUserTimeLimit", ctypes.c_longlong),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class _IoCounters(ctypes.Structure):
            _fields_ = [
                ("ReadOperationCount", ctypes.c_ulonglong),
                ("WriteOperationCount", ctypes.c_ulonglong),
                ("OtherOperationCount", ctypes.c_ulonglong),
                ("ReadTransferCount", ctypes.c_ulonglong),
                ("WriteTransferCount", ctypes.c_ulonglong),
                ("OtherTransferCount", ctypes.c_ulonglong),
            ]

        class _ExtendedLimitInformation(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", _BasicLimitInformation),
                ("IoInfo", _IoCounters),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
        self._kernel32 = kernel32
        self._handle = handle
        try:
            info = _ExtendedLimitInformation()
            info.BasicLimitInformation.LimitFlags = self._KILL_ON_CLOSE
            if not kernel32.SetInformationJobObject(
                handle,
                self._EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(info),
                ctypes.sizeof(info),
            ):
                raise OSError(
                    ctypes.get_last_error(), "SetInformationJobObject failed"
                )
            process_handle = wintypes.HANDLE(int(process._handle))
            if not kernel32.AssignProcessToJobObject(handle, process_handle):
                raise OSError(
                    ctypes.get_last_error(), "AssignProcessToJobObject failed"
                )
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        if self._handle:
            self._kernel32.CloseHandle(self._handle)
            self._handle = None


class _ProcessTreeGuard:
    """Contain a blocked supervisor before releasing its child command."""

    def __init__(self, process: subprocess.Popen[str]) -> None:
        self._process = process
        self._windows_job = _WindowsJob(process) if os.name == "nt" else None
        self._closed = False

    def release(self) -> None:
        if self._process.stdin is None:
            raise RuntimeError("Gate process supervisor has no release pipe")
        self._process.stdin.write("G")
        self._process.stdin.flush()
        self._process.stdin.close()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._process.stdin is not None:
            try:
                self._process.stdin.close()
            except (BrokenPipeError, OSError, ValueError):
                pass
        if self._windows_job is not None:
            self._windows_job.close()
            return
        _terminate_posix_process_group(self._process.pid)


def _terminate_posix_process_group(process_group_id: int) -> None:
    try:
        os.killpg(process_group_id, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        try:
            os.killpg(process_group_id, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    try:
        os.killpg(process_group_id, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slugify_label(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug[:48] or "gate"


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _status_lines_sha256(repo_root: Path) -> str:
    status = _git_bytes(
        repo_root,
        "status",
        "--porcelain=v1",
        "--untracked-files=all",
    ).decode("utf-8", errors="strict")
    canonical = "\n".join(status.splitlines()).encode("utf-8")
    return _sha256(canonical)


def _git_bytes(repo_root: Path, *arguments: str) -> bytes:
    completed = subprocess.run(
        ["git", *arguments],
        cwd=repo_root,
        check=True,
        capture_output=True,
    )
    return completed.stdout


def _git_common_dir(repo_root: Path) -> Path:
    raw = _git_bytes(repo_root, "rev-parse", "--git-common-dir").decode().strip()
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root / path
    return path.resolve()


def _gate_lock_path(repo_root: Path) -> Path:
    return _git_common_dir(repo_root) / "probos-test-gate.lock"


def _artifact_paths(
    repo_root: Path, *, label: str, head: str
) -> tuple[Path, Path, Path]:
    artifact_dir = repo_root / "logs" / "gates"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    nonce = uuid.uuid4().hex[:8]
    stem = f"{timestamp}-{label}-{head}-p{os.getpid()}-{nonce}"
    return (
        artifact_dir / f"{stem}.log",
        artifact_dir / f"{stem}.xml",
        artifact_dir / f"{stem}.json",
    )


def _snapshot_tree(repo_root: Path) -> TreeSnapshot:
    head = _git_bytes(repo_root, "rev-parse", "HEAD").decode().strip()
    status = _git_bytes(
        repo_root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
    )
    staged = _git_bytes(repo_root, "diff", "--cached", "--binary", "--no-ext-diff")
    return TreeSnapshot(
        head=head,
        status_sha256=_sha256(status),
        staged_diff_sha256=_sha256(staged),
    )


def _committed_tree_error(repo_root: Path) -> str | None:
    head_tree = _git_bytes(repo_root, "rev-parse", "HEAD^{tree}").decode().strip()
    index_tree = _git_bytes(repo_root, "write-tree").decode().strip()
    if head_tree == index_tree:
        return None
    return (
        "Full gate requires a committed tree: the Git index differs from HEAD. "
        "Commit the reviewed changes before running release validation."
    )


def _remove_materialized_gate_tree(repo_root: Path, gate_root: Path) -> str | None:
    failures: list[str] = []
    for _ in range(2):
        cleanup = subprocess.run(
            [
                "git",
                "worktree",
                "remove",
                "--force",
                "--force",
                str(gate_root),
            ],
            cwd=repo_root,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if cleanup.returncode == 0:
            break
        detail = cleanup.stderr.strip() or cleanup.stdout.strip()
        failures.append(f"git worktree remove exited {cleanup.returncode}: {detail}")
    if gate_root.exists():
        try:
            shutil.rmtree(gate_root)
        except OSError as exc:
            failures.append(f"directory removal failed: {exc}")
    prune = subprocess.run(
        ["git", "worktree", "prune", "--expire", "now"],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if prune.returncode != 0:
        detail = prune.stderr.strip() or prune.stdout.strip()
        failures.append(f"git worktree prune exited {prune.returncode}: {detail}")
    listing = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if listing.returncode != 0:
        detail = listing.stderr.strip() or listing.stdout.strip()
        failures.append(f"git worktree list exited {listing.returncode}: {detail}")
        registered = True
    else:
        registered = any(
            Path(line.removeprefix("worktree ")).resolve() == gate_root.resolve()
            for line in listing.stdout.splitlines()
            if line.startswith("worktree ")
        )
    if gate_root.exists():
        failures.append(f"materialized directory still exists: {gate_root}")
    if registered:
        failures.append(f"materialized worktree is still registered: {gate_root}")
    if gate_root.exists() or registered:
        return " | ".join(failures)
    return None


def _start_worktree_janitor(
    repo_root: Path, gate_root: Path
) -> tuple[subprocess.Popen[bytes], Path]:
    common_dir = _git_common_dir(repo_root)
    stop_path = common_dir / f"probos-gate-janitor-{uuid.uuid4().hex}.control"
    stop_path.unlink(missing_ok=True)
    supervisor = Path(__file__).with_name("_gate_process_supervisor.py")
    process_kwargs: dict[str, object] = {}
    if os.name == "nt":
        process_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        process_kwargs["start_new_session"] = True
    process = subprocess.Popen(
        [
            sys.executable,
            str(supervisor),
            "--cleanup-watch",
            "--parent-pid",
            str(os.getpid()),
            "--repo-root",
            str(repo_root),
            "--gate-root",
            str(gate_root),
            "--stop-path",
            str(stop_path),
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **process_kwargs,
    )
    return process, stop_path


def _finish_worktree_janitor(
    process: subprocess.Popen[bytes], stop_path: Path, *, cleanup: bool
) -> str | None:
    try:
        stop_path.write_text("cleanup" if cleanup else "stop", encoding="utf-8")
        try:
            exit_code = process.wait(timeout=35 if cleanup else 10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
            return "worktree cleanup watcher did not terminate"
        if exit_code != 0:
            return f"worktree cleanup watcher exited {exit_code}"
        return None
    finally:
        stop_path.unlink(missing_ok=True)


@contextmanager
def _materialized_gate_tree(
    repo_root: Path, expected: TreeSnapshot
) -> Iterator[Path]:
    patch = _git_bytes(
        repo_root,
        "diff",
        "--cached",
        "--binary",
        "--full-index",
        "--no-ext-diff",
    )
    gate_root = Path(
        tempfile.mkdtemp(prefix=".probos-gate-", dir=repo_root.parent)
    )
    gate_root.rmdir()
    janitor, janitor_stop_path = _start_worktree_janitor(repo_root, gate_root)
    added = False
    active_error: BaseException | None = None
    try:
        subprocess.run(
            ["git", "worktree", "add", "--detach", "--quiet", str(gate_root), expected.head],
            cwd=repo_root,
            check=True,
            capture_output=True,
        )
        added = True
        if patch:
            subprocess.run(
                ["git", "apply", "--index", "--binary", "--whitespace=nowarn", "-"],
                cwd=gate_root,
                input=patch,
                check=True,
                capture_output=True,
            )
        actual = _snapshot_tree(gate_root)
        if (
            actual.head != expected.head
            or actual.staged_diff_sha256 != expected.staged_diff_sha256
        ):
            raise RuntimeError(
                "Materialized gate tree does not match the admitted HEAD and index"
            )
        yield gate_root
    except BaseException as exc:
        active_error = exc
        raise
    finally:
        if added:
            cleanup_error = _remove_materialized_gate_tree(repo_root, gate_root)
            janitor_error = _finish_worktree_janitor(
                janitor, janitor_stop_path, cleanup=cleanup_error is not None
            )
            if cleanup_error is not None and janitor_error is None:
                cleanup_error = _remove_materialized_gate_tree(repo_root, gate_root)
            if janitor_error:
                cleanup_error = (
                    f"{cleanup_error} | {janitor_error}"
                    if cleanup_error
                    else janitor_error
                )
            if cleanup_error:
                message = f"Unable to remove materialized gate tree: {cleanup_error}"
                if active_error is not None:
                    active_error.add_note(message)
                else:
                    raise RuntimeError(message)
        elif gate_root.exists():
            shutil.rmtree(gate_root, ignore_errors=True)
            _finish_worktree_janitor(janitor, janitor_stop_path, cleanup=False)
        else:
            _finish_worktree_janitor(janitor, janitor_stop_path, cleanup=False)


def _blocking_worktree_errors(repo_root: Path) -> list[str]:
    errors: list[str] = []
    unstaged = subprocess.run(
        ["git", "diff", "--quiet", "--no-ext-diff"],
        cwd=repo_root,
        check=False,
    )
    if unstaged.returncode == 1:
        errors.append(
            "Tracked unstaged changes are present; stage the intended gate tree or "
            "use an isolated worktree."
        )
    elif unstaged.returncode != 0:
        errors.append(f"git diff --quiet failed with exit code {unstaged.returncode}.")

    whitespace = subprocess.run(
        ["git", "diff", "--cached", "--check"],
        cwd=repo_root,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if whitespace.returncode != 0:
        detail = whitespace.stdout.strip() or whitespace.stderr.strip()
        errors.append(f"Staged diff whitespace check failed: {detail}")

    untracked = [
        item.decode("utf-8", errors="replace")
        for item in _git_bytes(
            repo_root, "ls-files", "--others", "--exclude-standard", "-z"
        ).split(b"\0")
        if item
    ]
    blocking_untracked = [
        path
        for path in untracked
        if path.replace("\\", "/") in _BLOCKING_UNTRACKED_FILES
        or path.replace("\\", "/").startswith(_BLOCKING_UNTRACKED_PREFIXES)
        or Path(path).suffix.lower() in _BLOCKING_UNTRACKED_PYTHON_SUFFIXES
    ]
    if blocking_untracked:
        errors.append(
            "Untracked code, tests, configuration, or workflow files would make the "
            f"gate uncommittable: {', '.join(blocking_untracked[:12])}"
        )
    blocking_untracked_set = set(blocking_untracked)

    tracked_root = {
        item.decode("utf-8", errors="replace")
        for item in _git_bytes(repo_root, "ls-files", "-z", "--", "*").split(b"\0")
        if item and b"/" not in item and b"\\" not in item
    }
    hidden_root_inputs: list[str] = []
    for path in repo_root.iterdir():
        if path.name in {".git", ".venv"}:
            continue
        if path.is_file() and (
            path.name in _ROOT_PYTEST_CONTROL_NAMES
            or path.suffix.lower() in _BLOCKING_UNTRACKED_PYTHON_SUFFIXES
        ):
            if path.name not in tracked_root and path.name not in blocking_untracked_set:
                hidden_root_inputs.append(path.name)
        elif path.is_dir() and (path / "__init__.py").is_file():
            init_path = f"{path.name}/__init__.py"
            tracked_init = _git_bytes(
                repo_root, "ls-files", "-z", "--", init_path
            )
            if not tracked_init:
                hidden_root_inputs.append(init_path)
    if hidden_root_inputs:
        errors.append(
            "Untracked or ignored root Python/pytest inputs can alter collection: "
            + ", ".join(sorted(hidden_root_inputs)[:12])
        )

    ignored = [
        item.decode("utf-8", errors="replace").replace("\\", "/")
        for item in _git_bytes(
            repo_root,
            "ls-files",
            "--others",
            "--ignored",
            "--exclude-standard",
            "-z",
        ).split(b"\0")
        if item
    ]
    ignored_executable_inputs = []
    for path in ignored:
        relative = Path(path)
        suffix = relative.suffix.lower()
        is_sourceless_cache = suffix == ".pyc" and "__pycache__" not in relative.parts
        if path.startswith(_IGNORED_EXECUTABLE_ROOTS) and (
            relative.name in _ROOT_PYTEST_CONTROL_NAMES
            or suffix in {".py", ".pyd", ".pyw", ".so"}
            or is_sourceless_cache
        ):
            ignored_executable_inputs.append(path)
    if ignored_executable_inputs:
        errors.append(
            "Ignored Python/pytest inputs under executable roots can alter the gate: "
            + ", ".join(sorted(ignored_executable_inputs)[:12])
        )

    mutation_backups: list[str] = []
    for root_name in ("src", "tests", "scripts", "ui/src"):
        root = repo_root / root_name
        if not root.is_dir():
            continue
        mutation_backups.extend(
            str(path.relative_to(repo_root))
            for path in root.rglob("*")
            if path.is_file() and path.name.endswith(_MUTATION_BACKUP_SUFFIXES)
        )
    if mutation_backups:
        errors.append(
            "Mutation backup files remain in the gate tree: "
            + ", ".join(mutation_backups[:12])
        )
    return errors


def _subprocess_env(repo_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    for name in _PYTEST_CONTROL_ENV:
        env.pop(name, None)
    env.pop("PYTHONHOME", None)
    source_root = str((repo_root / "src").resolve())
    env["PYTHONPATH"] = source_root
    env["PROBOS_PYTHON"] = sys.executable
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def _pytest_subprocess_env(
    repo_root: Path,
    collection_dir: Path,
    *,
    worker_exit_log: Path,
    targets_path: Path | None = None,
) -> dict[str, str]:
    """The environment of a gate's pytest run.

    AD-1391 S3b-R2 (#1968): ``targets_path``, given only for a selected run's ``pytest-full`` phase
    (``_run_targets_path``), is named in ``_TARGETS_ENV``, and the plugin then collects only the files it lists.
    Without it the variable is absent: ``_subprocess_env`` strips an inherited value (``_PYTEST_CONTROL_ENV``).
    """
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env["PROBOS_GATE_COLLECTION_DIR"] = str(collection_dir.resolve())
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    env["PROBOS_GATE_WORKER_EXIT_LOG"] = str(worker_exit_log.resolve())
    if targets_path is not None:
        env[_TARGETS_ENV] = str(targets_path.resolve())
    return env


def _pytest_pythonpath(repo_root: Path) -> str:
    """The pytest child's ``PYTHONPATH``: the interpreter's site-packages, then ``repo_root`` and its ``src``."""
    site_packages = str(Path(sysconfig.get_paths()["purelib"]).resolve())
    source_root = str((repo_root / "src").resolve())
    return os.pathsep.join((site_packages, str(repo_root.resolve()), source_root))


def _census_subprocess_env(repo_root: Path, census_path: Path) -> dict[str, str]:
    """AD-1391 S3b (#1968): the census's environment: the run's interpreter settings and ``PYTHONPATH`` and the census
    file named, with no evidence directory or worker-exit log (no xdist worker starts under ``--collect-only``)."""
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env[_CENSUS_ENV] = str(census_path.resolve())
    return env


def _command_tokens(command_line: str) -> list[str]:
    return [
        quoted or bare
        for quoted, bare in re.findall(r'"([^"]*)"|(\S+)', command_line)
        if quoted or bare
    ]


def _is_pytest_process(process_name: str, command_line: str) -> bool:
    name = Path(process_name.strip('"')).name.lower()
    if name in _PYTEST_EXECUTABLE_NAMES:
        return True
    if not _PYTHON_EXECUTABLE_RE.fullmatch(name):
        return False

    tokens = _command_tokens(command_line)
    for index, token in enumerate(tokens):
        normalized = token.strip('"').lower()
        if normalized == "-m" and index + 1 < len(tokens):
            if tokens[index + 1].strip('"').lower() in {"pytest", "py.test"}:
                return True
    return len(tokens) > 1 and Path(tokens[1].strip('"').lower()).name in (
        _PYTEST_EXECUTABLE_NAMES
    )


def _parse_pytest_process_lines(output: str, *, own_pid: int) -> list[str]:
    processes: list[str] = []
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line or line.count("\t") < 2:
            continue
        pid_text, process_name, command_line = line.split("\t", 2)
        try:
            process_id = int(pid_text.strip())
        except ValueError:
            continue
        if process_id == own_pid:
            continue
        if _is_pytest_process(process_name, command_line):
            processes.append(
                f"pid={process_id} name={process_name.strip()} "
                f"command={command_line.strip()}"
            )
    return processes


def _running_pytest_processes() -> list[str]:
    if os.name == "nt":
        command = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            "Get-CimInstance Win32_Process | "
            "Where-Object { $_.Name -match "
            "'^(?:py|python(?:\\d+(?:\\.\\d+)*)?|py\\.test|pytest)(?:\\.exe)?$' } | "
            "ForEach-Object { "
            "\"$($_.ProcessId)`t$($_.Name)`t$($_.CommandLine)\" }",
        ]
    else:
        command = ["ps", "-eo", "pid=,comm=,args="]

    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding=locale.getpreferredencoding(False),
        errors="replace",
        timeout=10,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Unable to enumerate running pytest processes (exit {completed.returncode})"
        )

    if os.name != "nt":
        normalized_lines: list[str] = []
        for line in completed.stdout.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            parts = stripped.split(maxsplit=2)
            if len(parts) == 3:
                normalized_lines.append(f"{parts[0]}\t{parts[1]}\t{parts[2]}")
        output = "\n".join(normalized_lines)
    else:
        output = completed.stdout
    return _parse_pytest_process_lines(output, own_pid=os.getpid())


def _display_command(command: Sequence[str]) -> str:
    return subprocess.list2cmdline(list(command))


def _write_console(text: str) -> None:
    encoding = sys.stdout.encoding or "utf-8"
    safe_text = text.encode(encoding, errors="replace").decode(encoding)
    sys.stdout.write(safe_text)
    sys.stdout.flush()


# AD-1391 S7 (#1968): the host's live kernel token count (pool tag Toke), printed once per run after the admission
# checks. On the Captain's host each process that creates a child leaves one token object in the kernel, and only a
# restart frees them (#1968 comment 7884839178). The reading is advisory: it changes no exit code, phase, manifest,
# receipt or log schema, and it runs in this process, so it starts no child process of its own.
HOST_TOKEN_TAG = b"Toke"
HOST_TOKEN_RESTART_DUE = 3_000_000  # evidence: section 3 of prompts/ad-1391-s7-host-tokens-and-base-move-record.md
_POOL_TAG_INFORMATION_CLASS = 22  # SystemPoolTagInformation
_POOL_TAG_FIRST_ENTRY = 8  # a ULONG entry count, then the entries, 8-byte aligned (64-bit layout)
_POOL_TAG_ENTRY_BYTES = 40  # tag, paged allocations, paged frees, paged bytes, then the three non-paged fields
_STATUS_INFO_LENGTH_MISMATCH = 0xC0000004
_POOL_TAG_BUFFER_START = 1 << 18
_POOL_TAG_BUFFER_LIMIT = 1 << 26
_POOL_TAG_ATTEMPTS = 4


def _pool_tag_live_count(raw: bytes, tag: bytes = HOST_TOKEN_TAG) -> int:
    """Live objects of ``tag`` in a ``SystemPoolTagInformation`` buffer (64-bit layout).

    Paged allocations minus paged frees, modulo 2**32: both counters are ULONGs that wrap
    on a busy host within weeks, while the live count stays far below 2**32. Raises
    ``ValueError`` when the buffer is shorter than its own entry count says or holds no
    entry for ``tag``.
    """
    if len(raw) < _POOL_TAG_FIRST_ENTRY:
        raise ValueError(f"pool tag buffer of {len(raw)} bytes holds no entry count")
    count = int.from_bytes(raw[0:4], "little")
    end = _POOL_TAG_FIRST_ENTRY + count * _POOL_TAG_ENTRY_BYTES
    if len(raw) < end:
        raise ValueError(f"pool tag buffer of {len(raw)} bytes is shorter than its {count} entries")
    for offset in range(_POOL_TAG_FIRST_ENTRY, end, _POOL_TAG_ENTRY_BYTES):
        if raw[offset : offset + 4] == tag:
            allocations = int.from_bytes(raw[offset + 4 : offset + 8], "little")
            frees = int.from_bytes(raw[offset + 8 : offset + 12], "little")
            return (allocations - frees) % (1 << 32)
    raise ValueError(f"no {tag.decode('ascii', errors='replace')} tag in the pool tag table")


def _read_host_token_count() -> int:
    """The host's live ``Toke`` objects, read with ``NtQuerySystemInformation`` (no elevation needed).

    Windows only: elsewhere it raises ``OSError`` before ``ctypes`` is imported. A call
    with too small a buffer returns STATUS_INFO_LENGTH_MISMATCH and the length it needs;
    the buffer grows and the call is repeated, at most ``_POOL_TAG_ATTEMPTS`` calls and
    never past ``_POOL_TAG_BUFFER_LIMIT`` bytes.
    """
    if os.name != "nt":
        raise OSError("not a Windows host")
    import ctypes

    if ctypes.sizeof(ctypes.c_void_p) != 8:
        raise OSError("the pool tag layout read here is the 64-bit one")
    query = ctypes.WinDLL("ntdll").NtQuerySystemInformation
    query.restype = ctypes.c_long
    size = _POOL_TAG_BUFFER_START
    for _attempt in range(_POOL_TAG_ATTEMPTS):
        buffer = ctypes.create_string_buffer(size)
        returned = ctypes.c_ulong(0)
        status = (
            query(_POOL_TAG_INFORMATION_CLASS, buffer, ctypes.c_ulong(size), ctypes.byref(returned))
            & 0xFFFFFFFF
        )
        if status == _STATUS_INFO_LENGTH_MISMATCH:
            size = max(size * 2, returned.value + 65536)
            if size > _POOL_TAG_BUFFER_LIMIT:
                raise OSError(f"the pool tag table needs more than {_POOL_TAG_BUFFER_LIMIT} bytes")
            continue
        if status != 0:
            raise OSError(f"NtQuerySystemInformation returned status 0x{status:08X}")
        raw = buffer.raw
        if 0 < returned.value < size:
            raw = raw[: returned.value]
        return _pool_tag_live_count(raw)
    raise OSError(f"the pool tag table kept growing past {_POOL_TAG_ATTEMPTS} attempts")


def _host_token_line() -> str:
    """One console and log line with the host's live token count; it raises no ``Exception``.

    A count above ``HOST_TOKEN_RESTART_DUE`` adds that a host restart is due. Any failure
    reads ``unavailable`` with its reason on the same line, and the run goes on. A
    ``KeyboardInterrupt`` propagates, as everywhere in the wrapper.
    """
    try:
        count = _read_host_token_count()
    except Exception as exc:  # log-and-degrade: an advisory reading never stops a gate
        reason = " ".join(_safe_exception_text(exc).split())
        return f"HOST TOKENS: unavailable ({reason}).\n"
    if count > HOST_TOKEN_RESTART_DUE:
        return (
            f"HOST TOKENS: {count:,} live kernel token objects (pool tag Toke), above "
            f"{HOST_TOKEN_RESTART_DUE:,}: a host restart is due (#1968).\n"
        )
    return (
        f"HOST TOKENS: {count:,} live kernel token objects (pool tag Toke); a host restart "
        f"is due above {HOST_TOKEN_RESTART_DUE:,}.\n"
    )


def _exception_text(exc: BaseException) -> str:
    parts = [str(exc)]
    parts.extend(str(note) for note in getattr(exc, "__notes__", []))
    return " | ".join(part for part in parts if part)


def _run_streaming_command(
    command: Sequence[str],
    *,
    cwd: Path,
    log: TextIO,
    env: dict[str, str],
    supervisor: Path | None = None,
) -> int:
    heading = f"$ {_display_command(command)}\n"
    _write_console(heading)
    log.write(heading)
    log.flush()

    supervisor = supervisor or Path(__file__).with_name("_gate_process_supervisor.py")
    if not supervisor.is_file():
        raise RuntimeError(f"Gate process supervisor is missing: {supervisor}")
    process_kwargs: dict[str, object] = {}
    if os.name == "nt":
        process_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        process_kwargs["start_new_session"] = True
    process = subprocess.Popen(
        [
            sys.executable,
            str(supervisor),
            "--parent-pid",
            str(os.getpid()),
            "--",
            *command,
        ],
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding=locale.getpreferredencoding(False),
        errors="replace",
        bufsize=1,
        env=env,
        **process_kwargs,
    )
    if process.stdout is None:
        raise RuntimeError("Gate subprocess did not expose stdout")
    guard: _ProcessTreeGuard | None = None
    reader_error: list[BaseException] = []

    def copy_output() -> None:
        try:
            assert process.stdout is not None
            for line in process.stdout:
                _write_console(line)
                log.write(line)
                log.flush()
        except BaseException as exc:
            reader_error.append(exc)

    reader = threading.Thread(target=copy_output, name="gate-output")
    try:
        guard = _ProcessTreeGuard(process)
        reader.start()
        guard.release()
        while process.poll() is None:
            if reader_error:
                raise RuntimeError(f"Gate output reader failed: {reader_error[0]}")
            time.sleep(0.05)
        exit_code = process.returncode
        guard.close()
        reader.join(timeout=10)
        if reader.is_alive():
            raise RuntimeError("Gate output reader did not terminate after cleanup")
        if reader_error:
            raise RuntimeError(f"Gate output reader failed: {reader_error[0]}")
        process.stdout.close()
        return exit_code
    except BaseException:
        if guard is not None:
            guard.close()
        else:
            _terminate_process_tree(process)
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
        if reader.is_alive():
            reader.join(timeout=10)
        process.stdout.close()
        raise


def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
    """Terminate a command and every descendant before releasing the gate lock."""

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            capture_output=True,
            timeout=15,
        )
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=10)
        return
    except subprocess.TimeoutExpired:
        pass
    if os.name == "nt":
        process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait(timeout=10)


def _staged_prompt_paths(repo_root: Path) -> list[str]:
    raw = _git_bytes(
        repo_root,
        "diff",
        "--cached",
        "--name-only",
        "--diff-filter=ACMR",
        "-z",
    )
    paths = [
        item.decode("utf-8", errors="strict").replace("\\", "/")
        for item in raw.split(b"\0")
        if item
    ]
    return [
        path
        for path in paths
        if path.startswith("prompts/")
        and path.endswith(".md")
        and (repo_root / path).is_file()
    ]


def _preflight_specs(repo_root: Path) -> list[PhaseSpec]:
    python = sys.executable
    expected_source = json.dumps(str((repo_root / "src").resolve()))
    origin_probe = (
        "from pathlib import Path; import probos; "
        f"expected=Path({expected_source}); actual=Path(probos.__file__).resolve(); "
        "print(f'probos import: {actual}'); "
        "raise SystemExit(0 if actual.is_relative_to(expected) else 2)"
    )
    specs = [
        PhaseSpec("import-origin", [python, "-P", "-c", origin_probe]),
        PhaseSpec(
            "config-reference",
            [python, "-P", "scripts/gen_config_reference.py", "--check"],
        ),
        PhaseSpec(
            "config-profiles",
            [python, "-P", "scripts/check_config_profiles.py", "--check"],
        ),
        PhaseSpec(
            "config-facade",
            [python, "-P", "scripts/check_config_facade.py", "--check"],
        ),
        PhaseSpec(
            "ad-ledger", [python, "-P", "scripts/gen_ad_ledger.py", "--check"]
        ),
        PhaseSpec(
            "seam-contracts",
            [python, "-P", "scripts/check_seam_contracts.py", "--check"],
        ),
        PhaseSpec(
            "architecture-fitness",
            [python, "-P", "scripts/check_architecture_principles.py", "--check"],
        ),
        PhaseSpec(
            "store-registry",
            [python, "-P", "scripts/check_store_registry.py", "--check"],
        ),
        PhaseSpec(
            "store-traces",  # AD-1456 (#2327)
            [python, "-P", "scripts/check_store_traces.py", "--check"],
        ),
        PhaseSpec(
            "compile",
            [python, "-P", "-m", "compileall", "-q", "-j", "0", "src", "tests"],
        ),
    ]
    prompts = _staged_prompt_paths(repo_root)
    if prompts:
        powershell = shutil.which("pwsh")
        if not powershell:
            raise RuntimeError(
                "Staged prompts require PowerShell 7 (pwsh) for UTF-8-safe "
                "phantom-api-precheck.ps1 execution"
            )
        specs.append(
            PhaseSpec(
                "phantom-api",
                [
                    powershell,
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(repo_root / "scripts" / "phantom-api-precheck.ps1"),
                    *prompts,
                ],
            )
        )
    return specs


def _pytest_bootstrap(repo_root: Path) -> list[str]:
    """The interpreter and the bootstrap every gate pytest starts with.

    AD-1391 S3b (#1968) moved them here from ``_build_full_command`` unchanged, so the census of a ``--select`` run
    starts exactly as the run does.
    """
    gate_root = json.dumps(str(repo_root.resolve()))
    source_root = json.dumps(str((repo_root / "src").resolve()))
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
    return [sys.executable, "-I", "-c", bootstrap]


def _build_full_command(
    *,
    repo_root: Path,
    junit_path: Path,
    workers: int,
    distribution: str,
    marker_expression: str | None = None,
    targets: Sequence[str] = ("tests/",),
) -> list[str]:
    """The pytest command of one gate run.

    AD-1391 S3a (#1968): ``marker_expression`` becomes pytest's ``-m`` (none by default) and ``targets`` the
    paths pytest collects (``tests/`` by default). With ``--serial-process-timing`` the full gate passes
    ``not process_timing`` for its parallel run, and ``process_timing`` with the files that hold the marked nodes
    for its serial pass; without it (the default) it passes neither, and the marked nodes run in the parallel run.
    AD-1391 S3b-R2 (#1968): a selected run passes ``tests/`` as well; the plugin collects only the files its targets
    file lists (``_run_targets_path``, ``_TARGETS_ENV``).
    """
    command = [
        *_pytest_bootstrap(repo_root),
        *targets,
        "-q",
        "-p",
        "scripts._gate_pytest_plugin",
        "-n",
        str(workers),
        f"--dist={distribution}",
        "--durations=50",
        f"--junitxml={junit_path}",
    ]
    if marker_expression is not None:
        command.extend(("-m", marker_expression))
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command


def _build_census_command(*, repo_root: Path) -> list[str]:
    """AD-1391 S3b (#1968): the census of a ``--select`` run.

    The run's interpreter, bootstrap, plugin and collection settings over ``tests/``, with ``--collect-only`` (xdist
    does not start under it, so the controller alone collects and the plugin writes the census) and ``-qq`` (a count
    per file in the log, not one line per node). No ``-n`` and no JUnit report.
    """
    command = [
        *_pytest_bootstrap(repo_root),
        "tests/",
        "-qq",
        "--collect-only",
        "-p",
        "scripts._gate_pytest_plugin",
    ]
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command


def _tracked_test_census(repo_root: Path) -> set[str]:
    paths = [
        item.decode("utf-8", errors="strict").replace("\\", "/")
        for item in _git_bytes(repo_root, "ls-files", "-z", "--", "tests").split(
            b"\0"
        )
        if item
    ]
    census: set[str] = set()
    for relative in paths:
        if relative in _RELEASE_TEST_FILE_EXCLUSIONS:
            continue
        name = Path(relative).name
        if not (
            fnmatch.fnmatchcase(name, "test_*.py")
            or fnmatch.fnmatchcase(name, "*_test.py")
        ):
            continue
        tree = ast.parse((repo_root / relative).read_text(encoding="utf-8"))
        declares_test = any(
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_")
            for node in ast.walk(tree)
        )
        if declares_test:
            census.add(relative)
    return census


def _required_test_files(repo_root: Path, plan: SelectionPlan | None) -> set[str]:
    """The test files a run's JUnit report and collection must hold: every tracked test file
    (``_tracked_test_census``), or, for a selected run (AD-1391 S3b), those among its targets."""
    census = _tracked_test_census(repo_root)
    if plan is None or not plan.selected:
        return census
    return census & set(plan.targets)


def _node_digest(values: Sequence[str]) -> str:
    payload = json.dumps(
        tuple(values), ensure_ascii=True, separators=(",", ":")
    ).encode("utf-8")
    return _sha256(payload)


def _volume_of(directory: str) -> str:
    """BF-1006 (#1870): the volume ``directory`` is on.

    Its drive (``G:``) or UNC share on Windows, its mount point elsewhere. Only the
    volume is recorded, never the directory, which names the user.
    """
    absolute = os.path.abspath(directory)
    drive = os.path.splitdrive(absolute)[0]
    if drive:
        return drive.upper()
    current = absolute
    while not os.path.ismount(current):
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return current


def _count_lost_workers(path: Path, *, expected_workers: int) -> int:
    """BF-1006 (#1870): the xdist workers the worker-exit log shows going down with an error.

    ``scripts/_gate_pytest_plugin.py`` writes the log in the controller, one JSON object per
    line: ``ready``; ``down``, with xdist's ``error`` (``None`` for a clean finish) and the
    worker's own exit status when it finished; ``crash``, with the test it was running. Every
    expected worker must have gone down, so a log that lost records refuses the run instead of
    passing it. Every ``down`` record must carry ``error``, null or text, and only null is a
    clean exit: an empty text still counts the worker lost.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError) as exc:
        # AD-1391 S4b-R3 (#1968): an undecodable log (UnicodeDecodeError) is unreadable too.
        raise RuntimeError(f"pytest wrote no readable worker exit log: {path}: {exc}") from exc
    down: set[str] = set()
    lost = 0
    for number, line in enumerate(lines, start=1):
        try:
            record = json.loads(line)
        except (ValueError, RecursionError) as exc:
            # AD-1391 S4b-R3 (#1968): a line nested too deeply to parse is not JSON either.
            raise RuntimeError(f"worker exit log line {number} is not JSON: {path}") from exc
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("event"), str)
            or not isinstance(record.get("worker"), str)
        ):
            raise RuntimeError(f"worker exit log line {number} is not a worker record: {path}")
        if record["event"] == "down":
            if "error" not in record or not (record["error"] is None or isinstance(record["error"], str)):
                raise RuntimeError(
                    f"worker exit log line {number} is a down record without a null or text error: {path}"
                )
            down.add(record["worker"])
            if record["error"] is not None:
                lost += 1
    missing = sorted({f"gw{index}" for index in range(expected_workers)} - down)
    if missing:
        raise RuntimeError("worker exit log has no exit for: " + ", ".join(missing[:8]))
    return lost


def _marked_nodeids(payload: object) -> list[str]:
    """AD-1391 S3a (#1968): the process_timing node ids a worker file names, sorted and unique.

    A worker file written before S3a names none, which is the empty list: the validation then refuses any
    removal, as it did before. A value that is not a sorted list of unique strings is refused.
    """
    marked = payload.get("marked_nodeids", []) if isinstance(payload, dict) else None
    if (
        not isinstance(marked, list)
        or not all(isinstance(node, str) for node in marked)
        or marked != sorted(set(marked))
    ):
        raise RuntimeError("pytest process_timing evidence is invalid")
    return marked


def _validate_serial_pass(
    serial: SerialEvidence, *, collected: list[str], marked: list[str]
) -> list[str]:
    """AD-1391 S3a (#1968): prove the serial pass ran exactly the marked nodes, once each, on one worker.

    Its one worker must have collected exactly the nodes the parallel run collected from the files that hold
    a marked node, named the same marked set, deselected every other node, added none and executed each
    marked node; its JUnit report must count them, and its worker must have gone down cleanly. Returns the
    node ids it executed.
    """
    others = sorted(
        path.name
        for path in serial.collection_dir.glob("gw*.json")
        if path.name != "gw0.json"
    )
    if others:
        raise RuntimeError(f"serial pass evidence has unexpected workers: {others}")
    path = serial.collection_dir / "gw0.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise RuntimeError(
            f"serial pass collection evidence is unreadable: {path}: {exc}"
        ) from exc
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != 1
        or payload.get("worker_id") != "gw0"
    ):
        raise RuntimeError(f"serial pass collection evidence has invalid schema: {path}")
    if payload.get("exitstatus") != 0:
        raise RuntimeError("serial pass worker gw0 exited nonzero")
    files = {node.split("::", 1)[0] for node in marked}
    expected = [node for node in collected if node.split("::", 1)[0] in files]
    if (
        payload.get("collected_nodeids") != expected
        or payload.get("collection_count") != len(expected)
        or payload.get("collection_sha256") != _node_digest(expected)
    ):
        raise RuntimeError("serial pass collected a different node set from the marked files")
    if _marked_nodeids(payload) != marked:
        raise RuntimeError("serial pass marked a different process_timing set")
    removed = payload.get("removed_nodeids") or []
    if (
        removed != sorted(set(expected) - set(marked))
        or payload.get("added_nodeids")
        or payload.get("final_count") != len(marked)
        or payload.get("final_sha256") != _node_digest(marked)
    ):
        raise RuntimeError("serial pass selected nodes other than the process_timing nodes")
    if payload.get("executed_nodeids") != marked:
        raise RuntimeError("serial pass execution does not match the process_timing nodes")
    if serial.junit_totals.tests != len(marked):
        raise RuntimeError(
            "serial pass JUnit total does not match the process_timing nodes: "
            f"junit={serial.junit_totals.tests} marked={len(marked)}"
        )
    if _count_lost_workers(serial.worker_exit_log, expected_workers=1):
        raise RuntimeError(
            f"serial pass lost its worker: see {serial.worker_exit_log.name}"
        )
    return list(marked)


def _validate_collection_manifests(
    collection_dir: Path,
    artifact_path: Path,
    *,
    expected_workers: int,
    required_test_files: set[str],
    junit_totals: JUnitTotals,
    worker_exit_log: Path,
    serial: SerialEvidence | None = None,
    serial_process_timing: bool = False,
    selection: dict[str, object] | None = None,
    selected_targets: Sequence[str] | None = None,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.

    AD-1391 S3b (#1968): ``selection``, given only for a selected run, becomes the artefact's ``selection`` key, so a
    reader that needs the full suite's collection refuses the artefact. The proof itself is unchanged.

    AD-1391 S3b-R2 (#1968): ``selected_targets``, given only for a selected run, must equal the files of the collected
    node ids; any difference refuses the run.
    """
    paths = sorted(collection_dir.glob("gw*.json"))
    expected_ids = {f"gw{index}" for index in range(expected_workers)}
    actual_ids = {path.stem for path in paths}
    if actual_ids != expected_ids:
        raise RuntimeError(
            "pytest collection evidence has unexpected workers: "
            f"expected={sorted(expected_ids)} actual={sorted(actual_ids)}"
        )
    manifests: dict[str, dict[str, object]] = {}
    for path in paths:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError) as exc:
            # AD-1391 S4b-R3 (#1968): undecodable or too deeply nested evidence is refused here,
            # as unreadable evidence is, not by the decoder's own exception.
            raise RuntimeError(
                f"pytest collection evidence is unreadable: {path}: {exc}"
            ) from exc
        if not isinstance(payload, dict) or payload.get("schema_version") != 1:
            raise RuntimeError(f"pytest collection evidence has invalid schema: {path}")
        if payload.get("worker_id") != path.stem:
            raise RuntimeError(f"pytest collection worker identity mismatch: {path}")
        if payload.get("exitstatus") != 0:
            raise RuntimeError(
                f"pytest collection worker {path.stem} exited nonzero"
            )
        manifests[path.stem] = payload

    primary = manifests["gw0"]
    collected = primary.get("collected_nodeids")
    collected_files = primary.get("collected_files")
    if (
        not isinstance(collected, list)
        or not all(isinstance(node, str) for node in collected)
        or not isinstance(collected_files, list)
        or not all(isinstance(path, str) for path in collected_files)
    ):
        raise RuntimeError("pytest primary collection evidence is incomplete")
    if collected != sorted(collected) or len(collected) != len(set(collected)):
        raise RuntimeError("pytest primary collection node IDs are not canonical")
    collection_sha256 = _node_digest(collected)
    # AD-1391 S3a (#1968): with the serial pass requested, the parallel run deselects exactly the process_timing
    # nodes its workers name. Without it nothing is deselected: the rule before S3a.
    marked = _marked_nodeids(primary) if serial_process_timing else []
    marked_set = set(marked)
    if not marked_set <= set(collected):
        raise RuntimeError(
            "pytest marked process_timing nodes outside its collection: "
            + ", ".join(sorted(marked_set - set(collected))[:8])
        )
    parallel_final = sorted(set(collected) - marked_set)
    parallel_sha256 = _node_digest(parallel_final)
    for worker_id, payload in manifests.items():
        if (
            payload.get("collection_count") != len(collected)
            or payload.get("collection_sha256") != collection_sha256
        ):
            raise RuntimeError(
                f"pytest worker {worker_id} collected a different node set"
            )
        if serial_process_timing and _marked_nodeids(payload) != marked:
            raise RuntimeError(
                f"pytest worker {worker_id} marked a different process_timing set"
            )
        removed = payload.get("removed_nodeids")
        added = payload.get("added_nodeids")
        if not serial_process_timing:
            # The rule before S3a, with its refusal text byte for byte (property (0)): no worker removed or added
            # an item, and the removal is named as the worker wrote it.
            if (
                payload.get("final_count") != len(collected)
                or payload.get("final_sha256") != collection_sha256
                or removed
                or added
            ):
                raise RuntimeError(
                    "canonical gate forbids collection item changes: "
                    f"worker={worker_id} removed={removed} added={added}"
                )
            continue
        removed = removed or []
        if not isinstance(removed, list) or not all(
            isinstance(node, str) for node in removed
        ):
            raise RuntimeError(f"pytest worker {worker_id} removal evidence is invalid")
        if (
            payload.get("final_count") != len(parallel_final)
            or payload.get("final_sha256") != parallel_sha256
            or sorted(removed) != marked
            or added
        ):
            raise RuntimeError(
                "canonical gate forbids collection item changes: "
                f"worker={worker_id} removed={sorted(set(removed) - marked_set)} "
                f"kept_marked={sorted(marked_set - set(removed))} added={added}"
            )

    missing_files = sorted(
        required_test_files
        - {str(path).replace("\\", "/").removeprefix("./") for path in collected_files}
    )
    if missing_files:
        raise RuntimeError(
            "pytest collection omitted required release test files: "
            + ", ".join(missing_files[:12])
        )
    # AD-1391 S3b-R2 (#1968): a selected run passes tests/ and the plugin's ignore hook keeps its targets, so the
    # proof checks that it did: the files of the collected node ids are exactly the targets. A hook that ignored
    # nothing would otherwise run the whole suite under a selected receipt, and one that ignored a target would leave
    # that file unrun (the check above requires only the targets the tracked census holds).
    if selected_targets is not None:
        node_files = {node.split("::", 1)[0] for node in collected}
        target_files = set(selected_targets)
        if node_files != target_files:
            raise RuntimeError(
                "a selected run's collection does not equal its targets: "
                f"outside={sorted(node_files - target_files)[:8]} "
                f"missing={sorted(target_files - node_files)[:8]}"
            )

    executed: set[str] = set()
    worker_counts: dict[str, int] = {}
    for worker_id, payload in manifests.items():
        worker_nodes = payload.get("executed_nodeids")
        if (
            not isinstance(worker_nodes, list)
            or not all(isinstance(node, str) for node in worker_nodes)
            or len(worker_nodes) != len(set(worker_nodes))
        ):
            raise RuntimeError(
                f"pytest worker {worker_id} execution evidence is invalid"
            )
        duplicates = executed.intersection(worker_nodes)
        if duplicates:
            raise RuntimeError(
                "pytest executed node IDs more than once across workers: "
                + ", ".join(sorted(duplicates)[:8])
            )
        executed.update(worker_nodes)
        worker_counts[worker_id] = len(worker_nodes)
    expected_parallel = set(parallel_final)
    if executed != expected_parallel:
        missing = sorted(expected_parallel - executed)
        unexpected = sorted(executed - expected_parallel)
        raise RuntimeError(
            "pytest execution does not match protected collection: "
            f"missing={missing[:8]} unexpected={unexpected[:8]}"
        )
    serial_executed: list[str] = []
    if serial is not None and not serial_process_timing:
        raise RuntimeError(
            "serial pass evidence was given but the serial pass was not requested"
        )
    if serial is None and marked:
        raise RuntimeError(
            f"pytest deselected {len(marked)} process_timing node(s) "
            "but no serial pass evidence was given"
        )
    if serial is not None:
        if not marked:
            raise RuntimeError(
                "serial pass evidence was given but no node is marked process_timing"
            )
        serial_executed = _validate_serial_pass(
            serial, collected=collected, marked=marked
        )
        worker_counts[_SERIAL_WORKER_KEY] = len(serial_executed)
    # The partition: each collected node ran in exactly one of the two runs.
    if executed.intersection(serial_executed) or executed.union(serial_executed) != set(
        collected
    ):
        raise RuntimeError(
            "pytest execution across the parallel run and the serial pass is not exactly once"
        )
    if junit_totals.tests != len(collected):
        raise RuntimeError(
            "pytest JUnit total does not match protected collection: "
            f"junit={junit_totals.tests} collected={len(collected)}"
        )
    # BF-1006 (#1870): a worker can be lost after it wrote its manifest (no crash item, no
    # replacement manifest), so the controller's own record of every exit is checked too.
    workers_lost = _count_lost_workers(worker_exit_log, expected_workers=expected_workers)
    if workers_lost:
        raise RuntimeError(
            f"pytest lost {workers_lost} worker(s) during the run: see {worker_exit_log.name}"
        )

    artifact = {
        "schema_version": 1,
        "collection_count": len(collected),
        "collection_sha256": collection_sha256,
        "collected_nodeids": collected,
        "collected_files": collected_files,
        "executed_nodeids": sorted(executed.union(serial_executed)),
        "worker_execution_counts": worker_counts,
    }
    if selection is not None:
        artifact[_SELECTION_KEY] = dict(selection)
    temporary = artifact_path.with_name(
        f".{artifact_path.name}.{uuid.uuid4().hex}.tmp"
    )
    try:
        temporary.write_text(
            json.dumps(artifact, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        os.replace(temporary, artifact_path)
    finally:
        temporary.unlink(missing_ok=True)
    return CollectionTotals(
        nodes=len(collected),
        workers=expected_workers,
        sha256=collection_sha256,
        workers_lost=workers_lost,
    )


def _extract_summary(log_text: str) -> str:
    matches = list(_SUMMARY_RE.finditer(log_text))
    return matches[-1].group("summary").strip() if matches else ""


def _xml_tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _parse_junit(
    path: Path, *, required_test_files: set[str] | None = None
) -> JUnitTotals:
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"pytest exited 0 without a nonempty JUnit report: {path}")
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise RuntimeError(f"pytest JUnit report is unreadable: {path}: {exc}") from exc

    if _xml_tag(root) == "testsuite":
        suites = [root]
    elif _xml_tag(root) == "testsuites":
        suites = [child for child in root if _xml_tag(child) == "testsuite"]
    else:
        raise RuntimeError(f"pytest JUnit report has unexpected root: {root.tag}")
    if not suites:
        raise RuntimeError(f"pytest JUnit report contains no test suites: {path}")

    def integer(element: ET.Element, name: str) -> int:
        try:
            return int(element.attrib.get(name, "0"))
        except ValueError as exc:
            raise RuntimeError(f"pytest JUnit {name} is not an integer") from exc

    def duration(element: ET.Element) -> float:
        try:
            return float(element.attrib.get("time", "0"))
        except ValueError as exc:
            raise RuntimeError("pytest JUnit time is not numeric") from exc

    declared_tests = sum(integer(suite, "tests") for suite in suites)
    failures = sum(integer(suite, "failures") for suite in suites)
    errors = sum(integer(suite, "errors") for suite in suites)
    skipped = sum(integer(suite, "skipped") for suite in suites)
    testcases = [
        element
        for suite in suites
        for element in suite.iter()
        if _xml_tag(element) == "testcase"
    ]
    testcase_count = len(testcases)
    if declared_tests < testcase_count:
        raise RuntimeError(
            "pytest JUnit declared "
            f"{declared_tests} tests but contains {testcase_count} testcase records"
        )
    totals = JUnitTotals(
        tests=testcase_count,
        failures=failures,
        errors=errors,
        skipped=skipped,
        time_seconds=sum(duration(suite) for suite in suites),
        extra_reports=declared_tests - testcase_count,
    )
    if min(
        totals.tests,
        totals.failures,
        totals.errors,
        totals.skipped,
    ) < 0:
        raise RuntimeError("pytest JUnit report contains a negative count")
    classified = totals.failures + totals.errors + totals.skipped
    if classified > totals.tests:
        raise RuntimeError(
            "pytest JUnit report categories exceed its total test count"
        )
    if totals.tests - totals.skipped <= 0:
        raise RuntimeError("pytest JUnit report contains zero executed tests")
    actual_outcomes = {"failures": 0, "errors": 0, "skipped": 0}
    observed_test_files: set[str] = set()
    for testcase in testcases:
        outcomes = [
            _xml_tag(child)
            for child in testcase
            if _xml_tag(child) in {"failure", "error", "skipped"}
        ]
        if len(outcomes) > 1:
            raise RuntimeError(
                "pytest JUnit testcase contains multiple terminal outcomes"
            )
        if outcomes:
            key = {
                "failure": "failures",
                "error": "errors",
                "skipped": "skipped",
            }[outcomes[0]]
            actual_outcomes[key] += 1
        file_name = testcase.attrib.get("file")
        if file_name:
            observed_test_files.add(file_name.replace("\\", "/").removeprefix("./"))
    declared_outcomes = {
        "failures": totals.failures,
        "errors": totals.errors,
        "skipped": totals.skipped,
    }
    if actual_outcomes != declared_outcomes:
        raise RuntimeError(
            "pytest JUnit outcome counters disagree with testcase records: "
            f"declared={declared_outcomes} actual={actual_outcomes}"
        )
    if required_test_files is not None:
        missing_test_files = sorted(required_test_files - observed_test_files)
        if missing_test_files:
            raise RuntimeError(
                "pytest JUnit omitted tracked test files from the collection census: "
                + ", ".join(missing_test_files[:12])
            )
    return totals


def _write_manifest(
    path: Path, result: GateResult, extra: dict[str, object] | None = None
) -> None:
    """Write ``result`` as the manifest, with ``extra`` beside its fields.

    AD-1391 S3b (#1968): ``extra`` is a ``--select`` run's ``selection`` or ``selection_fallback`` block. It is not a
    ``GateResult`` field, so a run without --select writes neither key, never a null one: a reader takes the key's
    presence for a selected run. A key that would replace a field is refused and nothing is written.
    """
    payload = asdict(result)
    clash = sorted(payload.keys() & (extra or {}).keys())
    if clash:
        raise ValueError(f"manifest extra keys would replace GateResult fields: {clash}")
    payload.update(extra or {})
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


# BF-1030 (#1967): scripts/_gate_pytest_plugin.py writes the controller's failures to
# ``<collection directory>.failures.jsonl``, which is ``<stem>.failures.jsonl`` beside the manifest.
_FAILURES_SUFFIX = ".failures.jsonl"
# BF-1030 (#1967), S2b: and the nodes it saw pass to ``<stem>.passed.jsonl``. AD-1391 S3a merges the serial pass's
# two files into these (_merge_controller_record).
_PASSED_SUFFIX = ".passed.jsonl"
_FLAKE_RECORD = Path("docs") / "development" / "gate-flake-record.json"


def _tested_tree(gate_root: Path) -> str | None:
    """The tree object this run tests: ``git write-tree`` of the materialized root's index.

    A full gate refuses an index that differs from HEAD, so there it is ``HEAD^{tree}``; a
    preflight-only run includes the staged diff. Measurement only: None when git cannot write it.
    """
    try:
        tree = _git_bytes(gate_root, "write-tree").decode().strip()
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None
    return tree or None


def _read_failed_nodeids(failures_path: Path) -> list[str] | None:
    """The node ids the pytest controller saw fail, sorted; None when it left no readable record.

    A missing or malformed file is None ("unknown"), never [] ("none failed"): only a file the
    controller wrote, empty or not, says what failed. A line of valid JSON nested too deep to parse
    raises RecursionError, not ValueError, and is malformed too.
    """
    try:
        lines = failures_path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    nodeids: set[str] = set()
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if not isinstance(record, dict) or not isinstance(record.get("nodeid"), str):
            return None
        nodeids.add(record["nodeid"])
    return sorted(nodeids)


def _flake_listed(repo_root: Path, failed_nodeids: list[str] | None) -> list[str] | None:
    """The failed node ids the flake record lists, in their order; None when either side is unavailable.

    The record is read from the source checkout, which the gate refuses to let change while it runs.
    A record nested too deep to parse (RecursionError) is unavailable, like any other unreadable one.
    """
    if failed_nodeids is None:
        return None
    try:
        record = json.loads((repo_root / _FLAKE_RECORD).read_text(encoding="utf-8"))
        listed = {entry["nodeid"] for entry in record["entries"]}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return [nodeid for nodeid in failed_nodeids if nodeid in listed]


def _flake_line(
    *, pytest_ran: bool, failed_nodeids: list[str] | None, flake_listed: list[str] | None
) -> str | None:
    """The console line that names a run's failures and which of them the flake record lists."""
    if failed_nodeids is None:
        return "Flake record: the pytest controller left no failure record\n" if pytest_ran else None
    if not failed_nodeids:
        return None
    count = "an unknown number (the record is unreadable)" if flake_listed is None else str(len(flake_listed))
    names = ", ".join(flake_listed or []) or "none"
    return f"Flake record: {len(failed_nodeids)} failed, {count} listed in {_FLAKE_RECORD.as_posix()}: {names}\n"


def _merge_junit(primary: Path, serial: Path) -> None:
    """AD-1391 S3a (#1968): append the serial pass's test suites to the parallel run's report, atomically.

    The receipt's ``junit`` block then names one report of the whole run, as before; the serial report stays
    beside it as raw evidence. Raises RuntimeError when either report is unreadable.
    """
    suites: list[ET.Element] = []
    for path in (primary, serial):
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError) as exc:
            raise RuntimeError(f"pytest JUnit report is unreadable: {path}: {exc}") from exc
        if _xml_tag(root) == "testsuite":
            suites.append(root)
        elif _xml_tag(root) == "testsuites":
            suites.extend(child for child in root if _xml_tag(child) == "testsuite")
        else:
            raise RuntimeError(f"pytest JUnit report has unexpected root: {root.tag}")
    merged = ET.Element("testsuites")
    merged.extend(suites)
    temporary = primary.with_name(f".{primary.name}.{uuid.uuid4().hex}.tmp")
    try:
        ET.ElementTree(merged).write(temporary, encoding="utf-8", xml_declaration=True)
        os.replace(temporary, primary)
    finally:
        temporary.unlink(missing_ok=True)


def _merge_controller_record(primary: Path, serial: Path) -> None:
    """AD-1391 S3a (#1968): make ``primary`` the controller record of the whole run, or remove it.

    The plugin writes one failures file and one passed file per pytest run, or none after a fault, which
    means "no record", never "nothing" (``_read_failed_nodeids``; ``gate_flake_record.read_passed``). With a
    serial pass the run's record is the union of both runs' lines, one per node id, sorted by node id and
    kept as the plugin rendered them. When either file is missing or holds a line the plugin does not write
    for its kind, the run has no record and ``primary`` is removed: a passed file (``primary`` ends in
    ``.passed.jsonl``) holds node-id strings, a failures file objects with exactly ``nodeid``, ``when`` and
    ``message``, all strings. Raises OSError only when it cannot write or remove ``primary``.
    """
    passed = primary.name.endswith(_PASSED_SUFFIX)
    lines: dict[str, str] = {}
    try:
        for path in (primary, serial):
            for line in path.read_text(encoding="utf-8").splitlines():
                value = json.loads(line)
                if passed:
                    nodeid = value if isinstance(value, str) else None
                elif (
                    isinstance(value, dict)
                    and set(value) == {"message", "nodeid", "when"}
                    and all(isinstance(field, str) for field in value.values())
                ):
                    nodeid = value["nodeid"]
                else:
                    nodeid = None
                if nodeid is None:
                    raise ValueError(f"not a controller record line: {path.name}")
                lines.setdefault(nodeid, line)
    except (OSError, ValueError, RecursionError):
        primary.unlink(missing_ok=True)
        return
    temporary = primary.with_name(f".{primary.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(
            "".join(lines[nodeid] + "\n" for nodeid in sorted(lines)), encoding="utf-8"
        )
        os.replace(temporary, primary)
    finally:
        temporary.unlink(missing_ok=True)


def _discard_controller_records(collection_dir: Path) -> None:
    """AD-1391 S3a (#1968): try to remove the run's controller records after a serial pass that did not complete.

    The parallel run's records alone are not the run's, and a merge may have been cut short, so the run should
    have no record (property (d)). The removal is best-effort (S4b-R4): it runs while an exception propagates,
    so an OSError from an unlink is swallowed rather than replace that exception (an interruption stays an
    interruption), and a record it could not remove stays on disk. The gate fails with no receipt either way.
    """
    for suffix in (_FAILURES_SUFFIX, _PASSED_SUFFIX):
        try:
            collection_dir.with_suffix(suffix).unlink(missing_ok=True)
        except OSError:
            pass


def _serial_block(
    *,
    ran: bool,
    reason: str | None,
    nodes: int | None = None,
    files: list[str] | None = None,
    seconds: float | None = None,
    exit_code: int | None = None,
    junit_path: str | None = None,
    failed_nodeids: list[str] | None = None,
) -> dict[str, object]:
    """AD-1391 S3a (#1968): the manifest's ``serial_pass`` block, with the same keys whether or not it ran."""
    return {
        "version": 1,
        "marker": _SERIAL_MARKER,
        "ran": ran,
        "reason": reason,
        "nodes": nodes,
        "files": files,
        "seconds": seconds,
        "exit_code": exit_code,
        "junit_path": junit_path,
        "failed_nodeids": failed_nodeids,
    }


def _stray_serial_evidence(junit_path: Path) -> str:
    """AD-1391 S3a (#1968): an error naming this run's ``<stem>-serial*`` paths; "" when there are none.

    Without --serial-process-timing no serial pass runs, so such a path beside the run's report was not made
    by this wrapper; the run refuses it rather than leave evidence a reader could take for a serial pass.
    The names are matched by prefix, not by glob, because a stem may hold glob characters. Raises OSError
    when the directory cannot be listed (the wrapper then fails closed, exit 5).
    """
    prefix = f"{junit_path.stem}-serial"
    stray = sorted(path.name for path in junit_path.parent.iterdir() if path.name.startswith(prefix))
    if not stray:
        return ""
    return (
        "serial pass evidence exists but the serial pass was not requested: "
        + ", ".join(stray[:8])
    )


def _routing_marked_nodeids(collection_dir: Path) -> list[str]:
    """AD-1391 S3a (#1968): the process_timing nodes the parallel run's gw0 names; [] when it names none.

    Routing only. ``_validate_collection_manifests`` refuses a run whose workers removed any node this list
    does not account for, so an unreadable file here can only skip a serial pass that the validation then
    refuses, never pass a run.
    """
    try:
        payload = json.loads((collection_dir / "gw0.json").read_text(encoding="utf-8"))
        return _marked_nodeids(payload)
    except (OSError, ValueError, RecursionError, RuntimeError):
        return []


def _run_serial_pass(
    *,
    marked: list[str],
    repo_root: Path,
    gate_root: Path,
    log: TextIO,
    junit_path: Path,
    collection_dir: Path,
    distribution: str,
    phases: list[PhaseResult],
) -> tuple[dict[str, object], SerialEvidence | None, int | None, str]:
    """AD-1391 S3a (#1968): run the marked nodes the parallel run deselected, on one worker, after it.

    Called once the parallel run exited 0 and left its JUnit report. ``marked`` only routes the run;
    ``_validate_collection_manifests`` proves the partition and refuses whatever the routing missed. The pass
    writes its artefacts beside the parallel run's under ``<stem>-serial``. Its JUnit report is appended to
    ``<stem>.xml`` and its controller records are merged into the parallel run's, so every reader of the
    parallel run's paths sees the whole run. Returns the manifest's ``serial_pass`` block, the evidence for
    the partition proof (None when the pass left no valid JUnit report), the pass's pytest exit code (None
    when nothing is marked) and an error text ("" when there is none).
    """
    if not marked:
        block = _serial_block(ran=False, reason=_SERIAL_NOTHING_MARKED, nodes=0, files=[])
        return block, None, None, ""
    files = sorted({node.split("::", 1)[0] for node in marked})
    # Names are built from the stem, never with with_suffix: the stem's timestamp holds a dot.
    serial_junit = junit_path.with_name(f"{junit_path.stem}-serial.xml")
    serial_dir = junit_path.with_name(f"{junit_path.stem}-serial.collection-workers")
    serial_log = junit_path.with_name(f"{junit_path.stem}-serial.workers.jsonl")
    serial_dir.mkdir(parents=True, exist_ok=False)
    env = _pytest_subprocess_env(gate_root, serial_dir, worker_exit_log=serial_log)
    # The parallel run compiled this tree with this interpreter: its bytecode cache serves the pass too.
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    command = _build_full_command(
        repo_root=gate_root,
        junit_path=serial_junit,
        workers=1,
        distribution=distribution,
        marker_expression=_SERIAL_MARKER,
        targets=files,
    )
    log.write(_SERIAL_LOG_MARKER)
    log.flush()
    exit_code = _execute_phase(
        PhaseSpec(_SERIAL_PHASE, command),
        cwd=gate_root,
        log=log,
        env=env,
        results=phases,
    )
    evidence: SerialEvidence | None = None
    error = ""
    if serial_junit.exists():
        try:
            totals = _parse_junit(serial_junit)
            _merge_junit(junit_path, serial_junit)
        except RuntimeError as exc:
            error = f"serial process_timing pass: {exc}"
        else:
            evidence = SerialEvidence(
                collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=totals
            )
    elif exit_code == 0:
        error = "serial process_timing pass exited 0 without creating its JUnit report"
    _merge_controller_record(
        collection_dir.with_suffix(_FAILURES_SUFFIX), serial_dir.with_suffix(_FAILURES_SUFFIX)
    )
    _merge_controller_record(
        collection_dir.with_suffix(_PASSED_SUFFIX), serial_dir.with_suffix(_PASSED_SUFFIX)
    )
    block = _serial_block(
        ran=True,
        reason=None,
        nodes=len(marked),
        files=files,
        seconds=phases[-1].elapsed_seconds,
        exit_code=exit_code,
        junit_path=str(serial_junit.relative_to(repo_root)),
        failed_nodeids=_read_failed_nodeids(serial_dir.with_suffix(_FAILURES_SUFFIX)),
    )
    return block, evidence, exit_code, error


def _gate_summary(log_text: str) -> str:
    """The parallel run's pytest summary, then `` | serial pass: `` and the serial pass's when one ran."""
    parallel, marker, serial = log_text.partition(_SERIAL_LOG_MARKER)
    summary = _extract_summary(parallel)
    if marker:
        summary = f"{summary} | serial pass: {_extract_summary(serial)}"
    return summary


def _serial_pass_line(block: dict[str, object]) -> str:
    """The one console line for a serial pass that ran."""
    files = block.get("files")
    seconds = block.get("seconds")
    spent = f"{seconds:.1f}s" if isinstance(seconds, (int, float)) else "unknown time"
    return (
        f"SERIAL PASS: {block.get('nodes')} process_timing node(s) in "
        f"{len(files) if isinstance(files, list) else 0} file(s), "
        f"exit {block.get('exit_code')}, {spent}\n"
    )


def _load_gate_timing() -> ModuleType:
    """Load the sibling timing helper by path, once per process."""
    name = "_gate_timing"
    path = Path(__file__).resolve().with_name("_gate_timing.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Gate timing helper cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def _safe_exception_text(exc: BaseException) -> str:
    """``TypeName: text`` for any exception, however broken, capped in length.

    ``str()`` of an exception runs arbitrary code, so it is guarded and a failure
    reads ``<unprintable>``. Nothing here is swallowed except that: a
    ``KeyboardInterrupt`` is an operator's Ctrl+C and always propagates.
    """
    try:
        name = type(exc).__name__
    except KeyboardInterrupt:
        raise
    except BaseException:
        name = "<unnamed>"
    try:
        text = str(exc)
    except KeyboardInterrupt:
        raise
    except BaseException:
        text = "<unprintable>"
    return f"{name}: {text}"[:_DURATION_BUDGET_ERROR_LIMIT]


def _compute_duration_budget(
    junit_path: Path, collection_dir: Path, *, expected_workers: int
) -> dict[str, object]:
    """Report-only duration budget; every failure becomes an error record.

    It runs only after collection validation succeeded, and reads only the
    ``gw0..gw(N-1)`` files that validation just accepted. Anything it raises,
    ``SystemExit`` and other ``BaseException`` subclasses included, becomes an
    error record, so it cannot replace the gate's exit code or stop the receipt. A
    ``KeyboardInterrupt`` is the one exception: it is re-raised, because an
    operator's Ctrl+C is never advisory.

    The work is linear in the validated evidence (one JUnit report and N small
    JSON files). Measured at 0.14 to 0.29 s over seven runs on a synthetic gate of
    37.9k tests and 16 workers, it can lengthen the wrapper's run by about that
    much and cannot change its outcome. The manifest carries the budget, so the
    receipt's manifest hash covers it like any other manifest field; the receipt's
    own keys, status semantics and validation are unchanged. The round trip keeps
    the manifest strict JSON for PowerShell's ``ConvertFrom-Json``.
    """
    try:
        budget = _load_gate_timing().build_duration_budget(
            junit_path,
            collection_dir,
            [f"gw{index}" for index in range(expected_workers)],
        )
        return json.loads(json.dumps(budget, allow_nan=False))
    except KeyboardInterrupt:
        raise
    except BaseException as exc:  # advisory work must not replace the gate's outcome
        return {
            "version": 1,
            "report_only": True,
            "error": _safe_exception_text(exc),
        }


def _duration_budget_outcome(
    *,
    preflight_only: bool,
    junit_path: Path,
    collection_dir: Path,
    collection_totals: CollectionTotals | None,
    expected_workers: int,
) -> tuple[dict[str, object] | None, str | None]:
    """``(budget, None)``, or ``(None, why there is no budget)``.

    A budget is built only from evidence the wrapper has validated: a JUnit report
    and a collection whose per-worker files passed ``_validate_collection_manifests``
    (``collection_totals`` is set only when it returned). A gate that failed
    earlier, or never ran pytest, has nothing validated to report on.
    """
    if preflight_only:
        return None, "preflight-only run"
    if not junit_path.exists():
        return None, "pytest produced no JUnit report"
    if collection_totals is None:
        return None, "collection validation did not succeed"
    return (
        _compute_duration_budget(
            junit_path, collection_dir, expected_workers=expected_workers
        ),
        None,
    )


def _duration_budget_line(budget: dict[str, Any]) -> str:
    """The one console line for a duration budget; it never raises."""
    prefix = "DURATION BUDGET (report-only): "
    try:
        if "slow_tests" not in budget:
            return prefix + "unavailable; see duration_budget.error in the manifest\n"
        limits = budget["thresholds"]
        parts = [
            f"{budget['slow_tests']['count']} test(s) over "
            f"{limits['test_seconds']:g}s",
            f"{budget['slow_files']['count']} file(s) over "
            f"{limits['file_seconds']:g}s or "
            f"{limits['mean_busy_share'] * 100:g}% of mean busy time",
        ]
        critical = budget["critical_path"]
        if critical is None:
            parts.append("critical path unavailable")
        else:
            where = f"critical path {critical['worker']} {critical['busy_seconds']:.1f}s"
            if critical["file"] is not None:
                where += f" at {critical['file']} ({critical['file_seconds']:.1f}s)"
            parts.append(where)
        return prefix + "; ".join(parts) + "\n"
    except Exception:
        return prefix + "unavailable; see duration_budget in the manifest\n"


def _write_success_receipt(
    path: Path,
    *,
    repo_root: Path,
    result: GateResult,
    source_snapshot: TreeSnapshot,
    manifest_path: Path,
    junit_path: Path,
    collection_path: Path,
    selection: dict[str, object] | None = None,
) -> None:
    if result.wrapper_exit_code != 0:
        raise RuntimeError("Cannot issue a success receipt for a failed gate")
    if result.preflight_only or result.preflight_exit_code != 0:
        raise RuntimeError("Cannot issue a success receipt without full preflight")
    if result.pytest_exit_code != 0 or result.junit_totals is None:
        raise RuntimeError("Cannot issue a success receipt without successful pytest")
    if result.collection_totals is None or not collection_path.is_file():
        raise RuntimeError("Cannot issue a success receipt without collection evidence")
    if not result.temp_volume:
        raise RuntimeError("Cannot issue a success receipt without the TEMP volume")
    head_tree = _git_bytes(repo_root, "rev-parse", "HEAD^{tree}").decode().strip()
    index_tree = _git_bytes(repo_root, "write-tree").decode().strip()
    if head_tree != index_tree:
        raise RuntimeError("Cannot issue a success receipt for an uncommitted index")
    payload = {
        "schema_version": 1,
        "label": result.label,
        "finished_at": result.finished_at,
        "status": {
            "wrapper_exit_code": result.wrapper_exit_code,
            "preflight_exit_code": result.preflight_exit_code,
            "pytest_exit_code": result.pytest_exit_code,
            "preflight_only": result.preflight_only,
            "tree_changed": result.tree_changed,
        },
        "tree": {
            "head": source_snapshot.head,
            "head_tree": head_tree,
            "index_tree": index_tree,
            "status_sha256": _status_lines_sha256(repo_root),
            "raw_status_sha256": source_snapshot.status_sha256,
            "staged_diff_sha256": source_snapshot.staged_diff_sha256,
        },
        "manifest": {
            "path": str(manifest_path.relative_to(repo_root)).replace("\\", "/"),
            "sha256": _sha256_file(manifest_path),
        },
        "junit": {
            "path": str(junit_path.relative_to(repo_root)).replace("\\", "/"),
            "sha256": _sha256_file(junit_path),
            "totals": asdict(result.junit_totals),
        },
        "collection": {
            "path": str(collection_path.relative_to(repo_root)).replace("\\", "/"),
            "sha256": _sha256_file(collection_path),
            "totals": asdict(result.collection_totals),
        },
        "run": {"temp_volume": result.temp_volume},
    }
    if selection is not None:
        # AD-1391 S3b (#1968): a selected run's receipt names its kind and has no schema_version, so every reader of
        # schema-1 receipts refuses it (wave-orchestrator.ps1 by name, select_tests.receipt_bytes_problems by schema).
        # It records what was selected and is never full-suite evidence.
        del payload["schema_version"]
        payload["receipt_kind"] = _SELECTED_RECEIPT_KIND
        payload[_SELECTION_KEY] = dict(selection)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _selected_receipt_path(receipt_path: Path) -> Path:
    """AD-1391 S3b (#1968): ``<name>.receipt.json`` becomes ``<name>.selected.receipt.json``, beside it."""
    return receipt_path.with_name(
        receipt_path.name[: -len(_RECEIPT_SUFFIX)] + _SELECTED_RECEIPT_SUFFIX
    )


def _load_selector() -> ModuleType:
    """AD-1391 S3b (#1968): ``select_tests.py`` beside this file, loaded by path once per process.

    It is the selector that ships with this wrapper, as ``_load_gate_timing`` loads its helper. With the default
    ``--repo-root`` (this wrapper's checkout, which a full gate admits only with no staged or unstaged change to a
    tracked file) it is the tested commit's selector.
    """
    name = "_run_test_gate_select_tests"
    path = Path(__file__).resolve().with_name("select_tests.py")
    cached = sys.modules.get(name)
    cached_file = getattr(cached, "__file__", None)
    if cached is not None and cached_file and Path(cached_file).resolve() == path:
        return cached
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"The selector cannot be loaded: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def _read_census(path: Path) -> tuple[tuple[str, ...], tuple[str, ...], str]:
    """AD-1391 S3b (#1968): the census's collected node ids and test files, or ``((), (), why)``.

    The gate plugin writes it from the controller of the ``--collect-only`` run. Anything but a schema-1 record of a
    clean collection, with a non-empty sorted list of unique node ids and at least one file, is no census.
    """
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        return (), (), f"the collection left no readable census: {_safe_exception_text(exc)}"
    if not isinstance(payload, dict):
        return (), (), "the census is not a JSON object"
    version, status = payload.get("schema_version"), payload.get("exitstatus")
    if type(version) is not int or version != 1 or type(status) is not int or status != 0:
        return (), (), (
            "the census is not a schema-1 record of a clean collection: "
            f"schema_version={version!r} exitstatus={status!r}"
        )
    nodes, files = payload.get("collected_nodeids"), payload.get("collected_files")
    if (
        not isinstance(nodes, list)
        or not nodes
        or not all(isinstance(node, str) for node in nodes)
        or nodes != sorted(set(nodes))
    ):
        return (), (), "the census's node ids are not a non-empty sorted list of unique strings"
    if not isinstance(files, list) or not files or not all(isinstance(name, str) for name in files):
        return (), (), "the census lists no collected test file"
    collected = sorted({name.replace("\\", "/").removeprefix("./") for name in files})
    return tuple(nodes), tuple(collected), ""


def _too_wide(selected_files: int, collected_files: int) -> bool:
    """More than ``_SELECTED_FILE_SHARE_PERCENT`` percent of the collected test files, on the counts (no rounding)."""
    return 100 * selected_files > _SELECTED_FILE_SHARE_PERCENT * collected_files


def _fallback(
    record: dict[str, object], reasons: Sequence[str], details: Sequence[str]
) -> SelectionPlan:
    """A fall-back plan: the full suite, with its reasons and details recorded."""
    ordered = tuple(sorted(set(reasons)))
    record.update(reasons=list(ordered), details=list(details))
    return SelectionPlan(selected=False, targets=("tests/",), reasons=ordered, record=record)


def _plan_selection(
    *,
    gate_root: Path,
    census_path: Path,
    targets_path: Path,
    log: TextIO,
    phases: list[PhaseResult],
    base_ref: str,
    map_store: Path | None,
) -> SelectionPlan:
    """AD-1391 S3b (#1968): what a ``--select`` run runs.

    The map is read through its vouch first; without a usable one the run falls back at once, with the selector's
    ``map-missing`` and before any collection. Otherwise a ``--collect-only`` run in the materialized root takes the
    census of the tested tree (phase ``pytest-collect``), the selector relates the change to it, and the run is
    selected only when the selector says ``selected`` with at least one node and the selected files are at most
    ``_SELECTED_FILE_SHARE_PERCENT`` percent of the collected ones. Every other outcome, a fault of the selector, the
    map or the census included, is a fall-back to the full suite. A ``KeyboardInterrupt`` propagates, and a fault of
    the phase machinery itself propagates as any phase's does.
    """
    record: dict[str, object] = {
        "base_ref": base_ref,
        "map_store": None if map_store is None else str(map_store),
        "map": None,
        "map_seconds": None,
        "collect_seconds": None,
        "select_seconds": None,
    }
    seams_dir = gate_root / "docs" / "development" / "seams"
    try:
        selector = _load_selector()
        record.update(
            selector_version=selector.SELECTOR_VERSION, map_version=selector.MAP_VERSION
        )
        store = map_store if map_store is not None else selector.default_map_store(os.environ)
        record["map_store"] = None if store is None else str(store)
        started = time.monotonic()
        if store is None:
            test_map, map_errors, map_path = (
                None,
                ["no test map: LOCALAPPDATA is not set; pass --map-store"],
                None,
            )
        else:
            test_map, map_errors, map_path = selector.load_vouched_map(
                store, now=datetime.now(timezone.utc)
            )
        record["map_seconds"] = round(time.monotonic() - started, 3)
        record["map"] = None if map_path is None else str(map_path)
        if test_map is None:
            result = selector.select(
                repo_root=gate_root,
                test_map=None,
                map_errors=map_errors,
                full_nodes=(),
                seams_dir=seams_dir,
                base_ref=base_ref,
            )
            return _fallback(record, result.reasons, result.details)
    except Exception as exc:
        return _fallback(record, ("selector-error",), (_safe_exception_text(exc),))
    started = time.monotonic()
    exit_code = _execute_phase(
        PhaseSpec(_COLLECT_PHASE, _build_census_command(repo_root=gate_root)),
        cwd=gate_root,
        log=log,
        env=_census_subprocess_env(gate_root, census_path),
        results=phases,
    )
    record["collect_seconds"] = round(time.monotonic() - started, 3)
    if exit_code != 0:
        return _fallback(
            record, ("collection-failed",), (f"the census collection exited {exit_code}",)
        )
    full_nodes, collected_files, census_error = _read_census(census_path)
    if census_error:
        return _fallback(record, ("collection-failed",), (census_error,))
    record.update(
        full_node_count=len(full_nodes),
        full_nodes_sha256=_node_digest(full_nodes),
        collected_file_count=len(collected_files),
    )
    started = time.monotonic()
    try:
        result = selector.select(
            repo_root=gate_root,
            test_map=test_map,
            map_errors=map_errors,
            full_nodes=full_nodes,
            seams_dir=seams_dir,
            base_ref=base_ref,
        )
    except Exception as exc:
        record["select_seconds"] = round(time.monotonic() - started, 3)
        return _fallback(record, ("selector-error",), (_safe_exception_text(exc),))
    record["select_seconds"] = round(time.monotonic() - started, 3)
    record.update(
        diff_base=result.diff_base,
        map_base_commit=result.base_commit,
        changed_paths=list(result.changed_paths),
    )
    if result.verdict != "selected":
        return _fallback(record, result.reasons, result.details)
    targets = tuple(sorted({node.split("::", 1)[0] for node in result.nodes}))
    if not targets:
        return _fallback(record, ("selection-empty",), ("the selector selected no node",))
    if _too_wide(len(targets), len(collected_files)):
        return _fallback(
            record,
            ("selection-too-wide",),
            (
                f"{len(targets)} of {len(collected_files)} collected test files are selected, "
                f"more than {_SELECTED_FILE_SHARE_PERCENT}%",
            ),
        )
    targets_path.write_text("".join(f"{target}\n" for target in targets), encoding="utf-8")
    record.update(
        kind=_SELECTED_RECEIPT_KIND,
        targets=list(targets),
        selected_node_count=len(result.nodes),
        selected_nodes_sha256=_node_digest(result.nodes),
        details=list(result.details),
    )
    return SelectionPlan(selected=True, targets=targets, reasons=(), record=record)


def _run_targets_path(plan: SelectionPlan | None, targets_path: Path) -> Path | None:
    """The targets file the run's plugin reads (``_TARGETS_ENV``): ``targets_path``, which ``_plan_selection`` wrote,
    for a selected run; ``None`` without a plan or for a fall-back, whose run collects all of ``tests/``.

    AD-1391 S3b-R2 (#1968): every run passes ``tests/`` to pytest (``_build_full_command``'s default). A selected run
    passed its files as arguments in one ``@`` file before, and pytest collected the parent directory of each one
    again, outside its collection cache: about one second per file in every worker.
    """
    if plan is None or not plan.selected:
        return None
    return targets_path


def _selection_line(plan: SelectionPlan) -> str:
    """The console line a ``--select`` run prints before its run starts."""
    if plan.selected:
        return (
            f"SELECTION (AD-1391 S3b): {len(plan.targets)} test file(s) selected; a passing run writes a "
            "selected receipt, never full-suite evidence\n"
        )
    reasons = ", ".join(plan.reasons) or "no reason recorded"
    return f"SELECTION (AD-1391 S3b): the full suite (fall-back: {reasons})\n"


def _collection_selection(plan: SelectionPlan | None) -> dict[str, object] | None:
    """The selected run's mark on its collection artefact; ``None`` for a full run."""
    if plan is None or not plan.selected:
        return None
    return {
        "kind": _SELECTED_RECEIPT_KIND,
        "target_count": len(plan.targets),
        "full_node_count": plan.record["full_node_count"],
        "full_nodes_sha256": plan.record["full_nodes_sha256"],
    }


def _installed_versions(distribution: str) -> tuple[str, ...]:
    """AD-1391 S3b-R3 (#1968): the distinct versions this interpreter's ``purelib`` (site-packages, where
    ``_pytest_bootstrap`` requires the gate's pytest to be) records for ``distribution``, sorted; empty when it
    records none. A record is not the import: a ``purelib`` can hold several records of one name (a leftover
    ``dist-info``, an ``egg-info`` beside it), and nothing here says which of them the gate's child imports, so a
    caller reads a version only when exactly one is returned."""
    purelib = sysconfig.get_paths()["purelib"]
    found = importlib.metadata.distributions(name=distribution, path=[purelib])
    return tuple(sorted({record.version for record in found if record.version}))


def _run_collection(collection_dir: Path, *, expected_workers: int) -> dict[str, object]:
    """AD-1391 S3b-R3 (#1968): the ``run_collection`` block of a ``--select`` run's record. Report-only.

    ``pytest`` and ``xdist`` are the version the interpreter's site-packages records for each (``_installed_versions``):
    ``None`` when it records none or more than one, and ``error`` says which.
    ``worker_collection_seconds`` maps each of ``gw0..gw(N-1)`` to its collection time, ``collection_finished`` minus
    ``session_start`` on that worker's monotonic clock (``_gate_timing.collection_seconds``), rounded to milliseconds;
    a worker whose file is missing or invalid, or whose ``timing`` block is absent, rejected or lacks either stamp,
    maps to ``None``. ``error`` is ``None`` when every value is present, and otherwise says what is missing, with the
    loader's own texts. Anything this raises but ``KeyboardInterrupt`` becomes a block whose values are ``None`` and
    whose ``error`` names the exception, so the record never changes the gate's outcome.
    """
    try:
        timing = _load_gate_timing()
        worker_ids = [f"gw{index}" for index in range(expected_workers)]
        load = timing.load_worker_evidence(collection_dir, worker_ids)
        measured = {worker.worker: timing.collection_seconds(worker) for worker in load.workers}
        seconds: dict[str, float | None] = {}
        for worker_id in worker_ids:
            value = measured.get(worker_id)
            seconds[worker_id] = None if value is None else round(value, 3)
        installed = {key: _installed_versions(name) for key, name in _RUN_COLLECTION_DISTRIBUTIONS}
        versions = {key: (found[0] if len(found) == 1 else None) for key, found in installed.items()}
        problems = [*load.errors, *load.warnings]
        missing = [worker_id for worker_id, value in seconds.items() if value is None]
        if missing:
            problems.insert(0, "no collection seconds for " + ", ".join(missing))
        for key, name in _RUN_COLLECTION_DISTRIBUTIONS:
            if not installed[key]:
                problems.append(f"no {name} distribution in this interpreter's site-packages")
            elif len(installed[key]) > 1:
                several = ", ".join(installed[key])
                problems.append(f"{name} has several versions in this interpreter's site-packages: {several}")
        block: dict[str, object] = {
            **versions,
            "worker_collection_seconds": seconds,
            "error": "; ".join(problems)[:_DURATION_BUDGET_ERROR_LIMIT] if problems else None,
        }
        return json.loads(json.dumps(block, allow_nan=False))
    except KeyboardInterrupt:
        raise
    except BaseException as exc:  # report-only work must not replace the gate's outcome
        return {
            "pytest": None,
            "xdist": None,
            "worker_collection_seconds": None,
            "error": _safe_exception_text(exc),
        }


def _plan_with_run_collection(
    plan: SelectionPlan,
    *,
    collection_dir: Path,
    collection_totals: CollectionTotals | None,
    expected_workers: int,
) -> SelectionPlan:
    """AD-1391 S3b-R3 (#1968): ``plan`` with its record's ``run_collection`` set: ``_run_collection``'s block, read
    from the gw0..gwN-1 files the proof accepted, or ``None`` when the proof did not pass (``collection_totals`` is
    ``None``). Report-only and called after the gate's clock stops, as the duration budget is: anything this raises
    but ``KeyboardInterrupt`` leaves ``plan`` as it was, so a fault in the report never costs the run its manifest or
    its receipt."""
    try:
        block = (
            None
            if collection_totals is None
            else _run_collection(collection_dir, expected_workers=expected_workers)
        )
        return replace(plan, record={**plan.record, _RUN_COLLECTION_KEY: block})
    except KeyboardInterrupt:
        raise
    except BaseException:  # report-only work must not replace the gate's outcome
        return plan


def _execute_phase(
    spec: PhaseSpec,
    *,
    cwd: Path,
    log: TextIO,
    env: dict[str, str],
    results: list[PhaseResult],
) -> int:
    started = time.monotonic()
    try:
        exit_code = _run_streaming_command(
            spec.command,
            cwd=cwd,
            log=log,
            env=env,
            supervisor=cwd / "scripts" / "_gate_process_supervisor.py",
        )
    except KeyboardInterrupt:
        results.append(
            PhaseResult(
                name=spec.name,
                command=spec.command,
                elapsed_seconds=round(time.monotonic() - started, 3),
                exit_code=130,
            )
        )
        raise
    except Exception:
        results.append(
            PhaseResult(
                name=spec.name,
                command=spec.command,
                elapsed_seconds=round(time.monotonic() - started, 3),
                exit_code=5,
            )
        )
        raise
    results.append(
        PhaseResult(
            name=spec.name,
            command=spec.command,
            elapsed_seconds=round(time.monotonic() - started, 3),
            exit_code=exit_code,
        )
    )
    return exit_code


# AD-1391 P2a (#1968): the nightly bisect runs the failing test files outside the wrapper, under the
# wrapper's own rules. These public names stand over the private ones, so a test that patches a
# private name governs both, and no caller reaches a private name across the module boundary.
PYTEST_CONFIG_OVERRIDES: tuple[str, ...] = _PYTEST_CONFIG_OVERRIDES


def subprocess_env(repo_root: Path) -> dict[str, str]:
    """The environment the wrapper gives a command in ``repo_root``: its ``src`` on ``PYTHONPATH``,
    pytest's control variables and ``PYTHONHOME`` removed, bytecode and the user site off."""
    return _subprocess_env(repo_root)


def running_pytest_processes() -> list[str]:
    """The admission check's census: every pytest process on the host but this one."""
    return _running_pytest_processes()


def temp_volume() -> str:
    """BF-1006: the volume of the TEMP directory a child process inherits."""
    return _volume_of(tempfile.gettempdir())


def terminate_process_tree(process: subprocess.Popen[Any]) -> None:
    """End ``process`` and every descendant, as the wrapper ends its own commands."""
    _terminate_process_tree(process)


def _parse_args(arguments: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="gate")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).parents[1])
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument(
        "--dist", choices=("loadfile", "loadscope", "worksteal"), default="loadfile"
    )
    parser.add_argument(
        "--serial-process-timing",
        action="store_true",
        help=(
            "AD-1391 S3a: deselect the process_timing tests from the parallel run and run them "
            "afterwards on one worker (off by default; the AD-1391 nightly passes it)"
        ),
    )
    parser.add_argument(
        "--select",
        action="store_true",
        help=(
            "AD-1391 S3b: run only the test files scripts/select_tests.py relates to the change, or the full "
            "suite when it cannot (off by default); a selected run writes <name>.selected.receipt.json, which is "
            "never full-suite evidence"
        ),
    )
    parser.add_argument(
        "--map-store",
        type=Path,
        help="with --select: the vouched test-map store (default %%LOCALAPPDATA%%/ProbOS-gate/maps)",
    )
    parser.add_argument(
        "--base-ref",
        help=(
            "with --select: the change starts at git merge-base HEAD REF "
            f"(default {_DEFAULT_BASE_REF}); the gate does not fetch"
        ),
    )
    return parser.parse_args(arguments)


def main(arguments: Sequence[str] | None = None) -> int:
    args = _parse_args(arguments)
    repo_root = args.repo_root.resolve()
    if args.workers < 1:
        raise SystemExit("--workers must be at least 1")
    if not (repo_root / ".git").exists():
        raise SystemExit(f"Not a Git worktree: {repo_root}")
    if args.receipt and args.preflight_only:
        raise SystemExit("--receipt requires a full gate, not --preflight-only")
    if args.select and args.preflight_only:
        raise SystemExit("--select requires a full gate, not --preflight-only")
    if args.select and args.serial_process_timing:
        # AD-1391 S3b-R1 (#1968): marked-only targets would leave the parallel run nothing to collect (pytest exit 5).
        # The combination is refused, so that path cannot be reached.
        raise SystemExit("--select cannot be combined with --serial-process-timing")
    if not args.select and (args.map_store is not None or args.base_ref is not None):
        raise SystemExit("--map-store and --base-ref require --select")

    label = _slugify_label(args.label)
    head = _git_bytes(repo_root, "rev-parse", "--short=12", "HEAD").decode().strip()
    log_path, junit_path, manifest_path = _artifact_paths(
        repo_root, label=label, head=head
    )
    collection_dir = junit_path.with_suffix(".collection-workers")
    collection_path = junit_path.with_suffix(".collection.json")
    worker_exit_log_path = junit_path.with_suffix(".workers.jsonl")
    failures_path = collection_dir.with_suffix(_FAILURES_SUFFIX)
    # AD-1391 S3b (#1968): a --select run's census and targets. The stem holds a dot, so the names are built with
    # with_name. The census ends in .collection.json, which every manifest reader skips.
    census_path = junit_path.with_name(f"{junit_path.stem}-census.collection.json")
    targets_path = junit_path.with_name(f"{junit_path.stem}-targets.txt")
    # BF-1006 (#1870): the pytest child inherits this process's TEMP, TMP and TMPDIR (_subprocess_env),
    # so its temporary files land on this volume.
    temp_volume = _volume_of(tempfile.gettempdir())
    receipt_path: Path | None = None
    if args.receipt:
        receipt_path = (
            args.receipt.resolve()
            if args.receipt.is_absolute()
            else (repo_root / args.receipt).resolve()
        )
        receipt_root = (repo_root / "logs" / "gates").resolve()
        if not receipt_path.is_relative_to(receipt_root):
            raise SystemExit("--receipt must be inside the repository logs/gates directory")
        if receipt_path.exists():
            raise SystemExit(f"Success receipt already exists: {receipt_path}")
        if args.select:
            if not receipt_path.name.endswith(_RECEIPT_SUFFIX) or receipt_path.name.endswith(
                _SELECTED_RECEIPT_SUFFIX
            ):
                raise SystemExit(
                    f"--select requires a --receipt named <name>{_RECEIPT_SUFFIX}, "
                    f"not <name>{_SELECTED_RECEIPT_SUFFIX}"
                )
            if _selected_receipt_path(receipt_path).exists():
                raise SystemExit(
                    f"Selected receipt already exists: {_selected_receipt_path(receipt_path)}"
                )
    lock_path = _gate_lock_path(repo_root)

    started_at = _utc_now()
    started = time.monotonic()
    wrapper_exit_code = 5
    preflight_exit_code: int | None = None
    pytest_exit_code: int | None = None
    interrupted = False
    error = ""
    tree_changed = False
    snapshot_before: TreeSnapshot | None = None
    snapshot_after: TreeSnapshot | None = None
    source_snapshot_before: TreeSnapshot | None = None
    source_snapshot_after: TreeSnapshot | None = None
    full_command: list[str] | None = None
    phases: list[PhaseResult] = []
    sanitized_pytest_environment = sorted(
        name for name in _PYTEST_CONTROL_ENV if name in os.environ
    )
    junit_totals: JUnitTotals | None = None
    collection_totals: CollectionTotals | None = None
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    serial_pass: dict[str, object] | None = None
    serial_evidence: SerialEvidence | None = None
    serial_error = ""
    selection_plan: SelectionPlan | None = None

    try:
        with log_path.open("x", encoding="utf-8") as log, GateLock(lock_path):
            first_snapshot = _snapshot_tree(repo_root)
            worktree_errors = _blocking_worktree_errors(repo_root)
            if not args.preflight_only:
                committed_tree_error = _committed_tree_error(repo_root)
                if committed_tree_error:
                    worktree_errors.append(committed_tree_error)
            running_pytest = _running_pytest_processes()
            if running_pytest:
                worktree_errors.append(
                    "Another pytest process is already running; wait for it to finish: "
                    + " | ".join(running_pytest[:4])
                )
            checked_snapshot = _snapshot_tree(repo_root)
            if checked_snapshot != first_snapshot:
                tree_changed = True
                worktree_errors.append(
                    "HEAD, index, or worktree changed during gate admission checks."
                )
            # AD-1391 S7 (#1968): once per run, after the admission checks and before the preflight commands. It
            # reads the host only and changes no admission result.
            host_token_line = _host_token_line()
            _write_console(host_token_line)
            log.write(host_token_line)
            if worktree_errors:
                error = " | ".join(worktree_errors)
                for worktree_error in worktree_errors:
                    message = f"PREFLIGHT FAIL: {worktree_error}\n"
                    _write_console(message)
                    log.write(message)
                wrapper_exit_code = 3 if tree_changed else 2
            else:
                source_snapshot_before = checked_snapshot
                with _materialized_gate_tree(
                    repo_root, source_snapshot_before
                ) as gate_root:
                    snapshot_before = _snapshot_tree(gate_root)
                    tested_tree = _tested_tree(gate_root)
                    env = _subprocess_env(gate_root)
                    try:
                        for spec in _preflight_specs(gate_root):
                            phase_exit_code = _execute_phase(
                                spec,
                                cwd=gate_root,
                                log=log,
                                env=env,
                                results=phases,
                            )
                            if phase_exit_code != 0:
                                preflight_exit_code = phase_exit_code
                                _write_console(
                                    "PREFLIGHT FAIL: command exited "
                                    f"{phase_exit_code}; full gate not run.\n"
                                )
                                break
                        else:
                            preflight_exit_code = 0

                        wrapper_exit_code = preflight_exit_code
                        post_preflight_snapshot = _snapshot_tree(gate_root)
                        if post_preflight_snapshot != snapshot_before:
                            tree_changed = True
                            snapshot_after = post_preflight_snapshot
                            wrapper_exit_code = 3
                            _write_console(
                                "GATE INVALID: preflight changed the materialized "
                                "gate tree; full gate not run.\n"
                            )
                        elif preflight_exit_code == 0 and not args.preflight_only:
                            if args.select:
                                # AD-1391 S3b (#1968): decided before the run. A run that cannot be selected runs
                                # the full suite, exactly as a run without --select does.
                                selection_plan = _plan_selection(
                                    gate_root=gate_root,
                                    census_path=census_path,
                                    targets_path=targets_path,
                                    log=log,
                                    phases=phases,
                                    base_ref=args.base_ref or _DEFAULT_BASE_REF,
                                    map_store=args.map_store,
                                )
                                _write_console(_selection_line(selection_plan))
                            collection_dir.mkdir(parents=True, exist_ok=False)
                            full_command = _build_full_command(
                                repo_root=gate_root,
                                junit_path=junit_path,
                                workers=args.workers,
                                distribution=args.dist,
                                marker_expression=(
                                    f"not {_SERIAL_MARKER}"
                                    if args.serial_process_timing
                                    else None
                                ),
                            )
                            pytest_exit_code = _execute_phase(
                                PhaseSpec("pytest-full", full_command),
                                cwd=gate_root,
                                log=log,
                                env=_pytest_subprocess_env(
                                    gate_root,
                                    collection_dir,
                                    worker_exit_log=worker_exit_log_path,
                                    targets_path=_run_targets_path(selection_plan, targets_path),
                                ),
                                results=phases,
                            )
                            wrapper_exit_code = pytest_exit_code
                            # AD-1391 S3a (#1968): without --serial-process-timing the marked nodes ran in
                            # the parallel run, as before, and are only recorded. With it they run on one
                            # worker once the parallel run has passed; a red parallel run leaves them unrun,
                            # so the JUnit census of that (already red) run does not require their files.
                            serial_marked = _routing_marked_nodeids(collection_dir)
                            serial_files = sorted(
                                {node.split("::", 1)[0] for node in serial_marked}
                            )
                            unrun_marked_files: set[str] = set()
                            if not args.serial_process_timing:
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_NOT_REQUESTED,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                    failed_nodeids=[],
                                )
                                serial_error = _stray_serial_evidence(junit_path)
                            elif pytest_exit_code == 0 and junit_path.exists():
                                # A serial pass that raises (an interruption, a fault) leaves this block, and its
                                # controller records are removed best-effort: the parallel run's alone are not the
                                # run's.
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_INCOMPLETE,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                )
                                try:
                                    (
                                        serial_pass,
                                        serial_evidence,
                                        serial_exit_code,
                                        serial_error,
                                    ) = _run_serial_pass(
                                        marked=serial_marked,
                                        repo_root=repo_root,
                                        gate_root=gate_root,
                                        log=log,
                                        junit_path=junit_path,
                                        collection_dir=collection_dir,
                                        distribution=args.dist,
                                        phases=phases,
                                    )
                                except BaseException:
                                    _discard_controller_records(collection_dir)
                                    raise
                                if serial_exit_code is not None:
                                    pytest_exit_code = serial_exit_code
                                    wrapper_exit_code = serial_exit_code
                            else:
                                unrun_marked_files = set(serial_files)
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_PARALLEL_FAILED,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                )
                            failed_nodeids = _read_failed_nodeids(failures_path)
                            if junit_path.exists():
                                try:
                                    junit_totals = _parse_junit(
                                        junit_path,
                                        required_test_files=_required_test_files(
                                            gate_root, selection_plan
                                        )
                                        - unrun_marked_files,
                                    )
                                except RuntimeError as exc:
                                    error = str(exc)
                                    if pytest_exit_code == 0:
                                        wrapper_exit_code = 5
                            elif pytest_exit_code == 0:
                                error = (
                                    "pytest exited 0 without creating its unique "
                                    "JUnit report"
                                )
                                wrapper_exit_code = 5
                            if (
                                pytest_exit_code == 0
                                and junit_totals is not None
                                and (
                                    junit_totals.failures > 0
                                    or junit_totals.errors > 0
                                )
                            ):
                                error = (
                                    "pytest exited 0 but JUnit reports failures or "
                                    "errors"
                                )
                                wrapper_exit_code = 5
                            if pytest_exit_code == 0 and junit_totals is not None:
                                try:
                                    collection_totals = (
                                        _validate_collection_manifests(
                                            collection_dir,
                                            collection_path,
                                            expected_workers=args.workers,
                                            required_test_files=(
                                                _required_test_files(gate_root, selection_plan)
                                            ),
                                            junit_totals=junit_totals,
                                            worker_exit_log=worker_exit_log_path,
                                            serial=serial_evidence,
                                            serial_process_timing=args.serial_process_timing,
                                            selection=_collection_selection(selection_plan),
                                            selected_targets=(
                                                selection_plan.targets
                                                if selection_plan is not None and selection_plan.selected
                                                else None
                                            ),
                                        )
                                    )
                                except RuntimeError as exc:
                                    error = str(exc)
                                    wrapper_exit_code = 5
                            if serial_error:
                                error = f"{error} | {serial_error}" if error else serial_error
                                if wrapper_exit_code == 0:
                                    wrapper_exit_code = 5
                    finally:
                        snapshot_after = _snapshot_tree(gate_root)
                        materialized_tree_changed = snapshot_after != snapshot_before
                        tree_changed = tree_changed or materialized_tree_changed
                        if materialized_tree_changed:
                            changed_paths = _git_bytes(
                                gate_root,
                                "status",
                                "--short",
                                "--untracked-files=all",
                            ).decode("utf-8", errors="replace").strip()
                            _write_console(
                                "GATE INVALID: materialized HEAD, index, or worktree "
                                "changed while validation ran: "
                                f"{changed_paths or '<status unavailable>'}\n"
                            )
                            wrapper_exit_code = 3

                source_snapshot_after = _snapshot_tree(repo_root)
                if source_snapshot_after != source_snapshot_before:
                    tree_changed = True
                    wrapper_exit_code = 3
                    _write_console(
                        "GATE INVALID: source HEAD, index, or worktree changed while "
                        "the materialized validation ran.\n"
                    )
    except RuntimeError as exc:
        if snapshot_before is not None:
            if phases and phases[-1].name in _PYTEST_PHASES:
                pytest_exit_code = phases[-1].exit_code
            elif preflight_exit_code is None:
                preflight_exit_code = phases[-1].exit_code if phases else 5
            _write_console(f"GATE ERROR: {_exception_text(exc)}\n")
            wrapper_exit_code = 5
        else:
            _write_console(f"GATE REFUSED: {_exception_text(exc)}\n")
            wrapper_exit_code = 4
        error = _exception_text(exc)
    except KeyboardInterrupt:
        if phases:
            if phases[-1].name in _PYTEST_PHASES:
                pytest_exit_code = phases[-1].exit_code
            elif preflight_exit_code is None:
                preflight_exit_code = phases[-1].exit_code
        interrupted = True
        wrapper_exit_code = 130
        error = "Interrupted"
        _write_console("GATE INTERRUPTED: validation did not complete.\n")
    except Exception as exc:
        if phases:
            if phases[-1].name in _PYTEST_PHASES:
                pytest_exit_code = phases[-1].exit_code
            elif preflight_exit_code is None:
                preflight_exit_code = phases[-1].exit_code
        wrapper_exit_code = 5
        error = f"{type(exc).__name__}: {_exception_text(exc)}"
        _write_console(f"GATE ERROR: {error}\n")
    finally:
        if source_snapshot_before is not None:
            try:
                source_snapshot_after = _snapshot_tree(repo_root)
                source_tree_changed = source_snapshot_after != source_snapshot_before
                tree_changed = tree_changed or source_tree_changed
                if source_tree_changed and wrapper_exit_code == 0:
                    wrapper_exit_code = 3
            except Exception as exc:
                if not error:
                    error = f"Unable to capture final source tree snapshot: {exc}"
                if wrapper_exit_code == 0:
                    wrapper_exit_code = 5
        finished_at = _utc_now()
        elapsed_seconds = round(time.monotonic() - started, 3)
        # Advisory work comes after the gate's own clock stops, so it never counts
        # towards the recorded gate time.
        duration_budget, duration_budget_skipped = _duration_budget_outcome(
            preflight_only=bool(args.preflight_only),
            junit_path=junit_path,
            collection_dir=collection_dir,
            collection_totals=collection_totals,
            expected_workers=args.workers,
        )
        if selection_plan is not None:
            # AD-1391 S3b-R3 (#1968): the --select run's record gains its run's collection record.
            selection_plan = _plan_with_run_collection(
                selection_plan,
                collection_dir=collection_dir,
                collection_totals=collection_totals,
                expected_workers=args.workers,
            )
        flake_listed = _flake_listed(repo_root, failed_nodeids)
        log_text = (
            log_path.read_text(encoding="utf-8", errors="replace")
            if log_path.exists()
            else ""
        )
        result = GateResult(
            label=label,
            started_at=started_at,
            finished_at=finished_at,
            elapsed_seconds=elapsed_seconds,
            wrapper_exit_code=wrapper_exit_code,
            preflight_exit_code=preflight_exit_code,
            pytest_exit_code=pytest_exit_code,
            preflight_only=bool(args.preflight_only),
            interrupted=interrupted,
            error=error,
            tree_changed=tree_changed,
            snapshot_before=snapshot_before,
            snapshot_after=snapshot_after,
            command=full_command,
            phases=phases,
            sanitized_pytest_environment=sanitized_pytest_environment,
            summary=_gate_summary(log_text),
            log_path=str(log_path.relative_to(repo_root)),
            junit_path=(
                str(junit_path.relative_to(repo_root)) if junit_path.exists() else None
            ),
            junit_totals=junit_totals,
            collection_path=(
                str(collection_path.relative_to(repo_root))
                if collection_path.exists()
                else None
            ),
            collection_totals=collection_totals,
            duration_budget=duration_budget,
            duration_budget_skipped=duration_budget_skipped,
            temp_volume=temp_volume,
            worker_exit_log_path=(
                str(worker_exit_log_path.relative_to(repo_root))
                if worker_exit_log_path.exists()
                else None
            ),
            tested_tree=tested_tree,
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
            serial_pass=serial_pass,
        )
        manifest_extra = (
            selection_plan.manifest_keys() if selection_plan is not None else None
        )
        _write_manifest(manifest_path, result, manifest_extra)
        if receipt_path is not None and wrapper_exit_code == 0:
            # AD-1391 S3b (#1968): a selected run's receipt has its own name and kind; a fall-back's is today's.
            selected_record = (
                selection_plan.record
                if selection_plan is not None and selection_plan.selected
                else None
            )
            written_path = (
                receipt_path
                if selected_record is None
                else _selected_receipt_path(receipt_path)
            )
            try:
                if source_snapshot_before is None:
                    raise RuntimeError("Successful gate has no admitted source snapshot")
                _write_success_receipt(
                    written_path,
                    repo_root=repo_root,
                    result=result,
                    source_snapshot=source_snapshot_before,
                    manifest_path=manifest_path,
                    junit_path=junit_path,
                    collection_path=collection_path,
                    selection=selected_record,
                )
            except Exception as exc:
                written_path.unlink(missing_ok=True)
                wrapper_exit_code = 5
                receipt_error = f"Unable to write success receipt: {_exception_text(exc)}"
                error = f"{error} | {receipt_error}" if error else receipt_error
                result = replace(
                    result,
                    wrapper_exit_code=wrapper_exit_code,
                    error=error,
                )
                _write_manifest(manifest_path, result, manifest_extra)
                _write_console(f"GATE ERROR: {receipt_error}\n")
            if selected_record is not None and wrapper_exit_code == 0:
                _write_console(
                    "SELECTED RECEIPT (AD-1391 S3b; never full-suite evidence): "
                    f"{written_path.relative_to(repo_root)}\n"
                )
        flake_line = _flake_line(
            pytest_ran=pytest_exit_code is not None,
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
        )
        if flake_line is not None:
            _write_console(flake_line)
        if duration_budget is not None:
            _write_console(_duration_budget_line(duration_budget))
        if serial_pass is not None and serial_pass.get("ran"):
            _write_console(_serial_pass_line(serial_pass))
        _write_console(
            f"Gate exit={wrapper_exit_code} preflight={preflight_exit_code} "
            f"pytest={pytest_exit_code} elapsed={elapsed_seconds:.1f}s "
            f"log={log_path.relative_to(repo_root)} "
            f"manifest={manifest_path.relative_to(repo_root)}\n"
        )
    return wrapper_exit_code


if __name__ == "__main__":
    raise SystemExit(main())