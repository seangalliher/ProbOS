"""BF-1017 S4 (#1909): the Bridge Alert state file.

``BridgeAlertService`` keeps AD-580's suppression (dismissed, marked done, muted), the last detection of keys marked
done or standing, and the standing divergence advisories in memory, in the times of its monotonic clock. This module
writes them to one JSON document in wall-clock times and reads them back.

Times. With ``wall_now`` and ``mono_now`` read together, a monotonic time ``t`` is written as
``wall_now + (t - mono_now)``. A stored past time ``w`` is read as ``mono_now - max(0.0, wall_now - w)``. A stored
dismissal expiry ``w`` is read as ``mono_now + (w - wall_now)`` and dropped when it is not after ``wall_now``.

Failures. ``load`` returns an empty state for a missing file and raises nothing. It logs at ERROR a file it cannot
read, and a file it cannot decode as version 1, which it tries to rename to the first name of ``<name>.corrupt``,
``<name>.corrupt.1``, and on, that does not exist when checked; when that fails the file stays in place. It drops a
record with a bad field and logs the count at WARNING. ``save`` logs a failed write at WARNING and tries to delete its
temporary file; a delete that fails leaves that file. A failure of ``os.fdopen`` can leave its descriptor open; while
it is open, the delete fails on Windows (the file stays) and removes the name on POSIX.
"""

from __future__ import annotations

import contextlib
import json
import logging
import math
import os
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

STATE_FILENAME = "bridge_alert_state.json"
STATE_VERSION = 1
#: The sections of version 1 and the JSON type of each; a missing section is empty.
_SECTIONS: dict[str, type] = {
    "dismissed": dict,
    "resolved": dict,
    "muted": list,
    "last_detected": dict,
    "divergence_standing": dict,
}


@dataclass(frozen=True)
class StandingFields:
    """One standing divergence advisory (``bridge_alerts._DivergenceStanding``), in monotonic times."""

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
    thread_id: str | None


@dataclass
class AlertState:
    """What the file holds, in monotonic times."""

    dismissed: dict[str, float] = field(default_factory=dict)  # key -> expiry
    resolved: dict[str, float] = field(default_factory=dict)  # key -> time marked done
    muted: set[str] = field(default_factory=set)
    last_detected: dict[str, float] = field(default_factory=dict)
    standing: dict[str, StandingFields] = field(default_factory=dict)


class StateFileError(ValueError):
    """The document is not version 1 of this format."""


def _number(value: Any) -> float:
    """``value`` as a float when it is a finite int or float that is not a bool; else ValueError."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"not a number: {value!r}")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError("out of range") from None
    if not math.isfinite(number):
        raise ValueError(f"not finite: {value!r}")
    return number


def encode(state: AlertState, *, wall_now: float, mono_now: float) -> dict[str, Any]:
    """The version 1 document of ``state``. A dismissal whose expiry is not after ``mono_now`` is left out."""

    def wall(t: float) -> float:
        return wall_now + (t - mono_now)

    return {
        "version": STATE_VERSION,
        "written_at": wall_now,
        "dismissed": {key: wall(t) for key, t in state.dismissed.items() if t > mono_now},
        "resolved": {key: wall(t) for key, t in state.resolved.items()},
        "muted": sorted(state.muted),
        "last_detected": {key: wall(t) for key, t in state.last_detected.items()},
        "divergence_standing": {
            key: {
                "departments": list(record.departments),
                "similarity": record.similarity,
                "raised_at": wall(record.raised_at),
                "last_detected": wall(record.last_detected),
                "thread_id": record.thread_id,
            }
            for key, record in state.standing.items()
        },
    }


def _standing(raw: Any, past: Callable[[Any], float]) -> StandingFields:
    if not isinstance(raw, dict):
        raise ValueError("not an object")
    departments = raw["departments"]
    if not isinstance(departments, list) or not all(isinstance(d, str) for d in departments):
        raise ValueError("departments is not a list of strings")
    thread_id = raw.get("thread_id")
    if thread_id is not None and not isinstance(thread_id, str):
        raise ValueError("thread_id is not a string")
    return StandingFields(
        departments=tuple(departments),
        similarity=_number(raw["similarity"]),
        raised_at=past(raw["raised_at"]),
        last_detected=past(raw["last_detected"]),
        thread_id=thread_id,
    )


def decode(document: Any, *, wall_now: float, mono_now: float) -> tuple[AlertState, int]:
    """``document`` read as version 1, and the number of records dropped for a bad field.

    Raises ``StateFileError`` when the root is not an object, ``version`` is not the int 1, or a section is not of its
    JSON type.
    """
    if not isinstance(document, dict):
        raise StateFileError("the root is not an object")
    version = document.get("version")
    if type(version) is not int or version != STATE_VERSION:
        raise StateFileError(f"version {version!r} is not {STATE_VERSION}")
    for name, kind in _SECTIONS.items():
        if not isinstance(document.get(name, kind()), kind):
            raise StateFileError(f"{name} is not a JSON {'object' if kind is dict else 'array'}")

    def past(value: Any) -> float:
        return mono_now - max(0.0, wall_now - _number(value))

    state = AlertState()
    dropped = 0
    for key, value in document.get("dismissed", {}).items():
        try:
            remaining = _number(value) - wall_now
        except ValueError:
            dropped += 1
            continue
        if remaining > 0:
            state.dismissed[key] = mono_now + remaining
    for name, into in (("resolved", state.resolved), ("last_detected", state.last_detected)):
        for key, value in document.get(name, {}).items():
            try:
                into[key] = past(value)
            except ValueError:
                dropped += 1
    for key in document.get("muted", []):
        if isinstance(key, str):
            state.muted.add(key)
        else:
            dropped += 1
    for key, value in document.get("divergence_standing", {}).items():
        try:
            state.standing[key] = _standing(value, past)
        except (KeyError, ValueError):
            dropped += 1
    return state, dropped


def _set_aside(path: Path) -> Path | None:
    """Rename ``path`` to the first of ``<name>.corrupt``, ``<name>.corrupt.1``, ... that does not exist when checked
    (``os.replace`` overwrites a name created after the check); None when a check or the rename fails (``path`` stays)."""
    try:
        aside = path.with_name(path.name + ".corrupt")
        number = 0
        while aside.exists():
            number += 1
            aside = path.with_name(f"{path.name}.corrupt.{number}")
        os.replace(path, aside)
    except OSError:
        logger.error("BF-1017 S4: the undecodable state file %s could not be renamed", path, exc_info=True)
        return None
    return aside


def load(path: Path, *, wall_now: float, mono_now: float) -> AlertState:
    """The state in ``path``, or an empty state for a file that is missing or that it cannot use (module docstring)."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return AlertState()
    except OSError:
        logger.error(
            "BF-1017 S4: cannot read the Bridge Alert state file %s; starting with no stored state, so alerts are "
            "raised again",
            path,
            exc_info=True,
        )
        return AlertState()
    try:
        state, dropped = decode(json.loads(raw.decode("utf-8")), wall_now=wall_now, mono_now=mono_now)
    except Exception as exc:
        aside = _set_aside(path)
        kept = f"kept as {aside.name}" if aside is not None else "left in place; the next write replaces it"
        logger.error(
            "BF-1017 S4: the Bridge Alert state file %s cannot be decoded (%s: %s); %s; starting with no stored "
            "state, so alerts are raised again",
            path,
            type(exc).__name__,
            exc,
            kept,
        )
        return AlertState()
    if dropped:
        logger.warning(
            "BF-1017 S4: %d record(s) of the Bridge Alert state file %s had a bad field and were dropped", dropped, path
        )
    return state


def save(path: Path, document: dict[str, Any]) -> bool:
    """Write ``document`` to ``path`` through a temporary file in its directory and ``os.replace``.

    Returns True when the file was replaced. On a failure it logs a WARNING, tries to delete the temporary file and
    returns False. A delete that fails leaves the temporary file. A failure of ``os.fdopen`` can leave the descriptor
    open; while it is open, the delete fails on Windows (the file stays) and removes the name on POSIX.
    """
    tmp: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(document, handle, sort_keys=True)
        os.replace(tmp, path)
        return True
    except Exception:
        logger.warning(
            "BF-1017 S4: the Bridge Alert state file %s was not written; the next write tries again", path, exc_info=True
        )
        if tmp is not None:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
        return False
