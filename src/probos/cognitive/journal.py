"""Cognitive Journal — append-only LLM reasoning trace store.

Records every LLM call with agent, tier, model, tokens, latency, and
intent linkage.  Ship's Computer infrastructure service (no identity).
AD-431.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from probos.protocols import ConnectionFactory, DatabaseConnection
from probos.substrate.vessel_clock import VesselClock, retention_cutoff

logger = logging.getLogger(__name__)

_SCHEMA_BASE = """
CREATE TABLE IF NOT EXISTS journal (
    id          TEXT PRIMARY KEY,
    timestamp   REAL NOT NULL,
    agent_id    TEXT NOT NULL,
    agent_type  TEXT NOT NULL DEFAULT '',
    tier        TEXT NOT NULL DEFAULT 'standard',
    model       TEXT NOT NULL DEFAULT '',
    prompt_tokens    INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens     INTEGER NOT NULL DEFAULT 0,
    latency_ms       REAL NOT NULL DEFAULT 0.0,
    intent           TEXT NOT NULL DEFAULT '',
    success          INTEGER NOT NULL DEFAULT 1,
    cached           INTEGER NOT NULL DEFAULT 0,
    request_id       TEXT NOT NULL DEFAULT '',
    prompt_hash      TEXT NOT NULL DEFAULT '',
    response_length  INTEGER NOT NULL DEFAULT 0,
    intent_id        TEXT NOT NULL DEFAULT '',
    dag_node_id      TEXT NOT NULL DEFAULT '',
    response_hash    TEXT NOT NULL DEFAULT '',
    procedure_id     TEXT NOT NULL DEFAULT '',
    correlation_id   TEXT NOT NULL DEFAULT '',
    level            TEXT NOT NULL DEFAULT '',
    level_rank       INTEGER NOT NULL DEFAULT 0,
    token_source     TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_journal_agent ON journal(agent_id);
CREATE INDEX IF NOT EXISTS idx_journal_timestamp ON journal(timestamp);
CREATE INDEX IF NOT EXISTS idx_journal_intent ON journal(intent);
"""

_SCHEMA_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_journal_intent_id ON journal(intent_id);
CREATE INDEX IF NOT EXISTS idx_journal_correlation_id ON journal(correlation_id);
CREATE INDEX IF NOT EXISTS idx_journal_level ON journal(level);
"""

_SCHEMA_CHAIN_TRACES = """
CREATE TABLE IF NOT EXISTS chain_traces (
    chain_id            TEXT NOT NULL,
    step_index          INTEGER NOT NULL,
    step_name           TEXT NOT NULL,
    sub_task_type       TEXT NOT NULL,
    tier                TEXT NOT NULL DEFAULT 'standard',
    chain_source        TEXT NOT NULL DEFAULT '',
    agent_id            TEXT NOT NULL DEFAULT '',
    agent_type          TEXT NOT NULL DEFAULT '',
    intent              TEXT NOT NULL DEFAULT '',
    intent_id           TEXT NOT NULL DEFAULT '',
    started_at          REAL NOT NULL DEFAULT 0.0,
    duration_ms         REAL NOT NULL DEFAULT 0.0,
    tokens_used         INTEGER NOT NULL DEFAULT 0,
    prompt_tokens       INTEGER NOT NULL DEFAULT 0,
    completion_tokens   INTEGER NOT NULL DEFAULT 0,
    token_source        TEXT NOT NULL DEFAULT '',
    success             INTEGER NOT NULL DEFAULT 1,
    error_truncated     TEXT NOT NULL DEFAULT '',
    context_keys_declared INTEGER NOT NULL DEFAULT 0,
    context_keys_passed   INTEGER NOT NULL DEFAULT 0,
    context_filter_applied INTEGER NOT NULL DEFAULT 0,
    communication_context TEXT,
    chain_trust_band      TEXT,
    trust_score           REAL,
    boot_camp_active      INTEGER NOT NULL DEFAULT 0,
    from_captain          INTEGER NOT NULL DEFAULT 0,
    is_dm                 INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chain_id, step_index)
);

CREATE INDEX IF NOT EXISTS idx_chain_traces_started_at ON chain_traces(started_at);
CREATE INDEX IF NOT EXISTS idx_chain_traces_agent ON chain_traces(agent_id);
CREATE INDEX IF NOT EXISTS idx_chain_traces_chain_id ON chain_traces(chain_id);
"""

_SCHEMA_CAUSAL_TEMPLATES = """
CREATE TABLE IF NOT EXISTS causal_templates (
    template_id         TEXT PRIMARY KEY,
    agent_id            TEXT NOT NULL DEFAULT '',
    triggered_at        REAL NOT NULL DEFAULT 0.0,
    trigger_summary     TEXT NOT NULL DEFAULT '',
    what_changed        TEXT NOT NULL DEFAULT '[]',
    confounded_variables TEXT NOT NULL DEFAULT '[]',
    testable_hypotheses TEXT NOT NULL DEFAULT '[]',
    diagnostic_actions  TEXT NOT NULL DEFAULT '[]',
    confidence          REAL NOT NULL DEFAULT 0.0,
    source_event_ref    TEXT,
    ranked_hypotheses_json TEXT,
    recommended_actions_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_causal_templates_triggered_at ON causal_templates(triggered_at);
CREATE INDEX IF NOT EXISTS idx_causal_templates_agent ON causal_templates(agent_id);
"""

# AD-660b: idempotent migration for warm-boot DBs created under AD-660 v1.
_MIGRATIONS_CAUSAL_TEMPLATES_AD660B = (
    "ALTER TABLE causal_templates ADD COLUMN ranked_hypotheses_json TEXT",
    "ALTER TABLE causal_templates ADD COLUMN recommended_actions_json TEXT",
)

# AD-658a: idempotent migration for warm-boot DBs created under AD-658 v1.
_MIGRATIONS_CHAIN_TRACES_AD658A = (
    "ALTER TABLE chain_traces ADD COLUMN prompt_tokens INTEGER NOT NULL DEFAULT 0",
    "ALTER TABLE chain_traces ADD COLUMN completion_tokens INTEGER NOT NULL DEFAULT 0",
)

# BF-901: idempotent migration for warm-boot DBs created before BF-901. ``''`` means nothing was accounted
# for (an attempt, a cache hit, a replay, an error) or the row predates BF-901; it is never read as measured.
_MIGRATIONS_CHAIN_TRACES_BF901 = (
    "ALTER TABLE chain_traces ADD COLUMN token_source TEXT NOT NULL DEFAULT ''",
)

# AD-659b: ChainOptimizer proposal persistence (net-new table; no warm-boot migration).
_SCHEMA_OPTIMIZATION_PROPOSALS = """
CREATE TABLE IF NOT EXISTS optimization_proposals (
    proposal_id        TEXT PRIMARY KEY,
    detector_name      TEXT NOT NULL DEFAULT '',
    target_parameter   TEXT NOT NULL DEFAULT '',
    current_value_json TEXT NOT NULL DEFAULT 'null',
    proposed_value_json TEXT NOT NULL DEFAULT 'null',
    rationale          TEXT NOT NULL DEFAULT '',
    supporting_metric  TEXT NOT NULL DEFAULT '',
    risk_level         TEXT NOT NULL DEFAULT '',
    created_at         REAL NOT NULL DEFAULT 0.0,
    decision           TEXT,
    decided_at         REAL,
    decided_by         TEXT,
    applied            INTEGER NOT NULL DEFAULT 0,
    applied_at         REAL,
    applied_by         TEXT,
    pre_apply_value_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_optimization_proposals_created_at
    ON optimization_proposals(created_at);
CREATE INDEX IF NOT EXISTS idx_optimization_proposals_dedup_key
    ON optimization_proposals(detector_name, target_parameter, decision);
"""

# AD-659c: OptimizationCounselor watchdog decision audit trail (net-new table).
_SCHEMA_OPTIMIZATION_DECISIONS = """
CREATE TABLE IF NOT EXISTS optimization_decisions (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    proposal_id        TEXT NOT NULL DEFAULT '',
    decided_at         REAL NOT NULL DEFAULT 0.0,
    decision           TEXT NOT NULL DEFAULT '',
    baseline_success_rate REAL,
    post_success_rate  REAL,
    drop_amount        REAL,
    sample_count_baseline INTEGER NOT NULL DEFAULT 0,
    sample_count_post  INTEGER NOT NULL DEFAULT 0,
    auto_revert_attempted INTEGER NOT NULL DEFAULT 0,
    auto_revert_succeeded INTEGER NOT NULL DEFAULT 0,
    detail             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_optimization_decisions_proposal
    ON optimization_decisions(proposal_id);
CREATE INDEX IF NOT EXISTS idx_optimization_decisions_decided_at
    ON optimization_decisions(decided_at);
"""

# AD-1393 S1a (#1973): why each cognitive cycle ran (net-new table). Ids, classes, times and an outcome word only; no
# text of a post, a prompt or a reply. Joined to the journal's rows on cycle_id = correlation_id.
_SCHEMA_CYCLE_CAUSES = """
CREATE TABLE IF NOT EXISTS cycle_causes (
    cycle_id           TEXT PRIMARY KEY,
    agent_id           TEXT NOT NULL,
    agent_type         TEXT NOT NULL DEFAULT '',
    cause              TEXT NOT NULL,
    sub_kind           TEXT NOT NULL DEFAULT '',
    intent             TEXT NOT NULL DEFAULT '',
    intent_id          TEXT NOT NULL DEFAULT '',
    trigger_thread_id  TEXT NOT NULL DEFAULT '',
    trigger_post_id    TEXT NOT NULL DEFAULT '',
    trigger_author_id  TEXT NOT NULL DEFAULT '',
    duty_id            TEXT NOT NULL DEFAULT '',
    intent_created_at  REAL NOT NULL DEFAULT 0.0,
    started_at         REAL NOT NULL,
    ended_at           REAL NOT NULL,
    outcome            TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_cycle_causes_started_at ON cycle_causes(started_at);
CREATE INDEX IF NOT EXISTS idx_cycle_causes_agent ON cycle_causes(agent_id);
CREATE INDEX IF NOT EXISTS idx_cycle_causes_trigger_post ON cycle_causes(trigger_post_id);
"""


# AD-1393 S1b (#1973): which cycle made each Ward Room post and thread (net-new table). Ids and one time only; no text.
# post_id is the post's id, or the thread's for kind 'thread'; cycle_id '' is untagged.
_SCHEMA_CYCLE_POSTS = """
CREATE TABLE IF NOT EXISTS cycle_posts (
    post_id     TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    cycle_id    TEXT NOT NULL DEFAULT '',
    thread_id   TEXT NOT NULL DEFAULT '',
    parent_id   TEXT NOT NULL DEFAULT '',
    author_id   TEXT NOT NULL DEFAULT '',
    created_at  REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cycle_posts_cycle ON cycle_posts(cycle_id);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_created_at ON cycle_posts(created_at);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_thread ON cycle_posts(thread_id);
"""


# AD-1393 S3a (#1973): the shadow attention policy's decision on each would-be cycle (net-new table). Ids, classes, a
# decision, a reason and an estimated token cost only; no text of a post, a prompt or a reply.
_SCHEMA_CREW_ATTENTION_SHADOW = """
CREATE TABLE IF NOT EXISTS crew_attention_shadow (
    at                 REAL NOT NULL,
    seam               TEXT NOT NULL,
    agent_id           TEXT NOT NULL,
    cause              TEXT NOT NULL,
    sub_kind           TEXT NOT NULL DEFAULT '',
    intent_id          TEXT NOT NULL DEFAULT '',
    thread_id          TEXT NOT NULL DEFAULT '',
    trigger_post_id    TEXT NOT NULL DEFAULT '',
    trigger_author_id  TEXT NOT NULL DEFAULT '',
    duty_id            TEXT NOT NULL DEFAULT '',
    decision           TEXT NOT NULL,
    reason             TEXT NOT NULL,
    cost_tokens        INTEGER NOT NULL DEFAULT 0,
    params             TEXT NOT NULL DEFAULT '',
    run_id             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_at ON crew_attention_shadow(at);
CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_thread ON crew_attention_shadow(thread_id);
"""

# AD-1393 S3c (#1973): run_id, the marker of the shadow that wrote the row ('' on a row written without one). A table
# AD-1393 S3a created has 14 columns; start() adds this one at the end, where the CREATE above has it.
_MIGRATION_CREW_ATTENTION_SHADOW_RUN = "ALTER TABLE crew_attention_shadow ADD COLUMN run_id TEXT NOT NULL DEFAULT ''"
#: AD-1393 S3c: the columns of the shadow write, in table order (``crew_attention_policy.SHADOW_COLUMNS`` names the same).
_SHADOW_WRITE_COLUMNS = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params", "run_id",
)
_SHADOW_ROW_PLACEHOLDERS = "(" + ", ".join("?" * len(_SHADOW_WRITE_COLUMNS)) + ")"
#: AD-1393 S3c: rows in one INSERT statement of the shadow write. 15 bound values a row, 960 a statement: under 999, the
#: default limit on bound values of SQLite before 3.32.0 (32,766 from 3.32.0).
SHADOW_ROWS_PER_STATEMENT = 64


# AD-1438 (#2311): per think, agent and channel, what the agent's Ward Room read marker passed (net-new table). Ids,
# counts and a time only; no text of a post. A row whose outcome is 'recovery' takes misses back: it holds only
# ``recovered``, under the time of the row that recorded them.
_SCHEMA_WARD_ROOM_READS = """
CREATE TABLE IF NOT EXISTS ward_room_reads (
    at          REAL NOT NULL,
    agent_id    TEXT NOT NULL,
    channel_id  TEXT NOT NULL,
    outcome     TEXT NOT NULL,
    items       INTEGER NOT NULL,
    shown       INTEGER NOT NULL,
    left_out    INTEGER NOT NULL,
    pushed      INTEGER NOT NULL,
    missed      INTEGER NOT NULL,
    recovered   INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ward_room_reads_at ON ward_room_reads(at);
"""
_WARD_ROOM_READ_COLUMNS = (
    "at", "agent_id", "channel_id", "outcome", "items", "shown", "left_out", "pushed", "missed", "recovered",
)
# AD-1454 (#2325): what a perception receipt adds to that table, which then holds rows for other sources than the Ward
# Room too: the column, the statement that adds it, and its value in a row that belongs to no receipt. Ids, times, flags,
# one word for the source and a label made of ids (AD-1459); no text of anything that was read. ``start`` adds them to a
# new table and an older one.
_RECEIPT_COLUMNS: tuple[tuple[str, str, Any], ...] = (
    ("source", "ALTER TABLE ward_room_reads ADD COLUMN source TEXT NOT NULL DEFAULT 'ward_room'", "ward_room"),
    ("cycle_id", "ALTER TABLE ward_room_reads ADD COLUMN cycle_id TEXT NOT NULL DEFAULT ''", ""),
    ("read_at", "ALTER TABLE ward_room_reads ADD COLUMN read_at REAL", None),
    ("read_up_to", "ALTER TABLE ward_room_reads ADD COLUMN read_up_to REAL", None),
    ("read_failed", "ALTER TABLE ward_room_reads ADD COLUMN read_failed INTEGER NOT NULL DEFAULT 0", 0),
    ("at_limit", "ALTER TABLE ward_room_reads ADD COLUMN at_limit INTEGER", None),
    ("label", "ALTER TABLE ward_room_reads ADD COLUMN label TEXT", None),
)
_RECEIPT_DEFAULTS: dict[str, Any] = {name: default for name, _statement, default in _RECEIPT_COLUMNS}
#: AD-1458 (#2316): the ``source`` of a row that is a reply check, and no receipt.
_REPLY_CHECK = "reply"


class CognitiveJournal:
    """Append-only SQLite journal for LLM reasoning traces."""

    #: AD-1438 (#2311): True once start() has made the ward_room_reads table; without it nothing is written or pruned there.
    _has_ward_room_reads = False
    #: AD-1454 (#2325): True once that table has the columns of a perception receipt; without them none is written.
    _has_receipt_columns = False

    def __init__(self, db_path: str | None = None, connection_factory: ConnectionFactory | None = None) -> None:
        self.db_path = db_path
        self._db: Any = None
        self._connection_factory = connection_factory
        if self._connection_factory is None:
            from probos.storage.sqlite_factory import default_factory
            self._connection_factory = default_factory

    async def start(self) -> None:
        if not self.db_path:
            return
        import aiosqlite
        db_dir = Path(self.db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)
        self._db = await self._connection_factory.connect(self.db_path)
        await self._db.execute("PRAGMA foreign_keys = ON")
        self._db.row_factory = __import__("aiosqlite").Row
        # AD-432: Migrate columns BEFORE full schema (indexes reference them)
        # Create base table first (without AD-432 columns for pre-existing DBs)
        await self._db.executescript(_SCHEMA_BASE)
        for col, typedef in [
            ("intent_id", "TEXT NOT NULL DEFAULT ''"),
            ("dag_node_id", "TEXT NOT NULL DEFAULT ''"),
            ("response_hash", "TEXT NOT NULL DEFAULT ''"),
            ("procedure_id", "TEXT NOT NULL DEFAULT ''"),  # AD-534: procedure replay tracking
            ("correlation_id", "TEXT NOT NULL DEFAULT ''"),  # AD-492: cognitive correlation ID
            ("token_source", "TEXT NOT NULL DEFAULT ''"),  # BF-901: measured, estimated or '' (none)
        ]:
            try:
                await self._db.execute(f"ALTER TABLE journal ADD COLUMN {col} {typedef}")
            except sqlite3.OperationalError:
                pass  # Column already exists — migration idempotency
        await self._db.commit()
        # AD-700b: level + level_rank columns for diagnose_system tagging
        await self._migrate_ad700b()
        # Now create indexes that depend on migrated columns
        await self._db.executescript(_SCHEMA_INDEXES)
        # AD-658: chain harness traces (separate from per-LLM-call journal rows)
        await self._db.executescript(_SCHEMA_CHAIN_TRACES)
        # AD-660: causal-reasoning templates
        await self._db.executescript(_SCHEMA_CAUSAL_TEMPLATES)
        # AD-660b: idempotent ALTER TABLE for warm-boot DBs that pre-date AD-660b.
        for stmt in _MIGRATIONS_CAUSAL_TEMPLATES_AD660B:
            try:
                await self._db.execute(stmt)
            except Exception:
                pass
        # AD-658a: idempotent ALTER TABLE for warm-boot DBs that pre-date AD-658a.
        for stmt in _MIGRATIONS_CHAIN_TRACES_AD658A:
            try:
                await self._db.execute(stmt)
            except Exception:
                pass
        # BF-901: the token source column, for warm-boot DBs that pre-date BF-901.
        for stmt in _MIGRATIONS_CHAIN_TRACES_BF901:
            try:
                await self._db.execute(stmt)
            except sqlite3.OperationalError:
                pass  # Column already exists — migration idempotency
        # AD-659b: ChainOptimizer proposal persistence (idempotent CREATE).
        await self._db.executescript(_SCHEMA_OPTIMIZATION_PROPOSALS)
        # AD-659c: OptimizationCounselor watchdog decisions (idempotent CREATE).
        await self._db.executescript(_SCHEMA_OPTIMIZATION_DECISIONS)
        # AD-1393 S1a: the cause of each cognitive cycle (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_CAUSES)
        # AD-1393 S1b: which cycle made each Ward Room post (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_POSTS)
        # AD-1393 S3a: the shadow attention policy's decisions (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CREW_ATTENTION_SHADOW)
        # AD-1393 S3c: the run marker, added to a table S3a created. Log-and-degrade: on a failure the journal goes on
        # starting, and a table still without the column makes the shadow's writes return 0 and its read None.
        try:
            cursor = await self._db.execute("PRAGMA table_info(crew_attention_shadow)")
            if "run_id" not in {row[1] for row in await cursor.fetchall()}:
                await self._db.execute(_MIGRATION_CREW_ATTENTION_SHADOW_RUN)
        except Exception:
            logger.warning("AD-1393 S3c: adding run_id to crew_attention_shadow failed", exc_info=True)
        # AD-1438: the Ward Room read counts (idempotent CREATE; a journal from before it gains the table).
        # Log-and-degrade: on a failure the journal goes on starting, and writes and prunes no read counts.
        self._has_ward_room_reads = False
        try:
            await self._db.executescript(_SCHEMA_WARD_ROOM_READS)
            self._has_ward_room_reads = True
        except Exception:
            logger.warning("AD-1438: the ward_room_reads table could not be made; no read is counted", exc_info=True)
        await self._add_receipt_columns()
        await self._db.commit()

    async def _add_receipt_columns(self) -> None:
        """AD-1454 (#2325): give ward_room_reads the columns of a perception receipt that it does not have yet.

        A new journal and an older one take the same steps, and ``start`` commits. On a failure the journal goes on
        starting: the read counts of AD-1438 are written as before, and no receipt is.
        """
        self._has_receipt_columns = False
        if not self._has_ward_room_reads:
            return
        try:
            cursor = await self._db.execute("PRAGMA table_info(ward_room_reads)")
            present = {row[1] for row in await cursor.fetchall()}
            for name, statement, _default in _RECEIPT_COLUMNS:
                if name not in present:
                    try:
                        await self._db.execute(statement)
                    except sqlite3.OperationalError as exc:
                        # AD-1459: another start on this file added it after the look above, so it is there.
                        if str(exc) != f"duplicate column name: {name}":
                            raise
            self._has_receipt_columns = True
        except Exception:
            logger.warning(
                "AD-1454: ward_room_reads could not take the columns of a receipt; no perception receipt is written",
                exc_info=True,
            )

    async def _migrate_ad700b(self) -> None:
        """AD-700b: Add level + level_rank columns to journal if missing."""
        if not self._db:
            return
        try:
            async with self._db.execute("PRAGMA table_info(journal)") as cursor:
                columns = {row[1] async for row in cursor}
            migrations = []
            if "level" not in columns:
                migrations.append(
                    "ALTER TABLE journal ADD COLUMN level TEXT NOT NULL DEFAULT ''"
                )
            if "level_rank" not in columns:
                migrations.append(
                    "ALTER TABLE journal ADD COLUMN level_rank INTEGER NOT NULL DEFAULT 0"
                )
            for sql in migrations:
                await self._db.execute(sql)
            if migrations:
                await self._db.commit()
                logger.info(
                    "AD-700b: Migrated CognitiveJournal level tags (%d columns added)",
                    len(migrations),
                )
        except Exception:
            logger.debug("AD-700b: CognitiveJournal migration check failed", exc_info=True)

    async def stop(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    async def wipe(self) -> None:
        """Delete all journal entries. Used by probos reset."""
        if not self._db:
            return
        try:
            await self._db.execute("DELETE FROM journal")
            await self._db.commit()
        except Exception:
            logger.debug("Journal wipe failed", exc_info=True)

    async def prune(
        self, retention_days: int = 14, max_rows: int = 500_000, *, clock: VesselClock | None = None,
    ) -> int:
        """Delete journal entries older than retention_days and enforce max_rows.

        Returns number of rows deleted. BF-1180 (#2337): with ``clock`` the age is time the ship ran,
        for every table this method prunes; without one it is calendar time.
        """
        if not self._db:
            return 0

        import time as _time
        deleted = 0

        # Age-based pruning (timestamp is Unix epoch float)
        if retention_days > 0:
            cutoff = retention_cutoff(clock, retention_days, _time.time())  # BF-1180
            cursor = await self._db.execute(
                "DELETE FROM journal WHERE timestamp < ?", (cutoff,)
            )
            deleted += cursor.rowcount

        # AD-658: extend retention to chain_traces
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM chain_traces WHERE started_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount

        # Row-count cap
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM journal")
            row = await cursor.fetchone()
            total = row[0] if row else 0
            if total > max_rows:
                excess = total - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM journal WHERE id IN "
                    "(SELECT id FROM journal ORDER BY timestamp ASC LIMIT ?)",
                    (excess,)
                )
                deleted += cursor.rowcount

        # AD-658: row-count cap on chain_traces
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM chain_traces")
            row = await cursor.fetchone()
            total_traces = row[0] if row else 0
            if total_traces > max_rows:
                excess = total_traces - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM chain_traces WHERE rowid IN "
                    "(SELECT rowid FROM chain_traces ORDER BY started_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-1393 S1b: the same retention and row cap for cycle_posts, oldest created first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM cycle_posts WHERE created_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM cycle_posts")
            row = await cursor.fetchone()
            total_posts = row[0] if row else 0
            if total_posts > max_rows:
                excess = total_posts - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM cycle_posts WHERE rowid IN "
                    "(SELECT rowid FROM cycle_posts ORDER BY created_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-660: extend retention + row-cap to causal_templates
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM causal_templates WHERE triggered_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM causal_templates")
            row = await cursor.fetchone()
            total_templates = row[0] if row else 0
            if total_templates > max_rows:
                excess = total_templates - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM causal_templates WHERE rowid IN "
                    "(SELECT rowid FROM causal_templates ORDER BY triggered_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-1393 S1a: the same retention and row cap for cycle_causes, oldest started first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM cycle_causes WHERE started_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM cycle_causes")
            row = await cursor.fetchone()
            total_causes = row[0] if row else 0
            if total_causes > max_rows:
                excess = total_causes - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM cycle_causes WHERE rowid IN "
                    "(SELECT rowid FROM cycle_causes ORDER BY started_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-1393 S3a: the same retention and row cap for crew_attention_shadow, oldest first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM crew_attention_shadow WHERE at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM crew_attention_shadow")
            row = await cursor.fetchone()
            total_shadow = row[0] if row else 0
            if total_shadow > max_rows:
                excess = total_shadow - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM crew_attention_shadow WHERE rowid IN "
                    "(SELECT rowid FROM crew_attention_shadow ORDER BY at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-1438: the same retention and row cap for ward_room_reads, oldest first
        if retention_days > 0 and self._has_ward_room_reads:
            cursor = await self._db.execute("DELETE FROM ward_room_reads WHERE at < ?", (cutoff,))
            deleted += cursor.rowcount
        if max_rows > 0 and self._has_ward_room_reads:
            cursor = await self._db.execute("SELECT COUNT(*) FROM ward_room_reads")
            row = await cursor.fetchone()
            excess = (row[0] if row else 0) - max_rows
            if excess > 0:
                cursor = await self._db.execute(
                    "DELETE FROM ward_room_reads WHERE rowid IN "
                    "(SELECT rowid FROM ward_room_reads ORDER BY at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        if deleted > 0:
            await self._db.commit()
            logger.info("CognitiveJournal pruned: %d entries removed", deleted)

        return deleted

    async def record(
        self,
        *,
        entry_id: str,
        timestamp: float,
        agent_id: str,
        agent_type: str = "",
        tier: str = "standard",
        model: str = "",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        latency_ms: float = 0.0,
        intent: str = "",
        success: bool = True,
        cached: bool = False,
        request_id: str = "",
        prompt_hash: str = "",
        response_length: int = 0,
        intent_id: str = "",
        dag_node_id: str = "",
        response_hash: str = "",
        procedure_id: str = "",  # AD-534: procedure ID if this was a replay
        correlation_id: str = "",  # AD-492: cognitive cycle correlation ID
        level: str = "",  # AD-700b: diagnostic level tag ("L1".."L5"), empty for non-diagnostic intents
        level_rank: int = 0,  # AD-700b: ordinal 1..5; 0 for non-diagnostic intents
        token_source: str = "",  # BF-901: "measured", "estimated" or "" (nothing accounted for)
    ) -> None:
        """Append a journal entry. Fire-and-forget — never raises."""
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO journal
                   (id, timestamp, agent_id, agent_type, tier, model,
                    prompt_tokens, completion_tokens, total_tokens,
                    latency_ms, intent, success, cached, request_id,
                    prompt_hash, response_length,
                    intent_id, dag_node_id, response_hash, procedure_id,
                    correlation_id, level, level_rank, token_source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry_id, timestamp, agent_id, agent_type, tier, model,
                    prompt_tokens, completion_tokens, total_tokens,
                    latency_ms, intent, 1 if success else 0,
                    1 if cached else 0, request_id,
                    prompt_hash, response_length,
                    intent_id, dag_node_id, response_hash, procedure_id,
                    correlation_id, level, level_rank, token_source,
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("Journal record failed", exc_info=True)

    async def record_chain_trace(self, trace: Any) -> None:
        """AD-658: Append a chain-step trace row. Fire-and-forget — never raises.

        Accepts a ChainExecutionTrace (or any object with the same field set
        accessible via attribute lookup). Conflicts on (chain_id, step_index)
        are silently dropped via INSERT OR IGNORE — chain steps are write-once.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO chain_traces
                   (chain_id, step_index, step_name, sub_task_type, tier,
                    chain_source, agent_id, agent_type, intent, intent_id,
                    started_at, duration_ms, tokens_used,
                    prompt_tokens, completion_tokens, token_source,
                    success, error_truncated,
                    context_keys_declared, context_keys_passed, context_filter_applied,
                    communication_context, chain_trust_band, trust_score,
                    boot_camp_active, from_captain, is_dm)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    trace.chain_id, trace.step_index, trace.step_name,
                    trace.sub_task_type, trace.tier, trace.chain_source,
                    trace.agent_id, trace.agent_type, trace.intent, trace.intent_id,
                    trace.started_at, trace.duration_ms, trace.tokens_used,
                    # AD-658a: defensive getattr — tolerates pre-AD-658a trace objects
                    # produced by external test fixtures or stub journals.
                    getattr(trace, "prompt_tokens", 0),
                    getattr(trace, "completion_tokens", 0),
                    # BF-901: the same tolerance for objects that pre-date the source field.
                    getattr(trace, "token_source", ""),
                    1 if trace.success else 0, trace.error_truncated,
                    trace.context_keys_declared, trace.context_keys_passed,
                    1 if trace.context_filter_applied else 0,
                    trace.communication_context, trace.chain_trust_band,
                    trace.trust_score,
                    1 if trace.boot_camp_active else 0,
                    1 if trace.from_captain else 0,
                    1 if trace.is_dm else 0,
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("Chain trace record failed", exc_info=True)

    async def record_cycle_cause(
        self,
        *,
        cycle_id: str,
        agent_id: str,
        agent_type: str,
        cause: Any,
        started_at: float,
        ended_at: float,
        outcome: str,
    ) -> None:
        """AD-1393 S1a (#1973): the row of one finished cognitive cycle: why it ran, when, and what it returned.

        ``cause`` is a ``cycle_cause.CycleCause`` or any object with its fields (this module imports nothing from
        that one). ``cycle_id`` is the AD-492 id the cycle's journal rows carry as ``correlation_id``, so its token cost
        is a join. A second row for the same cycle is ignored; the first is kept. Raises no Exception (logged at DEBUG).
        A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may still leave the row.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO cycle_causes
                   (cycle_id, agent_id, agent_type, cause, sub_kind, intent, intent_id,
                    trigger_thread_id, trigger_post_id, trigger_author_id, duty_id,
                    intent_created_at, started_at, ended_at, outcome)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cycle_id, agent_id, agent_type, cause.cause, cause.sub_kind, cause.intent, cause.intent_id,
                    cause.trigger_thread_id, cause.trigger_post_id, cause.trigger_author_id, cause.duty_id,
                    cause.intent_created_at, started_at, ended_at, outcome,
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1a: cycle cause record failed", exc_info=True)

    async def record_cycle_post(self, post: Any) -> None:
        """AD-1393 S1b (#1973): the row of one Ward Room post or thread and the id bound where it was made.

        ``post`` is a ``cycle_posts.CyclePost`` or any object with its fields (this module imports nothing from that
        one). A second row for the same post (a redelivered event) is ignored; the first is kept. Raises no Exception
        (logged at DEBUG). A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may
        still leave the row, which is true of the post.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO cycle_posts
                   (post_id, kind, cycle_id, thread_id, parent_id, author_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (post.post_id, post.kind, post.cycle_id, post.thread_id, post.parent_id, post.author_id, post.created_at),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1b: cycle post record failed", exc_info=True)

    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        """AD-1393 S3a (#1973): append the shadow attention policy's buffered rows, in order; returns how many were
        written.

        Each row is a dict holding the table's 15 columns (``crew_attention_policy.shadow_row``). AD-1393 S3c: the rows
        go in chunks of ``SHADOW_ROWS_PER_STATEMENT``, each one INSERT statement and then a commit, and the return
        counts the rows of the chunks whose INSERT and commit both returned. The first chunk that raises an Exception
        ends the write (logged at DEBUG); later chunks are not tried. This method issues no ROLLBACK and no SAVEPOINT:
        other writers share the connection's transaction. SQLite backs out the rows of a statement that fails (its
        ABORT conflict algorithm; after SQLITE_FULL, SQLITE_IOERR, SQLITE_BUSY or SQLITE_NOMEM it may roll back the
        whole transaction instead), so a chunk whose INSERT raised leaves none of its rows behind. A chunk whose commit
        raised leaves its rows in the pending transaction, where a later commit by another writer may publish them,
        uncounted. A cancellation is not caught; an INSERT already queued on aiosqlite's thread may still run. Returns
        0 without a started journal or without rows.
        """
        if not self._db or not rows:
            return 0
        head = "INSERT INTO crew_attention_shadow (" + ", ".join(_SHADOW_WRITE_COLUMNS) + ") VALUES "
        written = 0
        for first in range(0, len(rows), SHADOW_ROWS_PER_STATEMENT):
            chunk = rows[first:first + SHADOW_ROWS_PER_STATEMENT]
            try:
                values = [row[column] for row in chunk for column in _SHADOW_WRITE_COLUMNS]
                await self._db.execute(head + ", ".join([_SHADOW_ROW_PLACEHOLDERS] * len(chunk)), values)
                await self._db.commit()
            except Exception:
                logger.debug(
                    "AD-1393 S3c: crew attention shadow record failed after %d of %d rows", written, len(rows),
                    exc_info=True,
                )
                return written
            written += len(chunk)
        return written

    async def record_ward_room_reads(self, rows: list[dict[str, Any]]) -> int:
        """AD-1438 (#2311): append one think's read counts in one statement; returns how many rows were confirmed (0
        without a started journal or its table, without rows, or when the write raised, which is logged at DEBUG).
        What a write that raised can still leave: ``perception_receipts``."""
        if not self._db or not self._has_ward_room_reads or not rows:
            return 0
        columns: tuple[str, ...] = _WARD_ROOM_READ_COLUMNS
        if self._has_receipt_columns and any(_RECEIPT_DEFAULTS.keys() & row.keys() for row in rows):
            columns += tuple(_RECEIPT_DEFAULTS)  # AD-1454: at least one of the rows belongs to a receipt
            rows = [{**_RECEIPT_DEFAULTS, **row} for row in rows]
        one_row = "(" + ", ".join("?" * len(columns)) + ")"
        head = "INSERT INTO ward_room_reads (" + ", ".join(columns) + ") VALUES "
        try:
            values = [row[column] for row in rows for column in columns]
            await self._db.execute(head + ", ".join([one_row] * len(rows)), values)
            await self._db.commit()
        except Exception:
            logger.debug("AD-1438: the write of the Ward Room read counts was not confirmed", exc_info=True)
            return 0
        return len(rows)

    async def record_perception_receipts(self, rows: list[dict[str, Any]]) -> int:
        """AD-1454 (#2325): append one think's receipt, a row for each source, in one statement; returns how many rows
        were confirmed. As ``record_ward_room_reads``, and 0 when the table does not have the columns of a receipt."""
        return await self.record_ward_room_reads(rows) if self._has_receipt_columns else 0

    async def get_perception_rows(
        self, since: float, until: float, *, agent_id: str = "", limit: int = 200,
    ) -> list[dict[str, Any]] | None:
        """AD-1454 (#2325): the rows of ward_room_reads of ``since`` to ``until``, the newest first.

        A reply check (AD-1458) is no receipt and is left out here; it shares the table's retention and row cap.

        The rows of one receipt share ``agent_id`` and ``read_at``. A row without a channel is one source, and a row with
        one is a Ward Room channel, from the counter (AD-1438). A row whose ``read_at`` is None belongs to no receipt: a
        think that was skipped, or that ended while receipts were off, or a correction. ``agent_id`` "" means every agent.
        ``limit`` counts rows, so the last receipt can be cut. None without a started journal, without the columns of a
        receipt, or when the SELECT raises (logged at DEBUG).
        """
        if not self._db or not self._has_receipt_columns:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, agent_id, cycle_id, outcome, source, channel_id, read_at, read_up_to, read_failed, items,
                          shown, left_out, at_limit, label, pushed, missed, recovered
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND (? = '' OR agent_id = ?) AND source != 'reply'
                   ORDER BY at DESC, rowid ASC
                   LIMIT ?""",
                (since, until, agent_id, agent_id, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1454: the perception receipts query failed; they are given as unavailable", exc_info=True)
            return None

    async def get_ward_room_read_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
        """AD-1438 (#2311): the read counts of ``since`` to ``until`` summed per agent and channel.

        ``recovered`` counts misses of this window only, because a correction has the time of its miss.
        ``missed_no_think`` is the part of ``missed`` from thinks that were skipped or failed, before any correction.
        None without a started journal or when the SELECT raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT agent_id, channel_id, SUM(items) AS items, SUM(shown) AS shown, SUM(left_out) AS left_out,
                          SUM(pushed) AS pushed, SUM(missed) AS missed, SUM(recovered) AS recovered,
                          SUM(CASE WHEN outcome = 'thought' THEN 0 ELSE missed END) AS missed_no_think
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND channel_id != ''
                   GROUP BY agent_id, channel_id
                   ORDER BY agent_id, channel_id""",
                (since, until),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1438: the Ward Room read totals query failed", exc_info=True)
            return None

    async def record_reply_check(
        self, *, at: float, agent_id: str, cycle_id: str, outcome: str, newer: int, read_at: float | None,
    ) -> bool:
        """AD-1458 (#2316): keep one reply check as a row of ward_room_reads; True when its commit returned.

        False says that the row is not confirmed: after a failed commit a later write can still keep it. ``items`` is the
        number of newer posts and ``read_at`` when the reply's context was read. The row holds no text and no id of a
        thread. It shares the table's retention and row cap with the other rows, the oldest first (AD-1438).
        """
        return await self.record_perception_receipts([{
            "at": at, "agent_id": agent_id, "channel_id": "", "outcome": outcome, "items": newer, "shown": 0,
            "left_out": 0, "pushed": 0, "missed": 0, "recovered": 0,
            "source": _REPLY_CHECK, "cycle_id": cycle_id, "read_at": read_at,
        }]) == 1

    async def get_reply_check_totals(self, since: float, until: float) -> list[dict[str, Any]] | None:
        """AD-1458 (#2316): the reply checks of ``since`` to ``until`` that are still held, a row for each outcome.

        ``replies`` (checked before the attempt to post, so a refused one is in it), ``newer_posts``, and the mean and the
        longest time from the read of the context to the check, in seconds (None where no time was noted). None without a
        started journal, without the columns of a receipt, or when the SELECT raises (logged at DEBUG).
        """
        if not self._db or not self._has_receipt_columns:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT outcome, COUNT(*) AS replies, SUM(items) AS newer_posts,
                          AVG(at - read_at) AS mean_seconds, MAX(at - read_at) AS longest_seconds
                   FROM ward_room_reads
                   WHERE at >= ? AND at < ? AND source = 'reply'
                   GROUP BY outcome
                   ORDER BY outcome""",
                (since, until),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1458: the reply checks query failed; they are given as unavailable", exc_info=True)
            return None

    async def get_recent_chain_traces(
        self,
        *,
        limit: int = 50,
        agent_id: str | None = None,
        since: float | None = None,
    ) -> list[dict[str, Any]]:
        """AD-658: Return recent chain-step traces, most recent first.

        Args:
            limit: Max rows (capped by caller; default 50).
            agent_id: Optional filter by agent.
            since: Optional Unix-timestamp lower bound on started_at.
        """
        if not self._db:
            return []
        try:
            clauses: list[str] = []
            params: list[Any] = []
            if agent_id is not None:
                clauses.append("agent_id = ?")
                params.append(agent_id)
            if since is not None:
                clauses.append("started_at >= ?")
                params.append(since)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            params.append(limit)
            cursor = await self._db.execute(
                f"SELECT * FROM chain_traces {where} ORDER BY started_at DESC LIMIT ?",
                params,
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception:
            logger.debug("Chain trace query failed", exc_info=True)
            return []

    async def record_optimization_proposal(self, proposal: Any) -> None:
        """AD-659b: Persist or update a single OptimizationProposal.

        Uses INSERT OR REPLACE keyed on `proposal_id` so the same call site
        handles initial creation and post-decide / post-apply / post-revert
        updates. Fire-and-forget — never raises.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR REPLACE INTO optimization_proposals
                   (proposal_id, detector_name, target_parameter,
                    current_value_json, proposed_value_json,
                    rationale, supporting_metric, risk_level, created_at,
                    decision, decided_at, decided_by,
                    applied, applied_at, applied_by, pre_apply_value_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    proposal.proposal_id,
                    proposal.detector_name,
                    proposal.target_parameter,
                    json.dumps(proposal.current_value),
                    json.dumps(proposal.proposed_value),
                    proposal.rationale,
                    proposal.supporting_metric,
                    proposal.risk_level,
                    proposal.created_at,
                    proposal.decision,
                    proposal.decided_at,
                    proposal.decided_by,
                    1 if proposal.applied else 0,
                    proposal.applied_at,
                    proposal.applied_by,
                    json.dumps(proposal.pre_apply_value),
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-659b: optimization proposal record failed", exc_info=True)

    async def get_pending_optimization_proposals(
        self, *, detector_name: str | None = None,
        target_parameter: str | None = None,
    ) -> list[dict[str, Any]]:
        """AD-659b: Return undecided (decision IS NULL) proposals, oldest-first.

        Optional dedup-key filter for `(detector_name, target_parameter)` lookups.
        """
        if not self._db:
            return []
        try:
            clauses = ["decision IS NULL"]
            params: list[Any] = []
            if detector_name is not None:
                clauses.append("detector_name = ?")
                params.append(detector_name)
            if target_parameter is not None:
                clauses.append("target_parameter = ?")
                params.append(target_parameter)
            where = "WHERE " + " AND ".join(clauses)
            cursor = await self._db.execute(
                f"SELECT * FROM optimization_proposals {where} ORDER BY created_at ASC",
                params,
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception:
            logger.debug("AD-659b: pending proposals query failed", exc_info=True)
            return []

    async def get_optimization_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        """AD-659b: Fetch a single proposal by id."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                "SELECT * FROM optimization_proposals WHERE proposal_id = ?",
                (proposal_id,),
            )
            row = await cursor.fetchone()
            return dict(row) if row else None
        except Exception:
            logger.debug("AD-659b: proposal fetch failed", exc_info=True)
            return None

    async def record_optimization_decision(
        self,
        *,
        proposal_id: str,
        decided_at: float,
        decision: str,
        baseline_success_rate: float | None = None,
        post_success_rate: float | None = None,
        drop_amount: float | None = None,
        sample_count_baseline: int = 0,
        sample_count_post: int = 0,
        auto_revert_attempted: bool = False,
        auto_revert_succeeded: bool = False,
        detail: str = "",
    ) -> None:
        """AD-659c: Persist a single OptimizationCounselor watchdog decision.

        INSERT-only (no upsert). Each watchdog observation is a new row.
        Fire-and-forget — never raises.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT INTO optimization_decisions
                   (proposal_id, decided_at, decision,
                    baseline_success_rate, post_success_rate, drop_amount,
                    sample_count_baseline, sample_count_post,
                    auto_revert_attempted, auto_revert_succeeded, detail)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    proposal_id,
                    decided_at,
                    decision,
                    baseline_success_rate,
                    post_success_rate,
                    drop_amount,
                    sample_count_baseline,
                    sample_count_post,
                    1 if auto_revert_attempted else 0,
                    1 if auto_revert_succeeded else 0,
                    detail,
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-659c: optimization decision record failed", exc_info=True)

    async def get_recent_optimization_decisions(
        self,
        *,
        limit: int = 50,
        proposal_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """AD-659c: Return recent watchdog decisions, newest-first.

        Optional `proposal_id` filter for per-proposal audit lookups.
        """
        if not self._db:
            return []
        try:
            if proposal_id is not None:
                cursor = await self._db.execute(
                    "SELECT * FROM optimization_decisions "
                    "WHERE proposal_id = ? ORDER BY decided_at DESC LIMIT ?",
                    (proposal_id, limit),
                )
            else:
                cursor = await self._db.execute(
                    "SELECT * FROM optimization_decisions "
                    "ORDER BY decided_at DESC LIMIT ?",
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception:
            logger.debug("AD-659c: optimization decisions query failed", exc_info=True)
            return []

    async def record_causal_template(self, template: Any) -> None:
        """AD-660: Persist a CausalReasoningTemplate. Fire-and-forget — never raises.

        Accepts any object exposing the CausalReasoningTemplate field set
        via attribute lookup. List fields are JSON-serialized; triggered_at
        is stored as Unix-epoch float (datetime.timestamp()). Conflict on
        template_id is silently dropped via INSERT OR IGNORE.
        """
        if not self._db:
            return
        try:
            triggered_ts = template.triggered_at.timestamp()
            await self._db.execute(
                """INSERT OR IGNORE INTO causal_templates
                   (template_id, agent_id, triggered_at, trigger_summary,
                    what_changed, confounded_variables, testable_hypotheses,
                    diagnostic_actions, confidence, source_event_ref,
                    ranked_hypotheses_json, recommended_actions_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    template.template_id,
                    template.agent_id,
                    triggered_ts,
                    template.trigger_summary,
                    json.dumps(template.what_changed),
                    json.dumps(template.confounded_variables),
                    json.dumps(template.testable_hypotheses),
                    json.dumps(template.diagnostic_actions),
                    float(template.confidence),
                    template.source_event_ref,
                    json.dumps(getattr(template, "ranked_hypotheses", []) or []),
                    json.dumps(getattr(template, "recommended_actions", []) or []),
                ),
            )
            await self._db.commit()
        except Exception:
            logger.debug("Causal template record failed", exc_info=True)

    async def get_recent_causal_templates(
        self,
        *,
        limit: int = 50,
        agent_id: str | None = None,
        since: float | None = None,
    ) -> list[dict[str, Any]]:
        """AD-660: Return recent causal templates, most recent first.

        Args:
            limit: Max rows.
            agent_id: Optional filter by agent.
            since: Optional Unix-timestamp lower bound on triggered_at.

        List fields are returned JSON-decoded back to list[str].
        """
        if not self._db:
            return []
        try:
            clauses: list[str] = []
            params: list[Any] = []
            if agent_id is not None:
                clauses.append("agent_id = ?")
                params.append(agent_id)
            if since is not None:
                clauses.append("triggered_at >= ?")
                params.append(since)
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            params.append(limit)
            cursor = await self._db.execute(
                f"SELECT * FROM causal_templates {where} ORDER BY triggered_at DESC LIMIT ?",
                params,
            )
            rows = await cursor.fetchall()
            out: list[dict[str, Any]] = []
            for row in rows:
                d = dict(row)
                for key in (
                    "what_changed", "confounded_variables",
                    "testable_hypotheses", "diagnostic_actions",
                ):
                    raw = d.get(key, "[]")
                    try:
                        d[key] = json.loads(raw) if isinstance(raw, str) else []
                    except (ValueError, TypeError):
                        d[key] = []
                # AD-660b: decode list-of-dict columns (default to empty list)
                for json_col, dest_key in (
                    ("ranked_hypotheses_json", "ranked_hypotheses"),
                    ("recommended_actions_json", "recommended_actions"),
                ):
                    raw = d.pop(json_col, None) if json_col in d else None
                    if not isinstance(raw, str):
                        d[dest_key] = []
                        continue
                    try:
                        decoded = json.loads(raw)
                        d[dest_key] = decoded if isinstance(decoded, list) else []
                    except (ValueError, TypeError):
                        d[dest_key] = []
                out.append(d)
            return out
        except Exception:
            logger.debug("Causal template query failed", exc_info=True)
            return []

    async def get_reasoning_chain(
        self, agent_id: str, *, limit: int = 20,
        since: float | None = None, until: float | None = None,
    ) -> list[dict[str, Any]]:
        """Return recent journal entries for an agent, most recent first.

        Args:
            agent_id: Agent to query.
            limit: Max entries to return.
            since: Unix timestamp — only entries after this time.
            until: Unix timestamp — only entries before this time.
        """
        if not self._db:
            return []
        try:
            clauses = ["agent_id = ?"]
            params: list[Any] = [agent_id]
            if since is not None:
                clauses.append("timestamp >= ?")
                params.append(since)
            if until is not None:
                clauses.append("timestamp <= ?")
                params.append(until)
            where = " AND ".join(clauses)
            params.append(limit)
            cursor = await self._db.execute(
                f"SELECT * FROM journal WHERE {where} ORDER BY timestamp DESC LIMIT ?",
                params,
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception:
            logger.debug("Journal query failed", exc_info=True)
            return []

    async def recent_for_agent(
        self,
        agent_id: str,
        *,
        limit: int = 20,
        since: float | None = None,
        until: float | None = None,
    ) -> list[dict[str, Any]]:
        """AD-573e-i: recency-ordered per-agent recall.

        Thin alias over ``get_reasoning_chain`` with explicit naming for
        callers that want a recall-style API rather than the legacy
        ``reasoning_chain`` name. Returns most-recent-first.
        """
        return await self.get_reasoning_chain(
            agent_id, limit=limit, since=since, until=until,
        )

    async def get_token_usage(
        self, agent_id: str | None = None
    ) -> dict[str, Any]:
        """Token usage summary. If agent_id is None, returns ship-wide totals."""
        if not self._db:
            return {"total_tokens": 0, "total_calls": 0}
        try:
            if agent_id:
                cursor = await self._db.execute(
                    """SELECT COUNT(*) as calls,
                              SUM(total_tokens) as tokens,
                              SUM(prompt_tokens) as prompt_tok,
                              SUM(completion_tokens) as comp_tok,
                              AVG(latency_ms) as avg_latency
                       FROM journal WHERE agent_id = ? AND cached = 0""",
                    (agent_id,),
                )
            else:
                cursor = await self._db.execute(
                    """SELECT COUNT(*) as calls,
                              SUM(total_tokens) as tokens,
                              SUM(prompt_tokens) as prompt_tok,
                              SUM(completion_tokens) as comp_tok,
                              AVG(latency_ms) as avg_latency
                       FROM journal WHERE cached = 0""",
                )
            row = await cursor.fetchone()
            if row:
                return {
                    "total_calls": row["calls"] or 0,
                    "total_tokens": row["tokens"] or 0,
                    "prompt_tokens": row["prompt_tok"] or 0,
                    "completion_tokens": row["comp_tok"] or 0,
                    "avg_latency_ms": round(row["avg_latency"] or 0, 1),
                }
            return {"total_tokens": 0, "total_calls": 0}
        except Exception:
            logger.debug("Journal token query failed", exc_info=True)
            return {"total_tokens": 0, "total_calls": 0}

    async def get_token_usage_since(
        self, agent_id: str, since_timestamp: float
    ) -> int:
        """AD-617b: Get total tokens used by an agent since a given timestamp.

        Returns total_tokens (int). Used for hourly budget enforcement.
        Returns 0 on error (fail-open for queries, fail-closed for enforcement
        happens at the caller).
        """
        if not self._db:
            return 0
        try:
            cursor = await self._db.execute(
                """SELECT COALESCE(SUM(total_tokens), 0) as tokens
                   FROM journal
                   WHERE agent_id = ? AND timestamp >= ? AND cached = 0""",
                (agent_id, since_timestamp),
            )
            row = await cursor.fetchone()
            return int(row["tokens"]) if row else 0
        except Exception:
            logger.debug("Journal hourly query failed", exc_info=True)
            return 0

    async def get_token_usage_by(
        self, group_by: str = "model", agent_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Token usage grouped by a column (model, tier, agent_id, intent).

        Returns a list of dicts with the group key plus token/call stats.
        """
        if not self._db:
            return []
        # Whitelist allowed group columns to prevent SQL injection
        allowed = {"model", "tier", "agent_id", "agent_type", "intent"}
        if group_by not in allowed:
            return []
        try:
            where = "WHERE cached = 0"
            params: list[Any] = []
            if agent_id:
                where += " AND agent_id = ?"
                params.append(agent_id)
            cursor = await self._db.execute(
                f"""SELECT {group_by} as group_key,
                           COUNT(*) as calls,
                           SUM(total_tokens) as tokens,
                           SUM(prompt_tokens) as prompt_tok,
                           SUM(completion_tokens) as comp_tok,
                           AVG(latency_ms) as avg_latency
                    FROM journal {where}
                    GROUP BY {group_by}
                    ORDER BY tokens DESC""",
                params,
            )
            rows = await cursor.fetchall()
            return [
                {
                    group_by: row["group_key"],
                    "total_calls": row["calls"] or 0,
                    "total_tokens": row["tokens"] or 0,
                    "prompt_tokens": row["prompt_tok"] or 0,
                    "completion_tokens": row["comp_tok"] or 0,
                    "avg_latency_ms": round(row["avg_latency"] or 0, 1),
                }
                for row in rows
            ]
        except Exception:
            logger.debug("Journal grouped query failed", exc_info=True)
            return []

    async def get_crew_attention_counts(self, since: float, until: float) -> dict[str, Any] | None:
        """AD-1393 S2a (#1973): grouped counts of the window ``[since, until)`` for the crew attention metrics.

        Four SELECT statements on this journal's connection; ``crew_attention_metrics`` turns the result into the report.

        * ``tokens``: uncached journal rows with ``timestamp`` in the window, by ``agent_id`` and class. The class is
          the cause of the cycle whose id the row carries as ``correlation_id`` (whenever that cycle started);
          ``untagged`` when the id has no ``cycle_causes`` row; ``unbound`` when the id is "". Columns ``agent_id``,
          ``agent_type`` (the group's greatest), ``cls``, ``calls``, ``tokens``, ``estimated_tokens`` (BF-901 rows
          marked ``estimated``) and ``chains`` (distinct non-empty ids).
        * ``cycles``: ``cycle_causes`` rows with ``started_at`` in the window, by ``agent_id``, ``cause`` and
          ``sub_kind``.
        * ``posts``: ``cycle_posts`` rows with ``created_at`` in the window, by ``thread_id`` and class: the cause of
          the cycle whose id the row holds when that cycle's agent is the post's author; ``not_author`` when it is
          another agent's cycle; ``untagged`` and ``unbound`` as above. ``with_trigger`` counts the group's posts made
          by their own agent's cycle whose row names a trigger post.
        * ``held_since``: the oldest ``timestamp``, ``started_at`` and ``created_at`` each table holds (None when empty).

        Returns None without a started journal, and None (logged at DEBUG) when a statement raises an Exception.
        Ids, classes, times and counts only: no text of a post, a prompt or a reply.
        """
        if not self._db:
            return None
        window = (since, until)
        try:
            cursor = await self._db.execute(
                """SELECT j.agent_id AS agent_id, MAX(j.agent_type) AS agent_type,
                          CASE WHEN j.correlation_id = '' THEN 'unbound'
                               WHEN c.cycle_id IS NULL THEN 'untagged'
                               ELSE c.cause END AS cls,
                          COUNT(*) AS calls,
                          COALESCE(SUM(j.total_tokens), 0) AS tokens,
                          COALESCE(SUM(CASE WHEN j.token_source = 'estimated' THEN j.total_tokens ELSE 0 END), 0)
                              AS estimated_tokens,
                          COUNT(DISTINCT NULLIF(j.correlation_id, '')) AS chains
                   FROM journal j LEFT JOIN cycle_causes c ON c.cycle_id = j.correlation_id
                   WHERE j.timestamp >= ? AND j.timestamp < ? AND j.cached = 0
                   GROUP BY j.agent_id, cls""",
                window,
            )
            tokens = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT agent_id, cause, sub_kind, COUNT(*) AS cycles
                   FROM cycle_causes
                   WHERE started_at >= ? AND started_at < ?
                   GROUP BY agent_id, cause, sub_kind""",
                window,
            )
            cycles = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT p.thread_id AS thread_id,
                          CASE WHEN p.cycle_id = '' THEN 'unbound'
                               WHEN c.cycle_id IS NULL THEN 'untagged'
                               WHEN c.agent_id != p.author_id THEN 'not_author'
                               ELSE c.cause END AS cls,
                          COUNT(*) AS posts,
                          COALESCE(SUM(CASE WHEN c.agent_id = p.author_id AND c.trigger_post_id != ''
                                            THEN 1 ELSE 0 END), 0) AS with_trigger
                   FROM cycle_posts p LEFT JOIN cycle_causes c ON c.cycle_id = p.cycle_id
                   WHERE p.created_at >= ? AND p.created_at < ?
                   GROUP BY p.thread_id, cls""",
                window,
            )
            posts = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT (SELECT MIN(timestamp) FROM journal) AS journal,
                          (SELECT MIN(started_at) FROM cycle_causes) AS cycle_causes,
                          (SELECT MIN(created_at) FROM cycle_posts) AS cycle_posts"""
            )
            held_since = dict(await cursor.fetchone())
        except Exception:
            logger.debug("AD-1393 S2a: crew attention counts query failed", exc_info=True)
            return None
        return {"tokens": tokens, "cycles": cycles, "posts": posts, "held_since": held_since}

    async def get_conversation_counts(self, since: float, until: float, *, limit: int) -> dict[str, Any] | None:
        """AD-1393 S2b (#1973): what this journal recorded for the window ``[since, until)``, for the crew attention metrics.

        * ``recorded_by_day``: ``cycle_posts`` rows whose ``created_at`` is in the window, by UTC day number
          (``created_at`` // 86400) and ``kind``. That ``created_at`` is the stamp of the post-created or thread-created
          event, taken after the Ward Room's commit (``cycle_posts.cycle_post_row``), not the Ward Room's own.
        * ``dm_cycles``: up to ``limit`` ``cycle_causes`` rows of cause ``priority`` and sub-kind ``dm`` (the class
          ``cycle_cause.classify_cause`` gives a ``direct_message`` intent) started in the window, oldest first.

        Two SELECT statements on this journal's connection. Returns None without a started journal, and None (logged at
        DEBUG) when a statement raises an Exception. Times and counts only.
        """
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT CAST(created_at / 86400 AS INTEGER) AS day, kind, COUNT(*) AS count
                   FROM cycle_posts
                   WHERE created_at >= ? AND created_at < ?
                   GROUP BY day, kind""",
                (since, until),
            )
            recorded_by_day = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT started_at, ended_at, intent_created_at
                   FROM cycle_causes
                   WHERE cause = 'priority' AND sub_kind = 'dm' AND started_at >= ? AND started_at < ?
                   ORDER BY started_at
                   LIMIT ?""",
                (since, until, limit),
            )
            dm_cycles = [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1393 S2b: conversation counts query failed", exc_info=True)
            return None
        return {"recorded_by_day": recorded_by_day, "dm_cycles": dm_cycles}

    async def get_decision_points(
        self,
        agent_id: str | None = None,
        *,
        min_latency_ms: float | None = None,
        failures_only: bool = False,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Find notable decision points — high-latency or failed LLM calls.

        Useful for diagnosing slow agents or finding patterns in failures.
        """
        if not self._db:
            return []
        try:
            clauses: list[str] = []
            params: list[Any] = []
            if agent_id:
                clauses.append("agent_id = ?")
                params.append(agent_id)
            if min_latency_ms is not None:
                clauses.append("latency_ms >= ?")
                params.append(min_latency_ms)
            if failures_only:
                clauses.append("success = 0")
            where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
            params.append(limit)
            cursor = await self._db.execute(
                f"""SELECT * FROM journal {where}
                    ORDER BY latency_ms DESC
                    LIMIT ?""",
                params,
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]
        except Exception:
            logger.debug("Journal decision points query failed", exc_info=True)
            return []

    async def get_crew_attention_shadow_rows(
        self, until: float, *, limit: int,
    ) -> list[dict[str, Any]] | None:
        """AD-1393 S3b (#1973): the newest ``limit`` ``crew_attention_shadow`` rows by ``at`` (ties by write order) with
        ``at`` before ``until``, of any age the journal keeps. AD-1393 S3c: returned in write order (rowid), each with
        its ``run_id``. One SELECT; None without a started journal or when it raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                          duty_id, decision, reason, cost_tokens, params, run_id
                   FROM (SELECT rowid AS seq, * FROM crew_attention_shadow
                         WHERE at < ?
                         ORDER BY at DESC, rowid DESC
                         LIMIT ?)
                   ORDER BY seq""",
                (until, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1393 S3b: crew attention shadow rows query failed", exc_info=True)
            return None

    async def get_crew_attention_cycle_rows(
        self, until: float, *, limit: int,
    ) -> list[dict[str, Any]] | None:
        """AD-1393 S3b (#1973): the newest ``limit`` ``cycle_causes`` rows with ``started_at`` before ``until``, of any age
        the journal keeps, returned oldest first (ties by cycle id), each with ``tokens``: the uncached ``total_tokens``
        of the journal rows carrying its id. One SELECT; None without a started journal or when it raises (logged at
        DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT c.cycle_id, c.agent_id, c.cause, c.sub_kind, c.intent_id, c.trigger_thread_id,
                          c.trigger_post_id, c.trigger_author_id, c.duty_id, c.started_at,
                          COALESCE((SELECT SUM(j.total_tokens) FROM journal j
                                    WHERE j.correlation_id = c.cycle_id AND j.cached = 0), 0) AS tokens
                   FROM cycle_causes c
                   WHERE c.started_at < ?
                   ORDER BY c.started_at DESC, c.cycle_id DESC
                   LIMIT ?""",
                (until, limit),
            )
            return [dict(row) for row in reversed(await cursor.fetchall())]
        except Exception:
            logger.debug("AD-1393 S3b: crew attention cycle rows query failed", exc_info=True)
            return None

    async def get_multi_turn_activity_counts(
        self, since: float, until: float, *, limit: int,
    ) -> dict[str, Any] | None:
        """AD-1393 S3b (#1973): the window's self-initiated multi-turn activities, v1 (games and conversations).

        * ``games``: up to ``limit`` threads named by ``free``/``game`` cycles started in ``[since, until)``, by first
          move: moves and distinct players.
        * ``conversations``: up to ``limit`` threads created in the window whose opening ``cycle_posts`` row was made by
          its author's own ``free`` cycle, oldest first, each with ``replies`` (posts by another author made by that
          author's own cycle), ``dm_replies`` (those made by a ``priority``/``crew_dm`` cycle) and ``returns`` (posts by
          the opener after the first such reply). Each opening's first reply is found once, in the CTE, so the work
          grows with the posts of each thread, not with their square.

        Two SELECT statements; None without a started journal or when one raises (logged at DEBUG). Ids, times and
        counts only.
        """
        if not self._db:
            return None
        crew_reply = (
            "FROM cycle_posts r JOIN cycle_causes rc ON rc.cycle_id = r.cycle_id AND rc.agent_id = r.author_id "
            "WHERE r.thread_id = o.thread_id AND r.kind = 'post' AND r.author_id != o.author_id"
        )
        try:
            cursor = await self._db.execute(
                """SELECT trigger_thread_id AS thread_id, COUNT(*) AS moves, COUNT(DISTINCT agent_id) AS players
                   FROM cycle_causes
                   WHERE cause = 'free' AND sub_kind = 'game' AND trigger_thread_id != ''
                     AND started_at >= ? AND started_at < ?
                   GROUP BY trigger_thread_id
                   ORDER BY MIN(started_at)
                   LIMIT ?""",
                (since, until, limit),
            )
            games = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                f"""WITH opened AS (
                        SELECT o.thread_id AS thread_id, o.author_id AS author_id, o.created_at AS created_at,
                               (SELECT COUNT(*) {crew_reply}) AS replies,
                               (SELECT COUNT(*) {crew_reply} AND rc.sub_kind = 'crew_dm') AS dm_replies,
                               (SELECT MIN(r.created_at) {crew_reply}) AS first_reply
                        FROM cycle_posts o JOIN cycle_causes c ON c.cycle_id = o.cycle_id AND c.agent_id = o.author_id
                        WHERE o.kind = 'thread' AND c.cause = 'free' AND o.created_at >= ? AND o.created_at < ?
                        ORDER BY o.created_at
                        LIMIT ?)
                    SELECT thread_id, created_at, replies, dm_replies,
                           (SELECT COUNT(*) FROM cycle_posts b
                             WHERE b.thread_id = opened.thread_id AND b.kind = 'post' AND b.author_id = opened.author_id
                               AND b.created_at > opened.first_reply) AS returns
                    FROM opened
                    ORDER BY created_at""",
                (since, until, limit),
            )
            conversations = [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1393 S3b: multi-turn activity query failed", exc_info=True)
            return None
        return {"games": games, "conversations": conversations}

    async def get_stats(self) -> dict[str, Any]:
        """Overall journal statistics."""
        if not self._db:
            return {"total_entries": 0}
        try:
            cursor = await self._db.execute("SELECT COUNT(*) FROM journal")
            row = await cursor.fetchone()
            total = row[0] if row else 0

            cursor = await self._db.execute(
                """SELECT agent_type, COUNT(*) as cnt
                   FROM journal GROUP BY agent_type
                   ORDER BY cnt DESC LIMIT 10"""
            )
            by_type = {r["agent_type"]: r["cnt"] for r in await cursor.fetchall()}

            cursor = await self._db.execute(
                """SELECT intent, COUNT(*) as cnt
                   FROM journal GROUP BY intent
                   ORDER BY cnt DESC LIMIT 10"""
            )
            by_intent = {r["intent"]: r["cnt"] for r in await cursor.fetchall()}

            return {
                "total_entries": total,
                "by_agent_type": by_type,
                "by_intent": by_intent,
            }
        except Exception:
            logger.debug("Journal stats failed", exc_info=True)
            return {"total_entries": 0}
