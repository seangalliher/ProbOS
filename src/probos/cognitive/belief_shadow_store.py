"""AD-1426 (#2074): the belief-revision shadow ledger, an append-only store.

In shadow mode a detected contradiction changes no confidence, recall weight or trust value. This store keeps, for
each one, the change an existing revision hook would make (AD-444 ``RecordsStore.contradict_entry`` /
``confirm_entry``) or, for an AD-403 episode pair, the AD-871 ``mark_contradicted`` link AD-1426 S2 writes (a
metadata key no recall score reads), so a trial can show whether a weight would lower a correct minority view
before any weight is applied (#2074, design point 4). One ``belief_shadow_event`` row per change: when, the
trigger, the hook, the target and the agent holding it, the confidence before and after (NULL when no tracker
gives one), the evidence ids and a detail object of names and numbers. No column holds record or episode content.

The store holds no connection between calls: ``start()``, ``append()`` and ``read()`` each open one through the
``ConnectionFactory`` and close it before returning, so shutdown has nothing to stop. ``start()`` reads
``PRAGMA user_version`` before it writes anything and refuses (returns False, logged) a file of another version or
a version-0 file that already holds a schema object. ``append()`` inserts its rows and deletes the rows older than
the retention window in one transaction. Nothing updates a row.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory, DatabaseConnection

logger = logging.getLogger(__name__)

BELIEF_SHADOW_DB = "belief_shadow.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of a file this code writes. ``start()`` takes 0 (a new, empty file) to it and refuses any other."""

TRIGGER_AD554_DIVERGENCE = "ad554_divergence"
TRIGGER_AD583F_MISMATCH = "ad583f_observable_mismatch"
TRIGGER_AD403_CONTRADICTION = "ad403_episode_contradiction"
TRIGGERS: tuple[str, ...] = (TRIGGER_AD554_DIVERGENCE, TRIGGER_AD583F_MISMATCH, TRIGGER_AD403_CONTRADICTION)
"""The three checks of #2074. S1 records the first; AD-1426 S2 and S3 add the others under this schema."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS belief_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    trigger_kind TEXT NOT NULL CHECK (
        trigger_kind IN ('ad554_divergence', 'ad583f_observable_mismatch', 'ad403_episode_contradiction')
    ),
    hook TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    target_id TEXT NOT NULL,
    holder TEXT NOT NULL,
    confidence_before REAL,
    confidence_would_be REAL,
    would_auto_supersede INTEGER,
    evidence_ids TEXT NOT NULL,
    detail TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS belief_shadow_event_wall ON belief_shadow_event (recorded_wall);
"""

_INSERT = (
    "INSERT INTO belief_shadow_event (recorded_wall, trigger_kind, hook, target_kind, target_id, holder, "
    "confidence_before, confidence_would_be, would_auto_supersede, evidence_ids, detail) "
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_PRUNE = "DELETE FROM belief_shadow_event WHERE recorded_wall < ?"
_SELECT = (
    "SELECT recorded_wall, trigger_kind, hook, target_kind, target_id, holder, confidence_before, "
    "confidence_would_be, would_auto_supersede, evidence_ids, detail FROM belief_shadow_event ORDER BY seq"
)


@dataclass(frozen=True)
class BeliefShadowRow:
    """One recorded change (one a hook would make, or the AD-403 link S2 wrote), in ``_INSERT``'s column order.

    ``holder`` is the agent whose belief the hook would change: the author's callsign for a Ship's Records path, the
    agent id for an episode, the author's agent id for a Ward Room post (AD-1426 S3). ``evidence_ids`` are record
    paths, episode ids or, for an AD-583f row, the name of the state provider that found the claim false.
    ``detail`` holds names, ids, digests and numbers (a topic, a similarity), never content.
    """

    recorded_wall: float
    trigger_kind: str
    hook: str
    target_kind: str
    target_id: str
    holder: str
    confidence_before: float | None
    confidence_would_be: float | None
    would_auto_supersede: bool | None
    evidence_ids: tuple[str, ...]
    detail: dict[str, Any] = field(default_factory=dict)

    def params(self) -> tuple[Any, ...]:
        """The row as ``_INSERT`` parameters: JSON for the two collections, 0 or 1 (or NULL) for the flag."""
        flag = None if self.would_auto_supersede is None else int(self.would_auto_supersede)
        return (
            self.recorded_wall, self.trigger_kind, self.hook, self.target_kind, self.target_id, self.holder,
            self.confidence_before, self.confidence_would_be, flag,
            json.dumps(list(self.evidence_ids)), json.dumps(self.detail, sort_keys=True),
        )


def _row(values: Sequence[Any]) -> BeliefShadowRow:
    flag = values[8]
    return BeliefShadowRow(
        *values[:8], None if flag is None else bool(flag), tuple(json.loads(values[9])), json.loads(values[10]),
    )


async def _scalar(db: DatabaseConnection, sql: str) -> Any:
    cursor = await db.execute(sql)
    row = await cursor.fetchone()
    return row[0] if row else None


async def _release(db: DatabaseConnection) -> None:
    try:
        await db.close()
    except Exception:
        logger.warning("AD-1426: a belief shadow store connection did not close cleanly", exc_info=True)


class BeliefShadowStore:
    """The shadow ledger's file (module docstring). Log-and-degrade: only ``read()`` may raise an ``Exception``."""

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

    @property
    def ready(self) -> bool:
        """True after a ``start()`` that returned True."""
        return self._ready

    async def start(self) -> bool:
        """Create the schema in a new file, or accept a file of ``SCHEMA_VERSION``.

        Returns False, logged as a warning and with nothing written, when the file cannot be opened, holds another
        ``PRAGMA user_version``, or is at version 0 but already holds a schema object (a file this store did not
        create). The schema and the version are written in one transaction.
        """
        try:
            db = await self._factory.connect(self._db_path)
        except Exception:
            logger.warning(
                "AD-1426: the belief shadow store %s could not be opened; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        try:
            version = await _scalar(db, "PRAGMA user_version")
            if version not in (0, SCHEMA_VERSION):
                logger.warning(
                    "AD-1426: %s has schema version %r and this code writes %d; it is left unwritten and "
                    "nothing is recorded",
                    self._db_path, version, SCHEMA_VERSION,
                )
                return False
            if version == 0:
                if await _scalar(db, "SELECT count(*) FROM sqlite_master"):
                    logger.warning(
                        "AD-1426: %s holds schema objects but no schema version; it is left unwritten and "
                        "nothing is recorded",
                        self._db_path,
                    )
                    return False
                await db.executescript(f"BEGIN;\n{_SCHEMA}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
        except Exception:
            logger.warning(
                "AD-1426: the belief shadow store %s could not be prepared; nothing is recorded", self._db_path,
                exc_info=True,
            )
            return False
        finally:
            await _release(db)
        self._ready = True
        return True

    async def append(self, rows: Sequence[BeliefShadowRow]) -> int:
        """Insert ``rows`` and delete the rows older than the retention window, in one transaction.

        Returns the number inserted: 0 for no rows, before a ``start()`` that returned True, or when the write
        raises (logged as a warning; nothing of the call is committed).
        """
        if not rows or not self._ready:
            return 0
        try:
            db = await self._factory.connect(self._db_path)
        except Exception:
            logger.warning(
                "AD-1426: %d belief shadow rows were not recorded: the store could not be opened", len(rows),
                exc_info=True,
            )
            return 0
        try:
            await db.executemany(_INSERT, [row.params() for row in rows])
            await db.execute(_PRUNE, (self._wall_fn() - self._retention_seconds,))
            await db.commit()
        except Exception:
            logger.warning("AD-1426: %d belief shadow rows were not recorded", len(rows), exc_info=True)
            return 0
        finally:
            await _release(db)
        return len(rows)

    async def read(self) -> list[BeliefShadowRow]:
        """Every stored row, oldest first; [] before a ``start()`` that returned True.

        Raises when the file cannot be read. Callers: the tests and the trial's report.
        """
        if not self._ready:
            return []
        db = await self._factory.connect(self._db_path)
        try:
            cursor = await db.execute(_SELECT)
            rows = await cursor.fetchall()
        finally:
            await db.close()
        return [_row(values) for values in rows]
