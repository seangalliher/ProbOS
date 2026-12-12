"""PYTEST_DONT_REWRITE: protect canonical broad-gate collection."""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
import uuid
from pathlib import Path, PurePosixPath
from typing import Any, Callable

import pytest

_COLLECTION_NODES: tuple[str, ...] = ()
_COLLECTION_FILES: tuple[str, ...] = ()
_FINAL_NODES: tuple[str, ...] = ()
_EXECUTED_NODES: set[str] = set()
# AD-1391 S3a (#1968): the nodes that carry this marker, read from the items' own marks before any hook changes the
# items. Every worker file names them as ``marked_nodeids``. With --serial-process-timing the full gate deselects
# exactly these from its parallel run and runs them in its serial pass; without it (the default) they run in the
# parallel run and are only recorded. scripts/run_test_gate.py names the same marker.
_SERIAL_MARKER = "process_timing"
_MARKED_NODES: tuple[str, ...] = ()


def _stamp() -> dict[str, float]:
    return {"monotonic": time.monotonic(), "wall": time.time()}


# Timing is measurement only. Monotonic stamps are comparable within one worker
# process; wall stamps are the only values comparable across workers.
_TIMING_VERSION = 1
_TIMING_EVENTS: dict[str, dict[str, float] | None] = {
    "plugin_loaded": _stamp(),
    "session_start": None,
    "collection_finished": None,
    "first_test_start": None,
    "last_test_end": None,
    "session_finish": None,
}
_TIMING_FILES: dict[str, dict[str, Any]] = {}
_TIMING_FAULTS = 0


def _note_fault() -> None:
    global _TIMING_FAULTS
    _TIMING_FAULTS += 1


def _guarded(record: Callable[..., None], *arguments: object) -> None:
    """Run one timing recorder so that it can never fail the session.

    An exception inside a pytest hook becomes an internal error and would change
    the gate's exit code for what is only a measurement. A fault is counted
    instead, and the timing block is then withheld rather than written partial.
    """
    try:
        record(*arguments)
    except Exception:
        _note_fault()


def _file_of(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def _file_entry(file_name: str) -> dict[str, Any]:
    entry = _TIMING_FILES.get(file_name)
    if entry is None:
        entry = {"first_start": None, "last_end": None, "duration_seconds": 0.0}
        _TIMING_FILES[file_name] = entry
    return entry


def _note_event(name: str) -> None:
    _TIMING_EVENTS[name] = _stamp()


def _note_test_start(nodeid: str) -> None:
    now = _stamp()
    if _TIMING_EVENTS["first_test_start"] is None:
        _TIMING_EVENTS["first_test_start"] = now
    entry = _file_entry(_file_of(nodeid))
    if entry["first_start"] is None:
        entry["first_start"] = now


def _note_test_end(nodeid: str) -> None:
    now = _stamp()
    _file_entry(_file_of(nodeid))["last_end"] = now
    _TIMING_EVENTS["last_test_end"] = now


def _note_report_duration(report: pytest.TestReport) -> None:
    duration = float(report.duration)
    if not math.isfinite(duration) or duration < 0.0:
        # A duration that is not a finite, non-negative time cannot be summed
        # into a busy time; withhold the block instead of trusting it.
        _note_fault()
        return
    _file_entry(_file_of(report.nodeid))["duration_seconds"] += duration


def _timing_payload() -> dict[str, Any] | None:
    """The ``timing`` block for gwN.json, or ``None`` when it cannot be trusted."""
    if _TIMING_FAULTS:
        return None
    try:
        node_counts: dict[str, int] = {}
        for nodeid in _EXECUTED_NODES:
            name = _file_of(nodeid)
            node_counts[name] = node_counts.get(name, 0) + 1
        return {
            "version": _TIMING_VERSION,
            "events": dict(_TIMING_EVENTS),
            "files": {
                name: {
                    "first_start": entry["first_start"],
                    "last_end": entry["last_end"],
                    "duration_seconds": entry["duration_seconds"],
                    "node_count": node_counts.get(name, 0),
                }
                for name, entry in sorted(_TIMING_FILES.items())
            },
        }
    except Exception:
        return None


def _digest(values: tuple[str, ...]) -> str:
    payload = json.dumps(values, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _render(payload: dict[str, object]) -> str:
    """The worker file as strict JSON.

    A timing block that cannot be written strictly (NaN or an infinity) is left
    out rather than written as a literal that other JSON readers reject.
    """
    try:
        return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    except (TypeError, ValueError):
        payload.pop("timing", None)
        return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_collection_modifyitems(
    session: pytest.Session,
    config: pytest.Config,
    items: list[pytest.Item],
) -> Any:
    global _COLLECTION_FILES, _COLLECTION_NODES, _FINAL_NODES, _MARKED_NODES
    before = tuple(item.nodeid for item in items)
    marked = tuple(
        sorted(item.nodeid for item in items if item.get_closest_marker(_SERIAL_MARKER) is not None)
    )
    before_files = tuple(
        sorted({item.location[0].replace("\\", "/") for item in items})
    )
    if len(before) != len(set(before)):
        raise pytest.UsageError("canonical gate collection contains duplicate node IDs")
    yield
    after = tuple(item.nodeid for item in items)
    _COLLECTION_NODES = tuple(sorted(before))
    _COLLECTION_FILES = before_files
    _FINAL_NODES = tuple(sorted(after))
    _MARKED_NODES = marked


def pytest_sessionstart() -> None:
    _guarded(_note_event, "session_start")


def pytest_collection_finish() -> None:
    _guarded(_note_event, "collection_finished")


def pytest_runtest_logstart(nodeid: str) -> None:
    _guarded(_note_test_start, nodeid)


def pytest_runtest_logfinish(nodeid: str) -> None:
    _guarded(_note_test_end, nodeid)


# BF-1030 (#1967): the failures the controller saw, for the gate flake record. Only the controller
# writes them: it receives every report, a lost worker's crash report included (xdist's
# handle_crashitem). At its session finish it writes one JSON object per failed node (the node id,
# the phase of its first failure and that failure's crash text), in node order, to
# ``<collection directory>.failures.jsonl``: beside the directory, so the worker files inside it
# and their readers are unchanged. The wrapper names the directory ``<stem>.collection-workers``,
# so the file is ``<stem>.failures.jsonl`` beside the manifest ``<stem>.json``, and it reads the
# file for the manifest's ``failed_nodeids``. Measurement only: a report whose outcome, node id or
# phase cannot be read, or a fault while writing, leaves no file, which the wrapper reads as "no
# record" (null), never as "no failures". S1c: a failure whose crash text cannot be rendered keeps
# its node id and phase, and its message names the exception type.
_FAILURES: dict[str, dict[str, str]] = {}
_FAILURES_SUFFIX = ".failures.jsonl"
_FAILURE_TEXT_LIMIT = 500
_FAILURE_FAULTS = 0
# BF-1030 (#1967), S2b review round 1: the nodes the controller saw pass, the record's pass evidence. A
# green run's exit code shows that no node failed, not that a given node ran and passed: it may have
# been skipped, xfailed or xpassed. A node passed when its call phase passed without an xfail mark and
# none of its phases failed or was skipped. The controller writes them, sorted, one JSON string per
# line, to ``<collection directory>.passed.jsonl`` (``<stem>.passed.jsonl``). A fault while recording an
# outcome withholds the whole file, which the record reads as "no evidence", never as "nothing passed"
# or "everything passed".
_PASSED_SUFFIX = ".passed.jsonl"
_PASSED_CALLS: set[str] = set()
_NOT_PASSED: set[str] = set()
_OUTCOME_FAULTS = 0


def _failure_text(report: Any) -> str:
    """The crash message of a failed report, or its representation's last line; at most 500 characters."""
    longrepr = getattr(report, "longrepr", None)
    message = getattr(getattr(longrepr, "reprcrash", None), "message", None)
    if not isinstance(message, str) or not message.strip():
        lines = [line for line in str(longrepr or "").splitlines() if line.strip()]
        message = lines[-1] if lines else ""
    return message[:_FAILURE_TEXT_LIMIT]


def _note_failure(report: Any) -> None:
    """Record a failed report's node once, with its first failure; never raises (measurement only).

    BF-1030 S1c (#1967): a report whose outcome, node id or phase cannot be read counts a fault, which
    withholds the failures file. A failure whose crash text cannot be rendered keeps its node id and
    phase, and its message names the exception type.
    """
    global _FAILURE_FAULTS
    try:
        if not report.failed:
            return
        nodeid = str(report.nodeid)
        when = str(report.when)
    except Exception:
        _FAILURE_FAULTS += 1
        return
    if nodeid in _FAILURES:
        return
    try:
        message = _failure_text(report)
    except Exception as fault:
        message = f"failure text not rendered: {type(fault).__name__}"
    _FAILURES[nodeid] = {"nodeid": nodeid, "when": when, "message": message}


def _note_outcome(report: Any) -> None:
    """Record whether a report shows its node passing; a fault withholds the passed file (measurement only)."""
    global _OUTCOME_FAULTS
    try:
        nodeid = str(report.nodeid)
        # pytest marks an xfailed or xpassed report with ``wasxfail`` (_pytest/skipping.py); neither is a pass.
        if report.failed or report.skipped or hasattr(report, "wasxfail"):
            _NOT_PASSED.add(nodeid)
        elif report.when == "call" and report.passed:
            _PASSED_CALLS.add(nodeid)
    except Exception:
        _OUTCOME_FAULTS += 1


def _failures_body() -> str | None:
    """The failures file's text, or None after a failure fault: no file, so this run is no record."""
    if _FAILURE_FAULTS:
        return None
    return "".join(
        json.dumps(_FAILURES[nodeid], sort_keys=True, ensure_ascii=True) + "\n" for nodeid in sorted(_FAILURES)
    )


def _passed_body() -> str | None:
    """The passed file's text, or None after an outcome fault: no file, so this run is no pass evidence."""
    if _OUTCOME_FAULTS:
        return None
    return "".join(json.dumps(nodeid, ensure_ascii=True) + "\n" for nodeid in sorted(_PASSED_CALLS - _NOT_PASSED))


def _write_beside(collection_dir: Path, suffix: str, build: Callable[[], str | None]) -> None:
    """Write what ``build`` returns beside ``collection_dir`` under ``suffix``, atomically; nothing for None.

    Never raises (measurement only): ``build`` runs inside the guard, and a fault leaves no file.
    """
    try:
        body = build()
        if body is None:
            return
        target = collection_dir.with_suffix(suffix)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(body, encoding="utf-8")
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    except Exception:
        return


# AD-1391 S3b (#1968): the census of a --select gate. Under --collect-only xdist does not start (its plugin returns
# early when collectonly is set), so this process alone collects. When PROBOS_GATE_CENSUS_PATH names a file, the
# session's end writes the collected node ids and files there, atomically. The hook tests the variable first, so a
# session that asked for no census reads no option. A fault (an Exception) leaves no file, which the wrapper reads
# as no census and answers with the full suite; a KeyboardInterrupt propagates.
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"


def _write_census(exitstatus: int) -> None:
    """Write the census the wrapper asked for, or nothing."""
    target = os.environ.get(_CENSUS_ENV)
    if not target:
        return
    try:
        body = json.dumps(
            {
                "schema_version": 1,
                "exitstatus": int(exitstatus),
                "collected_nodeids": list(_COLLECTION_NODES),
                "collected_files": list(_COLLECTION_FILES),
            },
            indent=2,
            sort_keys=True,
        ) + "\n"
        path = Path(target)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(body, encoding="utf-8")
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    except Exception:
        return


# AD-1391 S3b-R2 (#1968): the targets of a selected gate. pytest 9 collects the parent directory of each file named as
# an argument again, outside its collection cache (Session.collect in _pytest/main.py), so a selected run that named
# its files as arguments paid a pass over tests/ (about 2,000 entries) per file in every worker. A selected run now
# passes tests/ and names its targets file in PROBOS_GATE_TARGETS_PATH; the wrapper sets the variable for that run's
# pytest only, and each xdist worker inherits it as it inherits PROBOS_GATE_COLLECTION_DIR. pytest_configure reads
# the file once per process. pytest_ignore_collect runs first (tryfirst) and ignores every path that is neither a
# listed file nor a directory holding one; for those it returns None, so pytest's own rules (collect_ignore_glob,
# python_files) still decide them. Without the variable both hooks change nothing. A file that cannot be read, or
# that lists no file, stops the session with a usage error (exit 4): the wrapper wrote it before the run, and
# collecting the whole suite is not the selected run it planned. The wrapper's proof refuses a selected run whose
# collected files are not the targets, so a hook that ignored nothing cannot pass as a selected run.
_TARGETS_ENV = "PROBOS_GATE_TARGETS_PATH"
_TARGET_FILES: frozenset[Path] | None = None
_TARGET_DIRS: frozenset[Path] = frozenset()


def pytest_configure(config: pytest.Config) -> None:
    """Read a selected gate's targets file, or forget any earlier one when the variable is unset."""
    global _TARGET_FILES, _TARGET_DIRS
    _TARGET_FILES, _TARGET_DIRS = None, frozenset()
    source = os.environ.get(_TARGETS_ENV)
    if not source:
        return
    try:
        text = Path(source).read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise pytest.UsageError(f"{_TARGETS_ENV} names an unreadable targets file: {source}: {exc}") from exc
    names = sorted({line.strip() for line in text.splitlines() if line.strip()})
    if not names:
        raise pytest.UsageError(f"{_TARGETS_ENV} names a targets file that lists no test file: {source}")
    root = config.rootpath
    _TARGET_FILES = frozenset(root / name for name in names)
    _TARGET_DIRS = frozenset(root / parent for name in names for parent in PurePosixPath(name).parents)


@pytest.hookimpl(tryfirst=True)
def pytest_ignore_collect(collection_path: Path) -> bool | None:
    """Ignore a path a selected gate's targets do not need; decide nothing outside a selected gate."""
    if _TARGET_FILES is None:
        return None
    if collection_path in _TARGET_FILES or collection_path in _TARGET_DIRS:
        return None
    return True


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    terminal = report.when == "call" or (
        report.when in {"setup", "teardown"} and (report.failed or report.skipped)
    )
    if terminal:
        _EXECUTED_NODES.add(report.nodeid)
    _guarded(_note_report_duration, report)
    _note_failure(report)
    _note_outcome(report)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _guarded(_note_event, "session_finish")
    worker_input = getattr(session.config, "workerinput", None)
    if os.environ.get(_CENSUS_ENV) and not isinstance(worker_input, dict) and session.config.getoption("collectonly"):
        _write_census(exitstatus)
    output_dir = os.environ.get("PROBOS_GATE_COLLECTION_DIR")
    if not output_dir:
        return
    if not isinstance(worker_input, dict):
        _write_beside(Path(output_dir), _FAILURES_SUFFIX, _failures_body)
        _write_beside(Path(output_dir), _PASSED_SUFFIX, _passed_body)
        return
    worker_id = str(worker_input.get("workerid", "unknown"))
    payload: dict[str, object] = {
        "schema_version": 1,
        "worker_id": worker_id,
        "exitstatus": int(exitstatus),
        "collection_count": len(_COLLECTION_NODES),
        "collection_sha256": _digest(_COLLECTION_NODES),
        "final_count": len(_FINAL_NODES),
        "final_sha256": _digest(_FINAL_NODES),
        "removed_nodeids": sorted(set(_COLLECTION_NODES) - set(_FINAL_NODES)),
        "added_nodeids": sorted(set(_FINAL_NODES) - set(_COLLECTION_NODES)),
        "executed_nodeids": sorted(_EXECUTED_NODES),
        "marked_nodeids": list(_MARKED_NODES),
    }
    if worker_id == "gw0":
        payload["collected_nodeids"] = list(_COLLECTION_NODES)
        payload["collected_files"] = list(_COLLECTION_FILES)
    timing = _timing_payload()
    if timing is not None:
        payload["timing"] = timing
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{worker_id}.json"
    temporary = destination / f".{worker_id}.{uuid.uuid4().hex}.tmp"
    try:
        temporary.write_text(_render(payload), encoding="utf-8")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


# BF-1006 (#1870): the worker-exit log. The controller writes one JSON object per line to the
# file PROBOS_GATE_WORKER_EXIT_LOG names (the wrapper sets it; this plugin still adds no option):
# a worker's start, its exit with xdist's error (None for a clean finish) and its own exit status
# when it finished, and the test a worker was running when it was lost. xdist 3.8 gives the
# controller no operating-system exit code: a killed worker is "Not properly terminated".
# Measurement only, so a fault here -- reading xdist's objects, rendering the record or writing
# it -- drops that record and does not change the run: xdist calls pytest_testnodedown before its
# own crash guard. Each hook hands _write_worker_record a callable, so the reads run inside its
# guard. The guard catches Exception, not BaseException: a process-control exception
# (KeyboardInterrupt, SystemExit) still propagates, so an operator's cancellation is never
# swallowed. The wrapper refuses a run whose log is missing an exit.
_WORKER_EXIT_LOG_ENV = "PROBOS_GATE_WORKER_EXIT_LOG"
_ERROR_TEXT_LIMIT = 500


def _worker_name(node: object) -> str:
    try:
        return str(node.gateway.id)  # type: ignore[attr-defined]
    except Exception:
        return "unknown"


def _error_text(error: object) -> str | None:
    if error is None:
        return None
    try:
        return str(error)[:_ERROR_TEXT_LIMIT] or type(error).__name__
    except Exception:
        return "<unprintable>"


def _worker_exitstatus(node: object) -> int | None:
    output = getattr(node, "workeroutput", None)
    if not isinstance(output, dict):
        return None
    status = output.get("exitstatus")
    return status if type(status) is int else None


def _write_worker_record(build: Callable[[], dict[str, object]]) -> None:
    """Append the record ``build`` returns. ``build`` runs inside the guard: only a process-control exception escapes."""
    path = os.environ.get(_WORKER_EXIT_LOG_ENV)
    if not path:
        return
    try:
        record = {**build(), "wall": time.time()}
        line = json.dumps(record, sort_keys=True, ensure_ascii=True, allow_nan=False)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except Exception:
        return


@pytest.hookimpl(optionalhook=True)
def pytest_testnodeready(node: Any) -> None:
    _write_worker_record(lambda: {"event": "ready", "worker": _worker_name(node)})


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node: Any, error: object | None) -> None:
    _write_worker_record(
        lambda: {
            "event": "down",
            "worker": _worker_name(node),
            "error": _error_text(error),
            "exitstatus": _worker_exitstatus(node),
        }
    )


@pytest.hookimpl(optionalhook=True)
def pytest_handlecrashitem(crashitem: str, report: Any, sched: Any) -> None:
    # firstresult in xdist: returning None leaves the decision to the other implementations.
    _write_worker_record(
        lambda: {
            "event": "crash",
            "worker": _worker_name(getattr(report, "node", None)),
            "nodeid": str(crashitem),
        }
    )
