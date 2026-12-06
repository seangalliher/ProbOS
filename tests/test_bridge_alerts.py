"""Tests for Bridge Alert Service (AD-410)."""

import logging
import time
from types import SimpleNamespace

import pytest
from unittest.mock import MagicMock, AsyncMock

from probos.bridge_alerts import (
    AlertSeverity, BridgeAlert, BridgeAlertService,
)
from probos.ward_room import WardRoomService
from probos.ward_room_router import WardRoomRouter
from probos.substrate.event_log import EventLog
from probos.substrate.registry import AgentRegistry
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.crew_profile import CallsignRegistry
from probos.config import SystemConfig


# ---------------------------------------------------------------------------
# AlertSeverity
# ---------------------------------------------------------------------------

class TestAlertSeverity:
    def test_severity_values(self):
        assert AlertSeverity.INFO == "info"
        assert AlertSeverity.ADVISORY == "advisory"
        assert AlertSeverity.ALERT == "alert"

    def test_severity_string_conversion(self):
        assert "alert" in str(AlertSeverity.ALERT).lower()
        assert "advisory" in str(AlertSeverity.ADVISORY).lower()


# ---------------------------------------------------------------------------
# BridgeAlert dataclass
# ---------------------------------------------------------------------------

class TestBridgeAlert:
    def test_alert_creation(self):
        a = BridgeAlert(
            id="a1", severity=AlertSeverity.ALERT,
            source="vitals_monitor", alert_type="pool_health_critical",
            title="Pool Critical", detail="Pool is down",
            department="engineering", dedup_key="pool_health_critical:http",
            related_pool="http",
        )
        assert a.id == "a1"
        assert a.severity == AlertSeverity.ALERT
        assert a.source == "vitals_monitor"
        assert a.related_pool == "http"

    def test_alert_defaults(self):
        a = BridgeAlert(
            id="a2", severity=AlertSeverity.INFO,
            source="test", alert_type="test_type",
            title="Test", detail="Detail",
            department=None, dedup_key="test:key",
        )
        assert a.timestamp > 0  # auto-populated
        assert a.related_agent_id is None
        assert a.related_pool is None


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

class TestDeduplication:
    def test_same_key_suppressed(self):
        svc = BridgeAlertService(cooldown_seconds=300)
        alerts1 = svc.check_vitals({"pool_health": {"http": 0.2}})
        assert len(alerts1) == 1
        # Same key again within cooldown — suppressed
        alerts2 = svc.check_vitals({"pool_health": {"http": 0.2}})
        assert len(alerts2) == 0

    def test_different_key_passes(self):
        svc = BridgeAlertService(cooldown_seconds=300)
        alerts1 = svc.check_vitals({"pool_health": {"http": 0.2}})
        alerts2 = svc.check_vitals({"pool_health": {"shell": 0.2}})
        assert len(alerts1) == 1
        assert len(alerts2) == 1

    def test_expired_key_re_emits(self):
        # BF-691/BF-712: drive the service's own injected clock rather than
        # monkeypatching ``time.monotonic`` globally. The service now captures
        # its clock at construction, so a later global patch would not reach it.
        t = [100.0]
        svc = BridgeAlertService(cooldown_seconds=10, clock=lambda: t[0])
        alerts1 = svc.check_vitals({"pool_health": {"http": 0.2}})
        assert len(alerts1) == 1
        # Advance past cooldown
        t[0] = 111.0
        alerts2 = svc.check_vitals({"pool_health": {"http": 0.2}})
        assert len(alerts2) == 1


# ---------------------------------------------------------------------------
# Vitals alerts
# ---------------------------------------------------------------------------

class TestVitalsAlerts:
    def test_pool_health_warning(self):
        svc = BridgeAlertService()
        alerts = svc.check_vitals({"pool_health": {"http": 0.4}})
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ADVISORY
        assert alerts[0].alert_type == "pool_health_warning"

    def test_pool_health_critical(self):
        svc = BridgeAlertService()
        alerts = svc.check_vitals({"pool_health": {"http": 0.2}})
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ALERT
        assert alerts[0].alert_type == "pool_health_critical"

    def test_pool_health_ok(self):
        svc = BridgeAlertService()
        alerts = svc.check_vitals({"pool_health": {"http": 0.8}})
        assert len(alerts) == 0

    def test_system_health_warning(self):
        svc = BridgeAlertService()
        alerts = svc.check_vitals({"system_health": 0.5})
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ADVISORY
        assert alerts[0].alert_type == "system_health_warning"

    def test_system_health_critical(self):
        svc = BridgeAlertService()
        alerts = svc.check_vitals({"system_health": 0.2})
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ALERT
        assert alerts[0].alert_type == "system_health_critical"

    def test_trust_outliers(self):
        svc = BridgeAlertService()
        alerts_high = svc.check_vitals({"trust_outlier_count": 5})
        assert len(alerts_high) == 1
        assert alerts_high[0].severity == AlertSeverity.ADVISORY

        svc2 = BridgeAlertService()
        alerts_low = svc2.check_vitals({"trust_outlier_count": 2})
        assert len(alerts_low) == 0


# ---------------------------------------------------------------------------
# Trust change alerts
# ---------------------------------------------------------------------------

class TestTrustChangeAlerts:
    def test_below_threshold_no_alert(self):
        svc = BridgeAlertService()
        result = svc.check_trust_change("agent-1", 0.80, 0.75)
        assert result is None

    def test_advisory_threshold(self):
        svc = BridgeAlertService()
        result = svc.check_trust_change("agent-1", 0.80, 0.64)
        assert result is not None
        assert result.severity == AlertSeverity.ADVISORY
        assert result.alert_type == "trust_drop_advisory"

    def test_alert_threshold(self):
        svc = BridgeAlertService()
        result = svc.check_trust_change("agent-1", 0.80, 0.54)
        assert result is not None
        assert result.severity == AlertSeverity.ALERT
        assert result.alert_type == "trust_drop_alert"

    def test_dedup_suppresses_repeat(self):
        svc = BridgeAlertService()
        result1 = svc.check_trust_change("agent-1", 0.80, 0.64)
        assert result1 is not None
        result2 = svc.check_trust_change("agent-1", 0.64, 0.48)
        assert result2 is None  # Dedup suppresses


# ---------------------------------------------------------------------------
# Emergent pattern alerts
# ---------------------------------------------------------------------------

class TestEmergentAlerts:
    def test_trust_anomaly_significant(self):
        svc = BridgeAlertService()
        pattern = MagicMock()
        pattern.pattern_type = "trust_anomaly"
        pattern.severity = "significant"
        pattern.description = "Trust anomaly detected"
        alerts = svc.check_emergent_patterns([pattern])
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ADVISORY

    def test_cooperation_cluster(self):
        svc = BridgeAlertService()
        pattern = MagicMock()
        pattern.pattern_type = "cooperation_cluster"
        pattern.severity = "info"
        pattern.description = "Cooperation cluster found"
        alerts = svc.check_emergent_patterns([pattern])
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.INFO
        assert alerts[0].department == "science"

    def test_routing_shift_significant(self):
        svc = BridgeAlertService()
        pattern = MagicMock()
        pattern.pattern_type = "routing_shift"
        pattern.severity = "significant"
        pattern.description = "Routing shift detected"
        alerts = svc.check_emergent_patterns([pattern])
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ADVISORY

    def test_unknown_pattern_skipped(self):
        svc = BridgeAlertService()
        pattern = MagicMock()
        pattern.pattern_type = "unknown_pattern_type"
        pattern.severity = "info"
        pattern.description = "Something unknown"
        alerts = svc.check_emergent_patterns([pattern])
        assert len(alerts) == 0


# ---------------------------------------------------------------------------
# Behavioral alerts
# ---------------------------------------------------------------------------

class TestBehavioralAlerts:
    def test_high_failure_rate(self):
        svc = BridgeAlertService()
        monitor = MagicMock()
        alert_obj = MagicMock()
        alert_obj.alert_type = "high_failure_rate"
        alert_obj.agent_type = "http_fetch"
        alert_obj.detail = "Failure rate above 50%"
        monitor.get_alerts.return_value = [alert_obj]
        monitor.get_status.return_value = {}
        alerts = svc.check_behavioral(monitor)
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ADVISORY

    def test_removal_recommended(self):
        svc = BridgeAlertService()
        monitor = MagicMock()
        monitor.get_alerts.return_value = []
        monitor.get_status.return_value = {"bad_agent": {}}
        monitor.should_recommend_removal.return_value = True
        alerts = svc.check_behavioral(monitor)
        assert len(alerts) == 1
        assert alerts[0].severity == AlertSeverity.ALERT
        assert alerts[0].alert_type == "behavioral_removal"

    def test_no_monitor_returns_empty(self):
        svc = BridgeAlertService()
        alerts = svc.check_behavioral(None)
        assert alerts == []


# ---------------------------------------------------------------------------
# Alert delivery (mock runtime)
# ---------------------------------------------------------------------------

class TestAlertDelivery:
    async def test_advisory_posts_to_all_hands(self):
        """Advisory alert posts to ship channel + info notification."""

        ward_room = MagicMock(spec=WardRoomService)
        ship_channel = MagicMock()
        ship_channel.channel_type = "ship"
        ship_channel.id = "ship-ch"
        dept_channel = MagicMock()
        dept_channel.channel_type = "department"
        dept_channel.department = "engineering"
        dept_channel.id = "eng-ch"
        ward_room.list_channels = AsyncMock(return_value=[ship_channel, dept_channel])
        ward_room.get_channel_by_type = AsyncMock(return_value=ship_channel)
        ward_room.get_channel_by_department = AsyncMock(return_value=dept_channel)
        ward_room.create_thread = AsyncMock()
        notify_fn = MagicMock()
        event_log = MagicMock(spec=EventLog)
        event_log.log = AsyncMock()

        router = WardRoomRouter(
            ward_room=ward_room,
            registry=MagicMock(spec=AgentRegistry),
            intent_bus=MagicMock(spec=IntentBus),
            trust_network=MagicMock(spec=TrustNetwork),
            ontology=None,
            callsign_registry=MagicMock(spec=CallsignRegistry),
            episodic_memory=None,
            event_emitter=MagicMock(),
            event_log=event_log,
            config=SystemConfig(),
            notify_fn=notify_fn,
            proactive_loop=None,
        )

        alert = BridgeAlert(
            id="a1", severity=AlertSeverity.ADVISORY,
            source="vitals_monitor", alert_type="system_health_warning",
            title="System Health Warning", detail="Health is low",
            department=None, dedup_key="test",
        )

        await router.deliver_bridge_alert(alert)

        # Posted to ship channel (advisory -> All Hands)
        ward_room.create_thread.assert_called_once()
        call_kwargs = ward_room.create_thread.call_args[1]
        assert call_kwargs["channel_id"] == "ship-ch"
        assert call_kwargs["author_callsign"] == "Ship's Computer"
        assert "[ADVISORY]" in call_kwargs["title"]

        # Info notification to Captain
        notify_fn.assert_called_once()
        notif_kwargs = notify_fn.call_args[1]
        assert notif_kwargs["notification_type"] == "info"

    async def test_alert_posts_with_action_required(self):
        """Alert severity posts to ship channel + action_required notification."""

        ward_room = MagicMock(spec=WardRoomService)
        ship_channel = MagicMock()
        ship_channel.channel_type = "ship"
        ship_channel.id = "ship-ch"
        ward_room.list_channels = AsyncMock(return_value=[ship_channel])
        ward_room.get_channel_by_type = AsyncMock(return_value=ship_channel)
        ward_room.get_channel_by_department = AsyncMock(return_value=None)
        ward_room.create_thread = AsyncMock()
        notify_fn = MagicMock()
        event_log = MagicMock(spec=EventLog)
        event_log.log = AsyncMock()

        router = WardRoomRouter(
            ward_room=ward_room,
            registry=MagicMock(spec=AgentRegistry),
            intent_bus=MagicMock(spec=IntentBus),
            trust_network=MagicMock(spec=TrustNetwork),
            ontology=None,
            callsign_registry=MagicMock(spec=CallsignRegistry),
            episodic_memory=None,
            event_emitter=MagicMock(),
            event_log=event_log,
            config=SystemConfig(),
            notify_fn=notify_fn,
            proactive_loop=None,
        )

        alert = BridgeAlert(
            id="a2", severity=AlertSeverity.ALERT,
            source="vitals_monitor", alert_type="pool_health_critical",
            title="Pool Critical", detail="Down",
            department="engineering", dedup_key="test",
            related_agent_id="agent-x",
        )

        await router.deliver_bridge_alert(alert)

        ward_room.create_thread.assert_called_once()
        call_kwargs = ward_room.create_thread.call_args[1]
        assert "[ALERT]" in call_kwargs["title"]

        notify_fn.assert_called_once()
        notif_kwargs = notify_fn.call_args[1]
        assert notif_kwargs["notification_type"] == "action_required"

    async def test_info_posts_to_department_channel(self):
        """Info severity posts to department channel, no Captain notification."""

        ward_room = MagicMock(spec=WardRoomService)
        ship_channel = MagicMock()
        ship_channel.channel_type = "ship"
        ship_channel.id = "ship-ch"
        eng_channel = MagicMock()
        eng_channel.channel_type = "department"
        eng_channel.department = "science"
        eng_channel.id = "sci-ch"
        ward_room.list_channels = AsyncMock(return_value=[ship_channel, eng_channel])
        ward_room.get_channel_by_type = AsyncMock(return_value=ship_channel)
        ward_room.get_channel_by_department = AsyncMock(return_value=eng_channel)
        ward_room.create_thread = AsyncMock()
        notify_fn = MagicMock()
        event_log = MagicMock(spec=EventLog)
        event_log.log = AsyncMock()

        router = WardRoomRouter(
            ward_room=ward_room,
            registry=MagicMock(spec=AgentRegistry),
            intent_bus=MagicMock(spec=IntentBus),
            trust_network=MagicMock(spec=TrustNetwork),
            ontology=None,
            callsign_registry=MagicMock(spec=CallsignRegistry),
            episodic_memory=None,
            event_emitter=MagicMock(),
            event_log=event_log,
            config=SystemConfig(),
            notify_fn=notify_fn,
            proactive_loop=None,
        )

        alert = BridgeAlert(
            id="a3", severity=AlertSeverity.INFO,
            source="emergent_detector", alert_type="emergent_cooperation_cluster",
            title="Cooperation Cluster", detail="Agents cooperating",
            department="science", dedup_key="test",
        )

        await router.deliver_bridge_alert(alert)

        ward_room.create_thread.assert_called_once()
        call_kwargs = ward_room.create_thread.call_args[1]
        assert call_kwargs["channel_id"] == "sci-ch"
        assert "[INFO]" in call_kwargs["title"]

        # No Captain notification for info severity
        notify_fn.assert_not_called()

    async def test_delivery_reports_whether_the_thread_was_posted(self):
        """BF-1009: True only for a created thread; no Ward Room, no channel or a failed post is False."""
        ward_room, event_log = _bf1009_ward_room(), MagicMock(spec=EventLog)
        event_log.log = AsyncMock()
        alert = _bf1009_alert()

        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is True
        assert await _bf1009_router(None, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        ward_room.get_channel_by_type = AsyncMock(return_value=None)
        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        ward_room = _bf1009_ward_room()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("database is locked"))
        assert await _bf1009_router(ward_room, event_log, MagicMock()).deliver_bridge_alert(alert) is False
        event_log.log.assert_awaited_once()  # only the posted alert has its audit row

    @pytest.mark.parametrize("failure", ["notification", "audit row"])
    async def test_a_failure_after_the_post_still_reports_it_posted(self, failure, caplog):
        """BF-1009: after the thread is created, a failed notification or audit row is logged; the call is True."""
        ward_room, event_log = _bf1009_ward_room(), MagicMock(spec=EventLog)
        event_log.log = AsyncMock(side_effect=RuntimeError("events.db is locked") if failure == "audit row" else None)
        notify_fn = MagicMock(side_effect=RuntimeError("no Captain session") if failure == "notification" else None)
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        assert await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert()) is True

        ward_room.create_thread.assert_awaited_once()
        notify_fn.assert_called_once()
        event_log.log.assert_awaited_once()  # a failed notification does not skip the audit row
        assert any(
            r.name == "probos.ward_room_router" and "records_history_stopped" in r.getMessage() for r in caplog.records
        )

    @pytest.mark.parametrize("lookup", ["stored", "not stored", "lookup raises"])
    async def test_a_post_that_raises_is_looked_up_and_counts_only_when_stored(self, lookup, caplog):
        """BF-1009: create_thread can raise after its commit; only a thread the lookup finds counts as posted."""
        title = "[ALERT] Ship's Records git: history has stopped"
        later, earlier = time.time() + 60.0, time.time() - 60.0
        near_misses = [  # each differs from the posted thread in one field
            SimpleNamespace(author_id="captain", title=title, created_at=earlier),
            SimpleNamespace(author_id="captain", title="[ALERT] Another alert", created_at=later),
            SimpleNamespace(author_id="crew-1", title=title, created_at=later),
        ]
        # BF-1017 S3 (#1909): the lookup returns the stored thread's id.
        stored = [SimpleNamespace(id="thread-stored", author_id="captain", title=title, created_at=later)] if lookup == "stored" else []
        ward_room, event_log, notify_fn = _bf1009_ward_room(), MagicMock(spec=EventLog), MagicMock()
        event_log.log = AsyncMock()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("the thread-created listener failed"))
        ward_room.list_threads = AsyncMock(
            return_value=near_misses + stored,
            side_effect=RuntimeError("database is locked") if lookup == "lookup raises" else None,
        )
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        posted = await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert())

        ward_room.list_threads.assert_awaited_once_with("ship-ch")
        assert posted is (lookup == "stored")
        assert (notify_fn.call_count, event_log.log.await_count) == ((1, 1) if lookup == "stored" else (0, 0))
        messages = [r.getMessage() for r in caplog.records if r.name == "probos.ward_room_router"]
        assert any("WR post failed" in m for m in messages) is (lookup != "stored")
        assert any("raised after its commit" in m for m in messages) is (lookup == "stored")


def _bf1009_alert() -> BridgeAlert:
    return BridgeAlert(
        id="bf1009", severity=AlertSeverity.ALERT, source="records_history_watch",
        alert_type="records_history_stopped", title="Ship's Records git: history has stopped",
        detail="index.lock: present for 120 min", department="engineering", dedup_key="records_history:stopped",
    )


def _bf1009_ward_room() -> MagicMock:
    ship_channel = MagicMock()
    ship_channel.id = "ship-ch"
    ward_room = MagicMock(spec=WardRoomService)
    ward_room.get_channel_by_type = AsyncMock(return_value=ship_channel)
    ward_room.get_channel_by_department = AsyncMock(return_value=None)
    ward_room.create_thread = AsyncMock()
    return ward_room


def _bf1009_router(ward_room, event_log, notify_fn) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room,
        registry=MagicMock(spec=AgentRegistry),
        intent_bus=MagicMock(spec=IntentBus),
        trust_network=MagicMock(spec=TrustNetwork),
        ontology=None,
        callsign_registry=MagicMock(spec=CallsignRegistry),
        episodic_memory=None,
        event_emitter=MagicMock(),
        event_log=event_log,
        config=SystemConfig(),
        notify_fn=notify_fn,
        proactive_loop=None,
    )


# ---------------------------------------------------------------------------
# Alert log
# ---------------------------------------------------------------------------

class TestAlertLog:
    def test_ring_buffer_capped(self):
        svc = BridgeAlertService(cooldown_seconds=0)  # No dedup for this test
        for i in range(250):
            svc.check_vitals({"pool_health": {f"pool-{i}": 0.2}})
        assert len(svc._alert_log) == 200

    def test_get_recent_alerts_limit(self):
        svc = BridgeAlertService(cooldown_seconds=0)
        for i in range(20):
            svc.check_vitals({"pool_health": {f"pool-{i}": 0.2}})
        recent = svc.get_recent_alerts(5)
        assert len(recent) == 5
        # Should be last 5
        assert recent[-1].related_pool == "pool-19"


# ---------------------------------------------------------------------------
# Integration
# ---------------------------------------------------------------------------

class TestIntegration:
    def test_full_pipeline_vitals_to_alerts(self):
        svc = BridgeAlertService()
        vitals = {
            "pool_health": {"http": 0.2, "shell": 0.4, "filesystem": 0.9},
            "system_health": 0.5,
            "trust_outlier_count": 5,
        }
        alerts = svc.check_vitals(vitals)
        # http critical + shell warning + system warning + trust outliers
        assert len(alerts) == 4
        severities = {a.alert_type: a.severity for a in alerts}
        assert severities["pool_health_critical"] == AlertSeverity.ALERT
        assert severities["pool_health_warning"] == AlertSeverity.ADVISORY
        assert severities["system_health_warning"] == AlertSeverity.ADVISORY
        assert severities["trust_outliers"] == AlertSeverity.ADVISORY

    def test_service_disabled_no_crashes(self):
        """bridge_alerts=None should not crash delivery code."""
        # Just verify the service can be instantiated and used safely
        svc = BridgeAlertService()
        assert svc.get_recent_alerts() == []
        assert svc.check_vitals({}) == []
        assert svc.check_trust_change("x", 0.5, 0.5) is None
        assert svc.check_emergent_patterns([]) == []
        assert svc.check_behavioral(None) == []
