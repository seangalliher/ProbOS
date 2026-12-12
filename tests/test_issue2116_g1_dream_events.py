"""#2116 G1 and #1523 F-457: a full dream's engine gets the runtime's emitter only when dreaming.dream_events_enabled
is on, and then its wrong_convergence_detected reaches the Counselor's AD-583 handler.

Before G1, startup/dreaming.py gave the emitter to the DreamScheduler alone, so the engine's convergence_detected,
wrong_convergence_detected and retrieval_practice_concern never left it. The flag defaults off and config/system.yaml
leaves it off, so the vessel behaves as before until the Captain turns it on.

The seam test runs a real DreamingEngine (the AD-551 test engine) over a real RecordsStore, the unmodified runtime
emission methods on a minimal host (the BF-708 shape, local dispatch, no NATS) and a real CounselorAgent subscribed
through its own initialize(); only the Ward Room is a recorder. The three notes are written within one second and carry
no anchors, so no pair is independent and the independence score is 0.0: the AD-583 extreme case, one DM per member.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.llm_client import BaseLLMClient
from probos.config import DreamingConfig, SystemConfig, load_config
from probos.knowledge.records_store import RecordsStore
from probos.runtime import ProbOSRuntime
from probos.substrate.registry import AgentRegistry
from tests.test_ad1326_startup_wiring import _booted
from tests.test_ad551_notebook_consolidation import _make_engine

_REPO_ROOT = Path(__file__).resolve().parent.parent
_AGENTS = (("alpha", "medical"), ("beta", "medical"), ("gamma", "science"))
# The three notes share every word but each agent's own callsign, well over Step 7g's convergence threshold.
_NOTE = "coolant pressure drifts above nominal during sustained warp burns today"


class _EmitHost:
    """BF-708 shape: the unmodified runtime emission methods on a minimal object (no NATS, no durable router)."""

    add_event_listener = ProbOSRuntime.add_event_listener
    _emit_event = ProbOSRuntime._emit_event
    _emit_event_local = ProbOSRuntime._emit_event_local
    _check_night_order_escalation = ProbOSRuntime._check_night_order_escalation

    def __init__(self) -> None:
        self._event_listeners: list[Any] = []
        self._live_event_listeners: list[Any] = []
        self._event_listener_tasks: set[asyncio.Task[Any]] = set()
        self._nats_publish_tasks: set[asyncio.Task[Any]] = set()
        self._nats_events_wired = False
        self.nats_bus = None


async def _drain(host: _EmitHost) -> None:
    """Await every coroutine-listener task the host started (never a sleep)."""
    while host._event_listener_tasks:
        pending = tuple(host._event_listener_tasks)
        try:
            await asyncio.gather(*pending)
        finally:
            host._event_listener_tasks.difference_update(task for task in pending if task.done())


class _WardRoom:
    """Records each DM thread the Counselor opens; a DM channel is named after its recipient's id."""

    def __init__(self) -> None:
        self.threads: list[dict[str, Any]] = []

    async def get_or_create_dm_channel(self, **kwargs: Any) -> SimpleNamespace:
        return SimpleNamespace(id=f"dm-{kwargs['agent_b_id']}")

    async def create_thread(self, **kwargs: Any) -> None:
        self.threads.append(kwargs)


async def _registry() -> AgentRegistry:
    """The three crew, each registered under the id agent-<callsign>."""
    registry = AgentRegistry()
    for callsign, department in _AGENTS:
        agent = MagicMock()
        agent.id = f"agent-{callsign}"
        agent.agent_type = f"{department}_officer"
        agent.pool = department
        agent.callsign = callsign
        await registry.register(agent)
    return registry


async def _seed(root: Path) -> RecordsStore:
    """One note per agent at notebooks/<callsign>/coolant.md, with the agent's department."""
    store = RecordsStore(SimpleNamespace(repo_path=str(root), auto_commit=False))
    for callsign, department in _AGENTS:
        await store.write_entry(
            author=callsign, path=f"notebooks/{callsign}/coolant.md", content=f"{_NOTE} {callsign}",
            message="#2116 G1 seed", department=department,
        )
    return store


async def test_a_dream_wrong_convergence_reaches_the_counselor_and_dms_each_converging_agent_by_callsign(
    tmp_path: Path,
) -> None:
    host = _EmitHost()
    seen: list[tuple[str, dict[str, Any]]] = []
    host.add_event_listener(
        lambda event: seen.append((event["type"], event["data"])),
        event_types=["convergence_detected", "wrong_convergence_detected"],
    )
    ward_room = _WardRoom()
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    await counselor.initialize(
        registry=await _registry(), add_event_listener_fn=host.add_event_listener, ward_room=ward_room,
    )
    engine = _make_engine(records_store=await _seed(tmp_path), emit_event_fn=host._emit_event)

    report = await engine.dream_cycle()
    await _drain(host)

    assert report.convergence_reports_generated == 1  # premise: one component, three agents, two departments
    assert [event_type for event_type, _ in seen] == ["convergence_detected", "wrong_convergence_detected"]
    wrong = seen[1][1]
    assert wrong["agents"] == ["alpha", "beta", "gamma"]  # #1523 F-457: callsigns, the notebook directory names
    assert wrong["independence_score"] == 0.0 and wrong["source"] == "dream_consolidation"
    assert [thread["channel_id"] for thread in ward_room.threads] == [
        "dm-agent-alpha", "dm-agent-beta", "dm-agent-gamma",
    ]
    assert [thread["title"] for thread in ward_room.threads] == [
        "[Counselor check-in with @alpha]", "[Counselor check-in with @beta]", "[Counselor check-in with @gamma]",
    ]
    for thread in ward_room.threads:
        assert f"'{wrong['topic']}'" in thread["body"] and "(independence score: 0%)" in thread["body"]


async def test_startup_gives_the_engine_no_emitter_while_the_flag_is_off(tmp_path: Path) -> None:
    async with _booted(tmp_path, SystemConfig()) as result:
        assert result.dream_scheduler._emit_event_fn is not None  # premise: the scheduler's dream_complete is wired
        assert result.dreaming_engine._emit_event_fn is None


async def test_startup_gives_the_engine_the_schedulers_emitter_when_the_flag_is_on(tmp_path: Path) -> None:
    config = SystemConfig(dreaming=DreamingConfig(dream_events_enabled=True))
    async with _booted(tmp_path, config) as result:
        assert result.dreaming_engine._emit_event_fn is not None
        assert result.dreaming_engine._emit_event_fn is result.dream_scheduler._emit_event_fn


def test_the_flag_defaults_off_and_the_tracked_config_leaves_it_off() -> None:
    assert DreamingConfig().dream_events_enabled is False
    assert load_config(_REPO_ROOT / "config" / "system.yaml").dreaming.dream_events_enabled is False
