"""AD-1450 (#1946): which models each crew member was found with at the ship's starts.

One row for the first start that saw a member, and one for each change after it. A row holds ids, model names and
times, and no text of a prompt or a memory. The table is part of ``acm.db``, the crew's service record:
``AgentCapitalService`` makes this object at its start and gives it its connection and its write lock (BF-906 A3).
Rows are added and never taken out; of a stored row only the two delivery times are set later.

AD-1451: a second table, ``crew_model_checks``, holds the result of the test after a change: at most one row for each
change, keyed by its id, with states, scores and reasons. Only the time of its alert is set later.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict, dataclass
from typing import Any, Final

from probos.protocols import DatabaseConnection

logger = logging.getLogger(__name__)

#: The first start that saw the member. Later starts compare with it; it is no event.
FIRST: Final = "first"
#: A start found a change that nobody had told the ship about before.
UNANNOUNCED: Final = "unannounced"

#: AD-1451: what one test found. One that did not run, or that measured nothing, is never a pass.
PASSED: Final = "passed"
NOT_PASSED: Final = "not passed"
NOT_MEASURED: Final = "not measured"
#: AD-1451: her state when no test failed and one was not measured, and while her latest change has no result.
INCOMPLETE: Final = "incomplete"
WAITING: Final = "waiting"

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
CREATE TABLE IF NOT EXISTS crew_model_checks (
    record_id   INTEGER PRIMARY KEY,
    state       TEXT NOT NULL,
    parts       TEXT NOT NULL,
    started_at  REAL NOT NULL,
    finished_at REAL NOT NULL,
    alerted_at  REAL
);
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


@dataclass(frozen=True)
class CheckPart:
    """AD-1451: one test of a check. ``score`` is None when it measured nothing; ``before`` is her earlier score."""

    part: str
    test: str
    verdict: str
    score: float | None = None
    mark: float | None = None
    before: float | None = None
    reason: str = ""


@dataclass(frozen=True)
class CrewModelCheck:
    """AD-1451: the result of the test after one change."""

    record: CrewModelRecord
    state: str
    parts: tuple[CheckPart, ...]
    started_at: float
    finished_at: float
    alerted_at: float | None


class CrewModelRecords:
    """The tables ``crew_model_records`` and ``crew_model_checks`` over ACM's connection.

    A call after ACM has stopped raises.
    """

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

    async def waiting(self) -> list[CrewModelRecord]:
        """AD-1451: each member's latest row when it is a change without a result, oldest first.

        An older change without one is passed over: the models that it names are no longer hers to test.
        """
        async with self._db.execute(
            "SELECT id, sovereign_id, agent_id, kind, old_models, new_models, found_at, told_at, alerted_at "
            "FROM crew_model_records WHERE id IN (SELECT MAX(id) FROM crew_model_records GROUP BY sovereign_id) "
            "AND kind != 'first' AND id NOT IN (SELECT record_id FROM crew_model_checks) ORDER BY id"
        ) as cursor:
            rows = await cursor.fetchall()
        return [_record(row) for row in rows]

    async def newest_check(self, sovereign_id: str) -> CrewModelCheck | None:
        """AD-1451: the member's latest result, or None."""
        async with self._db.execute(
            "SELECT r.id, r.sovereign_id, r.agent_id, r.kind, r.old_models, r.new_models, r.found_at, r.told_at, "
            "r.alerted_at, c.state, c.parts, c.started_at, c.finished_at, c.alerted_at "
            "FROM crew_model_checks AS c JOIN crew_model_records AS r ON r.id = c.record_id "
            "WHERE r.sovereign_id = ? ORDER BY r.id DESC LIMIT 1",
            (sovereign_id,),
        ) as cursor:
            row = await cursor.fetchone()
        return None if row is None else _check(row)

    async def unreported_checks(self) -> list[CrewModelCheck]:
        """AD-1451: the results that the Captain has not been told of, oldest first."""
        async with self._db.execute(
            "SELECT r.id, r.sovereign_id, r.agent_id, r.kind, r.old_models, r.new_models, r.found_at, r.told_at, "
            "r.alerted_at, c.state, c.parts, c.started_at, c.finished_at, c.alerted_at "
            "FROM crew_model_checks AS c JOIN crew_model_records AS r ON r.id = c.record_id "
            "WHERE c.alerted_at IS NULL ORDER BY r.id"
        ) as cursor:
            rows = await cursor.fetchall()
        return [_check(row) for row in rows]

    async def change_state(self, sovereign_id: str) -> str:
        """AD-1451: her state after her latest change, ``waiting`` before its result; "" when she had no change."""
        newest = await self.newest(sovereign_id)
        if newest is None or newest.kind == FIRST:
            return ""
        check = await self.newest_check(sovereign_id)
        return check.state if check is not None and check.record.id == newest.id else WAITING

    async def add_check(self, check: CrewModelCheck) -> None:
        """AD-1451: adds the result of a change. A second one for the same change raises."""
        await self._write(
            "INSERT INTO crew_model_checks (record_id, state, parts, started_at, finished_at) VALUES (?, ?, ?, ?, ?)",
            (
                check.record.id, check.state, json.dumps([asdict(part) for part in check.parts]), check.started_at,
                check.finished_at,
            ),
        )

    async def mark_check_alerted(self, record_id: int, at: float) -> None:
        """AD-1451: the Captain's alert about the result of this change has been posted."""
        await self._write("UPDATE crew_model_checks SET alerted_at = ? WHERE record_id = ?", (at, record_id))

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


def _check(row: Any) -> CrewModelCheck:
    """A row whose first nine columns are those of the change."""
    return CrewModelCheck(
        record=_record(row), state=row[9], parts=tuple(CheckPart(**part) for part in json.loads(row[10])),
        started_at=row[11], finished_at=row[12], alerted_at=row[13],
    )


def _record(row: Any) -> CrewModelRecord:
    return CrewModelRecord(
        id=row[0], sovereign_id=row[1], agent_id=row[2], kind=row[3], old_models=json.loads(row[4]),
        new_models=json.loads(row[5]), found_at=row[6], told_at=row[7], alerted_at=row[8],
    )
