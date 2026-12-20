"""AD-1428 S1 (#2076): the deliberation shadow store, one row per measured group chat fan-out.

While ``group_chat.deliberation_metrics_enabled`` is on, each group chat fan-out that is not a task room writes at
most one ``deliberation_shadow_event`` row: when, the thread id, the counts, the two spreads, the first converged
round, the final reading, the dissent count, whether the spreads were computed, and the threshold and window they
were read with (``deliberation_metrics`` states what the figures mean and what they do not). It writes none when its
write fails, and none when the deadline of ``record()`` passes unless its commit was already running (the limits
below). No column holds reply text, a callsign or an agent id. No agent reads this file, and nothing in it changes a
reply, a trust value, a weight, a turn or when a chat ends.

The store holds no connection between calls: ``start()``, ``append()`` and ``read()`` each open one through the
``ConnectionFactory`` with ``PRAGMA busy_timeout`` set to ``BUSY_TIMEOUT_MS`` (``_open``) and release it before
returning, through ``_release``. ``start()`` reads ``PRAGMA user_version`` before it writes and refuses (False,
logged) a file of another version, a version-0 file that already holds a schema object, or a version-1 file it
cannot write (``_WRITE_PROBE``). ``append()`` holds the store's writer lock from its connection to its release, so
the appends of one store run one after another; it inserts its row and deletes the rows older than the retention in
one transaction; nothing updates a row. ``record()`` measures on a worker thread and appends, the wait for the lock
included, inside one ``RECORD_TIMEOUT_SECONDS`` deadline and raises no ``Exception``, so the fan-out that awaits it
behaves as before whatever the store does.

Limits of the deadline, stated once here. A measure that outlasts it is abandoned: ``record()`` returns, and the
worker thread ends when the measure does, sharing the interpreter lock with the event loop meanwhile. A SQLite call
already running on aiosqlite's thread cannot be cancelled: when the deadline cancels an append, its release waits
behind that call, and ``record()`` waits for the release. A lock held outside the writer lock fails the call within
``BUSY_TIMEOUT_MS``; a call slow for another reason (a stalled disk) holds ``record()`` past the deadline by that
call's own duration.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.deliberation_metrics import DeliberationMeasure, measure_deliberation

if TYPE_CHECKING:
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

DELIBERATION_SHADOW_DB = "deliberation_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write; past it, ``record()`` logs and returns False (limits: module
docstring)."""

BUSY_TIMEOUT_MS = 250
"""``PRAGMA busy_timeout`` of each connection the store opens. The writer lock keeps one store's appends from waiting
on each other, so a lock met here is held outside it: another process, another store object on the same file, or a
``read()``, which does not take the writer lock (its callers are the tests and the baseline report). An eighth of the
deadline lets one statement that meets such a lock fail, and the release that follows it, inside
``RECORD_TIMEOUT_SECONDS`` instead of waiting out the driver's default."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS deliberation_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    thread_id TEXT NOT NULL,
    reply_count INTEGER NOT NULL,
    participant_count INTEGER NOT NULL,
    round_count INTEGER NOT NULL,
    round0_spread REAL,
    final_spread REAL,
    first_converged_round INTEGER,
    converged_final INTEGER NOT NULL,
    dissent_count INTEGER,
    spreads_measured INTEGER NOT NULL,
    convergence_threshold REAL NOT NULL,
    convergence_window INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS deliberation_shadow_event_wall ON deliberation_shadow_event (recorded_wall);
"""

_INSERT = (
    "INSERT INTO deliberation_shadow_event (recorded_wall, thread_id, reply_count, participant_count, round_count, "
    "round0_spread, final_spread, first_converged_round, converged_final, dissent_count, spreads_measured, "
    "convergence_threshold, convergence_window) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM deliberation_shadow_event WHERE recorded_wall < ?"
_WRITE_PROBE = "BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\nROLLBACK;\n"
"""Proves a version-1 file can be written and changes nothing: a write transaction that deletes no row, rolled back."""
_SELECT = (
    "SELECT recorded_wall, thread_id, reply_count, participant_count, round_count, round0_spread, final_spread, "
    "first_converged_round, converged_final, dissent_count, spreads_measured, convergence_threshold, "
    "convergence_window FROM deliberation_shadow_event ORDER BY seq"
)


@dataclass(frozen=True)
class DeliberationShadowRow:
    """One stored row: when, which thread, and the fan-out's measure."""

    recorded_wall: float
    thread_id: str
    measure: DeliberationMeasure

    def params(self) -> tuple[Any, ...]:
        """The row as ``_INSERT`` parameters (``converged_final`` and ``spreads_measured`` as 0 or 1)."""
        m = self.measure
        return (
            self.recorded_wall, self.thread_id, m.reply_count, m.participant_count, m.round_count,
            m.round0_spread, m.final_spread, m.first_converged_round, int(m.converged_final), m.dissent_count,
            int(m.spreads_measured), m.convergence_threshold, m.convergence_window,
        )


def _row(values: Sequence[Any]) -> DeliberationShadowRow:
    return DeliberationShadowRow(
        values[0], values[1],
        DeliberationMeasure(
            reply_count=values[2], participant_count=values[3], round_count=values[4], round0_spread=values[5],
            final_spread=values[6], first_converged_round=values[7], converged_final=bool(values[8]),
            dissent_count=values[9], spreads_measured=bool(values[10]), convergence_threshold=values[11],
            convergence_window=values[12],
        ),
    )


async def _scalar(db: DatabaseConnection, sql: str) -> Any:
    cursor = await db.execute(sql)
    row = await cursor.fetchone()
    return row[0] if row else None


async def _release(db: DatabaseConnection) -> None:
    """Release one connection; a failure is logged with its exception type and not raised (log-and-degrade)."""
    try:
        await db.close()
    except Exception as exc:
        logger.warning(
            "AD-1428: a deliberation shadow store connection was not released cleanly (%s)", type(exc).__name__,
        )


async def _open(factory: ConnectionFactory, db_path: str) -> DatabaseConnection:
    """One connection with ``BUSY_TIMEOUT_MS`` set. When the setting raises or is cancelled, the connection is
    released and the error propagates."""
    db = await factory.connect(db_path)
    try:
        await db.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    except BaseException:
        await _release(db)
        raise
    return db


class DeliberationShadowStore:
    """The deliberation shadow's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

    def __init__(
        self,
        *,
        db_path: str,
        retention_days: int,
        connection_factory: ConnectionFactory | None = None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._retention_seconds = float(retention_days) * 86400.0
        self._factory = connection_factory
        self._wall_fn = wall_fn
        self._ready = False
        self._write_lock = asyncio.Lock()  # held by append() from its connection to its release (module docstring)

    @property
    def ready(self) -> bool:
        """True after a ``start()`` that returned True."""
        return self._ready

    async def start(self) -> bool:
        """Create the schema in a new file, or accept a file of ``SCHEMA_VERSION``.

        Returns False, logged as a warning and with nothing written, when the file cannot be opened, holds another
        ``PRAGMA user_version``, is at version 0 but already holds a schema object, or is at version 1 but cannot
        be written (``_WRITE_PROBE`` raises). The schema and the version are written in one transaction.
        """
        try:
            db = await _open(self._factory, self._db_path)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation shadow store %s could not be opened; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        try:
            version = await _scalar(db, "PRAGMA user_version")
            if version not in (0, SCHEMA_VERSION):
                logger.warning(
                    "AD-1428: %s has schema version %r and this code writes %d; it is left unwritten and nothing is "
                    "recorded",
                    self._db_path, version, SCHEMA_VERSION,
                )
                return False
            if version == 0:
                if await _scalar(db, "SELECT count(*) FROM sqlite_master"):
                    logger.warning(
                        "AD-1428: %s holds schema objects but no schema version; it is left unwritten and nothing "
                        "is recorded",
                        self._db_path,
                    )
                    return False
                await db.executescript(f"BEGIN;\n{_SCHEMA}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
            else:
                await db.executescript(_WRITE_PROBE)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation shadow store %s could not be prepared; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        finally:
            await _release(db)
        self._ready = True
        return True

    async def append(self, row: DeliberationShadowRow) -> bool:
        """Insert ``row`` and delete the rows older than the retention, in one transaction, holding the writer lock
        from the connection to its release.

        True when written. False before a ``start()`` that returned True, or when the write raises (logged as a
        warning; nothing of the call is committed). A cancellation propagates.
        """
        if not self._ready:
            return False
        async with self._write_lock:
            try:
                db = await _open(self._factory, self._db_path)
            except Exception:
                logger.warning(
                    "AD-1428: the deliberation row of thread %s was not recorded: the store could not be opened",
                    row.thread_id, exc_info=True,
                )
                return False
            try:
                await db.execute(_INSERT, row.params())
                await db.execute(_PRUNE, (self._wall_fn() - self._retention_seconds,))
                await db.commit()
            except Exception:
                logger.warning(
                    "AD-1428: the deliberation row of thread %s was not recorded", row.thread_id, exc_info=True,
                )
                return False
            finally:
                await _release(db)
        return True

    async def record(
        self,
        config: object | None,
        *,
        thread_id: str,
        replies: Sequence[Mapping[str, str]],
        round_ends: Sequence[int],
        convergence_window: int,
    ) -> bool:
        """Measure one fan-out on a worker thread with the facilitator ``config`` builds and append its row, both
        inside one ``RECORD_TIMEOUT_SECONDS`` deadline (its limits: module docstring); True when written.

        Raises no ``Exception``. A measure failure, a store failure or a passed deadline: logged as a warning, False.
        A cancellation propagates; the row may or may not have been committed by then.
        """
        try:
            # The worker thread reads its own copy of each reply (whose values are strings) and of the round ends, so
            # nothing the caller does after an abandoned measure reaches it.
            measured_replies = tuple(dict(reply) for reply in replies)
            measured_ends = tuple(round_ends)

            async def _measure_and_append() -> bool:
                measure = await asyncio.to_thread(
                    measure_deliberation, measured_replies, measured_ends,
                    facilitator=ChatFacilitator.from_config(config), convergence_window=convergence_window,
                )
                return await self.append(DeliberationShadowRow(self._wall_fn(), thread_id, measure))

            return await asyncio.wait_for(_measure_and_append(), RECORD_TIMEOUT_SECONDS)
        except Exception:
            logger.warning(
                "AD-1428: the deliberation of thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True. Raises when the file cannot be
        read. Callers: the tests and the baseline report."""
        if not self._ready:
            return []
        db = await _open(self._factory, self._db_path)
        try:
            cursor = await db.execute(_SELECT)
            rows = await cursor.fetchall()
        finally:
            await _release(db)
        return [_row(values) for values in rows]


async def build_deliberation_shadow(config: GroupChatConfig, *, data_dir: Path) -> DeliberationShadowStore | None:
    """AD-1428 S1: the runtime's store, or None.

    None, building nothing and creating no file, unless ``config.deliberation_metrics_enabled is True``; None also
    when the store refuses to start (``start()`` returns False and logs why).
    """
    if config.deliberation_metrics_enabled is not True:
        return None
    path = data_dir / DELIBERATION_SHADOW_DB
    store = DeliberationShadowStore(db_path=str(path), retention_days=config.deliberation_metrics_retention_days)
    if not await store.start():
        return None
    logger.info(
        "AD-1428: the deliberation shadow records at %s; no agent sees it and no reply, trust value or turn changes",
        path,
    )
    return store
