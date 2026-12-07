# BF-1017 S4 (#1909): Bridge Alert suppression and standing divergence advisories persist across a restart

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017e), saved by the orchestrator
**Status:** Drafted on `847bcd0b` (S3 on S2 on S1); re-matched at merged main `f1ddf1d1` (S1+S2+S3 and the nightly capture repairs), where each block of Sections 2a to 5 matches once. Builds on `f1ddf1d1`.
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017s4v), saved by the orchestrator
**Number:** BF-1017 (#1909), already allocated; this slice allocates none. Slice S4 of the BF-1017/BF-1024 wave, with its own gate and diff review.
**Dependencies:** S1 (`_should_emit` order), S2 (`_DivergenceStanding`, `check_divergence`), S3 (`record_divergence_post`, `_divergence_in_flight`, `post_bridge_alert`), BF-691/BF-712 (injected clock).
**Estimated tests:** 1 new file, 21 functions (31 cases). Tests changed knowingly in 2 files (the file-write census).

---

## 1. Problem

At `847bcd0b`, `BridgeAlertService` (`src/probos/bridge_alerts.py:123`) keeps AD-580's dismissed, marked-done and muted state and `_last_detected` (`:165-168`), and S2's standing records (`:173`), in memory. All of these times come from the service's monotonic clock (`:135`, `:154`). The one production instance is built in `init_communication` (`src/probos/startup/communication.py:627-635`) with no path. After a restart these maps are empty, so:
- a muted, dismissed or marked-done key raises again at its next detection;
- a divergence key opens a new Ward Room thread, which is the S3 limit "Records and threads are not linked across a restart until S4".

Standing records are deleted at `:246` (marked done) and `:845` (a first raise that was not posted); Grep `_divergence_standing` shows no other deletion.

## 2. Solution

- New module `src/probos/bridge_alert_state.py` owns the file: the version 1 document, `encode`, `decode`, `load` and `save`.
- `BridgeAlertService` takes `state_path`, `wall_clock` and `state_write_interval`, and loads at construction.
- The service writes at each AD-580 mutator, and in `record_divergence_post` after a post reported as a string. From `_should_emit` it writes at most once per interval, and only for keys marked done or standing. `save_state()` writes on demand.
- `init_communication` passes `data_dir / "bridge_alert_state.json"`. `shutdown()` calls `save_state()` after the proactive loop stops, outside a rollback, when the service has that method (D7).
- `RESET_TIERS[3]` (`probos reset --full`) deletes the file, with `ward_room.db`, whose threads its standing records name.

Rejected:
- SQLite through ConnectionFactory: the mutators are synchronous (`records_history_watch.py:55-62`). An async store forces fire-and-forget writes or an API change.
- A config field for the path or the interval: no consumer tunes them, and reverting the commit undoes the slice.
- Storing `_recent` (the cooldown): it changes post-restart behaviour for every producer, which #1909 does not ask for.
- Writing the record at the raise: after a crash before the report, the file would hold an advisory that was never posted.
- `asyncio.to_thread` writes: they would need ordering and a lock. The file is small, and `image_budget_store.save` runs synchronously on each mutation (`image_policy.py:181,190-203`).
- fsync: it adds latency on the event loop. A torn file after a power loss reads as undecodable and is handled as a corrupt file (D9).
- An explicit `load()` call: a service built without it would overwrite the file at its first write.
- Turning the service's writes off at the start of a rollback: those writes record a Captain's change or a thread that exists in `ward_room.db`, which a rollback keeps; without them the next boot opens a second thread for the same standing advisory.
- Deleting the file at reset tier 2: tier 2 keeps `ward_room.db`, so the stored thread ids stay valid, and the muted and dismissed keys are the Captain's settings.
- Pruning `_last_detected`: `_is_suppressed` reads `.get(key, resolved_at)` (`:224`), so dropping an entry changes the clean period of a key marked done later.

## 3. Decisions

- **D1, the file.**
  - Path: `data_dir / STATE_FILENAME`, where `STATE_FILENAME = "bridge_alert_state.json"`.
  - Document: `{"version": 1, "written_at": w, "dismissed": {key: w_expiry}, "resolved": {key: w}, "muted": [key], "last_detected": {key: w}, "divergence_standing": {key: {"departments": [str], "similarity": f, "raised_at": w, "last_detected": w, "thread_id": str|null}}}`.
  - All times are wall-clock seconds. `muted` is sorted and keys are written sorted.
- **D2, what is written.**
  - Dismissals whose expiry is after the service clock's `now`.
  - All of `_resolved` and `_muted`.
  - `_last_detected` for keys in `_resolved` or in the written standing records.
  - The standing records left after the prune (D8), with each record whose raise has an unreported post (an entry in `_divergence_in_flight`) replaced by the record that raise replaced. This is followed until a reported record or None; None leaves the key out.
  - Not written: `_recent`, `_divergence_in_flight`, `_alert_log`.
- **D3, time.** One `wall_clock()` read and one `clock()` read per write and per load.
  - A monotonic time t is written as `wall_now + (t - mono_now)`.
  - A stored past time w is read as `mono_now - max(0.0, wall_now - w)`, so a w after `wall_now` reads as `mono_now`.
  - A dismissal expiry w is read as `mono_now + (w - wall_now)` and dropped when not after `wall_now`.
  - Downtime counts as elapsed time toward the clean period, the dismissal and the standing period.
- **D4, a loaded key's first detection.**
  - S1's `_should_emit` runs unchanged. `_is_suppressed` reads `self._clock()` (`:207`) against the converted expiry, and against the converted last detection, or the marked-done time when no detection is stored.
  - Then the stamp (`:185`). Then the cooldown, which passes because `_recent` is empty after a restart.
  - Past those checks, `check_divergence` reads `now = self._clock()` (`:786`) and S2's `raise_reason` judges the converted record:
    - a lapse opens a new advisory with no thread;
    - a similarity move past the band, a changed department set, or `now - raised_at >= divergence_standing_period` raises an update into the stored `thread_id`;
    - otherwise the detection is held.
  - S3's router opens a new thread when the stored thread refuses the post.
- **D5, writes.**
  - `dismiss_alert`, `resolve_alert`, `mute_alert` and `unmute_alert` write after their change.
  - `record_divergence_post` writes after a post reported as a string, once the raise's record holds the thread. A post reported as None writes nothing: D2 already writes an unreported raise as the record it replaced, and S3's re-chain and undo leave that view as it was (the key's record, or the key left out).
  - `check_divergence`'s raise does not write.
  - `save_state()` writes.
  - The expiry deletions inside `_is_suppressed` reach the file at the next write.
- **D6, throttle.** `_should_emit` calls `_state_detected(dedup_key)` after its stamp. That writes when the key is in `_resolved` or `_divergence_standing` and `self._clock() - self._state_written_at >= state_write_interval` (default 60.0 s). A held detection's `record.last_detected` (`:800`) reaches the file at the next write.
- **D7, shutdown.** `startup/shutdown.py` calls `save_state()` on `runtime.bridge_alerts` after the proactive loop block, when the call is not a rollback and the service has the method.
  - A rollback calls no `save_state()`; the `shutdown()` docstring names it among what a rollback skips. Writes the service makes itself before or during the rollback stand: a mutator's write records a Captain's change, and a string report records a thread that exists in `ward_room.db`, which a rollback keeps. Without that record the next boot opens a second thread for the same standing advisory.
  - The method check: `ProbOSRuntime.stop()` imports `startup/shutdown.py` inside the function (`runtime.py:4395`; `startup/rollback.py:93` likewise). The first stop after an upgrade therefore runs this code against the `BridgeAlertService` class the vessel booted with, which has no `save_state`. That stop writes no state file and runs the rest of the teardown (the BF-291 case, `_memory_field`).
  - `ProbOSRuntime` owns `bridge_alerts` (`runtime.py:1121`).
- **D8, prune.** Each write first drops standing records with `now - record.last_detected >= divergence_standing_period`, on the service clock. `raise_reason` gives such a record "new": no thread and no note, which is what an absent record gives. `_dismissed`, `_resolved`, `_muted` and `_last_detected` are not pruned.
- **D9, failures.**
  - Missing file: empty state, nothing logged.
  - OSError on read: ERROR, empty state, file left in place.
  - Undecodable bytes, a non-object root, a `version` other than the int 1, or a section of the wrong JSON type: ERROR, the file is renamed to the first name among `<name>.corrupt`, `<name>.corrupt.1`, ... that does not exist when checked, empty state. When a check or the rename fails, the file stays in place (a second ERROR) and the next write replaces it.
  - A record with a bad field (not a finite number, a non-string department or `thread_id`, a missing key other than `thread_id`): dropped, with one WARNING giving the count. An absent `thread_id` reads as None; `encode` always writes the key.
  - A failed encode or write: WARNING, and the next write tries again. After a failed write `save` tries to delete the temporary file; a delete that fails leaves it. A failure of `os.fdopen` after `mkstemp` can leave the descriptor open; while it is open, the delete fails on Windows (the file stays) and removes the name on POSIX.
  - An empty state means alerts are raised.
- **D10, wiring.** New keyword-only parameters `state_path: Path | None = None`, `wall_clock: Callable[[], float] = time.time` and `state_write_interval: float = 60.0`. When `state_path` is None, nothing is read or written. No config field.
- **D11, test doubles.** The class-level `_state_path: Path | None = None` lets the `__new__` doubles (`test_ad583f`, `test_ad583g`, `test_social_verification` x2) run `_should_emit`: `_state_detected` returns before it reads any other attribute.

## Section 1: `src/probos/bridge_alert_state.py` (new file)

```python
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
```

## Section 2: `src/probos/bridge_alerts.py`

### 2a. Imports (approximately :14-21)

SEARCH:
```
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
```
REPLACE:
```
import logging
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from probos import bridge_alert_state

if TYPE_CHECKING:
```

### 2b. Class-level default (approximately :135)

SEARCH:
```
    _clock: Callable[[], float] = staticmethod(time.monotonic)

    def __init__(
```
REPLACE:
```
    _clock: Callable[[], float] = staticmethod(time.monotonic)
    # BF-1017 S4 (#1909): no state file for an instance built with ``__new__``; ``_state_detected`` and
    # ``_write_state`` return before they read another attribute.
    _state_path: Path | None = None

    def __init__(
```

### 2c. Signature (approximately :146-148; S2's region)

SEARCH:
```
        divergence_similarity_band: float = 0.15,
        divergence_standing_period: float = 86400.0,
    ) -> None:
```
REPLACE:
```
        divergence_similarity_band: float = 0.15,
        divergence_standing_period: float = 86400.0,
        state_path: Path | None = None,
        wall_clock: Callable[[], float] = time.time,
        state_write_interval: float = 60.0,
    ) -> None:
```

### 2d. Constructor tail (approximately :175-177; S3's region)

SEARCH:
```
        self._divergence_in_flight: dict[str, tuple[_DivergenceStanding, _DivergenceStanding | None]] = {}

    def _should_emit(self, dedup_key: str) -> bool:
```
REPLACE:
```
        self._divergence_in_flight: dict[str, tuple[_DivergenceStanding, _DivergenceStanding | None]] = {}
        # BF-1017 S4 (#1909): the state file (None: memory only), its wall clock, and the write throttle.
        self._state_path = state_path
        self._wall_clock = wall_clock
        self._state_write_interval = state_write_interval
        self._state_written_at = float("-inf")  # service clock time of the last write attempt
        if state_path is not None:
            self._load_state(state_path)

    def _should_emit(self, dedup_key: str) -> bool:
```

### 2e. `_should_emit` (approximately :185-187; S1's region)

SEARCH:
```
        self._last_detected[dedup_key] = now
        if suppressed:
            return False
```
REPLACE:
```
        self._last_detected[dedup_key] = now
        self._state_detected(dedup_key)  # BF-1017 S4: a throttled write for a key marked done or standing
        if suppressed:
            return False
```

### 2f. The four mutators (approximately :239, :246, :251, :256; :246 is S2's region)

SEARCH:
```
        self._dismissed[dedup_key] = self._clock() + duration
        logger.info("Alert dismissed: %s for %.0fs", dedup_key, duration)
```
REPLACE:
```
        self._dismissed[dedup_key] = self._clock() + duration
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert dismissed: %s for %.0fs", dedup_key, duration)
```
SEARCH:
```
        self._divergence_standing.pop(dedup_key, None)
        logger.info("Alert resolved: %s", dedup_key)
```
REPLACE:
```
        self._divergence_standing.pop(dedup_key, None)
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert resolved: %s", dedup_key)
```
SEARCH:
```
        self._muted.add(dedup_key)
        logger.info("Alert muted: %s", dedup_key)
```
REPLACE:
```
        self._muted.add(dedup_key)
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert muted: %s", dedup_key)
```
SEARCH:
```
        self._muted.discard(dedup_key)
        logger.info("Alert unmuted: %s", dedup_key)
```
REPLACE:
```
        self._muted.discard(dedup_key)
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert unmuted: %s", dedup_key)
```

### 2g. The state methods (approximately :313-316)

SEARCH:
```
        matches = [k for k in sorted(all_keys) if pattern in k]
        return matches

    # --- Signal processors ---
```
REPLACE:
```
        matches = [k for k in sorted(all_keys) if pattern in k]
        return matches

    # --- BF-1017 S4 (#1909): the state file (probos.bridge_alert_state) ---

    def save_state(self) -> None:
        """Write the state file now (``startup/shutdown.py`` calls it). Without a state path it does nothing."""
        self._write_state()

    def _state_detected(self, dedup_key: str) -> None:
        """``_should_emit`` stamped a detection of ``dedup_key``. Write when the key is marked done or standing and the
        last write attempt is at least ``state_write_interval`` old on the service clock."""
        if self._state_path is None:
            return
        if dedup_key not in self._resolved and dedup_key not in self._divergence_standing:
            return
        if self._clock() - self._state_written_at < self._state_write_interval:
            return
        self._write_state()

    def _settled_standing(self) -> dict[str, _DivergenceStanding]:
        """The standing records, each raise whose post is unreported (``_divergence_in_flight``) replaced by the record
        it replaced, followed until a reported record or None (the key is then left out)."""
        replaced_by = {id(raised): replaced for raised, replaced in self._divergence_in_flight.values()}
        settled: dict[str, _DivergenceStanding] = {}
        for key, record in self._divergence_standing.items():
            current: _DivergenceStanding | None = record
            while current is not None and id(current) in replaced_by:
                current = replaced_by[id(current)]
            if current is not None:
                settled[key] = current
        return settled

    def _write_state(self) -> None:
        """Drop the lapsed standing records, then write the state file. Encode and write failures are logged at
        WARNING; the next write tries again."""
        if self._state_path is None:
            return
        try:
            now = self._clock()
            lapsed = [
                key
                for key, record in self._divergence_standing.items()
                if now - record.last_detected >= self._divergence_standing_period
            ]
            for key in lapsed:
                del self._divergence_standing[key]
            standing = self._settled_standing()
            kept = set(self._resolved) | set(standing)
            state = bridge_alert_state.AlertState(
                dismissed=dict(self._dismissed),
                resolved=dict(self._resolved),
                muted=set(self._muted),
                last_detected={key: self._last_detected[key] for key in kept if key in self._last_detected},
                standing={
                    key: bridge_alert_state.StandingFields(
                        departments=record.departments,
                        similarity=record.similarity,
                        raised_at=record.raised_at,
                        last_detected=record.last_detected,
                        thread_id=record.thread_id,
                    )
                    for key, record in standing.items()
                },
            )
            document = bridge_alert_state.encode(state, wall_now=self._wall_clock(), mono_now=now)
        except Exception:
            logger.warning("BF-1017 S4: the Bridge Alert state was not encoded; the next write tries again", exc_info=True)
            return
        self._state_written_at = now
        bridge_alert_state.save(self._state_path, document)

    def _load_state(self, path: Path) -> None:
        """Fill the maps from the state file (``bridge_alert_state.load`` returns an empty state for a file it cannot
        use)."""
        state = bridge_alert_state.load(path, wall_now=self._wall_clock(), mono_now=self._clock())
        self._dismissed.update(state.dismissed)
        self._resolved.update(state.resolved)
        self._muted.update(state.muted)
        self._last_detected.update(state.last_detected)
        for key, fields in state.standing.items():
            self._divergence_standing[key] = _DivergenceStanding(
                departments=fields.departments,
                similarity=fields.similarity,
                raised_at=fields.raised_at,
                last_detected=fields.last_detected,
                thread_id=fields.thread_id,
            )

    # --- Signal processors ---
```

### 2h. `record_divergence_post` (approximately :837-846; S3's region)

The None branch is unchanged (D5).

SEARCH:
```
        latest ``_recent`` stamp). An alert without an entry here (not raised by ``check_divergence``, or reported
        before) changes nothing. No clock is read.
        """
        entry = self._divergence_in_flight.pop(alert.id, None)
        if entry is None:
            return
        raised, replaced = entry
        if thread_id is not None:
            raised.thread_id = thread_id or None  # BF-1017 S3 r1: "" is a post whose thread id could not be read
            return
```
REPLACE:
```
        latest ``_recent`` stamp). An alert without an entry here (not raised by ``check_divergence``, or reported
        before) changes nothing. BF-1017 S4 (#1909): after a string the service attempts a write of the state file
        (both clocks are read when there is a state path); the write carries the raise's thread while the raise's
        record is its key's settled record (``_settled_standing``). None writes nothing: ``_settled_standing``
        already writes each unreported raise as the record it replaced, and the steps above keep what it gives.
        """
        entry = self._divergence_in_flight.pop(alert.id, None)
        if entry is None:
            return
        raised, replaced = entry
        if thread_id is not None:
            raised.thread_id = thread_id or None  # BF-1017 S3 r1: "" is a post whose thread id could not be read
            self._write_state()  # BF-1017 S4 (#1909): write the settled state (see the docstring)
            return
```

## Section 3: `src/probos/startup/communication.py` (approximately :624-636; S2's region for the second block)

SEARCH:
```
    if config.bridge_alerts.enabled and ward_room:
        from probos.bridge_alerts import BridgeAlertService
```
REPLACE:
```
    if config.bridge_alerts.enabled and ward_room:
        from probos.bridge_alert_state import STATE_FILENAME
        from probos.bridge_alerts import BridgeAlertService
```
SEARCH:
```
            divergence_standing_period=config.bridge_alerts.divergence_standing_period,
        )
        logger.info("bridge-alerts started")
```
REPLACE:
```
            divergence_standing_period=config.bridge_alerts.divergence_standing_period,
            state_path=data_dir / STATE_FILENAME,  # BF-1017 S4 (#1909): read at construction
        )
        logger.info("bridge-alerts started")
```

## Section 4: `src/probos/startup/shutdown.py` (approximately :961-964 and :1694-1696)

SEARCH:
```
    in this same order, and persists nothing: no session consolidation, no AD-820
    integrity marker, no knowledge-store or working-memory write, no "Entering Stasis"
    post, no proactive-cooldown write and no Night Orders expiry, because none of those is
    a release and a boot that never completed has no session to record. The one record it
```
REPLACE:
```
    in this same order, and persists nothing: no session consolidation, no AD-820
    integrity marker, no knowledge-store or working-memory write, no "Entering Stasis"
    post, no proactive-cooldown write, no Bridge Alert ``save_state()`` and no Night Orders
    expiry, because none of those is a release and a boot that never completed has no
    session to record. (A write the Bridge Alert service makes itself during the rollback,
    at a Captain's change or a reported post, stands: BF-1017 S4.) The one record it
```
SEARCH:
```
        runtime.proactive_loop = None

    # AD-471: Stop watch manager and expire Night Orders
```
REPLACE:
```
        runtime.proactive_loop = None

    # BF-1017 S4 (#1909): write the Bridge Alert state after the proactive loop, the divergence producer, has stopped.
    # Not in a rollback (see the docstring). getattr: ProbOSRuntime.stop() imports this module inside the function
    # (runtime.py), so the first stop after an upgrade runs this code against the BridgeAlertService class the
    # vessel booted with, which has no save_state; that stop writes no state file and goes on (the BF-291 case).
    _save_bridge_alert_state = getattr(getattr(runtime, "bridge_alerts", None), "save_state", None)
    if not rollback and callable(_save_bridge_alert_state):
        _save_bridge_alert_state()

    # AD-471: Stop watch manager and expire Night Orders
```

## Section 4b: `src/probos/__main__.py` (approximately :2825 and :2925)

SEARCH:
```
        "files": ["ward_room.db", "workforce.db"],
        "dirs": ["ship-records", "scout_reports"],
        "archive_first": ["ward_room.db"],
```
REPLACE:
```
        # BF-1017 S4 (#1909): the Bridge Alert state names Ward Room threads, so it goes with ward_room.db
        "files": ["ward_room.db", "workforce.db", "bridge_alert_state.json"],
        "dirs": ["ship-records", "scout_reports"],
        "archive_first": ["ward_room.db"],
```
SEARCH:
```
        "workforce.db": "Workforce data",
        "ship-records": "Ship's Records",
```
REPLACE:
```
        "workforce.db": "Workforce data",
        "bridge_alert_state.json": "Bridge Alert state",
        "ship-records": "Ship's Records",
```

## Section 4c: `docs/architecture/lessons.md` (approximately :289)

SEARCH:
```
| Reset tier 3 (`--full`) | `ward_room.db`, `workforce.db`, `ship-records/`, `scout_reports/` |
```
REPLACE:
```
| Reset tier 3 (`--full`) | `ward_room.db`, `workforce.db`, `bridge_alert_state.json`, `ship-records/`, `scout_reports/` |
```

## Section 5: the file-write census (tests changed knowingly)

### 5a. `tests/fixtures/ad1346_file_write_census.py` (approximately :237)

SEARCH:
```
    # Agent-attributed (D239, D269, D274): M3e4d's (register R113, R136).
    "src/probos/avatars/proposal_history.py": _AGENT_ATTRIBUTED_FILE,
```
REPLACE:
```
    # BF-1017 S4 (#1909): the ship's (D239).
    "src/probos/bridge_alert_state.py": System(SHIP, "save writes the suppression state and standing divergence advisories of BridgeAlertService: dedup keys, wall-clock times, similarities, department names and Ward Room thread ids, with no author id (D239), through a temporary file it tries to delete after a failed write; load tries to rename an undecodable file aside"),
    # Agent-attributed (D239, D269, D274): M3e4d's (register R113, R136).
    "src/probos/avatars/proposal_history.py": _AGENT_ATTRIBUTED_FILE,
```

### 5b. `tests/test_ad1346_admission_file_write_census.py` (approximately :167-186)

The scan finds four points in the new module: `os.fdopen(fd, "w", ...)`, `os.replace` twice, and `os.unlink`.

SEARCH:
```
    assert len(found) == 77, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 72, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72
```
REPLACE:
```
    assert len(found) == 78, len(found)  # AD-1378: 74 on main after S0; S1's hearing listener, S2's recording store and S2b L6b1's skill nature ledger each add one file; BF-1017 S4 (#1909) adds bridge_alert_state.py
    kinds = Counter(_kind(cover) for cover in FILE_WRITE_FILES.values())
    assert kinds == {"Pending M3e4d": 3, "System": 73, "OutsideRuntime": 2}, kinds  # AD-1378 S1 (#1935), S2 L2 and S2b L6b1: System 69 -> 72; BF-1017 S4: 72 -> 73
```
SEARCH:
```
        "unlink": 71,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 26,
        "rename": 2,
        "open": 22,
        "fdopen": 10,
```
REPLACE:
```
        # BF-1017 S4 (#1909) (bridge_alert_state.py): unlink +1 (the temporary file), replace +2 (save, _set_aside), fdopen +1.
        "unlink": 72,
        "rmtree": 16,
        "copy2": 2,
        "copyfile": 1,
        "copytree": 1,
        "replace": 28,
        "rename": 2,
        "open": 22,
        "fdopen": 11,
```

## Section 6: `tests/test_bf1017_alert_persistence.py` (new file)

```python
"""BF-1017 S4 (#1909): the Bridge Alert state survives a restart.

``BridgeAlertService`` writes AD-580's suppression and the standing divergence advisories to
``bridge_alert_state.json`` in wall-clock times (``probos.bridge_alert_state``). A second service over the same file
reads them back into its own monotonic times: each restart below builds one whose monotonic clock starts at 50.0
(the first starts at 1000.0) and advances the shared wall clock by the downtime.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.bridge_alerts import BridgeAlertService
from tests.test_bf1017_divergence_standing import KEY_AK, KEY_AM, _Clock, _detection
from tests.test_bf1017_thread_ownership import (
    TITLE,
    UPDATE_FROM_013,
    _captain_posts,
    _loop,
    _real_ward_room,
    _router,
    _ship_threads,
)

STATE_FILENAME = "bridge_alert_state.json"  # pinned: the live data directory holds a file of this name
STATE_LOGGER = "probos.bridge_alert_state"
WALL_START = 1_765_000_000.0  # test value
OTHER_KEY = "vitals:test-pool"  # a key of another producer; test value


def _service(path: Path, mono: _Clock, wall: _Clock, **kwargs: Any) -> BridgeAlertService:
    kwargs.setdefault("cooldown_seconds", 1.0)
    return BridgeAlertService(clock=mono, wall_clock=wall, state_path=path, **kwargs)


def _restart(path: Path, wall: _Clock, downtime: float, **kwargs: Any) -> tuple[BridgeAlertService, _Clock]:
    """A new service over ``path`` after ``downtime`` wall seconds; its monotonic clock starts at 50.0."""
    wall.advance(downtime)
    mono = _Clock(50.0)
    return _service(path, mono, wall, **kwargs), mono


def _tick(seconds: float, *clocks: _Clock) -> None:
    for clock in clocks:
        clock.advance(seconds)


def _file(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _ak(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Keiko"), similarity)


def _am(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Meridian"), similarity)


def _state_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == STATE_LOGGER]


# ---------------------------------------------------------------- AD-580 state across a restart


def test_a_muted_key_stays_muted_across_restarts(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall).mute_alert(KEY_AK)
    second, _ = _restart(path, wall, 600.0)
    assert second.is_suppressed(KEY_AK)
    assert second.check_divergence(_ak(0.13)) == []
    assert {"dedup_key": KEY_AK, "mode": "muted"} in second.list_suppressed()
    second.unmute_alert(KEY_AK)
    third, _ = _restart(path, wall, 60.0)
    assert not third.is_suppressed(KEY_AK)


@pytest.mark.parametrize("downtime, suppressed", [(300.0, True), (1_001.0, False)], ids=["remaining", "expired"])
def test_a_dismissal_keeps_its_wall_clock_expiry_across_a_restart(
    tmp_path: Path, downtime: float, suppressed: bool
) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall).dismiss_alert(KEY_AK, 1_000.0)
    second, mono2 = _restart(path, wall, downtime)
    assert second.is_suppressed(KEY_AK) is suppressed
    if suppressed:
        assert second.list_suppressed() == [{"dedup_key": KEY_AK, "mode": "dismissed", "remaining_seconds": 700.0}]
        mono2.advance(699.0)
        assert second.is_suppressed(KEY_AK)
        mono2.advance(2.0)
        assert not second.is_suppressed(KEY_AK)
    else:
        assert second.list_suppressed() == []
        assert len(second.check_divergence(_ak(0.13))) == 1


@pytest.mark.parametrize("downtime, raises", [(1_000.0, False), (3_600.0, True)], ids=["running", "elapsed"])
def test_a_key_marked_done_keeps_its_clean_period_across_a_restart(
    tmp_path: Path, downtime: float, raises: bool
) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall, resolve_clean_period=3_600.0)
    assert len(first.check_divergence(_ak(0.13))) == 1
    first.resolve_alert(KEY_AK)
    _tick(3_000.0, mono, wall)
    assert first.check_divergence(_ak(0.13)) == []  # suppressed; this detection is written (3000 s >= 60 s)
    second, _ = _restart(path, wall, downtime)
    alerts = second.check_divergence(_ak(0.13))
    assert len(alerts) == int(raises)  # the gap runs from the stored detection, not from the time marked done
    if raises:
        assert "[update" not in alerts[0].detail


def test_a_stored_time_after_the_wall_clock_reads_as_now(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    _service(path, mono, wall, resolve_clean_period=3_600.0).resolve_alert(KEY_AK)
    second, mono2 = _restart(path, wall, -7_200.0, resolve_clean_period=3_600.0)  # the wall clock was set back
    [entry] = second.list_suppressed()
    assert entry["clean_gap_seconds"] == 0.0
    mono2.advance(3_599.0)
    assert second.is_suppressed(KEY_AK)
    mono2.advance(1.0)
    assert not second.is_suppressed(KEY_AK)


# ---------------------------------------------------------------- standing advisories across a restart


async def test_a_standing_advisory_keeps_its_thread_across_a_restart(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    async with _real_ward_room(tmp_path) as ward_room:
        mono, wall = _Clock(1_000.0), _Clock(WALL_START)
        router, _, _ = _router(ward_room)
        first = _service(path, mono, wall, cooldown_seconds=300.0)
        await _loop(first, router)._emit_divergence_bridge_alert(_ak(0.13))
        [thread] = await _ship_threads(ward_room)
        assert thread.title == TITLE
        assert _file(path)["divergence_standing"][KEY_AK]["thread_id"] == thread.id

        second, mono2 = _restart(path, wall, 600.0, cooldown_seconds=300.0)
        assert second.find_matching_keys(KEY_AK) == [KEY_AK]
        router2, _, _ = _router(ward_room)
        loop2 = _loop(second, router2)
        await loop2._emit_divergence_bridge_alert(_ak(0.13))  # held by the stored record
        assert [t.id for t in await _ship_threads(ward_room)] == [thread.id]
        assert await _captain_posts(ward_room, thread.id) == []
        mono2.advance(400.0)
        await loop2._emit_divergence_bridge_alert(_ak(0.40))  # the similarity moved: an update in the stored thread
        assert [t.id for t in await _ship_threads(ward_room)] == [thread.id]
        [body] = await _captain_posts(ward_room, thread.id)
        assert body.endswith(UPDATE_FROM_013)


def test_a_raise_whose_post_is_unreported_is_written_as_the_record_it_replaced(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall)
    [posted] = first.check_divergence(_ak(0.13))
    first.record_divergence_post(posted, "thread-1")
    assert len(first.check_divergence(_am(0.15))) == 1  # AM's first raise: unreported
    _tick(10.0, mono, wall)
    assert len(first.check_divergence(_ak(0.40))) == 1  # AK's update: unreported
    assert len(first.check_divergence(_am(0.40))) == 1  # AM's update of its unreported raise: unreported
    first.mute_alert(OTHER_KEY)  # a write while three posts are awaited
    standing = _file(path)["divergence_standing"]
    assert set(standing) == {KEY_AK}
    assert (standing[KEY_AK]["similarity"], standing[KEY_AK]["thread_id"]) == (0.13, "thread-1")
    second, _ = _restart(path, wall, 60.0)
    [ak] = second.check_divergence(_ak(0.40))
    assert ak.thread_id == "thread-1" and ak.detail.endswith(UPDATE_FROM_013)
    [am] = second.check_divergence(_am(0.40))
    assert am.thread_id is None and "[update" not in am.detail


def test_a_failed_post_of_a_replaced_raise_leaves_the_reported_record_in_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probos import bridge_alert_state

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    first = _service(path, mono, wall)
    [posted] = first.check_divergence(_ak(0.13))
    first.record_divergence_post(posted, "thread-1")  # written: AK at 0.13 in thread-1
    _tick(10.0, mono, wall)
    [update_1] = first.check_divergence(_ak(0.40))  # unreported; it replaced the 0.13 record
    _tick(10.0, mono, wall)
    [update_2] = first.check_divergence(_ak(0.70))  # unreported; it replaced update_1's record
    assert update_2.thread_id == "thread-1"
    saves: list[Path] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        saves.append(target)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)
    first.record_divergence_post(update_1, None)  # update_2's entry now names the 0.13 record
    assert saves == []  # D5: a report of None writes nothing
    first.mute_alert(OTHER_KEY)  # a write while update_2's post is awaited
    assert saves == [path]
    record = _file(path)["divergence_standing"][KEY_AK]
    assert (record["similarity"], record["thread_id"]) == (0.13, "thread-1")
    second, _ = _restart(path, wall, 60.0)
    [ak] = second.check_divergence(_ak(0.40))
    assert ak.thread_id == "thread-1" and ak.detail.endswith(UPDATE_FROM_013)


def test_a_lapsed_standing_record_is_pruned_at_a_write(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, divergence_standing_period=1_000.0, resolve_clean_period=5_000.0)
    for detection, thread in ((_ak(0.13), "thread-1"), (_am(0.15), "thread-2")):
        [alert] = svc.check_divergence(detection)
        svc.record_divergence_post(alert, thread)
    svc.mute_alert(KEY_AK)
    svc.dismiss_alert("dismissed:key", 5_000.0)
    svc.resolve_alert("done:key")
    _tick(600.0, mono, wall)
    assert svc.check_divergence(_am(0.15)) == []  # held: AM's last detection moves to 1600
    _tick(401.0, mono, wall)  # AK: 1001 s since its last detection; AM: 401 s
    svc.save_state()
    assert set(svc._divergence_standing) == {KEY_AM}
    on_disk = _file(path)
    assert set(on_disk["divergence_standing"]) == {KEY_AM}
    assert (on_disk["muted"], set(on_disk["dismissed"]), set(on_disk["resolved"])) == (
        [KEY_AK],
        {"dismissed:key"},
        {"done:key"},
    )
    svc.unmute_alert(KEY_AK)
    [after] = svc.check_divergence(_ak(0.13))
    assert after.thread_id is None and "[update" not in after.detail  # what the lapsed record gives


# ---------------------------------------------------------------- the file


_UNREADABLE = {
    "not_json": b"{not json",
    "not_utf8": b"\xff\xfe\x00",
    "root_not_object": b"[]",
    "section_of_wrong_type": json.dumps({"version": 1, "muted": {KEY_AK: True}}).encode(),
    "version_2": json.dumps({"version": 2, "muted": [KEY_AK]}).encode(),
    "version_string": json.dumps({"version": "1", "muted": [KEY_AK]}).encode(),
    "version_bool": json.dumps({"version": True, "muted": [KEY_AK]}).encode(),
    "no_version": json.dumps({"muted": [KEY_AK]}).encode(),
}


@pytest.mark.parametrize("content", list(_UNREADABLE.values()), ids=list(_UNREADABLE))
def test_an_unreadable_file_is_kept_aside_and_alerts_are_raised(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: bytes
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(content)
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR]
    assert (tmp_path / (STATE_FILENAME + ".corrupt")).read_bytes() == content
    assert not path.exists()
    assert not svc.is_suppressed(KEY_AK)
    assert len(svc.check_divergence(_ak(0.13))) == 1
    svc.mute_alert(OTHER_KEY)
    assert (_file(path)["version"], _file(path)["muted"]) == (1, [OTHER_KEY])


def test_a_second_unreadable_file_takes_the_next_free_name(tmp_path: Path) -> None:
    path = tmp_path / STATE_FILENAME
    (tmp_path / (STATE_FILENAME + ".corrupt")).write_bytes(b"older")
    path.write_bytes(b"{not json")
    _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert (tmp_path / (STATE_FILENAME + ".corrupt")).read_bytes() == b"older"
    assert (tmp_path / (STATE_FILENAME + ".corrupt.1")).read_bytes() == b"{not json"


def test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    path.write_bytes(b"{not json")
    real_exists = Path.exists

    def exists(self: Path, *args: Any, **kwargs: Any) -> bool:
        if self.name.startswith(STATE_FILENAME + ".corrupt"):
            raise PermissionError("the aside name cannot be checked")  # test value
        return real_exists(self, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", exists)
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert [r.levelno for r in _state_records(caplog)] == [logging.ERROR, logging.ERROR]
    assert path.read_bytes() == b"{not json"
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]
    assert svc.list_suppressed() == []


def test_a_missing_file_is_an_empty_state_and_the_first_change_writes_version_1(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    assert _state_records(caplog) == []
    assert not path.exists() and svc.list_suppressed() == []
    svc.mute_alert(KEY_AK)
    assert _file(path) == {
        "version": 1,
        "written_at": WALL_START,
        "dismissed": {},
        "resolved": {},
        "muted": [KEY_AK],
        "last_detected": {},
        "divergence_standing": {},
    }
    assert [p.name for p in tmp_path.iterdir()] == [STATE_FILENAME]


def test_without_a_state_path_the_file_module_is_not_called(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr("probos.bridge_alert_state.load", lambda *a, **k: calls.append("load"))
    monkeypatch.setattr("probos.bridge_alert_state.save", lambda *a, **k: calls.append("save"))
    clock = _Clock()
    svc = BridgeAlertService(cooldown_seconds=1.0, clock=clock)
    svc.mute_alert(KEY_AK)
    svc.unmute_alert(KEY_AK)
    svc.dismiss_alert(KEY_AK, 10.0)
    svc.resolve_alert(KEY_AK)
    clock.advance(4_000.0)
    [alert] = svc.check_divergence(_ak(0.13))
    svc.record_divergence_post(alert, "thread-1")
    svc.save_state()
    assert calls == []


def test_a_record_with_a_bad_field_is_dropped_and_the_rest_are_kept(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    good = {
        "departments": ["engineering", "science"],
        "similarity": 0.13,
        "raised_at": WALL_START,
        "last_detected": WALL_START,
        "thread_id": "thread-1",
    }
    document = {
        "version": 1,
        "dismissed": {"dismissed:good": WALL_START + 100.0, "dismissed:bad": "soon"},
        "resolved": {"done:good": WALL_START, "done:bad": None, "done:nan": float("nan")},
        "muted": [KEY_AK, 7],
        "last_detected": {"done:good": WALL_START, "detected:bad": True},
        "divergence_standing": {
            KEY_AM: good,
            "divergence:no-similarity": {k: v for k, v in good.items() if k != "similarity"},
            "divergence:bad-departments": {**good, "departments": "engineering"},
            "divergence:bad-thread": {**good, "thread_id": 7},
        },
    }
    path.write_text(json.dumps(document), encoding="utf-8")
    with caplog.at_level(logging.DEBUG, logger=STATE_LOGGER):
        svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))
    [record] = _state_records(caplog)
    assert record.levelno == logging.WARNING and "8 record(s)" in record.getMessage()
    assert path.exists() and not (tmp_path / (STATE_FILENAME + ".corrupt")).exists()
    assert svc.is_suppressed("dismissed:good") and svc.is_suppressed(KEY_AK)
    assert {e["dedup_key"] for e in svc.list_suppressed() if e["mode"] == "resolved"} == {"done:good"}
    assert set(svc._divergence_standing) == {KEY_AM}
    assert svc.check_divergence(_am(0.13)) == []  # held by the loaded record


def test_a_detection_of_a_key_in_the_file_is_written_once_per_interval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from probos import bridge_alert_state

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, resolve_clean_period=3_600.0, state_write_interval=60.0)
    writes: list[dict[str, Any]] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        writes.append(document)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)
    svc.resolve_alert(KEY_AK)  # a transition: written
    assert len(writes) == 1 and KEY_AK not in writes[0]["last_detected"]
    _tick(30.0, mono, wall)
    assert svc.check_divergence(_ak(0.13)) == []  # 30 s after the last write: held back
    assert len(writes) == 1
    _tick(30.0, mono, wall)
    assert svc.check_divergence(_ak(0.13)) == []  # 60 s after it: written, with this detection
    assert len(writes) == 2
    assert writes[1]["last_detected"][KEY_AK] == WALL_START + 60.0
    _tick(100.0, mono, wall)
    assert len(svc.check_divergence(_am(0.15))) == 1  # a detection of a key not in the file, and a raise
    assert len(writes) == 2


def test_a_failed_write_raises_nothing_and_the_next_change_writes_the_state(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / STATE_FILENAME
    svc = _service(path, _Clock(1_000.0), _Clock(WALL_START))

    def refuse(src: str, dst: Path) -> None:
        raise PermissionError("the file is held by another process")  # test value

    monkeypatch.setattr(
        "probos.bridge_alert_state.os", SimpleNamespace(fdopen=os.fdopen, replace=refuse, unlink=os.unlink)
    )
    with caplog.at_level(logging.WARNING, logger=STATE_LOGGER):
        svc.mute_alert(KEY_AK)  # a mutator
        [alert] = svc.check_divergence(_am(0.15))
        svc.record_divergence_post(alert, "thread-1")  # the producer's report
    assert [r.levelno for r in _state_records(caplog)] == [logging.WARNING, logging.WARNING]
    assert list(tmp_path.iterdir()) == []  # nothing written; the temporary files were deleted
    assert svc.is_suppressed(KEY_AK)
    monkeypatch.undo()
    svc.unmute_alert(OTHER_KEY)  # the next change
    on_disk = _file(path)
    assert on_disk["muted"] == [KEY_AK]
    assert on_disk["divergence_standing"][KEY_AM]["thread_id"] == "thread-1"


# ---------------------------------------------------------------- startup and shutdown


async def test_init_communication_loads_and_writes_the_state_file(tmp_path: Path) -> None:
    from probos.config import SystemConfig
    from probos.startup.communication import init_communication
    from probos.substrate.registry import AgentRegistry

    path = tmp_path / STATE_FILENAME
    path.write_text(json.dumps({"version": 1, "muted": [KEY_AK]}), encoding="utf-8")
    config = SystemConfig()
    config.bridge_alerts.enabled = True
    config.ward_room.enabled = True
    for section in ("workforce", "persistent_tasks", "assignments", "cognitive_journal", "knowledge_edges", "skill_requests"):
        getattr(config, section).enabled = False
    tasks: list[asyncio.Task[Any]] = []

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    comm = await init_communication(
        config=config,
        data_dir=tmp_path,
        checkpoint_dir=tmp_path / "checkpoints",
        registry=AgentRegistry(),
        identity_registry=None,
        episodic_memory=None,
        hebbian_router=None,
        emit_event_fn=lambda *a, **k: None,
        process_natural_language_fn=unused,
        register_workforce_resources_fn=unused,
        journal_prune_loop_fn=unused,
        event_log_reader=None,
        event_log_audit_sink=None,
        background_register=tasks.append,
    )
    try:
        assert comm.bridge_alerts is not None
        assert comm.bridge_alerts.list_suppressed() == [{"dedup_key": KEY_AK, "mode": "muted"}]
        comm.bridge_alerts.mute_alert(OTHER_KEY)
        assert _file(path)["muted"] == sorted([KEY_AK, OTHER_KEY])
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await comm.ward_room.stop_prune_loop()
        for item in reversed(dataclasses.fields(comm)):
            stop = getattr(getattr(comm, item.name), "stop", None)
            if callable(stop):
                await stop()


@pytest.mark.parametrize("rollback", [False, True], ids=["shutdown", "rollback"])
async def test_shutdown_writes_the_state_and_a_rollback_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, rollback: bool
) -> None:
    from probos import bridge_alert_state
    from probos.config import MemoryConfig, SystemConfig
    from probos.startup import shutdown as shutdown_module
    from tests.fixtures.runtime_lifecycle import BareRuntime

    path = tmp_path / STATE_FILENAME
    mono, wall = _Clock(1_000.0), _Clock(WALL_START)
    svc = _service(path, mono, wall, resolve_clean_period=3_600.0)
    svc.resolve_alert(KEY_AK)  # written
    _tick(10.0, mono, wall)
    [alert] = svc.check_divergence(_am(0.15))  # raised; its post is reported while the proactive loop stops
    saves: list[Path] = []
    real_save = bridge_alert_state.save

    def recording_save(target: Path, document: dict[str, Any]) -> bool:
        saves.append(target)
        return real_save(target, document)

    monkeypatch.setattr(bridge_alert_state, "save", recording_save)

    async def producer_stop() -> None:  # shutdown() awaits the proactive loop's stop; its producer reports meanwhile
        svc.record_divergence_post(alert, "thread-2")  # written
        _tick(5.0, mono, wall)
        svc.check_divergence(_ak(0.13))  # suppressed; 5 s after that write: held back by the interval

    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config, started=not rollback)
    runtime.bridge_alerts = svc
    runtime.proactive_loop = SimpleNamespace(stop=producer_stop)
    await shutdown_module.shutdown(runtime, reason="test", rollback=rollback)  # type: ignore[arg-type]
    on_disk = _file(path)
    assert on_disk["divergence_standing"][KEY_AM]["thread_id"] == "thread-2"  # the producer's write stands
    assert len(saves) == (1 if rollback else 2)  # a rollback adds no write of its own
    assert on_disk["last_detected"].get(KEY_AK) == (None if rollback else WALL_START + 15.0)


async def test_a_stop_runs_on_past_a_service_without_save_state(tmp_path: Path) -> None:
    from probos.config import MemoryConfig, SystemConfig
    from probos.startup import shutdown as shutdown_module
    from tests.fixtures.runtime_lifecycle import BareRuntime, RecordedService

    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    runtime = BareRuntime(tmp_path / "data", config=config)
    runtime.bridge_alerts = SimpleNamespace()  # the class of a vessel booted before this slice: no save_state
    runtime.watch_manager = RecordedService(runtime.calls, "watch_manager")  # the step after the state write
    await shutdown_module.shutdown(runtime, reason="test")  # type: ignore[arg-type]
    assert {"watch_manager.stop", "event_log.stop", "llm_client.close"} <= set(runtime.calls)


# ---------------------------------------------------------------- the reset


def test_the_state_file_is_in_reset_tier_3_only() -> None:
    from probos.__main__ import RESET_TIERS, _file_purpose

    assert [tier for tier, tier_def in RESET_TIERS.items() if STATE_FILENAME in tier_def.get("files", [])] == [3]
    assert _file_purpose(STATE_FILENAME) == "Bridge Alert state"
    from probos.bridge_alert_state import STATE_FILENAME as MODULE_FILENAME

    assert MODULE_FILENAME == STATE_FILENAME  # premise: the reset's name is the name the module writes


def test_a_full_reset_deletes_the_state_file_and_the_lower_tiers_keep_it(tmp_path: Path) -> None:
    from tests.test_reset_integration import _run_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    state = data_dir / STATE_FILENAME
    state.write_text(json.dumps({"version": 1, "muted": [KEY_AK]}), encoding="utf-8")
    for flags, kept in (({"soft": True}, True), ({}, True), ({"full": True}, False)):  # tiers 1, 2 and 3
        (data_dir / "events.db").write_bytes(b"")  # a tier 1 target: when it is gone, the reset ran
        _run_reset(data_dir, tmp_path, **flags)
        assert not (data_dir / "events.db").exists()
        assert state.exists() is kept, flags
```

## Section 7: Tests

### 7.1 Test ids and their result on the base source (B1)

B1 means Sections 5 and 6 applied and Sections 1 to 4c not applied. File: `tests/test_bf1017_alert_persistence.py::`. "TypeError" here means `BridgeAlertService.__init__` got the unexpected keyword `wall_clock` in `_service`.

| Id | Test | On the base source |
|---|---|---|
| P1 | `test_a_muted_key_stays_muted_across_restarts` | TypeError |
| P2a-b | `test_a_dismissal_keeps_its_wall_clock_expiry_across_a_restart[remaining, expired]` | TypeError |
| P3a-b | `test_a_key_marked_done_keeps_its_clean_period_across_a_restart[running, elapsed]` | TypeError |
| P4 | `test_a_stored_time_after_the_wall_clock_reads_as_now` | TypeError |
| P5 | `test_a_standing_advisory_keeps_its_thread_across_a_restart` | TypeError |
| P6a | `test_a_raise_whose_post_is_unreported_is_written_as_the_record_it_replaced` | TypeError |
| P6b | `test_a_failed_post_of_a_replaced_raise_leaves_the_reported_record_in_the_file` | ImportError: cannot import name 'bridge_alert_state' from 'probos' |
| P7 | `test_a_lapsed_standing_record_is_pruned_at_a_write` | TypeError |
| P8a-h | `test_an_unreadable_file_is_kept_aside_and_alerts_are_raised[8 ids]` | TypeError |
| P9 | `test_a_second_unreadable_file_takes_the_next_free_name` | TypeError |
| P10 | `test_a_missing_file_is_an_empty_state_and_the_first_change_writes_version_1` | TypeError |
| P11 | `test_without_a_state_path_the_file_module_is_not_called` | ModuleNotFoundError at `monkeypatch.setattr("probos.bridge_alert_state.load", ...)` |
| P12 | `test_a_record_with_a_bad_field_is_dropped_and_the_rest_are_kept` | TypeError |
| P13 | `test_a_detection_of_a_key_in_the_file_is_written_once_per_interval` | ImportError: cannot import name 'bridge_alert_state' from 'probos' |
| P14 | `test_a_failed_write_raises_nothing_and_the_next_change_writes_the_state` | TypeError |
| P15 | `test_init_communication_loads_and_writes_the_state_file` | AssertionError: `list_suppressed()` is `[]` |
| P16a-b | `test_shutdown_writes_the_state_and_a_rollback_does_not[shutdown, rollback]` | ImportError: cannot import name 'bridge_alert_state' from 'probos' |
| P17 | `test_a_stop_runs_on_past_a_service_without_save_state` | passes: the base source calls no `save_state` (M24 fails it) |
| P18 | `test_a_failed_check_of_an_aside_name_leaves_the_file_and_raises_nothing` | TypeError |
| P19 | `test_the_state_file_is_in_reset_tier_3_only` | AssertionError: `[] == [3]` |
| P20 | `test_a_full_reset_deletes_the_state_file_and_the_lower_tiers_keep_it` | AssertionError at the tier 3 step: the file exists |

Expected B1: 30 failed, 1 passed (P17).

B1b: `tests/test_ad1346_admission_file_write_census.py::test_every_file_with_a_file_write_is_a_row_and_every_row_is_one` fails with the row of 5a for a file the scan does not find.

### 7.2 Pinned unchanged and green after the edit

- `tests/test_ad580_alert_feedback.py`, `tests/test_bridge_alerts.py`, `tests/test_bf1017_divergence_standing.py`, `tests/test_bf1017_thread_ownership.py`, `tests/test_bf1009_records_history_alert.py` (no state path).
- `tests/test_ad583f_observable_state.py`, `tests/test_ad583g_source_tracing.py`, `tests/test_social_verification.py` (the `__new__` doubles, D11).
- `tests/test_issue1419_failed_start_rollback.py`, `tests/test_bf598_shutdown_idempotency.py` (`BareRuntime.bridge_alerts` reads None).
- `tests/test_ad1187_agent_work_pull.py` (`init_communication` with the Ward Room off).
- `tests/test_layer_boundaries.py`, `tests/test_bf925_guard_names.py`.
- The readers of `RESET_TIERS`: `tests/test_reset_integration.py`, `tests/test_bf902_fts_reconciliation.py`, `tests/test_ad1340_s1_restore_reset.py`, `tests/test_ad1378_s2b_nature.py`, `tests/test_ad1378_s2_config.py`.

### 7.3 Tests changed knowingly (for the PR)

- **`tests/fixtures/ad1346_file_write_census.py`.** A `System(SHIP, ...)` row for `src/probos/bridge_alert_state.py`.
- **`tests/test_ad1346_admission_file_write_census.py`.** WF1 counts: files 77 to 78, System 72 to 73, `unlink` 71 to 72, `replace` 26 to 28, `fdopen` 10 to 11.

## Section 8: Trackers

- **PROGRESS.md.** A new head goes above the current line 3. Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1017 S4 (<date>), #1909 -- open, slice 4 of 4: Bridge Alert suppression and standing divergence advisories persist across a restart.**
  - **The change.** New `src/probos/bridge_alert_state.py` writes and reads `data_dir/bridge_alert_state.json` (version 1, wall-clock times). `BridgeAlertService` loads it at construction, writes at `dismiss_alert`, `resolve_alert`, `mute_alert` and `unmute_alert`, after `record_divergence_post` gets a string, and from `_should_emit` at most once per 60 s for keys marked done or standing. `init_communication` passes the path; `shutdown()` calls `save_state()` after the proactive loop stops, outside a rollback, when the service has that method (a vessel booted before this slice has none). A write drops standing records whose last detection is at least `divergence_standing_period` old. `probos reset --full` (tier 3) deletes the file with `ward_room.db`; tiers 1 and 2 keep it.
  - **Unchanged.** The decisions of `_should_emit`, `_is_suppressed`, `raise_reason` and `post_bridge_alert`.
  - **Tests.** `tests/test_bf1017_alert_persistence.py`: 21 functions, 31 cases. Changed knowingly: the AD-1346 file-write census row and counts.
  - **Limits.** Downtime counts as elapsed time. After a crash the file may lack the detections of the last 60 s and the last detection of a held divergence advisory; each write carries those of its moment. The cooldown is not stored. The first restart after this slice re-raises the advisories standing at that time (no file yet). An undecodable file is set aside when the rename succeeds, and alerts are raised. A rollback writes no final state; the writes the service made during it stand. A backup restores `*.db` files only (`infrastructure/backup_inventory.py:272`), so it does not bring this file back.
  - **Next.** Two restarts and the evidence of the PR text. Contract `prompts/bf-1017-s4-alert-persistence.md`.
  ```
- **DECISIONS.md.** Above the first `### ` heading (`:13` at `847bcd0b`):
  ```
  ### #1909 S4 -- BF-1017: Bridge Alert state persists across a restart (<date>, #1909)

  - *Scope.* New `src/probos/bridge_alert_state.py` (version 1 document; `encode`, `decode`, `load`, `save`). `bridge_alerts.py`: `state_path`, `wall_clock`, `state_write_interval`; `save_state`; writes at the four AD-580 mutators, after `record_divergence_post` gets a string, and throttled at `_should_emit`. `startup/communication.py` passes `data_dir / "bridge_alert_state.json"`; `startup/shutdown.py` calls `save_state` after the proactive loop stops, outside a rollback, when the service has the method. `__main__.py`: `RESET_TIERS[3]` lists the file. Contract `prompts/bf-1017-s4-alert-persistence.md`.
  - *Store.* One JSON file, written synchronously through a temporary file and `os.replace` (precedent `attachments/image_budget_store.py`). Rejected: SQLite through ConnectionFactory, because the mutators are synchronous.
  - *Time.* Wall-clock times on disk, read back against the service's monotonic clock; elapsed time clamped at 0 or more; downtime counts.
  - *What is written.* Unexpired dismissals, keys marked done, muted keys, the last detection of keys marked done or standing, and standing records in which a raise whose post is unreported is replaced by the record it replaced. Not written: the cooldown and the in-flight map.
  - *Prune.* At each write, a standing record whose last detection is at least `divergence_standing_period` old is dropped; its next raise is the one the lapsed record gives.
  - *Failure.* A missing file is an empty state. A file that cannot be read, cannot be decoded, or has a version other than 1 is logged at ERROR; the last two are renamed to `.corrupt` (or `.corrupt.N`) when the rename succeeds; the service starts empty and raises alerts. A record with a bad field is dropped (one WARNING). A failed write is logged at WARNING; the next write carries the state.
  - *Rollback.* A rollback calls no `save_state()`; writes the service makes itself during it (a Captain's change, a reported post whose thread exists in `ward_room.db`) stand. Rejected: turning writes off at the start of a rollback, because the next boot would then open a second thread for the same advisory.
  - *Reset.* Tier 3 (`--full`) deletes the file together with `ward_room.db`, whose threads its standing records name. Tiers 1 and 2 keep it.
  - *Limits.* As in PROGRESS.
  - *Reversal.* Revert the commit and delete `bridge_alert_state.json` from the data directory.
  ```
- **roadmap.md.** No row (Grep `BF-1017|BF-1024` in `docs/development/roadmap.md`: 0); #1909 is the tracker.
- **Ledger pair.** After the tracker edits, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`). BF-1017 should read open; if it reads shipped, change the tracker text, not the generator.
- **Commit subject** (the orchestrator commits): `#1909: Bridge Alert suppression and standing divergence advisories persist across a restart (Refs #1909)`.
- **PR text** (S4's own PR):
  - Tests changed knowingly: 7.3.
  - After the merge the Captain restarts ProbOS twice. At the first restart there is no file yet, so the divergence advisories standing at that time open new threads once, and other keys raise as before. From then on the file holds the state.
  - Evidence for completing #1909 on GitHub, read from the live system after the second restart:
    1. `%LOCALAPPDATA%\ProbOS\data\bridge_alert_state.json` holds `"version": 1`.
    2. For each key in its `divergence_standing`, no new "[ADVISORY] Cross-Department Divergence" thread opens after the restart until a D3 reason. An update is a post in the stored `thread_id`.
    3. A key muted before the restart raises nothing after it.
  - The body cites #1909 with `Refs`.

## What This Does NOT Change

- The decisions of `_should_emit`, `_is_suppressed`, `is_suppressed`, `list_suppressed`, `find_matching_keys`, `_DivergenceStanding.raise_reason` and `update_note`, and `WardRoomRouter.post_bridge_alert`.
- `check_divergence`'s body, `BridgeAlertDelivery`, `RecordsHistoryAlerts`, `RecordsHistoryWatch`, and the callers of the mutators.
- `_recent`, `_alert_log`, and the other 15 producers' rules.
- `BridgeAlertConfig`, `config/system.yaml`, `config-reference.md`, and the config facade baseline.

## Acceptance Criteria

1. AD-580 state survives a restart over a different monotonic base: muted (P1), dismissed with remaining time or expired (P2), marked done with its clean period running or elapsed (P3). A future stored time reads as now (P4).
2. A standing advisory survives a restart. Its held detection posts nothing, and its update is a post in the stored thread, through the loop over a real Ward Room (P5). A raise whose post is unreported is written as the record it replaced (P6a). After a failed post of a raise that a later raise replaced, the file holds the reported record, and the next detection after a restart is an update in its thread (P6b).
3. A lapsed standing record is pruned at a write and behaves as an absent record; muted, dismissed and marked-done keys are kept (P7).
4. Unreadable files are set aside and alerts are raised (P8, P9); a failed check of an aside name leaves the file in place and construction raises nothing (P18). A missing file is empty (P10). Without a path, nothing is read or written (P11). A bad record is dropped (P12). Detections are throttled (P13). A failed write raises nothing and the next write carries the state (P14).
5. `init_communication` wires the path (P15). Shutdown writes after the proactive loop's stop. A rollback adds no write of its own, and a post reported during it stays in the file (P16). A stop with a service that has no `save_state` runs the rest of the teardown (P17). A tier 3 reset deletes the file; tiers 1 and 2 keep it (P19, P20).
6. B1 holds: 30 failed, 1 passed (P17). The mutation table of the consult is killed, together with these mutants: deleting S3's re-chain loop in `record_divergence_post` (`bridge_alerts.py:848-850` at `f1ddf1d1`) fails P6b; M24, Section 4 calling `save_state()` on any service that is not None, fails P17; M25, `shutdown()` setting the service's `_state_path` to None at a rollback's start, fails P16[rollback]; M26, `"bridge_alert_state.json"` removed from `RESET_TIERS[3]["files"]`, fails P19 and P20; M27, `self._write_state()` added to the None branch of `record_divergence_post`, fails P6b; M28, the name loop of `_set_aside` moved before its `try`, fails P18.
7. 7.2 stays green; 7.3 is named in the PR.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `847bcd0b`)

```
Read src/probos/bridge_alerts.py:1-320, :765-849
  14-22   imports; 57-71 _DivergenceStanding fields; 135 _clock class default
  137-148 __init__ signature; 154 self._clock = clock; 160-175 the maps
  177-195 _should_emit; 183 suppressed = ...; 185 _last_detected stamp; 193-194 _recent prune
  205-234 _is_suppressed (207 clock read, 219 and 232 deletions, 224 .get(key, resolved_at))
  236-257 mutators (239, 244-246, 251, 256); 270-314 list_suppressed, find_matching_keys
  786 now = self._clock(); 793-808 record and raise; 821 _divergence_in_flight; 826-847 record_divergence_post
Grep \r$ src/probos/bridge_alerts.py -> 1053 (= wc -l): CRLF
Read src/probos/startup/communication.py:360-453, :500-636   (363 init_communication, 366 data_dir, 432/450 workforce gate, 622-636 bridge alerts)
Read src/probos/config_models/emergence.py:108-130          (BridgeAlertConfig)
Read src/probos/startup/shutdown.py:954-983 (rollback persists nothing), :1684-1700 (1694 runtime.proactive_loop = None)
Read src/probos/records_history_watch.py:52-69, :205-235     (Protocols; 227 resolve_alert in _resolve)
Read src/probos/routers/system.py:780-857                     (async def handlers)
Read src/probos/proactive.py:4132-4151                        (_emit_divergence_bridge_alert)
Read src/probos/attachments/image_budget_store.py:1-94; image_policy.py:180-203
Read src/probos/shutdown_integrity.py:100-189; peer_observation_monitor.py:555-590
Read src/probos/runtime.py:938-954; Grep runtime.py "self.bridge_alerts" -> 1121
Read tests/fixtures/ad1346_file_write_census.py:1-242; tests/test_ad1346_admission_file_write_census.py:1-30, :160-192, :274-285
Read tests/fixtures/runtime_lifecycle.py:525-575 (BareRuntime: unknown names read None)
Read tests/test_issue1419_failed_start_rollback.py:97-108, :405-406, :1413-1523
Read tests/test_ad1187_agent_work_pull.py:1375-1424
Read tests/test_bf1017_divergence_standing.py:20-90, :205-254; tests/test_bf1017_thread_ownership.py:1-182, :380-398
Read tests/test_ad583f_observable_state.py:257-271; tests/test_social_verification.py:492-531
Read PROGRESS.md:1-4; Grep "^### " DECISIONS.md -> :13
Re-read at f1ddf1d1: bridge_alerts.py:827-856 (838 "No clock is read."; 844-846 string branch; 848-850 re-chain;
  851-852 early return; 853-856 undo); 139 cooldown_seconds, 146 divergence_similarity_band 0.15; proactive.py:4146-4151;
  Grep "_divergence_standing" -> 173, 246, 794, 809, 851, 854, 856; DECISIONS.md first "### " still :13
Re-read at 9f5bdac6: startup/shutdown.py:955-990 (961-964 the rollback's list), :1684-1700 (1692-1694 proactive loop stop;
  1698-1700 the S4 call); runtime.py:4395 and startup/rollback.py:93 import shutdown inside a function;
  shutdown.py:200-254 _memory_field, _security_field (BF-291: a field the older process lacks)
Read src/probos/__main__.py:805-819 (AD-816 pidfile), :2793-2829 RESET_TIERS (3: ward_room.db, workforce.db),
  :2863-2929 _collect_tier_targets and _file_purpose, :3286-3292 the tier files unlinked
Read tests/test_reset_integration.py:35-60 (_run_reset), :201-233; tests/test_bf902_fts_reconciliation.py:280-293;
  tests/test_ad1340_s1_restore_reset.py:271-297; tests/test_ad1378_s2b_nature.py:834-838
Read tests/fixtures/runtime_lifecycle.py:494-574 (RecordedService, BareRuntime.calls); tests/test_issue1419_failed_start_rollback.py:449-456, :586-590
Grep "\*\.db" src/probos/infrastructure/backup_inventory.py -> 272 rglob("*.db")
Grep "workforce\.db" docs -> docs/architecture/lessons.md:289 (the reset table)
git ls-files --eol: __main__.py, lessons.md, shutdown.py are i/lf w/crlf
```

## Absence Verified (2026-12-06)

```
CLAIM: the new names do not exist yet
RUN:   Grep "bridge_alert_state|save_state\(|_state_detected|_settled_standing" (repo, scripts excluded)
FOUND: _save_state in peer_observation_monitor.py:546,576 and proactive.py:631,660,679 (other classes)
HOLDS: yes

CLAIM: no src module has a .corrupt path
RUN:   Grep "\.corrupt" src/probos
FOUND: none
HOLDS: yes

CLAIM: one production construction of BridgeAlertService
RUN:   Grep "BridgeAlertService\(" *.py
FOUND: src: communication.py (1); tests: 16 files
HOLDS: yes

CLAIM: four __new__ doubles of BridgeAlertService
RUN:   Grep "BridgeAlertService\.__new__" tests
FOUND: test_ad583f:260, test_ad583g:286, test_social_verification:496, :522
HOLDS: yes (they set no _state_path; D11)

CLAIM: no check_* or mutator runs off the event loop
RUN:   Grep "(to_thread|run_in_executor).*(bridge_alert|\.check_)" src/probos
FOUND: none (one-line form only)
HOLDS: yes for that form

CLAIM: _divergence_standing loses entries only at :246 and :845
RUN:   Grep "_divergence_standing" src/probos/bridge_alerts.py
FOUND: :173, :246 pop, :793, :808, :842, :845 del, :847
HOLDS: yes

CLAIM: one test file reaches init_communication
RUN:   Grep "init_communication\(" tests
FOUND: test_ad1187_agent_work_pull.py:1406 (Ward Room off)
HOLDS: yes

CLAIM: no roadmap row for BF-1017
RUN:   Grep "BF-1017|BF-1024" docs/development/roadmap.md
FOUND: 0
HOLDS: yes

CLAIM: no test pins the rollback list of the shutdown() docstring
RUN:   Grep "proactive-cooldown write|persists nothing" tests
FOUND: test_ad1196_did_key_binding.py:749 (an unrelated comment)
HOLDS: yes

CLAIM: no test pins the tier 3 files or the confirmation table's rows
RUN:   Grep "Maiden Voyage|Workforce data|Scout reports|_collect_tier_targets" tests; Glob of RESET_TIERS readers
FOUND: none; RESET_TIERS readers: test_reset_integration, test_bf902_fts_reconciliation, test_ad1340_s1_restore_reset,
       test_ad1378_s2b_nature, test_ad1378_s2_config (membership and purpose checks only)
HOLDS: yes
```

## Check again at build time

- **S1's region:** 2e (`_should_emit` stamp lines).
- **S2's region:** 2c (signature), 2f's `resolve_alert` block, Section 3's second block.
- **S3's region:** 2d (`_divergence_in_flight` line), 2h (`record_divergence_post`). The test file imports `TITLE`, `UPDATE_FROM_013`, `_captain_posts`, `_loop`, `_real_ward_room`, `_router` and `_ship_threads` from S3's test file, and `KEY_AK`, `KEY_AM`, `_Clock` and `_detection` from S2's.
- **Main's region:** 2a, 2b, 2g, Section 4, Section 5. Re-count WF1 at the merged head (`len(found)`, `kinds`, the `unlink`, `replace` and `fdopen` counts) and apply +1 file, +1 System, +1 unlink, +2 replace, +1 fdopen to the values found there.
- **Line endings:** `bridge_alerts.py` is CRLF (1053 of 1053 lines); the blocks are LF.

## Prior Art and Blind Spots

- **Prometheus Alertmanager** (https://dyn.manpages.debian.org/testing/prometheus-alertmanager/prometheus-alertmanager.1): silences and the notification log are garbage-collected and snapshotted to disk at a maintenance interval, with a data retention period. Adopted: suppression state in a file in the data directory, with lapsed entries dropped at a write. Adapted: AD-580 mutators write at once (they are Captain actions), and detection-only changes are throttled to 60 s. Not adopted: a retention period for expired entries.
- **Internal.** `attachments/image_budget_store.py` (synchronous save on each mutation, mkstemp plus `os.replace`; adopted). `shutdown_integrity._atomic_write` (fsync; not adopted, D9). bf1017a D5.
- **`docs/research/reference-projects.md`.** Grep `alert|incident|persist|snapshot`: 0 rows. Overdue rows were not examined (date used 2026-12-06).
- **Blind spots.**
  - A crash loses detections of the last interval. A key marked done can then measure its clean period from a detection up to 60 s older.
  - A wall clock set forward shortens the stored suppression by the jump.
  - `tmp*` files are left in the data directory by a crash between the temporary file's creation and the replace.
  - The backup inventory finds `*.db` only (`infrastructure/backup_inventory.py:272`), so a backup does not hold this file (the same holds for `image_budget.json`).
  - A tier 3 reset deletes the file (Section 4b) and leaves `.corrupt` asides and `tmp*` files in place.
  - The other producers still raise again after a restart, because the cooldown is not stored.
