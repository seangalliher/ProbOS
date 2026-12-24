"""AD-566a: Qualification Test Harness Infrastructure.

Provides the protocol for defining psychometric tests, the engine for
running them, the store for persisting results, and the comparison API
for detecting drift over time.

The harness is agent-type-agnostic — it takes ``agent_id: str`` and
``runtime: Any``.  Actual test implementations are registered by
AD-566b through AD-566e modules.

Design decisions
----------------
- **SQLite for results** via ``ConnectionFactory`` (cloud-ready).
- **Direct ``handle_intent()``** invocation — bypasses trust/Hebbian/routing.
- **Episode suppression** via ``_qualification_test`` intent param (D4).
- **Session notice** (AD-1374): ``probos.cognitive.qualification_notice``.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from probos.cognitive.qualification_notice import (
    NOTICE_NOT_RECORDED,
    SessionState,
    current_session,
    notice_state_for,
    render_session_trace,
    session_scope,
    stored_notice_state,
    tally_scope,
)

logger = logging.getLogger(__name__)

CREW_AGENT_ID = "__crew__"

# ---------------------------------------------------------------------------
# D1 — Core types
# ---------------------------------------------------------------------------

@runtime_checkable
class QualificationTest(Protocol):
    """Protocol for a single qualification test.

    Implementations in AD-566b through AD-566e.
    """

    @property
    def name(self) -> str:
        """Unique test identifier, e.g. 'bfi2_personality_probe'."""
        ...

    @property
    def tier(self) -> int:
        """Test tier: 1 (baseline), 2 (domain), 3 (collective)."""
        ...

    @property
    def description(self) -> str:
        """Human-readable test description."""
        ...

    @property
    def threshold(self) -> float:
        """Pass/fail score threshold (0.0-1.0)."""
        ...

    async def run(self, agent_id: str, runtime: Any) -> "TestResult":
        """Execute the test and return scored result."""
        ...


@dataclass(frozen=True)
class TestResult:
    """Immutable result of a single qualification test run."""

    agent_id: str
    test_name: str
    tier: int
    score: float
    passed: bool
    timestamp: float
    duration_ms: float
    is_baseline: bool = False
    details: dict = field(default_factory=dict)
    error: str | None = None
    # BF-711: this run measured nothing, so ``score`` is not a verdict about the
    # agent. Set when the judge or the harness failed -- an LLM outage, an
    # unparseable judge reply, an exception inside the test. Drift statistics
    # exclude these; without the flag an outage reads as competence decline and
    # the Captain distrusts a system that is working.
    #
    # Deliberately NOT set on timeout: a test that times out may be a hung
    # agent, and calling that inconclusive would hide a real fault.
    inconclusive: bool = False
    # AD-1374 S1 (#1929): whether this run's probes carried the session notice, one of
    # qualification_notice.NOTICE_STATES; "" when no session ran, apart from an aggregate of stored
    # results (qualification_notice's docstring).
    notice_state: str = ""


@dataclass(frozen=True)
class ComparisonResult:
    """Comparison of current test result against baseline."""

    agent_id: str
    test_name: str
    baseline_score: float
    current_score: float
    delta: float
    percent_change: float
    significant: bool
    direction: str  # "improved" | "stable" | "declined"


def _compute_direction(delta: float, significance_threshold: float) -> str:
    """Determine direction from delta and threshold."""
    if delta > significance_threshold:
        return "improved"
    if delta < -significance_threshold:
        return "declined"
    return "stable"


# ---------------------------------------------------------------------------
# D2 — QualificationStore
# ---------------------------------------------------------------------------

_SCHEMA = """\
CREATE TABLE IF NOT EXISTS qualification_results (
    id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    test_name TEXT NOT NULL,
    tier INTEGER NOT NULL,
    score REAL NOT NULL,
    passed INTEGER NOT NULL,
    timestamp REAL NOT NULL,
    duration_ms REAL NOT NULL,
    is_baseline INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL DEFAULT '{}',
    error TEXT,
    inconclusive INTEGER NOT NULL DEFAULT 0,
    notice_state TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_qual_agent_test
    ON qualification_results(agent_id, test_name);

CREATE INDEX IF NOT EXISTS idx_qual_agent_baseline
    ON qualification_results(agent_id, is_baseline);

CREATE TABLE IF NOT EXISTS drift_check_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at REAL NOT NULL,
    run_kind TEXT NOT NULL,
    agent_count INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS qualification_session_trace (
    session_id TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    started_at REAL NOT NULL,
    ended_at REAL NOT NULL,
    test_names_json TEXT NOT NULL,
    probes_sent INTEGER NOT NULL,
    outcome TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_qual_trace_agent
    ON qualification_session_trace(agent_id, started_at);
"""

#: AD-1374 S2b (#1929): how a qualification session ended, as its trace row records it.
SESSION_COMPLETED = "completed"
SESSION_ERROR = "error"
SESSION_CANCELLED = "cancelled"
#: AD-1374 S2b: how far before the newest probed session one read reaches. A UTC day is at most this long (Unix time
#: counts no leap seconds), so the read holds the newest session's whole UTC day, with no row cap.
SESSION_TRACE_WINDOW_SECONDS = 86400.0


@dataclass(frozen=True)
class SessionTrace:
    """AD-1374 S2b (#1929): one kept qualification session (conditions: ``qualification_notice``'s docstring).

    ``agent_id`` is the agent's sovereign id; ``slot_id`` is the id the harness ran the session under.
    """

    session_id: str
    agent_id: str
    slot_id: str
    started_at: float
    ended_at: float
    test_names: tuple[str, ...]
    probes_sent: int
    outcome: str


class SessionTraceReader(Protocol):
    """AD-1374 S2b (#1929): the one read of the session trace that ``QualificationHarness.session_traces`` exposes."""

    async def recent_probed_sessions(self, agent_id: str) -> list[SessionTrace]: ...


class QualificationStore:
    """SQLite persistence for qualification test results.

    Uses ``ConnectionFactory`` for cloud-ready storage — commercial
    overlay can swap to Postgres without changing this code.
    """

    def __init__(
        self,
        data_dir: str | Path | None = None,
        connection_factory: Any = None,
    ) -> None:
        self._data_dir = Path(data_dir) if data_dir else None
        self._connection_factory = connection_factory
        self._db: Any = None
        # AD-1374 S1: whether qualification_results has notice_state (set by start()).
        self._notice_column = False

    @property
    def records_notice_state(self) -> bool:
        """AD-1374 S1 (#1929): whether a saved result keeps its notice state (the column was found at start).

        The harness starts no qualification session while this is False.
        """
        return self._notice_column

    async def start(self) -> None:
        """Initialize DB connection and schema."""
        if not self._data_dir:
            return
        if self._connection_factory is None:
            from probos.storage.sqlite_factory import default_factory
            self._connection_factory = default_factory
        db_path = str(self._data_dir / "qualification_results.db")
        self._db = await self._connection_factory.connect(db_path)
        await self._db.executescript(_SCHEMA)
        # BF-711: CREATE TABLE IF NOT EXISTS does not add a column to a table
        # that already exists, and the reference vessel's DB is 5.7 MB of rows.
        # Existing results default to 0 -- they were measured under the old
        # code, which had no way to record that they were not.
        try:
            await self._db.execute(
                "ALTER TABLE qualification_results "
                "ADD COLUMN inconclusive INTEGER NOT NULL DEFAULT 0"
            )
        except Exception:
            pass  # already present
        # AD-1374 S1 (#1929): the same for notice_state. A row already there reads "" (measured with
        # no session notice). The column is then looked for with a plain SELECT, not a SQLite PRAGMA: if
        # that fails, results are saved without it, no session starts, and this start logs one warning.
        try:
            await self._db.execute(
                "ALTER TABLE qualification_results "
                "ADD COLUMN notice_state TEXT NOT NULL DEFAULT ''"
            )
        except Exception:
            pass  # already present, or refused: the lookup below decides
        try:
            cursor = await self._db.execute("SELECT notice_state FROM qualification_results LIMIT 0")
            await cursor.fetchall()
            self._notice_column = True
        except Exception as exc:
            self._notice_column = False
            logger.warning(
                "AD-1374: could not confirm the notice_state column of qualification_results (%s); results are "
                "saved without it and no qualification session starts",
                type(exc).__name__,
            )
        await self._db.commit()

    async def stop(self) -> None:
        """Close DB connection."""
        if self._db is not None:
            try:
                await self._db.close()
            except Exception:
                pass
            self._db = None

    async def save_result(self, result: TestResult) -> None:
        """Persist a test result. Generates UUID for id.

        A store whose ``records_notice_state`` is False keeps no notice state, so a noticed result written to it reads
        back "" (#2200, G3, accepted). Its production callers are the harness's ``_run_registered_test`` and
        ``run_baseline``, and the harness starts no session on such a store.
        """
        if self._db is None:
            return
        row = _result_to_row(result)
        if self._notice_column:
            await self._db.execute(
                "INSERT INTO qualification_results "
                "(id, agent_id, test_name, tier, score, passed, timestamp, "
                "duration_ms, is_baseline, details_json, error, inconclusive, notice_state) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                row,
            )
        else:
            await self._db.execute(
                "INSERT INTO qualification_results "
                "(id, agent_id, test_name, tier, score, passed, timestamp, "
                "duration_ms, is_baseline, details_json, error, inconclusive) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                row[:12],
            )
        await self._db.commit()

    async def get_baseline(
        self, agent_id: str, test_name: str
    ) -> TestResult | None:
        """Get the baseline result for an agent+test."""
        if self._db is None:
            return None
        cursor = await self._db.execute(
            "SELECT * FROM qualification_results "
            "WHERE agent_id = ? AND test_name = ? AND is_baseline = 1 "
            "ORDER BY timestamp DESC LIMIT 1",
            (agent_id, test_name),
        )
        row = await cursor.fetchone()
        return _row_to_result(row) if row else None

    async def set_baseline(
        self, agent_id: str, test_name: str, result_id: str
    ) -> None:
        """Mark a specific result as baseline, clearing any previous."""
        if self._db is None:
            return
        await self._db.execute(
            "UPDATE qualification_results SET is_baseline = 0 "
            "WHERE agent_id = ? AND test_name = ? AND is_baseline = 1",
            (agent_id, test_name),
        )
        await self._db.execute(
            "UPDATE qualification_results SET is_baseline = 1 WHERE id = ?",
            (result_id,),
        )
        await self._db.commit()

    async def get_latest(
        self, agent_id: str, test_name: str
    ) -> TestResult | None:
        """Get the most recent result for an agent+test."""
        if self._db is None:
            return None
        cursor = await self._db.execute(
            "SELECT * FROM qualification_results "
            "WHERE agent_id = ? AND test_name = ? "
            "ORDER BY timestamp DESC LIMIT 1",
            (agent_id, test_name),
        )
        row = await cursor.fetchone()
        return _row_to_result(row) if row else None

    async def get_history(
        self, agent_id: str, test_name: str, *, limit: int = 20
    ) -> list[TestResult]:
        """Get chronological history (newest-first) for an agent+test."""
        if self._db is None:
            return []
        cursor = await self._db.execute(
            "SELECT * FROM qualification_results "
            "WHERE agent_id = ? AND test_name = ? "
            "ORDER BY timestamp DESC LIMIT ?",
            (agent_id, test_name, limit),
        )
        rows = await cursor.fetchall()
        return [_row_to_result(r) for r in rows]

    async def record_drift_check(
        self, finished_at: float, *, run_kind: str, agent_count: int,
    ) -> None:
        """BF-1019: append one finished crew-wide drift check (``run_kind`` "scheduled" or "on_demand").

        A store that is not started records nothing; a database error propagates to the caller.
        """
        if self._db is None:
            return
        await self._db.execute(
            "INSERT INTO drift_check_run (finished_at, run_kind, agent_count) VALUES (?, ?, ?)",
            (float(finished_at), run_kind, int(agent_count)),
        )
        await self._db.commit()

    async def last_drift_check(self) -> float | None:
        """BF-1019: wall time of the last crew-wide drift check written, or None when none is.

        The last row written wins, so a wall clock that moved back cannot hide a newer check
        behind an older, larger time. A store that is not started returns None; a database
        error propagates to the caller.
        """
        if self._db is None:
            return None
        cursor = await self._db.execute(
            "SELECT finished_at FROM drift_check_run ORDER BY id DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        return float(row[0]) if row else None

    async def get_agent_summary(self, agent_id: str) -> dict:
        """Aggregate summary across all tests for an agent.

        Pass flags and scores as stored (#2200, G4, accepted): ``tests_passed`` and ``pass_rate`` count every measured
        row whose ``passed`` is set, a skip that passed included, and ``latest_results`` shows a skipped row's score
        and pass flag without saying it measured nothing. BF-1129 (#2254): a run that failed to measure
        (``inconclusive`` with an ``error``: the judge or the test failed) is counted in ``tests_unmeasured``, left out
        of ``tests_passed`` and ``pass_rate`` whatever its ``passed``, and marked ``unmeasured`` in ``latest_results``.
        An inconclusive row without an error (BF-923's held gauges) counts as a measured one. Its one production caller
        is ``/qualify``'s agent view (``commands_qualification._agent_summary``).
        """
        if self._db is None:
            return {
                "agent_id": agent_id,
                "tests_run": 0,
                "tests_passed": 0,
                "tests_unmeasured": 0,
                "pass_rate": 0.0,
                "baseline_set": False,
                "latest_results": {},
            }
        # Total count and pass count
        cursor = await self._db.execute(
            # BF-1129 (#2254): both counts read one ``unmeasured``, so the pass rate stays at or below 100%.
            "SELECT COUNT(*), SUM(CASE WHEN unmeasured THEN 0 ELSE passed END), SUM(unmeasured) FROM "
            "(SELECT passed, (inconclusive = 1 AND error IS NOT NULL) AS unmeasured FROM qualification_results "
            "WHERE agent_id = ?)",
            (agent_id,),
        )
        row = await cursor.fetchone()
        tests_run = row[0] or 0
        tests_passed = int(row[1] or 0)
        tests_unmeasured = int(row[2] or 0)
        measured = tests_run - tests_unmeasured

        # Baseline exists?
        cursor = await self._db.execute(
            "SELECT COUNT(*) FROM qualification_results "
            "WHERE agent_id = ? AND is_baseline = 1",
            (agent_id,),
        )
        baseline_row = await cursor.fetchone()
        baseline_set = (baseline_row[0] or 0) > 0

        # Latest per test — get distinct test names, then latest for each
        cursor = await self._db.execute(
            "SELECT DISTINCT test_name FROM qualification_results "
            "WHERE agent_id = ?",
            (agent_id,),
        )
        test_names = [r[0] for r in await cursor.fetchall()]

        latest_results: dict[str, dict] = {}
        for tn in test_names:
            cursor = await self._db.execute(
                "SELECT score, passed, timestamp, inconclusive, error FROM qualification_results "
                "WHERE agent_id = ? AND test_name = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (agent_id, tn),
            )
            lr = await cursor.fetchone()
            if lr:
                latest_results[tn] = {
                    "score": lr[0],
                    "passed": bool(lr[1]),
                    "timestamp": lr[2],
                    "unmeasured": bool(lr[3]) and lr[4] is not None,
                }

        return {
            "agent_id": agent_id,
            "tests_run": tests_run,
            "tests_passed": tests_passed,
            "tests_unmeasured": tests_unmeasured,
            "pass_rate": tests_passed / measured if measured > 0 else 0.0,
            "baseline_set": baseline_set,
            "latest_results": latest_results,
        }

    async def save_session(self, trace: SessionTrace) -> None:
        """AD-1374 S2b (#1929): keep one session's trace row.

        A store that is not started keeps none; a database error propagates to the caller (``_save_session_trace``).
        """
        if self._db is None:
            return
        await self._db.execute(
            "INSERT INTO qualification_session_trace "
            "(session_id, agent_id, slot_id, started_at, ended_at, test_names_json, probes_sent, outcome) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                trace.session_id, trace.agent_id, trace.slot_id, trace.started_at, trace.ended_at,
                json.dumps(list(trace.test_names)), trace.probes_sent, trace.outcome,
            ),
        )
        await self._db.commit()

    async def recent_probed_sessions(self, agent_id: str) -> list[SessionTrace]:
        """AD-1374 S2b (#1929): the trace rows kept under ``agent_id`` (a sovereign id) of sessions that sent the agent
        a probe and started at most ``SESSION_TRACE_WINDOW_SECONDS`` before the newest such row, newest first.

        No row cap. Its one production caller is ``session_trace_line`` (tests/test_ad1374_s2b_session_trace.py pins
        it). A store that is not started returns []; a database error propagates to the caller.
        """
        if self._db is None:
            return []
        cursor = await self._db.execute(
            "SELECT session_id, agent_id, slot_id, started_at, ended_at, test_names_json, probes_sent, outcome "
            "FROM qualification_session_trace WHERE agent_id = ? AND probes_sent > 0 AND started_at >= ("
            "SELECT MAX(started_at) FROM qualification_session_trace WHERE agent_id = ? AND probes_sent > 0) - ? "
            "ORDER BY started_at DESC",
            (agent_id, agent_id, SESSION_TRACE_WINDOW_SECONDS),
        )
        rows = await cursor.fetchall()
        return [
            SessionTrace(
                session_id=row[0], agent_id=row[1], slot_id=row[2], started_at=row[3], ended_at=row[4],
                test_names=tuple(json.loads(row[5])), probes_sent=row[6], outcome=row[7],
            )
            for row in rows
        ]


def _slot_sovereign_id(runtime: Any, slot_id: str) -> str:
    """BF-1101 (#2200): the sovereign id ``runtime``'s registry gives the agent in ``slot_id``; "" when there is no
    registry or agent, or the agent's ``sovereign_id`` is not a non-empty str. A lookup that raises propagates."""
    registry = getattr(runtime, "registry", None)
    agent = registry.get(slot_id) if registry is not None else None
    sovereign_id = getattr(agent, "sovereign_id", "")
    return sovereign_id if isinstance(sovereign_id, str) and sovereign_id else ""


async def _save_session_trace(
    store: QualificationStore, state: SessionState, runtime: Any, outcome: str, *, bound_sovereign_id: str,
) -> None:
    """AD-1374 S2b (#1929): keep ``state``'s trace row as the session ends, under the sovereign id the registry gives
    ``state.agent_id`` (the slot) at that moment.

    No row when ``runtime``'s registry gives no agent for ``state.agent_id`` or the agent's ``sovereign_id`` is not a
    non-empty str. BF-1101 (#2200): no row either when that id differs from ``bound_sovereign_id``, the id read as
    the session started; one WARNING names the session. An ``Exception`` raised here, the registry lookup included,
    is logged (one WARNING naming the session and the exception's type) and not raised, so the session's result rows
    stand; a cancellation propagates.
    """
    try:
        sovereign_id = _slot_sovereign_id(runtime, state.agent_id)
        if not sovereign_id:
            return
        if sovereign_id != bound_sovereign_id:
            logger.warning(
                "BF-1101: qualification session %s kept no trace row: its slot's sovereign id changed during the "
                "session",
                state.session_id,
            )
            return
        await store.save_session(SessionTrace(
            session_id=state.session_id,
            agent_id=sovereign_id,
            slot_id=state.agent_id,
            started_at=state.started_at,
            ended_at=time.time(),
            test_names=state.test_names,
            probes_sent=state.probes_sent,
            outcome=outcome,
        ))
    except Exception as exc:
        logger.warning(
            "AD-1374: the trace of qualification session %s was not saved (%s); its result rows stand",
            state.session_id, type(exc).__name__,
        )


async def session_trace_line(harness: Any, sovereign_id: Any) -> str | None:
    """AD-1374 S2b (#1929): the harness line for the agent whose sovereign id is ``sovereign_id``, or None.

    The session trace's one production reader (``harness.session_traces.recent_probed_sessions``); its one production
    caller is ``CognitiveAgent._build_user_message``. None when ``harness`` is not a ``QualificationHarness``, the id
    is not a non-empty str, or no session that sent the agent a probe is kept. A read or a rendering that raises an
    ``Exception`` is logged (one WARNING naming the sovereign id and the exception's type, not its text; no session
    id, as a read that fails has returned none) and gives None.
    """
    if not isinstance(harness, QualificationHarness) or not isinstance(sovereign_id, str) or not sovereign_id:
        return None
    try:
        traces = await harness.session_traces.recent_probed_sessions(sovereign_id)
        return render_session_trace([(trace.started_at, trace.test_names) for trace in traces])
    except Exception as exc:
        logger.warning(
            "AD-1374: could not read the qualification session trace of %s (%s); "
            "the harness line is left out of this prompt",
            sovereign_id, type(exc).__name__,
        )
        return None


def _result_to_row(result: TestResult) -> tuple:
    """Convert TestResult to SQLite INSERT tuple."""
    return (
        str(uuid.uuid4()),
        result.agent_id,
        result.test_name,
        result.tier,
        result.score,
        1 if result.passed else 0,
        result.timestamp,
        result.duration_ms,
        1 if result.is_baseline else 0,
        json.dumps(result.details),
        result.error,
        1 if result.inconclusive else 0,
        stored_notice_state(result.notice_state),
    )


def _row_to_result(row: Any) -> TestResult:
    """Reconstruct TestResult from SQLite SELECT row."""
    return TestResult(
        agent_id=row[1],
        test_name=row[2],
        tier=row[3],
        score=row[4],
        passed=bool(row[5]),
        timestamp=row[6],
        duration_ms=row[7],
        is_baseline=bool(row[8]),
        details=json.loads(row[9]) if row[9] else {},
        error=row[10],
        # Tolerant of a row written before the column existed.
        inconclusive=bool(row[11]) if len(row) > 11 else False,
        # AD-1374 S1: a row from before the column, or holding a value that is no notice state, reads "".
        notice_state=stored_notice_state(row[12]) if len(row) > 12 else NOTICE_NOT_RECORDED,
    )


# ---------------------------------------------------------------------------
# D3 — QualificationHarness
# ---------------------------------------------------------------------------

class QualificationHarness:
    """Engine for registering, executing, and comparing qualification tests.

    Manages the test registry, baseline capture, result persistence, and
    comparison against baselines.  Event emission is optional (``None``
    gracefully handled).
    """

    def __init__(
        self,
        store: QualificationStore,
        emit_event_fn: Any | None = None,
        config: Any | None = None,
    ) -> None:
        from probos.config import QualificationConfig
        self._store = store
        #: AD-1374 S2b (#1929): the trace read ``session_trace_line`` uses, and no other part of the store.
        self.session_traces: SessionTraceReader = store
        self._emit_event_fn = emit_event_fn
        self._config: QualificationConfig = config or QualificationConfig()
        self._tests: dict[str, QualificationTest] = {}
        self._latest_results: dict[str, TestResult] = {}

    def register_test(self, test: QualificationTest) -> None:
        """Register a test implementation."""
        self._tests[test.name] = test

    @property
    def registered_tests(self) -> dict[str, QualificationTest]:
        """Read-only view of registered tests."""
        return dict(self._tests)

    @contextlib.asynccontextmanager
    async def _session(
        self, agent_id: str, test_names: list[str], runtime: Any
    ) -> AsyncIterator[SessionState | None]:
        """AD-1374 S1 (#1929): one qualification session over ``test_names`` while ``session_notice_enabled`` is true.

        Starts none, yields None and changes nothing when the setting is not exactly True, the store does not keep
        the notice state, or a session is already running in this task (a ``run_test`` inside ``run_all``).
        AD-1374 S2b: as the session ends, by its body's end, an exception or a cancellation, ``_save_session_trace``
        keeps its trace row (``runtime`` gives the registry); the exception propagates. BF-1101 (#2200): the slot's
        sovereign id is read as the session starts and the row is kept only under that id. Conditions:
        ``qualification_notice``'s docstring.
        """
        if (
            self._config.session_notice_enabled is not True
            or self._store.records_notice_state is not True
            or current_session() is not None
        ):
            yield None
            return
        state = SessionState(agent_id=agent_id, test_names=tuple(test_names), started_at=time.time())
        try:  # BF-1101 (#2200): the trace row's owner is bound as the session starts
            bound = _slot_sovereign_id(runtime, agent_id)
        except Exception:  # with "" bound no row is kept; _save_session_trace logs an end lookup that raises
            bound = ""
        outcome = SESSION_ERROR
        try:
            with session_scope(state):
                yield state
            outcome = SESSION_COMPLETED
        except asyncio.CancelledError:
            outcome = SESSION_CANCELLED
            raise
        finally:
            await _save_session_trace(self._store, state, runtime, outcome, bound_sovereign_id=bound)

    async def run_test(
        self, agent_id: str, test_name: str, runtime: Any
    ) -> TestResult:
        """Run a single test for an agent."""
        test = self._tests.get(test_name)
        if test is None:
            raise KeyError(f"Unknown test: {test_name}")
        # AD-1374 S1: a session of this one test, unless run_all, run_tier or run_collective started one.
        async with self._session(agent_id, [test_name], runtime):
            return await self._run_registered_test(agent_id, test_name, test, runtime)

    async def _timed_run(
        self, test: QualificationTest, test_name: str, agent_id: str, runtime: Any, t0: float
    ) -> TestResult:
        """Run ``test`` with the timeout; a timeout or a raise becomes a failed result (AD-566a, BF-711)."""
        try:
            return await asyncio.wait_for(
                test.run(agent_id, runtime),
                timeout=self._config.test_timeout_seconds,
            )
        except asyncio.TimeoutError:
            return TestResult(
                agent_id=agent_id,
                test_name=test_name,
                tier=test.tier,
                score=0.0,
                passed=False,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                error="Test timed out",
            )
        except Exception as exc:
            return TestResult(
                agent_id=agent_id,
                test_name=test_name,
                tier=test.tier,
                score=0.0,
                passed=False,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                error=str(exc),
                # BF-711: the harness raised, so nothing was measured.
                inconclusive=True,
            )

    async def _run_registered_test(
        self, agent_id: str, test_name: str, test: QualificationTest, runtime: Any
    ) -> TestResult:
        """The work of ``run_test`` (AD-566a): run with the timeout, auto-baseline, save, emit."""
        t0 = time.time()
        with tally_scope() as tally:
            result = await self._timed_run(test, test_name, agent_id, runtime, t0)
        # AD-1374 S1: this run's notice state (notice_state_for). A test's own value counts only for a test that
        # declares notice_state_from_inputs; a result holding another value is copied with it.
        if isinstance(result, TestResult):
            declared = getattr(test, "notice_state_from_inputs", False) is True
            notice_state = notice_state_for(
                tally,
                session_active=current_session() is not None,
                supplied=result.notice_state if declared else NOTICE_NOT_RECORDED,
            )
            if result.notice_state != notice_state:
                result = dataclasses.replace(result, notice_state=notice_state)

        # Auto-baseline on first run
        if self._config.baseline_auto_capture and result.error is None:
            existing = await self._store.get_baseline(agent_id, test_name)
            if existing is None:
                result = dataclasses.replace(result, is_baseline=True)
                if self._emit_event_fn:
                    self._emit_event_fn(
                        "qualification_baseline_set",
                        {
                            "agent_id": agent_id,
                            "test_name": test_name,
                            "score": result.score,
                        },
                    )

        await self._store.save_result(result)
        self._latest_results[f"{agent_id}:{test_name}"] = result

        if self._emit_event_fn:
            self._emit_event_fn(
                "qualification_test_complete",
                {
                    "agent_id": agent_id,
                    "test_name": test_name,
                    "score": result.score,
                    "passed": result.passed,
                    "is_baseline": result.is_baseline,
                },
            )

        return result

    async def run_tier(
        self, agent_id: str, tier: int, runtime: Any
    ) -> list[TestResult]:
        """Run all registered tests for a specific tier (AD-1374: one session)."""
        results = []
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(agent_id, names, runtime):
            for test in self._tests.values():
                if test.tier == tier:
                    r = await self.run_test(agent_id, test.name, runtime)
                    results.append(r)
        return results

    async def run_all(
        self, agent_id: str, runtime: Any
    ) -> list[TestResult]:
        """Run all registered tests for an agent (AD-1374: one session)."""
        results = []
        async with self._session(agent_id, list(self._tests), runtime):
            for test_name in self._tests:
                r = await self.run_test(agent_id, test_name, runtime)
                results.append(r)
        return results

    async def run_collective(
        self, tier: int, runtime: Any
    ) -> list[TestResult]:
        """Run all registered tests of a tier once for the crew collective.

        Unlike run_tier() which iterates per-agent, this runs each test
        once with agent_id='__crew__'.  Used for Tier 3 collective tests.
        AD-1374: one session.
        """
        results = []
        names = [test.name for test in self._tests.values() if test.tier == tier]
        async with self._session(CREW_AGENT_ID, names, runtime):
            for test in self._tests.values():
                if test.tier == tier:
                    r = await self.run_test(CREW_AGENT_ID, test.name, runtime)
                    results.append(r)
        return results

    async def run_baseline(
        self, agent_id: str, runtime: Any
    ) -> list[TestResult]:
        """Run all tests and mark results as baseline."""
        results = []
        for test in self._tests.values():
            t0 = time.time()
            try:
                result = await asyncio.wait_for(
                    test.run(agent_id, runtime),
                    timeout=self._config.test_timeout_seconds,
                )
            except asyncio.TimeoutError:
                result = TestResult(
                    agent_id=agent_id,
                    test_name=test.name,
                    tier=test.tier,
                    score=0.0,
                    passed=False,
                    timestamp=time.time(),
                    duration_ms=(time.time() - t0) * 1000,
                    error="Test timed out",
                )
            except Exception as exc:
                result = TestResult(
                    agent_id=agent_id,
                    test_name=test.name,
                    tier=test.tier,
                    score=0.0,
                    passed=False,
                    timestamp=time.time(),
                    duration_ms=(time.time() - t0) * 1000,
                    error=str(exc),
                    inconclusive=True,  # BF-711: the harness raised
                )

            # Force baseline regardless of error
            if result.error is None:
                result = dataclasses.replace(result, is_baseline=True)

            await self._store.save_result(result)
            self._latest_results[f"{agent_id}:{test.name}"] = result

            if self._emit_event_fn:
                self._emit_event_fn(
                    "qualification_test_complete",
                    {
                        "agent_id": agent_id,
                        "test_name": test.name,
                        "score": result.score,
                        "passed": result.passed,
                        "is_baseline": result.is_baseline,
                    },
                )
                if result.is_baseline:
                    self._emit_event_fn(
                        "qualification_baseline_set",
                        {
                            "agent_id": agent_id,
                            "test_name": test.name,
                            "score": result.score,
                        },
                    )

            results.append(result)
        return results

    async def compare(
        self, agent_id: str, test_name: str
    ) -> ComparisonResult | None:
        """Compare latest result against baseline.

        Scores only (#2200, G1, accepted): a latest or baseline result that measured nothing (``inconclusive``, or a
        skip, ``details["skipped"]``) is compared by its score like any other, so it can read as a change. No
        production code calls this or ``compare_all``; drift is ``DriftDetector``'s, which leaves inconclusive results
        out of its history.
        """
        baseline = await self._store.get_baseline(agent_id, test_name)
        latest = await self._store.get_latest(agent_id, test_name)
        if baseline is None or latest is None:
            return None

        delta = latest.score - baseline.score
        percent_change = (delta / baseline.score * 100) if baseline.score > 0 else 0.0
        direction = _compute_direction(delta, self._config.significance_threshold)

        return ComparisonResult(
            agent_id=agent_id,
            test_name=test_name,
            baseline_score=baseline.score,
            current_score=latest.score,
            delta=delta,
            percent_change=percent_change,
            significant=abs(delta) > self._config.significance_threshold,
            direction=direction,
        )

    async def compare_all(
        self, agent_id: str
    ) -> dict[str, ComparisonResult]:
        """Compare all tests for an agent."""
        results: dict[str, ComparisonResult] = {}
        for test_name in self._tests:
            cr = await self.compare(agent_id, test_name)
            if cr is not None:
                results[test_name] = cr
        return results

    async def get_agent_summary(self, agent_id: str) -> dict:
        """Delegate to store."""
        return await self._store.get_agent_summary(agent_id)

    @property
    def latest_snapshot(self) -> dict | None:
        """Most recent score per agent and test from this harness's runs.

        Scores only (#2200, G4, accepted): a skipped or inconclusive result shows its score. No production code reads
        this property.
        """
        if not self._latest_results:
            return None
        snapshot: dict[str, dict[str, float]] = {}
        for key, result in self._latest_results.items():
            aid = result.agent_id
            if aid not in snapshot:
                snapshot[aid] = {}
            snapshot[aid][result.test_name] = result.score
        return snapshot
