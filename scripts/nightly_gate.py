"""AD-1391 S4b (#1968): the nightly full gate's run stage.

Once a night (the Captain's scheduled task, through AD-1391 S4c's launcher) or on demand
(``--now``), this script runs the canonical gate wrapper, unselected and with
``--serial-process-timing``, on the commit checked out in the nightly worktree, and records the
night through ``scripts/nightly_status.py``:

* When main has not moved since the newest green night, and no red night came after it, the night
  re-vouches that night's archived receipt instead of running the gate.
* Otherwise it probes the gate lock at once and then every 60 s until the deadline. When a probe
  finds the lock free it spawns the wrapper, which takes the lock itself. A run the wrapper refuses
  because the lock was held or another pytest was running is busy, and polling goes on. A night
  with no admitted run before the deadline is ``skipped``.
* A green night archives the receipt, manifest, JUnit report and collection artefact under
  ``<state root>/<YYYY-MM-DD>/`` and calls the map hook (AD-1391 S2b's capture,
  ``scripts/testmap_store.py``).
* The record is appended to the ledger, then written to ``status.json``, while ``nightly.lock`` is
  held, so two nightlies never write the record at once.

AD-1391 S4c: the default stage, ``launch``, comes first. Holding ``launch.lock``, it fetches
``origin main`` in the main repository, checks that commit out detached in the nightly worktree
(creating the worktree when it is missing, refusing the main checkout itself and one that has
changes or is not the repository's), and re-runs this script from the worktree with
``--stage run``, so every night runs main's own copy of the nightly. A refusal is recorded as an
error night.

AD-1391 P2a: after a red night is recorded, the run stage runs its bisect (``run_bisect``). In its
own worktree beside the nightly's, created at the red commit and removed at the end, it asks
commits on main's first-parent line between the last green night and the red one whether the red
night's failing tests fail there, running their files serially, one run at a time under the gate
lock while no other pytest runs, and appends what it found to ``bisect-ledger.jsonl``
(``nightly_status.py``). The search itself is ``nightly_bisect.py``; ``--stage bisect`` runs one by
hand. The bisect never changes the night's record or the stage's exit code.

The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
``NightlyRunner``, and ``SystemRunner`` is the only implementation that spawns anything; the
archive, the record, the nightly's lock files and the log are file operations under the state root.
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which may have
no console, so it never prints: it logs to ``<state root>/nightly-gate.log``. The wrapper, and
pytest in each pass of the test map capture, run under ``--python``, by default ``python.exe``
beside it (``default_python``; BF-1045).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Protocol

_SCRIPTS = Path(__file__).resolve().parent


def _load(name: str, path: Path) -> ModuleType:
    """A sibling script, loaded by path under a private name (``scripts/`` is not a package)."""
    loaded = sys.modules.get(name)
    if loaded is not None:
        return loaded
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


ns = _load("_nightly_gate_status", _SCRIPTS / "nightly_status.py")
#: AD-1391 P2a: the bisect's search, pure functions.
nb = _load("_nightly_gate_bisect", _SCRIPTS / "nightly_bisect.py")


def _gate_module() -> ModuleType:
    """``run_test_gate.py``, for ``GateLock``; loaded on first use."""
    return _load("_nightly_gate_run_test_gate", _SCRIPTS / "run_test_gate.py")


LOG = logging.getLogger("probos.nightly_gate")

POLL_SECONDS = 60.0
#: The longest a night waits for the gate lock. ``--now`` waits this long, and so does a scheduled
#: start that comes late (the machine slept through 01:00), whatever ``--deadline`` says.
MAX_WAIT = timedelta(hours=4)
DEFAULT_DEADLINE = "05:00"
DEFAULT_WORKTREE = Path(r"D:\ProbOS-worktrees\nightly")
NIGHTLY_LOCK_NAME = "nightly.lock"
LOG_NAME = "nightly-gate.log"
#: AD-1391 S4c: the launcher's own lock (the run stage it starts takes ``nightly.lock``), and the
#: file that takes the run stage's console, where a crash's traceback lands.
LAUNCH_LOCK_NAME = "launch.lock"
LAUNCH_LOG_NAME = "nightly-launch.log"
DEFAULT_REPO = Path(r"D:\ProbOS")
#: The wrapper's gate lock, in the git common directory every worktree of the repository shares.
GATE_LOCK_NAME = "probos-test-gate.lock"
#: ``serial_pass.reason`` when the wrapper ran without ``--serial-process-timing``.
SERIAL_NOT_REQUESTED = "not requested"
#: Git words the nightly never sends; ``SystemRunner.git`` refuses them before spawning.
FORBIDDEN_GIT_WORDS: frozenset[str] = frozenset({"push", "remote", "credential", "config"})
EXIT_RECORDED = 0
EXIT_USAGE = 2
EXIT_ALREADY_RUNNING = 4
EXIT_RECORD_FAILED = 6
_OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
#: AD-1391 P2a: the bisect starts no run after the earlier of ``BISECT_BUDGET`` after it begins and
#: ``NIGHT_LIMIT`` after its night began (inside the ExecutionTimeLimit the task
#: is registered with, docs/development/nightly-gate.md). A run is ended at ``BISECT_RUN_TIMEOUT``
#: or at that deadline, and none starts with less than ``BISECT_MIN_RUN_SECONDS`` left.
BISECT_BUDGET = timedelta(hours=2)
NIGHT_LIMIT = timedelta(hours=5, minutes=30)
BISECT_RUN_TIMEOUT = 1200.0
BISECT_MIN_RUN_SECONDS = 60.0
#: The bisect's own lock beside the record (two bisects never run at once), and the console file
#: in each bisect's archive directory.
BISECT_LOCK_NAME = "bisect.lock"
BISECT_LOG_NAME = "bisect.log"


class NightlyRunner(Protocol):
    """The processes a night spawns, its gate-lock probe and its clock.

    ``SystemRunner`` is the only implementation that spawns.
    """

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        """``git`` in ``cwd``: its standard output; ``RuntimeError`` on a nonzero exit."""
        ...

    def gate_lock_free(self, lock_path: Path) -> bool:
        """True when the gate lock could be taken (it is released at once)."""
        ...

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        """Run the wrapper's ``argv`` in ``cwd``, its output appended to ``log``: its exit code."""
        ...

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        """Run ``script`` with this interpreter and ``args``, output appended to ``log``; wait."""
        ...

    def now(self) -> datetime:
        """The local time, with its zone."""
        ...

    def sleep(self, seconds: float) -> None:
        """Wait."""
        ...

    def gate_lock(self, lock_path: Path) -> contextlib.AbstractContextManager[Any]:
        """AD-1391 P2a: the gate lock, held for a ``with`` block; ``RuntimeError`` on entry when held."""
        ...

    def pytest_processes(self) -> list[str]:
        """AD-1391 P2a: the other pytest processes on the host (the wrapper's admission census)."""
        ...

    def run_pytest(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str], log: Path, timeout: float
    ) -> int | None:
        """AD-1391 P2a: run ``argv`` in ``cwd`` with ``env``, output appended to ``log``: its exit
        code, or None when it ran past ``timeout`` seconds (its process tree is then ended)."""
        ...


class MapHook(Protocol):
    """What the nightly does with the test map; AD-1391 S2 supplies the capture."""

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        """After a green run, holding no gate lock: a ``MapOutcome``."""
        ...

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        """On a re-vouch night: a ``MapOutcome``."""
        ...


class NoMapHook:
    """A hook that captures nothing: every night records ``not-built`` (tests)."""

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        return ns.NOT_BUILT

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        return ns.NOT_BUILT


def default_map_hook(python: Path | str | None = None) -> MapHook:
    """The hook the nightly calls: AD-1391 S2b's capture (``scripts/testmap_store.py``).

    It captures in this script's own checkout, which the launcher put on the night's commit,
    and refuses any other commit. Its outcomes are this module's ``MapOutcome`` class.
    BF-1045: ``python`` is the interpreter the capture's passes run pytest under; the run stage
    passes ``NightOptions.python``, the wrapper's. ``None`` leaves the capture's default.
    """
    store = _load("_nightly_gate_map_store", _SCRIPTS / "testmap_store.py")
    return store.CaptureHook(
        repo_root=_SCRIPTS.parent,
        store=store.default_store(os.environ),
        outcome=ns.MapOutcome,
        lock_factory=_gate_module().GateLock,
        python=python,
    )


def refuse_unsafe_git(args: Sequence[str]) -> None:
    """Raise ``ValueError`` for a git command the nightly must never run (it never pushes)."""
    unsafe = sorted(FORBIDDEN_GIT_WORDS.intersection(args))
    if unsafe:
        raise ValueError(f"the nightly never runs git {', '.join(unsafe)}")


class SystemRunner:
    """The only runner that spawns anything: git and the gate wrapper."""

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        refuse_unsafe_git(args)
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            creationflags=_NO_WINDOW,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)} exited {completed.returncode}: "
                f"{completed.stderr.strip()[:500]}"
            )
        return completed.stdout

    def gate_lock_free(self, lock_path: Path) -> bool:
        try:
            with _gate_module().GateLock(lock_path):
                return True
        except RuntimeError as exc:
            LOG.info("the gate lock is held: %s", exc)
            return False

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("ab") as handle:
            completed = subprocess.run(
                list(argv),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                check=False,
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def reexec(self, script: Path, args: Sequence[str], log: Path) -> int:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("ab") as handle:
            completed = subprocess.run(
                [sys.executable, str(script), *args],
                cwd=script.parent.parent,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                check=False,
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def now(self) -> datetime:
        return datetime.now().astimezone()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def gate_lock(self, lock_path: Path) -> contextlib.AbstractContextManager[Any]:
        return _gate_module().GateLock(lock_path)

    def pytest_processes(self) -> list[str]:
        return _gate_module().running_pytest_processes()

    def run_pytest(
        self, argv: Sequence[str], cwd: Path, env: Mapping[str, str], log: Path, timeout: float
    ) -> int | None:
        log.parent.mkdir(parents=True, exist_ok=True)
        group: dict[str, Any] = {}
        if os.name == "nt":
            group["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | _NO_WINDOW
        else:
            group["start_new_session"] = True
        with log.open("ab") as handle:
            process = subprocess.Popen(
                list(argv),
                cwd=cwd,
                env=dict(env),
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                **group,
            )
            try:
                return process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                _gate_module().terminate_process_tree(process)
                return None


def default_python(executable: str) -> Path:
    """The interpreter that runs the wrapper: ``python.exe`` beside ``pythonw.exe``.

    ``pythonw.exe`` may have no console, and the wrapper writes to its console, so the nightly runs
    the sibling ``python.exe`` with its output sent to a log file.
    """
    path = Path(executable)
    return path.with_name("python.exe") if path.name.lower() == "pythonw.exe" else path


def wrapper_command(
    python: Path, worktree: Path, run_id: str, workers: int | None = None
) -> list[str]:
    """The one place the nightly's gate command is built: full, serial pass on.

    ``workers`` None passes no ``--workers``, so the wrapper's default applies. A count is passed
    on as ``--workers N``: the Gate workers standing order's lower count for a host whose commit
    charge is high before the gate, with its measured reason recorded by whoever chose it.
    """
    label = f"nightly-{run_id}"
    command = [
        str(python),
        str(worktree / "scripts" / "run_test_gate.py"),
        "--serial-process-timing",
        "--label",
        label,
        "--receipt",
        f"logs/gates/{label}.receipt.json",
    ]
    if workers is not None:
        command += ["--workers", str(workers)]
    return command


def manifest_pattern(label: str) -> re.Pattern[str]:
    """A gate manifest's name for ``label``: ``<UTC stamp>-<label>-<head>-p<pid>-<nonce>.json``."""
    return re.compile(
        rf"\d{{8}}T\d{{6}}\.\d{{6}}Z-{re.escape(label)}-[0-9a-f]{{7,40}}-p\d+-[0-9a-f]{{8}}\.json"
    )


def parse_clock(text: str) -> tuple[int, int]:
    """``HH:MM`` as (hour, minute); ``ValueError`` otherwise."""
    match = _CLOCK.fullmatch(text)
    if match is None:
        raise ValueError(f"not a HH:MM clock time: {text!r}")
    return int(match.group(1)), int(match.group(2))


def deadline_for(start: datetime, clock: str | None) -> datetime:
    """When the night stops waiting for the gate lock, in UTC.

    The next ``clock`` after ``start``, but never later than ``start + MAX_WAIT``; ``clock`` None
    (``--now``) is ``start + MAX_WAIT``. The arithmetic is in UTC, so the cap is 4 h of real time
    whatever ``start``'s zone. ``clock`` is read in ``start``'s zone: ``SystemRunner.now()`` has a
    fixed UTC offset, so on the night the clocks go forward ``05:00`` falls at 06:00 by the new
    clock, still within the cap.
    """
    begun = start.astimezone(timezone.utc)
    latest = begun + MAX_WAIT
    if clock is None:
        return latest
    hour, minute = parse_clock(clock)
    candidate = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate.astimezone(timezone.utc) <= begun:
        candidate += timedelta(days=1)
    return min(candidate.astimezone(timezone.utc), latest)


def gate_lock_path(runner: NightlyRunner, worktree: Path) -> Path:
    """The wrapper's gate lock: ``<git common dir>/probos-test-gate.lock``."""
    raw = runner.git(worktree, ["rev-parse", "--git-common-dir"]).strip()
    path = Path(raw)
    if not path.is_absolute():
        path = worktree / path
    return path.resolve() / GATE_LOCK_NAME


def revouch_source(rows: Sequence[Mapping[str, Any]], commit: str) -> Mapping[str, Any] | None:
    """The green row a night on ``commit`` may re-vouch, or None: the gate runs.

    The newest green or red row decides: a green on this commit is the source; a red (on any
    commit) or a green on another commit means the gate runs, so a red night is never re-vouched
    away.
    """
    for row in reversed(rows):
        verdict = row.get("verdict")
        if verdict == "red":
            return None
        if verdict == "green":
            return row if row.get("commit") == commit else None
    return None


def serial_pass_problem(block: object) -> str | None:
    """Why a green manifest's ``serial_pass`` is not the nightly's run; None when it is.

    The nightly always passes ``--serial-process-timing`` (``wrapper_command``), so a green run
    with no block, or one that reads ``not requested``, is not the run the nightly asked for.
    """
    if not isinstance(block, dict) or not isinstance(block.get("ran"), bool):
        return "the green gate's manifest has no serial_pass block"
    if block.get("reason") == SERIAL_NOT_REQUESTED:
        return "the gate ran without --serial-process-timing"
    return None


@dataclass(frozen=True)
class NightOptions:
    """One night's inputs; ``deadline`` is ``HH:MM``, or None for ``--now``; ``workers`` is the
    wrapper's ``--workers``, or None to pass none (the wrapper's default)."""

    state_root: Path
    worktree: Path
    python: Path
    trigger: str
    deadline: str | None
    workers: int | None = None


@dataclass(frozen=True)
class _Night:
    options: NightOptions
    runner: NightlyRunner
    run_id: str
    started: datetime
    previous: Mapping[str, Any] | None


def _seconds(start: datetime, end: datetime) -> float:
    """Elapsed real time: both ends in UTC, so a clock change between them does not count."""
    elapsed = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return round(max(elapsed.total_seconds(), 0.0), 3)


def _is_seconds(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value < float("inf")
    )


def _exit_code(value: object) -> int | None:
    return value if type(value) is int else None


def _node_ids(value: object) -> list[str] | None:
    if isinstance(value, list) and all(isinstance(node, str) for node in value):
        return list(value)
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inside(root: Path, relative: str) -> Path | None:
    """``root / relative`` when it stays inside ``root``; None otherwise."""
    path = (root / relative).resolve()
    return path if path.is_relative_to(root.resolve()) else None


def _begin(options: NightOptions, runner: NightlyRunner) -> _Night:
    """A night starts: its run id is the local start time, and the last record sets both counts."""
    started = runner.now()
    previous, problems = ns.read_status(options.state_root / ns.STATUS_NAME)
    if problems:
        LOG.warning("the last status is unreadable, so both counts restart: %s", "; ".join(problems))
    return _Night(
        options=options,
        runner=runner,
        run_id=started.strftime("%Y%m%d-%H%M%S"),
        started=started,
        previous=previous,
    )


def _archive_dir(night: _Night) -> Path:
    return night.options.state_root / night.started.strftime("%Y-%m-%d")


def _record(night: _Night, verdict: str, **fields: Any) -> ns.NightlyStatus:
    """A ``NightlyStatus`` for ``night``: ``fields`` over the defaults of a night that ran nothing."""
    finished = night.runner.now()
    values: dict[str, Any] = {
        "run_id": night.run_id,
        "trigger": night.options.trigger,
        "verdict": verdict,
        "started_at": night.started.isoformat(),
        "finished_at": finished.isoformat(),
        "duration_seconds": _seconds(night.started, finished),
        "lock_wait_seconds": 0.0,
        "commit": None,
        "tree": None,
        "gate_ran": False,
        "vouched_from": None,
        "label": None,
        "wrapper_exit_code": None,
        "pytest_exit_code": None,
        "gate_seconds": None,
        "failed_nodeids": None,
        "flake_listed": None,
        "receipt": None,
        "receipt_sha256": None,
        "manifest": None,
        "map": ns.NOT_BUILT,
        "consecutive_skipped": ns.next_consecutive_skipped(night.previous, verdict),
        "consecutive_error": ns.next_consecutive_error(night.previous, verdict),
        "error": "",
    }
    values.update(fields)
    return ns.NightlyStatus(**values)


def _from_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """The record's fields a gate manifest supplies, each kept only when it has the record's type."""
    tree = manifest.get("tested_tree")
    seconds = manifest.get("elapsed_seconds")
    return {
        "tree": tree if isinstance(tree, str) and _OBJECT_ID.fullmatch(tree) else None,
        "wrapper_exit_code": _exit_code(manifest.get("wrapper_exit_code")),
        "pytest_exit_code": _exit_code(manifest.get("pytest_exit_code")),
        "gate_seconds": float(seconds) if _is_seconds(seconds) else None,
        "failed_nodeids": _node_ids(manifest.get("failed_nodeids")),
        "flake_listed": _node_ids(manifest.get("flake_listed")),
    }


def _map_outcome(call: Callable[[], Any]) -> Any:
    """The hook's outcome, or a ``map.status = error`` one: a hook never changes the verdict."""
    try:
        outcome = call()
    except Exception as exc:  # log-and-degrade: the receipt is the evidence, the map is not
        LOG.exception("the map hook failed")
        return ns.MapOutcome(status="error", detail=f"{type(exc).__name__}: {exc}")
    if (
        not isinstance(outcome, ns.MapOutcome)
        or outcome.status not in ns.MAP_STATUSES
        or not isinstance(outcome.detail, str)
        or not all(value is None or isinstance(value, str) for value in (outcome.path, outcome.vouched_at))
    ):
        LOG.error("the map hook returned %r", outcome)
        return ns.MapOutcome(status="error", detail="the map hook returned no valid outcome")
    return outcome


def _archive(source: Path, archive_dir: Path, root: Path) -> str:
    """Copy ``source`` into the night's archive: its path under the state root, POSIX-style."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    target = archive_dir / source.name
    shutil.copy2(source, target)
    return target.relative_to(root).as_posix()


def _gate_file(worktree: Path, relative: object) -> Path | None:
    """A file the manifest names, when it is one under the worktree's ``logs/gates``."""
    if not isinstance(relative, str):
        return None
    path = (worktree / relative).resolve()
    gates = (worktree / "logs" / "gates").resolve()
    return path if path.is_relative_to(gates) and path.is_file() else None


def _manifest_names(gates_dir: Path, pattern: re.Pattern[str]) -> set[str]:
    """The names in ``gates_dir`` of the manifests for one label."""
    if not gates_dir.is_dir():
        return set()
    return {path.name for path in gates_dir.iterdir() if pattern.fullmatch(path.name)}


def _read_manifest(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"the gate manifest is not a JSON object: {path.name}")
    return payload


def run_night(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> ns.NightlyStatus:
    """One night's record. A fault in the night is recorded as an error night."""
    night = _begin(options, runner)
    try:
        return _decide(night, hook)
    except Exception as exc:  # log-and-degrade: a fault is an error night, never a missing one
        LOG.exception("night %s failed", night.run_id)
        return _record(night, "error", error=f"{type(exc).__name__}: {exc}")


def _decide(night: _Night, hook: MapHook) -> ns.NightlyStatus:
    options = night.options
    commit = night.runner.git(options.worktree, ["rev-parse", "HEAD"]).strip()
    if not _OBJECT_ID.fullmatch(commit):
        return _record(
            night, "error", error=f"the nightly worktree's HEAD is not a commit: {commit[:80]!r}"
        )
    rows, bad = ns.read_ledger(options.state_root / ns.LEDGER_NAME)
    if bad:
        LOG.warning("the ledger has %d unreadable line(s); they are skipped", bad)
    source = revouch_source(rows, commit)
    if source is not None:
        vouched = _revouch(night, hook, commit, source)
        if vouched is not None:
            return vouched
    return _run_gate(night, hook, commit)


def _revouch(
    night: _Night, hook: MapHook, commit: str, source: Mapping[str, Any]
) -> ns.NightlyStatus | None:
    """A green record resting on ``source``'s archived receipt; None when that receipt is gone."""
    root = night.options.state_root
    receipt = source.get("receipt")
    sha = source.get("receipt_sha256")
    path = _inside(root, receipt) if isinstance(receipt, str) else None
    if path is None or not path.is_file() or _sha256_file(path) != sha:
        LOG.warning("run %s's archived receipt is missing or changed; the gate runs", source.get("run_id"))
        return None
    vouched_from = source.get("vouched_from") or source["run_id"]
    outcome = _map_outcome(
        lambda: hook.revouch(commit=commit, receipt_sha256=sha, vouched_from=vouched_from)
    )
    return _record(
        night,
        "green",
        commit=commit,
        tree=source.get("tree"),
        vouched_from=vouched_from,
        failed_nodeids=[],
        flake_listed=[],
        receipt=receipt,
        receipt_sha256=sha,
        manifest=source.get("manifest"),
        map=outcome,
    )


def _run_gate(night: _Night, hook: MapHook, commit: str) -> ns.NightlyStatus:
    """Poll the gate lock until an admitted run or the deadline, then record what the run shows."""
    options, runner = night.options, night.runner
    deadline = deadline_for(night.started, options.deadline)
    lock_path = gate_lock_path(runner, options.worktree)
    # The commit's tree never changes, so it is read once, before the wait: the evidence must be it.
    commit_tree = runner.git(
        options.worktree, ["rev-parse", "--verify", f"{commit}^{{tree}}"]
    ).strip()
    argv = wrapper_command(options.python, options.worktree, night.run_id, options.workers)
    label = f"nightly-{night.run_id}"
    gates_dir = options.worktree / "logs" / "gates"
    receipt = gates_dir / f"{label}.receipt.json"
    wrapper_log = _archive_dir(night) / f"{label}.wrapper.log"
    pattern = manifest_pattern(label)
    busy = "the gate lock was held"
    while True:
        now = runner.now()
        if now >= deadline:
            return _record(
                night,
                "skipped",
                commit=commit,
                lock_wait_seconds=_seconds(night.started, now),
                error=(
                    f"no admitted gate run before "
                    f"{deadline.astimezone(night.started.tzinfo).isoformat()} ({busy})"
                ),
            )
        if runner.gate_lock_free(lock_path):
            common = {
                "commit": commit,
                "label": label,
                "lock_wait_seconds": _seconds(night.started, runner.now()),
            }
            before = _manifest_names(gates_dir, pattern)
            exit_code = runner.run_wrapper(argv, options.worktree, wrapper_log)
            found = sorted(_manifest_names(gates_dir, pattern) - before)
            if len(found) != 1:
                return _record(
                    night,
                    "error",
                    gate_ran=True,
                    wrapper_exit_code=exit_code,
                    error=f"the gate run left {len(found)} manifests named for {label}",
                    **common,
                )
            manifest_path = gates_dir / found[0]
            manifest = _read_manifest(manifest_path)
            result = ns.classify_manifest(manifest, receipt_written=receipt.is_file())
            # A busy manifest whose exit code disagrees is not retried: _finish records the error.
            if result.verdict == "busy" and manifest.get("wrapper_exit_code") == exit_code:
                busy = result.reason
                LOG.info("the gate was busy (%s); polling again", busy)
                runner.sleep(POLL_SECONDS)
                continue
            return _finish(
                night, hook, manifest, manifest_path, receipt, exit_code, result, common,
                commit_tree,
            )
        runner.sleep(POLL_SECONDS)


def _finish(
    night: _Night,
    hook: MapHook,
    manifest: Mapping[str, Any],
    manifest_path: Path,
    receipt: Path,
    exit_code: int,
    result: Any,
    common: Mapping[str, Any],
    commit_tree: str,
) -> ns.NightlyStatus:
    """Record an admitted run: archive its files, call the hook on green, keep the manifest's fields."""
    options = night.options
    root = options.state_root
    archive_dir = _archive_dir(night)
    verdict = result.verdict
    error = "" if verdict in ("green", "red") else result.reason
    if manifest.get("wrapper_exit_code") != exit_code:
        verdict = "error"
        error = (
            f"the wrapper exited {exit_code} but its manifest records "
            f"{manifest.get('wrapper_exit_code')!r}"
        )
    elif verdict in ("green", "red") and manifest.get("tested_tree") != commit_tree:
        verdict = "error"
        error = (
            f"the gate tested tree {manifest.get('tested_tree')}, not commit "
            f"{common['commit']}'s tree {commit_tree}"
        )
    elif verdict == "green":
        problem = serial_pass_problem(manifest.get("serial_pass"))
        if problem is not None:
            verdict, error = "error", problem
    fields: dict[str, Any] = {**common, **_from_manifest(manifest), "gate_ran": True}
    try:
        fields["manifest"] = _archive(manifest_path, archive_dir, root)
        inputs = [
            _gate_file(options.worktree, manifest.get("junit_path")),
            _gate_file(options.worktree, manifest.get("collection_path")),
        ]
        for source in inputs:
            if source is not None:
                _archive(source, archive_dir, root)
        if verdict == "green":
            if None in inputs:
                raise FileNotFoundError(
                    "the manifest's JUnit report or collection artefact is not a file under "
                    "logs/gates"
                )
            fields["receipt"] = _archive(receipt, archive_dir, root)
            fields["receipt_sha256"] = _sha256_file(root / fields["receipt"])
    except OSError as exc:
        LOG.exception("archiving night %s failed", night.run_id)
        if verdict == "green":
            verdict, error = "error", f"the green run could not be archived: {exc}"
            fields.pop("receipt", None)
            fields.pop("receipt_sha256", None)
    if verdict == "green":
        fields["map"] = _map_outcome(
            lambda: hook.capture(
                commit=common["commit"],
                tree=fields["tree"],
                receipt=root / fields["receipt"],
                archive_dir=archive_dir,
            )
        )
    return _record(night, verdict, error=error, **fields)


def record_night(state_root: Path, status: ns.NightlyStatus) -> None:
    """The ledger first, then ``status.json`` (Q4's order): the history never lacks the latest."""
    ns.append_ledger(state_root / ns.LEDGER_NAME, status)
    ns.write_status(state_root / ns.STATUS_NAME, status)


def _record_under_lock(state_root: Path, night: Callable[[], ns.NightlyStatus]) -> int:
    """Build a night's record and write it while holding ``nightly.lock``: the exit code."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(state_root / NIGHTLY_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another nightly holds %s: %s", NIGHTLY_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            status = night()
            record_night(state_root, status)
        except Exception:  # propagate, at the top: logged with its traceback, exit 6
            LOG.exception("the night could not be recorded")
            return EXIT_RECORD_FAILED
    suffix = f" ({status.error})" if status.error else ""
    LOG.info("night %s: %s%s", status.run_id, status.verdict, suffix)
    return EXIT_RECORDED


def _run_stage(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> int:
    """The run stage: one night, recorded under ``nightly.lock``; then, after a recorded red night,
    its bisect (AD-1391 P2a), which never changes the exit code: the night is recorded already."""
    recorded: list[ns.NightlyStatus] = []

    def night() -> ns.NightlyStatus:
        status = run_night(options, runner, hook)
        recorded.append(status)
        return status

    code = _record_under_lock(options.state_root, night)
    if code == EXIT_RECORDED and recorded and recorded[0].verdict == "red":
        try:
            bisect_after_red(options, runner, recorded[0])
        except Exception:  # log-and-degrade: the red night is recorded and blocks merges already
            LOG.exception("the bisect after night %s failed", recorded[0].run_id)
    return code


# ---------------------------------------------------------------------------
# AD-1391 P2a: the bisect
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BisectOptions:
    """One bisect's inputs.

    ``worktree`` is a worktree of the repository where git runs (the nightly's);
    ``bisect_worktree`` is created at the red commit, checked out at each commit asked and
    removed; ``deadline`` (UTC) is when the bisect stops starting runs. ``good``, ``bad`` and
    ``nodeids`` are a manual run's explicit inputs; otherwise the ledger's red night decides.
    """

    state_root: Path
    worktree: Path
    bisect_worktree: Path
    python: Path
    trigger: str
    deadline: datetime
    red_run_id: str | None = None
    good: str | None = None
    bad: str | None = None
    nodeids: tuple[str, ...] = ()


class BisectRefused(RuntimeError):
    """A bisect worktree path the bisect may not use; recorded as an ``error`` bisect."""


def bisect_worktree_for(worktree: Path) -> Path:
    """The bisect's worktree beside ``worktree``: ``D:\\ProbOS-worktrees\\nightly-bisect``."""
    return worktree.with_name(f"{worktree.name}-bisect")


def bisect_command(python: Path, worktree: Path, files: Sequence[str], junit: Path) -> list[str]:
    """One run of the target files: serial (``addopts`` cleared, so no ``-n``), the wrapper's
    collection settings, node ids relative to ``worktree``, and the JUnit report it is read from."""
    command = [
        str(python), "-m", "pytest", *files, "-q", f"--rootdir={worktree}", f"--junitxml={junit}",
    ]
    for override in _gate_module().PYTEST_CONFIG_OVERRIDES:
        command += ["-o", override]
    return command


def bisect_environment(worktree: Path, python: Path) -> dict[str, str]:
    """The wrapper's environment for ``worktree`` (its ``src`` first on ``PYTHONPATH``, pytest's
    control variables removed), with ``PROBOS_PYTHON`` the interpreter that runs pytest."""
    env = _gate_module().subprocess_env(worktree)
    env["PROBOS_PYTHON"] = str(python)
    return env


def _same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(str(left.resolve())) == os.path.normcase(str(right.resolve()))


def _checkout_common_dir(runner: NightlyRunner, cwd: Path, checkout: Path) -> Path:
    """``checkout``'s git common directory, asked from ``cwd`` through ``checkout``'s ``.git``
    entry (git resolves a ``.git`` file given as ``--git-dir``), so no git command runs inside
    ``checkout``."""
    raw = runner.git(
        cwd, [f"--git-dir={checkout / '.git'}", "rev-parse", "--git-common-dir"]
    ).strip()
    path = Path(raw)
    if not path.is_absolute():
        path = cwd / path
    return path.resolve()


def claim_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> None:
    """Check that the bisect may use its worktree path, and remove a leftover bisect worktree.

    ``BisectRefused`` before any change: the main checkout (the git common directory's parent),
    the nightly worktree, a path inside the git common directory, a directory that is not one of
    the repository's worktrees, or a worktree of another repository. Every git command runs in
    the nightly worktree.
    """
    path, worktree = options.bisect_worktree, options.worktree
    lock = gate_lock_path(runner, worktree)
    common = lock.parent
    if (
        _same_path(path, worktree)
        or _same_path(path, common.parent)
        or path.resolve().is_relative_to(common)
    ):
        raise BisectRefused(f"the bisect may not use {path}")
    listed = _registered(runner.git(worktree, ["worktree", "list", "--porcelain"]), path)
    if path.exists():
        if not listed:
            raise BisectRefused(f"{path} exists but is not a worktree of this repository")
        if not _same_path(_checkout_common_dir(runner, worktree, path), common):
            raise BisectRefused(f"{path} is a checkout of another repository")
    if listed:
        runner.git(worktree, ["worktree", "remove", "--force", str(path)])


def open_bisect_worktree(runner: NightlyRunner, options: BisectOptions, commit: str) -> None:
    """Create the bisect worktree detached at ``commit``, after ``claim_bisect_worktree``.

    A failed add may still leave the worktree registered (git keeps one whose post-checkout hook
    failed), so the caller owns the path from before this call (``close_bisect_worktree``).
    """
    runner.git(
        options.worktree, ["worktree", "add", "--detach", str(options.bisect_worktree), commit]
    )


def close_bisect_worktree(runner: NightlyRunner, options: BisectOptions) -> str:
    """Remove the bisect worktree if git lists it: "" or why not (the next bisect removes a
    leftover one first). A path git does not list is never removed."""
    path = options.bisect_worktree
    try:
        if not _registered(
            runner.git(options.worktree, ["worktree", "list", "--porcelain"]), path
        ):
            return ""
        runner.git(options.worktree, ["worktree", "remove", "--force", str(path)])
    except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded in the bisect's error
        LOG.warning("the bisect worktree was not removed: %s", exc)
        return f"the bisect worktree was not removed: {exc}"
    return ""


def _commit(runner: NightlyRunner, worktree: Path, name: str | None) -> str:
    """``name`` as a full commit id; ``ValueError`` for a missing or option-like name."""
    if not name or name.startswith("-"):
        raise ValueError(f"not a commit name: {name!r}")
    resolved = runner.git(
        worktree, ["rev-parse", "--verify", "--quiet", f"{name}^{{commit}}"]
    ).strip()
    if not _OBJECT_ID.fullmatch(resolved):
        raise ValueError(f"not a commit: {name!r}")
    return resolved


def bisect_plan(options: BisectOptions, runner: NightlyRunner) -> Any:
    """The bisect to run (``nightly_bisect.Plan``) or why none runs (``Refusal``): from a manual
    run's explicit inputs, or from the nightly ledger's red night."""
    if options.good is not None or options.bad is not None or options.nodeids:
        good = _commit(runner, options.worktree, options.good)
        bad = _commit(runner, options.worktree, options.bad)
        if good == bad:
            return nb.Refusal(
                "no-range", "the good and bad commits are the same", good=good, bad=bad,
                targets=tuple(options.nodeids),
            )
        return nb.Plan(None, good, bad, tuple(options.nodeids))
    rows, unreadable = ns.read_ledger(options.state_root / ns.LEDGER_NAME)
    if unreadable:
        LOG.warning("the ledger has %d unreadable line(s); they are skipped", unreadable)
    return nb.choose_range(rows, options.red_run_id)


def candidates_between(
    runner: NightlyRunner, worktree: Path, good: str, bad: str
) -> list[str] | None:
    """Main's first-parent commits after ``good`` up to ``bad``, oldest first; None unless the line
    ends at ``bad`` and its first commit's first parent is ``good``."""
    line = runner.git(
        worktree, ["rev-list", "--first-parent", "--reverse", f"{good}..{bad}"]
    ).split()
    if not line or line[-1] != bad:
        return None
    try:
        parent = runner.git(worktree, ["rev-parse", "--verify", f"{line[0]}^1"]).strip()
    except RuntimeError:  # a root commit has no first parent: good is not on the line
        return None
    return line if parent == good else None


class _Prober:
    """Answers ``nightly_bisect.search``'s question for one commit: does a target fail there?

    It checks the commit out in the bisect worktree and runs the target files present there. A
    run starts only while it holds the gate lock and no other pytest process runs (another may
    start during it), and is stopped after BISECT_RUN_TIMEOUT or at the deadline, whichever comes
    first. An unclear answer is asked once more, and so is a bad one when another pytest is
    running as the run ends; a second such bad is unclear. A host fault never answers.
    """

    def __init__(
        self,
        runner: NightlyRunner,
        options: BisectOptions,
        archive: Path,
        files: Sequence[str],
        targets: Sequence[str],
    ) -> None:
        self.runner = runner
        self.options = options
        self.archive = archive
        self.files = list(files)
        self.targets = tuple(targets)
        self.lock_path = gate_lock_path(runner, options.worktree)
        self.runs = 0

    def __call__(self, commit: str, phase: str) -> Any:
        answer, contested = self._attempt(commit)
        if answer.verdict == "unclear" or (answer.verdict == "bad" and contested):
            LOG.info("bisect %s %s: %s; asking again", phase, commit[:12], answer.detail)
            answer, contested = self._attempt(commit)
            if answer.verdict == "bad" and contested:
                answer = nb.Answer(
                    "unclear", answer.exit_code, answer.seconds, answer.failed,
                    "another pytest ran beside both runs that failed",
                )
        LOG.info("bisect %s %s: %s (%s)", phase, commit[:12], answer.verdict, answer.detail)
        return answer

    def _attempt(self, commit: str) -> tuple[Any, bool]:
        runner, path = self.runner, self.options.bisect_worktree
        runner.git(path, ["checkout", "--quiet", "--detach", "--force", commit])
        listed = set(runner.git(path, ["ls-tree", "--name-only", commit, "--", *self.files]).splitlines())
        present = [name for name in self.files if name in listed]
        if not present:
            return nb.Answer("good", detail="no target file exists at this commit"), False
        while True:
            remaining = (self.options.deadline - runner.now()).total_seconds()
            if remaining < BISECT_MIN_RUN_SECONDS:
                return nb.Answer("stopped", detail="the bisect's time budget ran out"), False
            with contextlib.ExitStack() as stack:
                try:
                    stack.enter_context(runner.gate_lock(self.lock_path))
                except RuntimeError as exc:
                    LOG.info("the bisect waits for the gate lock: %s", exc)
                else:
                    others = runner.pytest_processes()
                    if not others:
                        # The lock and the census take time (the census took 1.2 s on the
                        # Captain's host): the floor and the timeout use the time left after both.
                        left = (self.options.deadline - runner.now()).total_seconds()
                        if left < BISECT_MIN_RUN_SECONDS:
                            return (
                                nb.Answer("stopped", detail="the bisect's time budget ran out"),
                                False,
                            )
                        return self._run(commit, present, min(BISECT_RUN_TIMEOUT, left))
                    LOG.info("the bisect waits: another pytest is running: %s", others[0][:200])
            runner.sleep(POLL_SECONDS)

    def _run(self, commit: str, present: Sequence[str], timeout: float) -> tuple[Any, bool]:
        runner, options = self.runner, self.options
        self.runs += 1
        junit = self.archive / f"{self.runs:02d}-{commit[:12]}.junit.xml"
        started = runner.now()
        code = runner.run_pytest(
            bisect_command(options.python, options.bisect_worktree, present, junit),
            options.bisect_worktree,
            bisect_environment(options.bisect_worktree, options.python),
            self.archive / BISECT_LOG_NAME,
            timeout,
        )
        seconds = _seconds(started, runner.now())
        contested = bool(runner.pytest_processes())
        report = junit.read_bytes() if junit.is_file() else None
        verdict, failed, detail = nb.classify_run(code, report, self.targets)
        return nb.Answer(verdict, code, seconds, failed, detail), contested


def _step_payload(step: Any) -> dict[str, Any]:
    answer = step.answer
    return {
        "commit": step.commit,
        "phase": step.phase,
        "verdict": answer.verdict,
        "exit_code": answer.exit_code,
        "seconds": answer.seconds,
        "failed": list(answer.failed),
        "detail": answer.detail,
    }


def _temp_volume() -> str | None:
    try:
        return _gate_module().temp_volume()
    except OSError:  # log-and-degrade: the volume is a note in the record, not its evidence
        LOG.exception("the TEMP volume could not be read")
        return None


def run_bisect(options: BisectOptions, runner: NightlyRunner) -> ns.BisectRecord:
    """One bisect's record. A fault is an ``error`` bisect, never a missing one. Once every refusal
    check has passed, the bisect worktree is removed on every path whenever git lists it, also
    after a failed ``worktree add`` that created it; a refused path is never removed."""
    started = runner.now()
    bisect_id = started.strftime("%Y%m%d-%H%M%S")
    archive = options.state_root / started.strftime("%Y-%m-%d") / f"bisect-{bisect_id}"
    values: dict[str, Any] = {
        "bisect_id": bisect_id,
        "trigger": options.trigger,
        "red_run_id": options.red_run_id,
        "outcome": "error",
        "good": None,
        "bad": None,
        "culprit": None,
        "suspects": [],
        "targets": [],
        "files": [],
        "steps": [],
        "started_at": started.isoformat(),
        "detail": "",
        "temp_volume": _temp_volume(),
        "error": "",
    }
    opened = False
    try:
        plan = bisect_plan(options, runner)
        values.update(
            red_run_id=plan.red_run_id, good=plan.good, bad=plan.bad, targets=list(plan.targets)
        )
        if isinstance(plan, nb.Refusal):
            values.update(outcome=plan.outcome, detail=plan.detail)
        else:
            files = nb.target_files(plan.targets)
            values["files"] = files
            line = candidates_between(runner, options.worktree, plan.good, plan.bad)
            if not files:
                values.update(outcome="no-targets", detail="no failed node is in a tests/ .py file")
            elif line is None:
                values.update(
                    outcome="no-range",
                    detail="the green night's commit is not on the red commit's first-parent line",
                )
            else:
                claim_bisect_worktree(runner, options)
                # Every refusal passed: the path is the bisect's own from here, before the add,
                # because a failed add may leave the worktree registered.
                opened = True
                open_bisect_worktree(runner, options, plan.bad)
                result = nb.search(
                    plan.good, line, _Prober(runner, options, archive, files, plan.targets)
                )
                values.update(
                    outcome=result.outcome,
                    culprit=result.culprit,
                    suspects=list(result.suspects),
                    steps=[_step_payload(step) for step in result.steps],
                    detail=result.detail,
                )
    except Exception as exc:  # log-and-degrade: a fault is an error bisect, never a missing one
        LOG.exception("bisect %s failed", bisect_id)
        values.update(
            outcome="error", culprit=None, suspects=[], steps=[],
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        if opened:
            removal = close_bisect_worktree(runner, options)
            if removal:
                values["error"] = f"{values['error']}; {removal}" if values["error"] else removal
    values["finished_at"] = runner.now().isoformat()
    return ns.BisectRecord(**values)


def _bisect_under_lock(state_root: Path, bisect: Callable[[], ns.BisectRecord]) -> int:
    """Run a bisect and append its record while holding ``bisect.lock``: the exit code."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(state_root / BISECT_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another bisect holds %s: %s", BISECT_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            record = bisect()
            ns.append_bisect(state_root / ns.BISECT_LEDGER_NAME, record)
        except Exception:  # propagate, at the top: logged with its traceback, exit 6
            LOG.exception("the bisect could not be recorded")
            return EXIT_RECORD_FAILED
    LOG.info("bisect %s: %s %s", record.bisect_id, record.outcome, record.culprit or "")
    return EXIT_RECORDED


def bisect_after_red(options: NightOptions, runner: NightlyRunner, status: ns.NightlyStatus) -> int:
    """The bisect a recorded red night starts: its exit code, which the run stage only logs."""
    night_started = datetime.fromisoformat(status.started_at)
    deadline = min(runner.now() + BISECT_BUDGET, night_started + NIGHT_LIMIT)
    bisect = BisectOptions(
        state_root=options.state_root,
        worktree=options.worktree,
        bisect_worktree=bisect_worktree_for(options.worktree),
        python=options.python,
        trigger="red-night",
        deadline=deadline.astimezone(timezone.utc),
        red_run_id=status.run_id,
    )
    code = _bisect_under_lock(options.state_root, lambda: run_bisect(bisect, runner))
    if code != EXIT_RECORDED:
        LOG.warning("the bisect after night %s exited %d", status.run_id, code)
    return code


def _bisect_arguments(args: argparse.Namespace) -> bool:
    """Whether any of ``--stage bisect``'s own options was given."""
    return any(
        value is not None for value in (args.good, args.bad, args.nodeid, args.bisect_worktree)
    )


def _bisect_stage(options: NightOptions, args: argparse.Namespace, runner: NightlyRunner) -> int:
    """``--stage bisect``: one bisect by hand, of the newest red night or of explicit inputs."""
    explicit = (args.good, args.bad, args.nodeid)
    if any(explicit) and not all(explicit):
        LOG.error("--good, --bad and --nodeid go together")
        return EXIT_USAGE
    bisect = BisectOptions(
        state_root=options.state_root,
        worktree=options.worktree,
        bisect_worktree=args.bisect_worktree or bisect_worktree_for(options.worktree),
        python=options.python,
        trigger="manual",
        deadline=(runner.now() + BISECT_BUDGET).astimezone(timezone.utc),
        good=args.good,
        bad=args.bad,
        nodeids=tuple(args.nodeid or ()),
    )
    return _bisect_under_lock(options.state_root, lambda: run_bisect(bisect, runner))


class LaunchRefused(RuntimeError):
    """Why the launcher will not run the night; it is recorded as an error night."""


def _registered(porcelain: str, worktree: Path) -> bool:
    """Whether ``git worktree list --porcelain`` names ``worktree``."""
    target = os.path.normcase(str(worktree.resolve()))
    return any(
        line.startswith("worktree ")
        and os.path.normcase(str(Path(line[len("worktree "):]).resolve())) == target
        for line in porcelain.splitlines()
    )


def prepare_worktree(runner: NightlyRunner, repo: Path, worktree: Path) -> str:
    """Fetch main and check it out detached in the nightly worktree: the commit. Never pushes.

    A missing worktree is created from ``repo``. The main checkout itself, a directory that is not
    one of ``repo``'s worktrees, one whose git common directory is not ``repo``'s (a separate clone
    at a registered path), or a worktree with changes, is refused with ``LaunchRefused``.
    """
    if os.path.normcase(str(worktree.resolve())) == os.path.normcase(str(repo.resolve())):
        raise LaunchRefused(f"the nightly worktree is the main checkout: {worktree}")
    runner.git(repo, ["fetch", "--quiet", "origin", "main"])
    commit = runner.git(
        repo, ["rev-parse", "--verify", "--quiet", "refs/remotes/origin/main^{commit}"]
    ).strip()
    if not _OBJECT_ID.fullmatch(commit):
        raise LaunchRefused(f"origin/main is not a commit: {commit[:80]!r}")
    if not worktree.exists():
        runner.git(repo, ["worktree", "add", "--detach", str(worktree), commit])
        return commit
    if not _registered(runner.git(repo, ["worktree", "list", "--porcelain"]), worktree):
        raise LaunchRefused(f"{worktree} exists but is not a worktree of {repo}")
    if os.path.normcase(str(gate_lock_path(runner, worktree))) != os.path.normcase(
        str(gate_lock_path(runner, repo))
    ):
        raise LaunchRefused(
            f"{worktree} is a checkout of another repository: its git common directory is not "
            f"{repo}'s"
        )
    changes = runner.git(worktree, ["status", "--porcelain", "--untracked-files=all"]).strip()
    if changes:
        raise LaunchRefused(f"the nightly worktree has changes: {changes.splitlines()[0][:200]}")
    runner.git(worktree, ["checkout", "--quiet", "--detach", commit])
    return commit


def child_arguments(options: NightOptions) -> list[str]:
    """The run stage's arguments: the launcher's own night, passed on whole."""
    arguments = [
        "--stage",
        "run",
        "--state-root",
        str(options.state_root),
        "--worktree",
        str(options.worktree),
        "--python",
        str(options.python),
    ]
    if options.workers is not None:
        arguments += ["--workers", str(options.workers)]
    if options.trigger == "now":
        return [*arguments, "--now"]
    return [*arguments, "--deadline", str(options.deadline)]


def error_night(options: NightOptions, runner: NightlyRunner, error: str) -> ns.NightlyStatus:
    """An error night that ran nothing, when the launcher refused; both counts from the last record."""
    return _record(_begin(options, runner), "error", error=error)


def _launch_stage(options: NightOptions, repo: Path, runner: NightlyRunner) -> int:
    """The launcher: under ``launch.lock``, update the worktree, then run its copy of the run stage."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(options.state_root / LAUNCH_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another launcher holds %s: %s", LAUNCH_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            commit = prepare_worktree(runner, repo, options.worktree)
        except (RuntimeError, OSError) as exc:  # log-and-degrade: recorded as an error night
            LOG.error("the launcher refused the night: %s", exc)
            return _record_under_lock(
                options.state_root, lambda: error_night(options, runner, f"launch: {exc}")
            )
        LOG.info("launching the run stage on %s", commit)
        return runner.reexec(
            options.worktree / "scripts" / "nightly_gate.py",
            child_arguments(options),
            options.state_root / LAUNCH_LOG_NAME,
        )


def _clock_argument(text: str) -> str:
    try:
        parse_clock(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return text


def _workers_argument(text: str) -> int:
    """``--workers``: a whole number of at least 1, refused before anything runs.

    The wrapper refuses a count below 1 too, but only once spawned, leaving no manifest.
    """
    try:
        count = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from exc
    if count < 1:
        raise argparse.ArgumentTypeError(f"--workers must be at least 1, not {count}")
    return count


def _path_argument(text: str) -> Path:
    """A path option, made absolute where the parser reads it.

    The wrapper and the launcher's re-run start in the worktree, so a relative path would name
    another place there. ``abspath`` keeps symbolic links (a venv's ``python`` may be one).
    """
    return Path(os.path.abspath(text))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AD-1391: the nightly full gate")
    parser.add_argument(
        "--stage",
        choices=("launch", "run", "bisect"),
        default="launch",
        help=(
            "launch: update the nightly worktree, then run its copy; run: one night in this "
            "worktree; bisect: one bisect of the newest red night, or of --good, --bad, --nodeid"
        ),
    )
    parser.add_argument(
        "--repo",
        type=_path_argument,
        default=DEFAULT_REPO,
        help="the main repository the launcher fetches in",
    )
    parser.add_argument(
        "--state-root", type=_path_argument, help="default: %%LOCALAPPDATA%%/ProbOS-gate/nightly"
    )
    parser.add_argument("--worktree", type=_path_argument, default=DEFAULT_WORKTREE)
    parser.add_argument(
        "--python",
        type=_path_argument,
        help="the wrapper's interpreter (default: python.exe beside this one)",
    )
    parser.add_argument(
        "--workers",
        type=_workers_argument,
        help="passed to the wrapper as --workers (default: none passed, so the wrapper's default)",
    )
    parser.add_argument(
        "--bisect-worktree",
        type=_path_argument,
        help="--stage bisect: its worktree (default: the --worktree path with -bisect added)",
    )
    parser.add_argument("--good", help="--stage bisect: a commit the targets pass at")
    parser.add_argument("--bad", help="--stage bisect: a later commit they fail at")
    parser.add_argument(
        "--nodeid", action="append", help="--stage bisect: a failing test's node id (repeatable)"
    )
    when = parser.add_mutually_exclusive_group()
    when.add_argument(
        "--deadline",
        type=_clock_argument,
        default=DEFAULT_DEADLINE,
        help="stop waiting for the gate lock at this local HH:MM (at most 4 h after the start)",
    )
    when.add_argument(
        "--now", action="store_true", help="an on-demand night (trigger 'now', at most 4 h)"
    )
    return parser


def _attach_log(path: Path) -> logging.Handler:
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(process)d %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    return handler


def main(
    arguments: Sequence[str] | None = None,
    *,
    runner: NightlyRunner | None = None,
    hook: MapHook | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    """The command line: its exit code (``EXIT_*``). The verdict is in the record, not here."""
    args = _parser().parse_args(arguments)
    state_root = args.state_root or ns.default_state_root(
        os.environ if environ is None else environ
    )
    if state_root is None:
        return EXIT_USAGE  # no LOCALAPPDATA and no --state-root: nowhere to log or to record
    state_root.mkdir(parents=True, exist_ok=True)
    handler = _attach_log(state_root / LOG_NAME)
    try:
        options = NightOptions(
            state_root=state_root,
            worktree=args.worktree,
            python=args.python or default_python(sys.executable),
            trigger="now" if args.now else "scheduled",
            deadline=None if args.now else args.deadline,
            workers=args.workers,
        )
        active = runner or SystemRunner()
        if args.stage != "bisect" and _bisect_arguments(args):
            LOG.error("--good, --bad, --nodeid and --bisect-worktree belong to --stage bisect")
            return EXIT_USAGE
        if args.stage == "bisect":
            return _bisect_stage(options, args, active)
        if args.stage == "run":
            return _run_stage(options, active, hook or default_map_hook(options.python))
        return _launch_stage(options, args.repo, active)
    except Exception:  # propagate, logged: under pythonw.exe nothing else keeps the traceback
        LOG.exception("the %s stage failed unexpectedly", args.stage)
        raise
    finally:
        LOG.removeHandler(handler)
        handler.close()


if __name__ == "__main__":
    raise SystemExit(main())
