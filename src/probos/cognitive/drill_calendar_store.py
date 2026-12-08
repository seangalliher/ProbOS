"""AD-628i (#1928): the drill calendar's store, an append-only change record.

``DrillCalendar`` (AD-628d) held its drills in memory only, so a restart cleared
them. This store keeps one ``drill_event`` row per change: a drill scheduled,
executed or marked missed. Each row holds the drill's whole state after the
change, the actor that made it and both clocks: ``wall`` and, when the calendar
holds the BF-1018 vessel clock, ``active``. ``DrillCalendar.load()`` replays the
rows at boot. Nothing here updates or deletes a row; the rows are the status
history.

The schema is versioned with ``PRAGMA user_version``. ``start()`` reads the
version, runs ``PRAGMA quick_check`` and, for a version-0 file, checks that it
holds no schema object, all before it writes anything; it raises for a file that
fails a check, so nothing is written into a store this code does not understand.
A file below ``SCHEMA_VERSION`` then gets the script of each later version and the
new version in one transaction. Version 2 (AD-628i S2) adds ``drill_notice``: one
row per missed drill whose notice was delivered, written only by
``DrillDueChecker``.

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

SCHEMA_VERSION = 2
"""``PRAGMA user_version`` after ``_MIGRATIONS``. ``start()`` takes 0 (a new file) to this value and raises for any other."""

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

# AD-628i S2, version 2: one row per missed drill whose notice was delivered; the first stored row wins.
_SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS drill_notice (
    drill_id TEXT PRIMARY KEY,
    due_active REAL NOT NULL,
    reason TEXT NOT NULL,
    notified_wall REAL NOT NULL,
    notified_active REAL
);
"""

# (version, script): a file at version v gets every script whose version is above v, in this order.
_MIGRATIONS: tuple[tuple[int, str], ...] = ((1, _SCHEMA), (2, _SCHEMA_V2))

_INSERT_NOTICE = (
    "INSERT OR IGNORE INTO drill_notice (drill_id, due_active, reason, notified_wall, notified_active) "
    "VALUES (?, ?, ?, ?, ?)"
)
_SELECT_NOTICES = "SELECT drill_id, due_active, reason, notified_wall, notified_active FROM drill_notice"


class DrillCalendarStoreError(RuntimeError):
    """The store holds something this code cannot read as a drill calendar of version 0 to ``SCHEMA_VERSION``."""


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


@dataclass(frozen=True)
class DrillNotice:
    """AD-628i S2: the notice of a missed drill was delivered (``DrillDueChecker``'s ``notify`` returned True).

    The field order is the column order of ``_INSERT_NOTICE`` and ``_SELECT_NOTICES``. ``due_active`` is the
    vessel-active time the drill came due (its wall ``scheduled_at`` when it has none); ``notified_wall`` is the
    wall time read once ``notify`` had returned True, and ``notified_active`` the vessel-active time of that
    reading (None without a clock).
    """

    drill_id: str
    due_active: float
    reason: str
    notified_wall: float
    notified_active: float | None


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
        """Open the store, bring its schema to ``SCHEMA_VERSION`` and return its change record, oldest row first.

        Raises ``RuntimeError`` when the store is already open, and ``DrillCalendarStoreError`` when
        ``PRAGMA user_version`` is below 0 or above ``SCHEMA_VERSION``, when ``PRAGMA quick_check`` answers
        anything but ``ok``, or when the version is 0 and ``sqlite_master`` lists any schema object (a file this
        store did not create). An error of the connection or of SQLite (a file that is not a database)
        propagates. Nothing is written before these checks pass. A file below ``SCHEMA_VERSION`` then gets the
        script of each later version in ``_MIGRATIONS`` and ``SCHEMA_VERSION`` in one transaction, so a
        migration that raises commits nothing.
        """
        if self._db is not None:
            raise RuntimeError("AD-628i: the drill calendar store is already open")
        self._db = await self._connection_factory.connect(self._db_path)
        version = await self._scalar("PRAGMA user_version")
        if not 0 <= version <= SCHEMA_VERSION:
            raise DrillCalendarStoreError(
                f"AD-628i: drill calendar schema version {version!r}; this code reads 0 to {SCHEMA_VERSION}"
            )
        check = await self._scalar("PRAGMA quick_check")
        if check != "ok":
            raise DrillCalendarStoreError(f"AD-628i: drill calendar integrity check answered {check!r}")
        if version == 0:
            objects = await self._scalar("SELECT count(*) FROM sqlite_master")
            if objects:
                raise DrillCalendarStoreError(
                    f"AD-628i: the drill calendar file is at schema version 0 but holds {objects} schema objects"
                )
        if version < SCHEMA_VERSION:
            scripts = "".join(script for target, script in _MIGRATIONS if target > version)
            await self._db.executescript(f"BEGIN;\n{scripts}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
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

    async def notices(self) -> dict[str, DrillNotice]:
        """AD-628i S2: the stored notices by drill id. Raises ``RuntimeError`` when the store is not open."""
        if self._db is None:
            raise RuntimeError("AD-628i: the drill calendar store is not open")
        cursor = await self._db.execute(_SELECT_NOTICES)
        rows = await cursor.fetchall()
        return {row[0]: DrillNotice(*row) for row in rows}

    async def record_notice(self, notice: DrillNotice) -> bool:
        """AD-628i S2: store ``notice`` after the queued change-record rows are committed (log-and-degrade).

        Returns True when the row was committed or a row for its drill was already stored (``INSERT OR IGNORE``).
        Returns False, writing nothing, when after the flush the store is not open or ``write_failed`` is set. A
        write that raises is logged at error, sets ``write_failed`` and returns False, so the calendar's
        ``persistence`` reads ``"unknown"`` from then on.
        """
        await self.flush()
        if self._db is None or self.write_failed:
            return False
        try:
            await self._db.execute(_INSERT_NOTICE, astuple(notice))
            await self._db.commit()
        except Exception:
            logger.error(
                "AD-628i: the drill calendar could not store the notice of drill %s", notice.drill_id, exc_info=True,
            )
            self.write_failed = True
            return False
        return True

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
