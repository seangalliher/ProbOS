"""BF-1053 (#2116 N2): a crew agent that a pool recycle replaced reads a recycle record, not a stasis record.

``AgentOnboardingService.wire_agent`` chose a crew agent's orientation by one test: did its slot already have a birth
certificate. A pool recycle builds a new instance under the predecessor's slot id, so the replacement found the
certificate and read the warm-boot text: a "STASIS RECORD" that says "Your identity and memories are intact" and
"Nothing processed during your stasis". No stasis happened, and the replacement's working memory is a new, empty one
(nothing restores the predecessor's). ``AgentSpawner.recycle`` now marks the instance it builds
(``BaseAgent.is_replacement``) and ``wire_agent`` gives a marked crew agent that has a certificate the recycle record
(``OrientationService.render_recycle_orientation``). The mark is one-shot: the first wire consumes it, so a later
re-wire of the same live object is not told its working memory is empty. The same wire no longer announces a crew
member whose identity was restored from a certificate as joining the crew ("Welcome Aboard").

Real here: ``ResourcePool`` (its own health pass, so ``_recycle_registered_agent_inner`` runs), ``AgentSpawner``,
``AgentRegistry``, ``IntentBus``, ``AgentOnboardingService``, ``OrientationService``, a started and commissioned
``AgentIdentityRegistry`` on a temporary directory, and a real ``CognitiveAgent`` subclass (its own working memory,
``set_orientation`` and temporal context). Faked: the trust network, the callsign and capability registries, gossip, the
event log and the event emitter (``MagicMock``, as tests/test_ad1273_agent_rehydration.py fakes them), and the
Ward Room of the announcement test; there is no ontology or LLM client.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from probos.agent_onboarding import AgentOnboardingService
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.orientation import CognitiveArchitectureManifest, OrientationContext, OrientationService
from probos.config import PoolConfig, SystemConfig
from probos.identity import AgentIdentityRegistry
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.substrate.agent import BaseAgent
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState

INSTANCE_ID = "recycle-ship"
VESSEL_NAME = "Recycle"
SLOT = "counselor_counselors_0_recycle"
CALLSIGN = "Troi"
RECYCLE_LOG = "replaced its predecessor mid-run"

# What the recycle record says, as the agent reads it: what happened, and what is true of the replacement.
RECYCLE_FACTS = (
    "RECYCLE RECORD (AUTHORITATIVE - cite this, do not estimate):",
    "the vessel's pool health pass replaced your agent instance while the vessel kept running.",
    "This was not a stasis: the vessel did not go offline, so there is no stasis interval, "
    "shutdown time or resume time.",
    "No downtime was measured; do not estimate one.",
    "Your identity is intact - you are still Troi, Counselor in ",
    "Your episodic memories are intact: they are stored outside your agent instance, "
    "and the restart did not change them.",
    "Your working memory starts empty: what the replaced instance held in it",
    "RE-ORIENTATION:",
)

# What the warm-boot text promises about a stasis, none of which a recycle can keep (orientation.py:490-539).
STASIS_PROMISES = (
    "STASIS RECORD",
    "Duration:",
    "Shutdown:",
    "Resume:",
    "this boot recorded no stasis interval",
    "Your identity and memories are intact",
    "memories are exactly as they were",
    "Nothing processed during your stasis",
    "pre-stasis",
    "Dream consolidation runs now",
)


class _Counselor(CognitiveAgent):
    """A real crew agent: ``counselor`` is in ``_WARD_ROOM_CREW`` (crew_utils.py), so ``is_crew_agent`` is True with no
    ontology."""

    agent_type = "counselor"
    instructions = "You are a test counselor."


class _Probe(BaseAgent):
    agent_type = "recycle_probe"

    async def perceive(self, intent: dict[str, Any]) -> Any:
        return None

    async def decide(self, observation: Any) -> Any:
        return None

    async def act(self, plan: Any) -> Any:
        return None

    async def report(self, result: Any) -> dict[str, Any]:
        return {}


@dataclass
class _Ship:
    config: SystemConfig
    registry: AgentRegistry
    spawner: AgentSpawner
    bus: IntentBus
    identity: AgentIdentityRegistry
    event_log: MagicMock
    onboarding: AgentOnboardingService
    orientation: OrientationService
    pool: ResourcePool


@pytest_asyncio.fixture
async def ship(tmp_path: Path) -> AsyncIterator[_Ship]:
    """A one-member crew pool, wired as ``runtime.create_pool`` wires it, over a real identity registry."""
    identity = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    pool: ResourcePool | None = None
    try:
        await identity.start()
        await identity.start(instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME, version="1")
        config = SystemConfig()
        config.onboarding.enabled = False
        config.onboarding.naming_ceremony = False
        registry = AgentRegistry()
        spawner = AgentSpawner(registry)
        spawner.register_template("counselor", _Counselor)
        bus = IntentBus(SignalManager())
        trust = MagicMock()
        trust.get_score.return_value = 0.5
        callsigns = MagicMock()
        callsigns.get_callsign.return_value = ""
        callsigns.all_callsigns.return_value = {}
        event_log = MagicMock(log=AsyncMock())
        onboarding = AgentOnboardingService(
            callsign_registry=callsigns,
            capability_registry=MagicMock(),
            gossip=MagicMock(),
            intent_bus=bus,
            trust_network=trust,
            event_log=event_log,
            identity_registry=identity,
            ontology=None,
            event_emitter=MagicMock(),
            config=config,
            llm_client=None,
            registry=registry,
            ward_room=None,
            acm=None,
        )
        pool = ResourcePool(
            name="counselors",
            agent_type="counselor",
            spawner=spawner,
            registry=registry,
            config=PoolConfig(
                default_pool_size=1, min_pool_size=1, max_pool_size=4, health_check_interval_seconds=3600.0,
            ),
            target_size=1,
            agent_ids=[SLOT],
            on_agent_spawned=onboarding.wire_agent,
            on_agent_removing=onboarding.unwire_agent,
        )
        yield _Ship(
            config, registry, spawner, bus, identity, event_log, onboarding, OrientationService(config=config), pool,
        )
    finally:
        if pool is not None:
            await pool.stop()
        await identity.stop()


async def _boot(ship: _Ship) -> CognitiveAgent:
    """Initial startup as ``runtime.create_pool`` runs it: ``pool.start()`` spawns without notifying, then each
    member is wired. The onboarding service has no orientation service yet, as in a real boot (finalize sets it
    afterwards), so this wire renders no orientation."""
    await ship.pool.start()
    (agent,) = ship.registry.get_by_pool(ship.pool.name)
    await ship.onboarding.wire_agent(agent)
    return agent


async def _certify_and_orient(ship: _Ship, *, orient: bool = True) -> None:
    """The slot's birth certificate, as the communication phase issues it to a boot crew member, then the orientation
    service, as finalize sets it: both are in place before a recycle can run."""
    await ship.identity.resolve_or_issue(
        slot_id=SLOT, agent_type="counselor", callsign=CALLSIGN, instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME,
        department="bridge", post_id="counselor", baseline_version="v1",
    )
    if orient:
        ship.onboarding.set_orientation_service(ship.orientation)


async def _recycle(ship: _Ship, agent: BaseAgent) -> BaseAgent:
    """A degraded member, replaced by the pool's own health pass (``_check_health_inner`` calls
    ``_recycle_registered_agent_inner``)."""
    agent.state = AgentState.DEGRADED
    status = await ship.pool.check_health()
    assert status["recycle_failures"] == 0, status
    replacement = ship.registry.get(agent.id)
    assert replacement is not None and replacement is not agent
    return replacement


def _context(**overrides: Any) -> OrientationContext:
    values: dict[str, Any] = {
        "callsign": CALLSIGN,
        "post": "Counselor",
        "department": "Medical",
        "lifecycle_state": "recycle",
        "episodic_memory_count": -1,
        "manifest": CognitiveArchitectureManifest(),
    }
    values.update(overrides)
    return OrientationContext(**values)


# -- the renderer -------------------------------------------------------------------------------------------------


def test_the_recycle_record_says_what_happened_and_promises_nothing_a_replacement_cannot_keep() -> None:
    text = OrientationService(config=SystemConfig()).render_recycle_orientation(_context())

    for fact in RECYCLE_FACTS:
        assert fact in text, fact
    assert "you are still Troi, Counselor in Medical." in text
    for promise in STASIS_PROMISES:
        assert promise not in text, promise
    assert text.isascii()


def test_the_recycle_record_carries_the_architecture_reminder_only_when_there_is_a_manifest() -> None:
    service = OrientationService(config=SystemConfig())

    reminder = service.render_recycle_orientation(_context()).split("ARCHITECTURE REMINDER:", 1)[1]
    assert "cosine similarity" in reminder and "Bayesian" in reminder and "discrete inference cycles" in reminder
    assert "stasis" not in reminder and "Dream consolidation" not in reminder

    assert "ARCHITECTURE REMINDER" not in service.render_recycle_orientation(_context(manifest=None))


# -- the mark -----------------------------------------------------------------------------------------------------


async def test_only_a_recycle_marks_the_instance_it_builds() -> None:
    spawner = AgentSpawner(AgentRegistry())
    spawner.register_template("recycle_probe", _Probe)

    original = await spawner.spawn("recycle_probe", "probes", agent_id="probe-1")
    assert original.is_replacement is False  # a plain spawn builds no replacement

    replacement = await spawner.recycle("probe-1", respawn=True)
    assert replacement is not None and replacement is not original and replacement.id == "probe-1"
    assert replacement.is_replacement is True
    assert original.is_replacement is False  # the predecessor is not marked

    other = await spawner.spawn("recycle_probe", "probes", agent_id="probe-2")
    assert other.is_replacement is False  # a later spawn is not marked by the earlier recycle
    assert await spawner.recycle("probe-2", respawn=False) is None  # no replacement is built, so nothing is marked

    await replacement.stop()


# -- the chain: pool health pass -> recycle -> wire_agent -> the text the agent reads -------------------------------


async def test_a_pool_recycled_crew_agent_reads_a_recycle_record_and_not_a_stasis_record(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)
    predecessor.working_memory.record_action("answered the engineering question", source="proactive")
    assert predecessor.working_memory.render_context() != ""  # premise: the predecessor held something

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)

    text = replacement._build_temporal_context()  # what the agent reads in its prompts
    for fact in RECYCLE_FACTS:
        assert fact in text, fact
    for promise in STASIS_PROMISES:
        assert promise not in text, promise

    assert replacement._orientation_context.lifecycle_state == "recycle"
    assert replacement.is_replacement is False  # its wire consumed the mark (one-shot)
    assert replacement.id == predecessor.id == SLOT and replacement.callsign == CALLSIGN
    # What the record says is true of the real replacement: a different, empty working memory.
    assert replacement.working_memory is not predecessor.working_memory
    assert replacement.working_memory.render_context() == ""

    messages = [record.getMessage() for record in caplog.records]
    assert sum(message.startswith("Recycled agent: type=counselor") for message in messages) == 1
    assert sum(RECYCLE_LOG in message for message in messages) == 1


async def test_a_crew_member_added_later_reads_the_cold_start_orientation_as_before(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        added_id = await ship.pool.add_agent()
    assert added_id is not None and added_id != SLOT
    assert ship.identity.get_by_slot(added_id) is None  # a new slot has no certificate: that is "added later"

    text = ship.registry.get(added_id)._build_temporal_context()
    assert "COGNITIVE ORIENTATION:" in text and "FIRST DUTY GUIDANCE:" in text
    assert "RECYCLE RECORD" not in text and "STASIS RECORD" not in text
    assert RECYCLE_LOG not in caplog.text


async def test_an_existing_identity_wired_without_the_replacement_mark_reads_the_warm_boot_renderer(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    agent = await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        await ship.onboarding.wire_agent(agent)  # as the pool re-wires a live agent to restore its mesh wiring

    context = agent._orientation_context
    assert context.lifecycle_state == "restart"
    assert agent._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    assert "RECYCLE RECORD" not in agent._orientation_rendered
    assert RECYCLE_LOG not in caplog.text


@pytest.mark.parametrize("how", ["no orientation service", "orientation off"])
async def test_a_recycle_sets_no_orientation_when_no_service_is_wired_or_orientation_is_off(
    ship: _Ship, caplog: pytest.LogCaptureFixture, how: str,
) -> None:
    predecessor = await _boot(ship)
    service_wired = how == "orientation off"
    await _certify_and_orient(ship, orient=service_wired)
    ship.config.orientation.enabled = not service_wired

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)

    assert getattr(replacement, "_orientation_rendered", None) is None
    assert RECYCLE_LOG not in caplog.text
    assert replacement.is_replacement is False  # consumed by the wire although nothing was rendered


async def test_a_failing_recycle_renderer_leaves_the_replacement_wired_and_registered(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    def explode(context: OrientationContext) -> str:
        raise RuntimeError("the recycle renderer failed")

    monkeypatch.setattr(ship.orientation, "render_recycle_orientation", explode)
    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)  # no rollback: no recycle failure, and the member is kept

    assert getattr(replacement, "_orientation_rendered", None) is None
    assert RECYCLE_LOG not in caplog.text
    assert replacement.is_replacement is False  # consumed by the wire although the renderer raised
    wired = [call for call in ship.event_log.log.await_args_list if call.kwargs.get("event") == "agent_wired"]
    assert len(wired) == 2  # the boot wire and the recycle's: wire_agent ran to its end after the renderer failed


# -- the one-shot mark: a replacement re-wired later is not a fresh replacement --------------------------------------


async def test_a_replacement_re_wired_after_its_own_recycle_fails_is_not_told_its_working_memory_is_empty(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)
        assert replacement._orientation_context.lifecycle_state == "recycle"  # premise: its first wire was a recycle

        # The replacement runs for a while and fills its working memory. Then it degrades, and its own recycle fails
        # before it stops, so the pool re-wires the same live object to restore its mesh wiring (pool.py).
        replacement.working_memory.record_action("handled the medical queue", source="proactive")

        async def stop_fails() -> None:
            raise RuntimeError("stop failed")

        monkeypatch.setattr(replacement, "stop", stop_fails)
        replacement.state = AgentState.DEGRADED
        status = await ship.pool.check_health()
        monkeypatch.undo()  # the fixture's pool.stop() stops it for real

    assert status["recycle_failures"] == 1, status
    assert ship.registry.get(SLOT) is replacement  # the same object, re-wired
    context = replacement._orientation_context
    assert context.lifecycle_state == "restart"
    assert replacement._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    text = replacement._build_temporal_context()
    assert "RECYCLE RECORD" not in text and "Your working memory starts empty" not in text
    assert replacement.working_memory.render_context() != ""  # what that line would have denied
    assert sum(RECYCLE_LOG in record.getMessage() for record in caplog.records) == 1  # the first wire's only


async def test_a_replacement_whose_first_wire_raised_is_not_oriented_as_a_recycle_when_re_wired(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    # The replacement's first wire raises at its gossip update, above everything of its orientation block, and the
    # pool's rollback cannot stop it, so the pool keeps the live replacement (pool.py:234-264).
    gossip = ship.onboarding._gossip
    gossip.update_local.reset_mock()
    gossip.update_local.side_effect = RuntimeError("the gossip update failed")
    real_stop = _Counselor.stop
    stop_attempts: list[BaseAgent] = []

    async def stop_fails_for_a_replacement(self: _Counselor) -> None:
        if self is predecessor:
            await real_stop(self)
            return
        stop_attempts.append(self)
        raise RuntimeError("stop failed")

    monkeypatch.setattr(_Counselor, "stop", stop_fails_for_a_replacement)
    try:
        with caplog.at_level(logging.INFO):
            predecessor.state = AgentState.DEGRADED
            first = await ship.pool.check_health()
            replacement = ship.registry.get(SLOT)
            assert first["recycle_failures"] == 1, first
            assert replacement is not None and replacement is not predecessor
            assert gossip.update_local.call_count == 1  # premise: the first wire raised at its gossip update
            assert stop_attempts == [replacement]  # premise: the rollback tried to stop it and could not
            assert replacement.is_replacement is False  # that wire consumed the mark before it raised

            # The kept replacement runs and fills its working memory. Then it degrades, its own recycle fails before
            # it stops, and the pool re-wires the same live object (pool.py:216-218); this wire succeeds.
            replacement.working_memory.record_action("handled the medical queue", source="proactive")
            gossip.update_local.side_effect = None
            replacement.state = AgentState.DEGRADED
            second = await ship.pool.check_health()
    finally:
        monkeypatch.undo()  # the fixture's pool.stop() stops the replacement for real, however the test ended

    assert second["recycle_failures"] == 1, second
    assert ship.registry.get(SLOT) is replacement and stop_attempts == [replacement, replacement]
    assert gossip.update_local.call_count == 2  # the re-wire ran its gossip update
    context = replacement._orientation_context
    assert context.lifecycle_state == "restart"
    assert replacement._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    text = replacement._build_temporal_context()
    assert "RECYCLE RECORD" not in text and "Your working memory starts empty" not in text
    assert replacement.working_memory.render_context() != ""  # what that line would have denied
    assert RECYCLE_LOG not in caplog.text  # neither wire oriented it as a recycle


# -- the announcement: only a new individual joins the crew -------------------------------------------------------


async def test_only_a_crew_member_with_no_restored_identity_is_announced_as_joining_the_crew(
    ship: _Ship,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)
    ward_room = MagicMock()
    ward_room.list_channels = AsyncMock(return_value=[SimpleNamespace(name="All Hands", id="ch-all-hands")])
    ward_room.create_thread = AsyncMock()
    # finalize attaches the Ward Room after the boot wires, with no setter (finalize.py:6147), so the boot wire above
    # posted nothing, as in a real boot.
    ship.onboarding._ward_room = ward_room

    replacement = await _recycle(ship, predecessor)
    await ship.onboarding.wire_agent(replacement)  # as the pool re-wires a live agent
    assert ward_room.create_thread.await_count == 0  # a returning crew member does not join the crew

    added_id = await ship.pool.add_agent()
    assert added_id is not None and ship.identity.get_by_slot(added_id) is None
    assert ward_room.create_thread.await_count == 1  # a new individual still does
    kwargs = ward_room.create_thread.await_args.kwargs
    assert kwargs["title"].startswith("Welcome Aboard")
    assert "joins the crew" in kwargs["body"]
