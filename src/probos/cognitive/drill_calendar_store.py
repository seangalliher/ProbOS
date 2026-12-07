"""AD-628i (#1928): the drill calendar's store, an append-only change record.

``DrillCalendar`` (AD-628d) held its drills in memory only, so a restart cleared
them. This store keeps one ``drill_event`` row per change: a drill scheduled,
executed or marked missed. Each row holds the drill's whole state after the
change, the actor that made it and both clocks: ``wall`` and, when the calendar
holds the BF-1018 vessel clock, ``active``. ``DrillCalendar.load()`` replays the
rows at boot. Nothing here updates or deletes a row; the rows are the status
history.

The schema is versioned with ``PRAGMA user_version``. ``start()`` reads the
version and runs ``PRAGMA quick_check`` before it writes anything, and raises for
a file it cannot read as this version, so nothing is written into a store this
code does not understand. A later schema raises ``SCHEMA_VERSION`` and migrates
each lower version in ``start()``.

``append()`` is synchronous, because LIMDU schedules drills from synchronous
code; one writer task commits the queued rows in order. ``flush()`` waits for the
queue and ``stop()`` flushes, then releases the connection.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import astuple, dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory

logger = logging.getLogger(__name__)

DRILL_CALENDAR_DB = "drill_calendar.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of ``_SCHEMA``. ``start()`` takes 0 (a new file) or this value and raises for any other."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS drill_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    drill_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('scheduled', 'executed', 'missed')),
    agent_id TEXT NOT NULL,
    qualification_test TEXT NOT NULL,
    scheduled_at REAL NOT NULL,
    created_at REAL,
    result_ref TEXT,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    wall REAL NOT NULL,
    active REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS drill_event_one_schedule ON drill_event (drill_id) WHERE kind = 'scheduled';
"""

_INSERT = (
    "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, "
    "created_at, result_ref, reason, actor, wall, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_SELECT = (
    "SELECT drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
    "result_ref, reason, actor, wall, active FROM drill_event ORDER BY seq"
)


class DrillCalendarStoreError(RuntimeError):
    """The store holds something this code cannot read as a version-1 drill calendar."""


@dataclass(frozen=True)
class DrillEvent:
    """One change-record row: a drill's whole state after one change, its actor, and both clocks.

    The field order is the column order of ``_INSERT`` and ``_SELECT``.
    """

    drill_id: str
    kind: str
    agent_id: str
    qualification_test: str
    scheduled_at: float
    created_at: float | None
    result_ref: str | None
    reason: str
    actor: str
    wall: float
    active: float | None


class DrillCalendarStore:
    """AD-628i: the drill calendar's change record (``drill_calendar.db``), through the ``ConnectionFactory``."""

    def __init__(
        self,
        *,
        db_path: str,
        connection_factory: "ConnectionFactory | None" = None,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._connection_factory = connection_factory
        self._db: Any = None
        self._pending: list[DrillEvent] = []
        self._writer: asyncio.Task[None] | None = None
        # True once a queued row could not be written or a row arrived while the store was not open.
        self.write_failed = False

    async def start(self) -> list[DrillEvent]:
        """Open the store and return its change record, oldest row first.

        Raises ``RuntimeError`` when the store is already open, and
        ``DrillCalendarStoreError`` when ``PRAGMA user_version`` is neither 0 nor
        ``SCHEMA_VERSION`` or ``PRAGMA quick_check`` answers anything but ``ok``. An error
        of the connection or of SQLite (a file that is not a database) propagates. Nothing
        is written before both checks pass; a file at version 0 then gets ``_SCHEMA`` and
        version ``SCHEMA_VERSION``.
        """
        if self._db is not None:
            raise RuntimeError("AD-628i: the drill calendar store is already open")
        self._db = await self._connection_factory.connect(self._db_path)
        version = await self._scalar("PRAGMA user_version")
        if version not in (0, SCHEMA_VERSION):
            raise DrillCalendarStoreError(
                f"AD-628i: drill calendar schema version {version!r}; this code reads 0 and {SCHEMA_VERSION}"
            )
        check = await self._scalar("PRAGMA quick_check")
        if check != "ok":
            raise DrillCalendarStoreError(f"AD-628i: drill calendar integrity check answered {check!r}")
        if version == 0:
            await self._db.executescript(_SCHEMA)
            await self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            await self._db.commit()
        cursor = await self._db.execute(_SELECT)
        rows = await cursor.fetchall()
        return [DrillEvent(*row) for row in rows]

    def append(self, event: DrillEvent) -> None:
        """Queue ``event``; the writer task commits queued rows in order.

        When the store is not open (``self._db is None``) the row is dropped, a warning is
        logged and ``write_failed`` is set. Starting a writer needs a running event loop.
        """
        if self._db is None:
            logger.warning("AD-628i: drill calendar row for %s dropped: the store is not open", event.drill_id)
            self.write_failed = True
            return
        self._pending.append(event)
        if self._writer is None or self._writer.done():
            self._writer = asyncio.get_running_loop().create_task(
                self._drain(), name="ad628i-drill-calendar-writer",
            )

    async def flush(self) -> None:
        """Wait until the writer has committed or dropped every queued row.

        Cancelling the caller leaves the writer running (``asyncio.shield``).
        """
        writer = self._writer
        if writer is not None and not writer.done():
            await asyncio.shield(writer)

    async def stop(self) -> None:
        """Flush, then release the connection. Safe before ``start()`` and twice."""
        try:
            await self.flush()
        finally:
            db, self._db = self._db, None  # a cancelled flush still releases the handle
            if db is not None:
                await db.close()

    async def _scalar(self, sql: str) -> Any:
        cursor = await self._db.execute(sql)
        row = await cursor.fetchone()
        return row[0] if row else None

    async def _drain(self) -> None:
        """Commit queued rows one at a time, in order (log-and-degrade).

        The first failed write is logged at error. Any failure sets ``write_failed`` and
        drops the queue, so the calendar's ``persistence`` reads ``"unknown"`` from then on.
        """
        while self._pending and self._db is not None:
            event = self._pending[0]
            try:
                await self._db.execute(_INSERT, astuple(event))
                await self._db.commit()
            except Exception:
                if not self.write_failed:
                    logger.error(
                        "AD-628i: the drill calendar could not write its change record; drill changes "
                        "from now on are kept in memory only",
                        exc_info=True,
                    )
                self.write_failed = True
                self._pending.clear()
                return
            self._pending.pop(0)
