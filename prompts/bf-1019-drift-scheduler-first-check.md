# BF-1019 (#1930): the crew-wide drift check keeps its last run across restarts, is due on vessel-active time and reports its state

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 -- read-only consult (bf1019), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08, in three places: the last code fence of the DECISIONS block at the end of section 6 (the saved answer lacked it), and the ordinals of mutation rows M21 and M22 in section 9.3 (their locators occur more than once in `runtime.py`); and section 6 gains block T-2 (`tests/test_ad1270e1_config_facade.py`, listed in the section 9.2 command, pins the facade baseline's `field_definitions` at 1909), found by the orchestrator's first run of that command at the build, where it failed with 1911 against 1909. Round 1 of the review (2026-12-08) adds a fourth: a scheduled crew-wide check does not start while another crew-wide check is running (D9: a counter, a guard in `run_now`, the check's body moved to `_execute_check`, three tests and mutation rows M26 to M29), and the unused `scheduler._running` line of the `/qualify` test double is deleted (T-1). The broad gate of 2026-12-08 adds a fifth: three tests of `tests/test_ad1152_agentic_correlation.py` failed because the golden's digest covers the default `SystemConfig` dump and the two new settings were not popped from it, so section 6 gains block T-3 (the two pops; the golden is unchanged) and the section 9.2 command lists that file.
**Status:** Ready to build from main `554c67e9`. No Builder: the orchestrator lays section 6 with the oracle and regenerates section 7's files by their scripts.
**Number:** BF-1019 (#1930), already allocated. This item allocates none.
**Dependencies:** BF-1018 (`runtime.vessel_clock`), merged. AD-1374 (#1929) is not a dependency: automatic runs stay off until it lands.
**Scope:** one commit: the 15 files of section 6, the 2 generated files of section 7, the ledger pair.
**Estimated tests:** 20 new (`tests/test_bf1019_drift_scheduler_first_check.py`); 2 test doubles updated; 1 pinned count moved.

## 1. Problem

| Premise | Evidence (main `554c67e9`) |
|---|---|
| The loop sleeps the whole interval before its first look | `src/probos/cognitive/drift_detector.py:313-318`: `await asyncio.sleep(self._config.drift_check_interval_seconds)`, then `_run_cycle()` |
| The last run lives in memory only | `drift_detector.py:287` `self._last_run_time: float = 0.0`; set at `:378` and `:433`; nothing persists it |
| The interval is 7 days | `src/probos/config.py:3652` `604800.0`; `config/system.yaml:1917` |
| Every restart starts the week again | the scheduler is built and started per boot at `src/probos/runtime.py:3271-3278` |
| The vitals omit the key when no check ran this process | `src/probos/agents/medical/vitals_monitor.py:190-205`: `qualification_last_check` is set only inside `if _reports:` |
| `/qualify status` reads private state | `src/probos/experience/commands/commands_qualification.py:96-98` (`_last_run_time`, `_running`); `_fmt_ts` prints `-` for 0 (`:39-43`) |
| The communication probes have no scheduler of their own | `runtime.py:3251-3256` registers them into the harness; `communication_benchmarks.frequency_hours` (`config_models/integrations.py:564`) is read nowhere in `src` |
| A qualification test is not disclosed to the agent | `src/probos/cognitive/qualification_tests.py:54`; `_qualification_test` is read only at `cognitive_agent.py:7948`, `:7962`, `:7990`, `:12827` (suppression) |

Per #1930, the live `qualification_results.db` holds 7,225 results and the newest row of each of its 25 tests is from 2026-04-12.

## 2. Solution

`DriftScheduler` takes the `QualificationStore` and the vessel clock by injection. Each finished crew-wide check appends one row to a new table, `drift_check_run`, in `qualification_results.db`. At boot the scheduler reads the last row. The loop looks first after `drift_check_settle_seconds` (new, 900 s). After each look it waits the larger of the settling delay and the vessel-active time until the check is due. A due check starts automatically only when `drift_check_auto_run` (new, default false) is true. `check_status()` returns a `DriftCheckStatus` (`unknown`, `never`, `fresh`, `stale`), which the vitals carry on every pulse and `/qualify status` prints. The store is declared in the store registry. The new default-off flag is classified as a consent gate.

Rejected, one line each:
- The newest `qualification_results` row as the record: a drill (AD-628i S2 runs due drills automatically) or a one-agent run would keep the crew-wide check looking fresh.
- A new store file: a new connection and a new declaration, for one timestamp.
- Running an overdue check at once at boot: it would compete with boot and orientation.
- A stale-check Bridge alert in this change: with automatic runs off by default it would fire on every boot until AD-1374. It is a follow-up.

## 3. Decisions

| ID | Decision | Reason |
|---|---|---|
| D1 | Automatic runs default off (`drift_check_auto_run: bool = False`), classified `consent-gate` | A test reaches the crew without the trial disclosure that the Captain's rule of 2026-10-20 (#1123) requires; AD-1374 (#1929) adds it |
| D2 | A crew-wide check is `run_now()` with no `agent_ids` (the scheduled check and `/qualify run`) | One-agent runs and drills cover one agent or one test |
| D3 | The last row written wins (`ORDER BY id DESC`) | A wall clock that moved back cannot hide a newer check |
| D4 | Age is `VesselClock.active_elapsed`; wall time without a clock | A stasis neither makes a check due nor counts toward it (BF-1018) |
| D5 | Due but blocked (store unreadable, `is_cold_start`, no crew yet): look again after the settling delay; a look that raises: wait one interval | Cheap retries for cheap conditions; never a tight loop of crew-wide LLM work |
| D6 | An unreadable store gives `unknown`, logged once per scheduler, and no automatic check | A read failure must not start a crew-wide check on every boot |
| D7 | `_run_cycle` calls `run_now(run_kind="scheduled")` | One body records a check; the two copies were identical |
| D8 | Baselines unchanged | A re-baseline is the Captain's choice after the first disclosed check |
| D9 | A scheduled crew-wide check does not start while another crew-wide check is running: `run_now(run_kind="scheduled")` returns no reports, and the loop looks again after the settling delay. An on-demand check and a check of named agents are never held back | The loop's due test reads the last finished check, so a manual check that is still running looks like none; a second check would repeat every test against the same crew and record two checks in one interval |

## 4. Commit

One commit: section 6, then section 7, then `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` (no `--online`). Stage `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` when they change. Subject: `Drift scheduler persists its last crew-wide check and waits on vessel-active time`. Stage explicit paths only.

## 5. Builder

None. If a SEARCH does not occur exactly once at its turn, stop and report it; do not reword an anchor.

## 6. Implementation

### Section 1: `src/probos/config.py`

**K-1.** Two new settings; the interval must be positive.

SEARCH:
```python
    drift_check_interval_seconds: float = 604800.0  # 1 week
    drift_warning_sigma: float = 2.0    # Counselor alert threshold
    drift_critical_sigma: float = 3.0   # Bridge/Captain alert threshold
    drift_min_samples: int = 3          # Minimum data points before drift analysis
    drift_history_window: int = 20      # Max historical results for stats
    drift_cooldown_seconds: float = 3600.0  # Min time between alerts per agent+test
    drift_check_tiers: list[int] = [1, 2, 3]  # AD-566d/e: Which tiers the drift scheduler runs
```
REPLACE:
```python
    # BF-1019: the interval between crew-wide checks, in vessel-active seconds (1 week).
    drift_check_interval_seconds: float = Field(default=604800.0, gt=0.0)
    drift_warning_sigma: float = 2.0    # Counselor alert threshold
    drift_critical_sigma: float = 3.0   # Bridge/Captain alert threshold
    drift_min_samples: int = 3          # Minimum data points before drift analysis
    drift_history_window: int = 20      # Max historical results for stats
    drift_cooldown_seconds: float = 3600.0  # Min time between alerts per agent+test
    drift_check_tiers: list[int] = [1, 2, 3]  # AD-566d/e: Which tiers the drift scheduler runs
    # BF-1019: each boot looks first after this many seconds; an overdue check starts then.
    drift_check_settle_seconds: float = Field(default=900.0, gt=0.0, le=86400.0)
    # BF-1019: the scheduler starts a due crew-wide check itself only when this is true. A
    # qualification test reaches the crew without the trial disclosure AD-1374 (#1929) adds,
    # so the default is false; /qualify run starts a check by hand.
    drift_check_auto_run: bool = False
```

### Section 2: `docs/development/config-profiles.yaml`

**F-1.** The census header names this change.

SEARCH:
```yaml
  measured_at_commit: BF-1008 C3 (issue 1905) on feat/bf-1008-c3-pinned-installs-20261204 at c2e73ac7
```
REPLACE:
```yaml
  measured_at_commit: BF-1019 (issue 1930) adds qualification.drift_check_auto_run, default-False and not armed by config/system.yaml, to the counts of BF-1008 C3 (issue 1905) on feat/bf-1008-c3-pinned-installs-20261204 at c2e73ac7
```

**F-2.** One more boolean, default-False and never armed.

SEARCH:
```yaml
  boolean_fields_reachable: 450
  default_false: 230
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 144
```
REPLACE:
```yaml
  boolean_fields_reachable: 451
  default_false: 231
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 145
```

**F-3.** The flag's row, after the qualification enforcement row.

SEARCH:
```yaml
- path: qualification.enforcement_enabled
  kind: security-control
  profiles: []
  evidence_to_promote: 'Named individually by #1121. Arming it turns qualification from observational
    to blocking; promotion needs a test proving an unqualified agent is refused AND that a
    qualified one is not.'
  external_dependency: null
  requires: []
  conflicts_with: []
```
REPLACE:
```yaml
- path: qualification.enforcement_enabled
  kind: security-control
  profiles: []
  evidence_to_promote: 'Named individually by #1121. Arming it turns qualification from observational
    to blocking; promotion needs a test proving an unqualified agent is refused AND that a
    qualified one is not.'
  external_dependency: null
  requires: []
  conflicts_with: []
- path: qualification.drift_check_auto_run
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it lets the DriftScheduler start crew-wide
    qualification tests by schedule, and those tests reach the crew without the trial disclosure
    of AD-1374 (issue 1929) that the Captain's rule of 2026-10-20 (issue 1123) requires; arming
    it is the Captain's decision. tests/test_bf1019_drift_scheduler_first_check.py proves an
    overdue check starts when it is on and waits when it is off.
  external_dependency: null
  requires: []
  conflicts_with: []
```

### Section 3: `src/probos/cognitive/qualification.py`

**Q-1.** The record table, created at start when it is missing.

SEARCH:
```python
CREATE INDEX IF NOT EXISTS idx_qual_agent_baseline
    ON qualification_results(agent_id, is_baseline);
"""
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS idx_qual_agent_baseline
    ON qualification_results(agent_id, is_baseline);

CREATE TABLE IF NOT EXISTS drift_check_run (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at REAL NOT NULL,
    run_kind TEXT NOT NULL,
    agent_count INTEGER NOT NULL
);
"""
```

**Q-2.** The two store methods.

SEARCH:
```python
            "ORDER BY timestamp DESC LIMIT ?",
            (agent_id, test_name, limit),
        )
        rows = await cursor.fetchall()
        return [_row_to_result(r) for r in rows]
```
REPLACE:
```python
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
```

### Section 4: `src/probos/cognitive/drift_detector.py`

**D-1.** Imports for the injected store, clock and sleep.

SEARCH:
```python
from typing import Any, Callable

logger = logging.getLogger(__name__)
```
REPLACE:
```python
from typing import TYPE_CHECKING, Any, Awaitable, Callable

if TYPE_CHECKING:
    from probos.cognitive.qualification import QualificationStore
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)
```

**D-2.** The status type and the constructor.

SEARCH:
```python
class DriftScheduler:
    """Periodic drift detection scheduler.

    Runs Tier 1 qualification tests on a configurable interval,
    performs drift analysis, and emits events for detected drift.
    """

    def __init__(
        self,
        harness: Any,  # QualificationHarness
        detector: DriftDetector,
        emit_event_fn: Callable | None = None,
        config: Any = None,  # QualificationConfig
        runtime: Any = None,
    ) -> None:
        from probos.config import QualificationConfig

        self._harness = harness
        self._detector = detector
        self._emit_event_fn = emit_event_fn
        self._config = config or QualificationConfig()
        self._runtime = runtime
        self._drift_tiers = set(getattr(self._config, "drift_check_tiers", [1]))
        self._task: asyncio.Task | None = None
        self._running = False
```
REPLACE:
```python
@dataclass(frozen=True)
class DriftCheckStatus:
    """BF-1019: the state of the crew-wide drift check, as the vitals and ``/qualify status`` report it.

    ``state`` is ``"unknown"`` (the store holding the last check could not be read), ``"never"``
    (no crew-wide check is recorded), ``"stale"`` (its vessel-active age is at least
    ``interval_seconds``) or ``"fresh"``. ``last_run_wall`` is wall-clock time and None when no
    check is recorded; ``active_age_seconds`` and ``due_in_seconds`` are vessel-active seconds,
    None when they cannot be known. ``automatic`` is ``drift_check_auto_run``.
    """

    state: str
    last_run_wall: float | None
    active_age_seconds: float | None
    due_in_seconds: float | None
    interval_seconds: float
    running: bool
    automatic: bool


class DriftScheduler:
    """Periodic drift detection scheduler.

    A crew-wide check runs the configured tiers for every crew agent and the collective
    Tier 3 tests, analyses drift, and emits events for detected drift.

    BF-1019: the wall time of the last crew-wide check is kept in ``QualificationStore``, so
    it survives a restart, and its age is vessel-active time on the ``VesselClock``, so a
    stasis neither makes a check due nor counts toward the interval. Each boot looks first
    after ``drift_check_settle_seconds`` and then when the rest of the interval has passed.
    The loop starts a due check itself only when ``drift_check_auto_run`` is true.
    """

    def __init__(
        self,
        harness: Any,  # QualificationHarness
        detector: DriftDetector,
        emit_event_fn: Callable | None = None,
        config: Any = None,  # QualificationConfig
        runtime: Any = None,
        *,
        store: QualificationStore | None = None,
        clock: VesselClock | None = None,
        wall_fn: Callable[[], float] = time.time,
        sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        from probos.config import QualificationConfig

        self._harness = harness
        self._detector = detector
        self._emit_event_fn = emit_event_fn
        self._config = config or QualificationConfig()
        self._runtime = runtime
        self._store = store
        self._clock = clock
        self._wall_fn = wall_fn
        self._sleep_fn = sleep_fn
        self._drift_tiers = set(getattr(self._config, "drift_check_tiers", [1]))
        self._task: asyncio.Task | None = None
        self._running = False
```

**D-3.** The record's state and `start()`.

SEARCH:
```python
        self._last_run_time: float = 0.0
        self._latest_reports: dict[str, DriftReport] = {}

    async def start(self) -> None:
        """Start the periodic drift check loop."""
        if not self._config.drift_check_enabled:
            logger.info("AD-566c: Drift check disabled by config")
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info("AD-566c: DriftScheduler started")
```
REPLACE:
```python
        self._last_run_wall: float | None = None
        # With no store the in-memory record is the whole record, so "never" is known at once.
        self._last_run_known = store is None
        self._read_failure_logged = False
        self._hold_logged = False
        self._crew_checks_running = 0  # crew-wide checks in flight, scheduled or on demand
        self._latest_reports: dict[str, DriftReport] = {}

    async def start(self) -> None:
        """Read the last crew-wide check, then start the loop when drift checks are enabled."""
        await self._load_last_run()
        if not self._config.drift_check_enabled:
            logger.info("AD-566c: Drift check disabled by config")
            return
        self._running = True
        self._task = asyncio.create_task(self._run_loop())
        logger.info(
            "AD-566c: DriftScheduler started (BF-1019: last crew-wide check %s, automatic runs %s)",
            self.check_status().state, "on" if self._config.drift_check_auto_run else "off",
        )
```

**D-4.** The loop, the due test, one body for both runs, the load and the status.

SEARCH:
```python
        while self._running:
            try:
                await asyncio.sleep(self._config.drift_check_interval_seconds)
                if not self._running:
                    break
                await self._run_cycle()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("DriftScheduler cycle error")

    async def _run_cycle(self) -> None:
        """Single drift check cycle."""
        if not self._runtime:
            return

        # Get all crew agent IDs
        agent_ids = self._get_crew_agent_ids()
        if not agent_ids:
            return

        # Get registered test names for configured tiers
        test_names = [
            name for name, test in self._harness.registered_tests.items()
            if test.tier in self._drift_tiers
        ]
        if not test_names:
            return

        # Run tests for each configured tier
        for agent_id in agent_ids:
            for tier in sorted(self._drift_tiers):
                try:
                    await self._harness.run_tier(agent_id, tier, self._runtime)
                except Exception:
                    logger.debug(
                        "Drift cycle: tier %d test run failed for %s",
                        tier, agent_id[:8], exc_info=True,
                    )

        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results]
                if collective_test_names:
                    crew_reports = await self._detector.analyze_all_agents(
                        ["__crew__"], collective_test_names
                    )
                    for report in crew_reports:
                        self._latest_reports[report.agent_id] = report
                        if report.drift_detected:
                            self._emit_drift_events(report)
            except Exception:
                logger.debug("Drift cycle: collective test run failed", exc_info=True)

        # Analyze drift
        reports = await self._detector.analyze_all_agents(agent_ids, test_names)

        # Cache reports and emit events
        for report in reports:
            self._latest_reports[report.agent_id] = report
            if report.drift_detected:
                self._emit_drift_events(report)

        self._last_run_time = time.time()

    async def run_now(
        self, agent_ids: list[str] | None = None
    ) -> list[DriftReport]:
        """On-demand drift check. Returns DriftReports."""
        if not self._runtime:
            return []

        if agent_ids is None:
            agent_ids = self._get_crew_agent_ids()
        if not agent_ids:
            return []

        test_names = [
            name for name, test in self._harness.registered_tests.items()
            if test.tier in self._drift_tiers
        ]
        if not test_names:
            return []

        # Run tests for each configured tier
        for agent_id in agent_ids:
            for tier in sorted(self._drift_tiers):
                try:
                    await self._harness.run_tier(agent_id, tier, self._runtime)
                except Exception:
                    logger.debug(
                        "run_now: tier %d test failed for %s",
                        tier, agent_id[:8], exc_info=True,
                    )

        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results]
                if collective_test_names:
                    crew_reports = await self._detector.analyze_all_agents(
                        ["__crew__"], collective_test_names
                    )
                    for report in crew_reports:
                        self._latest_reports[report.agent_id] = report
                        if report.drift_detected:
                            self._emit_drift_events(report)
            except Exception:
                logger.debug("run_now: collective test run failed", exc_info=True)

        # Analyze
        reports = await self._detector.analyze_all_agents(agent_ids, test_names)
        for report in reports:
            self._latest_reports[report.agent_id] = report
            if report.drift_detected:
                self._emit_drift_events(report)

        self._last_run_time = time.time()
        return reports

    @property
    def last_run_time(self) -> float:
        """Timestamp of last completed drift check cycle."""
        return self._last_run_time
```
REPLACE:
```python
        delay = self._config.drift_check_settle_seconds
        while self._running:
            try:
                await self._sleep_fn(delay)
                if not self._running:
                    break
                # A look that raises waits one interval before the next, never a tight loop.
                delay = self._config.drift_check_interval_seconds
                if await self._automatic_run_due():
                    await self._run_cycle()
                due_in = self.check_status().due_in_seconds
                delay = max(self._config.drift_check_settle_seconds, due_in or 0.0)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("DriftScheduler cycle error")

    async def _automatic_run_due(self) -> bool:
        """True when the loop may start a crew-wide check now.

        The last check must be known (the store is read again while it is not), never run or
        stale in vessel-active time, ``drift_check_auto_run`` must be true, and the runtime must
        exist and be past a new crew's fresh-start window (its ``is_cold_start`` property).
        """
        if not self._last_run_known and not await self._load_last_run():
            return False
        status = self.check_status()
        if status.state not in ("never", "stale"):
            return False
        if not self._config.drift_check_auto_run:
            if not self._hold_logged:
                self._hold_logged = True
                logger.info(
                    "BF-1019: the crew-wide qualification check is %s; automatic runs are off "
                    "(qualification.drift_check_auto_run), so /qualify run starts one by hand",
                    status.state,
                )
            return False
        return self._runtime is not None and not self._runtime.is_cold_start

    async def _run_cycle(self) -> None:
        """One scheduled crew-wide check; ``run_now`` with no agent list does the work."""
        await self.run_now(run_kind="scheduled")

    async def run_now(
        self, agent_ids: list[str] | None = None, *, run_kind: str = "on_demand"
    ) -> list[DriftReport]:
        """On-demand drift check. Returns DriftReports.

        With ``agent_ids`` None the check covers the crew and, once it finishes, is recorded as
        the last crew-wide check, in memory and in the store. A check of named agents is not.
        A scheduled crew-wide check does not start while another crew-wide check is running: it
        returns no reports, and the loop looks again after the settling delay.
        """
        if not self._runtime:
            return []

        crew_wide = agent_ids is None
        if crew_wide and run_kind == "scheduled" and self._crew_checks_running:
            logger.info("BF-1019: a crew-wide check is running; the scheduled check waits for the next look")
            return []
        if agent_ids is None:
            agent_ids = self._get_crew_agent_ids()
        if not agent_ids:
            return []

        test_names = [
            name for name, test in self._harness.registered_tests.items()
            if test.tier in self._drift_tiers
        ]
        if not test_names:
            return []

        # No await lies between the guard above and the count below, so two starts cannot both pass it.
        if crew_wide:
            self._crew_checks_running += 1
        try:
            return await self._execute_check(agent_ids, test_names, crew_wide, run_kind)
        finally:
            if crew_wide:
                self._crew_checks_running -= 1

    async def _execute_check(
        self, agent_ids: list[str], test_names: list[str], crew_wide: bool, run_kind: str
    ) -> list[DriftReport]:
        """The work of one check: the tiers for each agent, the collective tests, the analysis and, for a crew-wide check, its record."""
        # Run tests for each configured tier
        for agent_id in agent_ids:
            for tier in sorted(self._drift_tiers):
                try:
                    await self._harness.run_tier(agent_id, tier, self._runtime)
                except Exception:
                    logger.debug(
                        "run_now: tier %d test failed for %s",
                        tier, agent_id[:8], exc_info=True,
                    )

        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results]
                if collective_test_names:
                    crew_reports = await self._detector.analyze_all_agents(
                        ["__crew__"], collective_test_names
                    )
                    for report in crew_reports:
                        self._latest_reports[report.agent_id] = report
                        if report.drift_detected:
                            self._emit_drift_events(report)
            except Exception:
                logger.debug("run_now: collective test run failed", exc_info=True)

        # Analyze
        reports = await self._detector.analyze_all_agents(agent_ids, test_names)
        for report in reports:
            self._latest_reports[report.agent_id] = report
            if report.drift_detected:
                self._emit_drift_events(report)

        if crew_wide:
            finished = self._wall_fn()
            self._last_run_wall = finished
            self._last_run_known = True
            logger.info(
                "BF-1019: crew-wide drift check finished (%s, %d agents, %d tests)",
                run_kind, len(agent_ids), len(test_names),
            )
            if self._store is not None:
                try:
                    await self._store.record_drift_check(
                        finished, run_kind=run_kind, agent_count=len(agent_ids),
                    )
                except Exception:
                    logger.warning(
                        "BF-1019: the crew-wide drift check was not recorded in the store; "
                        "after a restart it counts as not run",
                        exc_info=True,
                    )
        return reports

    async def _load_last_run(self) -> bool:
        """Read the last crew-wide check from the store; False when it cannot be read.

        A read failure is logged once per scheduler. A check this process finished is kept
        when it is later than the one the store returns.
        """
        if self._store is None:
            self._last_run_known = True
            return True
        try:
            recorded = await self._store.last_drift_check()
        except Exception:
            if not self._read_failure_logged:
                self._read_failure_logged = True
                logger.warning(
                    "BF-1019: the last crew-wide drift check could not be read; its state is "
                    "unknown and no automatic check starts until it can be read",
                    exc_info=True,
                )
            return False
        if recorded is not None and (self._last_run_wall is None or recorded > self._last_run_wall):
            self._last_run_wall = recorded
        self._last_run_known = True
        return True

    def check_status(self) -> DriftCheckStatus:
        """The crew-wide check's state, its vessel-active age and the vessel-active time until it is due."""
        interval = self._config.drift_check_interval_seconds
        age: float | None = None
        due_in: float | None = None
        if not self._last_run_known:
            state = "unknown"
        elif self._last_run_wall is None:
            state, due_in = "never", 0.0
        else:
            now = self._wall_fn()
            if self._clock is not None:
                age = self._clock.active_elapsed(self._last_run_wall, now)
            else:
                age = max(0.0, now - self._last_run_wall)
            state = "stale" if age >= interval else "fresh"
            due_in = max(0.0, interval - age)
        return DriftCheckStatus(
            state=state,
            last_run_wall=self._last_run_wall,
            active_age_seconds=age,
            due_in_seconds=due_in,
            interval_seconds=interval,
            running=self._running,
            automatic=self._config.drift_check_auto_run,
        )

    @property
    def last_run_time(self) -> float | None:
        """Wall time of the last crew-wide drift check, or None when none is recorded."""
        return self._last_run_wall
```

### Section 5: `src/probos/runtime.py`

**R-1.** The scheduler gets the started store and the vessel clock.

SEARCH:
```python
                self._drift_scheduler = DriftScheduler(
                    harness=self._qualification_harness,
                    detector=drift_detector,
                    emit_event_fn=self._emit_event,
                    config=self.config.qualification,
                    runtime=self,
                )
```
REPLACE:
```python
                self._drift_scheduler = DriftScheduler(
                    harness=self._qualification_harness,
                    detector=drift_detector,
                    emit_event_fn=self._emit_event,
                    config=self.config.qualification,
                    runtime=self,
                    store=self._qualification_store,
                    clock=self.vessel_clock,
                )
```

### Section 6: `src/probos/agents/medical/vitals_monitor.py`

**V-1.** The state and the last check on every pulse.

SEARCH:
```python
        _drift_scheduler = getattr(rt, "_drift_scheduler", None)
        if _drift_scheduler:
            _reports = _drift_scheduler.latest_reports
            if _reports:
                critical_drift = frozenset(
                    (r.agent_id, r.timestamp)
                    for r in _reports.values() if r.overall_severity == "critical"
                )
                drift_agents_warning = sum(
                    1 for r in _reports.values() if r.overall_severity == "warning"
                )
                drift_agents_critical = sum(
                    1 for r in _reports.values() if r.overall_severity == "critical"
                )
                metrics["qualification_drift_warning_count"] = drift_agents_warning
                metrics["qualification_drift_critical_count"] = drift_agents_critical
                metrics["qualification_last_check"] = _drift_scheduler.last_run_time
```
REPLACE:
```python
        _drift_scheduler = getattr(rt, "_drift_scheduler", None)
        if _drift_scheduler:
            # BF-1019: the crew-wide check's state on every pulse ("never", "fresh", "stale" or
            # "unknown") and the wall time of the last check (None when none is recorded).
            _check = _drift_scheduler.check_status()
            metrics["qualification_check_state"] = _check.state
            metrics["qualification_last_check"] = _check.last_run_wall
            _reports = _drift_scheduler.latest_reports
            if _reports:
                critical_drift = frozenset(
                    (r.agent_id, r.timestamp)
                    for r in _reports.values() if r.overall_severity == "critical"
                )
                drift_agents_warning = sum(
                    1 for r in _reports.values() if r.overall_severity == "warning"
                )
                drift_agents_critical = sum(
                    1 for r in _reports.values() if r.overall_severity == "critical"
                )
                metrics["qualification_drift_warning_count"] = drift_agents_warning
                metrics["qualification_drift_critical_count"] = drift_agents_critical
```

### Section 7: `src/probos/experience/commands/commands_qualification.py`

**C-1.** Imports.

SEARCH:
```python
from probos.cognitive.qualification import CREW_AGENT_ID

if TYPE_CHECKING:
    from probos.runtime import ProbOSRuntime
```
REPLACE:
```python
from probos.cognitive.qualification import CREW_AGENT_ID
from probos.utils import format_duration

if TYPE_CHECKING:
    from probos.cognitive.drift_detector import DriftCheckStatus
    from probos.runtime import ProbOSRuntime
```

**C-2.** One line for the check's state.

SEARCH:
```python
    if not ts:
        return "-"
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
```
REPLACE:
```python
    if not ts:
        return "-"
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _describe_check(check: DriftCheckStatus) -> str:
    """BF-1019: the crew-wide drift check's state in one line; ages are vessel-active time."""
    if check.state == "unknown":
        text = "[yellow]unknown[/yellow] (the qualification store could not be read)"
    elif check.state == "never":
        text = "[yellow]never run[/yellow] (no crew-wide check recorded)"
    elif check.state == "stale":
        text = f"[yellow]stale[/yellow] ({format_duration(check.active_age_seconds or 0.0)} since the last check)"
    else:
        text = f"[green]fresh[/green] (next due in {format_duration(check.due_in_seconds or 0.0)})"
    if not check.automatic:
        text += "  |  automatic runs off: /qualify run starts one"
    return text
```

**C-3.** The status reads `check_status()`.

SEARCH:
```python
    if scheduler:
        crew_ids = scheduler._get_crew_agent_ids()
        last_run = scheduler._last_run_time
        running = scheduler._running
        console.print(
            f"  Crew agents: [cyan]{len(crew_ids)}[/cyan]  |  "
            f"Drift scheduler: [{'green' if running else 'dim'}]"
            f"{'running' if running else 'stopped'}[/{'green' if running else 'dim'}]  |  "
            f"Last run: [dim]{_fmt_ts(last_run)}[/dim]"
        )
```
REPLACE:
```python
    if scheduler:
        crew_ids = scheduler._get_crew_agent_ids()
        check = scheduler.check_status()
        running = check.running
        console.print(
            f"  Crew agents: [cyan]{len(crew_ids)}[/cyan]  |  "
            f"Drift scheduler: [{'green' if running else 'dim'}]"
            f"{'running' if running else 'stopped'}[/{'green' if running else 'dim'}]  |  "
            f"Last run: [dim]{_fmt_ts(check.last_run_wall or 0.0)}[/dim]"
        )
        console.print(f"  Crew-wide drift check: {_describe_check(check)}")
```

### Section 8: `src/probos/cognitive/storage_declarations.py`

**S-1.** The qualification store is declared; its table set changed.

SEARCH:
```python
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
    ),
)
```
REPLACE:
```python
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
    ),
    StoreDeclaration(
        id="cognitive.qualification",
        title="Crew qualification results and the crew-wide drift check record (AD-566a, BF-1019)",
        owner_module="probos.cognitive.qualification",
        owner_symbol="QualificationStore",
        canonical_path="qualification_results.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "No delete path: the module holds no DELETE FROM. qualification_results keeps every "
            "test result, because drift analysis reads each agent's recent history against its "
            "baseline (7,225 rows on the reference vessel, per issue 1930); set_baseline updates "
            "only the is_baseline flag. drift_check_run is append-only, one small row per "
            "finished crew-wide check (weekly by default)."
        ),
        notes=(
            "Started in ProbOSRuntime.start (AD-566a); a start failure leaves the runtime without "
            "the harness and the drift scheduler. Stopped by shutdown() (step 'qualification store "
            "stop'), after the drift scheduler. BF-1019's drift_check_run is created at start when "
            "missing, so a file from before it gains the table on the next boot."
        ),
    ),
)
```

### Section 9: `docs/development/store-baseline.yaml`

**Y-1.** The declared module leaves the baseline.

SEARCH:
```yaml
  - procedure_records
- module: probos.cognitive.qualification
  tables:
  - qualification_results
- module: probos.cognitive.retrieval_practice
```
REPLACE:
```yaml
  - procedure_records
- module: probos.cognitive.retrieval_practice
```

### Section 10: `tests/test_qualify_command.py`

**T-1.** The scheduler double answers `check_status()`.

SEARCH:
```python
    scheduler._get_crew_agent_ids = MagicMock(return_value=crew_ids or ["agent-1"])
    scheduler._last_run_time = time.time() - 60
    scheduler._running = running
```
REPLACE:
```python
    scheduler._get_crew_agent_ids = MagicMock(return_value=crew_ids or ["agent-1"])
    # BF-1019: /qualify status reads the scheduler's state through check_status().
    scheduler.check_status = MagicMock(return_value=SimpleNamespace(
        state="fresh", last_run_wall=time.time() - 60, active_age_seconds=60.0,
        due_in_seconds=604740.0, interval_seconds=604800.0, running=running, automatic=False,
    ))
```

### Section 11: `tests/test_bf990_qualification_drift_alert_edge.py`

**B-1.** The scheduler double answers `check_status()`.

SEARCH:
```python
class _Scheduler:
    """The two members of ``DriftScheduler`` the Vitals Monitor reads."""

    def __init__(self, reports: dict[str, DriftReport] | None = None) -> None:
        self.reports: dict[str, DriftReport] = dict(reports or {})
        self.last_run_time = 1000.0

    @property
    def latest_reports(self) -> dict[str, DriftReport]:
        return dict(self.reports)
```
REPLACE:
```python
class _Scheduler:
    """The members of ``DriftScheduler`` the Vitals Monitor reads: ``latest_reports`` and ``check_status()``."""

    def __init__(self, reports: dict[str, DriftReport] | None = None) -> None:
        self.reports: dict[str, DriftReport] = dict(reports or {})
        self.last_run_time = 1000.0

    @property
    def latest_reports(self) -> dict[str, DriftReport]:
        return dict(self.reports)

    def check_status(self) -> MagicMock:
        """BF-1019: the two fields of ``DriftCheckStatus`` the Vitals Monitor reads."""
        return MagicMock(state="fresh", last_run_wall=self.last_run_time)
```

### Section 11a: `tests/test_ad1270e1_config_facade.py`

**T-2.** The facade baseline's pinned field count moves with the two new settings.

SEARCH:
```python
    # BF-1017 S2 (#1909) adds BridgeAlertConfig's divergence_similarity_band and divergence_standing_period (1907 -> 1909).
    assert counts["field_definitions"] == 1909  # BF-1017 S2 (#1909): 1907 -> 1909; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # BF-1017 S2 (#1909) adds BridgeAlertConfig's divergence_similarity_band and divergence_standing_period (1907 -> 1909).
    # BF-1019 (#1930) adds QualificationConfig's drift_check_settle_seconds and drift_check_auto_run (1909 -> 1911).
    assert counts["field_definitions"] == 1911  # BF-1019 (#1930): 1909 -> 1911; AD-1206 intentionally adds github_repository.
```

### Section 11b: `tests/test_ad1152_agentic_correlation.py`

**T-3.** The AD-1152 default-off golden pins the digest of the default `SystemConfig` dump after `_off_observation` has popped each field added since the golden was captured (`default_config_sha256`, `tests/test_ad1152_agentic_correlation.py:591`; the rule for the next author is `_DEFAULT_CONFIG_RULE` at `:53-60`). The two new settings are two more such fields. The broad gate of 2026-12-08 found this: three tests failed on the unpopped dump (`test_default_off_matches_pinned_base` and the two `test_default_off_golden_pins_only_descriptor_owner_platform` cases). Pop them with their defaults asserted; the golden file stays as it is.

SEARCH:
```python
    assert config["bridge_alerts"].pop("divergence_standing_period") == 86400.0
```
REPLACE:
```python
    assert config["bridge_alerts"].pop("divergence_standing_period") == 86400.0
    # BF-1019 (#1930) adds the drift check's settle delay and its consent gate after this capture. The drift scheduler is
    # started in ProbOSRuntime.start, which this observation never calls.
    assert config["qualification"].pop("drift_check_settle_seconds") == 900.0
    assert config["qualification"].pop("drift_check_auto_run") is False
```

### Section 12: `tests/test_bf1019_drift_scheduler_first_check.py` (N-1, new file, full)

```python
"""BF-1019 (#1930): the crew-wide drift check keeps its last run across restarts and reports its state.

``DriftScheduler`` slept a whole interval before its first look and kept the last check's time in
memory only, so a vessel restarted more often than the interval never ran a check. These tests drive
the real scheduler loop with a fake wall clock and a fake sleep, a real ``QualificationStore`` on a
temporary path and, for a stasis, a real ``VesselClock`` ledger. No test sleeps on the real clock and
no test calls an LLM.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import sqlite3
from contextlib import closing
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from rich.console import Console

from probos.agents.medical.vitals_monitor import VitalsMonitorAgent
from probos.cognitive.drift_detector import DriftScheduler
from probos.cognitive.qualification import QualificationStore
from probos.config import QualificationConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.substrate.vessel_clock import VesselClock
from probos.types import AgentState
from tests.test_medical_team import _MockPool, _MockRuntime

INTERVAL = 1000.0
SETTLE = 10.0
_LOGGER = "probos.cognitive.drift_detector"
_REPO = Path(__file__).resolve().parents[1]


def _config(**overrides: Any) -> QualificationConfig:
    """A one-tier check every 1000 s with a 10 s settling delay and automatic runs on."""
    values: dict[str, Any] = {
        "drift_check_interval_seconds": INTERVAL,
        "drift_check_settle_seconds": SETTLE,
        "drift_check_tiers": [1],
        "drift_check_auto_run": True,
    }
    values.update(overrides)
    return QualificationConfig(**values)


class _Harness:
    """One Tier 1 test; records each per-agent run a crew-wide check makes."""

    def __init__(self) -> None:
        self.registered_tests = {"probe_t1": SimpleNamespace(tier=1)}
        self.tier_runs: list[tuple[str, int]] = []

    async def run_tier(self, agent_id: str, tier: int, runtime: Any) -> list:
        self.tier_runs.append((agent_id, tier))
        return []

    async def run_collective(self, tier: int, runtime: Any) -> list:
        return []


class _HeldHarness(_Harness):
    """A harness whose tier runs wait on ``release``, so a test can hold a check in flight."""

    def __init__(self) -> None:
        super().__init__()
        self.release = asyncio.Event()

    async def run_tier(self, agent_id: str, tier: int, runtime: Any) -> list:
        self.tier_runs.append((agent_id, tier))
        await self.release.wait()
        return []


class _Detector:
    """Reports no drift; raises on the analysis calls numbered in ``fail_calls`` (1-based)."""

    def __init__(self, fail_calls: tuple[int, ...] = ()) -> None:
        self.calls = 0
        self.fail_calls = fail_calls

    async def analyze_all_agents(self, agent_ids: list[str], test_names: list[str]) -> list:
        self.calls += 1
        if self.calls in self.fail_calls:
            raise RuntimeError("analysis failed")
        return []


class _Runtime:
    """What the scheduler reads from the runtime: ``pools``, ``registry`` and ``is_cold_start``.

    One crew agent, registered from wall time ``crew_from``; the fresh-start window lasts until
    ``cold_until``.
    """

    def __init__(self, now: list[float], *, cold_until: float = 0.0, crew_from: float = 0.0) -> None:
        self._now = now
        self._cold_until = cold_until
        self._crew_from = crew_from
        agent = SimpleNamespace(id="agent-1", agent_type="counselor")
        self.registry = SimpleNamespace(get=lambda agent_id: agent if agent_id == "agent-1" else None)

    @property
    def pools(self) -> dict[str, Any]:
        healthy = ["agent-1"] if self._now[0] >= self._crew_from else []
        return {"bridge": SimpleNamespace(healthy_agents=healthy)}

    @property
    def is_cold_start(self) -> bool:
        return self._now[0] < self._cold_until


class _Boot:
    """One process lifetime that ends at wall time ``end``.

    Each sleep moves the fake wall clock forward by its length. A sleep that would pass ``end``
    sets the clock to ``end`` and waits until ``stop()`` cancels it.
    """

    def __init__(self, now: list[float], end: float) -> None:
        self.now = now
        self.end = end
        self.delays: list[float] = []
        self.parked = asyncio.Event()

    async def sleep(self, seconds: float) -> None:
        self.delays.append(seconds)
        if self.now[0] + seconds > self.end:
            self.now[0] = self.end
            self.parked.set()
            await asyncio.Event().wait()
        self.now[0] += seconds


class _UnreadableStore:
    """``last_drift_check`` raises while the wall clock is before ``readable_from``; records in memory."""

    def __init__(self, now: list[float], readable_from: float) -> None:
        self._now = now
        self._readable_from = readable_from
        self.recorded: list[tuple[float, str, int]] = []

    async def last_drift_check(self) -> float | None:
        if self._now[0] < self._readable_from:
            raise OSError("database is locked")
        return None

    async def record_drift_check(self, finished_at: float, *, run_kind: str, agent_count: int) -> None:
        self.recorded.append((finished_at, run_kind, agent_count))


def _scheduler(
    now: list[float],
    *,
    store: Any,
    config: QualificationConfig | None = None,
    harness: _Harness | None = None,
    runtime: Any = None,
    clock: VesselClock | None = None,
    detector: _Detector | None = None,
    sleep_fn: Any = asyncio.sleep,
) -> DriftScheduler:
    return DriftScheduler(
        harness=harness or _Harness(),
        detector=detector or _Detector(),
        config=config or _config(),
        runtime=runtime or _Runtime(now),
        store=store,
        clock=clock,
        wall_fn=lambda: now[0],
        sleep_fn=sleep_fn,
    )


async def _run_boot(now: list[float], end: float, *, store: Any, harness: _Harness, **options: Any) -> tuple[DriftScheduler, _Boot]:
    """Start a scheduler at ``now``, let its loop run until the boot ends at ``end``, then stop it."""
    boot = _Boot(now, end)
    scheduler = _scheduler(now, store=store, harness=harness, sleep_fn=boot.sleep, **options)
    await scheduler.start()
    await asyncio.wait_for(boot.parked.wait(), timeout=5.0)
    await scheduler.stop()
    return scheduler, boot


async def _status_only(now: list[float], store: Any, **options: Any) -> DriftScheduler:
    """A started scheduler with drift checks disabled: it reads the store and starts no loop."""
    scheduler = _scheduler(now, store=store, config=_config(drift_check_enabled=False, **options))
    await scheduler.start()
    return scheduler


async def _until(predicate: Any) -> None:
    """Hand control to the event loop until ``predicate()`` holds; a hang fails after 5 s of wall time."""

    async def spin() -> None:
        while not predicate():
            await asyncio.sleep(0)

    await asyncio.wait_for(spin(), timeout=5.0)


async def _store(path: Path) -> QualificationStore:
    store = QualificationStore(data_dir=path)
    await store.start()
    return store


def _recorded_rows(path: Path) -> list[tuple[float, str, int]]:
    with closing(sqlite3.connect(path / "qualification_results.db")) as raw:
        return raw.execute("SELECT finished_at, run_kind, agent_count FROM drift_check_run ORDER BY id").fetchall()


async def _qualify_status(scheduler: DriftScheduler, store: Any) -> str:
    buffer = StringIO()
    console = Console(file=buffer, width=200, force_terminal=False, color_system=None)
    runtime = SimpleNamespace(
        _qualification_harness=_Harness(), _qualification_store=store, _drift_scheduler=scheduler, registry=None,
    )
    await cmd_qualify(runtime, console, "status")
    return buffer.getvalue()


# -- the schedule ---------------------------------------------------------------------------


async def test_restarts_shorter_than_the_interval_still_run_the_check_once_it_is_overdue(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [0.0]
        harness = _Harness()
        runs: list[int] = []
        boots: list[_Boot] = []
        for end in (400.0, 800.0, 1200.0):  # three boots back to back, each shorter than the interval
            before = len(harness.tier_runs)
            _, boot = await _run_boot(now, end, store=store, harness=harness)
            runs.append(len(harness.tier_runs) - before)
            boots.append(boot)
        assert runs == [0, 0, 1]
        assert boots[0].delays == [SETTLE, INTERVAL - SETTLE]
        assert boots[2].delays == [SETTLE, 190.0, INTERVAL]
        assert await store.last_drift_check() == 1000.0
    finally:
        await store.stop()


async def test_an_overdue_check_starts_one_settling_delay_after_boot(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [5000.0]
        harness = _Harness()
        _, boot = await _run_boot(now, 6000.0, store=store, harness=harness)
        assert boot.delays == [SETTLE, INTERVAL]
        assert harness.tier_runs == [("agent-1", 1)]
        assert await store.last_drift_check() == 5010.0
    finally:
        await store.stop()


async def test_a_stasis_neither_makes_the_check_due_nor_counts_toward_the_interval(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        now = [0.0]
        harness = _Harness()
        clock_path = str(tmp_path / "vessel_clock.db")
        clock = VesselClock(db_path=clock_path, wall_fn=lambda: now[0])
        await clock.start()
        try:
            await _run_boot(now, 600.0, store=store, harness=harness, clock=clock)
        finally:
            await clock.stop()
        assert harness.tier_runs == []

        now[0] = 100_000.0  # a stasis of 99,400 s after the stop at 600
        clock = VesselClock(db_path=clock_path, wall_fn=lambda: now[0])
        await clock.start(previous_shutdown_wall=600.0)
        try:
            _, boot = await _run_boot(now, 100_500.0, store=store, harness=harness, clock=clock)
        finally:
            await clock.stop()
        assert boot.delays == [SETTLE, 390.0, INTERVAL]  # 600 active seconds had passed before the stop
        assert harness.tier_runs == [("agent-1", 1)]
        assert await store.last_drift_check() == 100_400.0
    finally:
        await store.stop()


async def test_a_new_crew_is_not_checked_until_its_fresh_start_window_ends(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness(), runtime=_Runtime(now, cold_until=25.0))
        assert boot.delays == [SETTLE, SETTLE, SETTLE, INTERVAL]
        assert await store.last_drift_check() == 30.0
    finally:
        await store.stop()


async def test_a_due_check_with_no_crew_registered_yet_looks_again_after_the_settling_delay(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness(), runtime=_Runtime(now, crew_from=15.0))
        assert boot.delays == [SETTLE, SETTLE, INTERVAL]
        assert await store.last_drift_check() == 20.0
    finally:
        await store.stop()


async def test_a_check_that_raises_is_tried_again_one_interval_later(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [0.0]
        _, boot = await _run_boot(now, 1500.0, store=store, harness=_Harness(), detector=_Detector(fail_calls=(1,)))
        assert boot.delays == [SETTLE, INTERVAL, INTERVAL]
        assert await store.last_drift_check() == 1010.0
    finally:
        await store.stop()


async def test_a_scheduled_check_does_not_start_while_a_crew_wide_check_is_running(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _HeldHarness()
        scheduler = _scheduler(now, store=store, harness=harness)
        first = asyncio.create_task(scheduler.run_now())
        await _until(lambda: len(harness.tier_runs) == 1)
        now[0] = 1010.0
        assert await asyncio.wait_for(scheduler.run_now(run_kind="scheduled"), timeout=5.0) == []
        assert harness.tier_runs == [("agent-1", 1)]
        # An on-demand check is the Captain's own request: it runs beside the first.
        second = asyncio.create_task(scheduler.run_now())
        await _until(lambda: len(harness.tier_runs) == 2)
        harness.release.set()
        await asyncio.wait_for(asyncio.gather(first, second), timeout=5.0)
        # Both have finished, so the count is back to zero and a scheduled check starts again.
        await scheduler.run_now(run_kind="scheduled")
        assert len(harness.tier_runs) == 3
        assert [kind for _, kind, _ in _recorded_rows(tmp_path)] == ["on_demand", "on_demand", "scheduled"]
    finally:
        await store.stop()


async def test_a_crew_wide_check_that_raises_is_not_counted_as_running(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _Harness()
        scheduler = _scheduler(now, store=store, harness=harness, detector=_Detector(fail_calls=(1,)))
        with pytest.raises(RuntimeError):
            await scheduler.run_now()
        assert _recorded_rows(tmp_path) == []
        await scheduler.run_now(run_kind="scheduled")
        assert len(harness.tier_runs) == 2
        assert [kind for _, kind, _ in _recorded_rows(tmp_path)] == ["scheduled"]
    finally:
        await store.stop()


async def test_a_check_of_named_agents_does_not_hold_back_a_scheduled_check(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [1000.0]
        harness = _HeldHarness()
        scheduler = _scheduler(now, store=store, harness=harness)
        named = asyncio.create_task(scheduler.run_now(["agent-1"]))
        await _until(lambda: len(harness.tier_runs) == 1)
        scheduled = asyncio.create_task(scheduler.run_now(run_kind="scheduled"))
        await _until(lambda: len(harness.tier_runs) == 2)
        harness.release.set()
        await asyncio.wait_for(asyncio.gather(named, scheduled), timeout=5.0)
        assert _recorded_rows(tmp_path) == [(1000.0, "scheduled", 1)]
    finally:
        await store.stop()


async def test_with_automatic_runs_off_a_due_check_waits_and_is_logged_once(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_LOGGER)
    store = await _store(tmp_path)
    try:
        now = [0.0]
        harness = _Harness()
        scheduler, boot = await _run_boot(now, 45.0, store=store, harness=harness, config=_config(drift_check_auto_run=False))
        assert harness.tier_runs == []
        assert boot.delays == [SETTLE] * 5
        status = scheduler.check_status()
        assert (status.state, status.automatic, status.running) == ("never", False, False)
        held = [record for record in caplog.records if "automatic runs are off" in record.getMessage()]
        assert len(held) == 1
    finally:
        await store.stop()


async def test_an_unreadable_store_reports_unknown_and_starts_no_check_until_it_reads(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    now = [0.0]
    store = _UnreadableStore(now, readable_from=25.0)
    probe = await _status_only(now, store)
    unknown = probe.check_status()
    assert (unknown.state, unknown.last_run_wall, unknown.due_in_seconds) == ("unknown", None, None)
    _, boot = await _run_boot(now, 500.0, store=store, harness=_Harness())
    assert boot.delays == [SETTLE, SETTLE, SETTLE, INTERVAL]
    assert store.recorded == [(30.0, "scheduled", 1)]
    unreadable = [record for record in caplog.records if "could not be read" in record.getMessage()]
    assert len(unreadable) == 2  # once for each scheduler, not once per look


# -- the record -----------------------------------------------------------------------------


async def test_the_last_check_survives_a_restart_through_the_store(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    now = [0.0]
    try:
        await _run_boot(now, 100.0, store=store, harness=_Harness())  # never run: checks at 10
    finally:
        await store.stop()
    restarted = await _store(tmp_path)
    try:
        scheduler = await _status_only(now, restarted)
        status = scheduler.check_status()
        assert (status.state, status.last_run_wall, status.active_age_seconds, status.due_in_seconds) == (
            "fresh", 10.0, 90.0, 910.0,
        )
        assert scheduler.last_run_time == 10.0
    finally:
        await restarted.stop()
    assert _recorded_rows(tmp_path) == [(10.0, "scheduled", 1)]


async def test_an_on_demand_crew_check_is_recorded_and_a_named_agent_check_is_not(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [50.0]
        scheduler = await _status_only(now, store)
        await scheduler.run_now(agent_ids=["agent-1"])
        assert scheduler.check_status().state == "never"
        assert await store.last_drift_check() is None
        now[0] = 60.0
        await scheduler.run_now()
        assert scheduler.check_status().state == "fresh"
        assert await store.last_drift_check() == 60.0
    finally:
        await store.stop()
    assert _recorded_rows(tmp_path) == [(60.0, "on_demand", 1)]


async def test_the_store_returns_the_last_check_written_and_nothing_before_the_first(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        assert await store.last_drift_check() is None
        await store.record_drift_check(50.0, run_kind="scheduled", agent_count=3)
        await store.record_drift_check(40.0, run_kind="on_demand", agent_count=3)  # the wall clock moved back
        assert await store.last_drift_check() == 40.0
    finally:
        await store.stop()
    unstarted = QualificationStore()  # no data directory: start() opens no database
    await unstarted.start()
    await unstarted.record_drift_check(1.0, run_kind="scheduled", agent_count=1)
    assert await unstarted.last_drift_check() is None


async def test_a_results_file_from_before_the_change_gains_the_record_table_at_start(tmp_path: Path) -> None:
    with closing(sqlite3.connect(tmp_path / "qualification_results.db")) as raw:
        raw.execute(
            "CREATE TABLE qualification_results (id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, "
            "test_name TEXT NOT NULL, tier INTEGER NOT NULL, score REAL NOT NULL, passed INTEGER NOT NULL, "
            "timestamp REAL NOT NULL, duration_ms REAL NOT NULL, is_baseline INTEGER NOT NULL DEFAULT 0, "
            "details_json TEXT NOT NULL DEFAULT '{}', error TEXT)"
        )
        raw.execute(
            "INSERT INTO qualification_results (id, agent_id, test_name, tier, score, passed, timestamp, "
            "duration_ms, is_baseline) VALUES ('r1', 'agent-1', 'probe_t1', 1, 0.8, 1, 1776000000.0, 10.0, 1)"
        )
        raw.commit()
    store = await _store(tmp_path)
    try:
        assert await store.last_drift_check() is None
        baseline = await store.get_baseline("agent-1", "probe_t1")
        assert baseline is not None and baseline.score == 0.8
        await store.record_drift_check(2.0, run_kind="scheduled", agent_count=1)
        assert await store.last_drift_check() == 2.0
    finally:
        await store.stop()


# -- the visible state ----------------------------------------------------------------------


async def test_never_stale_and_fresh_are_states_and_a_never_run_check_has_no_time(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        never_scheduler = await _status_only([2000.0], store)
        never = never_scheduler.check_status()
        assert (never.state, never.last_run_wall, never.active_age_seconds, never.due_in_seconds) == (
            "never", None, None, 0.0,
        )
        assert never_scheduler.last_run_time is None
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        stale = (await _status_only([2000.0], store)).check_status()
        assert (stale.state, stale.last_run_wall, stale.active_age_seconds, stale.due_in_seconds) == (
            "stale", 0.0, 2000.0, 0.0,
        )
        at_interval = (await _status_only([INTERVAL], store)).check_status()
        assert (at_interval.state, at_interval.due_in_seconds) == ("stale", 0.0)
        fresh = (await _status_only([INTERVAL - 1.0], store)).check_status()
        assert (fresh.state, fresh.due_in_seconds) == ("fresh", 1.0)
    finally:
        await store.stop()


async def test_the_vitals_carry_the_check_state_on_every_pulse(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        runtime = _MockRuntime(
            pools={"filesystem": _MockPool("filesystem", 3, 3)},
            trust_scores={"a1": 0.8, "a2": 0.7},
            agents=[MagicMock(state=AgentState.ACTIVE, confidence=0.9) for _ in range(3)],
        )
        runtime._drift_scheduler = await _status_only([100.0], store)
        monitor = VitalsMonitorAgent(pool="medical", runtime=runtime)
        await monitor.collect_metrics()
        assert monitor.latest_vitals["qualification_check_state"] == "never"
        assert monitor.latest_vitals["qualification_last_check"] is None
        assert "qualification_drift_critical_count" not in monitor.latest_vitals
        await store.record_drift_check(0.0, run_kind="scheduled", agent_count=1)
        runtime._drift_scheduler = await _status_only([5000.0], store)
        await monitor.collect_metrics()
        assert monitor.latest_vitals["qualification_check_state"] == "stale"
        assert monitor.latest_vitals["qualification_last_check"] == 0.0
    finally:
        await store.stop()


async def test_qualify_status_prints_the_state_and_the_manual_path(tmp_path: Path) -> None:
    store = await _store(tmp_path)
    try:
        now = [2001.0]
        never = await _status_only(now, store, drift_check_auto_run=False)
        text = await _qualify_status(never, store)
        assert "Crew-wide drift check: never run (no crew-wide check recorded)" in text
        assert "automatic runs off: /qualify run starts one" in text
        assert "Last run: -" in text
        await store.record_drift_check(1.0, run_kind="scheduled", agent_count=1)
        stale = await _status_only(now, store)
        text = await _qualify_status(stale, store)
        assert "Crew-wide drift check: stale (33m 20s since the last check)" in text
        assert "automatic runs off" not in text
        assert "Last run: 1970-01-01 00:00:01" in text
    finally:
        await store.stop()


# -- settings and wiring ---------------------------------------------------------------------


def test_the_new_settings_default_to_a_900_s_settle_and_automatic_runs_off_and_refuse_bad_values() -> None:
    config = QualificationConfig()
    assert (config.drift_check_settle_seconds, config.drift_check_auto_run, config.drift_check_interval_seconds) == (
        900.0, False, 604800.0,
    )
    for bad in (
        {"drift_check_settle_seconds": 0.0},
        {"drift_check_settle_seconds": 86401.0},
        {"drift_check_interval_seconds": 0.0},
    ):
        with pytest.raises(ValidationError):
            QualificationConfig(**bad)


def test_the_runtime_builds_the_scheduler_with_the_qualification_store_and_the_vessel_clock() -> None:
    tree = ast.parse((_REPO / "src" / "probos" / "runtime.py").read_text(encoding="utf-8"))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "DriftScheduler"
    ]
    assert len(calls) == 1
    keywords = {keyword.arg: ast.unparse(keyword.value) for keyword in calls[0].keywords}
    assert keywords["store"] == "self._qualification_store"
    assert keywords["clock"] == "self.vessel_clock"
```

### Section 13: `PROGRESS.md`

**P-1.** New entry under the title.

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1019 (2026-12-07), #1930 -- the crew-wide qualification check keeps its last run across restarts, is due on vessel-active time and reports "never", "fresh", "stale" or "unknown"; automatic runs stay off until AD-1374's disclosure.**
- **Schedule.** `DriftScheduler` (`cognitive/drift_detector.py`) slept the whole `drift_check_interval_seconds` (7 days) before its first look and kept the last check's time in memory, so a vessel restarted more often than weekly never ran one (per #1930 the newest result on the live vessel is from 2026-04-12). Each boot now reads the last crew-wide check from `QualificationStore`, looks first after `drift_check_settle_seconds` (new, 900 s), then waits for the rest of the interval on `runtime.vessel_clock` (BF-1018), so a stasis neither makes a check due nor counts toward it. A new crew's fresh-start window, a store that cannot be read and an empty crew each postpone a due check to the next look; a check that raises is tried again one interval later. A scheduled check does not start while another crew-wide check (an on-demand one) is running.
- **Record.** New table `drift_check_run` in `qualification_results.db`: one row per finished crew-wide check (wall time, `scheduled` or `on_demand`, agent count), written by the scheduled check and by `/qualify run` without a callsign. A one-agent run and a drill are not crew-wide checks. The store is now declared (`cognitive.qualification`) and its baseline row is removed.
- **Automatic runs off.** New `qualification.drift_check_auto_run`, default false, classified `consent-gate`: a qualification test reaches the crew without the trial disclosure AD-1374 (#1929) adds, which the Captain's rule of 2026-10-20 (#1123) requires. A due check waits, the scheduler logs that once, and `/qualify run` starts one by hand.
- **Visible.** The vitals carry `qualification_check_state` and `qualification_last_check` (None when no check is recorded) on every pulse; `/qualify status` prints the state, its vessel-active age and whether automatic runs are on.
- **Not in this change.** A Bridge or Medical alert for a stale check, AD-1374's disclosure, new baselines after the April results, and the unused `communication_benchmarks.frequency_hours` (the communication probes are Tier 2 tests the drift check runs). Guard: `tests/test_bf1019_drift_scheduler_first_check.py`. #1930 stays open until a crew-wide check runs on the live vessel. Contract `prompts/bf-1019-drift-scheduler-first-check.md`.
```

### Section 14: `DECISIONS.md`

**P-2.** New entry under the Era V heading.

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1019 -- the crew-wide drift check keeps its last run in the qualification store and is due on vessel-active time; automatic runs wait for AD-1374 (2026-12-07, #1930)

- **Order.** Built before AD-1374 (#1929), with automatic runs behind `qualification.drift_check_auto_run`, default false. The record, the schedule and the visible state carry no disclosure question. An automatic check would start crew-wide qualification tests without the trial disclosure the Captain's rule of 2026-10-20 requires (#1123). Rejected: automatic runs on (that starts undisclosed tests on the whole crew by schedule, which is the Captain's decision), and AD-1374 S1 first (it would hold the record and the state behind a larger slice). AD-1374 S1, or the Captain in `config/system.yaml`, turns automatic runs on.
- **Record.** One append-only table, `drift_check_run`, in `qualification_results.db`, through the store's existing connection: no new database file or connection. Only a finished crew-wide check counts (the scheduled check and `run_now()` with no agent list, which `/qualify run` calls); one-agent runs and drills do not, so they cannot keep the crew-wide check looking fresh. The last row written wins. Rejected: the newest `qualification_results` row (a drill or a one-agent run would count), and a file beside the database (outside the `ConnectionFactory`). The record begins with this change, so the live vessel reads "never" until its first check.
- **Due.** Age is `VesselClock.active_elapsed` from the last check's wall time, or wall time without a clock; due when it reaches `drift_check_interval_seconds`. A stasis adds no age. Stases before BF-1018 are not in the ledger.
- **Loop.** First look after `drift_check_settle_seconds` (900 s, in (0, 86400]); after each look the wait is the larger of the settling delay and the time until due. A due check is postponed while the store cannot be read (read again at each look, logged once), while `is_cold_start` is true and while no crew agent is registered. A check that raises is tried again one interval later. A scheduled check does not start while another crew-wide check is running (a count of crew-wide checks in flight; the loop looks again after the settling delay); an on-demand check and a check of named agents are never held back by it.
- **State.** `DriftCheckStatus`: `unknown`, `never`, `fresh` or `stale`, with the last check's wall time, its vessel-active age and the time until due. The vitals carry the state and the wall time on every pulse; `/qualify status` reads `check_status()`.
- **Baselines.** Unchanged. The first check compares against the April 2026 results, taken under other models and prompts and, where a slot's crew member changed, another agent; its drift signals measure that gap more than a change in the current crew. Whether to set new baselines after the first disclosed check is the Captain's decision.
- **Reversal.** Revert the commit; the `drift_check_run` table stays in `qualification_results.db` and nothing reads it.
```

## 7. Generated files (by their scripts only, after section 6)

- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --update-baseline`. Expected diff in `docs/development/config-facade-baseline.yaml`:
  - `QualificationConfig` gains two field rows, `drift_check_settle_seconds` (`'900.0'`) and `drift_check_auto_run` (`'False'`), after `drift_check_tiers`.
  - The `schema_sha256` of `QualificationConfig` changes. The interval's `gt` changes it too.
  - The `schema_sha256` of `SystemConfig` and `canonical_dump_sha256` change.
  - `surface_counts.field_definitions` goes 1909 to 1911, and `canonical_dump_leaves` goes 1908 to 1910.
  - No other model's row changes.
- `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py`: `docs/development/config-reference.md` gains the two rows. No other row changes.
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py`: the ledger pair.

Any other change from these scripts is a stop.

## 8. Tests

`tests/test_bf1019_drift_scheduler_first_check.py`, 20 tests:

| Group | Test | What it shows |
|---|---|---|
| Schedule | `test_restarts_shorter_than_the_interval_still_run_the_check_once_it_is_overdue` | Three back-to-back 400 s boots against a 1000 s interval: runs per boot are 0, 0, 1, at t=1000 |
| | `test_an_overdue_check_starts_one_settling_delay_after_boot` | An overdue check starts at boot + 10 s |
| | `test_a_stasis_neither_makes_the_check_due_nor_counts_toward_the_interval` | A real `VesselClock` ledger: the check runs at 600 + 400 active seconds, not at boot |
| | `test_a_new_crew_is_not_checked_until_its_fresh_start_window_ends` | `is_cold_start` postpones the check |
| | `test_a_due_check_with_no_crew_registered_yet_looks_again_after_the_settling_delay` | No crew yet: looks again after the settling delay |
| | `test_a_check_that_raises_is_tried_again_one_interval_later` | A raising check waits one interval |
| | `test_with_automatic_runs_off_a_due_check_waits_and_is_logged_once` | Automatic runs off: nothing runs, and the hold is logged once |
| | `test_an_unreadable_store_reports_unknown_and_starts_no_check_until_it_reads` | An unreadable store reports `unknown`; the check runs once the store reads |
| | `test_a_scheduled_check_does_not_start_while_a_crew_wide_check_is_running` | A held on-demand check: a scheduled one returns no reports and starts nothing; a second on-demand check still runs; the count returns to zero |
| | `test_a_crew_wide_check_that_raises_is_not_counted_as_running` | A check that raises leaves no count behind: a scheduled check runs afterwards |
| | `test_a_check_of_named_agents_does_not_hold_back_a_scheduled_check` | A held one-agent check does not block a scheduled check |
| Record | `test_the_last_check_survives_a_restart_through_the_store` | The last check survives a restart |
| | `test_an_on_demand_crew_check_is_recorded_and_a_named_agent_check_is_not` | `on_demand` is recorded; a named-agent check is not |
| | `test_the_store_returns_the_last_check_written_and_nothing_before_the_first` | The last row written wins; nothing before the first |
| | `test_a_results_file_from_before_the_change_gains_the_record_table_at_start` | An April-style file gains the table and keeps its baselines |
| Visible state | `test_never_stale_and_fresh_are_states_and_a_never_run_check_has_no_time` | Never, stale and fresh are states; a never-run check has no time |
| | `test_the_vitals_carry_the_check_state_on_every_pulse` | The vitals carry the state on every pulse |
| | `test_qualify_status_prints_the_state_and_the_manual_path` | `/qualify status` prints the state and the manual path |
| Settings and wiring | `test_the_new_settings_default_to_a_900_s_settle_and_automatic_runs_off_and_refuse_bad_values` | Defaults and validation |
| | `test_the_runtime_builds_the_scheduler_with_the_qualification_store_and_the_vessel_clock` | An AST pin on the wiring |

The wiring test is an AST pin. The cross-seam evidence is the live check in section 14.

Updated doubles:
- `tests/test_qualify_command.py::_make_scheduler`
- `tests/test_bf990_qualification_drift_alert_edge.py::_Scheduler`

Updated pin:
- `tests/test_ad1270e1_config_facade.py::test_committed_baseline_records_the_measured_surface`: `field_definitions` 1909 to 1911 (T-2).
- `tests/test_ad1152_agentic_correlation.py::_off_observation`: pops the two new settings with their defaults asserted, so the default-configuration digest of `tests/fixtures/ad1152_agentic_off_golden.json` still holds (T-3).

## 9. Gates (the orchestrator runs all of them)

### 9.1 Oracle tree
- Each SEARCH occurs exactly once at its turn, and the new file does not exist at the base.
- A/B: the new file on the base fails every test except the AST pin's first assertion. Causes:
  - The base `DriftScheduler` takes no `store` keyword.
  - The base store has no `record_drift_check`.
  - The base vitals and `/qualify` lack the state.
- On the candidate all 20 pass.

### 9.2 Focused checks on the candidate

```text
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1019_drift_scheduler_first_check.py tests/test_ad566c_drift_detection.py tests/test_ad566e_collective_tests.py tests/test_qualify_command.py tests/test_bf990_qualification_drift_alert_edge.py tests/test_ad1185_config_profiles.py tests/test_ad1256_store_registry.py tests/test_ad1270e1_config_facade.py tests/test_ad1346_admission_store_census.py tests/test_issue1419_failed_start_rollback.py tests/test_ad1152_agentic_correlation.py -n 0 -q
rg -l -g 'test_*.py' -e 'DriftScheduler' -e 'DriftCheckStatus' -e 'QualificationStore' -e 'QualificationConfig' -e 'VitalsMonitorAgent' -e 'cmd_qualify' -e 'drift_check_' -e '_drift_scheduler' -e 'storage_declarations' tests
d:/ProbOS/.venv/Scripts/pytest.exe <each file the rg command lists> -n 8 -q
d:/ProbOS/.venv/Scripts/python.exe scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_profiles.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_facade.py --check
d:/ProbOS/.venv/Scripts/python.exe scripts/gen_config_reference.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check
```

How the set was built:
- The `rg` line lists every test file that names a changed symbol. At the base it lists 42 files.
- The first line adds the checkers' own tests, and `tests/test_ad1152_agentic_correlation.py`, whose golden pins the digest of the whole default `SystemConfig` dump: a change that adds a configuration field adds that file to its focused command (the broad gate of 2026-12-08 found it, with 3 failures at the first gate of this change).
- Limit: a test that reaches the scheduler only through a booted runtime, without naming a symbol, is not listed. `test_issue1419_failed_start_rollback.py` is added by hand for that reason.

Retriage a parallel failure at `-n 0`.

Expected counts:
- Store registry: declarations=29, store modules=75, undeclared=46, baselined=46.
- Architecture: srp-size=93, layer-import=0, db-connect=30, unowned-task=13, all unchanged.
- Methods: `DriftScheduler` 14 (was 10), `QualificationStore` 11 (was 9).

### 9.3 Mutation rows

Rules for the rows:
- One mutation at a time; restore the file byte for byte after each.
- A locator is a whole stripped line of the candidate, and occurs once unless an ordinal is given.

| ID | File | Line (stripped) | Becomes | Killed by |
|---|---|---|---|---|
| M1 | drift_detector | `delay = self._config.drift_check_settle_seconds` | `delay = self._config.drift_check_interval_seconds` | overdue-after-boot, restarts |
| M2 | drift_detector | `delay = self._config.drift_check_interval_seconds` | (deleted) | raises-one-interval |
| M3 | drift_detector | `delay = max(self._config.drift_check_settle_seconds, due_in or 0.0)` | `delay = self._config.drift_check_settle_seconds` | restarts (`boots[0].delays`) |
| M4 | drift_detector | `if status.state not in ("never", "stale"):` | `if status.state not in ("never", "stale", "fresh"):` | restarts |
| M5 | drift_detector | `if not self._config.drift_check_auto_run:` | `if False:` | automatic-runs-off |
| M6 | drift_detector | `return self._runtime is not None and not self._runtime.is_cold_start` | `return self._runtime is not None` | new-crew window |
| M7 | drift_detector | `if not self._last_run_known and not await self._load_last_run():` | `if False:` | unreadable store |
| M8 | drift_detector | `if not self._hold_logged:` | `if True:` | automatic-runs-off (log count) |
| M9 | drift_detector | `crew_wide = agent_ids is None` | `crew_wide = True` | on-demand vs named |
| M10 | drift_detector | the `await self._store.record_drift_check(` statement (3 lines) | `pass` | survives-restart, restarts |
| M11 | drift_detector | `await self._load_last_run()` | (deleted) | survives-restart, states |
| M12 | drift_detector | `self._last_run_known = True` (3rd of 3) | (deleted) | survives-restart |
| M13 | drift_detector | `if recorded is not None and (self._last_run_wall is None or recorded > self._last_run_wall):` | `if False:` | restarts, survives-restart |
| M14 | drift_detector | `if not self._read_failure_logged:` | `if True:` | unreadable store (log count) |
| M15 | drift_detector | `age = self._clock.active_elapsed(self._last_run_wall, now)` | `age = max(0.0, now - self._last_run_wall)` | stasis |
| M16 | drift_detector | `state = "stale" if age >= interval else "fresh"` | the same with `>` | states (at the interval), restarts |
| M17 | drift_detector | `due_in = max(0.0, interval - age)` | `due_in = interval` | states, restarts |
| M18 | qualification | `"SELECT finished_at FROM drift_check_run ORDER BY id DESC LIMIT 1"` | the same with `ASC` | last written wins |
| M19 | vitals_monitor | `metrics["qualification_check_state"] = _check.state` | (deleted) | vitals |
| M20 | vitals_monitor | `metrics["qualification_last_check"] = _check.last_run_wall` | (deleted) | vitals |
| M21 | runtime | `store=self._qualification_store,` (2nd of 2) | (deleted) | wiring |
| M22 | runtime | `clock=self.vessel_clock,` (1st of 3) | (deleted) | wiring |
| M23 | config | `drift_check_settle_seconds: float = Field(default=900.0, gt=0.0, le=86400.0)` | `drift_check_settle_seconds: float = 900.0` | settings |
| M24 | config | `drift_check_auto_run: bool = False` | `drift_check_auto_run: bool = True` | settings; `test_ad1185_config_profiles.py::test_the_measured_census_matches_the_manifest_header` |
| M25 | commands_qualification | `if not check.automatic:` | `if False:` | qualify status |
| M26 | drift_detector | `if crew_wide and run_kind == "scheduled" and self._crew_checks_running:` | `if False:` | overlap |
| M27 | drift_detector | `self._crew_checks_running -= 1` | (deleted) | overlap, raises-not-counted |
| M28 | drift_detector | the two lines `if crew_wide:` and `self._crew_checks_running += 1` | `self._crew_checks_running += 1` | named-agents-not-held |
| M29 | drift_detector | `if crew_wide and run_kind == "scheduled" and self._crew_checks_running:` | `if crew_wide and self._crew_checks_running:` | overlap (the second on-demand check) |

### 9.4 The gate
`d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1019 --receipt logs/gates/bf-1019.receipt.json`, once, on the committed head.

## 10. Diff Reviewer: properties to verify

**What the change claims:**
- The last crew-wide check survives a restart.
- The check is due on vessel-active time.
- An overdue check starts one settling delay after boot, and only when `drift_check_auto_run` is true.
- The state is visible.
- A scheduled crew-wide check does not start while another crew-wide check is running.

**Consumers that must accept it:**
- `VitalsMonitorAgent.collect_metrics`
- `/qualify status` and `/qualify run`
- `QualificationStore.start` on an existing April file
- The store-registry, config-profile and config-facade checkers

**Properties:**
1. **The loop's waits.** No path sleeps `drift_check_interval_seconds` before the first look. The first wait is the settling delay. Every later wait is `max(settle, due_in or 0.0)`, except after a raise, when it is the interval.
2. **When an automatic check starts.** Only when all of these hold:
   - the last check is known;
   - its state is `never` or `stale`;
   - `drift_check_auto_run` is true;
   - the runtime is not None;
   - `is_cold_start`, read as a property and not called, is false.
3. **What gets recorded.** Only `run_now` with `agent_ids is None` sets `_last_run_wall` and writes the store. A failed write logs at WARNING and keeps the in-memory time.
4. **Age and state.** `check_status` uses `active_elapsed` when a clock is present. `stale` means age >= interval. `never` and `unknown` carry None times; `never` has `due_in` 0.0 and `unknown` has None.
5. **The store.** It appends through the existing `self._db`: no new connect call, no UPDATE and no DELETE on `drift_check_run`. `last_drift_check` orders by `id DESC`.
6. **Vitals.** Both keys are set on every pulse when a scheduler exists. The `qualification_drift_*` keys and BF-990's edge logic are byte-identical inside `if _reports:`.
7. **Private state.** No `_last_run_time` reference remains in `src`. `/qualify status` reads `check_status()`.
8. **Settings and their records.**
   - The defaults are 900.0 and False, with the validation in K-1.
   - The census numbers equal the base numbers plus the one flag.
   - The flag row's kind is `consent-gate`.
   - The declaration's fields are true of the code.
   - Exactly one baseline row is removed.
9. **Out of scope.** The probes, the harness, `cognitive_agent.py` and AD-1374's scope are unchanged.
10. **No overlap.** A scheduled crew-wide check does not start while another crew-wide check is running, however it was started; the count of crew-wide checks in flight is back to zero when a check ends, raises or is cancelled; an on-demand check and a check of named agents are never held back by it.

## 11. What this does NOT change

- Probe texts, `QualificationHarness`, the drill calendar and its checker, and the communication benchmarks' content.
- AD-1374's disclosure and labelled trace.
- `communication_benchmarks.frequency_hours`: it stays, and a follow-up removes it together with its `config/system.yaml` line.
- Baselines.
- A manual crew-wide check that starts while a scheduled one runs: it is not refused, as before.
- A Bridge or Medical alert for a stale check: a follow-up using the BF-1009 pattern, after AD-1374 S1.
- `config/system.yaml`: no key is added. The defaults apply.

## 12. Tracking

- `PROGRESS.md` and `DECISIONS.md`: section 6.
- The ledger pair: section 7.

Follow-ups for the orchestrator to file:
1. A stale-check Bridge alert.
2. Removal of `frequency_hours`.
3. The Captain's re-baseline decision after the first disclosed check.
4. A note on #1929: the AD-628i S2 drill checker already runs drills automatically.

## 13. PR body

```text
Drift scheduler keeps its last crew-wide check across restarts and reports its state

What is true at main: no qualification test has run on the live vessel since 2026-04-12. The DriftScheduler slept its whole interval (7 days) before its first look and kept the last check's time in memory, so every restart started the week again.

This change:
- records each finished crew-wide check (the scheduled one and /qualify run) in a new drift_check_run table of qualification_results.db, and reads it at boot;
- measures the interval in vessel-active time (BF-1018's clock), so a stasis neither makes a check due nor counts toward it;
- looks first 900 s after boot (drift_check_settle_seconds), then when the rest of the interval has passed;
- reports the state (never, fresh, stale, unknown) in the vitals on every pulse and in /qualify status;
- declares the qualification store in the store registry and classifies the new flag as a consent gate.

Automatic runs stay off (qualification.drift_check_auto_run, default false): a qualification test reaches the crew without the trial disclosure AD-1374 (#1929) adds. After the restart the vessel reports the check as never run and starts none by itself; /qualify run starts one by hand.

Refs #1930. The issue stays open: its live criterion needs a check to run on the vessel, which waits on the Captain's choice. The orchestrator ends it by hand.
```

## 14. Live check (after the Captain's restart)

**Read on the first boot:**
1. The log line `AD-566c: DriftScheduler started (BF-1019: last crew-wide check never, automatic runs off)`.
2. In `%LOCALAPPDATA%\ProbOS\data\qualification_results.db`, `SELECT COUNT(*) FROM drift_check_run` returns 0. The table exists.
3. `/qualify status` shows `Crew-wide drift check: never run (no crew-wide check recorded)  |  automatic runs off: /qualify run starts one`.
4. The vitals show `qualification_check_state` `never` and `qualification_last_check` null.

**After the Captain's choice** (`drift_check_auto_run: true` and a restart, or a `/qualify run`):
- One `drift_check_run` row: `scheduled` within about 900 s of boot, or `on_demand`.
- New `qualification_results` rows with a timestamp after the boot.
- The log line `BF-1019: crew-wide drift check finished (...)`.
- The vitals state `fresh`.

Post the readings on #1930.

**Tell the Captain about the baselines:**
- The first check compares against the April 2026 baselines, measured under other models and prompts. Where a slot's crew member has changed since April, it compares against another agent.
- Expect drift alerts that measure that gap.
- After the first disclosed check, he chooses whether to set new baselines from it. The April rows are kept either way.

## 15. Verified Against Codebase (2026-12-07, base `554c67e9`)

```text
drift_detector.py:21          from typing import Any, Callable
drift_detector.py:261-297     class DriftScheduler, __init__, start
drift_detector.py:313-322     the loop sleeps drift_check_interval_seconds first
drift_detector.py:378,:433    self._last_run_time = time.time()
drift_detector.py:436-439     last_run_time property
drift_detector.py:447-452     crew ids are slot ids
qualification.py:122-143      _SCHEMA; :153-183 start() executescript + BF-711 ALTER
qualification.py:255-268      get_history
config.py:3650-3658           drift settings; Field used at :3631
runtime.py:2274-2283          @property is_cold_start
runtime.py:3076               self.vessel_clock = VesselClock(...) (Phase 4)
runtime.py:3178-3180          QualificationStore started
runtime.py:3263-3281          DriftScheduler built and started
cognitive_services.py:647     vessel_clock.start()
shutdown.py:2016-2021         drift scheduler stop, before :2031-2037 store stop and :2052-2059 clock stop
vessel_clock.py:152-155       active_elapsed(since_wall, now_wall)
vitals_monitor.py:189-205     qualification metrics inside if _reports:
commands_qualification.py:94-104   status reads _last_run_time, _running; :129 run_now()
storage_declarations.py:290-315    last declaration (drill calendar)
store-baseline.yaml:52-56     probos.cognitive.qualification row
check_store_registry.py:55-57 baseline-table-drift rule
config-profiles.yaml:15-26, :359-367   census; enforcement_enabled row
check_config_profiles.py:88-98         VALID_KINDS includes consent-gate
test_ad1185_config_profiles.py:864-866 census default_false test
config-facade-baseline.yaml:2980-3003  QualificationConfig row
crew_utils.py:58-76           counselor is crew
test_medical_team.py:37-102   _MockPool, _MockRuntime
test_bf990...py:45-54         _Scheduler double
test_qualify_command.py:88-94 _make_scheduler
test_ad1152_agentic_correlation.py:53-60, :200-383, :591  _DEFAULT_CONFIG_RULE, _off_observation pops, default_config_sha256 (added 2026-12-08, after the first broad gate)
```

## 16. Absence Verified (2026-12-07)

```text
CLAIM: nothing in src reads communication_benchmarks.frequency_hours
RUN:   Grep frequency_hours in src
FOUND: config_models/integrations.py:564 (the field only)
HOLDS: yes

CLAIM: no src reader of last_run_time or _last_run_time besides vitals and /qualify
RUN:   Grep run_now\(|last_run_time|_last_run_time|qualification_last_check (repo, prompts excluded)
FOUND: vitals_monitor.py:205, commands_qualification.py:97, drift_detector.py itself; tests only otherwise
HOLDS: yes

CLAIM: AD-1374 is not implemented
RUN:   Grep AD-1374 in src/**/*.py
FOUND: none
HOLDS: yes

CLAIM: no test pins the qualification store's table list or the store-declaration count
RUN:   Grep sqlite_master|_SCHEMA in the qualification tests; Grep declaration counts in tests
FOUND: none for qualification.py
HOLDS: yes

CLAIM (added 2026-12-08, after the first broad gate): only the facade baseline test (T-2) and the AD-1152 golden (T-3) pin the default SystemConfig dump
RUN:   the broad gate at head 19752127: 61,009 passed, 190 skipped, 3 failed
FOUND: the 3 failures are the AD-1152 golden's (the default-configuration digest); no other test failed on the two new settings
HOLDS: yes, for that head; the same three tests fail alone at -n 0 in 6 s
```

## 17. Prior Art and Blind Spots

**Internal prior work:**
- AD-628i S1 (`DECISIONS.md:33`): due times on vessel-active time. **Adopted.**
- BF-1018's clock (`DECISIONS.md:41-42`). **Adopted.**
- BF-1009's AD-580 alert pattern (raise once per level, `is_suppressed`, `resolve_alert`). **Deferred to the alert follow-up.**

**External prior art:** systemd `Persistent=true` stores the last trigger time on disk and fires one catch-up run at boot, not a replay of every missed run. **Adopted:** a persisted last run and one catch-up run, with a settling delay before it. **Differs on purpose:** systemd counts powered-off time; here a stasis adds no age, as #1930 asks. Sources:
- https://manpages.debian.org/buster/systemd/systemd.timer.5.en.html
- https://wiki.archlinux.org/index.php/Systemd/Timers

**Reference projects** (`docs/research/reference-projects.md`, judged on 2026-12-07): none bears on a persisted catch-up timer. The overdue rows were considered and deferred; none was examined, so no row update.

**Blind spots:**
- Undisclosed automatic drill runs already exist (AD-628i S2).
- The first check's drift compares against April. This includes slot reuse after crew resets.
- A check whose every test errored still counts as a check.
- Stases before BF-1018 count as active time.
- Host suspend counts as active time (BF-1018).

## 18. Acceptance Criteria

- The 20 new tests and every focused file pass.
- All checkers pass with the expected counts.
- The mutation rows are killed.
- The generated files change only as section 7 says.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 19. Check again at build time

- Each SEARCH of section 6 counts 1 at its turn.
- `qualification.drift_check_auto_run` is absent from `docs/development/config-profiles.yaml` before F-3.
- The census numbers still read 450, 230, 220, 86 and 144.
- `docs/development/store-baseline.yaml` still holds the qualification row.
- `DECISIONS.md` and `PROGRESS.md` anchors occur once.
