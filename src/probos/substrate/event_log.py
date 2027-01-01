"""Append-only event log — SQLite-backed lifecycle and system event log."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from probos.protocols import (
    ConnectionFactory,
    CooperationSignatureAggregate,
    CooperationSignatureGroup,
    DatabaseConnection,
    EventLogJsonValue,
    EventLogQueryAudit,
    EventLogQueryBatch,
    EventLogQueryRow,
    EventLogQuerySpec,
)
from probos.security.pii_redaction import PIIRedactor
from probos.substrate.vessel_clock import VesselClock, retention_cutoff

logger = logging.getLogger(__name__)

_MAX_QUERY_ROWS = 200
_MAX_WINDOW_SECONDS = 7 * 24 * 60 * 60
_MAX_JSON_DEPTH = 4
_MAX_JSON_CONTAINER_ITEMS = 32
_MAX_JSON_STRING_CHARS = 512
_MAX_RAW_DATA_BYTES = 16_384
_MAX_SERIALIZED_ROW_BYTES = 4_096
_MAX_AGGREGATE_GROUPS = 10
_TRUNCATION_MARKER = "[TRUNCATED]"
_TRUNCATED_DATA: dict[str, EventLogJsonValue] = {"_truncated": True}
_SECRET_KEY_PARTS = (
    "api_key",
    "authorization",
    "client_secret",
    "credential",
    "password",
    "refresh_token",
    "secret",
    "token",
)
_INT64_MIN = -(2**63)
_INT64_MAX = 2**63 - 1
_AUDIT_OUTCOMES = frozenset({"success", "denied", "invalid", "failed"})
_AUDIT_AGGREGATES = frozenset({"none", "cooperation_signature"})
_AUDIT_DETAILS = {
    "success": "Governed EventLog query succeeded.",
    "denied": "Governed EventLog query was denied.",
    "invalid": "Governed EventLog query was invalid.",
    "failed": "Governed EventLog query failed.",
}
# BF-873: bounded retry when another connection holds the write lock.
_MAX_CHAIN_WRITE_ATTEMPTS = 3
_CHAIN_RETRY_BASE_DELAY = 0.05
# One WAIT budget per log() call. It bounds every kind of waiting the append
# does — queueing for _write_lock, SQLite's own busy wait, and the retry sleeps
# — by refusing to start an attempt once it is spent and by capping each
# attempt's busy_timeout at whatever is left. It does NOT bound an attempt that
# is already making progress, so a call can overrun by one uncontended write.
# Say "wait budget", not "hard deadline": measured against the earlier code, a
# 5.0s budget raised at 5.907s, three callers took 5.938/7.844/9.766s, and a
# 0.2s caller that spent its whole budget queued still committed at 0.641s.
_CHAIN_WRITE_BUDGET_S = 5.0
# Per-attempt cap, sized so _MAX_CHAIN_WRITE_ATTEMPTS of them fit inside the
# budget. At sqlite3's 5s default the three attempts stacked three full
# timeouts (measured: 16.8s for one caller).
_CHAIN_BUSY_TIMEOUT_MS = int(_CHAIN_WRITE_BUDGET_S * 1000 // _MAX_CHAIN_WRITE_ATTEMPTS)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL,
    category        TEXT    NOT NULL,
    event           TEXT    NOT NULL,
    agent_id        TEXT,
    agent_type      TEXT,
    pool            TEXT,
    detail          TEXT,
    correlation_id  TEXT,
    parent_event_id INTEGER,
    data            TEXT,
    prev_hash       TEXT NOT NULL DEFAULT '',
    row_hash        TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_events_category ON events (category);
CREATE INDEX IF NOT EXISTS idx_events_agent ON events (agent_id);
-- BF-942: where the last prune cut the chain: the id and row_hash of the last row it deleted.
-- One row, written in the transaction that deletes the rows it names; empty until a prune deletes.
CREATE TABLE IF NOT EXISTS events_truncation_anchor (
    singleton   INTEGER PRIMARY KEY CHECK (singleton = 1),
    event_id    INTEGER NOT NULL,
    row_hash    TEXT    NOT NULL
);
"""


def _compute_row_hash(*, prev_hash: str, payload: dict[str, Any]) -> str:
    """SHA-256 over (prev_hash || canonical_json(payload)) — AD-490.

    Mirrors AD-456 AuditLog._hash() but operates on a serialized row dict.
    Canonical form = ``json.dumps(payload, sort_keys=True, default=str)``
    so the same row produces the same hash on rehash during verification.
    """
    serialized = json.dumps(payload, sort_keys=True, default=str)
    h = hashlib.sha256()
    h.update(prev_hash.encode("utf-8"))
    h.update(serialized.encode("utf-8"))
    return h.hexdigest()


def _is_database_locked(exc: BaseException) -> bool:
    """True when another connection holds the write lock (BF-873).

    Matched on message rather than sqlite3.OperationalError so a non-SQLite
    ConnectionFactory reporting the same condition still gets the retry.
    """
    text = str(exc).lower()
    return "database is locked" in text or "database table is locked" in text


def _is_no_active_transaction(exc: BaseException) -> bool:
    """True for the one ROLLBACK failure that means the work is already undone.

    sqlite3 raises ``cannot rollback - no transaction is active`` when BEGIN
    IMMEDIATE itself lost the race, which leaves nothing open. Every other
    ROLLBACK failure leaves the transaction state unknown (BF-873/M2).
    """
    text = str(exc).lower()
    return "no transaction is active" in text or "cannot rollback" in text


def _bounded_redacted_text(value: object, cap: int) -> tuple[str, bool]:
    if type(value) is not str:
        raise ValueError("event_log_query_invalid:stored_text")
    redacted = PIIRedactor.redact_all(value.encode("utf-8", "replace").decode("utf-8"))  # a lone surrogate: "?"
    if len(redacted) <= cap:
        return redacted, False
    prefix_length = max(0, cap - len(_TRUNCATION_MARKER))
    return redacted[:prefix_length] + _TRUNCATION_MARKER[:cap], True


def _bounded_optional_text(value: object, cap: int) -> tuple[str | None, bool]:
    if value is None:
        return None, False
    return _bounded_redacted_text(value, cap)


def _bounded_utf8_text(value: str, byte_cap: int) -> tuple[str, bool]:
    if len(value.encode("utf-8")) <= byte_cap:
        return value, False
    marker = _TRUNCATION_MARKER
    marker_bytes = len(marker.encode("utf-8"))
    prefix_budget = max(0, byte_cap - marker_bytes)
    prefix: list[str] = []
    used = 0
    for character in value:
        encoded_length = len(character.encode("utf-8"))
        if used + encoded_length > prefix_budget:
            break
        prefix.append(character)
        used += encoded_length
    return "".join(prefix) + marker, True


def _bounded_optional_utf8_text(
    value: str | None,
    byte_cap: int,
) -> tuple[str | None, bool]:
    if value is None:
        return None, False
    return _bounded_utf8_text(value, byte_cap)


def _truncated_data() -> dict[str, EventLogJsonValue]:
    return dict(_TRUNCATED_DATA)


def _detach_json_value(
    value: object,
    *,
    depth: int = 0,
) -> tuple[EventLogJsonValue, bool]:
    if value is None:
        return None, False
    if type(value) is bool:
        return value, False
    if type(value) is int:
        if _INT64_MIN <= value <= _INT64_MAX:
            return value, False
        return _truncated_data(), True
    if type(value) is float:
        if math.isfinite(value):
            return value, False
        return _truncated_data(), True
    if type(value) is str:
        return _bounded_redacted_text(value, _MAX_JSON_STRING_CHARS)
    if type(value) is dict:
        if depth >= _MAX_JSON_DEPTH:
            return _truncated_data(), True
        source: dict[object, object] = value
        overflow = len(source) > _MAX_JSON_CONTAINER_ITEMS
        inspect_limit = (
            _MAX_JSON_CONTAINER_ITEMS - 1
            if overflow
            else _MAX_JSON_CONTAINER_ITEMS
        )
        detached: dict[str, EventLogJsonValue] = {}
        truncated = overflow
        for index, (raw_key, raw_value) in enumerate(source.items()):
            if index >= inspect_limit:
                break
            if type(raw_key) is not str:
                truncated = True
                continue
            key, key_truncated = _bounded_redacted_text(
                raw_key, _MAX_JSON_STRING_CHARS
            )
            if key in detached:
                truncated = True
                continue
            if any(part in raw_key.casefold() for part in _SECRET_KEY_PARTS):
                detached[key] = "[REDACTED]"
                truncated = truncated or key_truncated
                continue
            child, child_truncated = _detach_json_value(
                raw_value,
                depth=depth + 1,
            )
            detached[key] = child
            truncated = truncated or key_truncated or child_truncated
        if overflow:
            detached["_truncated"] = True
        return detached, truncated
    if type(value) is list:
        if depth >= _MAX_JSON_DEPTH:
            return _truncated_data(), True
        source_list: list[object] = value
        overflow = len(source_list) > _MAX_JSON_CONTAINER_ITEMS
        inspect_limit = (
            _MAX_JSON_CONTAINER_ITEMS - 1
            if overflow
            else _MAX_JSON_CONTAINER_ITEMS
        )
        detached_items: list[EventLogJsonValue] = []
        truncated = overflow
        for index, raw_item in enumerate(source_list):
            if index >= inspect_limit:
                break
            child, child_truncated = _detach_json_value(
                raw_item,
                depth=depth + 1,
            )
            detached_items.append(child)
            truncated = truncated or child_truncated
        if overflow:
            detached_items.append(_truncated_data())
        return tuple(detached_items), truncated
    return _truncated_data(), True


def bounded_json_payload(value: object) -> tuple[EventLogJsonValue, bool]:
    """AD-1195: bound and redact ``value`` as ``query_governed`` does a row's data; True if cut."""
    return _detach_json_value(value)


def _decode_event_data(raw_data: object) -> tuple[object, EventLogJsonValue, bool]:
    if raw_data is None:
        return None, None, False
    if type(raw_data) is not str:
        marker = _truncated_data()
        return marker, marker, True
    try:
        decoded = json.loads(raw_data)
    except (TypeError, ValueError):
        marker = _truncated_data()
        return marker, marker, True
    detached, truncated = _detach_json_value(decoded)
    if decoded == _TRUNCATED_DATA:
        truncated = True
    return decoded, detached, truncated


def _parse_stored_timestamp(value: object) -> datetime:
    if type(value) is not str or len(value) > 64:
        raise ValueError("event_log_query_invalid:stored_timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("event_log_query_invalid:stored_timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("event_log_query_invalid:stored_timestamp")
    return parsed.astimezone(timezone.utc)


def _row_as_json(row: EventLogQueryRow) -> dict[str, object]:
    return {
        "id": row.id,
        "timestamp": row.timestamp.isoformat().replace("+00:00", "Z"),
        "category": row.category,
        "event": row.event,
        "agent_id": row.agent_id,
        "agent_type": row.agent_type,
        "pool": row.pool,
        "detail": row.detail,
        "correlation_id": row.correlation_id,
        "parent_event_id": row.parent_event_id,
        "data": row.data,
    }


def _canonical_json_size(value: object) -> int:
    return len(
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    )


def _fit_row_to_byte_cap(
    row: EventLogQueryRow,
) -> tuple[EventLogQueryRow, bool]:
    if _canonical_json_size(_row_as_json(row)) <= _MAX_SERIALIZED_ROW_BYTES:
        return row, False
    row = EventLogQueryRow(
        id=row.id,
        timestamp=row.timestamp,
        category=row.category,
        event=row.event,
        agent_id=row.agent_id,
        agent_type=row.agent_type,
        pool=row.pool,
        detail=row.detail,
        correlation_id=row.correlation_id,
        parent_event_id=row.parent_event_id,
        data=_truncated_data(),
    )
    if _canonical_json_size(_row_as_json(row)) <= _MAX_SERIALIZED_ROW_BYTES:
        return row, True

    category, category_truncated = _bounded_utf8_text(row.category, 128)
    event, event_truncated = _bounded_utf8_text(row.event, 128)
    agent_id, agent_id_truncated = _bounded_optional_utf8_text(row.agent_id, 256)
    agent_type, agent_type_truncated = _bounded_optional_utf8_text(
        row.agent_type, 128
    )
    pool, pool_truncated = _bounded_optional_utf8_text(row.pool, 128)
    detail, detail_truncated = _bounded_optional_utf8_text(row.detail, 512)
    correlation_id, correlation_truncated = _bounded_optional_utf8_text(
        row.correlation_id, 256
    )
    fitted = EventLogQueryRow(
        id=row.id,
        timestamp=row.timestamp,
        category=category,
        event=event,
        agent_id=agent_id,
        agent_type=agent_type,
        pool=pool,
        detail=detail,
        correlation_id=correlation_id,
        parent_event_id=row.parent_event_id,
        data=row.data,
    )
    if _canonical_json_size(_row_as_json(fitted)) > _MAX_SERIALIZED_ROW_BYTES:
        raise ValueError("event_log_query_invalid:stored_row_size")
    return fitted, any(
        (
            category_truncated,
            event_truncated,
            agent_id_truncated,
            agent_type_truncated,
            pool_truncated,
            detail_truncated,
            correlation_truncated,
        )
    )


#: AD-1447: the columns of a governed read, each cut in SQL before it is loaded. A condition follows.
_GOVERNED_SELECT = (
    "SELECT id, "
    "substr(timestamp, 1, 65) AS timestamp, "
    "substr(category, 1, 129) AS category, "
    "substr(event, 1, 129) AS event, "
    "substr(agent_id, 1, 257) AS agent_id, "
    "substr(agent_type, 1, 129) AS agent_type, "
    "substr(pool, 1, 129) AS pool, "
    "substr(detail, 1, 513) AS detail, "
    "substr(correlation_id, 1, 257) AS correlation_id, "
    "parent_event_id, "
    "CASE "
    "WHEN data IS NULL THEN NULL "
    f"WHEN length(CAST(data AS BLOB)) <= {_MAX_RAW_DATA_BYTES} THEN data "
    "ELSE '{\"_truncated\":true}' END AS data "
    "FROM events WHERE "
)


def _governed_row(raw_row: tuple[object, ...]) -> tuple[EventLogQueryRow, object, bool]:
    """AD-1447: one row of ``_GOVERNED_SELECT``, bounded and redacted; its decoded data; and whether it was cut."""
    if len(raw_row) != 11:
        raise ValueError("event_log_query_invalid:stored_row")
    row_id = raw_row[0]
    parent_event_id = raw_row[9]
    if type(row_id) is not int:
        raise ValueError("event_log_query_invalid:stored_id")
    if parent_event_id is not None and type(parent_event_id) is not int:
        raise ValueError("event_log_query_invalid:stored_parent_id")
    category, category_truncated = _bounded_redacted_text(raw_row[2], 128)
    event, event_truncated = _bounded_redacted_text(raw_row[3], 128)
    agent_id, agent_id_truncated = _bounded_optional_text(raw_row[4], 256)
    agent_type, agent_type_truncated = _bounded_optional_text(raw_row[5], 128)
    pool, pool_truncated = _bounded_optional_text(raw_row[6], 128)
    detail, detail_truncated = _bounded_optional_text(raw_row[7], 512)
    correlation_id, correlation_truncated = _bounded_optional_text(raw_row[8], 256)
    decoded, data, data_truncated = _decode_event_data(raw_row[10])
    row = EventLogQueryRow(
        id=row_id,
        timestamp=_parse_stored_timestamp(raw_row[1]),
        category=category,
        event=event,
        agent_id=agent_id,
        agent_type=agent_type,
        pool=pool,
        detail=detail,
        correlation_id=correlation_id,
        parent_event_id=parent_event_id,
        data=data,
    )
    row, row_truncated = _fit_row_to_byte_cap(row)
    return row, decoded, any(
        (
            category_truncated,
            event_truncated,
            agent_id_truncated,
            agent_type_truncated,
            pool_truncated,
            detail_truncated,
            correlation_truncated,
            data_truncated,
            row_truncated,
        )
    )


def _validate_governed_spec(
    spec: EventLogQuerySpec,
) -> tuple[datetime, datetime, int]:
    if type(spec) is not EventLogQuerySpec:
        raise ValueError("event_log_query_invalid:spec")
    if type(spec.start_time) is not datetime or type(spec.end_time) is not datetime:
        raise ValueError("event_log_query_invalid:time_type")
    if (
        spec.start_time.tzinfo is None
        or spec.start_time.utcoffset() is None
        or spec.end_time.tzinfo is None
        or spec.end_time.utcoffset() is None
    ):
        raise ValueError("event_log_query_invalid:time_offset")
    start_time = spec.start_time.astimezone(timezone.utc)
    end_time = spec.end_time.astimezone(timezone.utc)
    if start_time >= end_time:
        raise ValueError("event_log_query_invalid:time_order")
    if (end_time - start_time).total_seconds() > _MAX_WINDOW_SECONDS:
        raise ValueError("event_log_query_invalid:window")
    for name, value, cap in (
        ("category", spec.category, 128),
        ("event", spec.event, 128),
        ("correlation_id", spec.correlation_id, 256),
        ("agent_id", spec.agent_id, 256),
    ):
        if value is not None and (
            type(value) is not str or not value or len(value) > cap
        ):
            raise ValueError(f"event_log_query_invalid:{name}")
    if not any(
        value is not None
        for value in (
            spec.category,
            spec.event,
            spec.correlation_id,
            spec.agent_id,
        )
    ):
        raise ValueError("event_log_query_invalid:filter_required")
    if type(spec.limit) is not int or not 1 <= spec.limit <= _MAX_QUERY_ROWS:
        raise ValueError("event_log_query_invalid:limit")
    if type(spec.order) is not str or spec.order not in (
        "newest_first",
        "oldest_first",
    ):
        raise ValueError("event_log_query_invalid:order")
    if type(spec.aggregate) is not str or spec.aggregate not in (
        "none",
        "cooperation_signature",
    ):
        raise ValueError("event_log_query_invalid:aggregate")
    if spec.aggregate == "cooperation_signature" and (
        spec.category != "emergent" or spec.event != "cooperation_cluster"
    ):
        raise ValueError("event_log_query_invalid:aggregate_filters")
    return start_time, end_time, min(spec.limit, _MAX_QUERY_ROWS)


def _extract_cooperation_signature(
    decoded: object,
) -> tuple[tuple[str, ...], float] | None:
    if type(decoded) is not dict:
        return None
    evidence = decoded.get("evidence")
    if type(evidence) is not dict:
        return None
    intents = evidence.get("intents")
    avg_weight = evidence.get("avg_weight")
    if type(intents) is not list or not intents or len(intents) > _MAX_JSON_CONTAINER_ITEMS:
        return None
    normalized_intents: set[str] = set()
    for intent in intents:
        if type(intent) is not str:
            return None
        normalized = intent.strip()
        if not normalized or len(normalized) > _MAX_JSON_STRING_CHARS:
            return None
        redacted, _ = _bounded_redacted_text(normalized, _MAX_JSON_STRING_CHARS)
        normalized_intents.add(redacted)
    if not normalized_intents:
        return None
    if type(avg_weight) is int:
        if not _INT64_MIN <= avg_weight <= _INT64_MAX:
            return None
        numeric_weight = float(avg_weight)
    elif type(avg_weight) is float and math.isfinite(avg_weight):
        numeric_weight = avg_weight
    else:
        return None
    return tuple(sorted(normalized_intents)), round(numeric_weight, 3)


class ChainVerdict(tuple[bool, int | None]):
    """What ``EventLog.verify_chain()`` found: ``(ok, broken_at)`` and its state (BF-942).

    Still a two-item tuple: ``ok, broken_at = await log.verify_chain()`` and ``== (True, None)`` read as they
    always did, and equality is the tuple's whatever the state. ``state`` is ``"intact"`` (no anchor; every row
    verifies from genesis), ``"truncated"`` (a prune's anchor exists and every retained row verifies from it;
    ``anchor_id`` is the last row that prune deleted; ``ok`` is True), ``"broken"`` (a row fails; ``broken_at``
    is its id; ``anchor_id`` is the anchor the walk started from, if any) or ``"unanchored"`` (no anchor, and the
    first retained row does not link to genesis: history was cut and nothing records where, as in a store pruned
    before BF-942; ``ok`` is False and ``broken_at`` is that first row; the rows after it are consistent).
    """

    _state: str
    _anchor_id: int | None

    def __new__(cls, ok: bool, broken_at: int | None, *, state: str, anchor_id: int | None = None) -> "ChainVerdict":
        verdict = super().__new__(cls, (ok, broken_at))
        verdict._state = state
        verdict._anchor_id = anchor_id
        return verdict

    @property
    def state(self) -> str:
        return self._state

    @property
    def anchor_id(self) -> int | None:
        return self._anchor_id

    def __repr__(self) -> str:
        return f"ChainVerdict{tuple(self)!r} state={self._state!r} anchor_id={self._anchor_id!r}"


class EventLog:
    """Append-only event log persisted to SQLite.

    Records agent lifecycle events (spawn, active, degraded, recycled),
    mesh events (intent broadcast, intent resolved, gossip exchange),
    and system events (startup, shutdown, pool health check).
    """

    GENESIS_HASH: str = "0" * 64

    def __init__(self, db_path: str | Path, connection_factory: ConnectionFactory | None = None) -> None:
        self.db_path = str(db_path)
        self._db: DatabaseConnection | None = None
        # BF-873: serializes every writer on this connection. Also required
        # because BEGIN IMMEDIATE cannot nest inside prune()'s implicit
        # transaction ("cannot start a transaction within a transaction").
        self._write_lock = asyncio.Lock()
        # Live PRAGMA busy_timeout, so log() can tighten it to the remaining
        # write budget and put it back without an extra round-trip per call.
        self._busy_timeout_ms: int | None = None
        self._connection_factory = connection_factory
        if self._connection_factory is None:
            from probos.storage.sqlite_factory import default_factory
            self._connection_factory = default_factory

    async def start(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await self._connection_factory.connect(self.db_path)
        await self._db.execute("PRAGMA foreign_keys = ON")
        # BF-873: the standing per-attempt cap. log() tightens it to whatever is
        # left of the caller's wait budget when that is smaller, and restores it.
        await self._db.execute(f"PRAGMA busy_timeout = {_CHAIN_BUSY_TIMEOUT_MS}")
        self._busy_timeout_ms = _CHAIN_BUSY_TIMEOUT_MS
        await self._db.executescript(_SCHEMA)
        await self._db.commit()
        # AD-664: Migrate existing databases — add new columns if missing
        await self._migrate_ad664()
        # AD-490: Add hash chain columns if missing
        await self._migrate_ad490()
        logger.info("EventLog opened: %s", self.db_path)

    async def _migrate_ad664(self) -> None:
        """Add correlation_id, parent_event_id, data columns if missing (AD-664)."""
        if not self._db:
            return
        try:
            async with self._db.execute("PRAGMA table_info(events)") as cursor:
                columns = {row[1] async for row in cursor}
            migrations = []
            if "correlation_id" not in columns:
                migrations.append("ALTER TABLE events ADD COLUMN correlation_id TEXT")
            if "parent_event_id" not in columns:
                migrations.append("ALTER TABLE events ADD COLUMN parent_event_id INTEGER")
            if "data" not in columns:
                migrations.append("ALTER TABLE events ADD COLUMN data TEXT")
            for sql in migrations:
                await self._db.execute(sql)
            # Always ensure indexes exist — IF NOT EXISTS makes this idempotent
            await self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_correlation ON events (correlation_id)"
            )
            await self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_parent ON events (parent_event_id)"
            )
            if migrations:
                await self._db.commit()
                logger.info("AD-664: Migrated EventLog schema (%d columns added)", len(migrations))
        except Exception:
            logger.debug("AD-664: EventLog migration check failed", exc_info=True)

    async def _migrate_ad490(self) -> None:
        """Add prev_hash, row_hash columns if missing (AD-490)."""
        if not self._db:
            return
        try:
            async with self._db.execute("PRAGMA table_info(events)") as cursor:
                columns = {row[1] async for row in cursor}
            migrations = []
            if "prev_hash" not in columns:
                migrations.append(
                    "ALTER TABLE events ADD COLUMN prev_hash TEXT NOT NULL DEFAULT ''"
                )
            if "row_hash" not in columns:
                migrations.append(
                    "ALTER TABLE events ADD COLUMN row_hash TEXT NOT NULL DEFAULT ''"
                )
            for sql in migrations:
                await self._db.execute(sql)
            if migrations:
                await self._db.commit()
                logger.info(
                    "AD-490: Migrated EventLog hash chain (%d columns added)",
                    len(migrations),
                )
        except Exception:
            logger.debug("AD-490: EventLog migration check failed", exc_info=True)

    async def stop(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None
            self._busy_timeout_ms = None

    @property
    def is_open(self) -> bool:
        """AD-1195: True while the database connection is open."""
        return self._db is not None

    async def log(
        self,
        category: str,
        event: str,
        agent_id: str | None = None,
        agent_type: str | None = None,
        pool: str | None = None,
        detail: str | None = None,
        *,
        correlation_id: str | None = None,
        parent_event_id: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> int | None:
        """Append an event to the log.

        Returns the inserted row ID (for parent_event_id chaining),
        or None if the database is not available.

        AD-664: New keyword-only params:
        - correlation_id: groups causally related events
        - parent_event_id: references the preceding event's row ID
        - data: structured payload (dict, JSON-serialized on write)

        BF-873: raises rather than returning on contention. A _CHAIN_WRITE_BUDGET_S
        WAIT budget starts at this call and bounds all three kinds of waiting the
        append does — queueing for the writer lock, SQLite's busy wait, and the
        retry sleeps. Once it is spent no further attempt is started (TimeoutError)
        and no further sleep happens. It does NOT bound an attempt already making
        progress, so a call may overrun by one uncontended write; it is a wait
        budget, not a completion deadline.
        """
        if not self._db:
            return None
        now = datetime.now(timezone.utc).isoformat()
        # AD-490: sort_keys=True for deterministic rehash during verify_chain()
        data_json = json.dumps(data, sort_keys=True, default=str) if data is not None else None
        payload = {
            "timestamp": now,
            "category": category,
            "event": event,
            "agent_id": agent_id,
            "agent_type": agent_type,
            "pool": pool,
            "detail": detail,
            "correlation_id": correlation_id,
            "parent_event_id": parent_event_id,
            "data": data_json,
        }
        # BF-873: appending to the AD-490 hash chain is a read-modify-write
        # (read the tail row_hash, chain against it, insert). Left unserialized,
        # two writers chain against the same predecessor and verify_chain()
        # silently stops holding — tamper-evidence is lost while the rows still
        # read back fine. Both guards below are load-bearing:
        #   _write_lock  — serializes writers inside this process.
        #   BEGIN IMMEDIATE — takes SQLite's RESERVED lock before the read, so a
        #     second *connection* (the vessel and CLI tooling both open
        #     events.db) cannot commit between our read and our insert. The lock
        #     alone does nothing there: measured, two connections corrupt the
        #     chain with zero lock errors.
        # The budget starts HERE, before the lock, so queueing spends it too:
        # measured, three queued callers cost three full budgets (17.7s) when
        # the deadline began inside the lock, and the last was still delayed
        # linearly by callers that had already expired.
        loop = asyncio.get_running_loop()
        deadline = loop.time() + _CHAIN_WRITE_BUDGET_S
        async with self._write_lock:
            try:
                for attempt in range(1, _MAX_CHAIN_WRITE_ATTEMPTS + 1):
                    remaining = deadline - loop.time()
                    if remaining <= 0:
                        # No attempt: a caller whose budget went on queueing used
                        # to make one full blocking try here, which is how a 0.2s
                        # budget committed at 0.641s and how stale callers stacked
                        # delay onto everyone behind them.
                        logger.error(
                            "EventLog chain append for %s/%s spent its whole %.1fs "
                            "write budget waiting, so attempt %d was not started; "
                            "the event is NOT recorded and the caller sees "
                            "TimeoutError, but the hash chain stays verifiable",
                            category,
                            event,
                            _CHAIN_WRITE_BUDGET_S,
                            attempt,
                        )
                        raise TimeoutError(
                            f"EventLog chain append for {category}/{event} exhausted "
                            f"its {_CHAIN_WRITE_BUDGET_S}s write budget while waiting"
                        )
                    # Cap SQLite's own busy wait at what is left, so an attempt
                    # cannot wait past the budget it is running inside.
                    await self._apply_busy_timeout(
                        min(_CHAIN_BUSY_TIMEOUT_MS, int(remaining * 1000))
                    )
                    try:
                        return await self._insert_chained_row(payload)
                    except Exception as exc:
                        if not _is_database_locked(exc):
                            raise
                        remaining = deadline - loop.time()
                        if attempt == _MAX_CHAIN_WRITE_ATTEMPTS or remaining <= 0:
                            logger.error(
                                "EventLog chain append gave up after %d attempt(s) within a "
                                "%.1fs budget measured from the log() call on a locked "
                                "database (%s/%s); the event is NOT recorded and the caller "
                                "sees the error, but the hash chain stays verifiable",
                                attempt,
                                _CHAIN_WRITE_BUDGET_S,
                                category,
                                event,
                            )
                            raise
                        await asyncio.sleep(min(_CHAIN_RETRY_BASE_DELAY * attempt, remaining))
            finally:
                await self._restore_busy_timeout()
        return None

    async def _apply_busy_timeout(self, milliseconds: int) -> None:
        """Point SQLite's busy handler at `milliseconds` (BF-873).

        A no-op when the connection already carries that value, which is the
        common case: only a nearly-spent budget tightens below the standing cap.
        """
        if self._db is None or self._busy_timeout_ms == milliseconds:
            return
        await self._db.execute(f"PRAGMA busy_timeout = {milliseconds}")
        self._busy_timeout_ms = milliseconds

    async def _restore_busy_timeout(self) -> None:
        """Undo a per-attempt tightening so readers are not left failing fast.

        Self-healing by design: every append re-applies the value it needs, so a
        restore lost to cancellation costs at most one window.
        """
        if self._busy_timeout_ms == _CHAIN_BUSY_TIMEOUT_MS:
            return
        try:
            await self._apply_busy_timeout(_CHAIN_BUSY_TIMEOUT_MS)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning(
                "EventLog could not restore the %dms busy_timeout after a "
                "budget-tightened append; reads on this connection may fail fast "
                "under contention until the next append resets it",
                _CHAIN_BUSY_TIMEOUT_MS,
                exc_info=True,
            )

    async def _insert_chained_row(self, payload: dict[str, Any]) -> int | None:
        """Read the chain tail and append one row in a single write transaction.

        With no tail row the new row chains from the truncation anchor a prune recorded, read in the
        same transaction, and from genesis only when there is no anchor either (BF-980).

        SQLite-specific by design; this module already speaks SQLite throughout.
        """
        if not self._db:
            return None
        # BF-873: BEGIN IMMEDIATE is INSIDE the try. Cancelled outside it, the
        # awaiting future dies but aiosqlite's worker still completes the BEGIN,
        # leaking a RESERVED transaction that blocks every other writer for the
        # life of the process — worse than the corruption this method prevents.
        try:
            await self._db.execute("BEGIN IMMEDIATE")
            prev_hash = self.GENESIS_HASH
            has_tail = False
            async with self._db.execute(
                "SELECT row_hash FROM events ORDER BY id DESC LIMIT 1"
            ) as cursor:
                async for row in cursor:
                    has_tail = True
                    prior = row[0]
                    if prior:
                        prev_hash = prior
                    break
            if not has_tail:
                # BF-980: an emptied table goes on from the anchor the prune recorded, read inside
                # this BEGIN IMMEDIATE so no other connection can move it between the two reads.
                # wipe() deletes the anchor with the rows, so a wiped log still starts at genesis.
                anchor = await self._read_truncation_anchor()
                if anchor is not None:
                    prev_hash = anchor[1]
            row_hash = _compute_row_hash(prev_hash=prev_hash, payload=payload)
            cursor = await self._db.execute(
                "INSERT INTO events "
                "(timestamp, category, event, agent_id, agent_type, pool, detail, "
                " correlation_id, parent_event_id, data, prev_hash, row_hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (payload["timestamp"], payload["category"], payload["event"],
                 payload["agent_id"], payload["agent_type"], payload["pool"],
                 payload["detail"], payload["correlation_id"],
                 payload["parent_event_id"], payload["data"], prev_hash, row_hash),
            )
            await self._db.commit()
            return cursor.lastrowid
        except BaseException:
            await self._rollback_quietly()
            raise

    async def _rollback_quietly(self) -> None:
        """Roll back a failed write, or take the connection out of service.

        BF-873: exactly two failures are suppressed — "no transaction is active"
        (BEGIN IMMEDIATE lost the race, so nothing is open) and a second
        cancellation (aiosqlite has already queued the ROLLBACK on its worker,
        so the transaction still closes). Every caller re-raises the original.

        Anything else leaves the transaction state UNKNOWN. Measured: swallowing
        it returned with in_transaction=True, and the next append died on
        "cannot start a transaction within a transaction". A connection that
        looks usable and is not is worse than no connection, so it is closed and
        the failure is logged at error — later log() calls return None until the
        log is restarted.
        """
        db = self._db
        if db is None:
            return
        try:
            await db.execute("ROLLBACK")
        except asyncio.CancelledError:
            logger.debug("EventLog rollback was cancelled after its ROLLBACK was queued",
                         exc_info=True)
        except BaseException as exc:
            if _is_no_active_transaction(exc):
                logger.debug("EventLog rollback after a failed write was a no-op",
                             exc_info=True)
                return
            logger.error(
                "EventLog ROLLBACK failed (%s); the transaction state is unknown, "
                "so the connection is being closed rather than handed back "
                "poisoned — later log() calls return None until EventLog.start() "
                "runs again",
                exc,
                exc_info=True,
            )
            self._db = None
            self._busy_timeout_ms = None
            try:
                await db.close()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning(
                    "EventLog could not close the connection whose ROLLBACK failed; "
                    "it is already out of service and will be garbage collected",
                    exc_info=True,
                )

    async def query(
        self,
        category: str | None = None,
        agent_id: str | None = None,
        limit: int = 100,
        *,
        exclude_category: str | None = None,
    ) -> list[dict]:
        """Query recent events, optionally filtered.

        AD-664: Results now include correlation_id, parent_event_id, and
        data (deserialized from JSON).

        AD-1195: ``exclude_category`` leaves out that category's rows before the
        limit applies; unset or empty, the SQL and parameters are exactly as before.
        """
        if not self._db:
            return []

        sql = ("SELECT id, timestamp, category, event, agent_id, agent_type, "
               "pool, detail, correlation_id, parent_event_id, data "
               "FROM events")
        conditions = []
        params: list[str] = []

        if category:
            conditions.append("category = ?")
            params.append(category)
        if agent_id:
            conditions.append("agent_id = ?")
            params.append(agent_id)
        if exclude_category:
            conditions.append("category != ?")
            params.append(exclude_category)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(str(limit))

        rows = []
        async with self._db.execute(sql, params) as cursor:
            async for row in cursor:
                rows.append(self._row_to_dict(row))
        return rows

    async def query_structured(
        self,
        *,
        correlation_id: str | None = None,
        category: str | None = None,
        event: str | None = None,
        parent_event_id: int | None = None,
        limit: int = 100,
    ) -> list[dict]:
        """Query events with structured filtering (AD-664).

        Supports querying by correlation_id (causal chain), event name,
        and parent_event_id (direct predecessor).

        Returns same dict shape as query(), with deserialized data field.
        """
        if not self._db:
            return []

        sql = ("SELECT id, timestamp, category, event, agent_id, agent_type, "
               "pool, detail, correlation_id, parent_event_id, data "
               "FROM events")
        conditions = []
        params: list = []

        if correlation_id is not None:
            conditions.append("correlation_id = ?")
            params.append(correlation_id)
        if category is not None:
            conditions.append("category = ?")
            params.append(category)
        if event is not None:
            conditions.append("event = ?")
            params.append(event)
        if parent_event_id is not None:
            conditions.append("parent_event_id = ?")
            params.append(parent_event_id)

        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)

        rows = []
        async with self._db.execute(sql, params) as cursor:
            async for row in cursor:
                rows.append(self._row_to_dict(row))
        return rows

    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch:
        """Return one bounded, redacted EventLog query batch."""
        if self._db is None:
            return EventLogQueryBatch(
                available=False,
                rows=(),
                matched_count=0,
                scanned_count=0,
                truncated=False,
                aggregate=None,
            )

        start_time, end_time, row_limit = _validate_governed_spec(spec)
        conditions = ["timestamp >= ?", "timestamp < ?"]
        params: list[object] = [
            start_time.isoformat(),
            end_time.isoformat(),
        ]
        for column, value in (
            ("category", spec.category),
            ("event", spec.event),
            ("correlation_id", spec.correlation_id),
            ("agent_id", spec.agent_id),
        ):
            if value is not None:
                conditions.append(f"{column} = ?")
                params.append(value)
        direction = "DESC" if spec.order == "newest_first" else "ASC"
        sql = (
            _GOVERNED_SELECT
            + " AND ".join(conditions)
            + f" ORDER BY timestamp {direction}, id {direction} LIMIT ?"
        )
        params.append(row_limit + 1)

        raw_rows: list[tuple[object, ...]] = []
        async with self._db.execute(sql, params) as cursor:
            async for raw_row in cursor:
                raw_rows.append(tuple(raw_row))

        scanned_count = len(raw_rows)
        usable_rows = raw_rows[:row_limit]
        matched_count = len(usable_rows)
        truncated = scanned_count > row_limit
        projected_rows: list[EventLogQueryRow] = []
        signature_counts: Counter[tuple[tuple[str, ...], float]] = Counter()
        valid_signature_rows = 0

        for raw_row in usable_rows:
            row, decoded, row_truncated = _governed_row(raw_row)
            truncated = truncated or row_truncated
            if spec.aggregate == "none":
                projected_rows.append(row)
            else:
                signature = _extract_cooperation_signature(decoded)
                if signature is not None:
                    signature_counts[signature] += 1
                    valid_signature_rows += 1

        aggregate = None
        if spec.aggregate == "cooperation_signature":
            ordered_groups = sorted(
                signature_counts.items(),
                key=lambda item: (-item[1], item[0][0], item[0][1]),
            )
            groups_truncated = len(ordered_groups) > _MAX_AGGREGATE_GROUPS
            groups = tuple(
                CooperationSignatureGroup(
                    intents=signature[0],
                    avg_weight=signature[1],
                    count=count,
                )
                for signature, count in ordered_groups[:_MAX_AGGREGATE_GROUPS]
            )
            aggregate_truncated = scanned_count > row_limit or groups_truncated
            aggregate = CooperationSignatureAggregate(
                kind="cooperation_signature",
                total_rows=matched_count,
                valid_signature_rows=valid_signature_rows,
                groups=groups,
                truncated=aggregate_truncated,
            )
            truncated = truncated or aggregate_truncated

        return EventLogQueryBatch(
            available=True,
            rows=tuple(projected_rows),
            matched_count=matched_count,
            scanned_count=scanned_count,
            truncated=truncated,
            aggregate=aggregate,
        )

    async def query_governed_event(self, event_id: int) -> EventLogQueryBatch:
        """AD-1447 (#2320): the event with this id as ``query_governed`` gives a row, or a batch without rows.

        It asks no access rule, as ``query_governed`` asks none: ``GovernedEventLogRead`` stands in front of both.
        """
        if type(event_id) is not int or not 1 <= event_id <= _INT64_MAX:
            raise ValueError("event_log_query_invalid:event_id")
        rows: tuple[EventLogQueryRow, ...] = ()
        truncated = False
        if self._db is not None:
            async with self._db.execute(_GOVERNED_SELECT + "id = ?", (event_id,)) as cursor:
                raw_row = await cursor.fetchone()
            if raw_row is not None:
                row, _, truncated = _governed_row(tuple(raw_row))
                rows = (row,)
        return EventLogQueryBatch(
            available=self._db is not None,
            rows=rows,
            matched_count=len(rows),
            scanned_count=len(rows),
            truncated=truncated,
            aggregate=None,
        )

    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        """Append content-free governance metadata for one query attempt."""
        if type(audit) is not EventLogQueryAudit:
            raise ValueError("event_log_query_invalid:audit")
        if type(audit.actor_id) is not str:
            raise ValueError("event_log_query_invalid:audit_actor")
        if type(audit.department) is not str or type(audit.rank) is not str:
            raise ValueError("event_log_query_invalid:audit_identity")
        if type(audit.outcome) is not str or audit.outcome not in _AUDIT_OUTCOMES:
            raise ValueError("event_log_query_invalid:audit_outcome")
        if (
            type(audit.aggregate) is not str
            or audit.aggregate not in _AUDIT_AGGREGATES
        ):
            raise ValueError("event_log_query_invalid:audit_aggregate")
        if type(audit.parameter_names) is not tuple:
            raise ValueError("event_log_query_invalid:audit_parameters")
        if audit.window_seconds is not None and (
            type(audit.window_seconds) is not int
            or not 0 <= audit.window_seconds <= _MAX_WINDOW_SECONDS
        ):
            raise ValueError("event_log_query_invalid:audit_window")
        if any(
            type(count) is not int or not 0 <= count <= _MAX_QUERY_ROWS
            for count in (audit.matched_count, audit.returned_count)
        ):
            raise ValueError("event_log_query_invalid:audit_count")
        if audit.returned_count > audit.matched_count:
            raise ValueError("event_log_query_invalid:audit_count_order")
        if type(audit.truncated) is not bool:
            raise ValueError("event_log_query_invalid:audit_truncated")
        actor_id, _ = _bounded_redacted_text(audit.actor_id, 256)
        department, _ = _bounded_redacted_text(audit.department, 64)
        rank, _ = _bounded_redacted_text(audit.rank, 64)
        parameter_names: list[str] = []
        for name in audit.parameter_names[:10]:
            if type(name) is not str:
                raise ValueError("event_log_query_invalid:audit_parameter")
            bounded_name, _ = _bounded_redacted_text(name, 64)
            parameter_names.append(bounded_name)
        row_id = await self.log(
            category="audit",
            event="event_log_query",
            agent_id=actor_id,
            detail=_AUDIT_DETAILS[audit.outcome],
            data={
                "actor_id": actor_id,
                "department": department,
                "rank": rank,
                "outcome": audit.outcome,
                "parameter_names": sorted(set(parameter_names)),
                "window_seconds": audit.window_seconds,
                "aggregate": audit.aggregate,
                "matched_count": audit.matched_count,
                "returned_count": audit.returned_count,
                "truncated": audit.truncated,
            },
        )
        return row_id is not None

    async def get_event_chain(self, event_id: int, max_depth: int = 20) -> list[dict]:
        """Walk the parent_event_id chain from a given event upward (AD-664).

        Returns events from the given event up to the root (parent_event_id is NULL),
        ordered from root to leaf. Stops at max_depth to prevent infinite loops
        from data corruption.
        """
        if not self._db:
            return []

        chain: list[dict] = []
        current_id: int | None = event_id

        for _ in range(max_depth):
            if current_id is None:
                break
            sql = ("SELECT id, timestamp, category, event, agent_id, agent_type, "
                   "pool, detail, correlation_id, parent_event_id, data "
                   "FROM events WHERE id = ?")
            async with self._db.execute(sql, (current_id,)) as cursor:
                row = await cursor.fetchone()
            if row is None:
                break
            chain.append(self._row_to_dict(row))
            current_id = row[9]  # parent_event_id

        chain.reverse()  # root-to-leaf order
        return chain

    @staticmethod
    def _row_to_dict(row: tuple) -> dict:
        """Convert a SELECT row (11 columns) to a dict with JSON-parsed data."""
        data_raw = row[10]
        try:
            data_parsed = json.loads(data_raw) if data_raw else None
        except (ValueError, TypeError):
            data_parsed = None
        return {
            "id": row[0],
            "timestamp": row[1],
            "category": row[2],
            "event": row[3],
            "agent_id": row[4],
            "agent_type": row[5],
            "pool": row[6],
            "detail": row[7],
            "correlation_id": row[8],
            "parent_event_id": row[9],
            "data": data_parsed,
        }

    async def count(self, category: str | None = None) -> int:
        """Count events, optionally filtered by category."""
        if not self._db:
            return 0
        if category:
            sql = "SELECT COUNT(*) FROM events WHERE category = ?"
            params: tuple = (category,)
        else:
            sql = "SELECT COUNT(*) FROM events"
            params = ()
        async with self._db.execute(sql, params) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def count_all(self) -> int:
        """Total event count."""
        return await self.count()

    async def count_since(self, since: float, *, cap: int = 1000) -> int:
        """BF-925 (#1655): how many of the newest ``cap`` events were logged at or after ``since``.

        ``since`` is Unix seconds. Only the newest ``cap`` rows by id (the primary key) are read, so
        the cost is bounded whatever the table's size; a non-positive ``cap`` counts nothing (SQLite
        reads ``LIMIT -1`` as no limit). Timestamps are stored as UTC ISO text, as ``prune`` compares.
        """
        if not self._db or cap <= 0:
            return 0
        cutoff = datetime.fromtimestamp(since, tz=timezone.utc).isoformat()
        async with self._db.execute(
            "SELECT COUNT(*) FROM (SELECT timestamp FROM events ORDER BY id DESC LIMIT ?) WHERE timestamp >= ?",
            (cap, cutoff),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def verify_chain(self) -> ChainVerdict:
        """AD-490: Walk the events table by id; return ``(ok, broken_at)`` and its state (``ChainVerdict``).

        Each row's ``row_hash`` is recomputed from its stored ``prev_hash`` and payload, and its ``prev_hash`` must
        be the row before it. The walk starts at genesis or, once a prune has recorded a truncation anchor (BF-942),
        at the anchor's ``row_hash``: the first retained row must come after the anchor's id and link to its hash,
        and to nothing else. A first row that links to genesis after an anchor is ``broken`` (BF-980: the append
        chains an emptied table from the anchor, so no routine path writes one). Without an anchor, a first row
        that does not link to genesis is a cut head: the walk goes on from its own link and ends ``(False, first_id)``,
        ``unanchored``, if the rest verify, so an edit behind the cut is still found.

        It takes no lock: a prune that commits during the walk can make it report a break that is not there, so
        run it again before treating ``broken`` as tamper (BF-942 L3).
        """
        if not self._db:
            return ChainVerdict(True, None, state="intact")
        anchor = await self._read_truncation_anchor()
        anchor_id = anchor[0] if anchor is not None else None
        sql = (
            "SELECT id, timestamp, category, event, agent_id, agent_type, "
            "pool, detail, correlation_id, parent_event_id, data, "
            "prev_hash, row_hash FROM events ORDER BY id ASC"
        )
        expected_prev = anchor[1] if anchor is not None else self.GENESIS_HASH
        first = True
        detached_at: int | None = None
        async with self._db.execute(sql) as cursor:
            async for row in cursor:
                payload = {
                    "timestamp": row[1],
                    "category": row[2],
                    "event": row[3],
                    "agent_id": row[4],
                    "agent_type": row[5],
                    "pool": row[6],
                    "detail": row[7],
                    "correlation_id": row[8],
                    "parent_event_id": row[9],
                    "data": row[10],
                }
                stored_prev = row[11]
                stored_row_hash = row[12]
                if first:
                    first = False
                    if anchor_id is not None and row[0] <= anchor_id:
                        return ChainVerdict(False, row[0], state="broken", anchor_id=anchor_id)
                    if stored_prev != expected_prev:
                        if anchor is None:
                            detached_at = row[0]
                            expected_prev = stored_prev
                        # BF-980: after an anchor there is no exception. A first row that links to
                        # genesis, or to anything but the anchor's hash, is broken just below.
                if stored_prev != expected_prev:
                    return ChainVerdict(False, row[0], state="broken", anchor_id=anchor_id)
                recomputed = _compute_row_hash(prev_hash=expected_prev, payload=payload)
                if recomputed != stored_row_hash:
                    return ChainVerdict(False, row[0], state="broken", anchor_id=anchor_id)
                expected_prev = stored_row_hash
        if detached_at is not None:
            return ChainVerdict(False, detached_at, state="unanchored")
        if anchor_id is not None:
            return ChainVerdict(True, None, state="truncated", anchor_id=anchor_id)
        return ChainVerdict(True, None, state="intact")

    async def _read_truncation_anchor(self) -> tuple[int, str] | None:
        """``(id, row_hash)`` of the last row the last prune deleted, or None when no prune has deleted (BF-942)."""
        if not self._db:
            return None
        async with self._db.execute(
            "SELECT event_id, row_hash FROM events_truncation_anchor WHERE singleton = 1"
        ) as cursor:
            row = await cursor.fetchone()
        return (row[0], row[1]) if row else None

    async def prune(
        self, retention_days: int = 7, max_rows: int = 100_000, *, clock: VesselClock | None = None,
    ) -> int:
        """Delete events older than retention_days and enforce max_rows cap.

        Returns number of rows deleted. BF-1180 (#2337): with ``clock`` the age is time the ship ran,
        so a stasis ages no event; without one it is calendar time.

        BF-942: only the head of the chain is deleted, and each stage that
        deletes first records, in the same transaction, a truncation anchor
        naming the last row it deletes (id and row_hash); verify_chain() starts
        its walk there, so the kept rows verify as truncated, not broken at
        their first row (the AD-1278 AuditLog._truncated_at pattern; BF-873
        left this open, #1706). The age stage deletes the run of rows from the
        head that are older than the cutoff, not every row with an old
        timestamp: after a clock step back that would cut the middle. Kept rows
        are never rewritten or rehashed, which would forge the chain.
        """
        if not self._db:
            return 0

        deleted = 0

        # BF-873: holds an implicit transaction open across awaits, so it must
        # not interleave with log()'s BEGIN IMMEDIATE on this connection.
        async with self._write_lock:
            try:
                # Age-based pruning. BF-942: the head run of rows older than the
                # cutoff, so a clock step back cannot make it cut the middle.
                if retention_days > 0:
                    from datetime import timedelta
                    now = datetime.now(timezone.utc)
                    now_wall = now.timestamp()
                    keep_seconds = now_wall - retention_cutoff(clock, retention_days, now_wall)  # BF-1180
                    cutoff = (now - timedelta(seconds=keep_seconds)).isoformat()
                    deleted += await self._delete_head(
                        self._db,
                        "SELECT id, row_hash FROM events WHERE "
                        "id < (SELECT id FROM events WHERE timestamp >= ? ORDER BY id ASC LIMIT 1) "
                        "OR NOT EXISTS (SELECT 1 FROM events WHERE timestamp >= ?) "
                        "ORDER BY id DESC LIMIT 1",
                        (cutoff, cutoff),
                    )

                # Row-count cap
                if max_rows > 0:
                    cursor = await self._db.execute("SELECT COUNT(*) FROM events")
                    row = await cursor.fetchone()
                    total = row[0] if row else 0
                    if total > max_rows:
                        excess = total - max_rows
                        deleted += await self._delete_head(
                            self._db,
                            "SELECT id, row_hash FROM events ORDER BY id ASC LIMIT 1 OFFSET ?",
                            (excess - 1,),
                        )

                # BF-873: unconditional. A statement that writes opens an implicit
                # transaction that stays open until this commit, and the runtime
                # prunes hourly, so one left open wedges every later BEGIN
                # IMMEDIATE and the vessel stops accepting intents. BF-942: a
                # stage with no boundary row writes nothing, so a routine no-op
                # prune opens none; the commit stays so that no path leaves one.
                await self._db.commit()
            except BaseException:
                await self._rollback_quietly()
                raise

            if deleted > 0:
                logger.info("EventLog pruned: %d events removed", deleted)

        return deleted

    async def _delete_head(self, db: DatabaseConnection, boundary_sql: str, params: tuple[Any, ...]) -> int:
        """Anchor the boundary row, then delete every row up to it, in prune's transaction (BF-942).

        ``boundary_sql`` selects ``(id, row_hash)`` of the last row to delete, or no row, and then nothing is
        written. Returns the number of rows deleted.
        """
        async with db.execute(boundary_sql, params) as cursor:
            boundary = await cursor.fetchone()
        if boundary is None:
            return 0
        await db.execute(
            "INSERT OR REPLACE INTO events_truncation_anchor (singleton, event_id, row_hash) VALUES (1, ?, ?)",
            (boundary[0], boundary[1]),
        )
        cursor = await db.execute("DELETE FROM events WHERE id <= ?", (boundary[0],))
        return cursor.rowcount

    async def wipe(self) -> None:
        """Delete all events and the truncation anchor (BF-942): the chain starts over at genesis."""
        if not self._db:
            return
        async with self._write_lock:
            try:
                await self._db.execute("DELETE FROM events")
                await self._db.execute("DELETE FROM events_truncation_anchor")
                await self._db.commit()
            except BaseException as exc:
                # BF-873: the DELETE already opened an implicit transaction;
                # suppressing the failure without closing it wedges every later
                # writer. Cancellation still propagates.
                await self._rollback_quietly()
                if not isinstance(exc, Exception):
                    raise
                logger.warning(
                    "EventLog wipe failed and was rolled back; events remain",
                    exc_info=True,
                )
