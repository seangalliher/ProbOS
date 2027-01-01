"""Bridge Alerts — proactive notifications to Ward Room & Captain (AD-410).

Monitors ship systems (VitalsMonitor, EmergentDetector, BehavioralMonitor,
TrustNetwork) and posts significant events to the Ward Room as threads.
Crew agents respond naturally via existing AD-407d mechanics.

AD-580: Alert resolution feedback loop — dismiss/resolve/mute suppression.

No LLM calls — purely mechanical threshold checking with deduplication.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from probos import bridge_alert_state

if TYPE_CHECKING:
    from probos.identity_instances import InstanceFinding
    from probos.knowledge.records_git_reading import RecordsGitReading

logger = logging.getLogger(__name__)

# AD-1270 (#1324): what of an event's payload a Night Orders alert may carry.
_NIGHT_ORDERS_SUBJECT_MAX = 64
_NIGHT_ORDERS_DETAIL_MAX = 500

# BF-1009 (#1895): the Ship's Records history alert. One key per level of probos.knowledge.records_git_reading
# ("warn", "fail"), so a worse reading raises again and each level is muted on its own.
RECORDS_HISTORY_KEYS: dict[str, str] = {"warn": "records_history:attention", "fail": "records_history:stopped"}
#: Where the operator's steps for a stopped records history are written (BF-957's issue).
RECORDS_OPERATOR_STEPS_URL = "https://github.com/seangalliher/ProbOS/issues/1760"


def _records_commit_date(timestamp: int | None) -> str:
    """BF-1009: the last commit's date for the records-history alert; never raises.

    A timestamp the host cannot show (win32's ``gmtime`` raises ``OSError`` past the year 3000; other hosts overflow)
    is given as its number, so the alert is still built.
    """
    if timestamp is None:
        return "not read"
    try:
        return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(timestamp))
    except (OverflowError, OSError, ValueError):
        return f"timestamp {timestamp}, not a date this host can show"


def _score_text(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f"{value:.2f}"
    return "?"


def divergence_dedup_key(divergence_data: Mapping[str, Any]) -> str:
    """AD-1427 S2a (#2075): the dedup key ``check_divergence`` gives an AD-554 divergence (BF-124, BF-1017 D2).

    ``divergence:<agents>:<topic>``: the distinct agents, sorted and joined by ":", when the scan's agent list has
    two or more items, else "unknown"; the topic as given, or "unknown" when the scan has no topic key. The
    working-memory holder reports under it, and passes it to each hold when it has at most S1's
    ``MAX_DIVERGENCE_KEY_CHARS`` characters (``cognitive/divergence_conflicts.py``).
    """
    topic = divergence_data.get("divergence_topic", "unknown")
    agents = divergence_data.get("divergence_agents", [])
    _agents = ":".join(sorted(set(agents))) if len(agents) >= 2 else "unknown"
    return f"divergence:{_agents}:{topic}"


@dataclass
class _DivergenceStanding:
    """BF-1017 (#1909): the standing advisory of one divergence key, in memory (S4 persists it).

    Times are the service clock's. ``departments``, ``similarity`` and ``raised_at`` are those of the last raise;
    ``last_detected`` is the last detection that reached the rule. ``thread_id`` (BF-1017 S3) is the Ward Room
    thread of the advisory: an update's record starts with the thread of the record it replaces, and
    ``record_divergence_post`` sets it to a string that ``post_bridge_alert`` returned (None for the empty string).
    ``update_unposted`` (AD-1427 S3, #2075) is True on a record ``record_divergence_post`` put back after the failed
    post of the update that replaced it; ``check_divergence`` does not hold a raise judged against such a record.
    The mark ends with its record; it is not compared or shown, and ``bridge_alert_state`` does not write it.
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
    thread_id: str | None = None
    update_unposted: bool = field(default=False, compare=False, repr=False)

    def raise_reason(
        self, now: float, similarity: float, departments: tuple[str, ...], band: float, standing_period: float
    ) -> str | None:
        """Why a detection past the cooldown raises again, or None to hold it (BF-1017 D3)."""
        if now - self.last_detected >= standing_period:
            return "new"
        if abs(similarity - self.similarity) > band:
            return "similarity"
        if departments != self.departments:
            return "departments"
        if now - self.raised_at >= standing_period:
            return "standing"
        return None

    def update_note(self, reason: str) -> str:
        """The clause an update's detail ends with; empty for a new advisory."""
        if reason == "similarity":
            return f" [update: similarity was {self.similarity:.2f} at the last raise]"
        if reason == "departments":
            return f" [update: departments were {', '.join(self.departments)}]"
        if reason == "standing":
            return " [update: still standing]"
        return ""


class AlertSeverity(str, Enum):
    """Bridge Alert severity levels."""
    INFO = "info"          # Department channel, no Captain notification
    ADVISORY = "advisory"  # All Hands, info notification to Captain
    ALERT = "alert"        # All Hands, action_required notification to Captain


@dataclass
class BridgeAlert:
    """A single bridge alert ready for delivery."""
    id: str
    severity: AlertSeverity
    source: str              # "vitals_monitor", "emergent_detector", etc.
    alert_type: str          # "pool_health_warning", "trust_drop", etc.
    title: str
    detail: str
    department: str | None   # For info-severity routing to department channel
    dedup_key: str
    timestamp: float = field(default_factory=time.time)
    related_agent_id: str | None = None
    related_pool: str | None = None
    # BF-1017 S3 (#1909): the Ward Room thread the router tries first for an update.
    thread_id: str | None = None


class BridgeAlertService:
    """Evaluates monitoring signals and produces alerts for Ward Room + notifications.

    The service itself does NOT post to the Ward Room — it returns BridgeAlert
    objects that the caller delivers via ``WardRoomRouter.deliver_bridge_alert``.
    """

    # BF-691/BF-712: class-level default so an instance built with
    # ``__new__`` -- which several test doubles do, hand-mirroring the
    # constructor's attributes -- still has a working clock. ``__init__``
    # overrides it per instance. ``staticmethod`` so a plain function set here
    # later is not bound as a method.
    _clock: Callable[[], float] = staticmethod(time.monotonic)
    # BF-1017 S4 (#1909): no state file for an instance built with ``__new__``; ``_state_detected`` and
    # ``_write_state`` return before they read another attribute.
    _state_path: Path | None = None

    def __init__(
        self,
        cooldown_seconds: float = 300,
        trust_drop_threshold: float = 0.15,
        trust_drop_alert_threshold: float = 0.25,
        resolve_clean_period: float = 3600.0,
        default_dismiss_duration: float = 14400.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        divergence_similarity_band: float = 0.15,
        divergence_standing_period: float = 86400.0,
        state_path: Path | None = None,
        wall_clock: Callable[[], float] = time.time,
        state_write_interval: float = 60.0,
    ) -> None:
        # BF-691/BF-712: every suppression decision here is a comparison against
        # elapsed time. Tests previously drove it by sleeping past a 20ms clean
        # period with a 10ms margin, which a scheduling delay under `-n 16`
        # routinely exceeded. Injecting the clock follows the CrewSessionService
        # and WorkPermitStore precedent and lets time be advanced exactly.
        self._clock = clock
        self._cooldown = cooldown_seconds
        self._trust_drop_threshold = trust_drop_threshold
        self._trust_drop_alert = trust_drop_alert_threshold
        self._resolve_clean_period = resolve_clean_period
        self._default_dismiss_duration = default_dismiss_duration
        self._recent: dict[str, float] = {}     # dedup_key -> monotonic timestamp
        self._alert_log: list[BridgeAlert] = []
        self._max_log = 200
        # #1969 F2: the ring-log entry of each records-history key built since resolve_alert last saw that key.
        self._records_history_logged: dict[str, BridgeAlert] = {}

        # AD-580: Suppression state
        self._dismissed: dict[str, float] = {}   # dedup_key -> expiry monotonic timestamp
        self._resolved: dict[str, float] = {}    # dedup_key -> resolved-at monotonic timestamp
        self._muted: set[str] = set()            # permanently muted keys
        self._last_detected: dict[str, float] = {}  # dedup_key -> last detection monotonic timestamp

        # BF-1017 (#1909): one standing divergence advisory per key (check_divergence; resolve_alert ends it).
        self._divergence_band = divergence_similarity_band
        self._divergence_standing_period = divergence_standing_period
        self._divergence_standing: dict[str, _DivergenceStanding] = {}
        # BF-1017 S3: alert id -> (the raise's record, the record it replaced), until record_divergence_post.
        self._divergence_in_flight: dict[str, tuple[_DivergenceStanding, _DivergenceStanding | None]] = {}
        # BF-1017 S4 (#1909): the state file (None: memory only), its wall clock, and the write throttle.
        self._state_path = state_path
        self._wall_clock = wall_clock
        self._state_write_interval = state_write_interval
        self._state_written_at = float("-inf")  # service clock time of the last write attempt
        if state_path is not None:
            self._load_state(state_path)

    def _should_emit(self, dedup_key: str) -> bool:
        """Check dedup cache. Returns True if alert should fire."""
        now = self._clock()
        # AD-580: Check suppression before time-based dedup.
        # BF-1024: and before recording this detection, so a key marked done measures its clean
        # period from the previous detection. The stamp below is written whatever the answer.
        suppressed = self._is_suppressed(dedup_key)
        # AD-580: Always track detection timestamp (independent of emission)
        self._last_detected[dedup_key] = now
        self._state_detected(dedup_key)  # BF-1017 S4: a throttled write for a key marked done or standing
        if suppressed:
            return False
        last = self._recent.get(dedup_key)
        if last is not None and now - last < self._cooldown:
            return False
        self._recent[dedup_key] = now
        # Prune expired entries
        cutoff = now - self._cooldown * 2
        self._recent = {k: v for k, v in self._recent.items() if v > cutoff}
        return True

    def _record(self, alert: BridgeAlert) -> None:
        """Add alert to the ring buffer log."""
        self._alert_log.append(alert)
        if len(self._alert_log) > self._max_log:
            self._alert_log = self._alert_log[-self._max_log:]

    # --- AD-580: Alert suppression ---

    def _is_suppressed(self, dedup_key: str) -> bool:
        """Check if a dedup_key is currently suppressed."""
        now = self._clock()

        # Muted — indefinite suppression
        if dedup_key in self._muted:
            return True

        # Dismissed — time-limited suppression
        expiry = self._dismissed.get(dedup_key)
        if expiry is not None:
            if now < expiry:
                return True
            # Expired — clean up
            del self._dismissed[dedup_key]

        # Resolved — suppressed unless clean period has elapsed with no detection
        resolved_at = self._resolved.get(dedup_key)
        if resolved_at is not None:
            last_det = self._last_detected.get(dedup_key, resolved_at)
            # If the pattern was detected after resolution, the clean period
            # hasn't started yet. Clean period starts from the last detection.
            gap = now - last_det
            if gap < self._resolve_clean_period:
                # Still within clean period or pattern still active → suppress
                return True
            # Clean period elapsed with no detection → allow re-fire
            del self._resolved[dedup_key]

        return False

    def dismiss_alert(self, dedup_key: str, duration_seconds: float | None = None) -> None:
        """Suppress an alert type for a specified duration (default 4 hours)."""
        duration = duration_seconds if duration_seconds is not None else self._default_dismiss_duration
        self._dismissed[dedup_key] = self._clock() + duration
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert dismissed: %s for %.0fs", dedup_key, duration)

    def resolve_alert(self, dedup_key: str) -> None:
        """Mark an alert as resolved. Re-fires only after a clean detection period."""
        self._resolved[dedup_key] = self._clock()
        # BF-1017: a key marked done loses its standing divergence advisory; its next raise opens a new one.
        self._divergence_standing.pop(dedup_key, None)
        self._records_history_logged.pop(dedup_key, None)  # #1969 F2: the key's next build is a new log entry
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert resolved: %s", dedup_key)

    def mute_alert(self, dedup_key: str) -> None:
        """Indefinitely suppress an alert type until unmuted."""
        self._muted.add(dedup_key)
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert muted: %s", dedup_key)

    def unmute_alert(self, dedup_key: str) -> None:
        """Remove indefinite suppression for an alert type."""
        self._muted.discard(dedup_key)
        self._write_state()  # BF-1017 S4 (#1909)
        logger.info("Alert unmuted: %s", dedup_key)

    def is_suppressed(self, dedup_key: str) -> bool:
        """BF-1009: whether AD-580 suppresses ``dedup_key`` now, without recording a detection.

        Muted, dismissed, or resolved within the clean period. ``_should_emit`` records a detection on each call,
        suppressed or not, after it checks (BF-1024), so a producer that asks it on each recheck of a lasting
        condition keeps a resolved key suppressed for as long as each gap that ``_is_suppressed`` measures, from
        the previous detection, stays below ``resolve_clean_period``. A producer that keeps its own state
        (``RecordsHistoryWatch``) asks this first and calls its ``check_*`` only when ``is_suppressed`` returns
        False; ``_should_emit`` still applies the cooldown.
        """
        return self._is_suppressed(dedup_key)

    def list_suppressed(self) -> list[dict]:
        """Return all currently suppressed alert keys with mode and expiry."""
        now = self._clock()
        result: list[dict] = []

        for key, expiry in self._dismissed.items():
            remaining = expiry - now
            if remaining > 0:
                result.append({
                    "dedup_key": key, "mode": "dismissed",
                    "remaining_seconds": round(remaining, 1),
                })

        for key, resolved_at in self._resolved.items():
            last_det = self._last_detected.get(key, resolved_at)
            gap = now - last_det
            result.append({
                "dedup_key": key, "mode": "resolved",
                "clean_gap_seconds": round(gap, 1),
                "clean_period_needed": self._resolve_clean_period,
            })

        for key in self._muted:
            result.append({"dedup_key": key, "mode": "muted"})

        return result

    def find_matching_keys(self, pattern: str) -> list[str]:
        """Find dedup keys matching a pattern (exact or substring).

        Returns exact match first if found, otherwise all substring matches.
        """
        # Collect all known keys from recent emissions + suppression state
        all_keys: set[str] = set()
        all_keys.update(self._recent.keys())
        all_keys.update(self._dismissed.keys())
        all_keys.update(self._resolved.keys())
        all_keys.update(self._muted)
        all_keys.update(self._last_detected.keys())

        if pattern in all_keys:
            return [pattern]

        matches = [k for k in sorted(all_keys) if pattern in k]
        return matches

    # --- BF-1017 S4 (#1909): the state file (probos.bridge_alert_state) ---

    def save_state(self) -> None:
        """Write the state file now (``startup/shutdown.py`` calls it). Without a state path it does nothing."""
        self._write_state()

    def _state_detected(self, dedup_key: str) -> None:
        """``_should_emit`` stamped a detection of ``dedup_key``. Write when the key is marked done or standing and the
        last write attempt is at least ``state_write_interval`` old on the service clock."""
        if self._state_path is None:
            return
        if dedup_key not in self._resolved and dedup_key not in self._divergence_standing:
            return
        if self._clock() - self._state_written_at < self._state_write_interval:
            return
        self._write_state()

    def _settled_standing(self) -> dict[str, _DivergenceStanding]:
        """The standing records, each raise whose post is unreported (``_divergence_in_flight``) replaced by the record
        it replaced, followed until a reported record or None (the key is then left out)."""
        replaced_by = {id(raised): replaced for raised, replaced in self._divergence_in_flight.values()}
        settled: dict[str, _DivergenceStanding] = {}
        for key, record in self._divergence_standing.items():
            current: _DivergenceStanding | None = record
            while current is not None and id(current) in replaced_by:
                current = replaced_by[id(current)]
            if current is not None:
                settled[key] = current
        return settled

    def _write_state(self) -> None:
        """Drop the lapsed standing records, then write the state file. Encode and write failures are logged at
        WARNING; the next write tries again."""
        if self._state_path is None:
            return
        try:
            now = self._clock()
            lapsed = [
                key
                for key, record in self._divergence_standing.items()
                if now - record.last_detected >= self._divergence_standing_period
            ]
            for key in lapsed:
                del self._divergence_standing[key]
            standing = self._settled_standing()
            kept = set(self._resolved) | set(standing)
            state = bridge_alert_state.AlertState(
                dismissed=dict(self._dismissed),
                resolved=dict(self._resolved),
                muted=set(self._muted),
                last_detected={key: self._last_detected[key] for key in kept if key in self._last_detected},
                standing={
                    key: bridge_alert_state.StandingFields(
                        departments=record.departments,
                        similarity=record.similarity,
                        raised_at=record.raised_at,
                        last_detected=record.last_detected,
                        thread_id=record.thread_id,
                    )
                    for key, record in standing.items()
                },
            )
            document = bridge_alert_state.encode(state, wall_now=self._wall_clock(), mono_now=now)
        except Exception:
            logger.warning("BF-1017 S4: the Bridge Alert state was not encoded; the next write tries again", exc_info=True)
            return
        self._state_written_at = now
        bridge_alert_state.save(self._state_path, document)

    def _load_state(self, path: Path) -> None:
        """Fill the maps from the state file (``bridge_alert_state.load`` returns an empty state for a file it cannot
        use)."""
        state = bridge_alert_state.load(path, wall_now=self._wall_clock(), mono_now=self._clock())
        self._dismissed.update(state.dismissed)
        self._resolved.update(state.resolved)
        self._muted.update(state.muted)
        self._last_detected.update(state.last_detected)
        for key, fields in state.standing.items():
            self._divergence_standing[key] = _DivergenceStanding(
                departments=fields.departments,
                similarity=fields.similarity,
                raised_at=fields.raised_at,
                last_detected=fields.last_detected,
                thread_id=fields.thread_id,
            )

    # --- Signal processors ---

    def check_vitals(self, vitals_data: dict) -> list[BridgeAlert]:
        """Process VitalsMonitor snapshot data. Returns alerts to emit.

        Expected vitals_data keys:
            pool_health: dict[str, float]   -- pool_name -> health ratio (0-1)
            system_health: float | None     -- overall system health (0-1)
            trust_outlier_count: int        -- number of agents below trust floor
        """
        alerts: list[BridgeAlert] = []

        # Pool health checks
        for pool_name, health in vitals_data.get("pool_health", {}).items():
            if health < 0.25:
                key = f"pool_health_critical:{pool_name}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ALERT,
                        source="vitals_monitor", alert_type="pool_health_critical",
                        title=f"Pool '{pool_name}' Critical \u2014 {int(health * 100)}% capacity",
                        detail=(
                            f"Pool '{pool_name}' has dropped to {int(health * 100)}% of target capacity. "
                            f"Agents may be degraded or failing to spawn."
                        ),
                        department="engineering", dedup_key=key,
                        related_pool=pool_name,
                    )
                    self._record(a)
                    alerts.append(a)
            elif health < 0.5:
                key = f"pool_health_warning:{pool_name}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ADVISORY,
                        source="vitals_monitor", alert_type="pool_health_warning",
                        title=f"Pool '{pool_name}' Degraded \u2014 {int(health * 100)}% capacity",
                        detail=f"Pool '{pool_name}' is running at {int(health * 100)}% of target capacity.",
                        department="engineering", dedup_key=key,
                        related_pool=pool_name,
                    )
                    self._record(a)
                    alerts.append(a)

        # System health checks
        sys_health = vitals_data.get("system_health")
        if sys_health is not None:
            if sys_health < 0.3:
                key = "system_health_critical"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ALERT,
                        source="vitals_monitor", alert_type="system_health_critical",
                        title=f"System Health Critical \u2014 {sys_health:.2f}",
                        detail=(
                            f"Overall system health has dropped to {sys_health:.2f}. "
                            f"Multiple agent pools may be affected."
                        ),
                        department=None, dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)
            elif sys_health < 0.6:
                key = "system_health_warning"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ADVISORY,
                        source="vitals_monitor", alert_type="system_health_warning",
                        title=f"System Health Warning \u2014 {sys_health:.2f}",
                        detail=f"Overall system health is at {sys_health:.2f}.",
                        department=None, dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)

        # Trust outlier checks
        outlier_count = vitals_data.get("trust_outlier_count", 0)
        if outlier_count > 3:
            key = f"trust_outliers:{outlier_count}"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()), severity=AlertSeverity.ADVISORY,
                    source="vitals_monitor", alert_type="trust_outliers",
                    title=f"Multiple Trust Outliers Detected ({outlier_count} agents)",
                    detail=(
                        f"{outlier_count} agents are below the trust floor. "
                        f"This may indicate systemic task difficulty or environmental changes."
                    ),
                    department=None, dedup_key=key,
                )
                self._record(a)
                alerts.append(a)

        return alerts

    def check_trust_change(
        self, agent_id: str, old_score: float, new_score: float,
    ) -> BridgeAlert | None:
        """Check if a trust change is significant enough to alert.

        Args:
            agent_id: The agent whose trust changed.
            old_score: Trust score before the change.
            new_score: Trust score after the change.

        Returns:
            A BridgeAlert if the drop exceeds the threshold, else None.
        """
        drop = old_score - new_score
        if drop < self._trust_drop_threshold:
            return None

        if drop >= self._trust_drop_alert:
            severity = AlertSeverity.ALERT
            alert_type = "trust_drop_alert"
        else:
            severity = AlertSeverity.ADVISORY
            alert_type = "trust_drop_advisory"

        key = f"trust_drop:{agent_id}"
        if not self._should_emit(key):
            return None

        a = BridgeAlert(
            id=str(uuid.uuid4()), severity=severity,
            source="trust_network", alert_type=alert_type,
            title=f"Trust Drop \u2014 {agent_id[:20]} ({old_score:.2f} \u2192 {new_score:.2f})",
            detail=f"Agent {agent_id} experienced a trust drop of {drop:.2f} in a single event.",
            department=None, dedup_key=key,
            related_agent_id=agent_id,
        )
        self._record(a)
        return a

    def check_night_orders_escalation(
        self, trigger: str, details: dict[str, Any],
    ) -> BridgeAlert | None:
        """AD-471 / AD-1270 (#1324): the alert that pages the Captain under Night Orders.

        ALERT severity, so delivery posts to the ship channel and raises an
        ``action_required`` notification. Deduplicated per trigger and subject
        (the build id or the agent id) and suppressible like every alert (AD-580).
        Only the subject, the scores and a bounded message reach the text.
        """
        subject = str(details.get("build_id") or details.get("agent_id") or "")[:_NIGHT_ORDERS_SUBJECT_MAX]
        key = f"night_orders:{trigger}:{subject}" if subject else f"night_orders:{trigger}"
        if not self._should_emit(key):  # AD-580: cooldown, dismiss, resolve and mute apply
            return None
        if trigger == "trust_drop":
            detail = (
                f"Agent {subject or 'unknown'} fell below the conn trust floor "
                f"({_score_text(details.get('old_score'))} \u2192 {_score_text(details.get('new_score'))}) "
                "while Night Orders were set."
            )
        else:
            message = str(details.get("message") or details.get("error") or "no detail")[:_NIGHT_ORDERS_DETAIL_MAX]
            detail = f"Night Orders escalation ({trigger}): {message}"
        a = BridgeAlert(
            id=str(uuid.uuid4()), severity=AlertSeverity.ALERT, source="night_orders",
            alert_type=f"night_orders_{trigger}",
            title=f"Night Orders escalation: {trigger}",
            detail=detail, department=None, dedup_key=key,
            related_agent_id=(subject or None) if trigger == "trust_drop" else None,
        )
        self._record(a)
        return a

    def check_emergent_patterns(self, patterns: list) -> list[BridgeAlert]:
        """Process EmergentDetector patterns. Returns alerts to emit.

        Args:
            patterns: List of EmergentPattern objects from the detector.
        """
        alerts: list[BridgeAlert] = []
        for p in patterns:
            ptype = getattr(p, "pattern_type", "")
            severity_str = getattr(p, "severity", "info")
            desc = getattr(p, "description", str(p))

            if ptype == "trust_anomaly" and severity_str in ("significant", "notable"):
                sev = AlertSeverity.ADVISORY
            elif ptype == "cooperation_cluster":
                sev = AlertSeverity.INFO
            elif ptype == "routing_shift" and severity_str == "significant":
                sev = AlertSeverity.ADVISORY
            else:
                continue  # Skip info-level or unknown patterns

            key = f"emergent:{ptype}"
            if not self._should_emit(key):
                continue

            dept = None
            if ptype == "cooperation_cluster":
                dept = "science"

            a = BridgeAlert(
                id=str(uuid.uuid4()), severity=sev,
                source="emergent_detector", alert_type=f"emergent_{ptype}",
                title=f"{ptype.replace('_', ' ').title()} Detected",
                detail=desc, department=dept, dedup_key=key,
            )
            self._record(a)
            alerts.append(a)

        return alerts

    def check_behavioral(self, behavioral_monitor: Any) -> list[BridgeAlert]:
        """Check BehavioralMonitor for actionable alerts.

        Args:
            behavioral_monitor: The BehavioralMonitor instance.
        """
        alerts: list[BridgeAlert] = []
        if not behavioral_monitor:
            return alerts

        for alert in behavioral_monitor.get_alerts():
            atype = getattr(alert, "alert_type", "")
            agent_type = getattr(alert, "agent_type", "unknown")

            if atype == "high_failure_rate":
                key = f"behavioral_failure:{agent_type}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ADVISORY,
                        source="behavioral_monitor", alert_type="behavioral_failure",
                        title=f"High Failure Rate \u2014 {agent_type}",
                        detail=getattr(
                            alert, "detail",
                            f"Agent type {agent_type} is experiencing a high failure rate (>50%).",
                        ),
                        department="engineering", dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)

        # Check for removal recommendations
        status = behavioral_monitor.get_status()
        for agent_type_key in status:
            if behavioral_monitor.should_recommend_removal(agent_type_key):
                key = f"behavioral_removal:{agent_type_key}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()), severity=AlertSeverity.ALERT,
                        source="behavioral_monitor", alert_type="behavioral_removal",
                        title=f"Agent Removal Recommended \u2014 {agent_type_key}",
                        detail=(
                            f"Agent type '{agent_type_key}' has sustained failure rates "
                            f"warranting removal consideration."
                        ),
                        department="engineering", dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)

        return alerts

    def check_llm_health(self, llm_health: dict) -> list[BridgeAlert]:
        """BF-069: Evaluate LLM proxy health and emit bridge alerts."""
        alerts: list[BridgeAlert] = []
        overall = llm_health.get("overall", "unknown")
        tiers = llm_health.get("tiers", {})

        if overall == "offline":
            key = "llm_offline"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()),
                    severity=AlertSeverity.ALERT,
                    source="llm_client",
                    alert_type="llm_offline",
                    title="Communications Array Offline",
                    detail="All LLM tiers unreachable. Crew cognitive functions suspended. Check Copilot proxy at 127.0.0.1:8080.",
                    department=None,
                    dedup_key=key,
                )
                self._record(a)
                alerts.append(a)
        elif overall == "degraded":
            unreachable = [t for t, info in tiers.items() if info.get("status") == "unreachable"]
            if unreachable:
                key = f"llm_degraded_{'_'.join(sorted(unreachable))}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()),
                        severity=AlertSeverity.ADVISORY,
                        source="llm_client",
                        alert_type="llm_degraded",
                        title="Communications Array Degraded",
                        detail=f"LLM tier(s) unreachable: {', '.join(unreachable)}. Remaining tiers operational. Fallback routing active.",
                        department=None,
                        dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)

        return alerts

    def check_convergence(self, convergence_data: dict) -> list[BridgeAlert]:
        """AD-551: Evaluate cross-agent convergence and emit bridge alerts."""
        alerts: list[BridgeAlert] = []
        reports_generated = convergence_data.get("convergence_reports_generated", 0)
        if reports_generated <= 0:
            return alerts
        reports = convergence_data.get("convergence_reports", [])
        for report in reports:
            topic = report.get("topic", "unknown")
            agents = report.get("agents", [])
            departments = report.get("departments", [])
            key = f"convergence:{topic}"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()),
                    severity=AlertSeverity.ADVISORY,
                    source="dream_consolidation",
                    alert_type="convergence_detected",
                    title="Crew Convergence Detected",
                    detail=(
                        f"{len(agents)} agents from {len(departments)} departments "
                        f"independently reached convergent conclusions on {topic}"
                    ),
                    department=None,
                    dedup_key=key,
                )
                self._record(a)
                alerts.append(a)
        return alerts

    def check_realtime_convergence(self, conv_result: dict) -> list[BridgeAlert]:
        """AD-554: Evaluate real-time cross-agent convergence and emit bridge alerts."""
        alerts: list[BridgeAlert] = []
        if not conv_result.get("convergence_detected"):
            return alerts

        topic = conv_result.get("convergence_topic", "unknown")
        agents = conv_result.get("convergence_agents", [])
        departments = conv_result.get("convergence_departments", [])
        key = f"realtime_convergence:{topic}"

        if self._should_emit(key):
            a = BridgeAlert(
                id=str(uuid.uuid4()),
                severity=AlertSeverity.ADVISORY,
                source="notebook_monitor",
                alert_type="realtime_convergence_detected",
                title="Real-Time Crew Convergence",
                detail=(
                    f"{len(agents)} agents from {len(departments)} departments "
                    f"independently reached convergent conclusions on {topic}"
                ),
                department=None,
                dedup_key=key,
            )
            self._record(a)
            alerts.append(a)
        return alerts

    def check_wrong_convergence(self, conv_result: dict) -> list[BridgeAlert]:
        """AD-583: Escalate convergence with low anchor independence."""
        alerts: list[BridgeAlert] = []
        if not conv_result.get("convergence_detected"):
            return alerts
        if conv_result.get("convergence_is_independent", True):
            return alerts  # Independent convergence — no escalation

        topic = conv_result.get("convergence_topic", "unknown")
        agents = conv_result.get("convergence_agents", [])
        departments = conv_result.get("convergence_departments", [])
        independence = conv_result.get("convergence_independence_score", 0.0)
        key = f"wrong_convergence:{topic}"

        if self._should_emit(key):
            a = BridgeAlert(
                id=str(uuid.uuid4()),
                severity=AlertSeverity.ALERT,  # Escalated from ADVISORY
                source="convergence_monitor",
                alert_type="wrong_convergence_detected",
                title="Possible Echo Chamber Detected",
                detail=(
                    f"{len(agents)} agents from {len(departments)} departments "
                    f"converged on '{topic}' but anchor independence is only "
                    f"{independence:.0%}. Claims may be echoing rather than "
                    f"independently verified."
                ),
                department=None,
                dedup_key=key,
            )
            self._record(a)
            alerts.append(a)
        return alerts

    def check_ward_room_echo(self, echo_result: dict) -> list[BridgeAlert]:
        """AD-583g: Alert when Ward Room thread shows echo amplification."""
        if not echo_result.get("echo_detected"):
            return []
        independence = echo_result.get("anchor_independence_score", 1.0)
        if independence >= 0.3:
            return []  # Independent enough — not an echo chamber

        chain_length = echo_result.get("chain_length", 0)
        source = echo_result.get("source_callsign", "unknown")
        thread_id = echo_result.get("thread_id", "")
        affected = echo_result.get("affected_callsigns", [])

        dedup_key = f"ward_room_echo:{thread_id}"
        if not self._should_emit(dedup_key):
            return []

        alert = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ALERT,
            source="ward_room_monitor",
            alert_type="ward_room_echo_detected",
            title="Ward Room Echo Chamber Detected",
            detail=(
                f"Thread shows {chain_length}-agent amplification chain "
                f"(independence={independence:.2f}). Source: {source}. "
                f"Affected: {', '.join(affected)}."
            ),
            department=None,
            dedup_key=dedup_key,
        )
        self._record(alert)
        return [alert]

    def check_observable_mismatch(self, verification_result: dict) -> list[BridgeAlert]:
        """AD-583f: Alert when agent claims contradict observable state."""
        claims_failed = verification_result.get("claims_failed", 0)
        if claims_failed == 0:
            return []

        thread_id = verification_result.get("thread_id", "")
        dedup_key = f"state_mismatch:{thread_id}"
        if not self._should_emit(dedup_key):
            return []

        severity = AlertSeverity.ALERT if claims_failed >= 2 else AlertSeverity.ADVISORY
        alert = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=severity,
            source="observable_state_monitor",
            alert_type="observable_state_mismatch",
            title="Agent Claims Contradict Observable State",
            detail=verification_result.get("ground_truth_summary", ""),
            department=None,
            dedup_key=dedup_key,
        )
        self._record(alert)
        return [alert]

    def check_divergence(self, divergence_data: dict, *, held_key: str | None = None) -> list[BridgeAlert]:
        """AD-554: Evaluate cross-agent divergence and emit bridge alerts.

        AD-1427 S3 (#2075): ``held_key`` is the ``HeldReport.alert_hold_key`` of this scan's working-memory holds
        (``cognitive/divergence_conflicts.py``), or None. The advisory is not raised when all of these hold: the
        detection passes AD-580 and the cooldown, ``held_key`` is a str equal to this detection's key, the key has a
        standing record, BF-1017's rule gives a reason to raise, and the record is not marked ``update_unposted``
        (``record_divergence_post`` put it back after an update's failed post: the retry is raised as BF-1017
        decides; the mark is not persisted, so a restart drops it). Then the record's ``last_detected`` is set as
        for a detection the rule holds, and one INFO line with the reason ``held`` gives the key and the rule's
        reason. In every other case the result is what the call gives with ``held_key`` None.
        """
        alerts: list[BridgeAlert] = []
        if not divergence_data.get("divergence_detected"):
            return alerts

        topic = divergence_data.get("divergence_topic", "unknown")
        agents = divergence_data.get("divergence_agents", [])
        departments = divergence_data.get("divergence_departments", [])
        similarity = divergence_data.get("divergence_similarity", 0.0)
        # BF-124: Agent-pair-aware dedup — same pair + same topic suppressed,
        # but new topics for the same pair or new pairs on same topic still fire
        # BF-1017 (#1909, D2): the key names every agent of the detection. For two agents it is BF-124's key.
        # AD-1427 S2a (#2075): divergence_dedup_key holds the formula; the working-memory holder calls it too.
        key = divergence_dedup_key(divergence_data)

        if not self._should_emit(key):
            return alerts
        # BF-1017 (D3): past AD-580 and the cooldown, a key with a standing record raises again for a reason.
        now = self._clock()
        depts = tuple(sorted(set(departments)))
        detail = (
            f"{', '.join(agents)} from {', '.join(departments)} "
            f"reached different conclusions on {topic} "
            f"(similarity={similarity:.2f})"
        )
        record = self._divergence_standing.get(key)
        thread_id: str | None = None
        if record is not None:
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if (
                reason is not None and isinstance(held_key, str) and held_key == key
                and not record.update_unposted
            ):
                # AD-1427 S3 (#2075): this scan's holds were all unchanged (the docstring's conditions)
                record.last_detected = now
                logger.info(
                    "AD-1427: divergence advisory %s not raised, reason held: its conflict is held unchanged in "
                    "working memory (BF-1017 reason %s)", key[:200], reason,
                )
                return alerts
            if reason is None:
                record.last_detected = now
                return alerts
            detail += record.update_note(reason)
            if reason != "new":
                thread_id = record.thread_id  # BF-1017 S3: an update carries its record's thread id
        raised = _DivergenceStanding(
            departments=depts, similarity=similarity, raised_at=now, last_detected=now, thread_id=thread_id
        )
        self._divergence_standing[key] = raised
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="notebook_monitor",
            alert_type="divergence_detected",
            title="Cross-Department Divergence",
            detail=detail,
            department=None,
            dedup_key=key,
            thread_id=thread_id,
        )
        # BF-1017 S3: file the raise and the record it replaced; record_divergence_post applies the post's outcome.
        self._divergence_in_flight[a.id] = (raised, record)
        self._record(a)
        alerts.append(a)
        return alerts

    def record_divergence_post(self, alert: BridgeAlert, thread_id: str | None) -> None:
        """BF-1017 S3 (#1909): apply the outcome of the post of ``alert`` to the raise ``check_divergence`` filed.

        ``thread_id`` is what ``WardRoomRouter.post_bridge_alert`` returned, None also when it raised or was cancelled
        (#2089 A4). A string (the id of the thread it counts the alert as posted in, or the empty string): the raise's
        record takes it as its ``thread_id`` (None for the empty string). None: every other in-flight entry whose
        replaced record is this raise's record takes this raise's replaced record instead; then, if this raise's
        record is still the key's record, the record it replaced is put back unchanged (AD-1427 S3: but marked
        ``update_unposted``), or the key's record is
        deleted when there was none. ``check_divergence`` judges a later detection against the key's record only
        when ``_should_emit`` passes that detection (no AD-580 suppression, and ``cooldown_seconds`` since the
        latest ``_recent`` stamp). An alert without an entry here (not raised by ``check_divergence``, or reported
        before) changes nothing. BF-1017 S4 (#1909): after a string the service attempts a write of the state file
        (both clocks are read when there is a state path); the write carries the raise's thread while the raise's
        record is its key's settled record (``_settled_standing``). None writes nothing: ``_settled_standing``
        already writes each unreported raise as the record it replaced, and the steps above keep what it gives.
        """
        entry = self._divergence_in_flight.pop(alert.id, None)
        if entry is None:
            return
        raised, replaced = entry
        if thread_id is not None:
            raised.thread_id = thread_id or None  # BF-1017 S3 r1: "" is a post whose thread id could not be read
            self._write_state()  # BF-1017 S4 (#1909): write the settled state (see the docstring)
            return
        # BF-1017 S3 r1: entries whose predecessor is this unposted raise take this raise's predecessor. #2089 B2: the
        # loop replaces values of keys it iterates and adds or removes no key, so it iterates the dict itself.
        for other_id, (pending, predecessor) in self._divergence_in_flight.items():
            if predecessor is raised:
                self._divergence_in_flight[other_id] = (pending, replaced)
        if self._divergence_standing.get(alert.dedup_key) is not raised:
            return  # resolve_alert dropped it, or a later raise replaced it, while the post was awaited
        if replaced is None:
            del self._divergence_standing[alert.dedup_key]
        else:
            self._divergence_standing[alert.dedup_key] = replaced
            replaced.update_unposted = True  # AD-1427 S3: check_divergence does not hold its retry

    def check_notebook_quality(self, quality_snapshot: dict) -> list[BridgeAlert]:
        """AD-555: Check notebook quality metrics for alert conditions."""
        alerts: list[BridgeAlert] = []
        score = quality_snapshot.get("system_quality_score", 1.0)
        stale_rate = quality_snapshot.get("stale_entry_rate", 0.0)

        # Read thresholds from snapshot (caller passes config values)
        low_threshold = quality_snapshot.get("_low_threshold", 0.3)
        warn_threshold = quality_snapshot.get("_warn_threshold", 0.5)
        staleness_alert_rate = quality_snapshot.get("_staleness_alert_rate", 0.7)

        if score < low_threshold:
            key = "notebook_quality_low"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()),
                    severity=AlertSeverity.ALERT,
                    source="notebook_quality",
                    alert_type="notebook_quality_low",
                    title="Notebook quality critically low",
                    detail=f"System notebook quality score {score:.2f} — high noise, low signal across crew notebooks",
                    department=None,
                    dedup_key=key,
                )
                self._record(a)
                alerts.append(a)
        elif score < warn_threshold:
            key = "notebook_quality_degraded"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()),
                    severity=AlertSeverity.ADVISORY,
                    source="notebook_quality",
                    alert_type="notebook_quality_degraded",
                    title="Notebook quality degraded",
                    detail=f"System notebook quality score {score:.2f} — recommend reviewing agent observation triggers",
                    department=None,
                    dedup_key=key,
                )
                self._record(a)
                alerts.append(a)

        if stale_rate > staleness_alert_rate:
            key = "notebook_staleness_high"
            if self._should_emit(key):
                a = BridgeAlert(
                    id=str(uuid.uuid4()),
                    severity=AlertSeverity.ADVISORY,
                    source="notebook_quality",
                    alert_type="notebook_staleness_high",
                    title="High notebook staleness",
                    detail=f"{stale_rate:.0%} of notebook entries are stale — crew may not be actively observing",
                    department=None,
                    dedup_key=key,
                )
                self._record(a)
                alerts.append(a)

        # Per-agent quality alerts
        for agent in quality_snapshot.get("per_agent", []):
            if isinstance(agent, dict):
                aq_score = agent.get("quality_score", 1.0)
                aq_callsign = agent.get("callsign", "unknown")
            else:
                aq_score = getattr(agent, "quality_score", 1.0)
                aq_callsign = getattr(agent, "callsign", "unknown")

            if aq_score < 0.25:
                key = f"agent_quality_low_{aq_callsign}"
                if self._should_emit(key):
                    a = BridgeAlert(
                        id=str(uuid.uuid4()),
                        severity=AlertSeverity.INFO,
                        source="notebook_quality",
                        alert_type="agent_quality_low",
                        title=f"{aq_callsign}: notebook quality low",
                        detail=f"{aq_callsign} quality score {aq_score:.2f} — may need different observation triggers",
                        department=None,
                        dedup_key=key,
                    )
                    self._record(a)
                    alerts.append(a)

        return alerts

    def check_qualification_drift(self, drift_reports: list) -> list[BridgeAlert]:
        """AD-566c: Evaluate qualification drift and emit bridge alerts.

        Warning severity (2σ): ADVISORY alert, routes to Medical department.
        Critical severity (3σ): ALERT severity, routes to Bridge (all-hands).
        """
        alerts: list[BridgeAlert] = []
        for report in drift_reports:
            if not getattr(report, "drift_detected", False):
                continue
            for signal in getattr(report, "signals", []):
                if signal.severity == "critical":
                    key = f"qual_drift_critical:{signal.agent_id}:{signal.test_name}"
                    if self._should_emit(key):
                        a = BridgeAlert(
                            id=str(uuid.uuid4()),
                            severity=AlertSeverity.ALERT,
                            source="qualification_drift",
                            alert_type="qualification_drift_critical",
                            title=f"Critical Drift — {signal.agent_id[:20]} on {signal.test_name}",
                            detail=(
                                f"Agent {signal.agent_id} shows {signal.z_score:.1f}σ deviation "
                                f"on {signal.test_name} (score: {signal.current_score:.2f}, "
                                f"mean: {signal.mean_score:.2f}, baseline: {signal.baseline_score:.2f}). "
                                f"Direction: {signal.direction}. Automatic investigation recommended."
                            ),
                            department=None,
                            dedup_key=key,
                            related_agent_id=signal.agent_id,
                        )
                        self._record(a)
                        alerts.append(a)
                elif signal.severity == "warning":
                    key = f"qual_drift_warning:{signal.agent_id}:{signal.test_name}"
                    if self._should_emit(key):
                        a = BridgeAlert(
                            id=str(uuid.uuid4()),
                            severity=AlertSeverity.ADVISORY,
                            source="qualification_drift",
                            alert_type="qualification_drift_warning",
                            title=f"Drift Detected — {signal.agent_id[:20]} on {signal.test_name}",
                            detail=(
                                f"Agent {signal.agent_id} shows {signal.z_score:.1f}σ deviation "
                                f"on {signal.test_name} (score: {signal.current_score:.2f}, "
                                f"mean: {signal.mean_score:.2f}). Direction: {signal.direction}."
                            ),
                            department="medical",
                            dedup_key=key,
                            related_agent_id=signal.agent_id,
                        )
                        self._record(a)
                        alerts.append(a)
        return alerts

    def check_cascade_risk(self, cascade_result: dict) -> list[BridgeAlert]:
        """AD-567f: Alert Bridge when cascade confabulation is detected."""
        if cascade_result.get("risk_level") not in ("medium", "high"):
            return []

        risk = cascade_result["risk_level"]
        source = cascade_result.get("source_agent", "unknown")
        affected = cascade_result.get("affected_agents", [])
        count = cascade_result.get("propagation_count", 0)
        independence = cascade_result.get("anchor_independence_score", 0.0)

        key = f"cascade:{source}:{','.join(sorted(affected))}"
        if not self._should_emit(key):
            return []

        severity = AlertSeverity.ALERT if risk == "high" else AlertSeverity.ADVISORY

        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=severity,
            source="social_verification",
            alert_type="cascade_confabulation",
            title=f"Cascade confabulation risk ({risk}): {count} agents, anchor independence {independence:.0%}",
            detail=f"Source: {source}. Affected: {', '.join(affected)}. "
                   f"{cascade_result.get('detail', '')}",
            department=None,
            dedup_key=key,
        )
        self._record(a)
        return [a]

    def check_records_history(self, reading: RecordsGitReading) -> list[BridgeAlert]:
        """BF-1009: a Ship's Records history reading over a threshold, as one alert. No I/O.

        ``reading`` is the one ``probos doctor`` reports (``probos.knowledge.records_git_reading``), so the alert
        carries the doctor's lines. A stale lock (``fail``) is an ALERT and a warn reading an ADVISORY; a part that
        could not be read raises nothing (``alert_level``). ``RecordsHistoryWatch`` asks once per level, after
        ``is_suppressed``, and resolves the key itself (AD-580) when the readings are back under their thresholds.
        #1969 F2: the ring log holds one entry per key until ``resolve_alert``; a build of a key with an entry
        replaces that entry, so a delivery the router refuses at each recheck adds no entries.
        """
        level = reading.alert_level
        key = RECORDS_HISTORY_KEYS.get(level)
        if key is None or not self._should_emit(key):
            return []
        committed = _records_commit_date(reading.last_commit_at)
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ALERT if level == "fail" else AlertSeverity.ADVISORY,
            source="records_history_watch",
            alert_type=key.replace(":", "_"),
            title=reading.alert_headline,
            detail="\n".join((
                f"Repository: {reading.repo}",
                reading.detail,
                f"Last commit date: {committed}",
                f"What to do: {reading.remediation or 'run probos doctor for the readings.'}",
                f"Operator steps: {RECORDS_OPERATOR_STEPS_URL}. ProbOS removes no lock and commits no backlog.",
            )),
            department="engineering",
            dedup_key=key,
        )
        previous = self._records_history_logged.get(key)  # #1969 F2: one ring-log entry per key (docstring)
        if previous is not None:
            self._alert_log = [entry for entry in self._alert_log if entry is not previous]
        self._records_history_logged[key] = a
        self._record(a)
        return [a]

    def check_vision_health(self, unusable_in_a_row: int) -> list[BridgeAlert]:
        """BF-1028 S3 (#1963): the vision model's last ``unusable_in_a_row`` answers held no usable description.

        ``VisionConsumer._note_unusable_answer`` decides when that is worth an alert; ``_should_emit`` applies AD-580 and
        the cooldown.
        """
        if not self._should_emit("vision_health"):
            return []
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,  # an info notification to the Captain
            source="vision_consumer",
            alert_type="vision_model_unusable",
            title="Vision Model Gives No Usable Description",
            detail=(
                f"The vision model's last {unusable_in_a_row} answers held no usable description; a call that failed or "
                "timed out counts as one. Nothing was stored from them, so crew who use the camera get no new scene from "
                "these frames. Check the server that runs the model; ProbOS does not restart it. "
                "GET /api/perception/recent lists recent frames, these with the reason unusable_description."
            ),
            department=None,
            dedup_key="vision_health",
        )
        self._record(a)
        return [a]

    def check_order_reviews(self, lines: list[str]) -> list[BridgeAlert]:
        """AD-1382 (#1948): orders that are due for review, flagged, or resting on something that is gone.

        ``lines`` is ``order_reviews.review_lines``: the counts, then one line for each order. ``OrderReviews`` decides
        when there is something new to say; ``_should_emit`` applies AD-580 and the cooldown.
        """
        if not self._should_emit("order_reviews"):
            return []
        shown = lines[:11]
        if len(lines) > len(shown):
            shown = [*shown, f"and {len(lines) - len(shown)} more"]
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="order_reviews",
            alert_type="order_reviews",
            title="Orders To Look At Again",
            detail="\n".join([*shown, "Type /orders review for the whole list. ProbOS changes none of these orders."]),
            department=None,
            dedup_key="order_reviews",
        )
        self._record(a)
        return [a]

    def check_second_instance(self, finding: InstanceFinding) -> list[BridgeAlert]:
        """AD-1449 (#1949): a crew identity may act in two places, or the record that would show it cannot be read.

        ``InstanceAlerts`` (``probos.identity_instances``) asks once per finding; ``_should_emit`` applies AD-580 and the
        cooldown. The text is the finding's: ids, a time and what to do.
        """
        key = f"second_instance:{finding.kind}:{finding.did}"
        if not self._should_emit(key):
            return []
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ALERT,  # AD-1449: the Captain decides about a fork
            source="identity_instances",
            alert_type=f"second_instance_{finding.kind}",
            title=finding.title,
            detail=finding.detail,
            department=None,
            dedup_key=key,
        )
        self._record(a)
        return [a]

    def get_recent_alerts(self, limit: int = 50) -> list[BridgeAlert]:
        """Return recent alerts for status/API exposure."""
        return self._alert_log[-limit:]
