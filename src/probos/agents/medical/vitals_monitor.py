"""VitalsMonitorAgent — continuous health pulse for the medical pool (AD-290).

Subclasses HeartbeatAgent to collect system-wide health metrics every heartbeat
cycle.  When thresholds are breached, broadcasts a ``medical_alert`` intent
for the Diagnostician to triage.

No LLM calls — pure metric collection.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from typing import Any

from probos.substrate.heartbeat import HeartbeatAgent
from probos.types import (
    AgentState,
    CapabilityDescriptor,
    IntentDescriptor,
    IntentMessage,
)

logger = logging.getLogger(__name__)


class VitalsMonitorAgent(HeartbeatAgent):
    agent_type = "vitals_monitor"
    tier = "core"
    default_capabilities = [
        CapabilityDescriptor(can="vitals_monitor", detail="Continuous system health monitoring"),
    ]
    intent_descriptors = [
        IntentDescriptor(
            name="medical_alert",
            params={
                "severity": "warning or critical",
                "metric": "metric name that breached threshold",
                "current_value": "current metric value",
                "threshold": "threshold that was breached",
                "affected": "pool name or agent IDs affected",
            },
            description="Alert the medical team of a health anomaly",
        ),
    ]
    initial_confidence = 0.95
    # BF-990 (#1839): the critical drift reports, as (agent_id, report timestamp), that the last pulse held.
    # In memory only, like the drift scheduler's cache it mirrors. A class-level default: the value is replaced,
    # never mutated, and an agent built without __init__ (tests/test_bf069_llm_health.py) reads it too.
    _critical_drift_held: frozenset[tuple[str, float]] = frozenset()
    # BF-990: sends of that alert for one critical set before an undelivered edge is used up. The bus does
    # not raise for a handler that failed or timed out: it returns [] or a failed result.
    _DRIFT_ALERT_SENDS = 3
    _critical_drift_misses: int = 0

    def __init__(self, pool: str = "medical", interval: float = 5.0, **kwargs: Any) -> None:
        super().__init__(pool=pool, interval=interval, **kwargs)
        self._runtime = kwargs.get("runtime")
        self._window: deque[dict[str, Any]] = deque(maxlen=kwargs.get("window_size", 12))
        self._pool_health_min: float = kwargs.get("pool_health_min", 0.5)
        self._trust_floor: float = kwargs.get("trust_floor", 0.3)
        self._health_floor: float = kwargs.get("health_floor", 0.6)
        self._max_trust_outliers: int = kwargs.get("max_trust_outliers", 3)

    def _trust_outliers(self, trust_network: Any, scores: dict[str, float]) -> list[str]:
        """Agents below the trust floor on evidence, not on their starting prior (BF-879).

        A record with no observations still holds the prior it was created
        with. Self-designed agents, federation peers, paired devices and
        unverified ARD entities all start at the probationary Beta(1, 3) =
        0.25, below the default floor. Counting them reported every unproven
        newcomer as degraded, and once more than ``max_trust_outliers`` of
        them existed, broadcast a ``medical_alert`` on every heartbeat until
        they had earned trust above the floor.

        ``TrustRecord.observations`` measures evidence against Beta(2, 2), so
        it reads exactly zero at every shipped prior below the floor: each
        sums to 4. A record does not store its prior, so for other priors the
        test is approximate. A configured probationary prior summing to more
        than 4 is counted from birth, and one summing to less is counted only
        once its evidence exceeds the shortfall. The same holds for the
        network's own prior. Only the amount of evidence is tested, not its
        direction: an agent lifted by a success too small to clear the floor
        is still reported.

        The evidence test only works where a failure can reach the record.
        At or below the hard trust floor (AD-558) the network absorbs
        failures and leaves the record unchanged, so there an agent is
        counted on its score alone, as before BF-879. The default hard floor,
        0.05, is below every shipped prior. A hard floor raised to a prior's
        mean counts every agent born at that prior, and the alert repeats on
        every heartbeat.
        """
        outliers: list[str] = []
        for agent_id, score in scores.items():
            if score >= self._trust_floor:
                continue
            record = trust_network.get_record(agent_id)
            if (
                record is not None
                and record.observations <= 0
                and not trust_network.absorbs_failure_at(score)
            ):
                continue
            outliers.append(agent_id)
        return outliers

    async def collect_metrics(self) -> dict[str, Any]:
        """Collect system-wide health metrics."""
        metrics: dict[str, Any] = {
            "pulse": self._pulse_count,
            "agent_id": self.id,
            "timestamp": time.time(),
        }

        rt = self._runtime
        if rt is None:
            return metrics

        # Pool health ratios
        pool_health: dict[str, float] = {}
        for pool_name, pool in rt.pools.items():
            target = pool.target_size
            active = len([
                a for a in pool.healthy_agents
                if (getattr(a, "state", None) == AgentState.ACTIVE
                    if hasattr(a, "state") else True)
            ])
            pool_health[pool_name] = active / target if target > 0 else 1.0
        metrics["pool_health"] = pool_health

        # Trust statistics
        scores = rt.trust_network.all_scores()
        if scores:
            score_vals = list(scores.values())
            metrics["trust_mean"] = sum(score_vals) / len(score_vals)
            metrics["trust_min"] = min(score_vals)
            metrics["trust_outliers"] = self._trust_outliers(rt.trust_network, scores)
        else:
            metrics["trust_mean"] = 1.0
            metrics["trust_min"] = 1.0
            metrics["trust_outliers"] = []

        # Dream state
        if rt.dream_scheduler:
            metrics["is_dreaming"] = rt.dream_scheduler._is_dreaming if hasattr(rt.dream_scheduler, "_is_dreaming") else False
        else:
            metrics["is_dreaming"] = False

        # Attention queue depth
        if hasattr(rt, "attention") and rt.attention:
            metrics["attention_queue"] = rt.attention.queue_size
        else:
            metrics["attention_queue"] = 0

        # Overall system health (mean confidence of ACTIVE agents)
        all_agents = rt.registry.all()
        active_confs = [
            a.confidence for a in all_agents
            if getattr(a, "state", None) == AgentState.ACTIVE
        ]
        metrics["system_health"] = (
            sum(active_confs) / len(active_confs) if active_confs else 1.0
        )

        # AD-557: Cached emergence metrics (read-only from last dream cycle)
        emergence_engine = getattr(rt, "emergence_metrics_engine", None)
        if emergence_engine:
            snap = emergence_engine.latest_snapshot
            if snap:
                metrics["emergence_capacity"] = snap.emergence_capacity
                metrics["coordination_balance"] = snap.coordination_balance

        # AD-555: Notebook quality metrics
        _quality_engine = getattr(rt, "_notebook_quality_engine", None)
        if _quality_engine:
            _qs = _quality_engine.latest_snapshot
            if _qs:
                metrics["notebook_quality"] = round(_qs.system_quality_score, 3)
                metrics["notebook_entries"] = _qs.total_entries
                metrics["notebook_stale_rate"] = round(_qs.stale_entry_rate, 3)

        # AD-566c: Qualification drift metrics
        # BF-990 (#1839): each critical report's identity, for the alert's edge. Kept out of
        # ``metrics``: ``scan_now`` returns the window as ``recent_history`` and ``info()`` reports
        # the last metrics.
        critical_drift: frozenset[tuple[str, float]] = frozenset()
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

        # BF-069: LLM proxy health
        llm_health: dict[str, Any] = {"overall": "unknown", "tiers": {}}
        llm_client = getattr(rt, 'llm_client', None)
        if llm_client and hasattr(llm_client, 'get_health_status'):
            llm_health = llm_client.get_health_status()
        metrics["llm_health"] = llm_health

        # Store in sliding window
        self._window.append(metrics)

        # Check thresholds and emit alerts
        await self._check_thresholds(metrics, rt, critical_drift=critical_drift)

        return metrics

    async def scan_now(self) -> dict[str, Any]:
        """On-demand metric snapshot for the Diagnostician (AD-350).

        Unlike the periodic heartbeat, this does NOT check thresholds or
        emit alerts — it simply collects and returns the current metrics.
        """
        metrics: dict[str, Any] = {
            "pulse": self._pulse_count,
            "agent_id": self.id,
            "timestamp": time.time(),
        }

        rt = self._runtime
        if rt is None:
            return metrics

        # Pool health ratios
        pool_health: dict[str, float] = {}
        for pool_name, pool in rt.pools.items():
            target = pool.target_size
            active = len([
                a for a in pool.healthy_agents
                if (getattr(a, "state", None) == AgentState.ACTIVE
                    if hasattr(a, "state") else True)
            ])
            pool_health[pool_name] = active / target if target > 0 else 1.0
        metrics["pool_health"] = pool_health

        # Trust statistics
        scores = rt.trust_network.all_scores()
        if scores:
            score_vals = list(scores.values())
            metrics["trust_mean"] = sum(score_vals) / len(score_vals)
            metrics["trust_min"] = min(score_vals)
            metrics["trust_outliers"] = self._trust_outliers(rt.trust_network, scores)
        else:
            metrics["trust_mean"] = 1.0
            metrics["trust_min"] = 1.0
            metrics["trust_outliers"] = []

        # Dream state
        if rt.dream_scheduler:
            metrics["is_dreaming"] = rt.dream_scheduler._is_dreaming if hasattr(rt.dream_scheduler, "_is_dreaming") else False
        else:
            metrics["is_dreaming"] = False

        # Attention queue depth
        if hasattr(rt, "attention") and rt.attention:
            metrics["attention_queue"] = rt.attention.queue_size
        else:
            metrics["attention_queue"] = 0

        # Overall system health
        all_agents = rt.registry.all()
        active_confs = [
            a.confidence for a in all_agents
            if getattr(a, "state", None) == AgentState.ACTIVE
        ]
        metrics["system_health"] = (
            sum(active_confs) / len(active_confs) if active_confs else 1.0
        )

        # Include recent window history if available
        if self._window:
            metrics["recent_history"] = list(self._window)

        return metrics

    async def _check_thresholds(
        self,
        metrics: dict[str, Any],
        rt: Any,
        *,
        critical_drift: frozenset[tuple[str, float]] = frozenset(),
    ) -> None:
        """Check metrics against thresholds and broadcast alerts if breached.

        Every alert repeats on each pulse while its condition holds, except the qualification
        drift alert (BF-990, #1839): ``critical_drift`` is the set of critical reports held now,
        as ``(agent_id, report timestamp)``, and that alert fires only when it holds one the last
        pulse did not. An alert that no handler confirmed is sent again on the next pulse, up to
        ``_DRIFT_ALERT_SENDS`` sends for one critical set.
        """
        alerts: list[dict[str, Any]] = []

        # Pool health check
        for pool_name, ratio in metrics.get("pool_health", {}).items():
            if pool_name == "medical":
                continue  # Don't alert on ourselves
            if ratio < self._pool_health_min:
                alerts.append({
                    "severity": "critical" if ratio < 0.25 else "warning",
                    "metric": "pool_health",
                    "current_value": ratio,
                    "threshold": self._pool_health_min,
                    "affected": pool_name,
                    "timestamp": metrics["timestamp"],
                })

        # Trust outliers
        outliers = metrics.get("trust_outliers", [])
        if len(outliers) > self._max_trust_outliers:
            alerts.append({
                "severity": "warning",
                "metric": "trust_outlier",
                "current_value": len(outliers),
                "threshold": self._max_trust_outliers,
                "affected": outliers,
                "timestamp": metrics["timestamp"],
            })

        # System health
        sys_health = metrics.get("system_health", 1.0)
        if sys_health < self._health_floor:
            alerts.append({
                "severity": "critical" if sys_health < 0.3 else "warning",
                "metric": "system_health",
                "current_value": sys_health,
                "threshold": self._health_floor,
                "affected": "system",
                "timestamp": metrics["timestamp"],
            })

        # BF-069: LLM proxy health alerts
        llm_health = metrics.get("llm_health", {})
        llm_overall = llm_health.get("overall", "unknown")
        if llm_overall == "offline":
            alerts.append({
                "severity": "critical",
                "metric": "llm_health",
                "current_value": "offline",
                "threshold": "operational",
                "affected": "llm_proxy",
                "alert": "LLM proxy offline — all tiers unreachable",
                "timestamp": metrics["timestamp"],
            })
        elif llm_overall == "degraded":
            unreachable_tiers = [
                t for t, info in llm_health.get("tiers", {}).items()
                if info.get("status") == "unreachable"
            ]
            if unreachable_tiers:
                alerts.append({
                    "severity": "warning",
                    "metric": "llm_health",
                    "current_value": "degraded",
                    "threshold": "operational",
                    "affected": "llm_proxy",
                    "alert": f"LLM proxy degraded — tier(s) unreachable: {', '.join(unreachable_tiers)}",
                    "timestamp": metrics["timestamp"],
                })

        # AD-566c: Qualification drift critical alert.
        # BF-990 (#1839): edge-triggered. The drift scheduler holds each report until its next run
        # (weekly), so a level check sent this alert on every pulse and the Diagnostician spent an
        # LLM call on each. It fires when a critical report appears that the last pulse did not
        # hold. The memory is replaced on every pulse, so a pulse holding none re-arms it. An alert
        # that no handler confirmed re-arms it too, for at most ``_DRIFT_ALERT_SENDS`` sends.
        previous_drift = self._critical_drift_held
        self._critical_drift_held = critical_drift
        if critical_drift - previous_drift:
            drift_critical = len(critical_drift)
            alerts.append({
                "severity": "warning",
                "metric": "qualification_drift",
                "current_value": drift_critical,
                "threshold": 0,
                "affected": "qualification",
                "alert": f"{drift_critical} agent(s) showing critical qualification drift",
                "timestamp": metrics["timestamp"],
            })
        else:
            self._critical_drift_misses = 0

        # Broadcast alerts via intent bus
        for alert_data in alerts:
            intent = IntentMessage(
                intent="medical_alert",
                params=alert_data,
            )
            try:
                results = await rt.intent_bus.broadcast(intent, timeout=5.0)
                delivered = any(r.success for r in results)
            except Exception as e:
                logger.debug("Failed to broadcast medical alert: %s", e)
                delivered = False
            if alert_data["metric"] == "qualification_drift":
                # BF-990: the bus returns [] for a handler that timed out and a failed result for one
                # that raised, so "delivered" is a successful result, not the absence of an exception.
                self._critical_drift_misses = 0 if delivered else self._critical_drift_misses + 1
                if 0 < self._critical_drift_misses < self._DRIFT_ALERT_SENDS:
                    self._critical_drift_held = previous_drift
                elif self._critical_drift_misses:
                    logger.warning(
                        "Qualification drift alert undelivered after %d sends; not retried until the critical reports change",
                        self._critical_drift_misses,
                    )
                    self._critical_drift_misses = 0

    @property
    def window(self) -> list[dict[str, Any]]:
        """Return the sliding window of recent metrics."""
        return list(self._window)

    # ------------------------------------------------------------------
    # AD-514: Public API
    # ------------------------------------------------------------------

    @property
    def latest_vitals(self) -> dict | None:
        """Return the most recent vitals snapshot, or None."""
        if self._window:
            return self._window[-1]
        return None

    @property
    def vitals_window(self) -> list:
        """Return a copy of the vitals history window."""
        return list(self._window)
