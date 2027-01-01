"""AD-1450 (#1946): which models each crew member was found with at the ship's starts.

One row for the first start that saw a member, and one for each change after it. A row holds ids, model names and
times, and no text of a prompt or a memory. The table is part of ``acm.db``, the crew's service record:
``AgentCapitalService`` makes this object at its start and gives it its connection and its write lock (BF-906 A3).
Rows are added and never taken out; of a stored row only the two delivery times are set later.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any, Final

from probos.protocols import DatabaseConnection

logger = logging.getLogger(__name__)

#: The first start that saw the member. Later starts compare with it; it is no event.
FIRST: Final = "first"
#: A start found a change that nobody had told the ship about before.
UNANNOUNCED: Final = "unannounced"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS crew_model_records (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sovereign_id TEXT NOT NULL,
    agent_id     TEXT NOT NULL,
    kind         TEXT NOT NULL,
    old_models   TEXT NOT NULL,
    new_models   TEXT NOT NULL,
    found_at     REAL NOT NULL,
    told_at      REAL,
    alerted_at   REAL
);
CREATE INDEX IF NOT EXISTS idx_crew_model_records_member ON crew_model_records(sovereign_id, id);
"""


@dataclass(frozen=True)
class CrewModelRecord:
    """One row: the models of a member by text tier, before and after, and what was done about it."""

    id: int
    sovereign_id: str
    agent_id: str
    kind: str
    old_models: dict[str, str]
    new_models: dict[str, str]
    found_at: float
    told_at: float | None
    alerted_at: float | None


class CrewModelRecords:
    """The table ``crew_model_records`` over ACM's connection. A call after ACM has stopped raises."""

    def __init__(self, db: DatabaseConnection, lock: asyncio.Lock) -> None:
        self._db = db
        self._lock = lock

    async def create(self) -> None:
        """Makes the table when it is not there."""
        await self._db.executescript(_SCHEMA)

    async def newest(self, sovereign_id: str) -> CrewModelRecord | None:
        """The member's latest row, or None when no start has seen her."""
        async with self._db.execute(
            "SELECT id, sovereign_id, agent_id, kind, old_models, new_models, found_at, told_at, alerted_at "
            "FROM crew_model_records WHERE sovereign_id = ? ORDER BY id DESC LIMIT 1",
            (sovereign_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return None if row is None else _record(row)

    async def unfinished(self) -> list[CrewModelRecord]:
        """The changes that the member or the Captain has not been told of, oldest first."""
        async with self._db.execute(
            "SELECT id, sovereign_id, agent_id, kind, old_models, new_models, found_at, told_at, alerted_at "
            "FROM crew_model_records WHERE kind != 'first' AND (told_at IS NULL OR alerted_at IS NULL) ORDER BY id"
        ) as cursor:
            rows = await cursor.fetchall()
        return [_record(row) for row in rows]

    async def add(
        self, *, sovereign_id: str, agent_id: str, kind: str, old_models: dict[str, str],
        new_models: dict[str, str], found_at: float,
    ) -> None:
        """Adds one row."""
        await self._write(
            "INSERT INTO crew_model_records (sovereign_id, agent_id, kind, old_models, new_models, found_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (sovereign_id, agent_id, kind, json.dumps(old_models), json.dumps(new_models), found_at),
        )

    async def mark_told(self, record_id: int, at: float) -> None:
        """The member has been given the notice of this change."""
        await self._write("UPDATE crew_model_records SET told_at = ? WHERE id = ?", (at, record_id))

    async def mark_alerted(self, record_id: int, at: float) -> None:
        """The Captain's alert about this change has been posted."""
        await self._write("UPDATE crew_model_records SET alerted_at = ? WHERE id = ?", (at, record_id))

    async def _write(self, sql: str, values: tuple[Any, ...]) -> None:
        """One statement and its commit under ACM's lock; on a failure nothing stays pending on the connection."""
        async with self._lock:
            try:
                await self._db.execute(sql, values)
                await self._db.commit()
            except BaseException:
                await self._db.rollback()
                raise


async def open_model_records(db: DatabaseConnection, lock: asyncio.Lock) -> CrewModelRecords | None:
    """The table, made when it is not there; None when that fails, so that ACM and the start go on without it."""
    records = CrewModelRecords(db, lock)
    try:
        await records.create()
    except Exception:  # the check is off for this run
        logger.warning(
            "AD-1450: the table crew_model_records could not be made or opened; the crew's models are not compared in "
            "this run, ACM and the start go on, and the next start tries again", exc_info=True,
        )
        return None
    return records


def _record(row: Any) -> CrewModelRecord:
    return CrewModelRecord(
        id=row[0], sovereign_id=row[1], agent_id=row[2], kind=row[3], old_models=json.loads(row[4]),
        new_models=json.loads(row[5]), found_at=row[6], told_at=row[7], alerted_at=row[8],
    )
