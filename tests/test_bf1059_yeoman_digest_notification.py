"""BF-1059 (#2116 O1): the Yeoman's digest reaches the Captain's notification queue.

Contract: prompts/bf-1059-yeoman-digest-captain-notification.md (D1-D4). The digest
is one ``runtime.notify`` call (AD-323) and no intent is broadcast. T1-T5 use a
recording runtime. T6 crosses the seam: the real ``ProbOSRuntime.notify``,
``_find_agent`` and ``_get_agent_department`` bound to a stub over a real
AgentRegistry, PoolGroupRegistry, NotificationQueue and IntentBus, as
tests/test_ad1214_decision_pre_clearance.py binds ``notify``.
"""

from __future__ import annotations

import asyncio
import functools
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.yeoman import YeomanAgent
from probos.events import EventType
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.notifications import NotificationQueue
from probos.runtime import ProbOSRuntime
from probos.substrate.pool_group import PoolGroup, PoolGroupRegistry
from probos.substrate.registry import AgentRegistry
from probos.types import IntentMessage, IntentResult

_LOGGER = "probos.cognitive.yeoman"


@pytest.fixture(autouse=True)
def _reset_yeoman_singleton() -> Any:
    YeomanAgent._live_instance_count = 0
    yield
    YeomanAgent._live_instance_count = 0


class _RecordingBus:
    """Records every broadcast; after BF-1059 the Yeoman sends none."""

    def __init__(self) -> None:
        self.broadcasts: list[IntentMessage] = []

    async def broadcast(self, intent: IntentMessage, *_a: Any, **_kw: Any) -> list[Any]:
        self.broadcasts.append(intent)
        return []


class _RecordingRuntime:
    def __init__(self, *, raises: BaseException | None = None) -> None:
        self.intent_bus = _RecordingBus()
        self.notifications: list[dict[str, Any]] = []
        self._raises = raises

    def notify(
        self,
        agent_id: str,
        title: str,
        detail: str = "",
        notification_type: str = "info",
        action_url: str = "",
    ) -> None:
        self.notifications.append({
            "agent_id": agent_id,
            "title": title,
            "detail": detail,
            "notification_type": notification_type,
            "action_url": action_url,
        })
        if self._raises is not None:
            raise self._raises


def _make_yeo(runtime: Any) -> YeomanAgent:
    """The shape tests/test_yeoman_agent.py builds, without the CognitiveAgent chain."""
    agent = object.__new__(YeomanAgent)
    agent.id = "yeoman-001"
    agent.callsign = "Yeo"
    agent.agent_type = "yeoman"
    agent.pool = "yeoman"
    agent._runtime = runtime
    agent._captain_card = None
    agent._duty_schedule = None
    agent._proactive_sub_id = ""
    agent._digest_window_seconds = 0.0
    agent._scan_buffer = []
    agent._buffer_lock = asyncio.Lock()
    agent._flush_task = None
    YeomanAgent._live_instance_count += 1
    return agent


def _entry(scan_types: list[str], suppressed: dict[str, str] | None = None, *, queued: bool = False) -> dict[str, Any]:
    return {"ts": 0.0, "scan_types": scan_types, "suppressed_reasons": dict(suppressed or {}), "queued": queued}


def _four_scans() -> list[dict[str, Any]]:
    """scans 4, types 3, suppressed 2, queued 1: four distinct counts."""
    return [
        _entry(["inbox"]),
        _entry(["calendar", "teams"], {"inbox": "recent_scan_throttle"}),
        _entry([], {"teams": "quiet_hours_active"}, queued=True),
        _entry(["inbox"]),
    ]


async def _settle() -> None:
    """Run every other task on this loop to completion (at most 2 s), so a
    broadcast scheduled as a task would be seen before the assertion."""
    others = {task for task in asyncio.all_tasks() if task is not asyncio.current_task()}
    if others:
        await asyncio.wait(others, timeout=2.0)


async def test_a_digest_is_one_notification_and_no_broadcast() -> None:
    runtime = _RecordingRuntime()
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    digest = await yeo.flush_now()
    await _settle()

    assert digest is not None and digest["scan_count"] == 4
    assert runtime.intent_bus.broadcasts == []
    assert len(runtime.notifications) == 1
    note = runtime.notifications[0]
    assert note["agent_id"] == "yeoman-001"
    assert note["title"] == "Yeo digest: 4 scan(s)"
    assert note["notification_type"] == "info"
    assert note["action_url"] == ""
    lines = note["detail"].split("\n")
    assert lines[0].endswith("4 scan(s) in window.")
    assert lines[1:] == [
        "  Active: inbox, calendar, teams",
        "  Suppressed: inbox=recent_scan_throttle, teams=quiet_hours_active",
        "  Queued (policy): 1",
    ]
    assert yeo._scan_buffer == []


async def test_the_info_line_carries_the_counts_and_no_scan_content(caplog: pytest.LogCaptureFixture) -> None:
    runtime = _RecordingRuntime()
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    with caplog.at_level(logging.INFO, logger=_LOGGER):
        await yeo.flush_now()

    infos = [r for r in caplog.records if r.name == _LOGGER and r.levelno == logging.INFO]
    assert len(infos) == 1, [r.getMessage() for r in infos]
    message = infos[0].getMessage()
    assert "scans=4 types=3 suppressed=2 queued=1" in message
    for content in ("inbox", "calendar", "teams", "quiet_hours_active", "recent_scan_throttle"):
        assert content not in message


async def test_a_notify_failure_is_logged_once_and_does_not_propagate(caplog: pytest.LogCaptureFixture) -> None:
    runtime = _RecordingRuntime(raises=RuntimeError("queue down"))
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    with caplog.at_level(logging.INFO, logger=_LOGGER):
        digest = await yeo.flush_now()
    await _settle()

    assert digest is not None
    assert len(runtime.notifications) == 1  # one attempt, no retry
    warnings = [
        r for r in caplog.records
        if r.levelno == logging.WARNING and "could not be queued" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "scan_count=4" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None
    assert not [r for r in caplog.records if r.levelno == logging.INFO and r.name == _LOGGER]
    assert yeo._scan_buffer == []  # D3: not re-buffered
    assert runtime.intent_bus.broadcasts == []


async def test_no_runtime_drops_the_digest_with_the_no_runtime_warning(caplog: pytest.LogCaptureFixture) -> None:
    yeo = _make_yeo(None)
    yeo._scan_buffer.append(_entry(["inbox"]))

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        digest = await yeo.flush_now()

    assert digest is not None
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "has no runtime to deliver the digest" in warnings[0]
    assert "scan_count=1" in warnings[0]
    assert yeo._scan_buffer == []  # D3: not re-buffered


async def test_a_runtime_without_notify_degrades_through_the_failure_warning(caplog: pytest.LogCaptureFixture) -> None:
    bus = _RecordingBus()
    yeo = _make_yeo(SimpleNamespace(intent_bus=bus))
    yeo._scan_buffer.append(_entry(["inbox"]))

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        digest = await yeo.flush_now()
    await _settle()

    assert digest is not None
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "could not be queued" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None and warnings[0].exc_info[0] is AttributeError
    assert bus.broadcasts == []
    assert yeo._scan_buffer == []  # D3: not re-buffered


async def test_a_scan_reaches_the_real_notification_queue_and_no_crew_member_hears_a_dm() -> None:
    registry = AgentRegistry()
    pool_groups = PoolGroupRegistry()
    pool_groups.register(PoolGroup(
        name="bridge", display_name="Bridge", pool_names={"counselor", "yeoman"}, exclude_from_scaler=True,
    ))
    events: list[tuple[str, dict[str, Any]]] = []
    queue = NotificationQueue(on_event=lambda event_type, data: events.append((event_type, data)))
    bus = IntentBus(SignalManager())
    heard: list[IntentMessage] = []

    async def _crew_member(intent: IntentMessage) -> IntentResult:
        heard.append(intent)
        return IntentResult(intent_id=intent.id, agent_id="crew-1", success=True, confidence=1.0)

    bus.subscribe("crew-1", _crew_member, intent_names=["direct_message"])
    runtime = SimpleNamespace(
        intent_bus=bus, registry=registry, pool_groups=pool_groups, notification_queue=queue,
    )
    runtime._find_agent = functools.partial(ProbOSRuntime._find_agent, runtime)
    runtime._get_agent_department = functools.partial(ProbOSRuntime._get_agent_department, runtime)
    runtime.notify = functools.partial(ProbOSRuntime.notify, runtime)

    yeo = _make_yeo(runtime)
    await registry.register(yeo)
    await yeo.initialize(captain_card=None, duty_schedule=None, digest_window_seconds=0.0)
    for scan_types in (["inbox"], ["calendar"], ["inbox", "teams"]):
        await yeo._handle_proactive_scan(IntentMessage(
            intent="proactive_scan", params={"scan_types": scan_types, "suppressed_reasons": {}},
        ))
    assert yeo._flush_task is not None
    await yeo._flush_task
    await _settle()

    snapshot = queue.snapshot()
    assert len(snapshot) == 1
    item = snapshot[0]
    assert item["agent_id"] == "yeoman-001"
    assert item["agent_type"] == "yeoman"
    assert item["department"] == "bridge"
    assert item["title"] == "Yeo digest: 3 scan(s)"
    assert "3 scan(s) in window." in item["detail"]
    assert "Active: inbox, calendar, teams" in item["detail"]
    assert item["notification_type"] == "info"
    assert item["acknowledged"] is False
    assert item["suggested_action"] is None
    assert queue.unread_count() == 1
    assert [event_type for event_type, _ in events] == [EventType.NOTIFICATION]
    assert events[0][1]["unread_count"] == 1
    assert [intent for intent in heard if intent.intent == "direct_message"] == []
