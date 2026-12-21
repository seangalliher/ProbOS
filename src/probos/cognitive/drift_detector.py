"""AD-566c: Drift Detection Pipeline.

Statistical drift detection for the Crew Qualification Battery.
Periodically runs Tier 1 tests, computes z-scores against historical
baselines, and routes alerts to Counselor (2σ) and Bridge (3σ).

Classes:
    DriftSignal  — result of drift analysis for one agent+test pair
    DriftReport  — aggregated drift analysis for one agent across all tests
    DriftDetector — statistical engine (z-scores from QualificationStore)
    DriftScheduler — periodic runner + event emission + cooldown
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Awaitable, Callable

from probos.cognitive.qualification_notice import notice_was_given

if TYPE_CHECKING:
    from probos.cognitive.qualification import QualificationStore
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DriftSignal:
    """Result of drift analysis for one agent+test pair."""

    agent_id: str
    test_name: str
    current_score: float
    baseline_score: float
    mean_score: float
    std_dev: float
    z_score: float
    direction: str       # "improved" | "stable" | "declined"
    severity: str        # "normal" | "warning" | "critical"
    sample_count: int
    drift_type: str = "unclassified"  # AD-567c: "specialization" | "concerning" | "unclassified"


@dataclass(frozen=True)
class DriftReport:
    """Aggregated drift analysis for one agent across all tests."""

    agent_id: str
    timestamp: float
    signals: list[DriftSignal]  # type: ignore[type-arg]
    overall_severity: str       # worst severity across all signals
    drift_detected: bool        # any signal at warning or critical


# ---------------------------------------------------------------------------
# Severity ordering helper
# ---------------------------------------------------------------------------

_SEVERITY_ORDER = {"normal": 0, "warning": 1, "critical": 2}


def _worst_severity(severities: list[str]) -> str:
    """Return the most severe level from a list."""
    worst = "normal"
    for s in severities:
        if _SEVERITY_ORDER.get(s, 0) > _SEVERITY_ORDER.get(worst, 0):
            worst = s
    return worst


# ---------------------------------------------------------------------------
# DriftDetector — statistical engine
# ---------------------------------------------------------------------------


class DriftDetector:
    """Statistical drift detection engine.

    Computes z-scores from QualificationStore history and classifies
    drift severity against configurable sigma thresholds.
    """

    def __init__(
        self,
        store: Any,  # QualificationStore
        config: Any,  # QualificationConfig
        anchor_profile_cache: dict[str, Any] | None = None,  # AD-567c: agent_id → AnchorProfile
        hebbian_router: Any = None,  # AD-567c: for domain detection
    ) -> None:
        self._store = store
        self._config = config
        self._anchor_profiles = anchor_profile_cache or {}
        self._hebbian_router = hebbian_router

    async def analyze_agent(
        self, agent_id: str, test_names: list[str]
    ) -> DriftReport:
        """Compute drift signals for an agent across specified tests."""
        signals: list[DriftSignal] = []

        for test_name in test_names:
            signal = await self._analyze_single(agent_id, test_name)
            signals.append(signal)

        severities = [s.severity for s in signals]
        overall = _worst_severity(severities)

        return DriftReport(
            agent_id=agent_id,
            timestamp=time.time(),
            signals=signals,
            overall_severity=overall,
            drift_detected=overall in ("warning", "critical"),
        )

    async def analyze_all_agents(
        self, agent_ids: list[str], test_names: list[str]
    ) -> list[DriftReport]:
        """Run drift analysis for multiple agents."""
        reports = []
        for agent_id in agent_ids:
            try:
                report = await self.analyze_agent(agent_id, test_names)
                reports.append(report)
            except Exception:
                logger.debug(
                    "Drift analysis failed for %s", agent_id[:8], exc_info=True
                )
        return reports

    async def _analyze_single(
        self, agent_id: str, test_name: str
    ) -> DriftSignal:
        """Analyze drift for a single agent+test pair."""
        window = self._config.drift_history_window
        history = await self._store.get_history(
            agent_id, test_name, limit=window
        )

        # BF-711: a run that measured nothing is not a data point about the
        # agent. Left in, an LLM outage lands a run of 0.0 scores in the window
        # and drift reports "declined" for a crew that never changed -- the
        # Captain then distrusts a system that is working, at the moment it is
        # hardest to check. Filtered here rather than at the store so the rows
        # stay available for forensics.
        history = [r for r in history if not getattr(r, "inconclusive", False)]
        # BF-992 (992-R1): a skipped result measured nothing either. The skip helpers of memory_probes,
        # domain_tests, collective_tests and the recall probe pass at a fixed score without setting
        # inconclusive, so a window of them made any first real score read as drift (|z| = sqrt(k)).
        # Read from details so rows already stored are covered without a migration.
        history = [
            r for r in history
            if not (isinstance(getattr(r, "details", None), dict) and r.details.get("skipped") is True)
        ]
        # AD-1374 S1 (#1929): a result measured with the session notice and one measured without it saw different
        # prompts, so the newest result is compared only with its own population. With no notice ever given every
        # row is in one population and the window is the base's.
        if history:
            newest_noticed = notice_was_given(history[0])
            history = [r for r in history if notice_was_given(r) == newest_noticed]

        # Get baseline
        baseline = await self._store.get_baseline(agent_id, test_name)
        baseline_score = baseline.score if baseline else 0.0

        sample_count = len(history)

        if sample_count == 0:
            return DriftSignal(
                agent_id=agent_id,
                test_name=test_name,
                current_score=0.0,
                baseline_score=baseline_score,
                mean_score=0.0,
                std_dev=0.0,
                z_score=0.0,
                direction="stable",
                severity="normal",
                sample_count=0,
            )

        current_score = history[0].score  # newest first
        scores = [r.score for r in history]

        # Compute statistics
        mean_score = sum(scores) / len(scores)
        variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
        std_dev = math.sqrt(variance)

        # Guard against zero std_dev
        if std_dev < 1e-9:
            z_score = 0.0
        else:
            z_score = (current_score - mean_score) / std_dev

        # Direction from baseline comparison
        delta = current_score - baseline_score
        if abs(delta) < self._config.significance_threshold:
            direction = "stable"
        elif delta > 0:
            direction = "improved"
        else:
            direction = "declined"

        # Severity classification
        if sample_count < self._config.drift_min_samples:
            severity = "normal"  # insufficient data
        elif abs(z_score) >= self._config.drift_critical_sigma:
            severity = "critical"
        elif abs(z_score) >= self._config.drift_warning_sigma:
            severity = "warning"
        else:
            severity = "normal"

        # AD-567c: Drift type classification
        drift_type = "unclassified"
        if direction == "declined" and severity in ("warning", "critical"):
            profile = self._anchor_profiles.get(agent_id)
            mean_anchor_conf = getattr(profile, "mean_confidence", 0.5) if profile else 0.5

            # Check if declining test is outside agent's primary domain
            is_out_of_domain = False
            if self._hebbian_router:
                try:
                    # Find top intent types for this agent by Hebbian weight
                    all_w = self._hebbian_router.get_all_weights()
                    agent_intents: list[tuple[str, float]] = []
                    for (src, tgt, rel), w in all_w.items():
                        if rel == "intent" and tgt == agent_id:
                            agent_intents.append((src, w))
                    agent_intents.sort(key=lambda x: x[1], reverse=True)
                    top_intents = [name for name, _ in agent_intents[:3]]
                    if top_intents and test_name not in top_intents:
                        is_out_of_domain = True
                except Exception:
                    pass  # Hebbian lookup failure is non-fatal

            if mean_anchor_conf >= 0.6 and is_out_of_domain:
                drift_type = "specialization"
            elif mean_anchor_conf < 0.4:
                drift_type = "concerning"

        return DriftSignal(
            agent_id=agent_id,
            test_name=test_name,
            current_score=current_score,
            baseline_score=baseline_score,
            mean_score=round(mean_score, 4),
            std_dev=round(std_dev, 4),
            z_score=round(z_score, 4),
            direction=direction,
            severity=severity,
            sample_count=sample_count,
            drift_type=drift_type,
        )


# ---------------------------------------------------------------------------
# DriftScheduler — periodic runner
# ---------------------------------------------------------------------------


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
        self._last_check: dict[str, float] = {}  # "agent_id:test_name" → ts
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

    async def stop(self) -> None:
        """Stop the periodic drift check loop."""
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("AD-566c: DriftScheduler stopped")

    async def _run_loop(self) -> None:
        """Main loop — follows ProactiveCognitiveLoop pattern."""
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

        # AD-1428 S4 (#2076): a registered test whose drift_analysis is False (the hidden-profile trial probe) still
        # runs and its rows are stored and shown, timeout rows included, but neither analysis below reads it, so none
        # of its scores reaches the drift events or the latest reports.
        excluded = {
            name for name, test in self._harness.registered_tests.items()
            if getattr(test, "drift_analysis", True) is False
        }
        # Run Tier 3 collective tests once (not per-agent)
        if 3 in self._drift_tiers:
            try:
                collective_results = await self._harness.run_collective(3, self._runtime)
                collective_test_names = [r.test_name for r in collective_results if r.test_name not in excluded]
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
        reports = await self._detector.analyze_all_agents(
            agent_ids, [name for name in test_names if name not in excluded]
        )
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

    @property
    def latest_reports(self) -> dict[str, DriftReport]:
        """Most recent DriftReport per agent_id. For VitalsMonitor."""
        return dict(self._latest_reports)

    def _get_crew_agent_ids(self) -> list[str]:
        """Enumerate active crew agent slot IDs from runtime.

        Returns slot IDs (agent.id), NOT sovereign IDs. The qualification
        probes need slot IDs to look up agents in the registry. Each probe
        resolves to sovereign_id internally for episode seeding (BF-138 D2).
        """
        try:
            from probos.crew_utils import is_crew_agent

            ids = []
            pools = getattr(self._runtime, "pools", {})
            registry = getattr(self._runtime, "registry", None)
            for pool in pools.values():
                for aid in getattr(pool, "healthy_agents", []):
                    agent = registry.get(aid) if registry else None
                    if agent and is_crew_agent(agent):
                        ids.append(agent.id)
            return ids
        except Exception:
            logger.debug("Failed to enumerate crew agents", exc_info=True)
            return []

    def _emit_drift_events(self, report: DriftReport) -> None:
        """Emit QUALIFICATION_DRIFT_DETECTED events for warning/critical signals."""
        if not self._emit_event_fn:
            return

        now = time.time()
        for signal in report.signals:
            if signal.severity not in ("warning", "critical"):
                continue

            cooldown_key = f"{signal.agent_id}:{signal.test_name}"
            last = self._last_check.get(cooldown_key, 0.0)
            if now - last < self._config.drift_cooldown_seconds:
                continue  # cooldown active

            self._last_check[cooldown_key] = now

            try:
                from probos.events import EventType

                self._emit_event_fn(
                    EventType.QUALIFICATION_DRIFT_DETECTED,
                    {
                        "agent_id": signal.agent_id,
                        "test_name": signal.test_name,
                        "z_score": signal.z_score,
                        "severity": signal.severity,
                        "current_score": signal.current_score,
                        "mean_score": signal.mean_score,
                        "baseline_score": signal.baseline_score,
                        "direction": signal.direction,
                        "sample_count": signal.sample_count,
                        "drift_type": signal.drift_type,
                    },
                )
            except Exception:
                logger.debug("Failed to emit drift event", exc_info=True)
