"""BF-1018 (#1927): the vessel-active clock, elapsed time that leaves out stasis.

Wall-clock time keeps running while the vessel is stopped. Memory decay and the
dream Step 12 age tiers (AD-567d, AD-593) measured it, so every stasis read as
time the crew left their memories unused, and the first dream cycles after a
long stop archived pre-stasis episodes in a burst. This clock records each
stasis once and maps a wall timestamp to vessel-active time::

    to_active(t) = t - (recorded stasis before t)

Stored timestamps stay wall-clock everywhere: episodes, the access log,
display, audit and logs. A consumer converts when it computes an age, so no
stored value is migrated, and an empty ledger is exactly wall-clock time.

The ledger is append-only. ``start()`` writes one ``stasis_interval`` row per
boot that follows a stop: from the later of the last-alive mark this clock
persisted (a heartbeat, or the final mark of a clean ``stop()``) and the
previous session record's shutdown time, to the boot time. The heartbeat
bounds what a crash leaves unknown to one period. Nothing here deletes a row.

A stasis that no clock saw (an older build started first, or the clock could not
start) is added later by ``record_past_stasis``, the work of ``probos
record-stasis``: one row with the source ``operator``, with the vessel down. The
next ``start()`` loads it like any other row.

Layer: Substrate. The module imports only the standard library and, lazily,
the default connection factory, so every layer may depend on it. Consumers get
the one instance by constructor injection; the runtime holds it as
``runtime.vessel_clock``.
"""

from __future__ import annotations

import asyncio
import bisect
import logging
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory

logger = logging.getLogger(__name__)

VESSEL_CLOCK_DB = "vessel_clock.db"
"""The ledger file under the data directory. Reset tier 2 removes it with ``session_last.json``."""

DEFAULT_HEARTBEAT_SECONDS = 60.0
"""How often a running vessel persists its last-alive mark: the most a crash can leave unknown."""

OPERATOR_SOURCE = "operator"
"""The source of a row that ``record_past_stasis`` added."""

EARLIEST_STASIS_WALL = 1_000_000_000.0
"""2001-09-09, long before any vessel: a smaller start is no wall time (``20261201`` read as seconds is in 1970)."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS stasis_interval (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_wall REAL NOT NULL,
    end_wall REAL NOT NULL,
    source TEXT NOT NULL,
    heartbeat_wall REAL,
    session_shutdown_wall REAL,
    recorded_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vessel_run (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    stopped_clean INTEGER NOT NULL CHECK (stopped_clean IN (0, 1))
);
"""


def _finite(value: float | None) -> float | None:
    """``value`` as a float, or None when it is missing or not finite: no ledger value is ever NaN or infinite."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class StasisInterval:
    """One recorded stasis: the vessel was not running from ``start_wall`` to ``end_wall``.

    ``source`` names the mark that bounded the start: ``"heartbeat"`` (the clock's own
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).
    ``"operator"`` marks a row a person added later (``record_past_stasis``).

    BF-1041: ``stop`` says how the run before the stasis ended: ``"clean"`` (its clock's
    ``stop()`` saved the final mark), ``"unclean"`` (that run started the clock and never
    saved the final mark) or ``"unrecorded"`` (nothing says: a ledger from before BF-1041,
    a clock with no database, an interval measured without the clock, or a row loaded from
    the ledger, which keeps no stop). After an unclean stop the vessel stopped after
    ``start_wall``, within ``heartbeat_seconds`` of it when the heartbeat kept time.
    ``heartbeat_seconds`` is the period of the clock that recorded the interval; the runtime
    builds every clock with the default period. Neither field takes part in equality.
    """

    start_wall: float
    end_wall: float
    source: str
    stop: str = field(default="unrecorded", compare=False)
    heartbeat_seconds: float = field(default=0.0, compare=False)

    @property
    def seconds(self) -> float:
        return self.end_wall - self.start_wall


class PastStasisRefused(ValueError):
    """``record_past_stasis`` refused the interval; its text says why. Nothing was written."""


@dataclass(frozen=True)
class PastStasisResult:
    """What ``record_past_stasis`` did. ``rows`` is the ledger after it, oldest first.

    ``added`` is False for a dry run and when the ledger already held the same interval
    (``already_recorded``).
    """

    interval: StasisInterval
    added: bool
    already_recorded: bool
    rows: tuple[StasisInterval, ...]


def utc_text(wall_ts: float) -> str:
    """A wall timestamp as UTC text to the second, such as ``2026-12-01T07:17:40Z``."""
    return datetime.fromtimestamp(wall_ts, UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


async def _read_intervals(db: Any) -> list[StasisInterval]:
    """Every row of the ledger, oldest first."""
    cursor = await db.execute(
        "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall, id",
    )
    return [StasisInterval(float(r[0]), float(r[1]), str(r[2])) for r in await cursor.fetchall()]


class VesselClock:
    """BF-1018: vessel-active time, shared by every consumer of elapsed time.

    ``db_path=""`` is the unpersisted mode: no database and no heartbeat. ``start()``
    still records the boot stasis it is given, in memory only.
    """

    def __init__(
        self,
        *,
        db_path: str = "",
        connection_factory: "ConnectionFactory | None" = None,
        heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if not heartbeat_seconds > 0:
            raise ValueError("BF-1018: heartbeat_seconds must be positive")
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._connection_factory = connection_factory
        self._heartbeat_seconds = float(heartbeat_seconds)
        self._wall_fn = wall_fn
        self._db: Any = None
        self._started = False
        self._ready = False  # BF-1180: True once start() has loaded the ledger and recorded this boot's stasis
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._mark_failing = False
        self._boot_stasis: StasisInterval | None = None
        self._intervals: list[StasisInterval] = []
        self._starts: list[float] = []
        self._ends: list[float] = []
        self._active_starts: list[float] = []
        self._before: list[float] = [0.0]

    @property
    def ready(self) -> bool:
        """BF-1180: whether ``start()`` finished. Until then the ledger is empty and every age is a calendar age."""
        return self._ready

    @property
    def boot_stasis(self) -> StasisInterval | None:
        """The stasis this boot recorded, or None (a first boot, or no gap to record)."""
        return self._boot_stasis

    def intervals(self) -> tuple[StasisInterval, ...]:
        """Every recorded stasis, oldest first."""
        return tuple(self._intervals)

    def to_active(self, wall_ts: float) -> float:
        """Vessel-active time of a wall timestamp: ``wall_ts`` less all stasis before it."""
        i = bisect.bisect_right(self._ends, wall_ts)
        stasis = self._before[i]
        if i < len(self._starts) and self._starts[i] < wall_ts:
            stasis += wall_ts - self._starts[i]  # inside a stasis: active time stood still
        return wall_ts - stasis

    def from_active(self, active_ts: float) -> float:
        """The earliest wall timestamp whose vessel-active time is ``active_ts``."""
        i = bisect.bisect_left(self._active_starts, active_ts)
        return active_ts + self._before[i]

    def active_now(self) -> float:
        """Vessel-active time now. Persist it to measure an interval across restarts."""
        return self.to_active(self._wall_fn())

    def active_elapsed(self, since_wall: float, now_wall: float | None = None) -> float:
        """Vessel-active seconds from ``since_wall`` to ``now_wall`` (default now); never negative."""
        now = self._wall_fn() if now_wall is None else now_wall
        return max(0.0, self.to_active(now) - self.to_active(since_wall))

    def wall_cutoff(self, active_seconds: float, now_wall: float | None = None) -> float:
        """The wall timestamp ``c`` with ``t < c`` exactly when ``t`` is more than ``active_seconds`` old.

        Age is vessel-active time at ``now_wall`` (default now). With an empty ledger ``c`` is
        ``now_wall - active_seconds``.
        """
        now = self._wall_fn() if now_wall is None else now_wall
        return self.from_active(self.to_active(now) - active_seconds)

    async def start(self, *, previous_shutdown_wall: float | None = None) -> StasisInterval | None:
        """Load the ledger, record this boot's stasis once, persist a mark and start the heartbeat.

        The stasis runs from the later of the persisted last-alive mark and
        ``previous_shutdown_wall`` to now, never from before the end of the last recorded
        stasis. With neither mark (a first boot), or with a start at or after now (the
        wall clock moved back), nothing is recorded. A non-finite mark is ignored and a
        non-finite wall time raises ``ValueError``, so no ledger value is ever NaN or infinite.
        A second call returns the first call's result. A database failure propagates; the
        caller decides how to degrade.
        """
        if self._started:
            return self._boot_stasis
        self._started = True
        now = _finite(self._wall_fn())
        if now is None:
            raise ValueError("BF-1018: the wall clock returned a non-finite time")
        previous_shutdown_wall = _finite(previous_shutdown_wall)  # a corrupt record never reaches the ledger
        last_alive: float | None = None
        previous_stop = "unrecorded"  # BF-1041: no database, or a ledger with no vessel_run row
        if self._db_path:
            self._db = await self._connection_factory.connect(self._db_path)
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
            loaded_alive, loaded_clean = await self._load()
            last_alive = _finite(loaded_alive)
            if loaded_clean is not None:
                previous_stop = "clean" if loaded_clean else "unclean"
        marks = [
            (float(mark), source)
            for mark, source in ((last_alive, "heartbeat"), (previous_shutdown_wall, "session_record"))
            if mark is not None
        ]
        interval: StasisInterval | None = None
        if marks:
            begin, source = max(marks)
            if self._ends and begin < self._ends[-1]:
                begin = self._ends[-1]  # never count a recorded stasis twice
            if begin < now:
                interval = StasisInterval(
                    begin, now, source, stop=previous_stop, heartbeat_seconds=self._heartbeat_seconds,
                )
        if self._db is not None:
            if interval is not None:
                # Both marks the start was chosen from are kept, for audit and the #1927 restart series.
                await self._db.execute(
                    "INSERT INTO stasis_interval (start_wall, end_wall, source, heartbeat_wall, "
                    "session_shutdown_wall, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        interval.start_wall, interval.end_wall, interval.source, last_alive,
                        None if previous_shutdown_wall is None else float(previous_shutdown_wall), now,
                    ),
                )
            await self._db.execute(
                "INSERT INTO vessel_alive (id, last_alive_wall) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET last_alive_wall = excluded.last_alive_wall",
                (now,),
            )
            # BF-1041: this run is running until a stop() saves its final mark; same commit as the mark.
            await self._db.execute(
                "INSERT INTO vessel_run (id, stopped_clean) VALUES (1, 0) "
                "ON CONFLICT(id) DO UPDATE SET stopped_clean = excluded.stopped_clean",
            )
            await self._db.commit()
            self._heartbeat_task = asyncio.create_task(
                self._heartbeat_loop(), name="bf1018-vessel-clock-heartbeat",
            )
        if interval is not None:
            self._intervals.append(interval)
            self._index()
        self._boot_stasis = interval
        self._ready = True
        return interval

    async def stop(self) -> None:
        """Stop the heartbeat, persist a final last-alive mark and close. Safe before start and twice."""
        task, self._heartbeat_task = self._heartbeat_task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._db is not None:
            try:
                await self._write_mark(clean=True)  # BF-1041: the final mark and the clean stop, one commit
            finally:
                db, self._db = self._db, None  # a cancelled stop() (the shutdown bound) still closes the handle
                await db.close()

    async def _load(self) -> tuple[float | None, bool | None]:
        """Read the recorded stasis intervals, the last-alive mark and the previous run's stop flag.

        BF-1041: the flag is True when the previous run's ``stop()`` saved its final mark, False
        when that run started the clock and never did, and None when no run has written it.
        """
        self._intervals = await _read_intervals(self._db)
        self._index()
        cursor = await self._db.execute("SELECT last_alive_wall FROM vessel_alive WHERE id = 1")
        row = await cursor.fetchone()
        cursor = await self._db.execute("SELECT stopped_clean FROM vessel_run WHERE id = 1")
        stop_row = await cursor.fetchone()
        return (float(row[0]) if row else None), (None if stop_row is None else stop_row[0] == 1)

    def _index(self) -> None:
        """Rebuild the sorted lists that ``to_active`` and ``from_active`` bisect."""
        self._starts = [iv.start_wall for iv in self._intervals]
        self._ends = [iv.end_wall for iv in self._intervals]
        before = [0.0]
        for iv in self._intervals:
            before.append(before[-1] + iv.seconds)
        self._before = before
        self._active_starts = [s - b for s, b in zip(self._starts, before)]

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(self._heartbeat_seconds)
            await self._write_mark()

    async def _write_mark(self, *, clean: bool = False) -> None:
        """Persist the last-alive mark (log-and-degrade).

        A missed mark only moves a later crash's stasis start earlier, so memory ages
        less, never more. BF-1041: ``clean=True`` (the final mark of ``stop()``) also
        marks this run's stop clean, in the same commit; when that write fails, neither
        is saved and the next boot reads the stop as unclean.
        """
        if self._db is None:
            return
        try:
            mark = _finite(self._wall_fn())
            if mark is None:
                raise ValueError("the wall clock returned a non-finite time")
            await self._db.execute(
                "UPDATE vessel_alive SET last_alive_wall = ? WHERE id = 1", (mark,),
            )
            if clean:
                await self._db.execute("UPDATE vessel_run SET stopped_clean = 1 WHERE id = 1")
            await self._db.commit()
        except Exception:
            if not self._mark_failing:
                logger.warning(
                    "BF-1018: the vessel clock could not persist its last-alive mark; after a crash "
                    "the next boot would count part of this run as stasis",
                    exc_info=True,
                )
            self._mark_failing = True
            return
        self._mark_failing = False


def active_age(clock: VesselClock | None, since_wall: float, now_wall: float) -> float:
    """AD-1375 (#1932): seconds from ``since_wall`` to ``now_wall``, vessel-active with a clock.

    Without a clock it is the wall difference, as every converted reader computed before. With
    one it leaves out each recorded stasis between the two, and with an empty ledger it equals
    the wall difference exactly. Not clamped: a reader that clamped still clamps. Stored
    timestamps stay wall-clock (BF-1018); this converts when an age is computed.
    """
    if clock is None:
        return now_wall - since_wall
    return clock.to_active(now_wall) - clock.to_active(since_wall)


def retention_cutoff(clock: VesselClock | None, days: float, now_wall: float) -> float:
    """BF-1180 (#2337): the wall time before which a row is older than ``days`` days the ship ran.

    Without a clock it is ``now_wall`` less the days, as every store computed before.
    """
    keep_seconds = days * 86400
    if clock is None:
        return now_wall - keep_seconds
    return clock.wall_cutoff(keep_seconds, now_wall)


def prunable_days(clock: VesselClock | None, days: int, store: str) -> int:
    """BF-1180: ``days`` once the clock's ledger is loaded, else 0, which a store's prune reads as "no age limit".

    An unloaded ledger would count the time the ship was off and delete the last session's rows.
    """
    if days > 0 and (clock is None or not clock.ready):
        logger.warning(
            "BF-1180: the vessel clock has no loaded ledger, so %s is not pruned by age this time; "
            "its row cap still applies",
            store,
        )
        return 0
    return days


async def record_past_stasis(
    db_path: str,
    start_wall: float,
    end_wall: float,
    *,
    dry_run: bool = False,
    connection_factory: "ConnectionFactory | None" = None,
    wall_fn: Callable[[], float] = time.time,
) -> PastStasisResult:
    """BF-1018 (#1927): add one stasis that no clock recorded to the ledger at ``db_path``.

    For the operator's command, with the vessel down: a running clock holds its rows in
    memory and would not see the new one. The caller makes sure that no vessel runs on the
    data directory and that the ledger exists.

    Refused with ``PastStasisRefused``, and nothing written: a value that is not finite, a
    start that is no wall time, a start at or after the end, an end in the future, time shared
    with a recorded stasis, a ledger no vessel has run on, and an end after the last-alive
    mark, because the next ``start()`` records the stop the vessel is in. An interval the
    ledger already holds is not added again. The check and the insert are one transaction,
    and nothing is read after the commit. A database failure propagates.

    With no ``connection_factory``, a dry run goes through BF-906's read-only connection, which
    never creates the file. A supplied factory is asked for its ordinary connection, because the
    protocol has no other; a dry run then still sends no write.
    """
    now, start, end = _finite(wall_fn()), _finite(start_wall), _finite(end_wall)
    if now is None or start is None or end is None:
        raise PastStasisRefused("the start, the end and the wall clock must be finite numbers")
    if start < EARLIEST_STASIS_WALL:
        raise PastStasisRefused(
            "the start is no wall time of a vessel; give an instant such as 2026-12-01T07:17:40Z"
        )
    if not start < end:
        raise PastStasisRefused("a stasis must start before its end")
    if end > now:
        raise PastStasisRefused("the stasis ends in the future")
    interval = StasisInterval(start, end, OPERATOR_SOURCE)
    db: Any
    if connection_factory is None:
        from probos.storage.sqlite_factory import default_factory

        db = await default_factory.connect(db_path, read_only=dry_run)
    else:
        db = await connection_factory.connect(db_path)
    try:
        if not dry_run:
            await db.execute("BEGIN IMMEDIATE")  # no other writer between the check and the insert
        rows = await _read_intervals(db)
        already = any(iv.start_wall == start and iv.end_wall == end for iv in rows)
        if not already:
            cursor = await db.execute("SELECT last_alive_wall FROM vessel_alive WHERE id = 1")
            mark = await cursor.fetchone()
            last_alive = _finite(mark[0]) if mark else None
            if last_alive is None:
                raise PastStasisRefused("the ledger holds no last-alive mark, so no vessel has run on it")
            for iv in rows:
                if iv.start_wall < end and start < iv.end_wall:
                    raise PastStasisRefused(
                        f"the stasis overlaps the recorded one from {utc_text(iv.start_wall)} to "
                        f"{utc_text(iv.end_wall)} ({iv.source})"
                    )
            if end > last_alive:
                raise PastStasisRefused(
                    f"the stasis ends after the last-alive mark {utc_text(last_alive)}; the next start "
                    "records the stop the vessel is in"
                )
        if not dry_run and not already:
            await db.execute(
                "INSERT INTO stasis_interval (start_wall, end_wall, source, recorded_at) VALUES (?, ?, ?, ?)",
                (start, end, OPERATOR_SOURCE, now),
            )
            await db.commit()  # the one row, whole or not at all
            # No read here: if it failed, a committed row would be reported as a failure.
            rows = sorted([*rows, interval], key=lambda iv: iv.start_wall)
        return PastStasisResult(interval, not dry_run and not already, already, tuple(rows))
    finally:
        await db.close()  # without a commit SQLite rolls the transaction back
