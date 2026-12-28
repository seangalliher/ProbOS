"""AD-1329 (#1531): read what one run left in the stores, read-only, for ``run_reducer``.

``events.db`` and ``workforce.db`` are opened through SQLite's ``mode=ro`` (BF-906), so no write is possible and no
file is created. A store that is missing or unreadable is a gap. Every read is bounded; a bound that is reached is a gap.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from probos.cognitive.run_reducer import (
    RunEvidence,
    RunGraph,
    StoredTrace,
    ToolRow,
    WorkItem,
    call_ids_by_run,
    reduce_run,
    runs_of_trace,
    trace_call_ids,
)
from probos.cognitive.trace_analysis import load_trace
from probos.storage.sqlite_factory import default_factory

if TYPE_CHECKING:
    from probos.protocols import DatabaseConnection

logger = logging.getLogger(__name__)

MAX_ROWS = 5000
MAX_RUNS = 64
MAX_LEVELS = 8
MAX_TRACES = 200
MAX_ITEMS = 200

_IDENTITY = re.compile(r"[A-Za-z0-9._:-]{1,128}")
_TRACE_REF = re.compile(r"[0-9a-f]{64}")

_ROWS_SQL = (
    "SELECT id, event, data FROM events WHERE category = 'tool' "
    "AND event IN ('tool_started', 'tool_invoked', 'tool_record_budget_exhausted') "
    "AND CASE WHEN json_valid(data) THEN json_extract(data, ?) END IN ({marks}) ORDER BY id LIMIT ?"
)
#: Each run that names one of the given call ids, with all its call ids. The ids are one JSON parameter, so their number
#: has no limit of its own.
_CLAIMS_SQL = (
    "WITH calls AS (SELECT DISTINCT "
    "CASE WHEN json_valid(data) THEN json_extract(data, '$.run_id') END AS run, "
    "CASE WHEN json_valid(data) THEN json_extract(data, '$.tool_call_id') END AS call_id "
    "FROM events WHERE category = 'tool' "
    "AND event IN ('tool_started', 'tool_invoked', 'tool_record_budget_exhausted')) "
    "SELECT run, call_id FROM calls WHERE call_id IS NOT NULL "
    "AND run IN (SELECT run FROM calls WHERE call_id IN (SELECT value FROM json_each(?))) "
    "ORDER BY run, call_id LIMIT ?"
)
_ITEMS_SQL = (
    "SELECT id, parent_id, work_type, metadata FROM work_items "
    "WHERE id IN (SELECT value FROM json_each(?)) OR parent_id IN (SELECT value FROM json_each(?)) "
    "ORDER BY created_at, id LIMIT ?"
)


class InvalidRunIdentity(ValueError):
    """The given id cannot be a run id, a trace ref or a work item id."""


async def open_read_only(path: str) -> DatabaseConnection:
    return await default_factory.connect(path, read_only=True)


@dataclass
class _Found:
    """One collection's findings. ``owners_known`` turns false when a recorded claim on a trace may have been missed."""

    rows: dict[int, ToolRow] = field(default_factory=dict)
    traces: dict[str, list[Any]] = field(default_factory=dict)
    items: dict[str, WorkItem] = field(default_factory=dict)
    gaps: set[tuple[str, str]] = field(default_factory=set)
    owners_known: bool = True


class RunEvidenceReader:
    """Collect the evidence of one run id, trace ref or work item id. Mutates no store."""

    def __init__(
        self, *, data_dir: Path, attachments: Any,
        connect: Callable[[str], Awaitable[DatabaseConnection]] = open_read_only,
    ) -> None:
        self._data_dir = data_dir
        self._attachments = attachments
        self._connect = connect

    async def collect(self, identity: str) -> RunEvidence:
        if type(identity) is not str or _IDENTITY.fullmatch(identity) is None:
            raise InvalidRunIdentity("run_identity_invalid")
        found = _Found()
        if _TRACE_REF.fullmatch(identity):
            runs = await self._runs_of_trace(found, identity)
        else:
            runs = _run_ids(await self._rows(found, "$.run_id", [identity]))
            if not runs:
                runs = await self._runs_of_item(found, identity)
        await self._descend(found, runs)
        await self._items_of_rows(found)
        await self._find_traces(found)
        claims = await self._claims(found, found.traces.values())
        return RunEvidence(
            identity=identity,
            rows=tuple(found.rows[row_id] for row_id in sorted(found.rows)),
            traces=tuple(StoredTrace(ref, found.traces[ref]) for ref in sorted(found.traces)),
            items=tuple(found.items[item_id] for item_id in sorted(found.items)),
            gaps=tuple(sorted(found.gaps)),
            claims=claims,
            owners_known=found.owners_known,
        )

    async def _query(self, found: _Found, store: str, sql: str, params: Sequence[Any]) -> list[Any]:
        path = self._data_dir / store
        if not path.is_file():
            found.gaps.add(("store_unavailable", store))
            return []
        try:
            connection = await self._connect(str(path))
            try:
                cursor = await connection.execute(sql, tuple(params))
                return list(await cursor.fetchall())
            finally:
                await connection.close()
        except Exception as exc:
            logger.warning(
                "AD-1329: %s could not be read (%s); the graph reports it as a gap", store, type(exc).__name__,
            )
            found.gaps.add(("store_unavailable", store))
            return []

    async def _rows(self, found: _Found, path: str, values: Sequence[str]) -> list[ToolRow]:
        """Tool rows whose ``data`` has one of ``values`` at ``path``, at most ``MAX_ROWS`` in one collection."""
        if not values:
            return []
        room = max(0, MAX_ROWS - len(found.rows))
        sql = _ROWS_SQL.format(marks=", ".join("?" for _ in values))
        rows = await self._query(found, "events.db", sql, [path, *values, room + 1])
        if len(rows) > room:
            found.gaps.add(("limit_reached", "events.db"))
            rows = rows[:room]
        decoded: list[ToolRow] = []
        for row_id, event, data in rows:
            value = _json_object(data)
            if value is None:
                found.gaps.add(("record_unreadable", f"events.db/events/{row_id}"))
            else:
                decoded.append(ToolRow(row_id, event, value))
        return decoded

    async def _descend(self, found: _Found, runs: Iterable[str]) -> None:
        """Read these runs, then the runs delegated by them, level by level."""
        seen: set[str] = set()
        level = list(runs)
        for _ in range(MAX_LEVELS):
            level = [run for run in level if run not in seen]
            if not level:
                return
            room = MAX_RUNS - len(seen)
            if len(level) > room:
                found.gaps.add(("limit_reached", "runs"))
                level = level[:room]
            seen.update(level)
            for row in await self._rows(found, "$.run_id", level):
                found.rows[row.row_id] = row
            level = _run_ids(await self._rows(found, "$.parent_run_id", level))
        if any(run not in seen for run in level):
            found.gaps.add(("limit_reached", "delegation levels"))

    async def _load(
        self, found: _Found, ref: str, calls: Mapping[str, frozenset[str]] | None = None,
    ) -> list[Any]:
        """Read one trace and keep it; with ``calls``, keep it only when it claims one of those runs.

        The one place a trace is read. What an unreadable one claims is unknown, so after it no owner is proven.
        """
        entries = await load_trace(self._attachments, ref)
        if entries is None:
            found.gaps.add(("trace_unreadable", f"crew_trace/{ref}"))
            found.owners_known = False
            return []
        if calls is None or runs_of_trace(entries, calls):
            found.traces[ref] = entries
        return entries

    async def _runs_of_trace(self, found: _Found, ref: str) -> list[str]:
        """The one run that claims this trace, to start from. The reducer says why when there is none."""
        entries = await self._load(found, ref)
        runs = runs_of_trace(entries, await self._claims(found, [entries]))
        return runs if len(runs) == 1 and found.owners_known else []

    async def _claims(self, found: _Found, traces: Iterable[Sequence[Any]]) -> dict[str, frozenset[str]]:
        """Every recorded run that names a call of these traces, with all its call ids.

        All rows are asked, so a run outside this collection is heard too. A cut or failed answer proves no owner.
        """
        ids = sorted({call_id for entries in traces for call_id in trace_call_ids(entries)})
        if not ids:
            return {}
        pairs = await self._query(found, "events.db", _CLAIMS_SQL, [json.dumps(ids), MAX_ROWS + 1])
        if len(pairs) > MAX_ROWS:
            found.gaps.add(("limit_reached", "trace owners"))
            found.owners_known = False
        if ("store_unavailable", "events.db") in found.gaps:
            found.owners_known = False
        claims: dict[str, set[str]] = {}
        for run, call_id in pairs[:MAX_ROWS]:
            if type(run) is str and run and type(call_id) is str and call_id:
                claims.setdefault(run, set()).add(call_id)
        return {run: frozenset(known) for run, known in claims.items()}

    async def _read_items(self, found: _Found, ids: Iterable[str], parents: Sequence[str] = ()) -> None:
        """Keep the work items with these ids, or directly below these parents, within ``MAX_ITEMS`` in all."""
        wanted = [item_id for item_id in ids if item_id not in found.items]
        if not wanted:
            return
        free = MAX_ITEMS - len(found.items)
        rows = await self._query(
            found, "workforce.db", _ITEMS_SQL, [json.dumps(wanted), json.dumps(list(parents)), free + 1],
        )
        if len(rows) > free:
            found.gaps.add(("limit_reached", "workforce.db"))
        for row_id, parent_id, work_type, metadata in rows[:free]:
            execution = (_json_object(metadata) or {}).get("crew_execution")
            execution = execution if isinstance(execution, dict) else None
            found.items[row_id] = WorkItem(row_id, parent_id, work_type, execution)

    async def _runs_of_item(self, found: _Found, item_id: str) -> list[str]:
        """The runs of a work item and its children. A crew child's record names its last trace."""
        await self._read_items(found, [item_id], [item_id])
        for ref in _named_traces(found.items.values()):
            await self._load(found, ref)
        return _run_ids(await self._rows(found, "$.work_item_id", list(found.items)))

    async def _items_of_rows(self, found: _Found) -> None:
        """The work items the collected rows name, and the recorded parent of each. No sibling is read."""
        values = [row.data.get("work_item_id") for row in found.rows.values()]
        named = list(dict.fromkeys(value for value in values if type(value) is str and value))
        await self._read_items(found, named)
        parents = [found.items[item_id].parent_id for item_id in named if item_id in found.items]
        await self._read_items(found, dict.fromkeys(parent for parent in parents if parent))
        if found.gaps.isdisjoint({("store_unavailable", "workforce.db"), ("limit_reached", "workforce.db")}):
            found.gaps.update(("work_item_unrecorded", item_id) for item_id in named if item_id not in found.items)

    async def _find_traces(self, found: _Found) -> None:
        """Look for every trace that claims a collected run, and say so when that may not be all of them.

        A candidate is a blob written after the runs' last rows that the index calls a trace or does not hold at all, or
        a trace that a collected work item names. What is already at hand changes neither the set nor its count, so every
        lookup of the same work gets the same answer. The unindexed blobs are asked for first: one that is indexed
        between the two questions is then in the second answer.
        """
        calls = {run: ids for run, ids in call_ids_by_run(found.rows.values()).items() if ids}
        if not calls:
            return
        if self._attachments is None:
            found.gaps.add(("store_unavailable", "attachments"))
            found.owners_known = False
            return
        last: dict[str, float] = {}
        for row in found.rows.values():
            run, at = row.data.get("run_id"), row.data.get("timestamp")
            if run in calls and type(at) in (int, float):
                last[run] = max(last.get(run, 0.0), at)
        since = min(last.get(run, 0.0) for run in calls) - 1.0
        try:
            written = await self._attachments.list_unindexed("application/json")
            written += await self._attachments.list_by_origin("crew_trace")
        except Exception as exc:
            logger.warning(
                "AD-1329: the stored traces could not be listed (%s); the graph reports it as a gap", type(exc).__name__,
            )
            found.gaps.add(("store_unavailable", "attachments"))
            found.owners_known = False
            return
        refs = dict.fromkeys(ref for ref, written_at in written if written_at >= since)
        refs.update(dict.fromkeys(_named_traces(found.items.values())))
        if len(refs) > MAX_TRACES:
            found.gaps.add(("limit_reached", "attachments"))
            found.owners_known = False
        for ref in list(refs)[:MAX_TRACES]:
            if ref not in found.traces:
                await self._load(found, ref, calls)
        for ref, entries in found.traces.items():
            if ref not in refs and runs_of_trace(entries, calls):
                found.gaps.add(("trace_unlisted", f"crew_trace/{ref}"))
                found.owners_known = False


async def reduce_stored_run(identity: str, *, data_dir: Path, attachments: Any) -> RunGraph:
    """Read one run's evidence and reduce it. The one entry point of the route and the CLI."""
    evidence = await RunEvidenceReader(data_dir=data_dir, attachments=attachments).collect(identity)
    return await asyncio.to_thread(reduce_run, evidence)


def _run_ids(rows: Iterable[ToolRow]) -> list[str]:
    """The rows' run ids, each once, in row order."""
    runs = (row.data.get("run_id") for row in rows)
    return list(dict.fromkeys(run for run in runs if type(run) is str and run))


def _named_traces(items: Iterable[WorkItem]) -> list[str]:
    """The trace refs that the items' execution records name."""
    refs = ((item.execution or {}).get("tool_trace_ref") for item in items)
    return [ref for ref in refs if type(ref) is str and _TRACE_REF.fullmatch(ref)]


def _json_object(text: Any) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except (TypeError, ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None
