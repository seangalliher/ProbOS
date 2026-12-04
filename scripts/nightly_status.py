"""AD-1391 S4a (#1968): the nightly full gate's record, and the merge check that reads it.

The nightly (``scripts/nightly_gate.py``, AD-1391 S4b) runs the canonical gate on main once a
night. This module owns what it records, and nothing else:

* ``classify_manifest`` reads a ``run_test_gate.py`` manifest as ``green``, ``red`` or
  ``error``, or as ``busy`` when the wrapper refused admission because the gate lock was held
  or another pytest process was running. Busy is not a verdict: the nightly waits and tries
  again, and a night that never gets in is recorded as ``skipped``.
* ``write_status`` replaces ``status.json`` whole (a temporary file in the same directory,
  fsync, then ``os.replace``), so a reader sees the old record or the new one, never a part.
  ``append_ledger`` appends the same record as one line of ``nightly-ledger.jsonl``.
* ``read_status``, ``read_ledger``, ``last_green`` and ``validate_status`` read them back.
* AD-1391 P2a: ``BisectRecord`` is the bisect that follows a red night, one line per bisect in
  ``bisect-ledger.jsonl`` beside the ledger (``append_bisect``, ``read_bisects``,
  ``validate_bisect``). Under a red night the command line also prints its newest bisect
  (``bisect_lines``); that never changes the exit code.
* The command line prints the latest record. With ``--check-merge`` it exits 3 when
  ``status.json`` holds a red night. Green, skipped, error and a missing record do not block
  (exit 0); a record that cannot be read or is invalid exits 2, and the ledger is not read.
* BF-1038 (#2040): it also reads the ledger's newest valid row (``ledger_ahead``). When that
  row started after the night in ``status.json``, or there is no ``status.json``, it prints a
  ``LEDGER AHEAD`` line, and with ``--check-merge`` a red row exits 3 as well. The ledger only
  adds a block: it never lifts a red ``status.json``, and an unreadable ledger is reported and
  leaves the decision to ``status.json``.

The record lives on the host, outside every repository and outside the vessel's data: by
default ``%LOCALAPPDATA%/ProbOS-gate/nightly``, and ``--state-root`` overrides it. Standard
library only. No network, no subprocess, no GitHub.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
VERDICTS: tuple[str, ...] = ("green", "red", "skipped", "error")
TRIGGERS: tuple[str, ...] = ("scheduled", "now")
#: What the nightly did with the test map. S4 always records ``not-built``; AD-1391 S2's
#: capture supplies the others through the hook ``nightly_gate.py`` calls, with no schema change.
MAP_STATUSES: tuple[str, ...] = ("not-built", "captured", "revouched", "refused", "error")
VOUCHED_MAP_STATUSES: frozenset[str] = frozenset({"captured", "revouched"})
STATUS_NAME = "status.json"
LEDGER_NAME = "nightly-ledger.jsonl"
EXIT_OK = 0
EXIT_UNREADABLE = 2
EXIT_RED = 3
#: A record older than this means the scheduled task did not run (24 h, the 4 h lock window
#: and a margin). Reported, not blocking.
STALE_AFTER = timedelta(hours=30)
#: This many skipped nights in a row are reported to the Captain. Not blocking.
REPORT_SKIPPED_NIGHTS = 2
#: This many error nights in a row are reported to the Captain. Not blocking: an error has no
#: culprit to revert. When the nightly runs S3a1's serial pass, a broken proof exits 5 nightly.
REPORT_ERROR_NIGHTS = 2
#: Each count of nights in a row, and the verdict it counts. Any other verdict resets it to 0.
_STREAKS: tuple[tuple[str, str], ...] = (
    ("consecutive_skipped", "skipped"),
    ("consecutive_error", "error"),
)
#: The two refusals of ``run_test_gate.py`` that mean "busy", not a failed night: the gate
#: lock (``GateLock.__enter__``, wrapper exit 4) and another pytest process (admission, exit 2).
LOCK_HELD_PREFIX = "Another run_test_gate.py invocation owns "
PYTEST_RUNNING_PREFIX = "Another pytest process is already running; wait for it to finish"
#: Every manifest field the nightly reads (this module and ``nightly_gate.py``). Each is a
#: ``run_test_gate.GateResult`` field; a test pins that.
MANIFEST_FIELDS: frozenset[str] = frozenset(
    {
        "wrapper_exit_code",
        "pytest_exit_code",
        "interrupted",
        "tree_changed",
        "error",
        "failed_nodeids",
        "flake_listed",
        "tested_tree",
        "label",
        "elapsed_seconds",
        "log_path",
        "junit_path",
        "collection_path",
        "worker_exit_log_path",
        "serial_pass",
    }
)
_RUN_ID = re.compile(r"\d{8}-\d{6}")
_OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_REPLACE_ATTEMPTS = 5
_REPLACE_PAUSE_SECONDS = 0.1
_LISTED_NODES = 20


@dataclass(frozen=True)
class MapOutcome:
    """What the nightly did with the test map on one night."""

    status: str
    detail: str
    path: str | None = None
    vouched_at: str | None = None


NOT_BUILT = MapOutcome(status="not-built", detail="AD-1391 S2 has not built the map capture")


@dataclass(frozen=True)
class NightlyStatus:
    """One night's record: ``status.json`` holds the latest, the ledger every one.

    ``gate_ran`` is False for a skipped night and for a re-vouch (main had not moved since the
    last green night, so that night's receipt still stands and ``vouched_from`` names it).
    Times are ISO 8601 with a zone and durations are seconds. Paths are where the nightly
    archived the run's files, outside the repository.
    """

    run_id: str
    trigger: str
    verdict: str
    started_at: str
    finished_at: str
    duration_seconds: float
    lock_wait_seconds: float
    commit: str | None
    tree: str | None
    gate_ran: bool
    vouched_from: str | None
    label: str | None
    wrapper_exit_code: int | None
    pytest_exit_code: int | None
    gate_seconds: float | None
    failed_nodeids: list[str] | None
    flake_listed: list[str] | None
    receipt: str | None
    receipt_sha256: str | None
    manifest: str | None
    map: MapOutcome
    consecutive_skipped: int
    consecutive_error: int
    error: str
    schema_version: int = SCHEMA_VERSION

    def payload(self) -> dict[str, Any]:
        """The record as JSON-ready data."""
        return asdict(self)


@dataclass(frozen=True)
class Classification:
    """A gate manifest read as ``green``, ``red``, ``error`` or ``busy``, with why."""

    verdict: str
    reason: str


def classify_manifest(manifest: Mapping[str, Any], *, receipt_written: bool) -> Classification:
    """Read one ``run_test_gate.py`` manifest.

    Busy (retry, never recorded): the wrapper refused admission because the gate lock was held
    (exit 4) or another pytest process was running (exit 2, when that is its first error).
    Error: an interrupted run, a changed tree, or a green exit that records failed nodes, has
    no failure record or wrote no receipt. Red: pytest exited 1 (failures) or 2 (a collection
    error), or the controller recorded failed nodes. Anything else that is not green is error.
    """
    wrapper = manifest.get("wrapper_exit_code")
    pytest_code = manifest.get("pytest_exit_code")
    text = manifest.get("error")
    error = text if isinstance(text, str) else ""
    failed = manifest.get("failed_nodeids")
    if wrapper == 4 and error.startswith(LOCK_HELD_PREFIX):
        return Classification("busy", "the gate lock is held")
    if wrapper == 2 and error.startswith(PYTEST_RUNNING_PREFIX):
        return Classification("busy", "another pytest process is running")
    if manifest.get("interrupted") is True:
        return Classification("error", "the gate was interrupted")
    if manifest.get("tree_changed") is True:
        return Classification("error", "the tree changed while the gate ran")
    if wrapper == 0:
        if failed:
            return Classification("error", "a green gate records failed nodes")
        if failed != []:
            # AD-1391 S4b-R1 (#1968): null is the wrapper's "unknown" (its failure record was
            # missing or unreadable); only [] means that no node failed.
            return Classification("error", "the gate exited 0 without its failure record")
        if not receipt_written:
            return Classification("error", "the gate exited 0 without its receipt")
        return Classification("green", "")
    if pytest_code in (1, 2) or (isinstance(failed, list) and failed):
        count = len(failed) if isinstance(failed, list) else "unknown"
        return Classification("red", f"pytest exited {pytest_code}; failed nodes: {count}")
    return Classification("error", f"the gate exited {wrapper}: {error or 'no error text'}")


def _next_streak(
    previous: Mapping[str, Any] | None, verdict: str, *, field: str, counted: str
) -> int:
    """``field``'s count after a night of ``verdict``: 0 unless the verdict is ``counted``."""
    if verdict != counted:
        return 0
    count = previous.get(field) if previous is not None else 0
    if type(count) is not int or count < 0:
        count = 0
    return count + 1


def next_consecutive_skipped(previous: Mapping[str, Any] | None, verdict: str) -> int:
    """The skipped-night count after a night of ``verdict``; ``previous`` is the last record."""
    return _next_streak(previous, verdict, field="consecutive_skipped", counted="skipped")


def next_consecutive_error(previous: Mapping[str, Any] | None, verdict: str) -> int:
    """The error-night count after a night of ``verdict``; ``previous`` is the last record."""
    return _next_streak(previous, verdict, field="consecutive_error", counted="error")


#: AD-1391 S4b-R2 (#1968): the record's keys (``NightlyStatus``'s fields, in order: 25) and the
#: ``map`` block's. ``validate_status`` refuses a record that lacks any of them.
RECORD_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(NightlyStatus))
MAP_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(MapOutcome))


def _is_seconds(value: object) -> bool:
    """A JSON number of seconds: no ``bool``, not negative, finite (NaN fails every comparison)."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value < float("inf")
    )


def _is_object_id(value: object) -> bool:
    return isinstance(value, str) and _OBJECT_ID.fullmatch(value) is not None


def _parse_time(value: object) -> datetime | None:
    """An ISO 8601 time that carries a zone, or None."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def validate_status(payload: object) -> list[str]:
    """Every rule the record breaks, one line each; [] when it is valid.

    AD-1391 S4b-R2 (#1968): a record that lacks a field is refused on that alone, so every other
    rule reads a complete record, and every field must hold its type (no ``bool`` passes for an
    ``int``). Keys beyond the schema's are not refused.
    """
    if not isinstance(payload, dict):
        return ["the record is not a JSON object"]
    missing = [name for name in RECORD_FIELDS if name not in payload]
    if missing:
        return [f"the record lacks {', '.join(missing)}"]
    problems: list[str] = []
    schema = payload["schema_version"]
    if type(schema) is not int or schema != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    verdict = payload["verdict"]
    if verdict not in VERDICTS:
        problems.append(f"verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
    trigger = payload["trigger"]
    if trigger not in TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(TRIGGERS)}")
    run_id = payload["run_id"]
    if not (isinstance(run_id, str) and _RUN_ID.fullmatch(run_id)):
        problems.append("run_id is not YYYYMMDD-HHMMSS")
    for name in ("started_at", "finished_at"):
        if _parse_time(payload[name]) is None:
            problems.append(f"{name} is not an ISO 8601 time with a zone")
    for name in ("duration_seconds", "lock_wait_seconds"):
        if not _is_seconds(payload[name]):
            problems.append(f"{name} is not a number of seconds")
    if payload["gate_seconds"] is not None and not _is_seconds(payload["gate_seconds"]):
        problems.append("gate_seconds is not a number of seconds")
    commit = payload["commit"]
    for name in ("commit", "tree"):
        if payload[name] is not None and not _is_object_id(payload[name]):
            problems.append(f"{name} is not an object id")
    if not isinstance(payload["gate_ran"], bool):
        problems.append("gate_ran is not a boolean")
    vouched_from = payload["vouched_from"]
    if vouched_from is not None and not (
        isinstance(vouched_from, str) and _RUN_ID.fullmatch(vouched_from)
    ):
        problems.append("vouched_from is not a run id")
    for name in ("label", "receipt", "manifest"):
        if payload[name] is not None and not isinstance(payload[name], str):
            problems.append(f"{name} is not a string")
    for name in ("wrapper_exit_code", "pytest_exit_code"):
        if payload[name] is not None and type(payload[name]) is not int:
            problems.append(f"{name} is not an exit code")
    for name in ("failed_nodeids", "flake_listed"):
        value = payload[name]
        if value is not None and not (
            isinstance(value, list) and all(isinstance(node, str) for node in value)
        ):
            problems.append(f"{name} is not a list of node ids")
    sha = payload["receipt_sha256"]
    if sha is not None and not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
        problems.append("receipt_sha256 is not a sha256")
    if not isinstance(payload["error"], str):
        problems.append("error is not a string")
    for field, counted in _STREAKS:
        count = payload[field]
        if type(count) is not int or count < 0:
            problems.append(f"{field} is not a count")
        elif (verdict == counted) != (count > 0):
            problems.append(f"{field} does not match the verdict")
    block = payload["map"]
    if not (isinstance(block, dict) and set(block) == set(MAP_FIELDS)):
        problems.append(f"map is not an object of {', '.join(MAP_FIELDS)}")
    else:
        map_status = block["status"]
        if map_status not in MAP_STATUSES:
            problems.append(f"map status {map_status!r} is not one of {', '.join(MAP_STATUSES)}")
        elif map_status in VOUCHED_MAP_STATUSES and verdict != "green":
            problems.append("a map is vouched on a night that is not green")
        if not isinstance(block["detail"], str):
            problems.append("map detail is not a string")
        for name in ("path", "vouched_at"):
            if block[name] is not None and not isinstance(block[name], str):
                problems.append(f"map {name} is not a string")
    if verdict == "green":
        if not _is_object_id(commit):
            problems.append("a green night names no commit")
        if payload["failed_nodeids"] != []:
            problems.append("a green night records failed nodes")
        if not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
            problems.append("a green night has no receipt sha256")
    elif verdict == "red" and not _is_object_id(commit):
        problems.append("a red night names no commit")
    return problems


def _checked_payload(status: NightlyStatus) -> dict[str, Any]:
    payload = status.payload()
    problems = validate_status(payload)
    if problems:
        raise ValueError("refusing an invalid nightly status: " + "; ".join(problems))
    return payload


def write_status(
    path: Path,
    status: NightlyStatus,
    *,
    replace: Callable[[Path, Path], None] = os.replace,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Replace ``path`` with ``status`` whole: a reader sees the old record or the new one.

    The temporary file is written in the same directory and fsynced before the replace, and is
    removed on every path. Windows refuses to replace a file another process holds open (a
    reader, for milliseconds), so a ``PermissionError`` is retried; any other error propagates.
    """
    payload = _checked_payload(status)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        for attempt in range(1, _REPLACE_ATTEMPTS + 1):
            try:
                replace(temporary, path)
                break
            except PermissionError:
                if attempt == _REPLACE_ATTEMPTS:
                    raise
                sleep(_REPLACE_PAUSE_SECONDS)
    finally:
        temporary.unlink(missing_ok=True)


def append_ledger(path: Path, status: NightlyStatus) -> None:
    """Append ``status`` as one line of the ledger, fsynced. Lines are never rewritten."""
    _append_line(path, _checked_payload(status))


def _append_line(path: Path, payload: Mapping[str, Any]) -> None:
    """Append ``payload`` as one JSON line, fsynced (both ledgers). Lines are never rewritten."""
    line = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() > 0:
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                # A crash mid-append left a torn last line: close it, so it stays one bad
                # line and this row stays readable.
                line = "\n" + line
        handle.write(line.encode("ascii"))
        handle.flush()
        os.fsync(handle.fileno())


def read_status(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """``(record, [])``; ``(None, [])`` when there is no record yet; ``(None, problems)``."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, []
    except (OSError, ValueError) as exc:
        return None, [f"unreadable: {exc}"]
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError) as exc:
        return None, [f"not JSON: {exc}"]
    problems = validate_status(payload)
    if problems:
        return None, problems
    return payload, []


def read_ledger(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The valid rows in file order, and how many non-blank lines are not valid rows."""
    return _read_rows(path, validate_status)


def _read_rows(
    path: Path, validate: Callable[[object], list[str]]
) -> tuple[list[dict[str, Any]], int]:
    """A JSON-lines ledger's rows that ``validate`` passes, in file order, and how many non-blank
    lines it does not pass (both ledgers)."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return [], 0
    rows: list[dict[str, Any]] = []
    bad = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            bad += 1
            continue
        if validate(row):
            bad += 1
            continue
        rows.append(row)
    return rows, bad


def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None


def ledger_ahead(
    payload: Mapping[str, Any] | None, rows: Sequence[Mapping[str, Any]]
) -> Mapping[str, Any] | None:
    """BF-1038 (#2040): the ledger's newest row when ``status.json`` is behind it, else None.

    ``rows`` are ``read_ledger``'s valid rows in file order, so the newest is the last. It is
    ahead when there is no record (``payload`` is None) or when its ``started_at`` is later than
    the record's, compared as times. An equal time is the record's own night and an earlier one
    an older night: the record stands. A time that does not parse is never ahead
    (``validate_status`` refuses one, so a valid row and record always parse).
    """
    if not rows:
        return None
    newest = rows[-1]
    if payload is None:
        return newest  # no status.json: the ledger's newest night is ahead
    row_started = _parse_time(newest.get("started_at"))
    status_started = _parse_time(payload.get("started_at"))
    if row_started is None or status_started is None:
        return None
    return newest if row_started > status_started else None


# ---------------------------------------------------------------------------
# AD-1391 P2a (#1968): the bisect record
# ---------------------------------------------------------------------------

#: One line per bisect, beside the nightly ledger. ``nightly_gate.py`` appends it after a red night
#: (or a manual ``--stage bisect``); the command line prints the newest one of a red night.
BISECT_LEDGER_NAME = "bisect-ledger.jsonl"
BISECT_SCHEMA_VERSION = 1
BISECT_TRIGGERS: tuple[str, ...] = ("red-night", "manual")
#: ``nightly_bisect.py``'s OUTCOMES, PHASES and VERDICTS; a test pins the three pairs equal.
BISECT_OUTCOMES: tuple[str, ...] = (
    "culprit",
    "not-reproduced",
    "good-fails",
    "unstable",
    "inconclusive",
    "out-of-budget",
    "no-range",
    "no-targets",
    "flake-listed",
    "error",
)
BISECT_PHASES: tuple[str, ...] = ("reproduce", "baseline", "search", "confirm")
BISECT_VERDICTS: tuple[str, ...] = ("good", "bad", "unclear", "stopped")
BISECT_STEP_FIELDS: tuple[str, ...] = (
    "commit", "phase", "verdict", "exit_code", "seconds", "failed", "detail"
)
#: What each outcome asks of whoever reads the red night (the red procedure,
#: docs/development/nightly-gate.md).
BISECT_NEXT: dict[str, str] = {
    "culprit": "revert that merge by pull request, then run --now nights until one is green",
    "not-reproduced": "the failing tests passed serially at the red commit: run one --now night",
    "good-fails": (
        "they fail at the green night's commit too, so no merge between the nights caused it: "
        "run one --now night"
    ),
    "unstable": "an answer did not repeat (a flake): run one --now night",
    "flake-listed": "every failed node is flake-listed: run one --now night",
    "inconclusive": "commits gave no answer: the manual bisect over the suspects",
    "out-of-budget": "the time ran out: the manual bisect over the suspects",
    "no-range": "nothing to search between the nights: the manual bisect",
    "no-targets": "the red night names no failed test file: read its wrapper log, then the manual bisect",
    "error": "the bisect failed (nightly-gate.log): the manual bisect",
}


@dataclass(frozen=True)
class BisectRecord:
    """One bisect: which red night it answers, what it asked and what it found.

    ``culprit`` is named only when ``outcome`` is ``culprit``; ``suspects`` are the commits still in
    doubt otherwise. ``steps`` holds one object per answer (``BISECT_STEP_FIELDS``). ``detail`` says
    why the outcome; ``error`` holds a fault, or a bisect worktree that was not removed.
    """

    bisect_id: str
    trigger: str
    red_run_id: str | None
    outcome: str
    good: str | None
    bad: str | None
    culprit: str | None
    suspects: list[str]
    targets: list[str]
    files: list[str]
    steps: list[dict[str, Any]]
    started_at: str
    finished_at: str
    detail: str
    temp_volume: str | None
    error: str
    schema_version: int = BISECT_SCHEMA_VERSION

    def payload(self) -> dict[str, Any]:
        """The record as JSON-ready data."""
        return asdict(self)


BISECT_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(BisectRecord))


def _is_strings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _step_problems(step: object) -> list[str]:
    """Every rule one step breaks."""
    if not (isinstance(step, dict) and set(step) == set(BISECT_STEP_FIELDS)):
        return [f"not an object of {', '.join(BISECT_STEP_FIELDS)}"]
    problems: list[str] = []
    if not _is_object_id(step["commit"]):
        problems.append("commit is not an object id")
    if step["phase"] not in BISECT_PHASES:
        problems.append(f"phase {step['phase']!r} is not one of {', '.join(BISECT_PHASES)}")
    if step["verdict"] not in BISECT_VERDICTS:
        problems.append(f"verdict {step['verdict']!r} is not one of {', '.join(BISECT_VERDICTS)}")
    if step["exit_code"] is not None and type(step["exit_code"]) is not int:
        problems.append("exit_code is not an exit code")
    if not _is_seconds(step["seconds"]):
        problems.append("seconds is not a number of seconds")
    if not _is_strings(step["failed"]):
        problems.append("failed is not a list of node ids")
    if not isinstance(step["detail"], str):
        problems.append("detail is not a string")
    return problems


def validate_bisect(payload: object) -> list[str]:
    """Every rule a bisect record breaks, one line each; [] when it is valid.

    As ``validate_status``: a record that lacks a field is refused on that alone, and every field
    must hold its type.
    """
    if not isinstance(payload, dict):
        return ["the bisect record is not a JSON object"]
    missing = [name for name in BISECT_FIELDS if name not in payload]
    if missing:
        return [f"the bisect record lacks {', '.join(missing)}"]
    problems: list[str] = []
    schema = payload["schema_version"]
    if type(schema) is not int or schema != BISECT_SCHEMA_VERSION:
        problems.append(f"schema_version is not {BISECT_SCHEMA_VERSION}")
    bisect_id = payload["bisect_id"]
    if not (isinstance(bisect_id, str) and _RUN_ID.fullmatch(bisect_id)):
        problems.append("bisect_id is not YYYYMMDD-HHMMSS")
    trigger = payload["trigger"]
    if trigger not in BISECT_TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(BISECT_TRIGGERS)}")
    red = payload["red_run_id"]
    if red is not None and not (isinstance(red, str) and _RUN_ID.fullmatch(red)):
        problems.append("red_run_id is not a run id")
    elif red is None and trigger == "red-night":
        problems.append("a red-night bisect names no red night")
    outcome = payload["outcome"]
    if outcome not in BISECT_OUTCOMES:
        problems.append(f"outcome {outcome!r} is not one of {', '.join(BISECT_OUTCOMES)}")
    for name in ("good", "bad", "culprit"):
        if payload[name] is not None and not _is_object_id(payload[name]):
            problems.append(f"{name} is not an object id")
    if (outcome == "culprit") != _is_object_id(payload["culprit"]):
        problems.append("culprit is named exactly when the outcome is culprit")
    for name in ("suspects", "targets", "files"):
        if not _is_strings(payload[name]):
            problems.append(f"{name} is not a list of strings")
    if _is_strings(payload["suspects"]) and not all(map(_is_object_id, payload["suspects"])):
        problems.append("suspects are not object ids")
    for name in ("started_at", "finished_at"):
        if _parse_time(payload[name]) is None:
            problems.append(f"{name} is not an ISO 8601 time with a zone")
    for name in ("detail", "error"):
        if not isinstance(payload[name], str):
            problems.append(f"{name} is not a string")
    volume = payload["temp_volume"]
    if volume is not None and not isinstance(volume, str):
        problems.append("temp_volume is not a string")
    steps = payload["steps"]
    if not isinstance(steps, list):
        problems.append("steps is not a list")
    else:
        for index, step in enumerate(steps):
            problems.extend(f"step {index}: {problem}" for problem in _step_problems(step))
    return problems


def append_bisect(path: Path, record: BisectRecord) -> None:
    """Append ``record`` as one line of the bisect ledger, fsynced; an invalid record is refused."""
    payload = record.payload()
    problems = validate_bisect(payload)
    if problems:
        raise ValueError("refusing an invalid bisect record: " + "; ".join(problems))
    _append_line(path, payload)


def read_bisects(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The bisect ledger's valid rows in file order, and how many non-blank lines are not."""
    return _read_rows(path, validate_bisect)


def bisect_lines(rows: Sequence[Mapping[str, Any]], run_id: str) -> list[str]:
    """The red-night report's lines for the red night ``run_id``: its newest bisect."""
    row = next((row for row in reversed(rows) if row.get("red_run_id") == run_id), None)
    if row is None:
        return [
            "  bisect: none recorded for this night yet "
            "(it runs after the night is recorded; see nightly-gate.log)"
        ]
    outcome = row["outcome"]
    head = f"  bisect {row['bisect_id']}: {outcome}"
    if outcome == "culprit":
        head += f" {row['culprit']}"
    lines = [
        f"{head} ({len(row['steps'])} answers)",
        f"  next: {BISECT_NEXT[outcome]} (the red procedure, docs/development/nightly-gate.md)",
    ]
    suspects = row["suspects"]
    if outcome != "culprit" and suspects:
        lines.append(f"  suspects: {len(suspects)}")
        lines.extend(f"  SUSPECT {commit}" for commit in suspects[:_LISTED_NODES])
        if len(suspects) > _LISTED_NODES:
            lines.append(f"  ... and {len(suspects) - _LISTED_NODES} more")
    if row["error"]:
        lines.append(f"  bisect error: {row['error']}")
    return lines


def _bisect_report(root: Path, run_id: str) -> list[str]:
    """A red night's bisect lines; an unreadable bisect ledger is reported, never fatal."""
    try:
        rows, _unreadable = read_bisects(root / BISECT_LEDGER_NAME)
    except OSError as exc:  # log-and-degrade: the merge check reads status.json, not this ledger
        return [f"  bisect: the bisect ledger is unreadable: {exc}"]
    return bisect_lines(rows, run_id)


def default_state_root(environ: Mapping[str, str]) -> Path | None:
    """``%LOCALAPPDATA%/ProbOS-gate/nightly``; None when ``LOCALAPPDATA`` is unset."""
    local = environ.get("LOCALAPPDATA")
    return Path(local) / "ProbOS-gate" / "nightly" if local else None


def describe(payload: Mapping[str, Any], *, now: datetime) -> list[str]:
    """The lines the command prints for a valid record."""
    lines = [
        f"nightly: {payload['verdict']} run={payload['run_id']} trigger={payload['trigger']} "
        f"commit={payload.get('commit') or 'unknown'} finished={payload['finished_at']} "
        f"map={payload['map']['status']}"
    ]
    if payload["verdict"] == "green" and payload["gate_ran"] is False:
        lines.append(
            f"  re-vouched from run {payload.get('vouched_from')}: "
            "main has not moved since that green night"
        )
    if payload["verdict"] == "red":
        failed = payload.get("failed_nodeids")
        listed = set(payload.get("flake_listed") or [])
        if failed is None:
            lines.append("  failed: unknown (the gate left no failure record)")
        else:
            lines.append(f"  failed: {len(failed)}, flake-listed: {len(listed)}")
            for nodeid in failed[:_LISTED_NODES]:
                suffix = " (flake-listed)" if nodeid in listed else ""
                lines.append(f"  FAILED {nodeid}{suffix}")
            if len(failed) > _LISTED_NODES:
                lines.append(f"  ... and {len(failed) - _LISTED_NODES} more")
        lines.append("  a red night: only a revert of the culprit, or a fix gated full, may merge")
    if payload["verdict"] == "error":
        lines.append(f"  error: {payload['error']}")
    skipped = payload["consecutive_skipped"]
    if skipped >= REPORT_SKIPPED_NIGHTS:
        lines.append(f"REPORT: {skipped} skipped nights in a row; tell the Captain (not blocking)")
    errors = payload["consecutive_error"]
    if errors >= REPORT_ERROR_NIGHTS:
        lines.append(f"REPORT: {errors} error nights in a row; tell the Captain (not blocking)")
    finished = _parse_time(payload["finished_at"])
    if finished is not None and now - finished > STALE_AFTER:
        hours = int((now - finished).total_seconds() // 3600)
        lines.append(
            f"STALE: the last nightly run finished {hours} h ago; "
            "the task may not be running (not blocking)"
        )
    return lines


def _ahead_line(
    path: Path, payload: Mapping[str, Any] | None, ahead: Mapping[str, Any]
) -> str:
    """BF-1038 (#2040): the line naming the two files' disagreement; it never blocks by itself."""
    newest = f"LEDGER AHEAD: the ledger's newest night {ahead['run_id']} ({ahead['verdict']})"
    if payload is None:
        return f"{newest}; there is no {path} (see nightly-gate.log)"
    return (
        f"{newest} started after the night in {path}, "
        f"{payload['run_id']} ({payload['verdict']}) (see nightly-gate.log)"
    )


def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape.

    A writer with no ``encoding`` attribute (an in-process caller's) is taken as UTF-8, as
    ``bf_corpus._say`` does (#1968 F5, repaired in BF-1038).
    """
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def main(
    arguments: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    now: datetime | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        description="AD-1391: the nightly full gate's record (--check-merge exits 3 on red)"
    )
    parser.add_argument(
        "--check-merge",
        action="store_true",
        help=(
            "exit 3 when status.json holds a red night, or when the ledger's newest night is "
            "red and started after it (or there is no status.json)"
        ),
    )
    parser.add_argument(
        "--state-root", type=Path, help="default: %%LOCALAPPDATA%%/ProbOS-gate/nightly"
    )
    args = parser.parse_args(arguments)
    root = args.state_root or default_state_root(os.environ if environ is None else environ)
    if root is None:
        _say("NIGHTLY STATUS UNREADABLE: LOCALAPPDATA is not set; pass --state-root")
        return EXIT_UNREADABLE
    path = root / STATUS_NAME
    payload, problems = read_status(path)
    if problems:
        for problem in problems:
            _say(f"NIGHTLY STATUS UNREADABLE: {path}: {problem}")
        return EXIT_UNREADABLE
    ledger = root / LEDGER_NAME
    try:
        rows, _unreadable = read_ledger(ledger)
    except OSError as exc:  # log-and-degrade: the ledger only adds a block
        rows = []  # no ledger evidence: status.json decides alone
        _say(f"nightly: the ledger is unreadable ({ledger}: {exc}); {STATUS_NAME} decides alone")
    ahead = ledger_ahead(payload, rows)
    if payload is None and ahead is None:
        _say(f"nightly: no status at {path} (the nightly has not run); not blocking")
        return EXIT_OK
    if payload is not None:
        for line in describe(payload, now=now or datetime.now(timezone.utc)):
            _say(line)
        if payload["verdict"] == "red":
            for line in _bisect_report(root, payload["run_id"]):
                _say(line)
    if ahead is not None:
        _say(_ahead_line(path, payload, ahead))
    if args.check_merge and payload is not None and payload["verdict"] == "red":
        _say("check-merge: BLOCKED (the last nightly is red)")
        return EXIT_RED
    if args.check_merge and ahead is not None and ahead["verdict"] == "red":
        _say(
            f"check-merge: BLOCKED (the ledger's newest night {ahead['run_id']} is red "
            f"and {STATUS_NAME} does not hold it)"
        )
        return EXIT_RED
    if args.check_merge:
        _say("check-merge: not blocked")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
