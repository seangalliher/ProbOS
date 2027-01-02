"""Phase 8: Finalization — proactive loop, service wiring, startup event (AD-517).

Creates the proactive cognitive loop, WardRoomRouter, SelfModManager,
DreamAdapter, re-wires dream callbacks, patches late-init onboarding
dependencies, and announces startup to the Ward Room.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable
from types import MethodType
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import FinalizationResult
from probos.tools.browser.lifecycle import BrowserActor, BrowserAuthorityBasis, BrowserOwnerRegistry
from probos.crew_utils import is_crew_agent
from probos.startup.crew_start import announce_fresh_start, is_new_crew_start
from probos.credential_store import crew_scope_token
from probos.startup.activation_receipts import (
    begin_activation_receipts,
    boot_camp_receipt,
    night_orders_escalation_receipt,
    record_activation,
    working_memory_cognition_receipt,
)

if TYPE_CHECKING:
    from probos.capability_request import CapabilityRequestStore
    from probos.config import CognitiveConfig, SystemConfig

logger = logging.getLogger(__name__)


def is_authorizing_dispatch_delegate(delegate: Any, bus: Any) -> bool:
    """BF-811: is `delegate` genuinely `bus.dispatch_async` on a real IntentBus?

    `Dispatcher`'s delegating arm deliberately does not evaluate AD-698 --
    checking there too would charge a stateful hook twice per intent -- so it
    trusts its delegate to have done so. Nothing in the `Callable[..., Any]`
    parameter type expresses that, and no source-level check can: three static
    AST designs were defeated during review by aliases, qualified names,
    `functools.partial`, subclasses and `**kwargs`, while also failing on
    legitimate code.

    All three clauses are load-bearing, and review defeated weaker versions by
    execution:

    * `__func__` alone is not enough -- a bound method of a *different*
      `IntentBus` instance satisfies it and was measured delivering through the
      wrong bus (``other_policy_calls 1``).
    * `__self__` alone is not enough -- an override or unrelated method on the
      right object would pass.
    * `isinstance(..., MethodType)` closes a plain object carrying a forged
      ``__func__`` attribute, which was also measured passing.

    This assumes an untampered `IntentBus`: comparing against the mutable class
    attribute cannot detect same-process monkeypatching of the class itself, and
    a subclass that merely *inherits* `dispatch_async` is accepted, since it is
    the same function object.
    """
    from probos.mesh.intent import IntentBus

    return (
        isinstance(delegate, MethodType)
        and delegate.__self__ is bus
        and delegate.__func__ is IntentBus.dispatch_async
    )


def _wire_anomaly_window(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-673: Wire AnomalyWindowManager and subscribe to signal events."""
    if not config.anomaly_window.enabled:
        return False

    from probos.cognitive.anomaly_window import AnomalyWindowManager
    from probos.events import EventType

    emit_fn = getattr(runtime, "_emit_event", None)
    add_listener = getattr(runtime, "add_event_listener", None)
    manager = AnomalyWindowManager(
        config=config.anomaly_window,
        emit_event_fn=emit_fn,
        add_event_listener_fn=add_listener,
    )

    episodic_memory = getattr(runtime, "episodic_memory", None)
    if episodic_memory is not None and hasattr(episodic_memory, "set_anomaly_window_manager"):
        episodic_memory.set_anomaly_window_manager(manager)

    if add_listener is not None:
        async def on_signal_event(event: Any) -> None:
            if isinstance(event, dict):
                event_type = event.get("type", "")
                data = event.get("data", {})
            else:
                event_type = getattr(event, "event_type", getattr(event, "type", ""))
                data = getattr(event, "data", {})

            event_type_value = event_type.value if isinstance(event_type, EventType) else str(event_type)
            if event_type_value == EventType.TRUST_CASCADE_WARNING.value:
                manager.open_window("trust_cascade", str(data))
            elif event_type_value == EventType.LLM_HEALTH_CHANGED.value:
                status = ""
                if isinstance(data, dict):
                    status = data.get("new_status") or data.get("status", "")
                if status in ("degraded", "offline"):
                    manager.open_window("llm_degraded", f"LLM status: {status}")
                elif status in ("operational", "healthy") and manager.is_active():
                    active_window = manager.get_active_window()
                    if active_window:
                        manager.close_window(active_window)

        add_listener(
            on_signal_event,
            event_types=[
                EventType.TRUST_CASCADE_WARNING.value,
                EventType.LLM_HEALTH_CHANGED.value,
            ],
        )

    runtime._anomaly_window_manager = manager
    return True


async def _wire_desktop_ux(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-751: Wire Desktop UX Surface (tray, hotkey, autostart, notifications)."""
    cfg = getattr(config, "desktop", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.experience.desktop.tray import TrayManager
    from probos.experience.desktop.hotkey import HotkeyListener
    from probos.experience.desktop.lifecycle import DesktopLifecycle
    from probos.experience.desktop.notifications import NotificationCenter

    # Single-instance lock (must acquire before anything else)
    lifecycle = DesktopLifecycle(cfg)
    acquired = await lifecycle.acquire_lock()
    if not acquired:
        logger.warning("AD-751: Another instance of ProbOS is already running (lock file exists)")
        return False

    # Register autostart if configured
    if cfg.autostart_enabled:
        await lifecycle.register_autostart()
        logger.info("AD-751: Autostart registration completed")

    # Initialize tray manager
    tray_manager = TrayManager(cfg)
    tray_manager.set_status("idle")
    
    # Start hotkey listener
    hotkey_listener = HotkeyListener(cfg)
    await hotkey_listener.start_listening(cfg.hotkey)
    
    # Initialize notification center
    notification_center = NotificationCenter(cfg)
    
    # Store in runtime for later access
    runtime.desktop_lifecycle = lifecycle
    runtime.tray_manager = tray_manager
    runtime.hotkey_listener = hotkey_listener
    runtime.notification_center = notification_center
    
    logger.info(
        "AD-751: Desktop UX Surface initialized (tray=%s, hotkey=%s, autostart=%s)",
        cfg.tray_autostart,
        cfg.hotkey,
        cfg.autostart_enabled,
    )
    return True


async def _wire_device_consensus(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-843c-2: wire the consensus gate for sensitive device intents (#818).

    Default-OFF (``config.device.enabled``): no proposer pool, no sensitive-intent
    subscription => ``device.location`` / ``device.camera`` / ``device.screen`` stay
    UNREACHABLE -- byte-identical to AD-843c-1, no governance bypass. When enabled:
    create the ``DeviceConsensusProposer`` voter pool (so ``device_actuate`` can
    reach quorum) and subscribe the three ``requires_consensus`` device intents to
    the runtime's consensus dispatch handler.
    """
    # Defensive boundary check (mirrors _wire_self_distillation): some tests pass
    # a MagicMock for config, which makes ``config.device.enabled`` a truthy proxy
    # and would then ``await runtime.create_pool(...)`` on a MagicMock. Skip wiring
    # unless we have a real Pydantic DeviceConfig. In production config.device is
    # always a DeviceConfig, so this is behavior-neutral there.
    from probos.config import DeviceConfig
    device_cfg = getattr(config, "device", None)
    if not isinstance(device_cfg, DeviceConfig):
        return False
    if not device_cfg.enabled:
        return False

    from probos.agents.device_consensus_proposer import DeviceConsensusProposer
    from probos.substrate.device_node import DEVICE_INTENT_DESCRIPTORS
    from probos.types import HandlerLatencyClass

    # The device_actuate voter population (propose-only; never actuates). Sized to
    # the default QuorumPolicy.min_votes so a CONSENSUS-tier actuation reaches quorum.
    runtime.spawner.register_template(
        "device_consensus_proposer", DeviceConsensusProposer
    )
    await runtime.create_pool(
        "device_consensus", "device_consensus_proposer", target_size=3
    )

    # Subscribe the runtime consensus dispatch to the requires_consensus device
    # intents (single source of truth -- the names come from the descriptor list).
    sensitive_intents = [
        d.name for d in DEVICE_INTENT_DESCRIPTORS if d.requires_consensus
    ]
    runtime.intent_bus.subscribe(
        "device_consensus_dispatch",
        runtime._dispatch_device_consensus_intent,
        intent_names=sensitive_intents,
        latency_class=HandlerLatencyClass.DETERMINISTIC,
    )
    return True


def _wire_creative_expression(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-525 v1: Wire CreativeSkillsRegistry + CreativeOutputWriter."""
    cfg = getattr(config, "creative_expression", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.creative.skills_registry import CreativeSkillsRegistry
    from probos.creative.output_writer import CreativeOutputWriter

    emit_fn = getattr(runtime, "emit_event", None)
    registry = CreativeSkillsRegistry()
    registry._emit_event_fn = emit_fn
    writer = CreativeOutputWriter(runtime, cfg)
    writer._emit_event_fn = emit_fn

    runtime.creative_skills_registry = registry  # public attribute (Wave 5 convention #1)
    runtime.creative_output_writer = writer      # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-525: Creative Expression v1 initialized (default_classification=%s; %d skills)",
        cfg.default_classification,
        len(registry.list_skills()),
    )
    return True


def _wire_music(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1378 S0 (#1935): build the music host client and the practice record service.

    Off unless ``config.music.enabled``. Takes are written through ``runtime.creative_output_writer``, so without it the
    tool stays unoffered. The practice record service is given ``runtime.records_store`` as its records reader when the
    runtime has one. Starts nothing: the host's worker starts on the first call that needs it. The tool itself is
    registered and offered per run by ``WorkItemAgenticExecutor``.
    """
    cfg = getattr(config, "music", None)
    if getattr(cfg, "enabled", False) is not True:
        return False
    writer = getattr(runtime, "creative_output_writer", None)
    if writer is None:
        logger.warning(
            "AD-1378: music is enabled but creative_expression is off, so takes could not be recorded; the tool stays unoffered"
        )
        return False
    threads = getattr(runtime, "chat_thread_store", None)
    callsigns = getattr(runtime, "callsign_registry", None)
    if threads is None or callsigns is None:
        logger.warning(
            "AD-1378: music is enabled but the runtime has no chat thread store or callsign registry, so takes could not "
            "be bound to the Captain's words; the tool stays unoffered"
        )
        return False

    from probos.audio.expressive.host_client import MusicHostClient
    from probos.skills.violin.practice_record import PracticeRecordService

    runtime.music_host = MusicHostClient(python_path=cfg.python_path, host_config_path=cfg.host_config_path)  # public attribute (Wave 5 convention #1)
    runtime.practice_records = PracticeRecordService(writer, threads, callsigns, records=getattr(runtime, "records_store", None))  # public attribute (Wave 5 convention #1)
    offered = ", ".join(f"{role} ({callsigns.get_callsign(role) or '(no crew member)'})" for role in cfg.crew_allowlist)
    logger.info(
        "AD-1378: music host client and practice record service built, nothing started (the host starts on the first call); "
        "the synthesizer tool is offered to: %s",
        offered or "(no one: music.crew_allowlist is empty)",
    )
    return True


def _wire_hearing(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1378 S1 (#1935): build the hearing listener and the mute control.

    Off unless ``config.hearing.enabled``; off or on, both runtime attributes exist, and off they are ``None``. The control
    reads and writes the Captain's mute in ``runtime.profile_store`` and reports through ``runtime.emit_event``. Starts
    nothing: the worker starts on the first listen. The tool itself is registered and offered per run by
    ``WorkItemAgenticExecutor``.
    """
    runtime.hearing_listener = None  # public attributes (Wave 5 convention #1)
    runtime.hearing_control = None
    cfg = getattr(config, "hearing", None)
    if getattr(cfg, "enabled", False) is not True:
        return False
    profiles = getattr(runtime, "profile_store", None)
    if profiles is None:
        logger.warning(
            "AD-1378: hearing is enabled but the runtime has no crew profile store, so the Captain's mute could not be "
            "kept; hearing stays off"
        )
        return False

    from probos.audio.hearing.control import HearingControl, iso_z
    from probos.audio.hearing.listener import HearingListener

    control = HearingControl(runtime.emit_event, profiles=profiles)
    runtime.hearing_listener = HearingListener(python_path=cfg.python_path, profile_path=cfg.profile_path)
    runtime.hearing_control = control
    registry = getattr(runtime, "registry", None)
    callsigns = getattr(runtime, "callsign_registry", None)
    crew = list(registry.all()) if registry is not None else []
    for role in cfg.crew_allowlist:
        callsign = (callsigns.get_callsign(role) if callsigns is not None else "") or "(no crew member)"
        states: list[str] = []
        for member in sorted((a for a in crew if getattr(a, "agent_type", None) == role), key=lambda a: str(a.id)):
            state = control.state(member.id)
            if state.problem is not None:
                states.append("profile missing: treated as muted")
            elif state.muted:
                states.append(f"hearing muted since {iso_z(state.mute_changed_at)}" if state.mute_changed_at else "hearing muted")
            else:
                states.append("hearing on")
        logger.info(
            "AD-1378: hearing built, nothing started (the worker starts on the first listen); %s (%s): %s",
            role,
            callsign,
            ", ".join(states) or "profile missing: treated as muted",
        )
    return True


def _wire_audio_floor(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1378 S2 (#1935): build the audio floor that her two tools hold when one is wired (D10).

    Built when ``config.music.enabled`` or ``config.hearing.enabled`` is true, lessons or not; off or on,
    ``runtime.audio_floor`` exists, and off it is ``None``. Its longest wait for the HXI's speech is
    ``config.lessons.tts_wait_seconds``. Starts nothing.
    """
    runtime.audio_floor = None  # public attribute (Wave 5 convention #1)
    if all(getattr(getattr(config, name, None), "enabled", False) is not True for name in ("music", "hearing")):
        return False

    from probos.audio.floor import AudioFloor

    wait_s = config.lessons.tts_wait_seconds
    runtime.audio_floor = AudioFloor(tts_wait_s=wait_s)
    logger.info("AD-1378 S2: audio floor built, nothing started; its wait for the HXI's speech is at most %s s", wait_s)
    return True


#: AD-1378 S2: the boot reconcile's deadline (seconds). At it the wiring cancels the reconcile and lessons stay off for this boot.
#: A call the reconcile is in that cannot be cancelled (the recording store never abandons a thread call) runs to its end first,
#: so this limits how much of the reconcile starts, not how long one call may take: a call that hangs holds the boot.
LESSON_RECONCILE_S = 30.0


async def _wire_lessons(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1378 S2 (#1935): build the recording store and the lesson service, and settle what the last boot left (D7, D18).

    Off unless ``config.lessons.enabled``; off or on, ``runtime.lessons`` and ``runtime.lesson_recordings`` exist, and they are
    ``None`` unless this answers ``True``. A part of the runtime that lessons need and the runtime lacks is one WARNING naming
    it. The violin skill, its by-ear qualification and the test's mapping to the skill are registered, on every start (each is an
    upsert), in the registry, harness and bridge the runtime has before the service is built; one that cannot be registered is
    one WARNING and lessons still wire, and a part the runtime lacks is a DEBUG line, since lessons work without it. With the
    skill service the runtime has, the service is given the chain of the skill (``ViolinSkillChain``) as ``skills=``; without
    it, none. With it too, the skill nature ledger (``<data_dir>/skill-nature/ledger.jsonl``) is read once, before the recording
    store is built, and ``commission_from_nature`` gives the skill at FOLLOW to each slot whose latest proven row is of another
    timeline, that has a live agent of the row's type and holds no record of the skill yet (every failure of it is logged and
    skipped, and a cancellation passes through); the chain is given the ledger to write what a complete pass proves.
    The service's reconcile runs before either attribute is set. One that raises leaves lessons off for this boot; so
    does one still running at ``LESSON_RECONCILE_S``, which is cancelled there, and the wiring returns once the call it was in
    has ended (a recording-store call cannot be cancelled and runs to its end, so a call that hangs holds the boot).
    A cancellation of the wiring closes the store and is raised again once that call has ended; a service that cannot be built
    closes the store and its error propagates. Starts neither the music host's worker nor the listener's.
    """
    runtime.lessons = None  # public attributes (Wave 5 convention #1)
    runtime.lesson_recordings = None
    cfg = getattr(config, "lessons", None)
    if getattr(cfg, "enabled", False) is not True:
        return False
    missing = [
        part
        for part in (
            "music_host", "practice_records", "hearing_control", "audio_floor", "creative_output_writer", "chat_thread_store",
            "callsign_registry", "data_dir",
        )
        if getattr(runtime, part, None) is None
    ]
    for part in missing:
        logger.warning("AD-1378 S2: lessons are enabled but the runtime has no %s, so lessons stay off", part)
    if missing:
        return False

    from functools import partial
    from pathlib import Path

    from probos.audio.recordings import FilesystemRecordingStore
    from probos.skills.nature import LEDGER_FILE, SKILL_NATURE_DIR, SkillNatureLedger
    from probos.skills.violin.lesson import LessonService, normalise_timeline
    from probos.skills.violin.qualification import NAME as BY_EAR_TEST, ViolinByEarQualification
    from probos.skills.violin.skill import VIOLIN_BY_EAR, ViolinSkillChain, commission_from_nature
    from probos.tools.conversation_scope import in_conversation_thread

    skill_parts = {
        name: getattr(runtime, name, None)
        for name in ("skill_registry", "skill_service", "qualification_harness", "qual_skill_bridge")
    }
    absent = [name for name, part in skill_parts.items() if part is None]
    if absent:
        logger.debug("AD-1378 S2: the runtime has no %s, so the violin skill is wired without what needs it", ", ".join(absent))
    registered: list[str] = []
    if skill_parts["skill_registry"] is not None:
        try:
            await skill_parts["skill_registry"].register_skill(VIOLIN_BY_EAR)
            registered.append(f"skill {VIOLIN_BY_EAR.skill_id}")
        except Exception:
            logger.warning(
                "AD-1378 S2: the %s skill could not be registered, so lessons are wired without it", VIOLIN_BY_EAR.skill_id, exc_info=True
            )
    if skill_parts["qualification_harness"] is not None and skill_parts["qual_skill_bridge"] is not None:
        try:
            skill_parts["qualification_harness"].register_test(ViolinByEarQualification())
            skill_parts["qual_skill_bridge"].register_mapping(BY_EAR_TEST, VIOLIN_BY_EAR.skill_id)
            registered.append(f"qualification {BY_EAR_TEST}")
        except Exception:
            logger.warning(
                "AD-1378 S2: the %s qualification could not be registered, so lessons are wired without it", BY_EAR_TEST, exc_info=True
            )
    if registered:
        logger.info("AD-1378 S2: registered for the violin skill: %s", ", ".join(registered))

    timeline = lambda: None if (o := getattr(runtime, "ontology", None)) is None else o.get_vessel_identity().instance_id
    # The chain gives her the skill, counts her rounds and grades a close (``skills=``). It needs the skill service; a harness or a
    # bridge the runtime lacks only leaves a close ungraded. It reads the vessel's instance id as the service does. With it, the nature
    # ledger commissions each successor before the store is built (a cancellation here has nothing to close) and the chain writes to it.
    skills = None
    if skill_parts["skill_service"] is not None:
        nature = SkillNatureLedger(Path(runtime.data_dir) / SKILL_NATURE_DIR / LEDGER_FILE)
        try:
            current = normalise_timeline(timeline())
        except Exception:
            current = None
            logger.warning(
                "AD-1378 S2b: the vessel's instance id could not be read, so no successor is commissioned from the skill nature ledger",
                exc_info=True,
            )
        registry = getattr(runtime, "registry", None)
        agent_type_of = lambda slot: None if registry is None or (agent := registry.get(slot)) is None else agent.agent_type
        await commission_from_nature(
            nature=nature, skills=skill_parts["skill_service"], timeline_id=current, agent_type_of=agent_type_of
        )
        skills = ViolinSkillChain(
            skills=skill_parts["skill_service"],
            harness=skill_parts["qualification_harness"],
            bridge=skill_parts["qual_skill_bridge"],
            timeline=timeline,
            nature=nature,
        )
    store = FilesystemRecordingStore(Path(runtime.data_dir) / cfg.recordings_dir)
    try:
        service = LessonService(
            recordings=store,
            practice_records=runtime.practice_records,
            writer=runtime.creative_output_writer,
            timeline=timeline,
            emit=runtime.emit_event,
            floor=runtime.audio_floor,
            hearing=runtime.hearing_control,
            threads=partial(in_conversation_thread, runtime),
            callsigns=runtime.callsign_registry,
            config=cfg,
            stasis_s_at_boot=float(getattr(runtime, "_stasis_duration", 0.0) or 0.0),
            skills=skills,
        )
    except BaseException:
        store.close()
        raise
    try:
        await asyncio.wait_for(service.reconcile(), timeout=LESSON_RECONCILE_S)
    except asyncio.CancelledError:
        store.close()
        raise
    except Exception:
        store.close()
        logger.warning(
            "AD-1378 S2: the lesson service's boot reconcile failed, or was still running at its %s-second deadline and was cancelled, "
            "so lessons stay off for this boot",
            LESSON_RECONCILE_S,
            exc_info=True,
        )
        return False
    runtime.lesson_recordings = store
    runtime.lessons = service
    callsigns = runtime.callsign_registry
    for role in cfg.crew_allowlist:
        logger.info(
            "AD-1378 S2: lesson service built and its recordings reconciled; allowlisted for lessons: %s (%s)",
            role,
            callsigns.get_callsign(role) or "(no crew member)",
        )
    if not cfg.crew_allowlist:
        logger.info(
            "AD-1378 S2: lesson service built and its recordings reconciled; no one is allowlisted for lessons "
            "(lessons.crew_allowlist is empty)"
        )
    return True


def _wire_classification_gate(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-530 v1: Wire ClassificationGate observational disclosure gate."""
    cfg = getattr(config, "classification_gate", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.security.classification import ClassificationGate

    emit_fn = getattr(runtime, "emit_event", None)
    runtime.classification_gate = ClassificationGate(runtime, emit_event=emit_fn)  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-530: ClassificationGate built, not invoked (%d patterns): nothing calls check_disclosure (BF-927, #1657)",
        runtime.classification_gate.pattern_count,
    )
    return True


def _wire_workstation_types(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1022: construct the WorkstationTypeRegistry + register OSS baseline types.

    The registry is ALWAYS constructed (so a later overlay finalize hook can
    register a commercial workstation type into it — DD-6 "the registry may still
    be constructed; it just isn't surfaced"), but the OSS baseline types are
    registered only when ``WorkstationsConfig.enabled``. Default-OFF ⇒ the registry
    is dormant: empty of baselines, and the API/HXI surface stays hidden.

    Must run BEFORE ``run_finalize_hooks`` so the registry exists when an overlay
    hook tries to register into it. Log-and-degrade: a duplicate/invalid baseline
    registration never aborts boot. Returns ``True`` when baselines were registered.
    """
    from probos.workstations.registry import (
        WorkstationRender,
        WorkstationType,
        WorkstationTypeRegistry,
    )

    registry = WorkstationTypeRegistry()
    runtime.workstation_type_registry = registry  # public attribute (Wave 5 convention #1)

    # AD-1024: register the native ``mcp-app`` workstation type when the AD-597
    # MCP App Host is enabled. Done BEFORE the workstations early-return so the
    # type exists even when ``workstations.enabled`` is False (the catalog
    # endpoint still hides it until workstations are enabled); the gallery's
    # per-app render targets come from ``/api/mcp-apps``, not this catalog.
    mcp_cfg = getattr(config, "mcp_app_host", None)
    if mcp_cfg and getattr(mcp_cfg, "enabled", False):
        registry.register(WorkstationType(
            id="mcp-app", label="MCP Apps", tier="oss",
            render=WorkstationRender(kind="native", component_key="mcp-app"),
        ))

    cfg = getattr(config, "workstations", None)
    if not cfg or not cfg.enabled:
        logger.info(
            "AD-1022: workstations disabled; registry constructed dormant (no baseline types)"
        )
        return False

    # OSS baseline native types. The ``component_key`` is resolved client-side by
    # the HXI launcher; the monaco/browser/chat React components land in their own
    # ADs (AD-1021 et al.) — until then the launcher honest-degrades to a
    # "not yet available" placeholder. No commercial code is referenced here.
    baselines: tuple[tuple[str, str, str], ...] = (
        ("monaco", "Code Editor", "monaco"),
        ("browser", "Browser", "browser"),
        ("chat", "Chat", "chat"),
    )
    registered = 0
    for type_id, label, component_key in baselines:
        ok = registry.register(
            WorkstationType(
                id=type_id,
                label=label,
                tier="oss",
                render=WorkstationRender(kind="native", component_key=component_key),
            )
        )
        if ok:
            registered += 1
    logger.info(
        "AD-1022: workstation baseline types registered (%d/%d)",
        registered, len(baselines),
    )
    return True


class BrowserLifecycleAdapter:
    def __init__(
        self, *, registry: BrowserOwnerRegistry | None,
        request_store: CapabilityRequestStore | None,
        authority_basis: BrowserAuthorityBasis,
        approval_tracking_required: bool,
        crew_check: Callable[[Any], bool],
    ) -> None:
        self._registry = registry
        self._request_store = request_store
        self._authority_basis = authority_basis
        self._approval_tracking_required = approval_tracking_required
        self._crew_check = crew_check

    def allows(self, actor: BrowserActor) -> bool:
        return type(actor) is BrowserActor and actor.authority_basis is self._authority_basis

    def is_known_crew_owner(self, agent_id: str) -> bool:
        if self._registry is None or type(agent_id) is not str or not agent_id:
            return False
        owner = self._registry.get(agent_id)
        registered_id = getattr(owner, "id", None)
        agent_type = getattr(owner, "agent_type", None)
        return (
            owner is not None and type(registered_id) is str and registered_id == agent_id
            and type(agent_type) is str and bool(agent_type)
            and self._crew_check(owner) is True
        )

    async def read_pending_browser_work(self, session_id: str) -> int | None:
        from probos.capability_request import CapabilityRequest, validate_action_payload

        store = self._request_store
        if store is None:
            return None if self._approval_tracking_required else 0
        pending = await store.list_pending()
        if type(pending) is not list:
            return None
        count = 0
        for request in pending:
            if type(request) is not CapabilityRequest:
                return None
            if request.kind != "action":
                continue
            payload = validate_action_payload(request.payload)
            if payload is None:
                return None
            if payload["tool_id"] != "browser":
                continue
            bound = payload["session_id"]
            if not bound:
                return None
            if bound == session_id:
                count += 1
        return count


def _wire_browser_tool(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-706: Register BrowserTool in the ToolRegistry (default-disabled).

    Synchronous portion of the wiring; the async portion (RecordingReaper
    start, AD-706b) is invoked separately via ``_start_recording_reaper``
    from the async ``finalize_startup`` caller.

    BF-753: this function declares reaper attributes it owns and nothing else.
    It used to also null ``mcp_workbench`` / ``mcp_workbench_reaper`` as a
    pre-declaration, but it runs 715 lines AFTER the MCP block that wires them,
    so every boot built the workbench and then discarded the handle.
    """
    cfg = getattr(config, "browser_tool", None)
    if not cfg or not cfg.enabled:
        return False
    if getattr(runtime, "tool_registry", None) is None:
        logger.warning("AD-706: tool_registry not available; skipping BrowserTool wiring")
        return False

    # Lazy Playwright import — missing optional dep at import time must not crash startup.
    try:
        from playwright.async_api import async_playwright  # noqa: F401  # type: ignore[import-not-found]
    except ImportError:
        logger.warning(
            "AD-706: playwright not installed; install probos[browser] and run 'playwright install chromium'"
        )
        return False

    from probos.tools.browser.tool import BrowserTool

    emit_fn = getattr(runtime, "emit_event", None)
    audit_log = getattr(runtime, "audit_log", None)
    ontology = getattr(runtime, "ontology", None)
    lifecycle = BrowserLifecycleAdapter(
        registry=getattr(runtime, "registry", None),
        request_store=getattr(runtime, "capability_request_store", None),
        authority_basis=(
            BrowserAuthorityBasis.SHARED_CREW_SCOPE if crew_scope_token(runtime)
            else BrowserAuthorityBasis.SINGLE_OPERATOR_COMPATIBILITY
        ),
        approval_tracking_required=config.approval_inbox.enabled,
        crew_check=lambda owner: is_crew_agent(owner, ontology),
    )
    browser_tool = BrowserTool(
        config=cfg,
        audit_log=audit_log,
        emit_event=emit_fn,
        runtime=runtime,
        authorization=lifecycle,
        ownership=lifecycle,
        pending_work_reader=lifecycle,
    )
    runtime.tool_registry.register(
        browser_tool,
        domain="*",
        tags=["browser", "computer_use"],
        provider="ship_computer",
        enabled=True,
        default_permissions={
            "ensign": "none",
            "lieutenant": "read",
            "commander": "write",
            "senior_officer": "full",
        },
        concurrency="concurrent",
    )
    runtime.browser_tool = browser_tool  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-706: BrowserTool registered (headless=%s, allowlist=%s)",
        cfg.headless, cfg.domain_allowlist,
    )

    # AD-706f / AD-1016: credential vault — opt-in via cfg.credential_vault.enabled.
    # Backend selector (cfg.credential_vault.backend):
    #   "file" (default): EncryptedFileCredentialVault — requires a non-empty
    #     auth.crew_scope_token (Fernet KEK derivation). Honest-degrade to None.
    #   "keychain" (AD-1016): KeyringCredentialBackend over the OS keychain, which
    #     is already encrypted at rest — so it requires enabled=True but NOT a
    #     crew_scope_token (the metadata sidecar holds no secret values).
    runtime.credential_vault = None
    vault_cfg = getattr(cfg, "credential_vault", None)
    crew_token = crew_scope_token(runtime)  # BF-908: the keyring's token, else the config's
    backend = getattr(vault_cfg, "backend", "file") if vault_cfg is not None else "file"
    if vault_cfg is not None and vault_cfg.enabled and backend == "keychain":
        try:
            from pathlib import Path
            from probos.security.keyring_backend import KeyringCredentialBackend
            vault = KeyringCredentialBackend(
                service_name=vault_cfg.keyring_service_name,
                index_path=Path(vault_cfg.keyring_index_path),
            )
            runtime.credential_vault = vault
            n_refs = len(getattr(vault, "_refs", {}))
            logger.info(
                "AD-1016 keychain credential backend enabled (%d credentials indexed)",
                n_refs,
            )
        except Exception:
            logger.warning(
                "AD-1016: keychain credential backend construction failed; "
                "runtime.credential_vault stays None (vault disabled this run)",
                exc_info=True,
            )
    elif vault_cfg is not None and vault_cfg.enabled and crew_token:
        try:
            from pathlib import Path
            from probos.tools.browser.credentials import (
                EncryptedFileCredentialVault,
                _derive_kek,
            )
            kek = _derive_kek(crew_token)
            vault = EncryptedFileCredentialVault(
                path=Path(vault_cfg.file_path),
                kek=kek,
                crew_scope_token=crew_token,
            )
            runtime.credential_vault = vault
            # Sync count via the in-memory loaded state (avoid async dispatch
            # at startup time — vault constructor already loaded the sidecar).
            n_refs = len(getattr(vault, "_refs", {}))
            logger.info("AD-706f credential vault enabled (%d credentials loaded)", n_refs)
        except Exception:
            logger.warning(
                "AD-706f: credential vault construction failed; "
                "runtime.credential_vault stays None (vault disabled this run)",
                exc_info=True,
            )
    elif vault_cfg is not None and vault_cfg.enabled and backend == "file" and not crew_token:
        logger.warning(
            "AD-706f: credential_vault.enabled=True but no crew-scope token "
            "is set; vault disabled. Set one with `probos crew-token set` "
            "(BF-908) and restart to enable."
        )

    # AD-706b: RecordingReaper attribute is declared here; the actual async
    # start happens via ``_start_recording_reaper`` from the async caller.
    runtime.recording_reaper = None
    # AD-733-1: AttachmentReaper attribute -- async-started below.
    runtime.attachment_reaper = None
    # AD-986d: TranscriptReaper attribute -- default-off; async-started below.
    runtime.transcript_reaper = None
    return True


def _wire_egress_policy(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-456 + BF-751: build the outbound egress policy from config.

    Extracted from ``finalize_startup`` so the allowlist wiring is reachable by a
    test. It had none, and the omission was invisible: the policy kept the
    hardcoded loopback-only default, and the MCP bridge — which consults it
    unconditionally — could never reach any external server.
    """
    from probos.security.egress import EgressPolicy

    runtime.egress_policy = EgressPolicy(
        emit_event=getattr(runtime, "emit_event", None),
        deny_by_default=config.security_infra.egress_deny_by_default,
        allowlist=list(config.security_infra.egress_allowlist),
    )
    logger.info(
        "AD-456: EgressPolicy wired (deny_by_default=%s, %d allowlisted host(s))",
        config.security_infra.egress_deny_by_default,
        len(config.security_infra.egress_allowlist),
    )
    return True


def _warn_on_mcp_egress_mismatch(config: Any, store: Any, policy: Any) -> int:
    """BF-751: report every registered MCP host the egress policy will refuse.

    Registering a server is a statement of operator intent. When the allowlist
    disagrees, the failure was previously invisible: the transport raises
    ``egress_blocked`` deep inside ``list_tools``, the workbench honest-degrades
    to an empty tool list, and the agent is simply never offered the tool. The
    Captain sees a connected server and a crew that ignores it.

    Say it once at boot, where the operator can act on it, and name the setting
    that fixes it. Returns the number of refused hosts (0 when all agree).
    """
    if policy is None:
        return 0
    urls = {s.url for s in config.mcp.servers if s.type == "http" and s.url}
    try:
        urls |= {r.url for r in store.list_sync() if r.type == "http" and r.url}
    except Exception:
        logger.debug("BF-751: could not list stored MCP servers", exc_info=True)

    refused = sorted(u for u in urls if not policy.is_allowed(u))
    for url in refused:
        logger.warning(
            "BF-751: MCP server %s is registered but egress-denied, so no agent "
            "can discover or call its tools. Add its host to "
            "security_infra.egress_allowlist to permit it.",
            url,
        )
    return len(refused)


async def _seed_config_mcp_servers(config: Any, store: Any) -> int:
    """BF-750: persist ``config.mcp.servers`` into the store. Returns rows added.

    Seed-if-absent, never overwrite. The store is the runtime-mutable surface: a
    Captain may have disabled a server, re-tiered its risk, or edited it through
    the CRUD API, and a boot-time overwrite would silently undo that. An
    operator who changes a URL in ``system.yaml`` after first boot changes it in
    the store too — stated here rather than discovered later.

    Existence is keyed on the derived (or configured) NAME, not the URL, because
    the name is what grants are issued against. Matching on URL would let a
    config edit orphan every ``mcp:{server}`` grant.

    Log-and-degrade throughout. A server carrying an Authorization header is
    refused by the store's secret-guard by design (the secret must go through
    the credential vault, not a config file); that must not stop the boot, and
    the bridge still holds the registration either way.
    """
    from probos.integrations.mcp_bridge.store import (
        McpServerRecord,
        derive_server_name,
        validate_record,
    )

    existing = {rec.name for rec in store.list_sync()}
    added = 0
    for srv in config.mcp.servers:
        name = srv.name or derive_server_name(
            server_type=srv.type, url=srv.url, command=srv.command
        )
        if not name:
            logger.warning(
                "BF-750: could not derive a store name for the configured %s MCP "
                "server (url=%r command=%r); it stays bridge-only and no agent "
                "can discover it. Set 'name:' on the entry to fix this.",
                srv.type, srv.url, srv.command,
            )
            continue
        if name in existing:
            continue
        try:
            record = McpServerRecord(
                name=name,
                type=srv.type,
                url=srv.url,
                headers=dict(srv.headers),
                command=srv.command,
                args=list(srv.args),
                env=dict(srv.env),
                cwd=srv.cwd,
                timeout_seconds=srv.timeout_seconds,
            )
            # Defense in depth: ``McpServerStore.create`` checks only name
            # uniqueness -- the secret-guard and the stdio command allowlist
            # live in ``validate_record``, which until now only the CRUD router
            # called. Without this, a config entry carrying
            # ``Authorization: Bearer ...`` would be written to mcp_servers.db
            # in plaintext, and a stdio entry could name a command the
            # allowlist forbids. The config path must clear the same gate the
            # API path clears.
            validate_record(record, command_allowlist=list(config.mcp.command_allowlist))
            await store.create(record)
        except Exception:
            logger.warning(
                "BF-750: could not seed configured MCP server %r into the store; "
                "it stays bridge-only and no agent can discover it. A server "
                "carrying credentials in config is refused by design — declare "
                "it through the credential vault instead.",
                name, exc_info=True,
            )
            continue
        existing.add(name)
        added += 1
        logger.info(
            "BF-750: seeded configured MCP server %r into the store; agents can "
            "now discover it once they are granted mcp:%s",
            name, name,
        )
    return added


def _wire_mesh_intent_tools(*, runtime: Any) -> list[str]:
    """AD-909: Seed the universal mesh read-intents into the PERSISTENT catalog.

    ``web_search`` / ``read_page`` / ``http_fetch`` are wrapped as first-class
    Tools by ``register_mesh_intent_tools`` (AD-856) — but before AD-909 that ran
    only lazily inside the per-dispatch executor, so the three reads were absent
    from ``GET /api/tools`` (and the AD-885 capability lens / AD-899 certification
    console) until an agent first used one. That left the Captain unable to *see*
    web-search/page-read/http-fetch in the catalog, or to turn one off for a
    specific agent — even though the AD-423/894 ``ToolAccessGrant`` model fully
    supports a per-agent off-switch.

    This registers them into ``runtime.tool_registry`` at startup, tagged
    ``provider="mesh"`` and READ-for-all (empty ``default_permissions`` → the
    registry's ship-wide default grants READ to every rank). Registration is
    idempotent — the dispatch path's later call finds them already present and
    skips. The off-switch is a reversible, audit-retained Captain
    ``is_restriction`` grant (permission ``none``), which ``resolve_permission``
    restricts the READ-for-all base down to NONE; no new consensus gate is
    introduced (Minimal Authority). Honest-degrade: returns ``[]`` and logs when
    the registry or intent bus is unavailable.
    """
    registry = getattr(runtime, "tool_registry", None)
    intent_bus = getattr(runtime, "intent_bus", None)
    if registry is None or intent_bus is None:
        logger.warning(
            "AD-909: tool_registry or intent_bus unavailable; universal mesh "
            "read-intents not seeded into the persistent catalog (they will "
            "still register lazily on first agentic dispatch)"
        )
        return []
    from probos.cognitive.agentic_dispatch import register_mesh_intent_tools

    ids = register_mesh_intent_tools(registry, intent_bus, provider="mesh")
    logger.info(
        "AD-909: seeded %d universal mesh read-intents into the tool catalog: %s",
        len(ids), ", ".join(ids),
    )
    return ids


def _configured_api_key_pairs(cognitive: CognitiveConfig) -> tuple[tuple[str, str], ...]:
    """``(f"llm_api_key_{tier}", key)`` for each tier of ``_LLM_TIERS`` whose resolved key is not empty (#1820 R1).

    ``CognitiveConfig.tier_config`` resolves a tier without its own key to the shared one, so the shared key appears
    once for each such tier. ``_wire_secret_masker`` gives these pairs to the secret masker, which reads them on
    each pass.
    """
    from probos.cognitive.llm_client import _LLM_TIERS  # AD-732: single source of truth

    pairs: list[tuple[str, str]] = []
    for tier in _LLM_TIERS:
        key = cognitive.tier_config(tier)["api_key"]
        if key:
            pairs.append((f"llm_api_key_{tier}", key))
    return tuple(pairs)


def _wire_visiting_sessions(*, runtime: Any, secret_masker: Any) -> None:
    """AD-1335 (#1557): hand the build dispatcher the masker (ad-1337 R33) and, with the flag on, the sandboxes."""
    if getattr(runtime, "build_dispatcher", None) is None:
        return
    from probos.security.build_sandbox import make_build_sandboxes

    runtime.build_dispatcher.set_visiting_session(
        secret_masker=secret_masker,
        sandboxes=make_build_sandboxes(
            runtime.config.execution,
            gate=getattr(runtime, "command_policy_gate", None),  # AD-1335: the runtime's one gate
            masker=secret_masker,
            audit_log=lambda: getattr(runtime, "audit_log", None),
            admission=getattr(runtime, "admission_service", None),
        ),
    )


def _wire_secret_masker(*, runtime: Any) -> Any:
    """AD-1337 S2 (#1560): build the runtime's secret masker and start priming the GitHub value.

    Sets ``runtime.secret_registry`` (always: AD-1337 S4 registers per-run values in it) and ``runtime.secret_masker``,
    and returns the masker for the runtime's ``ToolExecutor``; each dispatch executor reads it from the runtime.
    ``ProbOSRuntime.__init__`` builds ``runtime.credential_store`` unconditionally, so a production runtime always has
    a masker; a runtime without a real store (a test double) gets None and masks nothing.
    """
    from probos.config import SystemConfig
    from probos.credential_store import CredentialStore
    from probos.security.secret_masking import EnvSecretSource, SecretMasker, SecretRegistry, secret_registry_of

    # AD-1337 S4: ProbOSRuntime builds the registry, because the boot loop registers stored MCP servers before this
    # runs; a runtime double without one gets one here.
    registry = secret_registry_of(runtime)
    runtime.secret_registry = registry if registry is not None else SecretRegistry()
    runtime.secret_masker = None
    runtime.secret_masking_prime_task = None
    store = getattr(runtime, "credential_store", None)
    if not isinstance(store, CredentialStore):
        logger.warning("AD-1337: no CredentialStore on the runtime; tool output is not masked")
        return None
    # #1820 R1: the tiers' API keys, read from runtime.config at each pass; a double without a SystemConfig gets none.
    has_config = isinstance(getattr(runtime, "config", None), SystemConfig)
    runtime.secret_masker = SecretMasker(
        credential_store=store, registry=runtime.secret_registry, env_source=EnvSecretSource(),
        config_values=(lambda: _configured_api_key_pairs(runtime.config.cognitive)) if has_config else None,
    )
    masker = runtime.secret_masker
    # AD-1337 S2: every registry call waits for the priming (the masker bounds the wait), so the first one is masked
    # with what the priming adds. Marked before the task exists, so no call can run between the two.
    masker.begin_priming()
    # AD-824: the runtime owns the task (one bounded task, which leaves the registry when it ends), so a stop's
    # background sweep, which a failed start's rollback (BF-882) runs too, cancels a priming still in ``gh``. The
    # window is not ended by that cancel: the worker thread cannot be cancelled, and the value is primed only when
    # it returns. Only the worker's ``finally`` or the masker's bound ends it. The thread ends within the CLI's
    # timeout and holds nothing a teardown closes.
    runtime.secret_masking_prime_task = runtime._spawn_background(
        _prime_secret_masking(store, masker), "secret_masking_prime",
    )
    return masker


def _prime_secret_masking_worker(store: Any, masker: Any) -> str | None:
    """AD-1337 S2: the priming's worker-thread body.

    ``get`` keeps the GitHub value for the masker, whichever step resolves it. The empty ``mask_text`` pass then
    loads the store file and builds the masker's pattern table here, so neither happens on the loop at the first
    tool call, even when the environment answered ``get`` before the store file was read. ``end_priming`` runs last
    whatever happened, so a failure releases the tool calls waiting on the priming.
    """
    try:
        return store.get("github", requester="secret_masking")
    finally:
        masker.mask_text("")  # never raises for a str: a failed pass logs its type only (AD-1337 D7)
        masker.end_priming()


async def _prime_secret_masking(store: Any, masker: Any) -> None:
    """AD-1337 S2: resolve the GitHub credential once, in a worker thread, so a token only ``gh auth token`` knows is
    masked from the first tool call: ``_wire_secret_masker`` marks the masker priming, and every registry call waits
    until the worker ends it (``ToolExecutor._invoke_once``), for at most the masker's ``DEFAULT_PRIMING_TIMEOUT_S``.

    The read keeps ``get``'s department and tier gates. It writes no access row (``_log_access`` needs a running loop
    in its own thread), and the value goes to the masker only, as the masker's own store read does. A failure, or no
    ``gh``, only means a CLI-only token is masked after its first ``get``; startup never waits on this task.
    """
    try:
        value = await asyncio.to_thread(_prime_secret_masking_worker, store, masker)
    except Exception as exc:
        logger.warning("AD-1337: priming the github credential for masking failed (%s)", type(exc).__name__)
        return
    logger.info("AD-1337: github credential primed for masking (found=%s)", value is not None)


async def _start_recording_reaper(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-706b: start the recording retention reaper if recording is enabled."""
    cfg = getattr(config, "browser_tool", None)
    if not cfg or not getattr(cfg, "enabled", False):
        return
    if not getattr(cfg, "recording_enabled", False):
        return
    try:
        from probos.tools.browser.recording_reaper import RecordingReaper
        emit_fn = getattr(runtime, "emit_event", None)
        reaper = RecordingReaper(cfg=cfg, emit_event_fn=emit_fn)
        await reaper.start()
        runtime.recording_reaper = reaper
        logger.info(
            "AD-706b: RecordingReaper started (interval=%ds, retention=%dd, dir=%s)",
            cfg.recording_reaper_interval_seconds,
            cfg.recording_retention_days,
            cfg.recording_dir,
        )
    except Exception:
        logger.warning(
            "AD-706b: RecordingReaper start failed; recordings will not be reaped this run",
            exc_info=True,
        )


async def _start_attachment_reaper(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-733-1: start the AttachmentStore retention reaper.

    Active when ``perception.enabled`` (ephemeral frames present), when
    ``attachments.max_store_bytes > 0`` (LRU safety net active for any
    producer), or (BF-918) when spoken TTS audio has a retention window.
    Tier-2 honest-degrade on construction failure -- the
    runtime keeps booting; attachments simply will not be reaped.
    """
    perception_cfg = getattr(config, "perception", None)
    attachments_cfg = getattr(config, "attachments", None)
    if attachments_cfg is None:
        return
    perception_enabled = bool(getattr(perception_cfg, "enabled", False))
    lru_enabled = int(getattr(attachments_cfg, "max_store_bytes", 0)) > 0
    tts_ttl_enabled = int(getattr(attachments_cfg, "tts_audio_retention_seconds", 0)) > 0
    if not (perception_enabled or lru_enabled or tts_ttl_enabled):
        return
    try:
        from probos.attachments.reaper import AttachmentReaper
        from probos.routers.chat import _get_attachment_store

        store = _get_attachment_store(runtime)
        emit_fn = getattr(runtime, "emit_event", None)
        reaper = AttachmentReaper(
            store,
            perception_cfg=perception_cfg,
            attachments_cfg=attachments_cfg,
            event_emitter=emit_fn,
        )
        await reaper.start()
        runtime.attachment_reaper = reaper
        logger.info(
            "AD-733-1: AttachmentReaper started "
            "(interval=%ds, frame_retention=%ds, max_store_bytes=%d)",
            int(getattr(perception_cfg, "reaper_interval_seconds", 60)),
            int(getattr(perception_cfg, "frame_retention_seconds", 300)),
            int(getattr(attachments_cfg, "max_store_bytes", 0)),
        )
    except Exception:
        logger.warning(
            "AD-733-1: AttachmentReaper start failed; "
            "attachments will not be reaped this run",
            exc_info=True,
        )


async def _start_transcript_reaper(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-986d: start the transcript retention reaper when retention is enabled.

    Default-off: ``memory.transcript_retention_days <= 0`` keeps the recording
    forever (opt-in), so the reaper is not started and the transcript store is
    byte-identical. Tier-2 honest-degrade on construction failure -- the runtime
    keeps booting; transcripts simply are not reaped this run.
    """
    mem_cfg = getattr(config, "memory", None)
    if mem_cfg is None:
        return
    retention_days = int(getattr(mem_cfg, "transcript_retention_days", 0))
    if retention_days <= 0:
        return
    store = getattr(runtime, "chat_thread_store", None)
    if store is None:
        return
    try:
        from probos.threads.transcript_reaper import TranscriptReaper

        interval = int(getattr(mem_cfg, "transcript_reaper_interval_seconds", 3600))
        reaper = TranscriptReaper(
            store, retention_days=retention_days, interval_seconds=interval
        )
        await reaper.start()
        runtime.transcript_reaper = reaper
        logger.info(
            "AD-986d: TranscriptReaper started (interval=%ds, retention=%dd)",
            interval,
            retention_days,
        )
    except Exception:
        logger.warning(
            "AD-986d: TranscriptReaper start failed; "
            "transcripts will not be reaped this run",
            exc_info=True,
        )


def _start_voice_prewarm(*, runtime: Any, config: "SystemConfig", delay_seconds: float | None = None) -> None:
    """AD-738g S2 (#1662): warm the resident Kokoro worker in the background, after boot.

    Only when speech is on, ``tts.backend`` is ``kokoro`` and ``tts.kokoro.prewarm`` is set, and only
    with the runtime's own voice synthesis service; otherwise nothing starts. The task is stored on
    ``runtime.voice_prewarm_task`` and never awaited here (a plain function, so startup cannot wait on
    it); shutdown cancels and awaits it before the voice service closes (``startup/shutdown.py``). It
    waits ``PREWARM_DELAY_SECONDS`` first; ``delay_seconds`` overrides that for tests.
    """
    runtime.voice_prewarm_task = None
    tts = getattr(config, "tts", None)
    if tts is None or tts.enabled is not True or tts.backend != "kokoro":
        return
    if tts.kokoro.prewarm is not True:
        logger.info("AD-738g S2: tts.kokoro.prewarm is off; the first reply starts the kokoro worker")
        return
    from probos.audio.tts.kokoro_backend import PREWARM_DELAY_SECONDS, KokoroBackend
    from probos.audio.tts.resident import VoiceSynthesisService

    service = getattr(runtime, "voice_synthesis", None)
    if not isinstance(service, VoiceSynthesisService):
        logger.info("AD-738g S2: no voice synthesis service on this runtime; no kokoro prewarm")
        return
    delay = PREWARM_DELAY_SECONDS if delay_seconds is None else delay_seconds
    backend = KokoroBackend(tts.kokoro, service=service)
    runtime.voice_prewarm_task = asyncio.create_task(
        backend.prewarm(delay_seconds=delay), name="ad738g-s2-kokoro-prewarm",
    )
    logger.info("AD-738g S2: kokoro prewarm scheduled in %.0f s", delay)


def _apply_held_conflicts_switch(*, runtime: Any, config: "SystemConfig") -> int:
    """AD-1427 S2a (#2075): set each registered agent's held-conflict switch from ``belief_revision.open_conflicts_enabled``.

    Called after the AD-573 restore, which replaces each restored agent's working memory with one that ``from_dict``
    builds with the switch false (``wire_agent`` had set it on the memory replaced). Returns the number of working
    memories it set (``apply_held_conflicts_switch``). Log-and-degrade: an ``Exception`` is logged as a warning and
    the call returns 0; memories set before it keep their value.
    """
    from probos.cognitive.divergence_conflicts import apply_held_conflicts_switch

    try:
        return sum(1 for agent in runtime.registry.all() if apply_held_conflicts_switch(agent, config))
    except Exception:
        logger.warning("AD-1427: the held-conflict switch was not set after the stasis restore", exc_info=True)
        return 0


async def _start_working_memory_cognition(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-1270 (#1324): attach AD-668/AD-670 to crew working memory and start their cycle.

    Default off: with ``working_memory.cognition_enabled`` false the builder returns ``None``,
    nothing is constructed and working memory behaves as before. Called after the AD-573
    restore, which replaces each restored agent's working memory. Log-and-degrade: an invalid
    value leaves cognition off and every working memory as it is.
    """
    runtime.working_memory_cognition = None
    from probos.cognitive.working_memory_cognition import build_working_memory_cognition

    def _crew_working_memories() -> list[tuple[str, Any]]:
        ontology = getattr(runtime, "ontology", None)
        members: list[tuple[str, Any]] = []
        for agent in runtime.registry.all():
            if not is_crew_agent(agent, ontology):
                continue
            memory = getattr(agent, "working_memory", None)
            if memory is not None:
                members.append((agent.id, memory))
        return members

    try:
        cognition = build_working_memory_cognition(
            working_memory=config.working_memory,
            salience=config.salience,
            metabolism=config.metabolism,
            working_memories=_crew_working_memories,
            # AD-1375: the decay ages a restored entry in vessel-active time. A startup double
            # without the attribute ages on wall time, as before.
            clock=getattr(runtime, "vessel_clock", None),
        )
    except ValueError:  # AD-1270: an invalid metabolism or salience value
        logger.warning(
            "AD-1270: working-memory cognition config is invalid; it stays off this run",
            exc_info=True,
        )
        return
    if cognition is None:
        return
    await cognition.start()
    runtime.working_memory_cognition = cognition
    logger.info(
        "AD-1270: working-memory cognition started for crew working memory (cycle every %.0fs)",
        config.metabolism.cycle_interval_seconds,
    )


def _wire_curriculum_registry(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-507 v1: Wire CoreKnowledgeCurriculumRegistry (read-only catalog)."""
    cfg = getattr(config, "crew_development", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.crew_development.curriculum import CoreKnowledgeCurriculumRegistry

    emit_fn = getattr(runtime, "emit_event", None)
    registry = CoreKnowledgeCurriculumRegistry()
    registry.emit_event = emit_fn
    runtime.curriculum_registry = registry  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-507: Crew Development Framework v1 initialized (curriculum registry; %d modules)",
        len(registry.list_modules()),
    )
    return True


def _late_bind_boot_camp_snapshot(*, runtime: Any) -> bool:
    """BF-261 / AD-1270 (#1324): hand the AD-683 builder to the boot-camp coordinator.

    Phase 7 builds the coordinator before ``runtime.ship_state_snapshot`` exists, so
    finalization binds the builder here, before ``_activate_boot_camp_on_cold_start``
    captures the snapshot. Through the public setter: a builder injected at construction
    is kept. True when the builder was bound.
    """
    coordinator = getattr(runtime, "boot_camp", None)
    if coordinator is None:
        return False
    return coordinator.bind_ship_state_builder(getattr(runtime, "ship_state_snapshot", None))


async def _is_new_crew_start(runtime: Any) -> bool:
    """AD-1270 (#1324): True when this boot starts a new crew, for the AD-638 boot camp.

    BF-941: asks ``probos.startup.crew_start.is_new_crew_start``, the predicate BF-034's
    Phase 5 detector also asks: no previous session record (AD-502's ``_lifecycle_state`` is
    ``first_boot``, or ``reset``) and an empty episode store; a stasis recovery is not one.
    It asks again rather than reading ``runtime.is_cold_start``, a prompt-note window that
    closes at the first dream cycle. The two answers can differ: an episode stored between
    Phase 5 and here skips the boot camp. Fails warm.
    """
    return await is_new_crew_start(runtime._lifecycle_state, getattr(runtime, "episodic_memory", None))


async def _activate_boot_camp_on_cold_start(*, runtime: Any) -> bool:
    """AD-1270 (#1324): enrol a new crew in the AD-638 boot camp.

    Moved from ``startup/dreaming.py``, which runs at Phase 5, before the coordinator
    exists (Phase 7), so it never ran. Called after the AD-683 snapshot late-bind and
    gated on ``_is_new_crew_start``. Returns True when ``activate`` ran; a boot after a
    recorded session, a non-empty episode store or no coordinator does nothing.
    """
    coordinator = getattr(runtime, "boot_camp", None)
    if coordinator is None or not await _is_new_crew_start(runtime):
        return False
    from probos.cognitive.episodic import resolve_sovereign_id
    from probos.cognitive.standing_orders import get_department

    ontology = getattr(runtime, "ontology", None)
    crew_agents = [
        {
            "agent_id": agent.id,
            "memory_id": resolve_sovereign_id(agent),  # BF-992: the id the agent's episodes carry
            "callsign": getattr(agent, "callsign", "") or agent.agent_type,
            "department": getattr(agent, "department", "") or get_department(agent.agent_type) or "unassigned",
        }
        for agent in runtime.registry.all()
        if is_crew_agent(agent, ontology)
    ]
    if not crew_agents:
        return False
    await coordinator.activate(crew_agents)
    return True


def _wire_emergence_collector(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-454/BF-663: wire one collector for classification and/or recording.

    Classification mode subscribes to WARD_ROOM_POST_CREATED and therefore
    requires the Ward Room plus an LLM. Record-only mode persists preclassified
    AD-1121 observations without either dependency or an event listener. No
    trust, Hebbian, or consensus participation.
    """
    from probos.config import EmergenceCollectorConfig, GroundingConfig

    cfg = getattr(config, "emergence_collector", None)
    collector_cfg = (
        cfg if isinstance(cfg, EmergenceCollectorConfig)
        else EmergenceCollectorConfig()
    )
    classification_requested = bool(
        isinstance(cfg, EmergenceCollectorConfig) and cfg.enabled
    )
    grounding_cfg = getattr(config, "grounding", None)
    record_only_on = bool(
        isinstance(grounding_cfg, GroundingConfig)
        and grounding_cfg.referent_gate_enabled
        and grounding_cfg.confab_probe_enabled
    )
    if not classification_requested and not record_only_on:
        return False

    llm_ready = getattr(runtime, "llm_client", None) is not None
    ward_room_ready = getattr(runtime, "ward_room", None) is not None
    if classification_requested and not llm_ready:
        logger.warning(
            "AD-454: EvidenceCollector wants llm_client but runtime.llm_client "
            "is None; classification listener NOT wired. Record-only evidence "
            "persistence remains available when requested."
        )
    if classification_requested and not ward_room_ready:
        logger.warning(
            "AD-454: EvidenceCollector wants ward_room but runtime.ward_room "
            "is None; classification listener NOT wired. Record-only evidence "
            "persistence remains available when requested."
        )
    classification_ready = bool(
        classification_requested and llm_ready and ward_room_ready
    )
    if not classification_ready and not record_only_on:
        return False

    from probos.cognitive.evidence_collector import EvidenceCollector
    from probos.events import EventType

    collector = EvidenceCollector(
        runtime=runtime,
        confidence_threshold=collector_cfg.confidence_threshold,
        dedup_window_seconds=collector_cfg.dedup_window_seconds,
        output_dir=collector_cfg.output_dir,
        llm_tier=collector_cfg.llm_tier,
        trial_id=collector_cfg.trial_id,
        thread_context_limit=collector_cfg.thread_context_limit,
        max_reasoning_chars=collector_cfg.max_reasoning_chars,
    )
    runtime.evidence_collector = collector  # public attribute (Wave 5 convention #1)
    if classification_ready:
        runtime.add_event_listener(
            collector.on_ward_room_post,
            event_types=[EventType.WARD_ROOM_POST_CREATED.value],
        )
    mode = (
        "classification+record"
        if classification_ready and record_only_on
        else "classification"
        if classification_ready
        else "record-only"
    )
    logger.info(
        "AD-454/BF-663: EvidenceCollector wired (mode=%s, trial=%s, "
        "threshold=%.2f, dedup_window=%.0fs, output=%s)",
        mode, collector_cfg.trial_id, collector_cfg.confidence_threshold,
        collector_cfg.dedup_window_seconds, collector_cfg.output_dir,
    )
    return True


def _wire_holodeck_team_simulations(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-510 v1: Wire TeamSimulationOrchestrator + TeamScenarioRegistry.

    Default-False per AD-695 transitional-flag precedent. When disabled,
    no orchestrator is constructed; ``runtime.team_simulation_orchestrator``
    and ``runtime.team_scenario_registry`` are NOT set.
    """
    cfg = getattr(config, "team_simulations", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.holodeck.team_simulations import (
        TeamScenarioRegistry,
        TeamSimulationOrchestrator,
        TeamSimulationStore,
    )

    emit_fn = getattr(runtime, "emit_event", None)

    data_dir: Any = None
    if cfg.persist_to_sqlite:
        ship_data_dir = getattr(runtime, "data_dir", None)
        if ship_data_dir is not None:
            from pathlib import Path as _Path
            data_dir = _Path(ship_data_dir) / cfg.data_subdir
            data_dir.mkdir(parents=True, exist_ok=True)

    registry = TeamScenarioRegistry()
    registry.emit_event = emit_fn
    runtime.team_scenario_registry = registry  # public (Wave 5 conv #1)

    store = TeamSimulationStore(data_dir=data_dir)

    orchestrator = TeamSimulationOrchestrator(
        config=cfg,
        store=store,
        emit_event_fn=emit_fn,
        qualification_harness=getattr(runtime, "qualification_harness", None),
        team_scenario_registry=registry,
    )
    runtime.team_simulation_orchestrator = orchestrator  # public (Wave 5 conv #1)

    logger.info(
        "AD-510: Holodeck team simulations v1 initialized "
        "(harness=%s, registry=%s, persist=%s)",
        orchestrator.qualification_harness is not None,
        orchestrator.team_scenario_registry is not None,
        cfg.persist_to_sqlite,
    )
    return True


def _wire_holodeck_scenarios(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-539b v1: Wire HolodeckGapBridge — gap-driven scenario generation.

    Default-False per AD-695 transitional-flag precedent. When disabled,
    no bridge is constructed; ``runtime.holodeck_gap_bridge`` is not set
    and AD-539 ``trigger_qualification_if_needed`` continues to run with
    its default ``holodeck_bridge=None`` behavior (byte-for-byte
    identical to pre-AD-539b semantics).
    """
    cfg = getattr(config, "holodeck_scenarios", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.holodeck.scenarios import (
        GapScenarioGenerator,
        HolodeckGapBridge,
        HolodeckScenarioStore,
    )

    emit_fn = getattr(runtime, "emit_event", None)

    data_dir: Any = None
    if cfg.persist_to_sqlite:
        ship_data_dir = getattr(runtime, "data_dir", None)
        if ship_data_dir is not None:
            from pathlib import Path as _Path
            data_dir = _Path(ship_data_dir) / cfg.data_subdir
            data_dir.mkdir(parents=True, exist_ok=True)

    generator = GapScenarioGenerator(category_fallback=cfg.category_fallback)
    store = HolodeckScenarioStore(data_dir=data_dir)

    bridge = HolodeckGapBridge(
        config=cfg,
        generator=generator,
        store=store,
        emit_event_fn=emit_fn,
        qualification_harness=getattr(runtime, "qualification_harness", None),
        scenario_registry=getattr(runtime, "discovery_scenario_registry", None),
    )
    runtime.holodeck_gap_bridge = bridge  # public attr (Wave 5 conv #1)

    logger.info(
        "AD-539b: Holodeck scenario generation v1 initialized "
        "(harness=%s, registry=%s, persist=%s)",
        bridge.qualification_harness is not None,
        bridge.scenario_registry is not None,
        cfg.persist_to_sqlite,
    )
    return True


def _wire_discovery_learning(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-512 v1: Wire DiscoveryScenarioRegistry, StrengthMap,
    CapabilityConfidenceScorer, and ZPDCalibrator (observational substrate).
    """
    cfg = getattr(config, "discovery_learning", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.crew_development.discovery import (
        CapabilityConfidenceScorer,
        DiscoveryScenarioRegistry,
        StrengthMap,
        ZPDCalibrator,
    )

    emit_fn = getattr(runtime, "emit_event", None)

    scenario_registry = DiscoveryScenarioRegistry()
    scenario_registry.emit_event = emit_fn
    runtime.discovery_scenario_registry = scenario_registry  # public (Wave 5 conv #1)

    strength_map = StrengthMap()
    strength_map.emit_event = emit_fn
    runtime.strength_map = strength_map  # public (Wave 5 conv #1)

    confidence_scorer = CapabilityConfidenceScorer(
        prior_alpha=cfg.confidence_prior_alpha,
        prior_beta=cfg.confidence_prior_beta,
    )
    confidence_scorer.emit_event = emit_fn
    runtime.capability_confidence_scorer = confidence_scorer  # public (Wave 5 conv #1)

    zpd_calibrator = ZPDCalibrator(
        lower_offset=cfg.zpd_lower_bound,
        upper_offset=cfg.zpd_upper_bound,
    )
    zpd_calibrator.emit_event = emit_fn
    runtime.zpd_calibrator = zpd_calibrator  # public (Wave 5 conv #1)

    logger.info(
        "AD-512: Discovery Learning v1 initialized "
        "(%d scenarios; Beta(α=%.2f, β=%.2f) priors; ZPD band [%.2f, %.2f])",
        len(scenario_registry.list_scenarios()),
        cfg.confidence_prior_alpha,
        cfg.confidence_prior_beta,
        cfg.zpd_lower_bound,
        cfg.zpd_upper_bound,
    )
    return True


def _wire_ship_state_snapshot(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-683 v1: Wire ShipStateSnapshotBuilder (cold-start onboarding)."""
    cfg = getattr(config, "ship_state_snapshot", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.onboarding import ShipStateSnapshotBuilder

    emit_fn = getattr(runtime, "emit_event", None)
    builder = ShipStateSnapshotBuilder(runtime, emit_event=emit_fn)
    runtime.ship_state_snapshot = builder  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-683: ShipStateSnapshotBuilder v1 initialized (cold-start orientation)"
    )
    return True


def _wire_autonomy_boundaries(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-511 v1: Wire InviolableBoundaryRegistry + BoundaryViolationDetector."""
    cfg = getattr(config, "autonomy_boundaries", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.security.autonomy_boundaries import (
        BoundaryViolationDetector,
        InviolableBoundaryRegistry,
    )

    emit_fn = getattr(runtime, "emit_event", None)
    registry = InviolableBoundaryRegistry()
    detector = BoundaryViolationDetector(registry, emit_event=emit_fn)
    runtime.boundary_registry = registry  # public attribute (Wave 5 convention #1)
    runtime.boundary_detector = detector  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-511: Autonomy Boundaries v1 built, not invoked (%d boundaries; %d patterns): nothing calls the detector's scan (BF-927, #1657)",
        len(registry.list_boundaries()),
        detector.pattern_count,
    )
    return True


def _wire_duty_scope_provider(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-508 v1: Wire DutyScopeProvider observational helper."""
    cfg = getattr(config, "scoped_cognition", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.scoped_cognition import DutyScopeProvider

    emit_fn = getattr(runtime, "emit_event", None)
    runtime.duty_scope_provider = DutyScopeProvider(runtime, emit_event=emit_fn)  # public attribute (Wave 5 convention #1)
    logger.info("AD-508: DutyScopeProvider v1 initialized (observational)")
    return True


def _wire_chain_optimizer(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-659 v1 + AD-659b: Wire ChainOptimizer with apply path + persistence."""
    cfg = getattr(config, "chain_optimizer", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.chain_optimizer import ChainOptimizer

    emit_fn = getattr(runtime, "emit_event", None)
    interval = getattr(cfg, "analysis_interval_seconds", 0)
    try:
        interval_int = int(interval)
    except (TypeError, ValueError):
        interval_int = 0
    apply_enabled = bool(getattr(cfg, "apply_enabled", False))
    optimizer = ChainOptimizer(
        runtime,
        analysis_window=cfg.analysis_window,
        latency_p95_ms_floor=cfg.latency_p95_ms_floor,
        success_rate_floor=cfg.success_rate_floor,
        error_rate_ceiling=cfg.error_rate_ceiling,
        min_samples_per_group=cfg.min_samples_per_group,
        apply_enabled=apply_enabled,
        analysis_interval_seconds=interval_int,
        emit_event=emit_fn,
    )
    runtime.chain_optimizer = optimizer
    if interval_int > 0:
        optimizer.start_scheduled_loop()
        # Mirror task onto runtime for shutdown observability (matches
        # `runtime._flush_task` precedent).
        runtime.chain_optimizer_analyze_task = optimizer._loop_task
    logger.info(
        "AD-659b: ChainOptimizer initialized (apply_enabled=%s, "
        "analysis_interval_seconds=%s)",
        apply_enabled,
        interval_int,
    )
    return True


async def _wire_optimization_counselor(
    *, runtime: Any, config: "SystemConfig",
) -> bool:
    """AD-659c v1: Wire OptimizationCounselor watchdog for AD-659b apply path."""
    cfg = getattr(config, "chain_optimizer_counselor", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.optimization_counselor import OptimizationCounselor

    counselor = OptimizationCounselor(
        runtime,
        baseline_window_seconds=cfg.baseline_window_seconds,
        observation_window_seconds=cfg.observation_window_seconds,
        success_rate_drop_floor=cfg.success_rate_drop_floor,
        min_samples_per_window=cfg.min_samples_per_window,
        auto_revert_enabled=cfg.auto_revert_enabled,
    )
    runtime.optimization_counselor = counselor  # public attribute (Wave 5 conv #1)
    try:
        await counselor.start()
    except Exception:
        logger.warning(
            "AD-659c: OptimizationCounselor.start() failed", exc_info=True,
        )
    logger.info(
        "AD-659c: OptimizationCounselor initialized "
        "(auto_revert_enabled=%s, observation_window=%.1fs, drop_floor=%.2f)",
        cfg.auto_revert_enabled,
        cfg.observation_window_seconds,
        cfg.success_rate_drop_floor,
    )
    return True


async def _wire_edge_backfill(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-689: Wire EdgeBackfillService and run a one-shot backfill on warm boot
    if the knowledge_edges table is empty (or force=True)."""
    cfg = getattr(config, "edge_backfill", None)
    if not cfg or not cfg.enabled:
        return False

    knowledge_edges = getattr(runtime, "knowledge_edges", None)
    if knowledge_edges is None:
        logger.debug("AD-689: knowledge_edges unavailable; skipping backfill")
        return False

    from pathlib import Path
    from probos.knowledge.backfill import EdgeBackfillService

    service = EdgeBackfillService(
        knowledge_edges=knowledge_edges,
        ontology=getattr(runtime, "ontology", None),
        hebbian_router=getattr(runtime, "hebbian_router", None),
        episodic_memory=getattr(runtime, "episodic_memory", None),
        decisions_paths=[Path(p) for p in cfg.decisions_paths],
        hebbian_threshold=cfg.hebbian_threshold,
    )
    runtime.edge_backfill = service  # public attribute (Wave 5 conv #1)

    if not cfg.run_on_warm_boot:
        logger.info("AD-689: EdgeBackfillService wired; warm-boot run disabled by config")
        return True

    if not cfg.force:
        try:
            existing = await knowledge_edges.find_edges(limit=1)
        except Exception:
            existing = []
            logger.debug("AD-689: find_edges probe failed; will run backfill", exc_info=True)
        if existing:
            logger.info(
                "AD-689: knowledge_edges already populated; skipping warm-boot backfill "
                "(use edge_backfill.force=true to override)"
            )
            return True

    try:
        result = await service.backfill_all()
        logger.info(
            "AD-689: backfill complete (ontology=%d hebbian=%d episodes=%d "
            "decisions=%d total=%d duration=%.0fms)",
            result.ontology, result.hebbian, result.episodes, result.decisions,
            result.total, result.duration_ms,
        )
    except Exception:
        logger.warning("AD-689: warm-boot backfill failed", exc_info=True)
    return True


async def _wire_relationship_inference(
    *, runtime: Any, config: "SystemConfig"
) -> bool:
    """AD-690: Wire SQLiteRejectionCache and attach knowledge_edges +
    rejection_cache to DreamingEngine for Step 7i relationship inference.

    Skips silently if dreaming is disabled, knowledge_edges is unavailable,
    or relationship_inference_enabled is False.
    """
    dream_cfg = getattr(config, "dreaming", None)
    if not dream_cfg or not getattr(dream_cfg, "relationship_inference_enabled", False):
        return False

    knowledge_edges = getattr(runtime, "knowledge_edges", None)
    if knowledge_edges is None:
        logger.debug(
            "AD-690: relationship inference enabled but knowledge_edges not "
            "wired; skipping (depends on AD-687)."
        )
        return False

    dreaming_engine = getattr(runtime, "dreaming_engine", None)
    if dreaming_engine is None:
        logger.debug(
            "AD-690: relationship inference enabled but dreaming_engine not "
            "wired; skipping."
        )
        return False

    from pathlib import Path

    from probos.knowledge.rejection_cache import SQLiteRejectionCache

    # AD-1025/DD-3 (BF-628 class): anchor the rejection-cache DB to the
    # absolute runtime data dir (runtime.data_dir, AD-468), not the relative
    # config.data_dir fallback, so the cache opens regardless of launch CWD.
    data_dir = runtime.data_dir
    db_path = str(Path(data_dir) / "rejection_cache.sqlite")
    cache = SQLiteRejectionCache(db_path)
    try:
        await cache.start()
    except Exception as exc:
        logger.warning(
            "AD-690: rejection cache failed to start at %s: %s; "
            "Step 7i will be skipped",
            db_path,
            exc,
        )
        return False

    runtime.rejection_cache = cache

    if hasattr(dreaming_engine, "set_knowledge_edges"):
        dreaming_engine.set_knowledge_edges(knowledge_edges)
    if hasattr(dreaming_engine, "set_rejection_cache"):
        dreaming_engine.set_rejection_cache(cache)
    return True


def _wire_causal_reasoner(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-660 v1 + AD-660b: Wire CausalReasoner template-fill service."""
    cfg = getattr(config, "causal_reasoning", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.causal_reasoning import CausalReasoner

    runtime.causal_reasoner = CausalReasoner(
        runtime,
        max_tokens=cfg.max_tokens,
        tier=cfg.tier,
        max_invocations_per_hour=cfg.max_invocations_per_hour,
    )
    logger.info(
        "AD-660b: CausalReasoner initialized "
        "(template + journal + concern hook + emergence hooks; "
        "rate=%d/hr/bucket)",
        cfg.max_invocations_per_hour,
    )
    return True


def _wire_diagnostic_context(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-661 v1: Wire DiagnosticContextService pull-based assembly service."""
    cfg = getattr(config, "diagnostic_context", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.diagnostic_context import DiagnosticContextService

    runtime.diagnostic_context_service = DiagnosticContextService(
        runtime,
        default_budget_tokens=cfg.default_budget_tokens,
        chain_trace_ratio=cfg.chain_trace_ratio,
        procedure_ratio=cfg.procedure_ratio,
        episode_ratio=cfg.episode_ratio,
        records_ratio=cfg.records_ratio,
        chars_per_token=cfg.chars_per_token,
        redistribute_remainder=cfg.redistribute_remainder,
    )
    logger.info(
        "AD-661: DiagnosticContextService v1 initialized "
        "(pull-based, keyword-only, budget=%d)",
        cfg.default_budget_tokens,
    )
    return True


def _wire_nl_graph_query(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-691 v1: Wire NLGraphQueryService LLM-driven NL→graph router."""
    cfg = getattr(config, "nl_graph_query", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.nl_graph_query import NLGraphQueryService

    runtime.nl_graph_query = NLGraphQueryService(
        runtime,
        default_max_hops=cfg.default_max_hops,
        default_limit=cfg.default_limit,
        llm_tier=cfg.llm_tier,
        extraction_max_tokens=cfg.extraction_max_tokens,
        synthesis_max_tokens=cfg.synthesis_max_tokens,
    )
    logger.info(
        "AD-691: NLGraphQueryService v1 initialized "
        "(default_max_hops=%d, default_limit=%d, llm_tier=%s)",
        cfg.default_max_hops, cfg.default_limit, cfg.llm_tier,
    )
    return True


def _wire_edge_classification(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-692 v1: Wrap ``runtime.knowledge_edges`` with the classification
    gate. Re-stitches Oracle Tier 6 so the wrapper (not the bare store) is
    consulted on graph queries.

    Resolver maps ``requester_agent_id`` -> RecallTier name via the AD-635
    helpers (``effective_recall_tier`` + ``resolve_billet_clearance`` +
    ``resolve_active_grants``).
    """
    cfg = getattr(config, "knowledge_edge_classification", None)
    if not cfg or not cfg.enabled:
        return False
    if getattr(runtime, "knowledge_edges", None) is None:
        # Underlying store disabled (knowledge_edges.enabled=False); no-op.
        return False

    from probos.knowledge.edge_classification import (
        ClassificationGatedKnowledgeEdgeStore,
        KnowledgeEdgeClassificationGate,
    )
    from probos.earned_agency import (
        effective_recall_tier,
        resolve_active_grants,
        resolve_billet_clearance,
    )

    gate = KnowledgeEdgeClassificationGate(
        default_classification=cfg.default_classification,
    )

    def _resolve_tier(agent_id: str) -> str:
        try:
            # BF-265: System services get ORACLE tier (full graph access).
            from probos.cognitive.oracle_service import ORACLE_SYSTEM_AGENT_ID
            if agent_id == ORACLE_SYSTEM_AGENT_ID:
                return "oracle"

            registry = getattr(runtime, "registry", None)
            agent = registry.get(agent_id) if registry else None
            agent_type = getattr(agent, "agent_type", agent_id) if agent else agent_id
            rank_holder = getattr(agent, "rank", None) if agent else None
            billet = resolve_billet_clearance(
                agent_type, getattr(runtime, "ontology", None),
            )
            grants = resolve_active_grants(
                agent_id, getattr(runtime, "clearance_grant_store", None),
            )
            tier = effective_recall_tier(rank_holder, billet, grants)
            return tier.value  # RecallTier is a str Enum
        except Exception:
            logger.debug(
                "AD-692: resolver failed for agent=%s; defaulting to basic",
                agent_id, exc_info=True,
            )
            return "basic"

    gate.set_clearance_resolver(_resolve_tier)
    wrapper = ClassificationGatedKnowledgeEdgeStore(runtime.knowledge_edges, gate)
    runtime.knowledge_edges = wrapper
    runtime.edge_classification_gate = gate

    # Re-stitch Oracle Tier 6 so it sees the wrapper, not the bare store.
    oracle = getattr(runtime, "_oracle_service", None)
    if oracle is not None:
        try:
            oracle.attach_knowledge_graph(wrapper)
        except Exception:
            logger.warning(
                "AD-692: failed to re-attach wrapped knowledge graph to Oracle; "
                "Tier 6 graph queries continue against the bare store",
                exc_info=True,
            )

    logger.info(
        "AD-692: KnowledgeEdgeClassificationGate v1 initialized "
        "(default_classification=%s; Oracle Tier 6 re-stitched)",
        cfg.default_classification,
    )
    return True


def _wire_clinical_telemetry(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-635 / AD-635b / AD-635c: Wire ClinicalTelemetryService +
    optional audit persistence + optional circuit-breaker history persistence."""
    cfg = getattr(config, "clinical_telemetry", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.clinical_telemetry import ClinicalTelemetryService

    audit_store = None
    if cfg.audit_persistence_enabled:
        # AD-635b: double-gated — service must be enabled AND persistence
        # opted in. Default cfg.audit_persistence_enabled=False keeps the
        # AD-635 v1 in-memory-only contract.
        from probos.cognitive.clinical_audit_store import ClinicalAuditStore
        from pathlib import Path as _Path
        _data_dir = getattr(runtime, "data_dir", None)
        _audit_db = (
            str(_Path(_data_dir) / _Path(cfg.audit_db_path).name)
            if _data_dir is not None else cfg.audit_db_path
        )
        audit_store = ClinicalAuditStore(db_path=_audit_db)
        logger.info(
            "AD-635b: ClinicalAuditStore wired (db_path=%s)",
            _audit_db,
        )

    breaker_history_store = None
    if cfg.circuit_breaker_history_persistence_enabled:
        # AD-635c: double-gated — service must be enabled AND breaker-
        # history persistence opted in. Default disabled flag keeps the
        # AD-488 / AD-506a in-memory-only contract.
        from probos.cognitive.circuit_breaker_history_store import (
            CircuitBreakerHistoryStore,
        )
        from pathlib import Path as _Path2
        _data_dir2 = getattr(runtime, "data_dir", None)
        _breaker_db = (
            str(_Path2(_data_dir2) / _Path2(cfg.circuit_breaker_history_db_path).name)
            if _data_dir2 is not None else cfg.circuit_breaker_history_db_path
        )
        breaker_history_store = CircuitBreakerHistoryStore(
            db_path=_breaker_db,
        )
        logger.info(
            "AD-635c: CircuitBreakerHistoryStore wired (db_path=%s)",
            _breaker_db,
        )

    service = ClinicalTelemetryService(
        runtime,
        audit_max_entries=cfg.audit_max_entries,
        audit_store=audit_store,
        circuit_breaker_history_store=breaker_history_store,
    )
    # AD-635c: stash the breaker store for the late-bind block at the
    # tail of finalize_startup. The proactive-loop wirer runs AFTER us;
    # the late-bind reads this attribute and calls
    # ``runtime.proactive_loop.circuit_breaker.set_history_store(...)``.
    service._pending_breaker_store = breaker_history_store
    runtime.clinical_telemetry = service
    logger.info(
        "AD-635: ClinicalTelemetryService initialized "
        "(3 domains: dream_history + chain_traces + circuit_breaker_history; "
        "clearance gate FULL+; audit_persistence=%s; breaker_history_persistence=%s)",
        bool(audit_store), bool(breaker_history_store),
    )
    return True


def _wire_knowledge_browser(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-562: Construct runtime.knowledge_browser if records_store available.

    Default-False per AD-695 transitional precedent. Pure sync wirer —
    no asyncio task creation. Returns False if records store unavailable
    (tier-2 WARNING).
    """
    cfg = getattr(config, "knowledge_browser", None)
    if cfg is None or not getattr(cfg, "enabled", False):
        return False
    store = getattr(runtime, "_records_store", None)
    if store is None:
        logger.warning("AD-562: knowledge_browser enabled but _records_store unavailable")
        return False
    from probos.knowledge.backlinks import KnowledgeBrowserService
    quality_engine = getattr(runtime, "_notebook_quality_engine", None)
    runtime.knowledge_browser = KnowledgeBrowserService(
        records_store=store,
        notebook_quality_engine=quality_engine,
        max_graph_nodes=cfg.max_graph_nodes,
        max_graph_edges=cfg.max_graph_edges,
        jaccard_threshold=cfg.jaccard_threshold,
        max_suggestions_per_entry=cfg.max_suggestions_per_entry,
        index_refresh_seconds=cfg.index_refresh_seconds,
    )
    return True


def _wire_spatial_explorer(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-520: Construct runtime.spatial_layout from YAML or default.

    Default-False per AD-695 transitional precedent. Pure sync wirer —
    no asyncio task creation, no other side-effects. The explorer is a
    read-only HXI surface backed by REST consumption of existing data.
    """
    cfg = getattr(config, "spatial_explorer", None)
    if cfg is None or not getattr(cfg, "enabled", False):
        return False
    from probos.ontology.spatial import load_spatial_layout

    path = cfg.spatial_layout_path or "config/ontology/spatial.yaml"
    layout = load_spatial_layout(path)
    runtime.spatial_layout = layout
    logger.info(
        "AD-520: spatial explorer wired with %d decks (path=%s)", len(layout.decks), path
    )
    return True


def _wire_mcp_app_host(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-597: install MCPAppRegistry, register internal games, schedule external discovery."""
    cfg = config.mcp_app_host
    if not cfg.enabled:
        return False
    from pathlib import Path
    from probos.mcp_apps.registry import MCPAppRegistry
    from probos.mcp_apps.game_app import (
        register_game_resources,
        register_game_tools,
    )
    registry = MCPAppRegistry(
        internal_default_csp=cfg.internal_default_csp,
        external_default_csp=cfg.external_default_csp,
    )
    if hasattr(runtime, "emit_event"):
        registry.set_event_callback(runtime.emit_event)
    runtime.mcp_app_registry = registry

    if cfg.serve_internal_games and getattr(runtime, "recreation_service", None):
        try:
            register_game_tools(registry, runtime.recreation_service)
        except Exception:
            logger.warning("AD-597b: register_game_tools failed", exc_info=True)
        bundles_dir = (
            Path(cfg.bundles_dir)
            if cfg.bundles_dir
            else Path(__file__).resolve().parent.parent / "mcp_apps" / "bundles"
        )
        try:
            register_game_resources(registry, bundles_dir)
        except Exception:
            logger.warning("AD-597b: register_game_resources failed", exc_info=True)

    if cfg.discover_external_apps and getattr(runtime, "mcp_bridge", None):
        from probos.mcp_apps.external_discovery import discover_external_apps

        async def _bg() -> None:
            try:
                await discover_external_apps(registry, runtime.mcp_bridge)
            except Exception:
                logger.warning("AD-597f: external discovery failed", exc_info=True)

        task = asyncio.create_task(_bg(), name="mcp-app-external-discovery")
        runtime._mcp_app_external_discovery_task = task
    return True


def _wire_native_swe_harness(
    *,
    runtime: Any,
    config: "SystemConfig",
    tool_executor: Any,
) -> bool:
    """AD-543/544/548/549: Register native SWE tools, attach blocked-paths hook,
    construct ``NativeBuilderHarness``, expose on runtime.

    Tool registration is unconditional (cheap, observable). Harness construction
    happens regardless; route selection in ``SoftwareEngineerAgent.perceive()``
    gates by ``config.native_swe_harness.enabled``.
    """
    try:
        from probos.cognitive.swe_harness.tools import register_native_swe_tools
        from probos.cognitive.swe_harness.policies import make_blocked_paths_hook
        from probos.cognitive.swe_harness.native_builder import NativeBuilderHarness
        from probos.cognitive.swe_harness.session_compactor import SessionCompactor
        from probos.cognitive.swe_harness.agentic_loop import (
            resolve_event_correlation_settings,
            resolve_parallel_tool_settings,
            resolve_tool_result_bounds,
        )

        registry = getattr(runtime, "tool_registry", None)
        if registry is None or tool_executor is None:
            logger.info(
                "AD-549: tool_registry / tool_executor missing on runtime; "
                "skipping native SWE harness wire-up"
            )
            return False

        cfg = getattr(config, "native_swe_harness", None)
        if cfg is None:
            return False

        # AD-1328 S2b (#1530): the approval route for an escalated command; None unless the
        # policy has rules and the approval and request stores run. Exposed for the
        # capability-request router, which records the Captain's decision through it.
        from probos.execution.command_escalation import build_command_escalations

        command_escalations = build_command_escalations(
            gate=getattr(runtime, "command_policy_gate", None),
            approvals=getattr(runtime, "command_approval_store", None),
            requests=getattr(runtime, "capability_request_store", None),
            work_items=getattr(runtime, "work_item_store", None),
            inbox=getattr(config, "approval_inbox", None),
        )
        runtime.command_escalations = command_escalations
        count = register_native_swe_tools(
            registry, runtime,
            command_env_passthrough=tuple(config.execution.command_env_passthrough),
            # AD-1328 S2a (#1530): the runtime's one command policy (ProbOSRuntime.__init__).
            command_policy_gate=getattr(runtime, "command_policy_gate", None),
            command_escalations=command_escalations,
        )
        if cfg.blocked_paths:
            tool_executor.add_pre_hook(make_blocked_paths_hook(cfg.blocked_paths))

        llm_client = getattr(runtime, "llm_client", None)
        if llm_client is None:
            logger.info(
                "AD-549: llm_client missing; skipping NativeBuilderHarness construction"
            )
            return False

        harness = NativeBuilderHarness(
            runtime=runtime,
            llm_client=llm_client,
            tool_executor=tool_executor,
            tool_registry=registry,
            max_iterations=cfg.max_iterations,
            max_fix_iterations=cfg.max_fix_iterations,
            token_budget=cfg.token_budget,
            compactor=SessionCompactor(),
            compaction_threshold=int(cfg.compaction_threshold_pct * 100_000),
            # AD-1146: shared AgenticLoop wire-protocol flag (default-OFF).
            structured_tool_messages=bool(
                getattr(
                    getattr(config, "agentic_loop", None),
                    "structured_tool_messages",
                    False,
                )
            ),
            # AD-1148: shared per-tool-result bound (0 = unbounded, default-OFF).
            **resolve_tool_result_bounds(getattr(config, "agentic_loop", None)),
            # AD-1147: shared parallel-tool settings (default-OFF).
            **resolve_parallel_tool_settings(getattr(config, "agentic_loop", None)),
            **resolve_event_correlation_settings(getattr(config, "agentic_loop", None)),
        )
        runtime.native_builder_harness = harness
        logger.info(
            "AD-549: Native SWE harness wired (tools=%d, enabled=%s, blocked_paths=%d)",
            count,
            cfg.enabled,
            len(cfg.blocked_paths),
        )
        return True
    except Exception:
        logger.warning(
            "AD-549: Native SWE harness wire-up failed; route selection will degrade to visiting/legacy",
            exc_info=True,
        )
        return False


def _wire_process_chain_registry(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-647b v1: Initialize ProcessChainRegistry and register built-in chains.

    Currently registered:
      - SCOUT_REPORT_CHAIN (chain_id="scout_report")
    """
    cfg = getattr(config, "process_chain_registry", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.process_chains import ProcessChainRegistry
    from probos.cognitive.scout import SCOUT_REPORT_CHAIN

    registry = ProcessChainRegistry()
    registry.register_chain(SCOUT_REPORT_CHAIN)
    runtime.process_chain_registry = registry
    logger.info(
        "AD-647b: ProcessChainRegistry initialized (chains=%s)",
        registry.list_chains(),
    )
    return True


def _wire_consultation_workspaces(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-594a v1: Wire WorkspaceRegistry session-scoped consultation workspaces.

    Registry is purely on-demand: nothing is materialized until an agent calls
    ``runtime.consultation_workspaces.create(...)``. Requires ``runtime.records_store``
    (AD-434) to be adopted; if missing, no-op.
    """
    cfg = getattr(config, "consultation_workspaces", None)
    if not cfg or not cfg.enabled:
        return False
    records_store = getattr(runtime, "records_store", None)
    if records_store is None:
        logger.info(
            "AD-594a: records_store unavailable; consultation_workspaces skipped"
        )
        return False

    from probos.consultation import WorkspaceRegistry, build_input_processor

    runtime.consultation_workspaces = WorkspaceRegistry(
        records_store,
        root_path=cfg.root_path,
        input_processor=build_input_processor(cfg.input_processor),
    )
    logger.info(
        "AD-594a: WorkspaceRegistry v1 initialized "
        "(root=%s, input_processor=%s)",
        cfg.root_path, cfg.input_processor,
    )
    return True


def _wire_consultation_delivery(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-594d v1: Wire DeliveryPipeline + built-in adapters.

    Requires ``runtime.consultation_workspaces`` (the registry from AD-594a).
    Tier-2 log-and-degrade: missing registry -> no-op + INFO log. Adapter
    construction failures (e.g. LocalFileAdapter with bogus allowed_roots)
    are caught per-adapter so a single bad adapter does not disable the
    pipeline.
    """
    cfg = getattr(config, "consultation_delivery", None)
    if not cfg or not cfg.enabled:
        return False
    registry = getattr(runtime, "consultation_workspaces", None)
    if registry is None:
        logger.info(
            "AD-594d: consultation_workspaces unavailable; consultation_delivery skipped"
        )
        return False

    from pathlib import Path
    from probos.consultation.delivery import (
        DeliveryPipeline, GitHubAdapter, LocalFileAdapter,
    )

    pipeline = DeliveryPipeline(registry)

    if cfg.local_file_enabled:
        try:
            roots = [Path(r).expanduser().resolve() for r in cfg.local_file_allowed_roots]
            pipeline.register_adapter(LocalFileAdapter(allowed_roots=roots))
        except Exception:
            logger.warning(
                "AD-594d: LocalFileAdapter ctor failed; adapter not registered",
                exc_info=True,
            )
    if cfg.github_enabled:
        try:
            pipeline.register_adapter(GitHubAdapter(token_env=cfg.github_token_env))
        except Exception:
            logger.warning(
                "AD-594d: GitHubAdapter ctor failed; adapter not registered",
                exc_info=True,
            )

    runtime.consultation_delivery = pipeline  # public attribute (Wave 5 conv #1)
    logger.info(
        "AD-594d: DeliveryPipeline v1 initialized (adapters=%s, default_requires_approval=%s)",
        pipeline.list_adapters(), cfg.default_requires_approval,
    )
    return True


def _wire_consultation_dispatch(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-594c v1: Wire ParallelDispatcher.

    Requires ``runtime.consultation_workspaces`` (AD-594a),
    ``runtime.work_item_store`` (AD-496), AND ``runtime.records_store`` (for
    plan-file reads). Tier-2 log-and-degrade: missing any dependency -> no-op
    + INFO log.
    """
    cfg = getattr(config, "consultation_dispatch", None)
    if not cfg or not cfg.enabled:
        return False
    registry = getattr(runtime, "consultation_workspaces", None)
    if registry is None:
        logger.info(
            "AD-594c: consultation_workspaces unavailable; consultation_dispatch skipped"
        )
        return False
    work_item_store = getattr(runtime, "work_item_store", None)
    if work_item_store is None:
        logger.info(
            "AD-594c: work_item_store unavailable; consultation_dispatch skipped"
        )
        return False
    records_store = getattr(runtime, "records_store", None)
    if records_store is None:
        logger.info(
            "AD-594c: records_store unavailable; consultation_dispatch skipped"
        )
        return False

    from probos.consultation.dispatch import ParallelDispatcher

    emit_fn = getattr(runtime, "emit_event", None)
    runtime.consultation_dispatcher = ParallelDispatcher(  # public attr (Wave 5 conv #1)
        workspace_registry=registry,
        work_item_store=work_item_store,
        records_store=records_store,
        config=cfg,
        emit_event=emit_fn,
    )
    logger.info(
        "AD-594c: ParallelDispatcher v1 initialized (default_work_type=%s, blocker_threshold=%.1fs)",
        cfg.default_work_type, cfg.blocker_threshold_seconds,
    )
    return True


def _wire_crew_session_service(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1124: attach the durable session contract service behind the crew gate."""
    cfg = getattr(config, "agentic_dispatch", None)
    if not cfg or not getattr(cfg, "orchestrator_enabled", False):
        return False

    work_item_store = getattr(runtime, "work_item_store", None)
    chat_thread_store = getattr(runtime, "chat_thread_store", None)
    registry = getattr(runtime, "registry", None)
    ontology = getattr(runtime, "ontology", None)
    trust_network = getattr(runtime, "trust_network", None)
    llm_client = getattr(runtime, "llm_client", None)
    missing = [
        name
        for name, dependency in (
            ("work_item_store", work_item_store),
            ("chat_thread_store", chat_thread_store),
            ("registry", registry),
            ("ontology", ontology),
            ("trust_network", trust_network),
            ("llm_client", llm_client),
        )
        if dependency is None
    ]
    if missing:
        logger.error(
            "AD-1127: enabled CrewSessionService startup is missing mandatory "
            "dependency=%s; startup will fail before recovery admission opens",
            missing[0],
        )
        raise RuntimeError(
            f"crew_session_service_dependency_missing:{missing[0]}"
        )

    from probos.cognitive.crew_session import CrewSessionService
    from probos.consultation.llm_decomposer import LLMPlanDecomposer
    from probos.knowledge.embeddings import compute_similarity

    existing = getattr(runtime, "crew_session_service", None)
    if isinstance(existing, CrewSessionService):
        return True
    admission_port = work_item_store.claim_crew_session_admission_port()
    runtime.crew_session_service = CrewSessionService(
        work_item_store=work_item_store,
        chat_thread_store=chat_thread_store,
        registry=registry,
        ontology=ontology,
        trust_network=trust_network,
        config=cfg,
        compute_similarity=compute_similarity,
        decomposer=LLMPlanDecomposer(llm_client),
        admission_port=admission_port,
        require_worker_eligibility=True,
    )
    logger.info(
        "AD-1124: CrewSessionService initialized; durable sessions remain inert until explicitly bound"
    )
    return True


async def _wire_elastic_team_store(*, runtime: Any) -> bool:
    """AD-1286: open the elastic team store and bind it as the session's team-spec lookup.

    Called only after ``_wire_crew_session_service`` returned True, so a runtime
    with crew sessions disabled (the default) never imports, opens or logs this.
    Ordinary unavailability degrades with a WARNING (binding stays unavailable and
    crew sessions run unchanged). A corrupt database file -- a ``sqlite3.DatabaseError``
    that is not an ``OperationalError`` -- is data integrity: it logs an ERROR and
    fails startup. The store is published on the runtime only after the service has
    accepted it as its lookup.
    """
    service = getattr(runtime, "crew_session_service", None)
    data_dir = getattr(runtime, "data_dir", None)
    if service is None or data_dir is None:
        logger.warning(
            "AD-1286: crew sessions are wired but the runtime has no %s; the elastic team store "
            "is not opened and team-spec binding stays unavailable",
            "crew session service" if service is None else "data directory",
        )
        return False
    if getattr(runtime, "elastic_team_store", None) is not None:
        return True
    import sqlite3
    from pathlib import Path

    from probos.cognitive.elastic_team_store import ElasticTeamStore

    db_path = Path(data_dir) / "elastic_teams.db"
    store = ElasticTeamStore(db_path=str(db_path))
    try:
        await store.start()
    except Exception as exc:
        if isinstance(exc, sqlite3.DatabaseError) and not isinstance(exc, sqlite3.OperationalError):
            logger.error(
                "AD-1286: %s is not a usable SQLite database (%s); refusing to start with a corrupt "
                "elastic team store -- move the file aside to recover",
                db_path,
                exc,
                exc_info=True,
            )
            raise
        logger.warning(
            "AD-1286: ElasticTeamStore failed to start at %s; team-spec binding stays "
            "unavailable and crew sessions run unchanged",
            db_path,
            exc_info=True,
        )
        return False
    try:
        service.bind_team_spec_lookup(store)
    except ValueError:
        logger.warning(
            "AD-1286: the crew session service already has a team-spec lookup bound; closing the newly "
            "opened store so no second store is published",
            exc_info=True,
        )
        await store.stop()
        return False
    runtime.elastic_team_store = store
    return True


def _wire_crew_orchestrator(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-867: wire :class:`CrewOrchestrator` behind ``runtime.crew_orchestrator``.

    Threads the dormant crew collaborators (AD-859 executor, AD-860 verifier,
    AD-861 synthesizer, AD-864 assignment resolver, AD-865 delegator) into one
    end-to-end pipeline. Gated on ``config.agentic_dispatch.orchestrator_enabled``
    (default OFF). An enabled runtime requires the complete recovery dependency
    set before any executor, finalizer, or owner is constructed.
    """
    cfg = getattr(config, "agentic_dispatch", None)
    if not cfg or not getattr(cfg, "orchestrator_enabled", False):
        return False

    work_item_store = getattr(runtime, "work_item_store", None)
    registry = getattr(runtime, "registry", None)
    capability_registry = getattr(runtime, "capability_registry", None)
    ontology = getattr(runtime, "ontology", None)
    trust_network = getattr(runtime, "trust_network", None)
    llm_client = getattr(runtime, "llm_client", None)
    crew_session_service = getattr(runtime, "crew_session_service", None)
    chat_thread_store = getattr(runtime, "chat_thread_store", None)
    artifact_store = getattr(runtime, "artifact_store", None)
    try:
        from probos.routers.chat import _get_attachment_store

        attachment_store = _get_attachment_store(runtime)
    except Exception:
        attachment_store = None
    missing = [
        name
        for name, dep in (
            ("work_item_store", work_item_store),
            ("registry", registry),
            ("capability_registry", capability_registry),
            ("ontology", ontology),
            ("trust_network", trust_network),
            ("llm_client", llm_client),
            ("crew_session_service", crew_session_service),
            ("chat_thread_store", chat_thread_store),
            ("artifact_store", artifact_store),
            ("attachment_store", attachment_store),
        )
        if dep is None
    ]
    if missing:
        logger.error(
            "AD-1127: enabled CrewOrchestrator startup is missing mandatory "
            "dependency=%s; startup will fail before recovery admission opens",
            missing[0],
        )
        raise RuntimeError(
            f"crew_orchestrator_dependency_missing:{missing[0]}"
        )

    from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
    from probos.cognitive.crew_assignment import CrewAssignmentResolver
    from probos.cognitive.crew_delegation import CrewDelegator
    from probos.cognitive.crew_executor import CrewTaskExecutor
    from probos.cognitive.crew_finalizer import CrewSessionFinalizer
    from probos.cognitive.crew_orchestrator import CrewOrchestrator
    from probos.cognitive.crew_synth import CrewSynthesizer
    from probos.cognitive.crew_trust import CrewSessionTrustRecorder
    from probos.cognitive.crew_verifier import SubtaskVerifier
    from probos.cognitive.swe_harness.agentic_loop import resolve_event_correlation_settings
    from probos.cognitive.verifier_independence import (
        VERIFIER_REMEDIATION,
        VerifierJudgePolicy,
        verifier_independence_report,
    )

    emit_fn = getattr(runtime, "emit_event", None)
    order_manager = getattr(runtime, "order_manager", None)
    episodic_memory = getattr(runtime, "episodic_memory", None)

    agentic_executor = WorkItemAgenticExecutor(llm_client=llm_client)
    max_parallel = getattr(cfg, "max_parallel_subtasks", 3)
    max_rounds = getattr(cfg, "max_convergence_rounds", 2)

    assignment_resolver = CrewAssignmentResolver(
        capability_registry=capability_registry,
        ontology=ontology,
        trust_network=trust_network,
        agent_registry=registry,
        agent_stops=getattr(runtime, "agent_stops", None),  # AD-1343: a stopped agent is not eligible for crew work
    )
    crew_session_service.bind_worker_resolver(assignment_resolver)
    delegator = CrewDelegator(
        ontology=ontology,
        order_manager=order_manager,
        agent_registry=registry,
    )
    # AD-1141: constructor-inject the Oracle and the Σ bounds (DIP) rather than
    # reaching through ``runtime`` in the executor's hot path. ``runtime.oracle``
    # is assigned in ``ProbOSRuntime.start`` before ``finalize_startup`` is
    # called, so the instance exists here; Tier 5/6/7 are attached to that same
    # instance later in finalize, which is why the object reference (rather than
    # a provider callable) is correct.
    agentic_tools_cfg = config.agentic_tools
    crew_executor = CrewTaskExecutor(
        work_item_store=work_item_store,
        agent_registry=registry,
        agentic_executor=agentic_executor,
        runtime=runtime,
        max_parallel_subtasks=max_parallel,
        emit_fn=emit_fn,
        crew_session_service=crew_session_service,
        eligibility_resolver=assignment_resolver,
        attachment_store=attachment_store,
        oracle=getattr(runtime, "oracle", None),
        crew_sigma_context_enabled=agentic_tools_cfg.crew_sigma_context_enabled,
        crew_sigma_max_chars=agentic_tools_cfg.crew_sigma_max_chars,
        crew_sigma_max_entries=agentic_tools_cfg.crew_sigma_max_entries,
        crew_sigma_min_score=agentic_tools_cfg.crew_sigma_min_score,
        # AD-1142: the crew child's working-context ceiling and spend ceiling.
        # Both default-OFF/None, so an unconfigured runtime threads nothing to
        # the loop and the child runs exactly as it did before AD-1142.
        crew_compaction_enabled=getattr(cfg, "crew_compaction_enabled", False),
        crew_compaction_threshold_tokens=getattr(
            cfg, "crew_compaction_threshold_tokens", 60_000
        ),
        crew_token_budget=getattr(cfg, "crew_token_budget", None),
        # AD-1155: re-invoke a child that stopped without finishing. Default-OFF,
        # so an unconfigured runtime runs each child exactly once and the call is
        # byte-identical to pre-AD-1155.
        crew_loop_until_done_enabled=getattr(
            cfg, "crew_loop_until_done_enabled", False
        ),
        crew_loop_until_done_max_iterations=getattr(
            cfg, "crew_loop_until_done_max_iterations", 2
        ),
        crew_loop_until_done_predicate=getattr(
            cfg, "crew_loop_until_done_predicate", "stopped_reason"
        ),
        crew_loop_until_done_completion_marker=getattr(
            cfg, "crew_loop_until_done_completion_marker", "TASK COMPLETE"
        ),
        **resolve_event_correlation_settings(getattr(config, "agentic_loop", None)),
    )
    # AD-1327: the judge tier and model, decided once from the config. The log line is
    # the runtime's record of whether the verifier shares a crew tier's model.
    judge_policy = VerifierJudgePolicy.from_config(config)
    independence, judge_report = verifier_independence_report(judge_policy)
    if independence == "independent":
        logger.info("AD-1327: crew verifier: %s", judge_report)
    else:
        logger.warning(
            "AD-1327: crew verifier: %s; each verdict records its judge model and this "
            "independence. %s",
            judge_report, VERIFIER_REMEDIATION,
        )
    verifier = SubtaskVerifier(
        llm_client=llm_client,
        work_item_store=work_item_store,
        agent_registry=registry,
        trust_network=trust_network,
        agentic_executor=agentic_executor,
        runtime=runtime,
        max_convergence_rounds=max_rounds,
        ontology=ontology,
        judge_policy=judge_policy,
    )
    synthesizer = CrewSynthesizer(
        llm_client=llm_client,
        work_item_store=work_item_store,
        trust_network=trust_network,
        episodic_memory=episodic_memory,
        attachment_store=attachment_store,
        runtime=runtime,
        emit_fn=emit_fn,
    )
    trust_recorder = CrewSessionTrustRecorder(
        outbox=work_item_store,
        trust_network=trust_network,
    )
    runtime.crew_session_trust_recorder = trust_recorder
    consensus_config = getattr(config, "consensus", None)
    finalizer = CrewSessionFinalizer(
        work_item_store=work_item_store,
        crew_session_service=crew_session_service,
        chat_thread_store=chat_thread_store,
        artifact_store=artifact_store,
        attachment_store=attachment_store,
        agent_registry=registry,
        verifier=verifier,
        synthesizer=synthesizer,
        trust_recorder=trust_recorder,
        approval_threshold=getattr(
            consensus_config,
            "approval_threshold",
            0.6,
        ),
        use_confidence_weights=getattr(
            consensus_config,
            "use_confidence_weights",
            True,
        ),
        agent_stops=getattr(runtime, "agent_stops", None),  # AD-1343 A3: a stopped facilitator's synthesis is not claimed
        admission_service=getattr(runtime, "admission_service", None),  # AD-1346 M3c: the resume's shadow statement; None shadows nothing
    )
    runtime.crew_orchestrator = CrewOrchestrator(  # public attr (Wave 5 conv #1)
        assignment_resolver=assignment_resolver,
        eligibility_resolver=assignment_resolver,
        delegator=delegator,
        crew_executor=crew_executor,
        verifier=verifier,
        synthesizer=synthesizer,
        work_item_store=work_item_store,
        runtime=runtime,
        emit_fn=emit_fn,
        config=config,
        crew_session_finalizer=finalizer,
        crew_session_service=crew_session_service,
    )
    crew_session_service.bind_scheduler(runtime.crew_orchestrator.schedule)
    tool_registry = getattr(runtime, "tool_registry", None)
    if tool_registry is not None:
        from probos.tools.work_item_steps_tool import ReadOwnedStepsTool

        tool_registry.register(
            ReadOwnedStepsTool(runtime=runtime),
            domain="*",
            tags=["owned_steps", "read_only"],
            provider="ship_computer",
            enabled=True,
            default_permissions={
                "ensign": "read",
                "lieutenant": "read",
                "commander": "read",
                "senior_officer": "read",
            },
            concurrency="concurrent",
        )
    logger.info(
        "AD-867: CrewOrchestrator initialized (max_parallel=%d, max_rounds=%d)",
        max_parallel, max_rounds,
    )
    return True


def _wire_crew_session_delivery(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1131: wire one durable CrewSession outcome delivery listener."""
    cfg = getattr(config, "agentic_dispatch", None)
    if not cfg or not getattr(cfg, "orchestrator_enabled", False):
        return False

    work_item_store = getattr(runtime, "work_item_store", None)
    chat_thread_store = getattr(runtime, "chat_thread_store", None)
    notification_queue = getattr(runtime, "notification_queue", None)
    add_listener = getattr(runtime, "add_event_listener", None)
    missing = [
        name
        for name, dependency in (
            ("work_item_store", work_item_store),
            ("chat_thread_store", chat_thread_store),
            ("notification_queue", notification_queue),
            ("add_event_listener", add_listener),
        )
        if dependency is None
    ]
    if missing:
        logger.error(
            "AD-1131: enabled CrewSession delivery startup is missing mandatory "
            "dependency=%s; startup will fail before recovery admission opens",
            missing[0],
        )
        raise RuntimeError(
            f"crew_session_delivery_dependency_missing:{missing[0]}"
        )

    from probos.crew_session_delivery import CrewSessionDeliveryService

    existing_service = getattr(runtime, "crew_session_delivery_service", None)
    existing_listener = getattr(runtime, "crew_session_delivery_listener", None)
    if (
        isinstance(existing_service, CrewSessionDeliveryService)
        and callable(existing_listener)
    ):
        return True
    if callable(existing_listener):
        remove_listener = getattr(runtime, "remove_event_listener", None)
        if not callable(remove_listener):
            logger.warning(
                "AD-1131: prior CrewSession delivery listener cannot be removed; "
                "the existing listener remains authoritative and duplicate wiring "
                "is skipped"
            )
            return False
        remove_listener(existing_listener)

    service = CrewSessionDeliveryService(
        outbox=work_item_store,
        thread_store=chat_thread_store,
        notification_queue=notification_queue,
    )

    def _on_status_changed(event: Any) -> None:
        service.admit_status_changed(event)

    try:
        add_listener(
            _on_status_changed,
            event_types=["work_item_status_changed"],
        )
    except Exception:
        logger.warning(
            "AD-1131: CrewSession delivery listener registration failed; "
            "durable rows remain pending for the next bounded startup drain",
            exc_info=True,
        )
        return False
    runtime.crew_session_delivery_service = service
    runtime.crew_session_delivery_listener = _on_status_changed
    logger.info(
        "AD-1131: CrewSession delivery listener wired with bounded startup replay"
    )
    return True


async def _drain_crew_session_outboxes(runtime: Any) -> None:
    """Await the trust and notification outboxes independently before recovery."""
    trust_recorder = getattr(runtime, "crew_session_trust_recorder", None)
    trust_drain = getattr(trust_recorder, "drain_pending", None)
    trust_error: BaseException | None = None
    if callable(trust_drain):
        try:
            await trust_drain()
        except asyncio.CancelledError as exc:
            trust_error = exc
        except Exception as exc:
            trust_error = exc
    delivery_service = getattr(runtime, "crew_session_delivery_service", None)
    delivery_drain = getattr(delivery_service, "drain_pending", None)
    delivery_error: BaseException | None = None
    if callable(delivery_drain):
        try:
            await delivery_drain()
        except asyncio.CancelledError as exc:
            delivery_error = exc
        except Exception as exc:
            delivery_error = exc
    errors = tuple(
        error
        for error in (trust_error, delivery_error)
        if error is not None
    )
    for error in errors:
        if isinstance(error, asyncio.CancelledError):
            raise error
    if errors:
        raise errors[0]


async def _wire_promoted_report_delivery(runtime: Any) -> None:
    """AD-1274: attach the promoted-report drainer and drain what is pending.

    ``turn_promotion._post_report`` writes a report it could not post into
    ``promoted_report_outbox`` in ``workforce.db`` -- a different file behind a
    different lock from the ``chat_threads.db`` that refused it. Without this
    wiring that row is a durable grave: preserved, never retried.

    Never raises. A vessel must boot even if no report can be redelivered.
    """
    from probos.cognitive.promoted_report_delivery import (
        PromotedReportDeliveryService,
    )

    work_items = getattr(runtime, "work_item_store", None)
    threads = getattr(runtime, "chat_thread_store", None)
    if work_items is None or threads is None:
        return
    if not callable(getattr(work_items, "list_pending_promoted_reports", None)):
        return
    service = PromotedReportDeliveryService(outbox=work_items, threads=threads)
    runtime.promoted_report_delivery_service = service
    try:
        delivered = await service.drain_pending()
    except asyncio.CancelledError:
        raise
    except Exception:
        logger.warning(
            "AD-1274: the startup drain of pending promoted reports failed; "
            "the rows stay pending and a later successful post will retry them",
            exc_info=True,
        )
        return
    if delivered:
        logger.info(
            "AD-1274: redelivered %d promoted report(s) that had been left "
            "durably pending",
            delivered,
        )


async def _wire_self_improvement(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-482 v1: wire the self-improvement pipeline.

    Constructs and attaches:
    * ``runtime.proposal_store`` -- ProposalStore with evolution-store callback.
    * ``runtime.approval_gate`` -- ApprovalGate over ProposalStore.
    * ``runtime.evolution_store`` -- EvolutionStore (chroma if available).
    * ``runtime.qa_agent_pool`` -- QAAgentPool over up to N SystemQAAgent
      instances pulled from the spawner.
    * ``runtime.agent_version_store`` -- AgentVersionStore.
    * ``runtime.agent_persistence`` -- LocalDiskPersistence default impl.
    * ``runtime.shadow_deployment_policy`` -- NoOpShadowDeploymentPolicy default.

    Tier-2 log-and-degrade: a persistent Chroma open failure downgrades
    EvolutionStore to in-memory fallback; missing spawner downgrades QAAgentPool
    to a single in-process SystemQAAgent (Shapley still produces equal
    contributions).
    """
    cfg = config.self_improvement
    if not cfg.enabled:
        logger.info("AD-482: self_improvement disabled -- skipping wiring")
        return False

    try:
        from probos.cognitive.self_improvement import (
            ApprovalGate,
            EvolutionStore,
            LocalDiskPersistence,
            NoOpShadowDeploymentPolicy,
            ProposalStore,
            QAAgentPool,
            AgentVersionStore,
        )
        from probos.cognitive.self_improvement.grounding import (
            ProposalGroundingVerifier,
            SymbolExistenceProvider,
        )
        from probos.cognitive.self_improvement.versioning import resolve_promoted_agents_dir
    except Exception:
        logger.warning(
            "AD-482: self_improvement package import failed -- skipping wiring",
            exc_info=True,
        )
        return False

    # BF-937 (#1678): the persistence is built before any store opens, so a root inside the source checkout stops the
    # wiring here, whole: nothing is opened, attached or half-wired, and the vessel boots without the pipeline.
    try:
        agent_persistence = LocalDiskPersistence(
            root_dir=str(resolve_promoted_agents_dir(cfg.persistence_root_dir, runtime.data_dir)),
        )
    except ValueError as exc:
        logger.error("BF-937: self_improvement is not wired: %s", exc)
        return False

    emit = getattr(runtime, "emit_event", None)

    evolution_store = EvolutionStore(
        chroma_path=runtime.data_dir,
        collection_name=cfg.evolution_collection_name,
        half_life_seconds=cfg.evolution_half_life_seconds,
        event_emit_fn=emit,
    )
    try:
        evolution_store.start()
    except Exception:
        logger.warning(
            "AD-482d: EvolutionStore.start raised; continuing in fallback mode",
            exc_info=True,
        )

    proposal_store = ProposalStore(
        evolution_store_callback=evolution_store.record_lesson,
        event_emit_fn=emit,
        iteration_cap=cfg.iteration_cap,
    )

    # AD-833: build the advisory grounding verifier over the codebase index.
    # If the index is absent (config-disabled / degraded boot), use an empty
    # provider list and log-and-degrade -- never crash finalize.
    codebase_index = getattr(runtime, "codebase_index", None)
    if codebase_index is not None:
        proposal_grounding_verifier = ProposalGroundingVerifier(
            providers=[SymbolExistenceProvider(codebase_index)]
        )
    else:
        logger.warning(
            "AD-833: codebase_index absent at finalize; grounding verifier has no providers"
        )
        proposal_grounding_verifier = ProposalGroundingVerifier(providers=[])

    approval_gate = ApprovalGate(
        proposal_store=proposal_store,
        event_emit_fn=emit,
        grounding_verifier=proposal_grounding_verifier,
    )

    # Pull QA agents from the spawner. Degrade to single in-process agent on absence.
    qa_agents: list[Any] = []
    spawner = getattr(runtime, "spawner", None)
    if spawner is not None:
        for _ in range(cfg.qa_pool_size):
            try:
                # BF-859 (#1329): `AgentSpawner.spawn` is a coroutine function.
                # Unawaited it returned a coroutine that was appended verbatim,
                # so the spawner body never ran, the QA pool held coroutines
                # instead of agents, and -- because a list of coroutines is
                # truthy -- the `if not qa_agents` fallback below was skipped
                # too. Measured: spawn invocations 0, every pool entry a
                # coroutine. This function is async solely so this can be
                # awaited; `finalize_startup` was already async.
                agent = await spawner.spawn("system_qa")
                qa_agents.append(agent)
            except Exception:
                logger.warning(
                    "AD-482f: spawner.spawn('system_qa') failed; pool size %d short",
                    cfg.qa_pool_size,
                    exc_info=True,
                )
                break
    if not qa_agents:
        try:
            from probos.agents.system_qa import SystemQAAgent

            qa_agents = [SystemQAAgent(agent_id="qa_default_0")]
        except Exception:
            logger.warning(
                "AD-482f: fallback SystemQAAgent construction failed; QAAgentPool disabled",
                exc_info=True,
            )
            qa_agents = []

    qa_agent_pool: Any = None
    if qa_agents:
        try:
            qa_agent_pool = QAAgentPool(qa_agents=qa_agents)
        except Exception:
            logger.warning(
                "AD-482f: QAAgentPool construction failed",
                exc_info=True,
            )
            qa_agent_pool = None

    agent_version_store = AgentVersionStore(event_emit_fn=emit)
    shadow_deployment_policy = NoOpShadowDeploymentPolicy()

    runtime.proposal_store = proposal_store
    runtime.approval_gate = approval_gate
    runtime.proposal_grounding_verifier = proposal_grounding_verifier
    runtime.evolution_store = evolution_store
    runtime.qa_agent_pool = qa_agent_pool
    runtime.agent_version_store = agent_version_store
    runtime.agent_persistence = agent_persistence
    runtime.shadow_deployment_policy = shadow_deployment_policy

    logger.info(
        "AD-482: self_improvement wired -- qa_pool_size=%d, iteration_cap=%d, "
        "evolution_collection=%r",
        len(qa_agents) if qa_agents else 0,
        cfg.iteration_cap,
        cfg.evolution_collection_name,
    )
    return True


def _wire_predictive_branching(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-633 v1: Wire PredictionEngine + SpeculationCache + SpeculationExecutor
    + SpeculationBudget + AccuracyTracker.

    Requires ``runtime.hebbian_router`` AND ``runtime.ontology``. Optional:
    ``runtime._sub_task_executor`` (AD-632) — speculation cannot dispatch
    chains without it but the engine + cache still operate. Tier-2
    log-and-degrade: missing required deps -> no-op + INFO log.
    """
    cfg = getattr(config, "predictive_branching", None)
    if not cfg or not cfg.enabled:
        return False
    hebbian = getattr(runtime, "hebbian_router", None)
    if hebbian is None:
        logger.info("AD-633: hebbian_router unavailable; predictive_branching skipped")
        return False
    ontology = getattr(runtime, "ontology", None)
    if ontology is None:
        logger.info("AD-633: ontology unavailable; predictive_branching skipped")
        return False

    from probos.cognitive.predictive_branching import (
        AccuracyTracker,
        PredictionEngine,
        SpeculationBudget,
        SpeculationCache,
        SpeculationExecutor,
    )

    emit_fn = getattr(runtime, "emit_event", None)
    # AD-633a v1 deliberately does NOT integrate the AD-488 circuit breaker.
    # ProactiveCognitiveLoop's `_circuit_breaker` is a private attribute;
    # accessing it from this wirer would be a cross-module Demeter violation
    # per `.github/copilot-instructions.md`. Forcing function: AD-633a-1 ships
    # a public `ProactiveCognitiveLoop.circuit_breaker` property and re-wires
    # circuit-breaker gating into PredictionEngine.

    runtime.prediction_engine = PredictionEngine(
        hebbian_router=hebbian,
        ontology=ontology,
        config=cfg,
        circuit_breaker=None,
    )
    runtime.speculation_cache = SpeculationCache(
        max_entries=cfg.cache_max_entries,
        ttl_seconds=cfg.cache_ttl_seconds,
        emit_event=emit_fn,
    )
    runtime.speculation_budget = SpeculationBudget(
        tokens_per_window=cfg.speculation_tokens_per_window,
        window_seconds=cfg.speculation_window_seconds,
        flush_rate_threshold=cfg.flush_rate_feedback_threshold,
        flush_rate_window_seconds=cfg.flush_rate_window_seconds,
    )
    runtime.accuracy_tracker = AccuracyTracker(ring_size=cfg.accuracy_ring_size)
    runtime.speculation_executor = SpeculationExecutor(
        sub_task_executor=getattr(runtime, "_sub_task_executor", None),
        cache=runtime.speculation_cache,
        budget=runtime.speculation_budget,
        accuracy_tracker=runtime.accuracy_tracker,
        emit_event=emit_fn,
    )
    logger.info(
        "AD-633: PredictiveBranching v1 initialized "
        "(cache_max=%d, ttl=%.0fs, tokens_per_window=%d, ring=%d)",
        cfg.cache_max_entries,
        cfg.cache_ttl_seconds,
        cfg.speculation_tokens_per_window,
        cfg.accuracy_ring_size,
    )
    return True


def _wire_hybrid_dispatch(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-581 v1: Wire DepartmentDispatcher + WorkItemRouter.

    Requires ``runtime.hebbian_router``, ``runtime.ontology``,
    ``runtime.work_item_store``, AND ``runtime.dispatcher`` (AD-654c).
    Tier-2 log-and-degrade: missing any dependency -> no-op + INFO log.
    """
    cfg = getattr(config, "hybrid_dispatch", None)
    if not cfg or not cfg.enabled:
        return False
    hebbian = getattr(runtime, "hebbian_router", None)
    if hebbian is None:
        logger.info(
            "AD-581: hebbian_router unavailable; hybrid_dispatch skipped"
        )
        return False
    ontology = getattr(runtime, "ontology", None)
    if ontology is None:
        logger.info(
            "AD-581: ontology unavailable; hybrid_dispatch skipped"
        )
        return False
    dispatcher = getattr(runtime, "dispatcher", None)
    if dispatcher is None:
        logger.info(
            "AD-581: dispatcher (AD-654c) unavailable; hybrid_dispatch skipped"
        )
        return False
    registry = getattr(runtime, "registry", None)
    if registry is None:
        logger.info(
            "AD-581: registry unavailable; hybrid_dispatch skipped"
        )
        return False

    from probos.mesh.department_dispatcher import DepartmentDispatcher
    from probos.mesh.work_item_router import WorkItemRouter

    runtime.department_dispatcher = DepartmentDispatcher(  # public attr (Wave 5 conv #1)
        hebbian_router=hebbian,
        ontology=ontology,
        config=cfg,
    )
    emit_fn = getattr(runtime, "emit_event", None)
    runtime.work_item_router = WorkItemRouter(  # public attr (Wave 5 conv #1)
        dispatcher=dispatcher,
        department_dispatcher=runtime.department_dispatcher,
        registry=registry,
        config=cfg,
        emit_event=emit_fn,
    )
    # BF-1077 (#2143 B1): the store asks the router's own predicate whether a push is the router's to deliver.
    work_item_store = getattr(runtime, "work_item_store", None)
    if work_item_store is not None:
        work_item_store.attach_dispatch_predicate(runtime.work_item_router.is_dispatchable)

    # AD-581a: register WorkItemRouter as listener for WORK_ITEM_CREATED.
    # runtime.add_event_listener handles async callables via asyncio.create_task.
    add_listener = getattr(runtime, "add_event_listener", None)
    if add_listener is not None:
        try:
            add_listener(
                runtime.work_item_router.on_work_item_created,
                event_types=["work_item_created"],
            )
        except Exception:
            logger.warning(
                "AD-581a: add_event_listener failed; WorkItemRouter inactive",
                exc_info=True,
            )

    logger.info(
        "AD-581 v1: HybridDispatch wired "
        "(threshold=%.2f, margin=%.2f, floor=%.2f)",
        cfg.confidence_threshold, cfg.confidence_margin, cfg.min_hebbian_weight,
    )
    return True


def _wire_board_reconciler(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-876: Wire the Quartermaster cadence ticker (warm-boot + periodic).

    Requires ``runtime.work_item_router`` (only present when hybrid_dispatch is
    enabled), ``runtime.work_item_store``, and ``runtime.registry``. Tier-2
    log-and-degrade: missing any dependency or disabled config -> no-op + INFO.
    """
    cfg = getattr(config, "work_board_reconciler", None)
    if not cfg or not cfg.enabled:
        return False

    router = getattr(runtime, "work_item_router", None)
    if router is None:
        logger.info(
            "AD-876: work_item_router unavailable (requires hybrid_dispatch); "
            "board reconciler skipped"
        )
        return False
    store = getattr(runtime, "work_item_store", None)
    if store is None:
        logger.info(
            "AD-876: work_item_store unavailable; board reconciler skipped"
        )
        return False
    registry = getattr(runtime, "registry", None)
    if registry is None:
        logger.info(
            "AD-876: registry unavailable; board reconciler skipped"
        )
        return False

    from probos.cognitive.work_reconciler import WorkItemReconciler
    from probos.mesh.board_reconciler_ticker import BoardReconcilerTicker

    reconciler = WorkItemReconciler(
        registry=registry,
        identity_registry=getattr(runtime, "identity_registry", None),
    )

    # Resolve the live quartermaster agent and inject collaborators by the
    # exact private attrs the constructor uses (NOT the public kwarg names).
    agents = registry.get_by_pool("quartermaster")
    if not agents:
        logger.info(
            "AD-876: no quartermaster agent in pool; board reconciler skipped"
        )
        return False
    agent = agents[0]
    agent._reconciler = reconciler
    agent._store = store
    agent._router = router
    agent._emit = getattr(runtime, "emit_event", None)
    agent._episodic = getattr(runtime, "episodic_memory", None)
    agent._scan_limit = cfg.scan_limit
    # AD-877: thrash guard config (bounded re-route attempts + per-item backoff).
    agent._max_reconcile_attempts = cfg.max_reconcile_attempts
    agent._reconcile_backoff_seconds = cfg.reconcile_backoff_seconds
    # AD-878: boot-race grace period (skip items younger than this age).
    agent._min_item_age_seconds = cfg.min_item_age_seconds
    # AD-881: live-but-stalled reroute threshold (0 = disabled, default off).
    agent._stall_timeout_seconds = cfg.stall_timeout_seconds
    # BF-752: strand threshold for in_progress items the router may never
    # dispatch — the only path that can end a stalled promoted turn.
    agent._strand_timeout_seconds = cfg.strand_timeout_seconds
    # AD-882: federation node-scope guard — local node id + federation-enabled flag.
    agent._local_node_id = config.federation.node_id
    agent._federation_enabled = config.federation.enabled

    ticker = BoardReconcilerTicker(
        agent=agent,
        interval_seconds=cfg.interval_seconds,
        warm_boot=cfg.warm_boot,
    )
    runtime.board_reconciler_ticker = ticker  # public attr (Wave 5 conv #1)
    runtime.board_quartermaster = agent  # BF-1165: shutdown() ends its passes before their store is stopped
    ticker.start()

    # AD-880: reactive reclaim — subscribe the quartermaster to AGENT_REMOVED so a
    # dead agent's items are reclaimed immediately (additive to the periodic sweep).
    if getattr(cfg, "reactive_reclaim", False):
        from probos.events import EventType

        async def _on_agent_removed(event: Any) -> None:
            try:
                agent_id = (event.get("data") or {}).get("agent_id")
                # BF-1165: a recycle takes a member out and puts it back under the same id; its items stay its own.
                if agent_id and registry.get(agent_id) is None:
                    await agent.reconcile_for_agent(agent_id)
            except Exception:
                logger.warning(
                    "AD-880: reactive reclaim handler failed; periodic sweep "
                    "remains the safety net",
                    exc_info=True,
                )

        add_listener = getattr(runtime, "add_event_listener", None)
        if add_listener is not None:
            try:
                add_listener(_on_agent_removed, event_types=[EventType.AGENT_REMOVED.value])
                runtime.board_reactive_reclaim_handler = _on_agent_removed  # hold ref
                logger.info("AD-880: reactive reclaim subscribed to AGENT_REMOVED")
            except Exception:
                logger.warning(
                    "AD-880: add_event_listener failed; reactive reclaim inactive",
                    exc_info=True,
                )
        else:
            logger.info(
                "AD-880: add_event_listener unavailable; reactive reclaim skipped "
                "(periodic sweep unchanged)"
            )

    logger.info(
        "AD-876: BoardReconciler wired "
        "(interval=%ds, warm_boot=%s, scan_limit=%d)",
        cfg.interval_seconds, cfg.warm_boot, cfg.scan_limit,
    )
    return True


def _wire_deferred_turns(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1230: hold a Captain turn the model was too degraded to answer.

    Wired only when ``dm_agentic.hold_degraded_turns`` is on, because the flag
    is what converts the BF-714 "send that again" wording into a promise — and
    the promise is only keepable if this queue exists to keep it. The router
    reads ``runtime.deferred_turn_queue`` and falls back to the resend wording
    whenever it is absent, so a skipped wire degrades to today's behaviour.
    """
    cfg = getattr(config, "dm_agentic", None)
    if cfg is None or not getattr(cfg, "hold_degraded_turns", False):
        return False
    if getattr(runtime, "chat_thread_store", None) is None:
        logger.info(
            "AD-1230: no chat_thread_store — a held turn would have nowhere to "
            "report; degraded turns keep the BF-714 resend wording"
        )
        return False
    if getattr(runtime, "intent_bus", None) is None:
        logger.info(
            "AD-1230: no intent_bus — a held turn could never be replayed; "
            "degraded turns keep the BF-714 resend wording"
        )
        return False

    from probos.cognitive.agent_mode import AGENT_MODE_FLOOR_PARAM, open_plan_mode_replay_gate
    from probos.cognitive.deferred_turns import DeferredTurnQueue, HeldAnswer
    from probos.cognitive.live_call import mark_live_call
    from probos.cognitive.trace_analysis import result_trace_ref, trace_ref_metadata
    from probos.execution.turn_provenance import CAPTAIN_UTTERANCE_PARAM, captain_conversation
    from probos.types import IntentMessage

    async def _dispatch(thread_id: str, agent_id: str, params: dict[str, Any]) -> str | HeldAnswer:
        # AD-1156 A-4: the route's reply gate, for an answer the route never sees.
        # Opened before the send, like the route's: its first read is the
        # thread's mode now, raised to plan by the floor the route set when it
        # dispatched the held turn in plan mode. ``None`` -- nothing read -- with
        # agent modes off.
        plan_gate = open_plan_mode_replay_gate(
            runtime, runtime.chat_thread_store, thread_id, params.get(AGENT_MODE_FLOOR_PARAM),
            agent_id=agent_id,  # A-9: the held turn's agent names both reads
        )
        # AD-1436 (#2262): the call as it is now, not as it was when the turn was
        # held. A failed read costs the replay its call guidance, never its answer.
        replay_params = dict(params)
        try:
            thread_now = runtime.chat_thread_store.get_thread(thread_id)
        except Exception:
            logger.warning(
                "AD-1436: could not read thread %s before replaying a held turn; "
                "%s answers it without the live call guidance",
                thread_id, agent_id, exc_info=True,
            )
            thread_now = None
        mark_live_call(replay_params, thread_now)
        # A FRESH IntentMessage, never the original object: re-sending one
        # reuses its ``message_id``, and correlation maps keyed on that id treat
        # a duplicate live key as the same in-flight request.
        with captain_conversation(agent_id if params.get(CAPTAIN_UTTERANCE_PARAM) is True else None):
            result = await runtime.intent_bus.send(IntentMessage(
                intent="direct_message",
                params=replay_params,
                target_agent_id=agent_id,
                ttl_seconds=60.0,
                thread_id=thread_id,
            ))
        if result is not None:
            # AD-1248: this is a Captain-visible sink and it bypasses the reply
            # pipeline entirely, so it composes here. Composed BEFORE the
            # emptiness test: a replayed turn that produced no prose but DID
            # fail a tool has the disclosure as its only truthful content.
            from probos.dm_reply import DmReply

            if plan_gate is not None and plan_gate.withholds():
                # AD-1156 A-4: plan mode governed the replay, so the answer is
                # posted as the pipeline would leave it: held requests taken
                # out, what the Captain is to see shown, and the notice.
                from probos.cognitive.dm.reply_pipeline import project_plan_mode_reply

                projected, _ = await project_plan_mode_reply(
                    DmReply.from_intent_result(result), runtime=runtime,
                    agent_id=agent_id, chat_thread_id=thread_id, gate=plan_gate,
                )
                return HeldAnswer(str(projected.render()), result_trace_ref(result))
            # AD-1421 S2 (#2066): with the trace of the run that wrote it.
            return HeldAnswer(str(DmReply.from_intent_result(result).render()), result_trace_ref(result))
        return ""

    def _post(thread_id: str, agent_id: str, body: str, tool_trace_ref: str = "") -> None:
        # Synchronous on purpose — ``ChatThreadStore``'s commit callback emits
        # CHAT_THREAD_MESSAGE_APPENDED, which the HXI already consumes to
        # live-refresh an open transcript (AD-1133). No new UI wiring.
        runtime.chat_thread_store.append_message(
            thread_id,
            author_id=agent_id,
            role="agent",
            body=body,
            metadata={"source": "deferred_turn", **trace_ref_metadata(tool_trace_ref)},
        )

    def _is_healthy() -> bool:
        getter = getattr(getattr(runtime, "llm_client", None), "get_health_status", None)
        if not callable(getter):
            return False
        tiers = (getter() or {}).get("tiers") or {}
        if not isinstance(tiers, dict):
            return False
        # One operational tier with no cooldown left is enough to be worth a
        # retry; requiring ALL of them would strand text turns behind an
        # unrelated image tier that happens to be down.
        return any(
            isinstance(info, dict)
            and str(info.get("status", "")) == "operational"
            and float(info.get("endpoint_cooldown_remaining_seconds", 0.0) or 0.0) <= 0.0
            for info in tiers.values()
        )

    def _read_history(thread_id: str, since_wall: float) -> list[dict[str, str]]:
        # AD-1232: what the Captain said after the turn was held. Shaped like
        # the HXI's own ``history`` payload ({role, text}) because the agent
        # renders both through the same block.
        rows = runtime.chat_thread_store.list_messages(
            thread_id, limit=40, newest=True
        )
        out: list[dict[str, str]] = []
        for row in rows:
            if float(getattr(row, "created_at", 0.0) or 0.0) <= since_wall:
                continue
            body = str(getattr(row, "body", "") or "")
            if not body:
                continue
            role = str(getattr(row, "role", "") or "")
            out.append({"role": "user" if role == "captain" else role, "text": body})
        return out

    ttl = float(getattr(cfg, "hold_degraded_turn_ttl_seconds", 900.0))
    max_threads = int(getattr(cfg, "hold_degraded_turn_max_threads", 16))
    queue = DeferredTurnQueue(
        dispatch=_dispatch,
        post=_post,
        is_healthy=_is_healthy,
        read_history=_read_history,
        ttl_seconds=ttl,
        max_threads=max_threads,
    )
    queue.start()
    runtime.deferred_turn_queue = queue  # public attr; the router reads it
    logger.info(
        "AD-1230: holding degraded Captain turns (ttl=%.0fs, max_threads=%d)",
        ttl, max_threads,
    )
    return True


def _wire_capability_gap_driver(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-855: Wire the CapabilityGapDriver.

    Closes the BLOCKED -> request -> approve -> resume loop on the work-item
    board. Requires ``runtime.work_item_store`` and
    ``runtime.capability_request_store``; registers the driver as a listener
    for CAPABILITY_REQUEST_FULFILLED / CAPABILITY_REQUEST_DECIDED via
    ``runtime.add_event_listener``. Tier-2 log-and-degrade: missing any
    dependency -> no-op + INFO log.
    """
    work_item_store = getattr(runtime, "work_item_store", None)
    request_store = getattr(runtime, "capability_request_store", None)
    if work_item_store is None or request_store is None:
        logger.info(
            "AD-855: work_item_store or capability_request_store unavailable; "
            "capability gap driver skipped"
        )
        return False

    from probos.cognitive.capability_gap_driver import CapabilityGapDriver

    runtime.capability_gap_driver = CapabilityGapDriver(  # public attr
        runtime=runtime,
        work_item_store=work_item_store,
        capability_request_store=request_store,
    )

    add_listener = getattr(runtime, "add_event_listener", None)
    if add_listener is not None:
        try:
            add_listener(
                runtime.capability_gap_driver.on_capability_event,
                event_types=[
                    "capability_request_fulfilled",
                    "capability_request_decided",
                ],
            )
        except Exception:
            logger.warning(
                "AD-855: add_event_listener failed; CapabilityGapDriver "
                "resume loop inactive",
                exc_info=True,
            )

    logger.info("AD-855: CapabilityGapDriver wired")
    return True


def _wire_repair_dispatcher(*, runtime: Any, config: "SystemConfig") -> bool:
    """Wire proposals and their inline issue consumer; no new worker or lifecycle."""
    import httpx

    from probos.cognitive.repair_dispatch import wire_repair_dispatcher
    from probos.cognitive.repair_issue import GitHubIssueClient, RepairIssueFulfiller
    from probos.fault_issue_filings import valid_occurrence_count

    repair_config = getattr(config, "repair", None)
    if repair_config is None or getattr(runtime, "fault_report_store", None) is None:
        return False
    minimum_occurrences = getattr(repair_config, "propose_after_occurrences", None)
    if not valid_occurrence_count(minimum_occurrences):
        raise ValueError("invalid_minimum_occurrences")
    dispatcher = wire_repair_dispatcher(runtime, config)
    if dispatcher is None:
        return False
    runtime.repair_dispatcher = dispatcher  # public attr; holds the listener
    requests = getattr(runtime, "capability_request_store", None)
    if requests is not None:
        runtime.repair_issue_fulfiller = RepairIssueFulfiller(
            requests=requests, filings=runtime.fault_report_store.issue_filings,
            client=GitHubIssueClient(
                credential_store=getattr(runtime, "credential_store", None),
                attachment_store=getattr(runtime, "attachment_store", None),
                http_client_factory=lambda: httpx.AsyncClient(timeout=20.0, follow_redirects=False),
            ),
            repository=config.repair.github_repository, enabled=config.repair.enabled,
            minimum_occurrences=minimum_occurrences,
            notify=runtime.notify,
        )
    logger.info(
        "AD-1172: repair dispatcher wired (enabled=%s, targets=%s)",
        getattr(getattr(config, "repair", None), "enabled", False),
        ", ".join(dispatcher.targets),
    )
    return True


def _wire_capability_request_notifier(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-857: Wire the capability-request Captain-DM notifier.

    Chat half of the dual-surface decision surface: registers a listener for
    CAPABILITY_REQUEST_FILED that posts a Captain-DM notice via the AD-485
    primitive. Tier-2 log-and-degrade: no ``add_event_listener`` -> no-op +
    INFO log. The HXI card remains the decision path regardless.
    """
    from probos.capability_request_notifier import (
        notify_captain_of_capability_request,
    )

    async def _on_filed(event: Any) -> None:
        await notify_captain_of_capability_request(runtime, event)

    add_listener = getattr(runtime, "add_event_listener", None)
    if add_listener is None:
        logger.info(
            "AD-857: add_event_listener unavailable; capability-request "
            "Captain-DM notifier skipped"
        )
        return False
    try:
        add_listener(_on_filed, event_types=["capability_request_filed"])
    except Exception:
        logger.warning(
            "AD-857: add_event_listener failed; capability-request "
            "Captain-DM notifier inactive",
            exc_info=True,
        )
        return False

    logger.info("AD-857: capability-request Captain-DM notifier wired")
    return True


def _wire_continue_extension_reconciler(*, runtime: Any) -> bool:
    """AD-1323: bind the reconciler that finishes an approval which landed mid-filing.

    Only while the permit store exists, which is only while the feature is armed.
    The reconciler re-reads the request and runs the same fulfilment the approval
    route runs, so activation is still by the recorded decider and the asking
    agent still cannot approve itself. Never raises.
    """
    try:
        if getattr(runtime, "continue_extension_permit_store", None) is None:
            return False
        from probos.routers.capability_requests import fulfil_on_approval

        async def reconcile(request_id: str) -> bool:
            requests = getattr(runtime, "capability_request_store", None)
            if requests is None:
                return False
            request = await requests.get(request_id)
            if request is None or getattr(request, "status", "") != "approved":
                return False
            return await fulfil_on_approval(runtime, requests, request, approve=True)

        runtime.continue_extension_reconciler = reconcile
        return True
    except Exception:
        logger.warning(
            "AD-1323: wiring the continue extension reconciler failed; an approval that "
            "lands mid-filing is settled by the startup sweep or by approving again",
            exc_info=True,
        )
        return False


def _wire_delegated_approvals(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-1213: chiefs and the First Officer decide requests under the Captain's rules.

    Builds the DelegatedApprovalService from the runtime's stores, binds the
    Captain route's own fulfilment into it, and registers ``review_requests``
    with every rank at ``none`` so that only a Captain grant reaches it. Never
    raises (H-3): off, a missing dependency -- the audit log included -- or any
    failure leaves the feature unwired and the Captain decides every request.
    """
    try:
        if not config.approval_inbox.delegated_approvals_enabled:
            return False
        required = (
            "approval_authority_store", "capability_request_store", "registry",
            "ontology", "tool_registry", "audit_log",
        )
        missing = [name for name in required if getattr(runtime, name, None) is None]
        if missing:
            logger.warning(
                "AD-1213: delegated approvals are enabled but the runtime has no %s; the "
                "review tool is not registered and the Captain decides every request",
                ", ".join(missing),
            )
            return False
        import functools

        from probos.delegated_approvals import REVIEW_TOOL_ID, DelegatedApprovalService
        from probos.routers.capability_requests import fulfil_on_approval
        from probos.tools.review_requests_tool import (
            REVIEW_TOOL_DEFAULT_PERMISSIONS,
            ReviewRequestsTool,
        )

        # AD-1214: a missing pre-clearance store only means no pre-clearance, so it is not required.
        pre_clearances = (
            getattr(runtime, "decision_pre_clearance_store", None)
            if config.approval_inbox.decision_pre_clearance_enabled else None
        )

        def pre_clearing() -> bool:
            """AD-1214: a store is wired and both flags read True now; the review tool's texts follow it."""
            try:
                inbox = runtime.config.approval_inbox
                return (
                    pre_clearances is not None
                    and inbox.delegated_approvals_enabled is True
                    and inbox.decision_pre_clearance_enabled is True
                )
            except Exception:
                logger.warning(
                    "AD-1214: approval_inbox settings could not be read; the review tool describes "
                    "decisions as under AD-1213 until they can be",
                    exc_info=True,
                )
                return False

        service = DelegatedApprovalService(
            capability_requests=runtime.capability_request_store,
            skill_requests=getattr(runtime, "skill_request_store", None),
            authority_store=runtime.approval_authority_store,
            agent_registry=runtime.registry,
            ontology=runtime.ontology,
            tool_registry=runtime.tool_registry,
            work_items=getattr(runtime, "work_item_store", None),
            audit_log=runtime.audit_log,
            notify=runtime.notify,
            fulfil=functools.partial(fulfil_on_approval, runtime),
            settings=lambda: runtime.config.approval_inbox,
            pre_clearances=pre_clearances,
        )
        runtime.delegated_approvals = service
        if runtime.tool_registry.get(REVIEW_TOOL_ID) is None:
            runtime.tool_registry.register(
                ReviewRequestsTool(service=service, pre_clearance=pre_clearing),
                provider="delegated_approvals",
                tags=["review_requests", "approvals"],
                default_permissions=dict(REVIEW_TOOL_DEFAULT_PERMISSIONS),
            )
    except Exception:
        logger.exception(
            "AD-1213: wiring delegated approvals failed; the review tool is not offered "
            "and the Captain decides every request"
        )
        runtime.delegated_approvals = None
        return False
    logger.info(
        "AD-1213: delegated approvals wired; review_requests reaches an agent only "
        "through a Captain grant"
    )
    return True


def _wire_skill_request_training(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-907: Wire the skill-request holodeck-training completion subscriber.

    Completion side of the AD-906 training loop: registers a listener for
    TEAM_SIMULATION_COMPLETED that advances the linked in-training skill
    request to ``completed``. Gated on ``config.skill_requests.enabled`` and
    the presence of ``runtime.skill_request_store``. No dependency on the
    team-simulation orchestrator being enabled -- the subscriber simply never
    fires when team simulations are off. Tier-2 log-and-degrade: missing flag,
    store, or ``add_event_listener`` -> no-op + INFO log.
    """
    cfg = getattr(config, "skill_requests", None)
    if (
        not cfg
        or not cfg.enabled
        or getattr(runtime, "skill_request_store", None) is None
    ):
        logger.info(
            "AD-907: skill_requests disabled or store unavailable; "
            "skill-request training subscriber skipped"
        )
        return False

    from probos.skill_request_training import on_team_simulation_completed

    async def _on_completed(event: Any) -> None:
        await on_team_simulation_completed(runtime, event)

    add_listener = getattr(runtime, "add_event_listener", None)
    if add_listener is None:
        logger.info(
            "AD-907: add_event_listener unavailable; skill-request training "
            "subscriber skipped"
        )
        return False
    try:
        add_listener(_on_completed, event_types=["team_simulation_completed"])
    except Exception:
        logger.warning(
            "AD-907: add_event_listener failed; skill-request training "
            "subscriber inactive",
            exc_info=True,
        )
        return False

    logger.info("AD-907: skill-request training subscriber wired")
    return True


def _wire_task_completion_notifier(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-846: Wire the Yeo task-completion Captain-DM notifier.

    Async half of Yeo's Tier-3 delegation loop: registers a listener for
    WORK_ITEM_STATUS_CHANGED that DMs the Captain (via the AD-485 primitive)
    when a Yeo-delegated dispatchable task reaches a terminal status. Tier-2
    log-and-degrade: no ``add_event_listener`` -> no-op + INFO log. The kanban
    board remains the result surface regardless.
    """
    from probos.task_completion_notifier import (
        notify_captain_of_task_completion,
    )

    async def _on_status_changed(event: Any) -> None:
        await notify_captain_of_task_completion(runtime, event)

    add_listener = getattr(runtime, "add_event_listener", None)
    if add_listener is None:
        logger.info(
            "AD-846: add_event_listener unavailable; task-completion "
            "Captain-DM notifier skipped"
        )
        return False
    try:
        add_listener(_on_status_changed, event_types=["work_item_status_changed"])
    except Exception:
        logger.warning(
            "AD-846: add_event_listener failed; task-completion "
            "Captain-DM notifier inactive",
            exc_info=True,
        )
        return False

    logger.info("AD-846: task-completion Captain-DM notifier wired")
    return True


def _wire_agent_work_runner(*, runtime: Any) -> bool:
    """AD-1347 S3 (#1627): build the Ship's Computer runner of agent-created work and subscribe it to the work store.

    Only while ``runtime.agent_work`` is the real service (agent_work.enabled built it). The runner needs the Ward Room
    to report, the tool registry to claim through, the capability-request store and AD-855's driver to park on the
    Captain's decision, and an LLM client to run; with any missing it is not built and the reason is logged
    (log-and-degrade: agent-created work is still filed, and a later start's recovery runs it).
    """
    from probos.agent_work import AgentWorkService

    if type(getattr(runtime, "agent_work", None)) is not AgentWorkService:
        return False
    needed = (
        "work_item_store", "ward_room", "tool_registry", "capability_request_store", "capability_gap_driver",
        "llm_client", "callsign_registry", "registry",
    )
    missing = [name for name in needed if getattr(runtime, name, None) is None]
    add_listener = getattr(runtime, "add_event_listener", None)
    if missing or add_listener is None:
        logger.warning(
            "AD-1347: agent_work is on but its runner is not built (missing: %s); agent-created work is filed and "
            "not run", ", ".join(missing) or "add_event_listener",
        )
        return False
    from probos.agent_work_runner import AgentWorkRunner
    from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor

    registry = runtime.registry
    callsigns = runtime.callsign_registry

    def callsign_of(slot_id: str) -> str:
        agent = registry.get(slot_id)
        callsign = callsigns.get_callsign(agent.agent_type) if agent is not None else ""
        return callsign or slot_id

    approval_inbox = getattr(runtime.config, "approval_inbox", None)
    runner = AgentWorkRunner(
        service=runtime.agent_work, store=runtime.work_item_store, ward_room=runtime.ward_room,
        tools=runtime.tool_registry, requests=runtime.capability_request_store, parking=runtime.capability_gap_driver,
        executor=WorkItemAgenticExecutor(llm_client=runtime.llm_client), runtime=runtime, agents=registry,
        callsign_of=callsign_of, max_pending=int(getattr(approval_inbox, "max_pending_per_agent", 20)),
        ttl_seconds=runtime.config.agent_work.ttl_seconds,
    )
    add_listener(
        runner.on_store_event, event_types=["work_item_created", "work_item_claimed", "work_item_status_changed"],
    )
    runtime.agent_work_runner = runner
    return True


def _wire_workspace_ontology(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-478 v1: Wire WorkspaceOntologyRegistry term frequency helper."""
    cfg = getattr(config, "workspace_ontology", None)
    if not cfg or not cfg.enabled:
        return False

    from probos.cognitive.workspace_ontology import WorkspaceOntologyRegistry

    emit_fn = getattr(runtime, "emit_event", None)
    runtime.workspace_ontology = WorkspaceOntologyRegistry(  # public attribute (Wave 5 convention #1)
        max_terms=cfg.max_terms,
        emit_event=emit_fn,
    )
    logger.info(
        "AD-478: WorkspaceOntologyRegistry v1 initialized (max_terms=%d)",
        cfg.max_terms,
    )
    return True


def _wire_gap_remediation_tracker(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-539c v1: Wire GapRemediationTracker (observational only)."""
    from probos.config import GapPipelineExtensionsConfig

    cfg = getattr(config, "gap_pipeline_extensions", None)
    # Defensive boundary check (BF-254 pattern): legacy tests pass MagicMock for
    # config, which would make cfg.remediation_max_history a MagicMock that
    # deque(maxlen=...) cannot accept as an int.
    if not isinstance(cfg, GapPipelineExtensionsConfig) or not cfg.remediation_tracker_enabled:
        return False

    from probos.cognitive.gap_remediation import GapRemediationTracker

    tracker = GapRemediationTracker(runtime, max_history=cfg.remediation_max_history)
    tracker.emit_event = getattr(runtime, "emit_event", None)
    runtime.gap_remediation_tracker = tracker  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-539c: GapRemediationTracker initialized (observational v1; max_history=%d)",
        cfg.remediation_max_history,
    )
    return True


def _wire_gap_aggregator(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-539d v1: Wire FleetGapAggregator (local-ship only; no federation)."""
    from probos.config import GapPipelineExtensionsConfig

    cfg = getattr(config, "gap_pipeline_extensions", None)
    if not isinstance(cfg, GapPipelineExtensionsConfig) or not cfg.fleet_aggregator_enabled:
        return False

    from probos.cognitive.gap_aggregation import FleetGapAggregator

    aggregator = FleetGapAggregator(runtime)
    aggregator.emit_event = getattr(runtime, "emit_event", None)
    runtime.gap_aggregator = aggregator  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-539d: FleetGapAggregator initialized (local-ship v1; federation deferred to AD-539d-i)"
    )
    return True


def _wire_spc_calibration(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-522 v1: Wire SPCCalibrationStore (calibration profile + WE rules)."""
    from probos.config import SPCConfig

    cfg = getattr(config, "spc", None)
    if not isinstance(cfg, SPCConfig) or not cfg.enabled:
        return False

    from probos.cognitive.spc import SPCCalibrationStore

    store = SPCCalibrationStore(runtime, sample_window=cfg.sample_window)
    store.emit_event = getattr(runtime, "emit_event", None)
    runtime.spc_calibration_store = store  # public attribute (Wave 5 convention #1)
    # BF-921 (#1636): no producer calls record_observation (AD-522e-1 is unbuilt).
    logger.info(
        "AD-522: SPCCalibrationStore initialized inert (sample_window=%d; 4 of 8 WE rules): "
        "nothing records observations (BF-921, #1636)",
        cfg.sample_window,
    )
    return True


async def _wire_self_distillation(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-487: Wire PersonalOntologyProber (Map step only) and open its SQLite handle."""
    # Defensive boundary check: some legacy tests pass MagicMock for config,
    # which would make `config.self_distillation.enabled` truthy and `db_path`
    # a MagicMock that aiosqlite cannot open. Skip wiring unless we have a
    # real Pydantic SelfDistillationConfig.
    from probos.config import SelfDistillationConfig
    sd_cfg = getattr(config, "self_distillation", None)
    if not isinstance(sd_cfg, SelfDistillationConfig):
        return False
    if not sd_cfg.enabled:
        return False

    from probos.cognitive.self_distillation.prober import PersonalOntologyProber

    # BF: rebase the configured db_path filename under runtime.data_dir so
    # tmp_path-based tests (and CI runners with a non-writable CWD) can open
    # the SQLite file. The default `data/agent_probes.db` is a project-root
    # relative path that fails on Linux CI when CWD differs.
    from pathlib import Path
    data_dir = getattr(runtime, "data_dir", None)
    if data_dir is not None:
        rebased_db_path = Path(data_dir) / Path(sd_cfg.db_path).name
        sd_cfg = sd_cfg.model_copy(update={"db_path": rebased_db_path})

    prober = PersonalOntologyProber(
        runtime=runtime,
        config=sd_cfg,
    )
    # Late-bind emit fn (Wave 5 convention #5).
    prober._emit_event_fn = getattr(runtime, "emit_event", None)
    await prober.start()
    runtime.personal_ontology_prober = prober  # public attribute (Wave 5 convention #1)
    logger.info(
        "AD-487: PersonalOntologyProber initialized (db=%s; rate_limit_hours=%d)",
        sd_cfg.db_path,
        sd_cfg.rate_limit_hours,
    )
    return True


def _wire_tiered_knowledge_loader(*, runtime: Any, config: "SystemConfig") -> int:
    """AD-585: Wire one shared TieredKnowledgeLoader onto CognitiveAgents."""
    knowledge_store = getattr(runtime, "_knowledge_store", None)
    if not knowledge_store or not config.knowledge_loading.enabled:
        return 0

    from probos.cognitive.cognitive_agent import CognitiveAgent as _CA
    from probos.cognitive.tiered_knowledge import TieredKnowledgeLoader

    knowledge_loader = TieredKnowledgeLoader(
        knowledge_source=knowledge_store,
        config=config.knowledge_loading,
        emit_event_fn=runtime.emit_event,
    )
    wired_count = 0
    registry = getattr(runtime, "registry", None)
    for pool in runtime.pools.values():
        for agent_ref in pool.healthy_agents:
            agent = agent_ref
            if not isinstance(agent_ref, _CA) and registry is not None:
                agent = registry.get(agent_ref)
            if isinstance(agent, _CA) and hasattr(agent, "set_knowledge_loader"):
                agent.set_knowledge_loader(knowledge_loader)
                wired_count += 1
    return wired_count


def _wire_task_context(*, runtime: Any, config: "SystemConfig") -> int:
    """AD-586: Wire TaskContext for contextual standing orders."""
    if not config.task_context.enabled:
        return 0

    from probos.cognitive.cognitive_agent import CognitiveAgent as _CA
    from probos.cognitive.standing_orders import set_task_context
    from probos.cognitive.task_context import TaskContext

    ctx = TaskContext(config=config.task_context)
    set_task_context(ctx)

    wired_count = 0
    registry = getattr(runtime, "registry", None)
    for pool in runtime.pools.values():
        for agent_ref in pool.healthy_agents:
            agent = agent_ref
            if not isinstance(agent_ref, _CA) and registry is not None:
                agent = registry.get(agent_ref)
            if isinstance(agent, _CA) and hasattr(agent, "set_task_context"):
                agent.set_task_context(ctx)
                wired_count += 1
    return wired_count


def _wire_backup_service(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-466/AD-1265: construct ``runtime.backup_service`` from config.

    Extracted from ``finalize_startup`` so the config -> service crossing has a
    seam a test can actually call. Previously every backup knob reached the
    service only through a ~4,000-line function no runtime test exercises,
    which is the shape of #1313 itself: the service was constructed and never
    invoked, and nothing noticed for the life of AD-466. An AST check on the
    constructor call can prove an argument is *written*; only calling this can
    prove it *arrives*.
    """
    if not config.infrastructure.enabled or not config.infrastructure.backup_enabled:
        runtime.backup_service = None
        return False

    from probos.infrastructure import BackupService, build_default_roots

    backup_root = runtime.data_dir / config.infrastructure.backup_subdir
    try:
        backup_root.mkdir(parents=True, exist_ok=True)
        roots = build_default_roots(runtime.data_dir, config)
        runtime.backup_service = BackupService(
            data_dir=runtime.data_dir,
            backup_root=backup_root,
            emit_event=runtime.emit_event,
            roots=roots,
            retain_days=config.infrastructure.backup_retain_days,
            max_total_bytes=config.infrastructure.backup_max_total_bytes,
            orphan_alert_bytes=config.infrastructure.backup_orphan_alert_bytes,
        )
        logger.info(
            "AD-466/AD-1265: BackupService wired (backup_root=%s, roots=%s, "
            "retain_days=%d, max_total_bytes=%d, orphan_alert_bytes=%d)",
            backup_root, [r.name for r in roots],
            config.infrastructure.backup_retain_days,
            config.infrastructure.backup_max_total_bytes,
            config.infrastructure.backup_orphan_alert_bytes,
        )
    except OSError:
        logger.warning(
            "AD-466: BackupService mkdir failed (backup_root=%s); "
            "service disabled for this session",
            backup_root, exc_info=True,
        )
        runtime.backup_service = None
        return False
    return True


def _populate_agent_tiers(*, runtime: Any, config: "SystemConfig") -> int:
    """AD-571: Classify registered agents and wire tier-aware services."""
    from probos.substrate.agent_tier import AgentTier, AgentTierRegistry

    agent_registry = getattr(runtime, "registry", None)
    if not agent_registry:
        return 0

    registry = AgentTierRegistry()
    crew_types = set(config.agent_tiers.crew_types)
    core_types = set(config.agent_tiers.core_types)

    for agent in agent_registry.all():
        agent_id = getattr(agent, "id", "")
        agent_type = getattr(agent, "agent_type", "")
        if not agent_id:
            continue
        if agent_type in core_types:
            registry.register(agent_id, AgentTier.CORE_INFRASTRUCTURE)
        elif agent_type in crew_types:
            registry.register(agent_id, AgentTier.CREW)
        else:
            registry.register(agent_id, AgentTier.UTILITY)

    trust = getattr(runtime, "trust_network", None)
    if trust and hasattr(trust, "set_tier_registry"):
        trust.set_tier_registry(registry)

    emergence = getattr(runtime, "emergence_metrics_engine", None)
    if emergence and hasattr(emergence, "set_tier_registry"):
        emergence.set_tier_registry(registry)

    router = getattr(runtime, "hebbian_router", None)
    if router and hasattr(router, "set_tier_registry"):
        router.set_tier_registry(registry)

    op_tracker = getattr(runtime, "operational_status_tracker", None)
    if op_tracker and hasattr(op_tracker, "set_tier_registry"):
        op_tracker.set_tier_registry(registry)

    runtime._tier_registry = registry
    return len(registry.all_registered())


def _sync_ontology_callsigns(runtime: Any) -> None:
    """BF-244: Reconcile naming ceremony callsigns into ontology assignments."""
    ontology = getattr(runtime, "ontology", None)
    callsign_registry = getattr(runtime, "callsign_registry", None)
    if not ontology or not callsign_registry:
        return

    for agent_type, callsign in callsign_registry.all_callsigns().items():
        current = ontology.get_assignment_for_agent(agent_type)
        if current and current.callsign != callsign:
            ontology.update_assignment_callsign(agent_type, callsign)
            logger.info(
                "BF-244: Synced ontology callsign for %s: '%s' -> '%s'",
                agent_type,
                current.callsign,
                callsign,
            )


def make_cognitive_queue_rehydrator(
    runtime: Any,
    intent_bus: Any,
) -> "Callable[[Any], Awaitable[None]]":
    """Build the rehydrator that gives one crew agent its cognitive queue.

    AD-1273: the queue is per-instance state, so it is applied by a rehydrator
    on every birth rather than by a one-time pass over the registry. Recycling
    swaps the agent object; without this the replacement is subscribed but
    queueless, and its priority, backpressure and dequeue-time circuit breaker
    are silently bypassed.

    Module level rather than a closure inside ``finalize_startup`` so the
    recycle seam this closes can be driven directly by a test.
    """
    from probos.cognitive.circuit_breaker import BreakerState
    from probos.cognitive.cognitive_agent import CognitiveAgent
    from probos.cognitive.queue import AgentCognitiveQueue
    from probos.recreation.service import RecreationService

    def _make_should_process(agent_ref: Any) -> Callable:
        """Create dequeue-time guard for an agent.

        Returns (allow, transient) tuple:
        - (True, _) → process the item
        - (False, True) → transient rejection, nak(delay=60) for redelivery
        - (False, False) → permanent rejection, term()

        Uses lazy lookup: runtime.proactive_loop resolved at dequeue time,
        not at queue construction time. Safe against wiring-order changes.
        """
        def _guard(item: Any, js_msg: Any) -> tuple[bool, bool]:
            # Lazy lookup — resolved at dequeue time, not construction time
            _pl = getattr(runtime, 'proactive_loop', None)
            if _pl:
                breaker = _pl.circuit_breaker
                status = breaker.get_status(agent_ref.id)
                if status.get("state") == BreakerState.OPEN.value:
                    return (False, True)  # Transient — nak for redelivery
            return (True, False)
        return _guard

    async def _rehydrate_cognitive_queue(agent: Any) -> None:
        """Give one crew agent its cognitive queue (AD-654b / AD-1273).

        Idempotent: a registered queue is a live one, because
        ``_unsubscribe_local`` pops and shuts it down in the same step. The
        lazy ``proactive_loop`` lookup above is what makes running this at
        birth — long before the proactive loop exists — safe.
        """
        if isinstance(agent, CognitiveAgent):
            recreation_service: RecreationService | None = getattr(runtime, "recreation_service", None)
            agent.recreation_turns = recreation_service.turns if recreation_service is not None else None
        if not is_crew_agent(agent, runtime.ontology):
            return
        if intent_bus._get_agent_queue(agent.id) is not None:
            return
        queue = AgentCognitiveQueue(
            agent_id=agent.id,
            handler=agent.handle_intent,
            should_process=_make_should_process(agent),
            emit_event=runtime.emit_event,
        )
        intent_bus.register_queue(agent.id, queue)
        try:
            await queue.start()
        except BaseException:
            # AD-1273: a registered-but-unstarted queue is a blackhole. The
            # guard above treats "registered" as "live", so leaving it behind
            # would make every later rewire skip -- the agent stays subscribed
            # to a queue nothing drains, which is worse than having no queue at
            # all. Unregister so the next birth can retry cleanly. Measured by
            # review: without this the failed queue persisted and the retry was
            # refused by its own idempotence guard.
            try:
                intent_bus.unregister_queue(agent.id)
            except Exception:
                logger.warning(
                    "AD-1273: could not unregister the cognitive queue for %s "
                    "after a failed start; the next rewire will skip it",
                    agent.id, exc_info=True,
                )
            raise

    return _rehydrate_cognitive_queue


async def _wire_standing_interests(*, runtime: Any, config: "SystemConfig", proactive_loop: Any) -> bool:
    """AD-1228: build the standing-interest store, service, listeners, observer and tool.

    Off (the default) returns False before any side effect. On, a runtime with no
    tool registry or no data directory is logged and nothing is built. Any failure
    detaches what was attached, stops the store it started and returns False: the
    feature is then absent for this session and nothing else changes.
    """
    settings = config.proactive_cognitive
    if not settings.standing_interests_enabled:
        return False
    for attribute, label in (("tool_registry", "tool registry"), ("data_dir", "data directory")):
        if getattr(runtime, attribute, None) is None:
            logger.warning(
                "AD-1228: standing interests are enabled but the runtime has no %s; nothing is "
                "wired and no agent is offered the standing_interest tool",
                label,
            )
            return False
    from pathlib import Path

    from probos.cognitive.standing_interest_store import StandingInterestStore
    from probos.cognitive.standing_interests import StandingInterestService
    from probos.events import EventType
    from probos.tools.standing_interest_tool import (
        STANDING_INTEREST_TOOL_DEFAULT_PERMISSIONS,
        StandingInterestTool,
    )

    db_path = Path(runtime.data_dir) / "standing_interests.db"
    store = StandingInterestStore(db_path=str(db_path))
    started = False
    attached: list[Any] = []
    history: Any = None
    loop_attached = False
    try:
        await store.start()
        started = True
        service = StandingInterestService(
            store=store,
            trust_history=runtime.trust_network,
            agents=runtime.registry,
            callsigns=getattr(runtime, "callsign_registry", None),
            work_items=getattr(runtime, "work_item_store", None),
            grant_store=getattr(runtime, "clearance_grant_store", None),
            clinical_audit=getattr(runtime, "clinical_access_audit", None),
            max_per_agent=settings.standing_interest_max_per_agent,
            default_ttl_hours=settings.standing_interest_default_ttl_hours,
            max_ttl_hours=settings.standing_interest_max_ttl_hours,
            min_fire_interval_seconds=settings.standing_interest_min_fire_interval_seconds,
            session_started_at=float(runtime._start_time_wall),
        )
        await service.resume()
        # remove_event_listener matches by identity, so each bound method is held for detaching.
        on_trust = service.on_trust_update
        on_work = service.on_work_item_event
        runtime.add_event_listener(on_trust, [EventType.TRUST_UPDATE.value])
        attached.append(on_trust)
        runtime.add_event_listener(on_work, [EventType.WORK_ITEM_STATUS_CHANGED.value, EventType.WORK_ITEM_UPDATED.value])
        attached.append(on_work)
        history = runtime.self_similarity_history
        history.set_record_observer(service.on_self_similarity)
        proactive_loop.set_standing_interests(service)
        loop_attached = True
        runtime.tool_registry.register(
            StandingInterestTool(service=service),
            provider="AD-1228",
            tags=["standing_interest"],
            default_permissions=dict(STANDING_INTEREST_TOOL_DEFAULT_PERMISSIONS),
        )
        runtime.standing_interest_store = store
        runtime.standing_interests = service
    except Exception:
        logger.warning(
            "AD-1228: wiring standing interests failed; the feature is absent for this session "
            "and every other subsystem is unaffected",
            exc_info=True,
        )
        for listener in attached:
            runtime.remove_event_listener(listener)
        if history is not None:
            history.set_record_observer(None)
        if loop_attached:
            proactive_loop.set_standing_interests(None)
        if started:
            try:
                await store.stop()
            except Exception:
                logger.warning(
                    "AD-1228: closing the standing interest store after a failed wiring also "
                    "failed; startup continues without the feature",
                    exc_info=True,
                )
        return False
    logger.info(
        "AD-1228: standing interests wired (store=%s, limit=%d per agent); notices arrive in "
        "the next proactive think",
        db_path, settings.standing_interest_max_per_agent,
    )
    return True


def _wire_model_routing(*, runtime: Any, config: "SystemConfig") -> bool:
    """AD-463 / BF-886: wire the model registry and router from the configured tier models.

    Extracted from ``finalize_startup`` so the config -> router -> client
    crossing has a testable seam. ``build_model_routing`` seeds the registry
    with exactly the models the operator configured for the text tiers
    (``TEXT_TIERS``; the vision tiers bypass the router, BF-273) and, when
    ``llm_model_verifier`` is set, the verifier tier (AD-1327, ``routed_tiers``), priced from
    the built-in catalog where a name matches, and hands the router the
    configured cost ceiling, which it applies on every text-tier routing call.
    The boot factory attached an identical router before its first probe
    (BF-886 A-1); this one replaces it to add routing events. With routing
    disabled both runtime attributes are None and the client sends its
    configured tier models unrouted. Returns True when routing is wired.
    """
    from probos.cognitive.llm_client import TEXT_TIERS
    from probos.cognitive.model_router import build_model_routing, routed_tiers

    router = build_model_routing(config, emit_event=runtime.emit_event)
    if router is None:
        runtime.model_registry = None
        runtime.model_router = None
        return False
    runtime.model_registry = router.registry
    runtime.model_router = router
    router.report_cost_ceiling(routed_tiers(config.cognitive))
    # Wire ModelRouter into the existing LLM client (real consumer, not theater).
    # The client's `model_router` public attribute is consulted at every
    # _complete_inner() iteration via _resolve_model_for_tier(). Existing
    # tier->model defaults remain when ModelRouter is absent.
    llm_client = getattr(runtime, "llm_client", None)
    if llm_client is not None:
        try:
            llm_client.model_router = router
        except Exception:
            logger.warning(
                "AD-463: failed to wire ModelRouter into runtime.llm_client; "
                "LLM calls keep any router the client already had, without "
                "routing events, or else go out unrouted and without the "
                "configured cost ceiling",
                exc_info=True,
            )
    ceiling = router.cost_ceiling
    logger.info(
        "AD-463: ModelRegistry + ModelRouter wired from the configured tier models "
        "(%s; cost ceiling %s)",
        ", ".join(
            f"{tier}={config.cognitive.tier_config(tier)['model'] or '<none>'}"
            for tier in TEXT_TIERS
        ),
        "unset" if ceiling is None else f"{ceiling:.2f} USD per million output tokens",
    )
    profiles = config.model_routing.crew_model_profiles
    if profiles:
        logger.info("AD-1351: crew model profiles: %s", "; ".join(
            f"{agent_type} ({', '.join(f'{tier}={name}' for tier, name in models.items())})"
            for agent_type, models in profiles.items()
        ))
        templates = getattr(getattr(runtime, "spawner", None), "list_templates", None)
        # The build pipeline makes its reviewer by hand (builder.py), so its type is in no template list.
        unknown = sorted(set(profiles) - set(templates()) - {"code_reviewer"}) if templates is not None else []
        if unknown:
            logger.warning(
                "AD-1351: model_routing.crew_model_profiles names %s, and no agent type of that name is registered yet; "
                "the entry has no effect until one is", ", ".join(unknown),
            )
    return True


async def _orient_crew_after_stasis(*, runtime: Any) -> int:
    """AD-567g: warm-boot orientation for each crew agent after stasis; returns how many were set.

    BF-923 (#1652): moved out of ``finalize_startup`` unchanged except for the episode count, which
    is now the agent's own (``count_agent_episodes``). Before BF-923 the count came from
    ``EpisodicMemory.recall(..., agent_id=...)``, which takes no ``agent_id``; the ``TypeError`` was
    swallowed, so every count was 0 and no crew member read "You have N episodic memories from
    before stasis."
    """
    from probos.cognitive.orientation import count_agent_episodes, stasis_record_fields, stasis_stop_note

    oriented = 0
    try:
        # AD-513: Build crew names lookup for orientation
        _all_crew_names: dict[str, str] = {}
        if hasattr(runtime, 'callsign_registry') and runtime.callsign_registry:
            _all_crew_names = runtime.callsign_registry.all_callsigns()

        # BF-144 / BF-1033: the stasis record's Duration, Shutdown and Resume come from the one interval
        # Phase 4 measured (runtime._stasis_interval), so Duration is Resume minus Shutdown however
        # long the boot ran after Phase 4. Nothing here reads a clock.
        _stasis_s, _shutdown_str, _resume_str = stasis_record_fields(runtime._stasis_interval)

        for agent in runtime.registry.all():
            if is_crew_agent(agent, runtime.ontology):
                _ep_count = await count_agent_episodes(runtime.episodic_memory, agent)  # BF-923 (#1652)
                _trust = 0.5
                if runtime.trust_network:
                    try:
                        _trust = runtime.trust_network.get_score(agent.id)
                    except Exception:
                        pass
                # AD-513: Crew names excluding self
                _crew_names = sorted(
                    cs for at, cs in _all_crew_names.items()
                    if cs and at != agent.agent_type
                )
                _ctx = runtime._orientation_service.build_orientation(
                    agent,
                    lifecycle_state="stasis_recovery",
                    stasis_duration=_stasis_s,  # BF-1033: Resume minus Shutdown, in whole seconds
                    stasis_shutdown_utc=_shutdown_str,       # BF-144
                    stasis_resume_utc=_resume_str,           # BF-144
                    stasis_stop_note=stasis_stop_note(runtime._stasis_interval),  # BF-1041: "" unless unclean
                    episodic_memory_count=_ep_count,
                    trust_score=_trust,
                    crew_names=_crew_names,
                )
                _rendered = runtime._orientation_service.render_warm_boot_orientation(_ctx)
                agent.set_orientation(_rendered, _ctx)
                oriented += 1  # BF-923: one per crew agent oriented
                logger.debug(
                    "BF-235: %s orientation set — callsign=%s",
                    agent.agent_type,
                    getattr(agent, 'callsign', '?'),
                )
        logger.info("AD-567g: Warm boot orientation set for crew agents")
    except Exception:
        logger.debug("AD-567g: Warm boot orientation failed", exc_info=True)
    return oriented


def _wire_cycle_post_recorder(*, runtime: Any) -> bool:
    """AD-1393 S1b (#1973): record which cycle made each Ward Room post and thread in the journal's ``cycle_posts``.

    Adds ``cycle_posts.cycle_post_listener`` for the post-created and thread-created events when the runtime has a real
    ``CognitiveJournal`` (``cognitive_journal.enabled``; the type is checked, so a test runtime's mock is not one) and a
    Ward Room. Called before the NATS event wiring, so the listener gets its subscription. Returns whether it was wired.
    """
    from probos.cognitive.cycle_posts import CYCLE_POST_EVENT_TYPES, cycle_post_listener
    from probos.cognitive.journal import CognitiveJournal

    journal = getattr(runtime, "cognitive_journal", None)
    if not issubclass(type(journal), CognitiveJournal) or getattr(runtime, "ward_room", None) is None:
        return False
    runtime.add_event_listener(cycle_post_listener(journal), event_types=CYCLE_POST_EVENT_TYPES)
    logger.info("AD-1393 S1b: Ward Room posts and threads are recorded with the cycle that made them")
    return True


def _wire_ward_room_read_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1438 (#2311): the read counter, when ``proactive_cognitive.ward_room_read_positions`` asks for it.

    Needs a real ``CognitiveJournal`` (a mock is not one) and a Ward Room. Returns it for the proactive loop and the
    router, or None, which counts nothing.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.cognitive.ward_room_read_shadow import WardRoomReadShadow

    # AD-1454 (#2325): a perception receipt takes the rows of the channels from this counter, so it is wanted then too.
    wanted = config.proactive_cognitive
    if wanted.ward_room_read_positions not in ("count", "saved") and wanted.perception_receipts_enabled is not True:
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if not runtime.ward_room or not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1438: Ward Room reads are to be counted, but there is no Ward Room or no journal; none are")
        return None
    logger.info("AD-1438: counting Ward Room posts marked read but never shown (/api/journal/ward-room-reads)")
    return WardRoomReadShadow(journal=journal, ward_room=runtime.ward_room)


def _wire_perception_receipts(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1454 (#2325): the writer of receipts, when ``proactive_cognitive.perception_receipts_enabled`` is True.

    Needs a real ``CognitiveJournal`` (a mock is not one). Returns None otherwise, and then no receipt is written.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.cognitive.perception_receipts import PerceptionReceipts

    if config.proactive_cognitive.perception_receipts_enabled is not True:
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1454: perception receipts are on, but there is no cognitive journal; none are written")
        return None
    logger.info("AD-1454: thinks leave perception receipts from now on (/api/journal/perception-receipts)")
    return PerceptionReceipts(journal=journal)


def publish_perception_receipts(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-1457 (#2325): put the writer of receipts on the runtime, or None while the setting is off.

    ``ProbOSRuntime.start`` calls this right after it opened the journal and before it makes the first agent.
    ``shutdown`` takes the writer away and waits for the writes that are under way, at most ``DRAIN_SECONDS``, before it
    stops the journal. An agent's cycle, the chat routes, the proactive loop and the Ward Room's router take it from there.
    """
    runtime.perception_receipts = _wire_perception_receipts(runtime=runtime, config=config)


def _wire_crew_attention_shadow(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1393 S3a (#1973): the shadow attention policy, when ``cognitive_journal.crew_attention_shadow`` is True.

    Builds a ``CrewAttentionShadow`` on the runtime's journal when ``type(journal)`` is ``CognitiveJournal`` or a
    subclass of it (a ``MagicMock``, even one built with ``spec=CognitiveJournal``, is not), sets
    ``runtime.crew_attention_shadow`` (None otherwise, which the proactive loop reads) and spawns its flush loop in the
    AD-824 background registry. Returns the shadow for the Ward Room router's constructor, or None.
    """
    from probos.cognitive.crew_attention_shadow import FLUSH_INTERVAL_SECONDS, CrewAttentionShadow
    from probos.cognitive.journal import CognitiveJournal

    runtime.crew_attention_shadow = None
    journal = getattr(runtime, "cognitive_journal", None)
    if config.cognitive_journal.crew_attention_shadow is not True or not issubclass(type(journal), CognitiveJournal):
        return None
    shadow = CrewAttentionShadow(journal=journal)
    runtime.crew_attention_shadow = shadow
    runtime._spawn_background(shadow.run(FLUSH_INTERVAL_SECONDS), name="crew-attention-shadow-flush")
    logger.info(
        "AD-1393 S3a: the shadow attention policy is on (run %s); it records decisions and changes no dispatch itself; "
        "group_chat.quiet_voices (AD-1460) asks it before it invites a member",
        shadow.run_id,
    )
    return shadow


def _wire_reply_check(*, runtime: Any, config: "SystemConfig") -> Any:
    """AD-1458 (#2316): the claim currency monitor checks replies when ``ward_room.reply_check`` is ``count``.

    It takes the monitor that AD-1302 put on the runtime, or sets one there that checks replies alone. It needs a Ward
    Room on the runtime (whether that is open is not asked) and a real ``CognitiveJournal`` (a mock is not one). Returns
    the monitor for the router, or None, and then no reply is checked. The proactive loop, the agents and the post
    pipeline read it from the runtime.
    """
    from probos.cognitive.journal import CognitiveJournal
    from probos.knowledge.claim_currency import ClaimCurrencyMonitor

    if config.ward_room.reply_check != "count":
        return None
    journal = getattr(runtime, "cognitive_journal", None)
    if runtime.ward_room is None or not issubclass(type(journal), CognitiveJournal):
        logger.warning("AD-1458: ward_room.reply_check is on, but the Ward Room or the journal is not; no reply is checked")
        return None
    monitor = runtime.claim_currency
    if type(monitor) is not ClaimCurrencyMonitor:
        monitor = ClaimCurrencyMonitor()
        runtime.claim_currency = monitor
    monitor.watch_replies(ward_room=runtime.ward_room, journal=journal)
    logger.info("AD-1458: answers to notices and reply blocks are checked for newer posts (/api/journal/reply-checks)")
    return monitor


#: AD-1442 (#2336): the audit category of the must-know list.
MUST_KNOW_AUDIT_CATEGORY = "must_know_list"


def _record_must_know_list(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-1442 (#2336): append an audit entry when the Captain's must-know list differs from the newest one noted.

    The entry holds the kinds, in the vocabulary's order, and whether the list is the default or comes from the config
    file; a change of either is a difference. The newest entry is looked for among those the log holds in memory. The
    entry says that the list changed between two starts, not who edited the file. Without an audit log, or when this
    raises, the list applies all the same: a warning is logged and the start goes on.
    """
    import json

    from probos.config_models.crew import MUST_KNOW_KINDS

    try:
        audit_log = runtime.audit_log
        if audit_log is None:
            logger.warning(
                "AD-1442: the audit log is off, so the must-know list leaves no trace; the list itself applies"
            )
            return
        ward_room = config.ward_room
        listed = ward_room.must_know_kinds
        source = "file" if "must_know_kinds" in ward_room.model_fields_set else "default"
        detail = json.dumps({"kinds": [kind for kind in MUST_KNOW_KINDS if kind in listed], "source": source})
        newest = next(
            (entry for entry in reversed(audit_log.entries) if entry.category == MUST_KNOW_AUDIT_CATEGORY), None,
        )
        if newest is not None and newest.detail == detail:
            return
        if not audit_log.durable_stream_open():
            logger.warning(
                "AD-1442: no store takes audit entries, so the must-know list is noted in memory only until the ship stops"
            )
        noted = audit_log.append(category=MUST_KNOW_AUDIT_CATEGORY, detail=detail)
        logger.info("AD-1442: the must-know list is %s (audit entry %d)", detail, noted.sequence)
    except Exception:  # AD-1442: log and degrade; the trace must not stop a start
        logger.warning(
            "AD-1442: the must-know list could not be noted in the audit log; the list applies and the start goes on",
            exc_info=True,
        )


async def finalize_startup(
    *,
    runtime: Any,  # ProbOSRuntime — passed as Any to avoid circular import
    config: "SystemConfig",
) -> FinalizationResult:
    """Wire late-init services, start proactive loop, announce startup.

    This phase has direct access to the runtime object because it must
    wire cross-cutting services that reference many runtime attributes.
    """
    logger.info("Startup [finalize]: starting")

    conn_manager = None
    night_orders_mgr = None
    watch_manager = None
    proactive_loop = None
    ward_room_router = None
    self_mod_manager = None

    # BF-235: Defensive cache clear on any startup (cold or warm).
    # Ensures no stale standing orders or personality blocks from a
    # previous finalization pass within the same process. Also makes
    # the test surface uniform — stasis tests and cold-start tests
    # both start from a clean cache.
    from probos.cognitive.standing_orders import clear_cache as clear_standing_orders_cache
    clear_standing_orders_cache()

    # AD-1270a step 2 (#1324): this finalization's activation receipts, published as
    # runtime.activation_receipts. Startup writes them below and reads none.
    activation_receipts = begin_activation_receipts(runtime)

    if _wire_anomaly_window(runtime=runtime, config=config):
        logger.info("AD-673: AnomalyWindowManager wired during finalization")

    if await _wire_desktop_ux(runtime=runtime, config=config):
        logger.info("AD-751: Desktop UX Surface wired during finalization")

    if await _wire_device_consensus(runtime=runtime, config=config):
        logger.info("AD-843c-2: device consensus gate wired during finalization")

    if await _wire_self_distillation(runtime=runtime, config=config):
        logger.info("AD-487: Self-distillation v1 wired during finalization")

    if _wire_creative_expression(runtime=runtime, config=config):
        logger.info("AD-525: Creative Expression v1 wired during finalization")

    _wire_music(runtime=runtime, config=config)  # after the creative writer it records through; logs its own line
    _wire_hearing(runtime=runtime, config=config)  # after the crew profile store it reads the mute from; logs its own lines
    _wire_audio_floor(runtime=runtime, config=config)  # the one floor her two tools hold; logs its own line
    await _wire_lessons(runtime=runtime, config=config)  # after the parts it reads off the runtime; logs its own lines

    if _wire_classification_gate(runtime=runtime, config=config):
        logger.info("AD-530: ClassificationGate v1 built, not invoked (BF-927, #1657)")

    if _wire_autonomy_boundaries(runtime=runtime, config=config):
        logger.info("AD-511: Autonomy Boundaries v1 built, not invoked (BF-927, #1657)")

    if _wire_curriculum_registry(runtime=runtime, config=config):
        logger.info("AD-507: Crew Development Framework v1 wired during finalization")

    if _wire_emergence_collector(runtime=runtime, config=config):
        logger.info("AD-454: EvidenceCollector wired during finalization")

    if _wire_holodeck_scenarios(runtime=runtime, config=config):
        logger.info("AD-539b: Holodeck Scenario Generation v1 wired during finalization")

    if _wire_holodeck_team_simulations(runtime=runtime, config=config):
        logger.info("AD-510: Holodeck Team Simulations v1 wired during finalization")

    if _wire_discovery_learning(runtime=runtime, config=config):
        logger.info("AD-512: Discovery Learning v1 wired during finalization")

    _boot_camp_late_bind: bool | None = None  # AD-1270a step 2: None when the late-bind did not run
    if _wire_ship_state_snapshot(runtime=runtime, config=config):
        logger.info("AD-683: Ship State Snapshot v1 wired during finalization")
        # BF-261 / AD-1270 (#1324): late-bind into BootCampCoordinator (created at Phase 7, before
        # finalize) through its public setter, before the activation below captures the snapshot.
        _boot_camp_late_bind = _late_bind_boot_camp_snapshot(runtime=runtime) is True

    # AD-1270 (#1324): AD-638 activation for a new crew, after the coordinator (Phase 7) and the
    # AD-683 snapshot late-bind above. Log-and-degrade: startup continues. ``activate`` enrols
    # agent by agent and nothing is rolled back, so a failure part-way can leave some crew enrolled.
    _boot_camp_enrolled = False
    _boot_camp_enrolment_error: str | None = None
    try:
        _boot_camp_enrolled = await _activate_boot_camp_on_cold_start(runtime=runtime) is True
    except Exception as _boot_camp_exc:
        _boot_camp_enrolment_error = type(_boot_camp_exc).__name__
        logger.warning("AD-1270: boot-camp activation failed; startup continues", exc_info=True)
    # AD-1270a step 2 (#1324): the boot-camp receipt: the coordinator, then the late-bind, then the enrolment.
    record_activation(
        activation_receipts,
        lambda: boot_camp_receipt(
            runtime,
            late_bind=_boot_camp_late_bind,
            enrolled=_boot_camp_enrolled,
            enrolment_error=_boot_camp_enrolment_error,
        ),
    )

    if _wire_duty_scope_provider(runtime=runtime, config=config):
        logger.info("AD-508: DutyScopeProvider v1 wired during finalization")

    if _wire_chain_optimizer(runtime=runtime, config=config):
        logger.info("AD-659: ChainOptimizer v1 wired during finalization")

    if await _wire_optimization_counselor(runtime=runtime, config=config):
        logger.info("AD-659c: OptimizationCounselor v1 wired during finalization")

    if await _wire_edge_backfill(runtime=runtime, config=config):
        logger.info("AD-689: EdgeBackfillService v1 wired during finalization")

    if await _wire_relationship_inference(runtime=runtime, config=config):
        logger.info("AD-690: Dream Step 7i relationship inference v1 wired during finalization")

    if _wire_causal_reasoner(runtime=runtime, config=config):
        logger.info("AD-660: CausalReasoner v1 wired during finalization")

    if _wire_diagnostic_context(runtime=runtime, config=config):
        logger.info("AD-661: DiagnosticContextService v1 wired during finalization")

    if _wire_nl_graph_query(runtime=runtime, config=config):
        logger.info("AD-691: NLGraphQueryService v1 wired during finalization")

    if _wire_edge_classification(runtime=runtime, config=config):
        logger.info("AD-692: KnowledgeEdgeClassificationGate v1 wired during finalization")

    if _wire_clinical_telemetry(runtime=runtime, config=config):
        logger.info("AD-635: ClinicalTelemetryService v1 wired during finalization")

    if _wire_process_chain_registry(runtime=runtime, config=config):
        logger.info("AD-647b: ProcessChainRegistry v1 wired during finalization")

    if _wire_consultation_workspaces(runtime=runtime, config=config):
        logger.info("AD-594a: WorkspaceRegistry v1 wired during finalization")

    if _wire_consultation_delivery(runtime=runtime, config=config):
        logger.info("AD-594d: DeliveryPipeline v1 wired during finalization")

    if _wire_consultation_dispatch(runtime=runtime, config=config):
        logger.info("AD-594c: ParallelDispatcher v1 wired during finalization")

    if _wire_crew_session_service(runtime=runtime, config=config):
        logger.info("AD-1124: CrewSessionService wired during finalization")
        if await _wire_elastic_team_store(runtime=runtime):
            logger.info("AD-1286: ElasticTeamStore wired during finalization")

    if _wire_crew_orchestrator(runtime=runtime, config=config):
        logger.info("AD-867: CrewOrchestrator wired during finalization")

    if _wire_crew_session_delivery(runtime=runtime, config=config):
        logger.info("AD-1131: CrewSession delivery wired during finalization")

    if _wire_workspace_ontology(runtime=runtime, config=config):
        logger.info("AD-478: WorkspaceOntologyRegistry v1 wired during finalization")

    if _wire_gap_remediation_tracker(runtime=runtime, config=config):
        logger.info("AD-539c: GapRemediationTracker v1 wired during finalization")

    if _wire_gap_aggregator(runtime=runtime, config=config):
        logger.info("AD-539d: FleetGapAggregator v1 wired during finalization")

    if _wire_spc_calibration(runtime=runtime, config=config):
        logger.info("AD-522: SPCCalibrationStore v1 wired during finalization")

    # BF-246: Start periodic LLM health probe for recovery from extended outages
    # BF-254: hasattr() alone matches MagicMock auto-attributes; require the
    # attribute to be an actual coroutine function before awaiting it.
    llm_client = getattr(runtime, "llm_client", None)
    probe_fn = getattr(llm_client, "start_health_probe", None) if llm_client else None
    if probe_fn is not None and asyncio.iscoroutinefunction(probe_fn):
        probe_interval = getattr(config, "health_probe_interval_seconds", 30.0)
        emit_fn = getattr(runtime, "emit_event", None)
        await probe_fn(
            interval_seconds=probe_interval,
            emit_fn=emit_fn,
        )
        logger.info("BF-246: LLM health probe started (interval=%.0fs)", probe_interval)

    # --- AD-1393 S3a (#1973): the shadow attention policy, before the proactive loop's first cycle and the router ---
    # The loop's first cycle runs as soon as this function next awaits after its start(), so the proactive seam must
    # find runtime.crew_attention_shadow already set; the router below takes the same instance.
    _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
    # AD-1458 (#2316): here for the same reason: the loop's first cycle can already post a reply.
    _reply_currency = _wire_reply_check(runtime=runtime, config=config)
    # AD-1438 (#2311): built here for the same reason; the loop and the router below take the same instance.
    _ward_room_reads = _wire_ward_room_read_shadow(runtime=runtime, config=config)
    # AD-1457 (#2325): the writer that the runtime has since its journal is open (``publish_perception_receipts``). None
    # (the default setting) writes no receipt. The loop and the router below take the same one as the agents' cycles.
    from probos.cognitive.perception_receipts import perception_receipts_of

    _receipts = perception_receipts_of(runtime)

    # --- Proactive Cognitive Loop (Phase 28b) ---
    if config.proactive_cognitive.enabled and runtime.ward_room:
        from probos.conn import ConnManager
        from probos.watch_rotation import WatchManager, NightOrdersManager

        conn_manager = ConnManager()
        night_orders_mgr = NightOrdersManager()
        watch_manager = WatchManager(
            check_interval=30.0,
        )
        # Wire watch_manager early so _populate_watch_roster() can find it
        runtime.watch_manager = watch_manager
        # Populate roster from ontology
        if runtime.ontology:
            runtime._populate_watch_roster()
        await watch_manager.start()

        from probos.duty_schedule import DutySchedule
        from probos.proactive import ProactiveCognitiveLoop

        runtime.duty_schedule = DutySchedule(config.duty_schedule)

        proactive_loop = ProactiveCognitiveLoop(
            interval=config.proactive_cognitive.interval_seconds,
            cooldown=config.proactive_cognitive.cooldown_seconds,
            on_event=lambda evt: runtime.emit_event(evt.get("type", ""), evt.get("data", {})),
        )
        proactive_loop.set_runtime(runtime)
        proactive_loop.set_config(config.proactive_cognitive, cb_config=config.circuit_breaker, trait_config=config.trait_adaptive)
        # AD-635c: late-bind seam — attach the CircuitBreakerHistoryStore
        # (constructed by _wire_clinical_telemetry above) to the breaker
        # owned by the proactive loop. Either side missing — clinical
        # disabled, persistence disabled, or no pending store — is
        # silently fine; the breaker simply stays unattached and
        # query_circuit_breaker_history returns [] from an empty store.
        _clinical = getattr(runtime, "clinical_telemetry", None)
        if _clinical is not None:
            _pending_store = getattr(_clinical, "_pending_breaker_store", None)
            if _pending_store is not None:
                try:
                    proactive_loop.circuit_breaker.set_history_store(_pending_store)
                    logger.info(
                        "AD-635c: CircuitBreakerHistoryStore attached to "
                        "CognitiveCircuitBreaker via late-bind"
                    )
                except Exception:
                    logger.warning(
                        "AD-635c: failed to attach CircuitBreakerHistoryStore "
                        "to breaker via late-bind",
                        exc_info=True,
                    )
        if config.proactive_cognitive.duty_schedule.enabled:
            proactive_loop.set_duty_schedule(config.proactive_cognitive.duty_schedule)
        # AD-891: park the single public duty-schedule accessor on the runtime so
        # the ACM personnel lens reads the configured schedule without reaching
        # into proactive_loop._duty_tracker (Law of Demeter). None when disabled.
        runtime.duty_schedule_tracker = proactive_loop.duty_tracker
        # PATCH(AD-517): Wire knowledge store for cooldown persistence
        if runtime._knowledge_store:
            proactive_loop._knowledge_store = runtime._knowledge_store
            await proactive_loop.restore_cooldowns()
        # AD-567g: Wire orientation service into proactive loop
        if hasattr(runtime, '_orientation_service') and runtime._orientation_service:
            proactive_loop.set_orientation_service(runtime._orientation_service)
        # --- AD-493: Novelty Gate ---
        runtime._novelty_gate = None
        if config.novelty_gate.enabled:
            from probos.cognitive.novelty_gate import NoveltyGate
            _novelty_gate = NoveltyGate.from_config(config.novelty_gate)
            proactive_loop.set_novelty_gate(_novelty_gate)
            runtime._novelty_gate = _novelty_gate
            logger.info("AD-493: NoveltyGate enabled (threshold=%.2f, decay=%.1fh)",
                         config.novelty_gate.similarity_threshold,
                         config.novelty_gate.decay_hours)
        # AD-1228: attach standing interests before the loop starts (off: no side effect).
        await _wire_standing_interests(runtime=runtime, config=config, proactive_loop=proactive_loop)
        # AD-1426: the belief-revision shadow recorder; None while belief_revision.enabled is off. Read with a
        # default because finalize_startup also runs against test runtimes that are not ProbOSRuntime (as at :4702).
        proactive_loop.set_belief_shadow(getattr(runtime, "belief_shadow", None))
        # AD-1427 S2a (#2075): the holder of AD-554 divergences in working memory, attached before the loop starts;
        # None while belief_revision.open_conflicts_enabled is off.
        from probos.cognitive.divergence_conflicts import build_divergence_conflicts

        proactive_loop.set_divergence_conflicts(
            build_divergence_conflicts(config.belief_revision, registry=runtime.registry)
        )
        proactive_loop.set_ward_room_read_shadow(_ward_room_reads)  # AD-1438: None (the default setting) counts nothing
        # AD-1454 (#2325): None (the default setting) writes no receipt.
        proactive_loop.set_perception_receipts(_receipts)
        # BF-1174 (#2312): only "saved" reads from the saved position; it does not need the counter to be there.
        proactive_loop.set_read_from_saved_position(config.proactive_cognitive.ward_room_read_positions == "saved")
        proactive_loop.set_context_ages(config.proactive_cognitive.context_ages_enabled)  # AD-1444 (#2316)
        proactive_loop.set_vessel_clock(getattr(runtime, "vessel_clock", None))  # AD-1453 (#2316)
        await proactive_loop.start()
        logger.info("proactive-cognitive-loop started (interval=%ss)", config.proactive_cognitive.interval_seconds)

        # AD-595e: Wire qualification enforcement into proactive loop
        proactive_loop.set_qualification_config(config.qualification)
        if runtime.ontology and runtime.ontology.billet_registry:
            proactive_loop.set_billet_registry(runtime.ontology.billet_registry)

    # --- AD-558: Wire trust dampening dependencies ---
    if runtime.ontology:
        runtime.trust_network.set_department_lookup(
            lambda agent_id: runtime.ontology.get_agent_department(agent_id)
        )
    runtime.trust_network.set_event_callback(runtime.emit_event)

    # AD-676: Action Risk Tiers
    if config.risk_tiers.enabled:
        from probos.governance.risk_tiers import (
            ActionRiskRegistry,
            RiskPolicy,
            RiskTier,
            TIER_POLICIES,
        )

        policies = dict(TIER_POLICIES)
        if config.risk_tiers.elevated_min_trust != 0.0:
            policies[RiskTier.ELEVATED] = RiskPolicy(
                tier=RiskTier.ELEVATED,
                min_rank_ordinal=1,
                min_trust=config.risk_tiers.elevated_min_trust,
                description=TIER_POLICIES[RiskTier.ELEVATED].description,
            )
        if config.risk_tiers.critical_min_trust != 0.70:
            policies[RiskTier.CRITICAL] = RiskPolicy(
                tier=RiskTier.CRITICAL,
                min_rank_ordinal=2,
                min_trust=config.risk_tiers.critical_min_trust,
                description=TIER_POLICIES[RiskTier.CRITICAL].description,
            )
        risk_registry = ActionRiskRegistry(policies=policies)
        runtime._risk_registry = risk_registry
        logger.info(
            "AD-676: ActionRiskRegistry built, not invoked (%d actions): nothing calls check_authorization (BF-927, #1657)",
            len(risk_registry.list_actions()),
        )

    # AD-679: Selective Disclosure Routing
    from probos.mesh.disclosure import DisclosureRouter
    disclosure_router = DisclosureRouter()
    runtime._disclosure_router = disclosure_router
    logger.info("AD-679: DisclosureRouter built, not invoked: nothing calls filter_permitted; /system shows its clearance map only (BF-927, #1657)")

    # AD-439: Emergent Leadership Detector
    if config.emergent_leadership.enabled and runtime.ontology is not None:
        from probos.cognitive.emergent_leadership import EmergentLeadershipDetector
        detector = EmergentLeadershipDetector(
            ontology=runtime.ontology,
            hebbian=runtime.hebbian_router,
            registry=runtime.registry,
            emit_event=runtime.emit_event,
            min_weight=config.emergent_leadership.min_weight,
            min_ratio=config.emergent_leadership.min_ratio,
        )
        runtime.emergent_leadership_detector = detector
        logger.info("AD-439: EmergentLeadershipDetector wired")

    # AD-440: Chain of Command order manager
    if config.orders.enabled and runtime.ontology is not None:
        from probos.cognitive.orders import OrderManager
        order_manager = OrderManager(
            ontology=runtime.ontology,
            registry=runtime.registry,
            emit_event=runtime.emit_event,
            max_active_per_post=config.orders.max_active_per_post,
            default_ttl=config.orders.default_ttl_seconds,
        )
        runtime.order_manager = order_manager
        logger.info("AD-440: OrderManager wired (max_active=%d)", config.orders.max_active_per_post)

    # AD-451: Validation Framework
    if config.validation_framework.enabled:
        from probos.cognitive.validation_framework import ReconciliationEscalator
        runtime.reconciliation_escalator = ReconciliationEscalator(
            runtime=runtime,
            emit_event=runtime.emit_event,
            min_confidence_delta=config.validation_framework.min_confidence_delta,
            metadata_threshold=config.validation_framework.metadata_threshold,
        )
        logger.info("AD-451: ValidationFramework's ReconciliationEscalator built, not invoked: nothing calls reconcile (BF-927, #1657)")

    # AD-458 / AD-458b: Pre-flight validation runner (4 checks at default config)
    if config.pre_flight.enabled:
        from pathlib import Path
        from probos.cognitive.pre_flight import (
            LLMTierReachableCheck,
            PreFlightRunner,
            TargetFilesExistCheck,
            TargetFilesWritableCheck,
            TokenBudgetCheck,
        )
        # finalize.py is at src/probos/startup/finalize.py — four levels deep
        # from the repo root, so parents[3] resolves to the repo root:
        #   parents[0] = src/probos/startup/
        #   parents[1] = src/probos/
        #   parents[2] = src/
        #   parents[3] = repo root  <- target
        repo_root = Path(__file__).resolve().parents[3]
        runtime.pre_flight_runner = PreFlightRunner(
            checks=[
                TargetFilesExistCheck(repo_root=repo_root),
                TargetFilesWritableCheck(repo_root=repo_root),
            ],
        )
        # AD-458b: append LLM-tier and token-budget checks AFTER the cheap
        # filesystem checks. PreFlightRunner short-circuits on the first
        # blocking failure, so the cheapest checks run first.
        if config.pre_flight.llm_tier_check_enabled:
            runtime.pre_flight_runner.checks.append(
                LLMTierReachableCheck(
                    runtime=runtime,
                    required_tier=config.pre_flight.required_llm_tier,
                ),
            )
        if config.pre_flight.token_budget_check_enabled:
            runtime.pre_flight_runner.checks.append(
                TokenBudgetCheck(
                    runtime=runtime,
                    blocking=config.pre_flight.token_budget_blocking,
                ),
            )
        logger.info(
            "AD-458b: PreFlightRunner wired (%d checks)",
            len(runtime.pre_flight_runner.checks),
        )

    # AD-491: Infodynamic Telemetry probe
    if config.infodynamic.enabled:
        from probos.cognitive.infodynamic import InfodynamicProbe
        runtime.infodynamic_probe = InfodynamicProbe(
            runtime=runtime,
            emit_event=runtime.emit_event,
            event_window_seconds=config.infodynamic.event_window_seconds,
            trust_buckets=config.infodynamic.trust_buckets,
        )
        logger.info("AD-491: InfodynamicProbe wired")

    # AD-466: Engineering Infrastructure (BackupService + StorageBackend)
    if config.infrastructure.enabled:
        from probos.infrastructure import SQLiteStorageBackend
        runtime.storage_backend = SQLiteStorageBackend()
        _wire_backup_service(runtime=runtime, config=config)
        logger.info("AD-466: StorageBackend wired (sqlite)")

    # AD-459: Saucer separation -- graceful degradation
    # v1 always wires the manager (no enabled flag) so consumers can call
    # `runtime.degradation_manager.is_shed(name)` without a None check.
    # Default state is StressLevel.NORMAL (no shedding).
    from probos.degradation.manager import DegradationManager
    from probos.degradation.policy import SheddingPolicy
    from probos.degradation.registry import ServiceTierRegistry
    runtime.degradation_manager = DegradationManager(
        registry=ServiceTierRegistry(),
        policy=SheddingPolicy(),
        emit_event=runtime.emit_event,
    )
    logger.info("AD-459: DegradationManager wired (stress=normal)")

    # AD-459b: register active-shedding adopters when operator opts in.
    # Default `auto_pause_enabled=False` keeps the AD-459 v1 read-only
    # contract; flipping to True wires DreamScheduler + ProactiveCognitiveLoop
    # adopters whose `start`/`stop` methods are invoked on tier transitions.
    #
    # Source-attribute notes:
    #   * `runtime.dream_scheduler` is set during the dreaming phase (see
    #     runtime.py:1516) BEFORE `finalize_startup` is invoked, so the
    #     attribute is available here.
    #   * `proactive_loop` is the LOCAL variable bound at line ~863 / ~985
    #     of this same function. `runtime.proactive_loop` is NOT yet
    #     assigned at this point — that happens after finalize_startup
    #     returns (runtime.py:1704). Use the local binding.
    if config.degradation.auto_pause_enabled:
        from probos.degradation.subsystem import LifecycleAdapter
        adopters_registered: list[str] = []
        if runtime.dream_scheduler is not None:
            runtime.degradation_manager.register_subsystem(
                "dream_scheduler",
                LifecycleAdapter(
                    "dream_scheduler",
                    on_pause=runtime.dream_scheduler.stop,
                    on_resume=runtime.dream_scheduler.start,
                ),
            )
            adopters_registered.append("dream_scheduler")
        if proactive_loop is not None:
            runtime.degradation_manager.register_subsystem(
                "proactive_loop",
                LifecycleAdapter(
                    "proactive_loop",
                    on_pause=proactive_loop.stop,
                    on_resume=proactive_loop.start,
                ),
            )
            adopters_registered.append("proactive_loop")
        logger.info(
            "AD-459b: active shedding enabled; adopters=%s",
            adopters_registered,
        )

    # AD-468: Runtime Configuration Service
    if config.runtime_overrides.enabled:
        from probos.runtime_config_service import RuntimeConfigService
        store_path = runtime.data_dir / config.runtime_overrides.store_filename
        rcs = RuntimeConfigService(
            store_path=store_path,
            emit_event=runtime.emit_event,
        )
        runtime.runtime_config_service = rcs
        if runtime.proactive_loop is not None:
            if (val := rcs.get("proactive.interval")) is not None:
                try:
                    runtime.proactive_loop.set_cycle_interval(float(val))
                except Exception:
                    logger.warning(
                        "AD-468: failed to apply proactive.interval override",
                        exc_info=True,
                    )
            if (val := rcs.get("proactive.cooldown")) is not None:
                try:
                    runtime.proactive_loop.set_cooldown(float(val))
                except Exception:
                    logger.warning(
                        "AD-468: failed to apply proactive.cooldown override",
                        exc_info=True,
                    )
        logger.info(
            "AD-468: RuntimeConfigService wired (%d overrides loaded)",
            len(rcs.all()),
        )

    # AD-455: Security Team
    if config.security.enabled:
        from probos.security.threat_detector import ThreatDetector
        from probos.security.trust_integrity import TrustIntegrityMonitor
        from probos.security.input_validator import InputValidator
        from probos.security.red_team_lead import RedTeamLead

        threat_detector = ThreatDetector(emit_event=runtime.emit_event)
        trust_integrity = TrustIntegrityMonitor(
            trust_network=runtime.trust_network,
            event_log=runtime.event_log,
            emit_event=runtime.emit_event,
            burst_window_seconds=config.security.burst_window_seconds,
            burst_threshold=config.security.burst_threshold,
        )
        input_validator = InputValidator(
            threat_detector=threat_detector,
            emit_event=runtime.emit_event,
            max_payload_bytes=config.security.max_payload_bytes,
            rate_window_seconds=config.security.rate_window_seconds,
            rate_max_requests=config.security.rate_max_requests,
            max_threat_severity=config.security.max_threat_severity,
        )
        red_team_lead = RedTeamLead(
            runtime=runtime,
            emit_event=runtime.emit_event,
            campaign_interval_seconds=config.security.campaign_interval_seconds,
        )
        runtime.threat_detector = threat_detector
        runtime.trust_integrity_monitor = trust_integrity
        runtime.input_validator = input_validator
        runtime.red_team_lead = red_team_lead
        await red_team_lead.start()
        logger.info("AD-455: RedTeamLead running (red-team pool health every %.0fs)", config.security.campaign_interval_seconds)
        logger.info(
            "AD-455: InputValidator, ThreatDetector and TrustIntegrityMonitor built, not invoked: "
            "nothing screens inbound input or analyzes trust integrity (BF-927, #1657)"
        )

    # AD-456: Security Infrastructure
    # Reconfigure existing CredentialStore (AD-395) with AD-456 rotation extension
    credential_store = getattr(runtime, "credential_store", None)
    if credential_store is not None and config.security_infra.secrets_persistence_enabled:
        try:
            credential_store._store_path = (
                runtime.data_dir / config.security_infra.secrets_store_filename
            )
            credential_store._emit_event = runtime.emit_event
            logger.info(
                "AD-456: CredentialStore extended with secrets store (path=%s)",
                credential_store._store_path,
            )
        except Exception:
            logger.warning(
                "AD-456: CredentialStore secrets-store extension failed",
                exc_info=True,
            )

    # AD-456c: Per-tier credential lookup gate. Default False preserves
    # AD-456 ungated-lookup behavior; Captain flips at upgrade time after
    # reviewing per-spec min_tier coverage AND caller-side tier= argument
    # propagation (AD-456c-2).
    if (
        credential_store is not None
        and config.security_infra.credential_tier_enforcement
    ):
        credential_store.set_tier_enforcement(True)
        logger.info("AD-456c: CredentialStore per-tier gate enabled")

    if config.security_infra.egress_enabled:
        _wire_egress_policy(runtime=runtime, config=config)
    else:
        runtime.egress_policy = None

    if config.security_infra.audit_enabled:
        from probos.security.audit import AuditLog
        runtime.audit_log = AuditLog(
            emit_event=runtime.emit_event,
            max_entries=config.security_infra.audit_max_entries,
            write_queue_maxsize=config.security_infra.audit_write_queue_maxsize,
            write_max_retries=config.security_infra.audit_write_max_retries,
            spill_maxsize=config.security_infra.audit_spill_maxsize,
        )
        logger.info("AD-456: AuditLog wired (in-memory hash chain)")
    else:
        runtime.audit_log = None

    # AD-456d: AuditLog SQLite persistence. Whole block is try/except —
    # boot continues with runtime.audit_log_persistence=None on any
    # failure (mirrors AD-456 CredentialStore extension shape).
    runtime.audit_log_persistence = None
    if (
        runtime.audit_log is not None
        and config.security_infra.audit_persistence_enabled
    ):
        try:
            from probos.security.audit import AuditLogPersistence
            from probos.storage.sqlite_factory import SQLiteConnectionFactory
            persistence = AuditLogPersistence(
                db_path=str(
                    runtime.data_dir / config.security_infra.audit_persistence_filename
                ),
                connection_factory=SQLiteConnectionFactory(),
                emit_event=runtime.emit_event,
            )
            await persistence.start()
            # AD-1278: bounded, or the rehydrate rebuilds the unbounded list the
            # cap exists to prevent.
            loaded = await persistence.load_entries(
                limit=config.security_infra.audit_max_entries,
            )
            if loaded:
                # AD-1278: anchor BEFORE verifying. A bounded load legitimately
                # does not start at genesis, and an unanchored walk would report
                # a merely-full log as tampered on every boot.
                watermark = await persistence.watermark_before(loaded[0].sequence)
                if watermark is not None:
                    runtime.audit_log.mark_truncated(*watermark)
                runtime.audit_log.entries.extend(loaded)
                runtime.audit_log.mark_persisted_through(loaded[-1].sequence)
                if not runtime.audit_log.verify_chain():
                    logger.warning(
                        "AD-456d: AuditLog chain verification FAILED on "
                        "rehydrate (tamper or corruption suspected; "
                        "AD-456d-3 will add Captain alert path)"
                    )
            runtime.audit_log.attach_persistence(persistence)
            runtime.audit_log_persistence = persistence
            logger.info(
                "AD-456d: AuditLog persistence wired (db=%s, rehydrated=%d)",
                persistence._db_path, len(loaded),
            )
        except Exception:
            logger.warning(
                "AD-456d: AuditLog persistence wiring failed (boot continues "
                "with in-memory-only audit chain)",
                exc_info=True,
            )
            runtime.audit_log_persistence = None

    _record_must_know_list(runtime=runtime, config=config)  # AD-1442 (#2336): after the earlier entries are loaded

    # AD-456b: Runtime Sandboxing
    if config.security_infra.sandbox_enabled:
        from probos.security.runtime_sandbox import RuntimeSandbox, SandboxLimits
        runtime.runtime_sandbox = RuntimeSandbox(
            default_limits=SandboxLimits(
                wall_timeout_seconds=config.security_infra.sandbox_default_wall_timeout_seconds,
                memory_peak_mb=config.security_infra.sandbox_default_memory_peak_mb,
            ),
            emit_event=runtime.emit_event,
        )
        logger.info(
            "AD-456b: RuntimeSandbox wired (wall=%.1fs, mem_peak=%.0fMB)",
            config.security_infra.sandbox_default_wall_timeout_seconds,
            config.security_infra.sandbox_default_memory_peak_mb,
        )
    else:
        runtime.runtime_sandbox = None

    # AD-456b: HttpFetchAgent egress active enforcement (gated on
    # egress_active_enforcement; v1 default False preserves AD-456
    # consultation-only behavior). When False, _egress_policy stays None
    # and HttpFetchAgent._validate_url skips the consultation block.
    if (
        config.security_infra.egress_active_enforcement
        and runtime.egress_policy is not None
    ):
        from probos.agents.http_fetch import HttpFetchAgent
        HttpFetchAgent.set_egress_policy(runtime.egress_policy)
        logger.info("AD-456b: HttpFetchAgent egress active enforcement enabled")

    # AD-528: Ground-Truth Task Verification (v1: read-only scoring + emit).
    # AD-528b: optional active-rejection gate (default disabled).
    # AD-528c: optional trust-network feedback listener (default disabled).
    if config.ground_truth.enabled:
        from probos.cognitive.ground_truth import (
            GroundTruthVerifier,
            VerificationEpisodeWriter,
        )
        runtime.ground_truth_verifier = GroundTruthVerifier(
            runtime=runtime,
            emit_event=runtime.emit_event,
            threshold=config.ground_truth.threshold,
            event_window_seconds=config.ground_truth.event_window_seconds,
        )
        if config.ground_truth.write_episode:
            runtime.verification_episode_writer = VerificationEpisodeWriter(
                runtime=runtime,
            )
        else:
            runtime.verification_episode_writer = None
        # AD-528b: rejection gate wraps the verifier when the transitional
        # flag is set. Caller integration (consult gate before allowing
        # `→ done` transitions) is deferred to AD-528b-2; v1 ships the
        # layer + finalize wiring + tests with no production callers.
        if (
            config.ground_truth.active_rejection_enabled
            and runtime.ground_truth_verifier is not None
        ):
            from probos.cognitive.ground_truth import GroundTruthRejectionGate
            runtime.ground_truth_rejection_gate = GroundTruthRejectionGate(
                verifier=runtime.ground_truth_verifier,
                runtime=runtime,
                emit_event=runtime.emit_event,
                metadata_key=config.ground_truth.quarantine_metadata_key,
            )
            logger.info(
                "AD-528b: GroundTruthRejectionGate built, not invoked (metadata_key=%s): its caller is AD-528b-2 (BF-927, #1657)",
                config.ground_truth.quarantine_metadata_key,
            )
        else:
            runtime.ground_truth_rejection_gate = None
        # AD-528c: trust-network feedback listener subscribes to
        # VERIFICATION_PASSED + VERIFICATION_FAILED and calls
        # runtime.trust_network.record_outcome(...). Default disabled per
        # Convention #14 + #3; AD-528c-1 flips default True after fleet
        # rehearsal. v1 has zero coupling to the rejection gate -- the
        # listener consumes existing AD-528 events directly.
        if (
            config.ground_truth.trust_feedback_enabled
            and runtime.trust_network is not None
        ):
            from probos.cognitive.ground_truth import GroundTruthTrustFeedback
            from probos.events import EventType
            feedback = GroundTruthTrustFeedback(
                runtime=runtime,
                success_weight=config.ground_truth.trust_feedback_success_weight,
                failure_weight=config.ground_truth.trust_feedback_failure_weight,
            )
            runtime.add_event_listener(
                feedback.on_event,
                event_types=[
                    EventType.VERIFICATION_PASSED.value,
                    EventType.VERIFICATION_FAILED.value,
                ],
            )
            runtime.ground_truth_trust_feedback = feedback
            logger.info(
                "AD-528c: GroundTruthTrustFeedback wired (success_weight=%.2f, failure_weight=%.2f)",
                config.ground_truth.trust_feedback_success_weight,
                config.ground_truth.trust_feedback_failure_weight,
            )
        else:
            runtime.ground_truth_trust_feedback = None
        logger.info(
            "AD-528: GroundTruthVerifier built, not invoked (threshold=%.2f, window=%.0fs): only the uncalled rejection gate calls verify (BF-927, #1657)",
            config.ground_truth.threshold,
            config.ground_truth.event_window_seconds,
        )
    else:
        runtime.ground_truth_verifier = None
        runtime.verification_episode_writer = None
        runtime.ground_truth_rejection_gate = None
        runtime.ground_truth_trust_feedback = None

    # AD-463: Model Diversity & Neural Routing (v1 foundation). BF-886 seeds it
    # from the configured tier models and hands it the configured cost ceiling.
    _wire_model_routing(runtime=runtime, config=config)

    # AD-475: Captain's Ready Room (Idea Capture + Session Manager)
    if config.ready_room.enabled:
        from probos.cognitive.ready_room import (
            IdeaCaptureStore,
            ReadyRoomSessionManager,
        )
        idea_path = runtime.data_dir / config.ready_room.idea_store_filename
        # AD-475 rev: parent dirs auto-created by IdeaCaptureStore._save() at
        # first write (mkdir(parents=True, exist_ok=True)). No explicit
        # mkdir at startup -- keeps the wiring side-effect free.
        runtime.idea_capture_store = IdeaCaptureStore(
            store_path=idea_path,
            emit_event=runtime.emit_event,
        )
        runtime.ready_room_session_manager = ReadyRoomSessionManager(
            runtime=runtime,
            emit_event=runtime.emit_event,
            wardroom_channel_id=config.ready_room.wardroom_channel_id,
        )
        logger.info(
            "AD-475: Ready Room wired (idea store=%s, channel=%s)",
            idea_path, config.ready_room.wardroom_channel_id,
        )
    else:
        runtime.idea_capture_store = None
        runtime.ready_room_session_manager = None

    # AD-538b: Dream manifest (skip-already-processed marker; survives restart)
    try:
        from probos.cognitive.dream_manifest import DreamManifest
        runtime.dream_manifest = DreamManifest(
            store_path=runtime.data_dir / "dream_manifest.json",
        )
        # Late-bind the manifest into the dreaming engine if it's already wired
        _de = getattr(runtime, "dreaming_engine", None)
        if _de is not None:
            try:
                _de._manifest = runtime.dream_manifest
            except Exception:
                logger.warning(
                    "AD-538b: failed to bind manifest to dreaming engine",
                    exc_info=True,
                )
    except Exception:
        logger.warning("AD-538b: DreamManifest wiring failed", exc_info=True)
        runtime.dream_manifest = None

    # AD-572b: Captain engagement provider (proactive context signals)
    try:
        from probos.cognitive.captain_engagement import CaptainEngagementProvider
        runtime.captain_engagement_provider = CaptainEngagementProvider(
            runtime=runtime,
            emit_event=runtime.emit_event,
        )
    except Exception:
        logger.warning(
            "AD-572b: CaptainEngagementProvider wiring failed", exc_info=True,
        )
        runtime.captain_engagement_provider = None

    # AD-469: EPS - Compute/Token Distribution (v1 foundation)
    if config.eps.enabled:
        from probos.cognitive.eps import (
            CapacityTracker,
            DepartmentBudget,
            DepartmentBudgetTable,
            EPSCoordinator,
        )
        capacity = CapacityTracker(
            runtime=runtime,
            window_seconds=config.eps.window_seconds,
        )
        budgets = DepartmentBudgetTable(
            departments=[
                DepartmentBudget(
                    name=d.name, percent=d.percent, priority=d.priority,
                )
                for d in config.eps.departments
            ],
        )
        runtime.eps_coordinator = EPSCoordinator(
            capacity_tracker=capacity,
            budget_table=budgets,
            emit_event=runtime.emit_event,
            over_budget_threshold=config.eps.over_budget_threshold,
        )
        logger.info(
            "AD-469: EPSCoordinator wired (%d departments, window=%.0fs)",
            len(config.eps.departments),
            config.eps.window_seconds,
        )
    else:
        runtime.eps_coordinator = None

    # AD-449: MCP Bridge (v1 OSS infrastructure)
    # AD-1014: stdio/subprocess transport (default-OFF; gated by command
    # allowlist + consent). The consent adapter is defined here so the bridge
    # stays decoupled from HookBus — HookEvent is imported in finalize, not the
    # bridge.
    if config.mcp.enabled:
        from probos.integrations.mcp_bridge import MCPBridge
        from probos.hooks.bus import HookEvent

        async def _mcp_consent(ctx: dict[str, Any]) -> bool:
            hb = getattr(runtime, "hook_bus", None)
            if hb is None:
                return True  # no bus -> allowlist is the guard (stdio already opt-in)
            decision = await hb.fire(HookEvent.PRE_TOOL_USE, ctx)
            return decision.allowed  # fail-safe: refuse on ASK or DENY (no approval loop yet)

        runtime.mcp_bridge = MCPBridge(
            egress_policy=getattr(runtime, "egress_policy", None),
            emit_event=runtime.emit_event,
            request_timeout=config.mcp.request_timeout_seconds,
            stdio_enabled=config.mcp.stdio_enabled,
            command_allowlist=config.mcp.command_allowlist,
            consent_fn=_mcp_consent,
        )
        for srv in config.mcp.servers:
            runtime.mcp_bridge.register_server(srv.url, headers=dict(srv.headers))
        # AD-1014: inert by default (stdio_enabled=False) and inert with the
        # default empty servers list -> byte-identical boot.
        if config.mcp.stdio_enabled:
            for srv in config.mcp.servers:
                if srv.type == "stdio":
                    await runtime.mcp_bridge.register_stdio_server(
                        name=srv.command,
                        command=srv.command,
                        args=srv.args,
                        env=srv.env,
                        cwd=srv.cwd,
                        timeout=srv.timeout_seconds,
                    )
        # AD-1015: runtime-mutable MCP server management store (default-OFF gate
        # config.mcp.management_enabled). Config servers register FIRST (above);
        # stored rows register SECOND so config wins — the bridge returns False on
        # a duplicate key, so the seed loop never double-registers. A fresh DB has
        # an empty cache -> the seed loop is a no-op -> byte-identical boot.
        #
        # BF-756: built under EITHER flag. All three stores are the READ side --
        # the workbench resolves every discovery and authorization decision
        # against them -- while the CRUD API is the write side, and each of its
        # handlers gates itself on management_enabled before touching a store.
        # Widening this therefore cannot open the mutation API. Without it,
        # agent_tools_enabled alone built a workbench with server_store=None,
        # which discovers nothing.
        if config.mcp.management_enabled or config.mcp.agent_tools_enabled:
            from probos.integrations.mcp_bridge.registration import register_record
            from probos.integrations.mcp_bridge.store import McpServerStore

            mcp_server_store = McpServerStore(
                db_path=str(runtime.data_dir / "mcp_servers.db")
            )
            await mcp_server_store.start()
            runtime.mcp_server_store = mcp_server_store
            # BF-750: seed config-declared servers INTO the store before reading
            # it back. Until this existed both arrows pointed at the bridge
            # (config -> bridge above, store -> bridge below) and nothing ever
            # wrote config -> store. But the bridge is not what agents read:
            # MCPWorkbench.find_mcp_tool / preload_open_tools /
            # enabled_server_names all iterate the STORE. So a server an
            # operator declared in system.yaml was registered, reachable by
            # direct bridge call, and invisible to every agent on the ship --
            # which is why a counselor asked a documentation question drove four
            # Chromium instances past a connected learn.microsoft.com server.
            await _seed_config_mcp_servers(config, mcp_server_store)
            # BF-745: through the shared registrar, which resolves the record's
            # credentials out of the vault. This loop used to pass
            # ``dict(rec.headers)`` verbatim while the HXI enable path resolved
            # auth -- so an authenticated server worked when you enabled it and
            # was silently unauthenticated after every restart.
            for rec in mcp_server_store.list_sync():
                if not rec.enabled:
                    continue
                await register_record(runtime, rec)
            _warn_on_mcp_egress_mismatch(
                config, mcp_server_store, getattr(runtime, "egress_policy", None)
            )
            # AD-1019b: department-tier grant store (the "department locker" of
            # the three-tier authorization model) + per-tool risk override store.
            from probos.integrations.mcp_bridge.department_grants import (
                DepartmentToolGrantStore,
            )
            from probos.integrations.mcp_bridge.risk import McpToolRiskStore

            dept_grant_store = DepartmentToolGrantStore(
                db_path=str(runtime.data_dir / "department_tool_grants.db")
            )
            await dept_grant_store.start()
            runtime.department_tool_grant_store = dept_grant_store

            risk_store = McpToolRiskStore(
                db_path=str(runtime.data_dir / "mcp_tool_risk.db")
            )
            await risk_store.start()
            runtime.mcp_tool_risk_store = risk_store
        else:
            runtime.mcp_server_store = None
            runtime.department_tool_grant_store = None
            runtime.mcp_tool_risk_store = None
        # AD-1019c: agent-callable MCP tools — the workbench (lazy adapters +
        # find_mcp_tool), the consensus proposer pool (the mcp_invoke voter
        # population, DD-1 option A), and the idle-TTL reaper. Independently
        # default-OFF (config.mcp.agent_tools_enabled) ⇒ byte-identical to
        # AD-1019b: no pool, no adapters, no reaper.
        if config.mcp.agent_tools_enabled and runtime.tool_registry is not None:
            from probos.agents.mcp_consensus_proposer import McpConsensusProposer
            from probos.cognitive.mcp_workbench import MCPWorkbench
            from probos.integrations.mcp_bridge.reaper import McpWorkbenchReaper

            # The mcp_invoke voter population (propose-only; never executes).
            # Sized to the default QuorumPolicy.min_votes so a CONSENSUS-tier
            # invoke can reach quorum.
            runtime.spawner.register_template(
                "mcp_consensus_proposer", McpConsensusProposer
            )
            await runtime.create_pool(
                "mcp_consensus", "mcp_consensus_proposer", target_size=3
            )

            workbench = MCPWorkbench(
                tool_registry=runtime.tool_registry,
                bridge=runtime.mcp_bridge,
                consensus_invoke=runtime.submit_mcp_invoke_with_consensus,
                episode_writer=runtime._store_mcp_invoke_episode,
                server_store=runtime.mcp_server_store,
                perm_store=runtime.tool_permission_store,
                dept_grant_store=runtime.department_tool_grant_store,
                risk_store=runtime.mcp_tool_risk_store,
                ontology=runtime.ontology,
                agent_registry=runtime.registry,
            )
            workbench.register_search_tool()
            runtime.mcp_workbench = workbench

            reaper = McpWorkbenchReaper(
                workbench,
                idle_ttl_seconds=config.mcp.agent_tool_idle_ttl_seconds,
                interval_seconds=config.mcp.agent_tool_reaper_interval_seconds,
            )
            await reaper.start()
            runtime.mcp_workbench_reaper = reaper
            logger.info(
                "AD-1019c: MCP workbench wired (idle_ttl=%ds, reaper_interval=%ds)",
                int(config.mcp.agent_tool_idle_ttl_seconds),
                int(config.mcp.agent_tool_reaper_interval_seconds),
            )
        else:
            runtime.mcp_workbench = None
            runtime.mcp_workbench_reaper = None
        logger.info(
            "AD-449: MCPBridge wired (%d server(s) preregistered)",
            len(config.mcp.servers),
        )
    else:
        runtime.mcp_bridge = None
        runtime.mcp_server_store = None
        runtime.department_tool_grant_store = None
        runtime.mcp_tool_risk_store = None
        runtime.mcp_workbench = None
        runtime.mcp_workbench_reaper = None

    # AD-701: Visiting Officer registry (formal external-participant registration).
    # Sourced from VesselIdentity (ontology) since runtime does not expose
    # instance_id / vessel_name / version directly. Default-False per
    # convention #14; opt-in via config.visiting_officers.enabled.
    from probos.config import VisitingOfficersConfig as _VOConfig
    vo_cfg = getattr(config, "visiting_officers", None)
    if (
        isinstance(vo_cfg, _VOConfig)
        and vo_cfg.enabled
        and getattr(runtime, "identity_registry", None) is not None
    ):
        from probos.visiting_officers import VisitingOfficerRegistry
        ontology = getattr(runtime, "ontology", None)
        if ontology is not None:
            try:
                vi = ontology.get_vessel_identity()
                instance_id = vi.instance_id
                vessel_name = vi.name
                baseline_version = vi.version or config.system.version
            except Exception:
                logger.warning(
                    "AD-701: vessel-identity lookup failed; falling back to config.system.version",
                    exc_info=True,
                )
                instance_id = ""
                vessel_name = "ProbOS"
                baseline_version = config.system.version
        else:
            instance_id = ""
            vessel_name = "ProbOS"
            baseline_version = config.system.version
        emit_fn = getattr(runtime, "emit_event", None)
        runtime.visiting_officers = VisitingOfficerRegistry(
            identity_registry=runtime.identity_registry,
            instance_id=instance_id,
            vessel_name=vessel_name,
            baseline_version=baseline_version,
            emit_event=emit_fn,
            session_ttl_seconds=vo_cfg.session_ttl_seconds,
            sweep_interval_seconds=vo_cfg.sweep_interval_seconds,
        )
        await runtime.visiting_officers.start()
        if runtime.ward_room is not None:  # BF-903 (#1581): the Ward Room checks visiting officers against this registry
            runtime.ward_room.attach_visiting_officers(runtime.visiting_officers)
        logger.info(
            "AD-701: VisitingOfficerRegistry wired (ttl=%.0fs, sweep=%.0fs)",
            vo_cfg.session_ttl_seconds,
            vo_cfg.sweep_interval_seconds,
        )
    else:
        runtime.visiting_officers = None

    # AD-707: Workflow Cron Trigger scheduler
    from probos.config import WorkflowCronTriggerConfig as _WFCConfig
    wfc_cfg = getattr(config, "workflow_cron", None)
    if isinstance(wfc_cfg, _WFCConfig) and wfc_cfg.enabled:
        from probos.cognitive.workflow_cron import WorkflowCronScheduler

        runtime.workflow_cron = WorkflowCronScheduler(
            process_nl_fn=runtime.process_natural_language,
            db_path=wfc_cfg.db_path or None,
            tick_interval_seconds=wfc_cfg.tick_interval_seconds,
        )
        await runtime.workflow_cron.start()
        for entry in wfc_cfg.initial_triggers:
            try:
                await runtime.workflow_cron.register(
                    entry["user_input"], entry["cron_expr"],
                )
            except Exception:
                logger.warning(
                    "AD-707: initial trigger failed to register: %s",
                    entry,
                    exc_info=True,
                )
        logger.info(
            "AD-707: WorkflowCronScheduler wired (%d initial trigger(s); db=%s)",
            len(wfc_cfg.initial_triggers),
            wfc_cfg.db_path or "<in-memory>",
        )
    else:
        runtime.workflow_cron = None

    # Memvid pattern 1: QueryPlanner for relational query routing.
    from probos.config import QueryPlannerConfig as _QPConfig
    qp_cfg = getattr(config, "query_planner", None)
    if isinstance(qp_cfg, _QPConfig) and qp_cfg.enabled:
        from probos.cognitive.query_planner import QueryPlanner

        runtime.query_planner = QueryPlanner()
        logger.info("Memvid pattern 1: QueryPlanner wired (relational query routing)")
    else:
        runtime.query_planner = None

    # AD-480: inbound MCP / A2A servers (default-False — opt-in).
    if config.federation.mcp_server.enabled:
        try:
            from probos.federation.mcp_server import FederationMCPServer
            runtime.federation_mcp_server = FederationMCPServer(
                runtime=runtime, config=config.federation.mcp_server,
                collect_intent_descriptors_fn=runtime._collect_intent_descriptors,
            )
            await runtime.federation_mcp_server.start()
            logger.info(
                "AD-480a: MCP server started on %s:%d",
                config.federation.mcp_server.bind_host,
                config.federation.mcp_server.bind_port,
            )
        except Exception as exc:
            logger.warning("AD-480a: MCP server start failed: %s", exc)
            runtime.federation_mcp_server = None
    if config.federation.a2a.enabled:
        try:
            from probos.federation.a2a.server import FederationA2AServer
            runtime.federation_a2a_server = FederationA2AServer(
                runtime=runtime, config=config.federation.a2a,
                collect_intent_descriptors_fn=runtime._collect_intent_descriptors,
                peer_admission_enabled=config.federation.peer_admission_enabled,  # AD-1198 armed A2A callers are principals
                peer_requests=runtime.federation_peer_requests,  # AD-1198 signed A2A requests from pinned peers
            )
            await runtime.federation_a2a_server.start()
            logger.info(
                "AD-480d: A2A server started on %s:%d",
                config.federation.a2a.bind_host,
                config.federation.a2a.bind_port,
            )
        except Exception as exc:
            logger.warning("AD-480d: A2A server start failed: %s", exc)
            runtime.federation_a2a_server = None

    # AD-641a: Observability Bridge
    ob_cfg = getattr(getattr(runtime, "config", None), "observability_bridge", None)
    if ob_cfg is not None and ob_cfg.enabled:
        from probos.cognitive.observability import ObservabilityBridge
        runtime.observability_bridge = ObservabilityBridge(
            runtime=runtime,
            ward_room=getattr(runtime, "ward_room", None),
            emit_event=runtime.emit_event,
            publish_interval_seconds=ob_cfg.publish_interval_seconds,
            system_channel=ob_cfg.system_channel,
        )
        # Hold the start task on runtime so it isn't garbage-collected.
        # Public attribute (Wave 5 convention #1) -- consumer-facing for tests
        # that need to await startup completion.
        runtime.observability_bridge_start_task = asyncio.create_task(
            runtime.observability_bridge.start(),
            name="observability_bridge_start",
        )
        logger.info("AD-641a: ObservabilityBridge wired (channel=%s, interval=%.0fs)",
                    ob_cfg.system_channel, ob_cfg.publish_interval_seconds)
    else:
        runtime.observability_bridge = None

    # AD-695: Threshold Alert Service — replaces AD-641a continuous posting
    ta_cfg = getattr(getattr(runtime, "config", None), "threshold_alerts", None)
    if ta_cfg is not None and ta_cfg.enabled:
        from probos.cognitive.threshold_alerts import ThresholdAlertService
        runtime.threshold_alerts = ThresholdAlertService(
            runtime,
            pool_saturation_floor=ta_cfg.pool_saturation_floor,
            degradation_min_severity=ta_cfg.degradation_min_severity,
            attention_queue_depth=ta_cfg.attention_queue_depth,
            dedup_window_seconds=ta_cfg.dedup_window_seconds,
        )
        logger.info(
            "AD-695: ThresholdAlertService wired "
            "(pool>=%.0f%%, degradation>=%s, attention>=%d, dedup=%.0fs)",
            ta_cfg.pool_saturation_floor * 100,
            ta_cfg.degradation_min_severity,
            ta_cfg.attention_queue_depth,
            ta_cfg.dedup_window_seconds,
        )
    else:
        runtime.threshold_alerts = None

    # AD-695: Stitch Tier 7 health provider onto Oracle. ``runtime`` itself
    # satisfies the duck-typed contract (spawner / attention / degradation_manager
    # / observability_bridge). Done here in finalize because OracleService is
    # built in the cognitive phase BEFORE attention / spawner / degradation_manager
    # are fully populated, so late-bind is required.
    oracle_for_health = getattr(runtime, "_oracle_service", None) or getattr(runtime, "oracle", None)
    if oracle_for_health is not None:
        try:
            oracle_for_health.attach_health_provider(runtime)
        except Exception:
            logger.warning(
                "AD-695: failed to attach health provider to OracleService; "
                "Tier 7 health queries will return [] until restart",
                exc_info=True,
            )

    # AD-641b: Ward Room Hebbian Router (router only; listener deferred to AD-641b-iv)
    wr_heb_cfg = getattr(getattr(runtime, "config", None), "ward_room_hebbian", None)
    if wr_heb_cfg is not None and wr_heb_cfg.enabled:
        from probos.cognitive.ward_room_hebbian import WardRoomHebbianRouter
        runtime.ward_room_hebbian_router = WardRoomHebbianRouter(
            emit_event=runtime.emit_event,
            learning_rate=wr_heb_cfg.learning_rate,
            decay_factor=wr_heb_cfg.decay_factor,
        )
        logger.info("AD-641b: WardRoomHebbianRouter wired (lr=%.2f, decay=%.2f)",
                    wr_heb_cfg.learning_rate, wr_heb_cfg.decay_factor)
    else:
        runtime.ward_room_hebbian_router = None

    # AD-641f: Engineering Sensor Service
    es_cfg = getattr(getattr(runtime, "config", None), "engineering_sensors", None)
    if es_cfg is not None and es_cfg.enabled:
        from probos.cognitive.engineering_sensors import EngineeringSensorService
        runtime.engineering_sensor_service = EngineeringSensorService(
            runtime=runtime,
            emit_event=runtime.emit_event,
            report_interval_seconds=es_cfg.report_interval_seconds,
        )
        if es_cfg.auto_start_periodic_report:
            # Hold the start task on runtime so it isn't garbage-collected.
            # Public attribute (Wave 5 convention #1) -- consumer-facing for tests
            # that need to await startup completion.
            runtime.engineering_sensor_start_task = asyncio.create_task(
                runtime.engineering_sensor_service.start(),
                name="engineering_sensor_start",
            )
        logger.info("AD-641f: EngineeringSensorService wired (interval=%.0fs, auto_start=%s)",
                    es_cfg.report_interval_seconds, es_cfg.auto_start_periodic_report)
    else:
        runtime.engineering_sensor_service = None

    # AD-641e: LearnedShortcut Registry
    ls_cfg = getattr(getattr(runtime, "config", None), "learned_shortcuts", None)
    if ls_cfg is not None and ls_cfg.enabled:
        from probos.cognitive.learned_shortcuts import (
            LearnedShortcutRegistry,
            WorkflowCacheBackend,
        )
        runtime.learned_shortcut_registry = LearnedShortcutRegistry(
            emit_event=runtime.emit_event,
        )
        if ls_cfg.register_workflow_cache:
            wf = getattr(runtime, "workflow_cache", None)
            if wf is not None:
                runtime.learned_shortcut_registry.register(
                    WorkflowCacheBackend(workflow_cache=wf),
                )
        logger.info("AD-641e: LearnedShortcutRegistry wired (kinds=%s)",
                    runtime.learned_shortcut_registry.kinds)
    else:
        runtime.learned_shortcut_registry = None

    # AD-641c: Thread Priority Service
    tp_cfg = getattr(getattr(runtime, "config", None), "thread_priority", None)
    if tp_cfg is not None and tp_cfg.enabled:
        from probos.cognitive.thread_priority import (
            ThreadPriorityScorer,
            ThreadPriorityService,
        )
        runtime.thread_priority_service = ThreadPriorityService(
            runtime=runtime,
            scorer=ThreadPriorityScorer(
                weight_captain=tp_cfg.weight_captain,
                weight_unresolved=tp_cfg.weight_unresolved,
                weight_cross_department=tp_cfg.weight_cross_department,
                weight_recency=tp_cfg.weight_recency,
                weight_endorsement=tp_cfg.weight_endorsement,
            ),
            emit_event=runtime.emit_event,
            captain_callsign=tp_cfg.captain_callsign,
        )
        logger.info("AD-641c: ThreadPriorityService wired (captain=%s)",
                    tp_cfg.captain_callsign)
    else:
        runtime.thread_priority_service = None

    # AD-641d: Crew Deliberation Protocol
    delib_cfg = getattr(getattr(runtime, "config", None), "deliberation", None)
    if delib_cfg is not None and delib_cfg.enabled:
        from probos.cognitive.deliberation import DeliberationProtocol
        runtime.deliberation_protocol = DeliberationProtocol(
            ward_room=getattr(runtime, "ward_room", None),
            emit_event=runtime.emit_event,
            captain_callsign=delib_cfg.captain_callsign,
        )
        logger.info("AD-641d: DeliberationProtocol wired (captain=%s)",
                    delib_cfg.captain_callsign)
    else:
        runtime.deliberation_protocol = None

    # AD-585: Wire TieredKnowledgeLoader onto all CognitiveAgents.
    wired_count = _wire_tiered_knowledge_loader(runtime=runtime, config=config)
    if wired_count:
        logger.info("AD-585: TieredKnowledgeLoader wired to %d CognitiveAgents", wired_count)

    wired_task_context = _wire_task_context(runtime=runtime, config=config)
    if wired_task_context:
        logger.info("AD-586: TaskContext wired to %d CognitiveAgents", wired_task_context)

    tier_count = _populate_agent_tiers(runtime=runtime, config=config)
    if tier_count:
        logger.info("AD-571: Agent tiers populated for %d agents", tier_count)

    # AD-594: Late-bind expert selection registries into ConsultationProtocol.
    consultation_protocol = getattr(runtime, "_consultation_protocol", None)
    if consultation_protocol:
        consultation_protocol.set_capability_registry(runtime.capability_registry)
        if runtime.ontology and runtime.ontology.billet_registry:
            consultation_protocol.set_billet_registry(runtime.ontology.billet_registry)
        consultation_protocol.set_trust_network(runtime.trust_network)

    # --- AD-595a: Wire BilletRegistry event callback ---
    if runtime.ontology and runtime.ontology.billet_registry:
        runtime.ontology.billet_registry.set_event_callback(runtime.emit_event)
        logger.info("AD-595a: BilletRegistry wired")

    # AD-595c: Wire BilletRegistry into standing orders for template resolution
    if runtime.ontology and runtime.ontology.billet_registry:
        from probos.cognitive.standing_orders import set_billet_registry
        set_billet_registry(runtime.ontology.billet_registry)
        logger.info("AD-595c: Standing orders billet templating wired")

    # AD-651: Wire StepInstructionRouter into standing orders
    from probos.cognitive.standing_orders import set_step_router
    from probos.cognitive.step_instruction_router import StepInstructionRouter
    _step_router = StepInstructionRouter(config.step_instruction)
    set_step_router(_step_router)
    logger.info("AD-651: StepInstructionRouter wired into standing orders")

    # AD-595d: Wire QualificationStore into BilletRegistry
    billet_reg = runtime.ontology.billet_registry if runtime.ontology else None
    qual_store = getattr(runtime, '_qualification_store', None)
    if billet_reg and qual_store:
        billet_reg.set_qualification_store(qual_store)
        logger.info("AD-595d: Qualification store wired into BilletRegistry")

    # --- AD-618d: Wire BillRuntime event callback + billet registry ---
    if getattr(runtime, '_bill_runtime', None):
        runtime._bill_runtime.set_event_callback(runtime.emit_event)
        if runtime.ontology and runtime.ontology.billet_registry:
            runtime._bill_runtime.set_billet_registry(
                runtime.ontology.billet_registry
            )
        logger.info("AD-618d: BillRuntime wired (events + billet registry)")

        # AD-595e: Wire qualification enforcement config into BillRuntime
        runtime._bill_runtime.set_qualification_config(config.qualification)

    # --- AD-618e: Wire BillJITBridge (Bill step → skill proficiency) ---
    if (
        getattr(runtime, '_bill_runtime', None)
        and getattr(runtime, 'skill_bridge', None)
        and getattr(runtime, 'cognitive_skill_catalog', None)
        and getattr(runtime, 'skill_service', None)
    ):
        from probos.sop.jit_bridge import BillJITBridge
        _jit_bridge = BillJITBridge(
            skill_bridge=runtime.skill_bridge,
            catalog=runtime.cognitive_skill_catalog,
            skill_service=runtime.skill_service,
        )
        runtime.add_event_listener(
            _jit_bridge.on_step_completed,
            event_types={"bill_step_completed"},
        )
        logger.info("AD-618e: BillJITBridge wired (bill_step_completed → skill exercises)")

    # --- AD-557: Wire emergence metrics dependencies ---
    if runtime.dream_scheduler and runtime.dream_scheduler.engine:
        engine = runtime.dream_scheduler.engine
        # BF-106: Late-bind Phase 7 dependencies via public setters
        if runtime.ward_room:
            engine.set_ward_room(runtime.ward_room)
        if runtime.ontology:
            engine.set_get_department(
                lambda aid: runtime.ontology.get_agent_department(aid)
            )
        # BF-106: records_store is now constructor-injected (AD-551 wiring path,
        # moved from finalize.py to init_dreaming). Setter is no-op if already
        # set via constructor — only fires if Phase 4 had it as None.
        if hasattr(runtime, '_records_store') and runtime._records_store:
            engine.set_records_store(runtime._records_store)
        # AD-1341 S5 (#1569): the Ship's Archive continuous promotion, a dream step; off unless archive_promotion.enabled
        from probos.knowledge.continuous_promotion import wire_continuous_promotion

        wire_continuous_promotion(runtime, engine)
        # AD-1379 S2 (#1945): the skill decay report, a dream step; off unless dreaming.skill_decay_shadow_enabled
        from probos.skill_decay import wire_decay_shadow

        wire_decay_shadow(runtime, engine)

    # --- BF-100: Wire EmergentDetector to DreamScheduler for dream suppression ---
    if runtime.dream_scheduler and getattr(runtime, '_emergent_detector', None):
        runtime.dream_scheduler.set_emergent_detector(runtime._emergent_detector)

    # --- AD-567f: Wire social verification into Ward Room ---
    if hasattr(runtime, '_social_verification') and runtime._social_verification:
        ward_room = runtime.ward_room
        if ward_room:
            ward_room.set_social_verification(runtime._social_verification)

    # --- AD-529: Wire content contagion firewall into Ward Room ---
    if runtime.ward_room and runtime.trust_network and config.firewall.enabled:
        from probos.ward_room.content_firewall import ContentFirewall

        _content_firewall = ContentFirewall(
            trust_network=runtime.trust_network,
            emit_event_fn=runtime.emit_event,
            config=config.firewall,
        )
        if runtime.ward_room._messages:
            runtime.ward_room._messages.set_content_firewall(_content_firewall)
        if runtime.ward_room._threads:
            runtime.ward_room._threads.set_content_firewall(_content_firewall)
        logger.info("AD-529: Content contagion firewall wired")

    # --- AD-515: Create extracted service instances ---
    from probos.ward_room_router import WardRoomRouter
    from probos.self_mod_manager import SelfModManager
    from probos.dream_adapter import DreamAdapter

    # Ward Room Router
    if runtime.ward_room:
        ward_room_router = WardRoomRouter(
            ward_room=runtime.ward_room,
            registry=runtime.registry,
            intent_bus=runtime.intent_bus,
            trust_network=runtime.trust_network,
            ontology=runtime.ontology,
            callsign_registry=runtime.callsign_registry,
            episodic_memory=runtime.episodic_memory,
            event_emitter=runtime.emit_event,
            event_log=runtime.event_log,
            config=config,
            notify_fn=runtime.notify,
            proactive_loop=proactive_loop,
            agent_stops=getattr(runtime, "agent_stops", None),
            admission=getattr(runtime, "admission_service", None),  # AD-1346 M3c: the Ward Room's shadow statement; None shadows nothing
            attention_shadow=_attention_shadow,  # AD-1393 S3a: None (the default setting) observes nothing
            claim_currency=_reply_currency,  # AD-1458: None (the default setting) notes nothing
            read_shadow=_ward_room_reads,  # AD-1438: None (the default setting) is told nothing
            note_views=_receipts is not None,  # AD-1457: a notice then says how its thread was cut
        )
        # AD-637c: Only wire router ref for fallback path (NATS disconnected).
        # When NATS is connected, events flow through JetStream → consumer callback.
        # Not wiring the ref when NATS is active makes no-dual-delivery structural.
        if not (getattr(runtime, 'nats_bus', None) and runtime.nats_bus.connected):
            if hasattr(runtime.ward_room, '_ward_room_router_ref'):
                runtime.ward_room._ward_room_router_ref[0] = ward_room_router
        # AD-621: Populate membership cache after startup subscriptions
        await ward_room_router.populate_membership_cache()

        # AD-637c: JetStream consumer subscription (stream ensured in startup/nats.py)
        if getattr(runtime, 'nats_bus', None) and runtime.nats_bus.connected:
            # Subscribe router as durable JetStream consumer
            async def _on_wardroom_event(msg: Any) -> None:
                """JetStream consumer callback — extract event_type and route."""
                event_type = msg.data.get("event_type", "")
                if not event_type:
                    logger.debug("AD-637c: Ward room event missing event_type, skipping")
                    return
                # Remove event_type from data before routing (router expects raw event data)
                data = {k: v for k, v in msg.data.items() if k != "event_type"}
                await ward_room_router.route_event_coalesced(event_type, data)

            await runtime.nats_bus.js_subscribe(
                "wardroom.events.>",
                _on_wardroom_event,
                durable="wardroom-router",
                stream="WARDROOM",
                max_ack_pending=10,  # Matches AD-616 concurrency limit
                ack_wait=300,  # BF-220: Must exceed LLM timeout (300s) to prevent redelivery
            )
            logger.info("AD-637c: WARDROOM JetStream stream + consumer wired")

        # ── AD-654b: Agent Cognitive Queues ──────────────────────────────
        _intent_bus = runtime.intent_bus

        if _intent_bus is None:
            logger.debug("Startup [finalize]: intent_bus not available, skipping AD-654b/c/d wiring")
        else:
            # AD-654b: Inject response recording callback (replaces handler.__self__ reach-through)
            _wr_router = ward_room_router
            _intent_bus.set_record_response(_wr_router.record_agent_response)
            _intent_bus.set_emit_event(runtime.emit_event)  # BF-234: dedup telemetry

        if _intent_bus is not None:
            # AD-1273: registered under "*" rather than per agent_type because
            # eligibility is the is_crew_agent predicate over the instance, not a
            # fixed type list — enumerating crew types here would reintroduce the
            # one-time snapshot this replaces.
            _rehydrate_cognitive_queue = make_cognitive_queue_rehydrator(
                runtime, _intent_bus,
            )
            runtime.onboarding.register_rehydrator(
                "*", "ad654b_cognitive_queue", _rehydrate_cognitive_queue,
            )

            # Agents born before finalize were already wired, so catch them up.
            _crew_count = 0
            for agent in runtime.registry.all():
                await _rehydrate_cognitive_queue(agent)
                if is_crew_agent(agent, runtime.ontology):
                    _crew_count += 1
            _queue_count = sum(
                1
                for agent in runtime.registry.all()
                if _intent_bus._get_agent_queue(agent.id) is not None
            )

            logger.info(
                "Startup [finalize]: AD-654b cognitive queues live for %d of %d "
                "crew agents (%d rehydrators registered)",
                _queue_count, _crew_count, runtime.onboarding.rehydrator_count(),
            )
            if _crew_count and not _queue_count:
                logger.error(
                    "AD-1273: %d crew agents but zero cognitive queues — the queue "
                    "rehydrator did not run; priority, backpressure and the "
                    "dequeue-time circuit breaker are bypassed for every agent",
                    _crew_count,
                )

            # AD-654c: Create Dispatcher
            from probos.activation.dispatcher import Dispatcher

            # BF-811: the delegating arm does not evaluate AD-698, so it trusts
            # this delegate to have done so. Only identity can establish that;
            # see is_authorizing_dispatch_delegate for why each clause matters.
            _dispatch_async = _intent_bus.dispatch_async
            if not is_authorizing_dispatch_delegate(_dispatch_async, _intent_bus):
                raise RuntimeError(
                    "BF-811: the Dispatcher delegate is not "
                    "IntentBus.dispatch_async bound to this bus, so the "
                    "delegating arm would dispatch without evaluating AD-698. "
                    "Refusing to wire a dispatcher that can deliver "
                    "unauthorized intents."
                )

            dispatcher = Dispatcher(
                registry=runtime.registry,
                ontology=runtime.ontology,
                get_queue=_intent_bus._get_agent_queue,
                dispatch_async_fn=_dispatch_async,
                emit_event=runtime.emit_event,
            )
            runtime.dispatcher = dispatcher
            logger.info("Startup [finalize]: AD-654c Dispatcher created")

            # AD-438: Ontology-Based Task Routing
            from probos.activation.task_router import TaskRouter
            task_router = TaskRouter(ontology=runtime.ontology)
            runtime._task_router = task_router
            logger.info(
                "AD-438: TaskRouter initialized with %d mappings",
                len(task_router.list_mappings()),
            )

            # AD-654d: Wire dispatcher into internal emitters
            if runtime.work_item_store:
                runtime.work_item_store.attach_dispatcher(runtime.dispatcher)
            # BF-1055 (#2116 F1, D2): the Ward Room sends no mention TaskEvent; it keeps the callsign registry for
            # the AD-453 mention links, bound here where the dispatcher wiring bound it, so boot order is unchanged.
            if runtime.ward_room:
                runtime.ward_room.attach_callsign_registry(runtime.callsign_registry)

            # AD-581 v1: HybridDispatch -- must follow AD-654c so runtime.dispatcher
            # is available. _wire_hybrid_dispatch is tier-2 log-and-degrade.
            if _wire_hybrid_dispatch(runtime=runtime, config=config):
                logger.info("AD-581 v1: HybridDispatch wired during finalization")

            # AD-876: Quartermaster board reconciler cadence -- must follow
            # _wire_hybrid_dispatch (depends on runtime.work_item_router).
            # Tier-2 log-and-degrade.
            if _wire_board_reconciler(runtime=runtime, config=config):
                logger.info("AD-876: BoardReconciler wired during finalization")

            # AD-1230: hold a Captain turn the LLM was too degraded to answer
            # and reply once the model recovers. Needs only the chat thread
            # store and the intent bus. Tier-2 log-and-degrade.
            if _wire_deferred_turns(runtime=runtime, config=config):
                logger.info("AD-1230: deferred-turn queue wired during finalization")

            # AD-855: CapabilityGapDriver -- BLOCKED -> request -> approve ->
            # resume loop. Independent of hybrid dispatch; only needs the
            # work-item + capability-request stores. Tier-2 log-and-degrade.
            if _wire_capability_gap_driver(runtime=runtime, config=config):
                logger.info("AD-855: CapabilityGapDriver wired during finalization")

            # AD-1172 / AD-1206: a reported fault becomes a brief and ONE approval
            # to file a GitHub issue. The inline consumer requires durable Captain
            # authority and qualifying persisted evidence before external creation.
            # Filing never runs a repair or changes the fault's lifecycle.
            if _wire_repair_dispatcher(runtime=runtime, config=config):
                logger.info("AD-1172: repair dispatcher wired during finalization")

            # AD-857: capability-request Captain-DM notifier -- chat half of the
            # dual-surface decision surface. Tier-2 log-and-degrade.
            if _wire_capability_request_notifier(runtime=runtime, config=config):
                logger.info(
                    "AD-857: capability-request Captain-DM notifier wired "
                    "during finalization"
                )

            # AD-1213: a chief or the First Officer decides requests under the
            # Captain's rules through the grant-gated review_requests tool. Needs the
            # audit log wired above; never raises (H-3). Tier-2 log-and-degrade.
            if _wire_delegated_approvals(runtime=runtime, config=config):
                logger.info("AD-1213: delegated approvals wired during finalization")

            # AD-1323: after a restart, finish costed continue extensions whose
            # approval was decided or in flight; needs the driver wired above. Never raises.
            if _wire_continue_extension_reconciler(runtime=runtime):
                from probos.cognitive.promoted_turn_recovery import recover_continue_permits

                await recover_continue_permits(runtime)
            # AD-907: skill-request holodeck-training completion subscriber --
            # advances an in-training skill request to completed when its linked
            # team simulation finishes. Independent of the orchestrator being
            # enabled. Tier-2 log-and-degrade.
            if _wire_skill_request_training(runtime=runtime, config=config):
                logger.info(
                    "AD-907: skill-request training subscriber wired "
                    "during finalization"
                )

            # AD-846: Yeo task-completion Captain-DM notifier -- async half of
            # Yeo's Tier-3 delegation loop. Tier-2 log-and-degrade.
            if _wire_task_completion_notifier(runtime=runtime, config=config):
                logger.info(
                    "AD-846: task-completion Captain-DM notifier wired "
                    "during finalization"
                )

            # AD-1347 S3 (#1627): the runner of agent-created work, after AD-855's driver (it parks on it). Only with
            # the agent_work service; recover() runs what a previous start left unfinished and sends owed notices.
            if _wire_agent_work_runner(runtime=runtime):
                await runtime.agent_work_runner.recover()
                logger.info("AD-1347: agent-work runner wired during finalization")

            # BF-223: Create per-agent JetStream dispatch consumers AFTER ship
            # commissioning has set the stable DID-based NATS prefix. During
            # startup, IntentBus.subscribe() defers dispatch consumers to avoid
            # the prefix race (consumers created with stale "probos.local" prefix
            # would never match messages published with the DID prefix).
            await runtime.intent_bus.create_dispatch_consumers()

        # AD-625: Pre-cache communication proficiency profiles for gate modulation
        if hasattr(runtime, 'skill_service') and runtime.skill_service:
            runtime._comm_profiles = {}
            for agent in runtime.registry.all():
                if is_crew_agent(agent, runtime.ontology):
                    try:
                        profile = await runtime.skill_service.get_profile(agent.id)
                        if profile:
                            runtime._comm_profiles[agent.id] = profile
                    except Exception:
                        logger.debug("Comm profile cache failed for %s", agent.id, exc_info=True)

    # Agent Onboarding Service — patch in late-init dependencies
    # PATCH(AD-517): These are set via private attrs because onboarding
    # is created before these services exist.
    runtime.onboarding._ontology = runtime.ontology
    runtime.onboarding._ward_room = runtime.ward_room
    # BF-906: ACM onboarding no longer rides on a private ``_acm``; the crew
    # enroller set in Phase 7 (startup/crew_enrollment.py) owns it.
    runtime.onboarding._start_time_wall = runtime._start_time_wall
    # AD-567g: Wire orientation service into onboarding
    if hasattr(runtime, '_orientation_service') and runtime._orientation_service:
        runtime.onboarding.set_orientation_service(runtime._orientation_service)

    _sync_ontology_callsigns(runtime)

    # AD-1337 S2: the secret masker, after the credential store's path is set (AD-456 above), so its first read loads
    # the right store. Every tool executor masks with it: this one below, and each dispatch's from runtime.secret_masker.
    secret_masker = _wire_secret_masker(runtime=runtime)
    # AD-1337 S5: a decomposed DAG's reflect prompt is masked with it too; the runtime built the decomposer before it.
    runtime.decomposer.secret_masker = secret_masker
    _wire_visiting_sessions(runtime=runtime, secret_masker=secret_masker)

    # AD-423c: Wire tool registry into onboarding service
    if runtime.tool_registry:
        runtime.onboarding.set_tool_registry(runtime.tool_registry)

        # AD-448: Wrapped Tool Executor
        from probos.tools.executor import ToolExecutor, wire_tool_invocation_hooks
        tool_executor = ToolExecutor(
            registry=runtime.tool_registry,
            effect_broker=getattr(runtime, "effect_broker", None),
            secret_masker=secret_masker,
        )
        # AD-1224: safe live completion plus the optional durable lifecycle.
        # Terminal completions stay durable-only; AD-1168 remains a post-hook.
        wire_tool_invocation_hooks(
            tool_executor,
            emit_fn=runtime.emit_event,
            event_log=getattr(runtime, "event_log", None),
        )
        # AD-1168: count failures by (tool, error signature) so a tool that is
        # broken for EVERY caller stops reading as several agents having a bad
        # day. Sits on the same post-hook seam as the audit hook; the success
        # path costs one attribute read.
        from probos.tools.failure_telemetry import (
            ToolFailureTelemetry,
            make_failure_telemetry_hook,
        )
        runtime.tool_failure_telemetry = ToolFailureTelemetry(
            emit_fn=runtime.emit_event,
        )
        tool_executor.add_post_hook(
            make_failure_telemetry_hook(runtime.tool_failure_telemetry)
        )
        runtime._tool_executor = tool_executor
        if getattr(runtime, "effect_broker", None) is not None:
            runtime.tool_registry.arm_effect_broker(runtime.effect_broker)
        logger.info("AD-448: ToolExecutor initialized with %d hooks", tool_executor.hook_count)
        # AD-543/544/548/549: Wire native SWE harness (tools + blocked-paths hook + harness)
        _wire_native_swe_harness(runtime=runtime, config=config, tool_executor=tool_executor)

    # AD-596b: Wire cognitive skill catalog into onboarding service
    if runtime.cognitive_skill_catalog:
        runtime.onboarding.set_cognitive_skill_catalog(runtime.cognitive_skill_catalog)
        # BF: Backfill catalog onto agents created before the catalog existed (Phase 2 < Phase 7)
        for _agent in runtime.registry.all():
            if not getattr(_agent, '_cognitive_skill_catalog', None):
                _agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog

    # AD-596c: Wire skill bridge into onboarding service
    if hasattr(runtime, 'skill_bridge') and runtime.skill_bridge:
        runtime.onboarding.set_skill_bridge(runtime.skill_bridge)

    # AD-595b: Wire BilletRegistry into onboarding
    if runtime.ontology and runtime.ontology.billet_registry:
        runtime.onboarding.set_billet_registry(runtime.ontology.billet_registry)

    # AD-526a: Wire RecreationService with late-init dependencies
    from probos.cognitive.cognitive_agent import CognitiveAgent
    from probos.recreation.service import RecreationService
    recreation_registry = runtime.registry
    recreation_service = RecreationService(
        ward_room=runtime.ward_room,
        records_store=runtime._records_store,
        emit_event_fn=runtime.emit_event,
        dispatcher=runtime.dispatcher,                # AD-654d
        callsign_registry=runtime.callsign_registry,  # AD-654d
        actor_exists=lambda agent_id: recreation_registry.get(agent_id) is not None,
    )
    runtime.recreation_service = recreation_service
    for agent in runtime.registry.all():
        if isinstance(agent, CognitiveAgent):
            agent.recreation_turns = recreation_service.turns

    # AD-597: Wire MCP App Host registry (default-False; serves internal games when enabled)
    try:
        _wire_mcp_app_host(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-597: _wire_mcp_app_host failed", exc_info=True)

    # AD-706: Wire BrowserTool (default-False; Computer Use via Playwright when enabled)
    try:
        _wire_browser_tool(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-706: _wire_browser_tool failed", exc_info=True)

    # AD-909: Seed the universal mesh read-intents (web_search, read_page,
    # http_fetch) into the persistent tool catalog so they are visible in
    # GET /api/tools + the AD-885 lens and restrictable per-agent from boot —
    # not only after the first agentic dispatch lazily registers them.
    try:
        _wire_mesh_intent_tools(runtime=runtime)
    except Exception:
        logger.warning("AD-909: _wire_mesh_intent_tools failed", exc_info=True)

    # AD-1022: construct the workstation-type registry + register the OSS baseline
    # types (gated on WorkstationsConfig.enabled; default-OFF). Runs BEFORE the
    # AD-697 run_finalize_hooks below so an overlay finalize hook can register a
    # commercial workstation type into runtime.workstation_type_registry.
    try:
        _wire_workstation_types(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-1022: _wire_workstation_types failed", exc_info=True)

    # AD-706b: async portion of browser-tool wiring - start the recording reaper.
    try:
        await _start_recording_reaper(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-706b: _start_recording_reaper failed", exc_info=True)

    # AD-733-1: AttachmentStore retention reaper. Active when perception is
    # enabled (ephemeral frames need TTL) or when max_store_bytes > 0
    # (LRU safety net). Failure honest-degrades -- never blocks boot.
    try:
        await _start_attachment_reaper(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-733-1: _start_attachment_reaper failed", exc_info=True)

    # AD-986d: transcript retention reaper. Default-off (opt-in via
    # memory.transcript_retention_days > 0); purges stale room recordings and
    # leaves tombstones for the purge-indication path. Honest-degrades on failure.
    try:
        await _start_transcript_reaper(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-986d: _start_transcript_reaper failed", exc_info=True)

    # AD-520: Wire Spatial Knowledge Explorer (default-False; constructs runtime.spatial_layout)
    try:
        _wire_spatial_explorer(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-520: _wire_spatial_explorer failed", exc_info=True)

    # AD-562: Wire Knowledge Browser service (default-False; constructs runtime.knowledge_browser)
    try:
        _wire_knowledge_browser(runtime=runtime, config=config)
    except Exception:
        logger.warning("AD-562: _wire_knowledge_browser failed", exc_info=True)

    # AD-632b: Wire SubTaskExecutor + QueryHandler for Level 3 cognitive escalation
    try:
        from probos.cognitive.sub_task import SubTaskExecutor, SubTaskType
        from probos.cognitive.sub_tasks import (
            AnalyzeHandler, ComposeHandler, EvaluateHandler, QueryHandler, ReflectHandler,
        )
        from probos.cognitive.chain_nats_bridge import ChainNATSBridge

        sub_task_config = config.sub_task
        # AD-641g: publish-side bridge — no-op when nats_publish_enabled=False.
        # Stream provisioning happens in startup/nats.py (canonical location).
        chain_nats_bridge = ChainNATSBridge(
            nats_bus=getattr(runtime, "nats_bus", None),
            config=sub_task_config,
        )
        runtime.chain_nats_bridge = chain_nats_bridge
        # AD-641g-1: consumer-side foundation — siblings of the bridge.
        # Only constructed; downstream ADs register handlers + call start().
        from probos.cognitive.chain_nats_consumer import ChainNATSConsumer
        chain_nats_consumer = ChainNATSConsumer(
            nats_bus=getattr(runtime, "nats_bus", None),
            config=sub_task_config,
        )
        runtime.chain_nats_consumer = chain_nats_consumer
        executor = SubTaskExecutor(
            config=sub_task_config,
            emit_event_fn=runtime.emit_event,
            nats_bridge=chain_nats_bridge,
        )
        query_handler = QueryHandler(runtime)
        executor.register_handler(SubTaskType.QUERY, query_handler)

        analyze_handler = AnalyzeHandler(
            llm_client=runtime.llm_client,
            runtime=runtime,
        )
        executor.register_handler(SubTaskType.ANALYZE, analyze_handler)

        compose_handler = ComposeHandler(
            llm_client=runtime.llm_client,
            runtime=runtime,
        )
        executor.register_handler(SubTaskType.COMPOSE, compose_handler)

        evaluate_handler = EvaluateHandler(
            llm_client=runtime.llm_client,
            runtime=runtime,
        )
        executor.register_handler(SubTaskType.EVALUATE, evaluate_handler)

        reflect_handler = ReflectHandler(
            llm_client=runtime.llm_client,
            runtime=runtime,
        )
        executor.register_handler(SubTaskType.REFLECT, reflect_handler)

        runtime._sub_task_executor = executor

        # Wire executor onto all crew agents
        for _agent in runtime.registry.all():
            if is_crew_agent(_agent, runtime.ontology):
                _agent.set_sub_task_executor(executor)

        logger.info(
            "AD-632e: SubTaskExecutor wired with Query + Analyze + Compose + Evaluate + Reflect handlers (enabled=%s)",
            sub_task_config.enabled,
        )
    except Exception:
        logger.warning(
            "AD-632c: SubTaskExecutor wiring failed — continuing without",
            exc_info=True,
        )
        runtime._sub_task_executor = None

    # AD-633: Wire PredictiveBranching after SubTaskExecutor so speculation
    # can dispatch chains. Tier-2 log-and-degrade.
    try:
        _wire_predictive_branching(runtime=runtime, config=config)
    except Exception:
        logger.warning(
            "AD-633: _wire_predictive_branching raised; predictive_branching disabled",
            exc_info=True,
        )

    # AD-482: Wire SelfImprovementPipeline after PredictiveBranching. Default-False;
    # operator opt-in. Tier-2 log-and-degrade.
    try:
        await _wire_self_improvement(runtime=runtime, config=config)
    except Exception:
        logger.warning(
            "AD-482: _wire_self_improvement raised; self_improvement disabled",
            exc_info=True,
        )

    # --- AD-594: Crew consultation handler wiring ---
    if consultation_protocol:
        wired_consultation = 0
        for _agent in runtime.registry.all():
            if not is_crew_agent(_agent, runtime.ontology):
                continue
            if hasattr(_agent, "set_consultation_protocol"):
                _agent.set_consultation_protocol(consultation_protocol)
                wired_consultation += 1
        logger.info(
            "AD-594: ConsultationProtocol wired to %d crew agents",
            wired_consultation,
        )

    # --- AD-672: Per-agent concurrency management ---
    try:
        from probos.cognitive.concurrency_manager import ConcurrencyManager

        concurrency_config = getattr(config, "concurrency", None)
        if concurrency_config and concurrency_config.enabled:
            wired_concurrency = 0
            for agent in runtime.registry.all():
                if not is_crew_agent(agent, runtime.ontology):
                    continue
                if not hasattr(agent, "set_concurrency_manager"):
                    continue
                role = getattr(agent, "pool_group", "") or ""
                max_concurrent = concurrency_config.role_overrides.get(
                    role.lower(),
                    concurrency_config.default_max_concurrent,
                )
                manager = ConcurrencyManager(
                    agent_id=agent.id,
                    max_concurrent=max_concurrent,
                    queue_max_size=concurrency_config.queue_max_size,
                    capacity_warning_ratio=concurrency_config.capacity_warning_ratio,
                    emit_event_fn=runtime.emit_event,
                )
                agent.set_concurrency_manager(manager)
                wired_concurrency += 1
            logger.info(
                "AD-672: ConcurrencyManager wired to %d crew agents",
                wired_concurrency,
            )
    except Exception:
        logger.warning(
            "AD-672: ConcurrencyManager wiring failed; agents continue unmanaged",
            exc_info=True,
        )

    # --- AD-583f/583g: Observable State Verification + Source Tracing ---
    try:
        from probos.ward_room.thread_echo import ThreadEchoAnalyzer
        from probos.cognitive.observable_state import (
            ObservableStateVerifier,
            RecreationStateProvider,
            TrustStateProvider,
        )

        src_cfg = config.source_tracing
        obs_cfg = config.observable_state

        # Build state providers from available services
        providers = []
        if runtime.recreation_service:
            providers.append(RecreationStateProvider(runtime.recreation_service))
        if runtime.trust_network:
            providers.append(TrustStateProvider(runtime.trust_network))

        observable_verifier = (
            ObservableStateVerifier(providers, max_claims=obs_cfg.max_claims_per_thread)
            if providers and obs_cfg.verification_enabled else None
        )

        # Thread echo analyzer
        thread_echo = None
        if src_cfg.echo_analysis_enabled and runtime.ward_room:
            thread_echo = ThreadEchoAnalyzer(
                thread_manager=runtime.ward_room._threads,
                min_chain_length=src_cfg.echo_min_chain_length,
                similarity_threshold=src_cfg.echo_similarity_threshold,
            )

        # Late-bind to Ward Room via public set_echo_services (Law of Demeter)
        if runtime.ward_room and (thread_echo or observable_verifier):
            runtime.ward_room.set_echo_services(
                thread_echo_analyzer=thread_echo,
                observable_state_verifier=observable_verifier,
                bridge_alerts=getattr(runtime, 'bridge_alerts', None),
                ward_room_router=ward_room_router,
                # AD-1426 S3 (#2074): the recorder ProbOSRuntime.start built, or None while belief_revision is off;
                # read with a default, as for the proactive loop's set_belief_shadow above.
                belief_shadow=getattr(runtime, "belief_shadow", None),
            )

        # Store verifier on runtime for behavioral metrics access
        runtime._observable_state_verifier = observable_verifier

        # Wire verifier into behavioral metrics engine
        bme = getattr(runtime, 'behavioral_metrics_engine', None)
        if bme and observable_verifier:
            bme.set_observable_verifier(observable_verifier)

        logger.info("AD-583f/583g: Echo detection + observable state verification wired")
    except Exception as e:
        logger.warning("AD-583f/583g: Setup failed: %s — continuing without", e)
        runtime._observable_state_verifier = None

    # AD-1449 (#1949): what the identity registry found at its start, and what arrives later, told to the Captain.
    # It waits for nothing, so the runtime holds it before the first alert; shutdown() stops it before the Ward Room.
    from probos.identity_instances import start_instance_alerts

    runtime.instance_alerts = start_instance_alerts(runtime.identity_registry, alerts=runtime.bridge_alerts, router=ward_room_router)

    # BF-125: Subscribe to GAME_COMPLETED to clean both players' working memory
    from probos.events import EventType


    async def _on_game_completed(event: dict) -> None:
        """BF-125: Clean both players' working memory on game completion."""
        event_data = event.get("data", event)
        game_id = event_data.get("game_id", "")
        if not game_id:
            return
        for agent in runtime.registry.all():
            # BF-127: Only crew agents have meaningful working memory
            if not is_crew_agent(agent, getattr(runtime, 'ontology', None)):
                continue
            wm = getattr(agent, 'working_memory', None)
            if wm and wm.get_engagement(game_id):
                wm.remove_engagement(game_id)
                logger.debug("BF-125: Removed game %s from %s working memory",
                             game_id, getattr(agent, 'callsign', agent.id))

    runtime.add_event_listener(
        _on_game_completed,
        event_types=[EventType.GAME_COMPLETED],
    )

    # Self-Modification Manager
    if runtime.self_mod_pipeline:
        self_mod_manager = SelfModManager(
            self_mod_pipeline=runtime.self_mod_pipeline,
            knowledge_store=runtime._knowledge_store,
            trust_network=runtime.trust_network,
            intent_bus=runtime.intent_bus,
            capability_registry=runtime.capability_registry,
            registry=runtime.registry,
            pools=runtime.pools,
            spawner=runtime.spawner,
            decomposer=runtime.decomposer,
            feedback_engine=runtime.feedback_engine,
            llm_client=runtime.llm_client,
            event_emitter=runtime.emit_event,
            config=config,
            semantic_layer=runtime._semantic_layer,
            collect_intent_descriptors_fn=runtime._collect_intent_descriptors,
            process_natural_language_fn=runtime.process_natural_language,
            add_skill_to_agents_fn=runtime._add_skill_to_agents,
            register_agent_type_fn=runtime.register_agent_type,
            unregister_agent_type_fn=runtime.unregister_agent_type,
            create_pool_fn=runtime.create_pool,
            runtime=runtime,
        )

    # Dream Adapter
    dream_adapter = DreamAdapter(
        dream_scheduler=runtime.dream_scheduler,
        emergent_detector=runtime._emergent_detector,
        episodic_memory=runtime.episodic_memory,
        knowledge_store=runtime._knowledge_store,
        hebbian_router=runtime.hebbian_router,
        trust_network=runtime.trust_network,
        event_emitter=runtime.emit_event,
        self_mod_pipeline=runtime.self_mod_pipeline,
        bridge_alerts=runtime.bridge_alerts,
        ward_room=runtime.ward_room,
        registry=runtime.registry,
        event_log=runtime.event_log,
        config=config,
        pools=runtime.pools,
        behavioral_monitor=runtime.behavioral_monitor,
        deliver_bridge_alert_fn=(
            ward_room_router.deliver_bridge_alert
            if ward_room_router else None
        ),
        llm_client=getattr(runtime, 'llm_client', None),  # BF-069
        identity_registry=runtime.identity_registry,  # BF-103
        working_memory=getattr(runtime, "working_memory", None),  # AD-573d
        end_cold_start_fn=runtime.end_cold_start,  # BF-941: the first dream cycle ends the fresh-start window
    )
    dream_adapter._cold_start = runtime._cold_start

    # Re-wire dream scheduler callbacks to use the adapter
    if runtime.dream_scheduler:
        # PATCH(AD-517): Dream scheduler callback re-wiring
        runtime.dream_scheduler._post_dream_fn = dream_adapter.on_post_dream
        runtime.dream_scheduler._pre_dream_fn = dream_adapter.on_pre_dream
        runtime.dream_scheduler._post_micro_dream_fn = dream_adapter.on_post_micro_dream

    # Re-wire periodic flush to use the adapter
    if hasattr(runtime, '_flush_task'):
        runtime._flush_task.cancel()
    runtime._flush_task = asyncio.create_task(dream_adapter.periodic_flush_loop())

    # --- AD-503: Counselor activation — initialize + wire initiative engine ---
    counselor_agent = None
    if "counselor" in runtime.pools:
        agents = runtime.registry.get_by_pool("counselor")
        if agents:
            counselor_agent = agents[0]
            # BF-989 round 1: episodes carry the sovereign UUID; the registry, callsigns, profiles and DMs key by
            # slot id (BF-907). The identity registry is set at Phase 2 entry, before finalize. #2116 G1: the
            # Counselor's retrieval-concern handler needs the resolver whether or not reminiscence is enabled, so it
            # is wired here, before initialize() subscribes the Counselor; the reminiscence block below reuses it.
            reminiscence_identities = getattr(runtime, "identity_registry", None)
            reminiscence_resolve_slot = (
                reminiscence_identities.resolve_slot_id if reminiscence_identities is not None else None
            )
            counselor_agent.set_slot_resolver(reminiscence_resolve_slot)
            await counselor_agent.initialize(
                trust_network=runtime.trust_network,
                hebbian_router=runtime.hebbian_router,
                registry=runtime.registry,
                crew_profiles=getattr(runtime, 'acm', None),
                episodic_memory=runtime.episodic_memory,
                emit_event_fn=runtime.emit_event,
                add_event_listener_fn=runtime.add_event_listener,
                ward_room_router=ward_room_router if runtime.ward_room else None,  # AD-505: fixed wiring
                ward_room=runtime.ward_room,  # AD-505: for DM channel creation
                directive_store=getattr(runtime, 'directive_store', None),  # AD-505
                dream_scheduler=getattr(runtime, 'dream_scheduler', None),  # AD-505
                proactive_loop=proactive_loop,  # AD-505: for cooldown adjustment
            )
            logger.info("AD-503: Counselor agent initialized")

            # AD-541d: Wire Guided Reminiscence Engine into Counselor
            if config.dreaming.reminiscence_enabled:
                try:
                    from probos.cognitive.guided_reminiscence import GuidedReminiscenceEngine
                    from probos.cognitive.qualification_tests import agent_recall_fn  # BF-989

                    # BF-989 round 1: reminiscence_resolve_slot is bound above, with the Counselor's (#2116 G1).
                    reminiscence_engine = GuidedReminiscenceEngine(
                        episodic_memory=runtime.episodic_memory,
                        llm_client=getattr(runtime, 'llm_client', None),
                        config=config.dreaming,
                        max_episodes_per_session=config.dreaming.reminiscence_episodes_per_session,
                        confabulation_alert_threshold=config.dreaming.reminiscence_confabulation_alert,
                        # BF-989 (#1838): the agent's own recall (AD-566's path); llm_client only judges and writes
                        recall_fn=agent_recall_fn(runtime.registry, resolve_slot=reminiscence_resolve_slot),
                    )
                    counselor_agent.set_reminiscence_engine(reminiscence_engine, resolve_slot=reminiscence_resolve_slot)
                    counselor_agent.configure_reminiscence(
                        cooldown_hours=config.dreaming.reminiscence_cooldown_hours,
                        concern_threshold=config.dreaming.reminiscence_concern_threshold,
                        confabulation_alert=config.dreaming.reminiscence_confabulation_alert,
                    )
                    logger.info("AD-541d: Guided Reminiscence wired into Counselor")
                except Exception:
                    logger.debug("AD-541d: Failed to wire Guided Reminiscence", exc_info=True)

    # AD-445: Decision Queue
    from probos.governance.decision_queue import DecisionQueue
    decision_queue = DecisionQueue(
        emit_fn=runtime.emit_event,
    )
    runtime._decision_queue = decision_queue
    logger.info("AD-445: DecisionQueue initialized")

    # AD-446: Compensation & Recovery
    from probos.governance.compensation import CompensationHandler
    compensation_handler = CompensationHandler(
        emit_fn=runtime.emit_event,
    )
    runtime._compensation_handler = compensation_handler
    logger.info("AD-446: CompensationHandler initialized")

    # AD-477: Naval Organization Protocols (v1: Captain's Log + Plan of the Day)
    naval_cfg = getattr(config, "naval_organization", None)
    runtime.captains_log_service = None
    runtime.captains_log_start_task = None
    runtime.plan_of_day_service = None
    runtime.plan_of_day_start_task = None
    if naval_cfg is not None:
        from probos.naval import CaptainsLogService, PlanOfDayService

        if naval_cfg.captains_log.enabled:
            runtime.captains_log_service = CaptainsLogService(runtime, naval_cfg.captains_log)
            runtime.captains_log_start_task = asyncio.create_task(
                runtime.captains_log_service.start()
            )
            logger.info(
                "AD-477: CaptainsLogService started (output_dir=%s)",
                naval_cfg.captains_log.output_dir,
            )
        if naval_cfg.plan_of_day.enabled:
            runtime.plan_of_day_service = PlanOfDayService(runtime, naval_cfg.plan_of_day)
            runtime.plan_of_day_start_task = asyncio.create_task(
                runtime.plan_of_day_service.start()
            )
            logger.info(
                "AD-477: PlanOfDayService started (output_dir=%s)",
                naval_cfg.plan_of_day.output_dir,
            )

    # AD-503: Wire InitiativeEngine counselor_fn
    if runtime.initiative and counselor_agent:
        def _counselor_alert_fn() -> list:
            return counselor_agent.agents_at_alert("yellow")
        runtime.initiative.set_counselor_fn(_counselor_alert_fn)

    crew_orchestrator = getattr(runtime, "crew_orchestrator", None)
    crew_start = (
        getattr(crew_orchestrator, "start", None)
        if crew_orchestrator is not None
        else None
    )
    if crew_start is not None and asyncio.iscoroutinefunction(crew_start):
        await _drain_crew_session_outboxes(runtime)
        await crew_start()

    # AD-1274: not gated on the crew orchestrator -- a promoted report can be
    # left pending on any vessel, crew sessions or not.
    await _wire_promoted_report_delivery(runtime)

    # BF-779: name the consensus intents that have no commit gate, now that
    # every template is registered.
    runtime.log_consensus_gap_register()

    # AD-738g S2 (#1662): warm the Kokoro worker in the background; never awaited here.
    _start_voice_prewarm(runtime=runtime, config=config)

    runtime._started = True

    await runtime.event_log.log(category="system", event="started")
    logger.info(
        "ProbOS started: %d agents across %d pools + %d red team",
        runtime.registry.count,
        len(runtime.pools),
        len(runtime.red_team_agents),
    )

    # AD-435 + AD-502: Announce startup to Ward Room (lifecycle-aware)
    if runtime.ward_room:
        try:
            all_hands = await runtime.ward_room.get_channel_by_name("All Hands")
            if all_hands:
                    if runtime._lifecycle_state == "stasis_recovery":
                        # BF-1033: the post shows the same interval as the warm-boot stasis record.
                        from probos.cognitive.orientation import stasis_recovery_announcement
                        title = "Stasis Recovery — All Hands"
                        body = stasis_recovery_announcement(runtime._stasis_interval)
                    elif runtime._lifecycle_state in ("first_boot", "reset"):  # BF-941: Phase 5 marks a new crew "reset"
                        title = "System Online — First Activation"
                        body = "This is the maiden voyage. All systems operational."
                    elif runtime._lifecycle_state == "restart":
                        title = "System Restart — All Stations Resume"
                        body = "System restart complete. All stations resume normal operations."
                    else:
                        title = "System Online"
                        body = "ProbOS startup complete. All systems operational."
                    await runtime.ward_room.create_thread(
                        channel_id=all_hands.id,
                        author_id="system",
                        title=title,
                        body=body,
                        author_callsign="Ship's Computer",
                        thread_mode="announce",
                        max_responders=0,
                    )
        except Exception:
            logger.debug("Startup announcement failed", exc_info=True)

    # BF-034 / BF-941: the "Fresh Start" thread for a new crew, after the AD-435 announcement.
    # Moved from Phase 5 (startup/dreaming.py), where the Ward Room did not exist yet. Its gate
    # is the BF-102 auto-welcome's below with runtime._cold_start negated.
    if runtime.ward_room and runtime._cold_start:
        await announce_fresh_start(runtime.ward_room)

    # AD-573: Restore working memory from stasis
    if (runtime._lifecycle_state == "stasis_recovery"
            and hasattr(runtime, 'working_memory_store')
            and runtime.working_memory_store):
        try:
            from probos.cognitive.agent_working_memory import AgentWorkingMemory
        
            frozen_states = await runtime.working_memory_store.load_all()
            stale_hours = config.working_memory.stale_threshold_hours
            restored = 0
            for agent in runtime.registry.all():
                # BF-127: Only restore working memory for sovereign crew agents
                if not is_crew_agent(agent, getattr(runtime, 'ontology', None)):
                    continue
                wm = getattr(agent, 'working_memory', None)
                if wm is None:
                    continue
                state = frozen_states.get(agent.id)
                if state:
                    restored_wm = AgentWorkingMemory.from_dict(
                        state,
                        stale_threshold_seconds=stale_hours * 3600,
                        clock=runtime.vessel_clock,  # BF-1018: a stasis does not age working memory
                    )
                    # Revalidate game engagements against live RecreationService
                    if hasattr(runtime, 'recreation_service') and runtime.recreation_service:
                        active_game_ids = {
                            g["game_id"]
                            for g in runtime.recreation_service.get_active_games()
                        }
                        for eng in list(restored_wm.get_engagements_by_type("game")):
                            if eng.engagement_id not in active_game_ids:
                                restored_wm.remove_engagement(eng.engagement_id)
                    agent._working_memory = restored_wm
                    restored += 1
            if restored:
                logger.info("AD-573: Restored working memory for %d agents", restored)
        except Exception:
            logger.debug("AD-573: Working memory restore failed", exc_info=True)

    # AD-1427 S2a (#2075): after the AD-573 restore above, which replaces each restored agent's working memory.
    _apply_held_conflicts_switch(runtime=runtime, config=config)

    # AD-1270 (#1324): AD-668/AD-670 for crew working memory, default off. After the
    # AD-573 restore above, which replaces each restored agent's working memory.
    _cognition_start_error: str | None = None
    try:
        await _start_working_memory_cognition(runtime=runtime, config=config)
    except Exception as _cognition_exc:
        _cognition_start_error = type(_cognition_exc).__name__
        logger.warning("AD-1270: _start_working_memory_cognition failed", exc_info=True)
    # AD-1270a step 2 (#1324): the working-memory cognition receipt (off by default: not activated).
    record_activation(
        activation_receipts,
        lambda: working_memory_cognition_receipt(runtime, start_error=_cognition_start_error),
    )

    # BF-235: Always clear identity caches on stasis resume, regardless of
    # whether warm-boot orientation rendering is enabled. The caches are stale
    # because of the stasis boundary, not because of orientation policy.
    if runtime._lifecycle_state == "stasis_recovery":
        from probos.cognitive.standing_orders import clear_cache as clear_standing_orders_cache
        clear_standing_orders_cache()
        logger.info("BF-235: Cleared standing orders cache for stasis recovery")

        # BF-235: Evict decision caches so next decide() uses fresh instructions.
        from probos.cognitive.cognitive_agent import CognitiveAgent
        _evicted_total = 0
        for agent in runtime.registry.all():
            if is_crew_agent(agent, runtime.ontology):
                _evicted = CognitiveAgent.evict_cache_for_type(agent.agent_type)
                _evicted_total += _evicted
        if _evicted_total:
            logger.info("BF-235: Evicted %d decision cache entries for stasis recovery", _evicted_total)

    # AD-567g: Warm boot orientation for stasis recovery
    if (hasattr(runtime, '_orientation_service') and runtime._orientation_service
            and runtime._lifecycle_state == "stasis_recovery"
            and config.orientation.warm_boot_orientation):
        await _orient_crew_after_stasis(runtime=runtime)  # BF-923 (#1652): extracted, count repaired

    # BF-101/102 Enhancement: Batched auto-welcome for newly commissioned crew
    # Skip on cold start (reset) — the "Fresh Start" announcement handles it.
    if runtime.ward_room and not runtime._cold_start:
        try:
            new_crew = [
                a for a in runtime.registry.all()
                if getattr(a, '_newly_commissioned', False)
            ]
            if new_crew:
                all_hands_ch = await runtime.ward_room.get_channel_by_name("All Hands")
                if all_hands_ch:
                    names = ", ".join(
                        f"{a.callsign} ({a.agent_type.replace('_', ' ').title()})"
                        for a in new_crew
                    )
                    await runtime.ward_room.create_thread(
                        channel_id=all_hands_ch.id,
                        author_id="system",
                        title="New Crew Aboard",
                        body=(
                            f"The following crew members have been commissioned "
                            f"and joined the ship: {names}. Welcome aboard."
                        ),
                        author_callsign="Ship's Computer",
                        thread_mode="discuss",
                    )
                    logger.info("BF-102 Enhancement: Posted auto-welcome for %d new crew", len(new_crew))
                    # Clear flags to avoid duplicate announcements
                    for a in new_crew:
                        a._newly_commissioned = False
        except Exception:
            logger.debug("Auto-welcome announcement failed", exc_info=True)

    # AD-733a (Wave 171): VisionConsumer — bridge vision_observation -> WM.
    # Tier-2 honest-degrade: any wiring failure logs WARNING and leaves
    # vision_observation intents unconsumed (matches AD-733 v1 behaviour).
    try:
        _perception_cfg = getattr(getattr(runtime, "config", None), "perception", None)
        if (
            _perception_cfg is not None
            and _perception_cfg.enabled
            and getattr(_perception_cfg, "vision_consumer_enabled", False)
        ):
            from probos.perception.consumer import VisionConsumer

            # AD-742f: wire the shared SQLite WM store before observers register.
            if getattr(_perception_cfg, "wm_persistence_enabled", True):
                try:
                    from pathlib import Path
                    from probos.perception.consumer import set_working_memory_store
                    from probos.perception.wm_store import WorkingMemoryStore
                    _data_dir = Path(getattr(runtime, "data_dir", None) or "data")
                    _wm_store = WorkingMemoryStore(_data_dir / "perception_wm.db")
                    if _wm_store.available:
                        set_working_memory_store(_wm_store)
                        runtime.vision_wm_store = _wm_store
                        logger.info("AD-742f: vision WM persistence active")
                    else:
                        runtime.vision_wm_store = None
                except Exception:
                    logger.warning(
                        "AD-742f: WM store wiring failed; in-memory-only ring",
                        exc_info=True,
                    )
                    runtime.vision_wm_store = None
            else:
                runtime.vision_wm_store = None

            consumer = VisionConsumer(
                runtime,
                min_interval_seconds=_perception_cfg.vision_min_interval_seconds,
                novelty_threshold=_perception_cfg.vision_novelty_threshold,
                baseline_max_age_seconds=_perception_cfg.vision_baseline_max_age_seconds,
                working_memory_capacity=_perception_cfg.working_memory_capacity,
                vision_tier=_perception_cfg.vision_tier,
                vision_fast_tier=_perception_cfg.vision_fast_tier,
                supervisor_strategy_name=getattr(
                    _perception_cfg, "vision_supervisor_strategy", "ahash"
                ),
            )
            # BF-287: never reach into registry.agents — use public all().
            for agent in runtime.registry.all():
                _prof = runtime.callsign_registry.get_profile(
                    getattr(agent, "agent_type", "")
                )
                if (_prof or {}).get("vision_capable", False):
                    consumer.register_observer(agent.id)
            # AD-746 Layer 1: when fusion is enabled, the VisionAggregator
            # subscribes to vision_observation and forwards (passthrough
            # OR fused) into the consumer. The consumer's own subscribe
            # is skipped — the aggregator IS the consumer's bus front.
            _fusion_enabled = bool(getattr(
                _perception_cfg, "source_fusion_enabled", False,
            ))
            if _fusion_enabled:
                try:
                    from probos.perception.aggregator import VisionAggregator
                    _window_ms = int(getattr(
                        _perception_cfg, "fusion_window_ms", 800,
                    ))
                    _aggregator = VisionAggregator(
                        runtime, consumer, fusion_window_ms=_window_ms,
                    )
                    _aggregator.subscribe()
                    runtime.vision_aggregator = _aggregator
                    logger.info(
                        "AD-746 Layer 1: VisionAggregator wired (window=%dms); "
                        "VisionConsumer.subscribe() skipped",
                        _window_ms,
                    )
                except Exception:
                    logger.warning(
                        "AD-746: aggregator wiring failed; falling back to "
                        "direct VisionConsumer.subscribe()",
                        exc_info=True,
                    )
                    runtime.vision_aggregator = None
                    consumer.subscribe()
            else:
                runtime.vision_aggregator = None
                consumer.subscribe()
            runtime.vision_consumer = consumer
            logger.info(
                "AD-733a: VisionConsumer wired with %d observers",
                len(consumer.observer_agent_ids),
            )

            # AD-742b: face-embedding identity resolver. Lazy-construct;
            # MTCNN + ResNet models load on first .resolve() call.
            # #1905 F14: opt-in; a perception config without the key leaves it off, as PerceptionConfig's default does.
            if getattr(_perception_cfg, "identity_resolver_enabled", False):
                try:
                    from probos.perception.identity import IdentityResolver
                    from pathlib import Path
                    _data_dir = Path(getattr(runtime, "data_dir", None) or "data")
                    _resolver = IdentityResolver(
                        data_dir=_data_dir,
                        threshold=getattr(_perception_cfg, "identity_match_threshold", 0.6),
                    )
                    consumer.set_identity_resolver(_resolver)
                    runtime.identity_resolver = _resolver
                    logger.info(
                        "AD-742b: IdentityResolver wired (enrolled=%s, threshold=%.2f)",
                        _resolver.is_enrolled(),
                        getattr(_perception_cfg, "identity_match_threshold", 0.6),
                    )
                except Exception:
                    logger.warning(
                        "AD-742b: IdentityResolver wiring failed; falling back to "
                        "AD-733b LLM-prompt path. Likely facenet-pytorch import error.",
                        exc_info=True,
                    )

            # BF-312: one-shot backfill for pre-BF-311 orphaned perception
            # episodes that were stored with agent_ids=[] and are therefore
            # invisible to per-agent recall. Idempotent on subsequent boots.
            try:
                from probos.perception.backfill import (
                    backfill_perception_episode_agent_ids,
                )
                _bf_count = await backfill_perception_episode_agent_ids(
                    runtime.episodic_memory,
                    list(consumer.observer_agent_ids),
                )
                if _bf_count:
                    logger.info(
                        "BF-312: backfilled agent_ids on %d orphaned "
                        "perception episode(s)", _bf_count,
                    )
            except Exception:
                logger.warning(
                    "BF-312: perception backfill failed; orphaned episodes "
                    "remain unrecallable. Non-fatal.",
                    exc_info=True,
                )

            # AD-733c-2 (Wave 172): PerceptionModeController -- drives the
            # BF-308 setters based on engagement state. Default: AMBIENT
            # when perception enabled; the idle watchdog (AD-733c-4) will
            # eventually drop to DORMANT after extended idle.
            from probos.perception.mode_controller import (
                Mode as _PerceptionMode,
                PerceptionModeController,
            )
            _controller = PerceptionModeController(
                runtime,
                initial_mode=_PerceptionMode.AMBIENT,
                engaged_idle_seconds=_perception_cfg.engaged_idle_seconds,
                ambient_idle_seconds=_perception_cfg.ambient_idle_seconds,
                idle_tick_seconds=_perception_cfg.idle_watchdog_tick_seconds,
            )
            # Apply the AMBIENT preset to the live supervisor so the
            # default boot state matches the mode.
            _controller.transition_to(_PerceptionMode.AMBIENT, trigger="init")
            await _controller.start()
            runtime.perception_mode_controller = _controller
            # BF-881 (#1452): the AD-733c-5 repoint below replaces the singleton above, so
            # keep the ship-level controller reachable here for shutdown to stop. Its
            # idle watchdog runs during the session exactly as before.
            runtime.perception_default_controller = _controller
            logger.info("AD-733c-2: PerceptionModeController wired (initial=ambient)")

            # AD-733c-5: Per-agent engagement registry. The singleton
            # ``runtime.perception_mode_controller`` above stays alive as
            # the back-compat pointer (consumed by AD-733c-6 budget
            # enforcement + ProactiveVisionObserver). For each crew agent
            # whose CrewProfile.perception.engagement_enabled is True, we
            # spawn an additional per-agent controller and register it so
            # DM-targeted activity, engage endpoint hits, and HXI badges
            # can resolve per agent.
            try:
                from probos.perception.engagement_registry import (
                    PerceptionEngagementRegistry,
                    select_primary_controller,
                )
                _registry = PerceptionEngagementRegistry(runtime)
                _profile_store = getattr(runtime, "profile_store", None)
                for _agent in runtime.registry.all():
                    if not is_crew_agent(_agent, runtime.ontology):
                        continue
                    _profile = (
                        _profile_store.get(_agent.id)
                        if _profile_store is not None
                        else None
                    )
                    _enabled = True
                    _initial_mode_name = "ambient"
                    if _profile is not None and _profile.perception is not None:
                        _enabled = bool(_profile.perception.engagement_enabled)
                        _initial_mode_name = _profile.perception.initial_mode or "ambient"
                    if not _enabled:
                        logger.info(
                            "AD-733c-5: agent=%s engagement_enabled=False; "
                            "skipping per-agent controller",
                            _agent.id,
                        )
                        continue
                    try:
                        _initial = _PerceptionMode(_initial_mode_name)
                    except Exception:
                        _initial = _PerceptionMode.AMBIENT
                    _per_ctrl = PerceptionModeController(
                        runtime,
                        initial_mode=_initial,
                        engaged_idle_seconds=_perception_cfg.engaged_idle_seconds,
                        ambient_idle_seconds=_perception_cfg.ambient_idle_seconds,
                        idle_tick_seconds=_perception_cfg.idle_watchdog_tick_seconds,
                        agent_id=_agent.id,
                    )
                    _per_ctrl.transition_to(_initial, trigger="init")
                    await _per_ctrl.start()
                    _registry.register(_agent.id, _per_ctrl)
                    logger.info(
                        "AD-733c-5: per-agent controller wired agent=%s "
                        "initial=%s",
                        _agent.id, _initial.value,
                    )
                runtime.perception_engagement_registry = _registry
                # Back-compat: if there's at least one per-agent
                # controller, repoint the singleton to the primary so
                # legacy code keeps working with the same instance the
                # registry returns.
                _primary = select_primary_controller(_registry)
                if _primary is not None:
                    runtime.perception_mode_controller = _primary
                logger.info(
                    "AD-733c-5: engagement registry wired (%d per-agent controllers)",
                    len(_registry),
                )
            except Exception:
                logger.warning(
                    "AD-733c-5: engagement registry wiring failed; "
                    "falling back to legacy singleton",
                    exc_info=True,
                )
                runtime.perception_engagement_registry = None

            if getattr(_perception_cfg, "proactive_observer_enabled", False):
                from probos.perception.observer import (
                    ProactiveBudget,
                    ProactiveVisionObserver,
                )
                observer = ProactiveVisionObserver(
                    runtime,
                    budget=ProactiveBudget(
                        max_emissions_per_session=_perception_cfg.proactive_max_emissions,
                        min_dwell_seconds=_perception_cfg.proactive_dwell_seconds,
                        novelty_threshold=_perception_cfg.proactive_novelty_threshold,
                    ),
                )
                consumer.wire_proactive_observer(observer)
                runtime.vision_observer = observer
                logger.info("AD-733b: ProactiveVisionObserver wired")
            else:
                runtime.vision_observer = None
        else:
            runtime.vision_consumer = None
            runtime.vision_observer = None
            runtime.perception_mode_controller = None
            runtime.perception_engagement_registry = None
    except Exception:
        logger.warning(
            "AD-733a: VisionConsumer wiring failed; "
            "vision_observation intents will be silently dropped",
            exc_info=True,
        )

    # AD-743: ConversationPacingScheduler wiring (default-OFF transitional).
    try:
        _avatars_cfg = getattr(runtime.config, "avatars", None)
        if _avatars_cfg is not None and getattr(
            _avatars_cfg, "pacing_enabled", False
        ):
            from probos.cognitive.dm.pacing_scheduler import (
                ConversationPacingScheduler,
            )
            _scheduler = ConversationPacingScheduler(runtime)
            await _scheduler.start()
            runtime.conversation_pacing_scheduler = _scheduler
            logger.info(
                "AD-743: ConversationPacingScheduler wired (pacing_enabled=True)"
            )
        else:
            runtime.conversation_pacing_scheduler = None
    except Exception:
        logger.warning(
            "AD-743: ConversationPacingScheduler wiring failed; "
            "[FOLLOW_UP] markers will be silently stripped",
            exc_info=True,
        )
        runtime.conversation_pacing_scheduler = None

    # AD-1393 S1b (#1973): which cycle made each Ward Room post and thread; added before the NATS wiring below.
    _wire_cycle_post_recorder(runtime=runtime)

    # AD-637d: System Events subscription wiring (stream ensured in startup/nats.py)
    # Placed after ALL add_event_listener() calls (game completion, Counselor, etc.)
    # so _setup_nats_event_subscriptions() catches every registered listener.
    if getattr(runtime, 'nats_bus', None) and runtime.nats_bus.connected:
        runtime._setup_nats_event_subscriptions()
        logger.info("AD-637d: SYSTEM_EVENTS %d listeners wired to NATS",
                    len(runtime._event_listeners))

    # AD-697: discover and run any installed overlay extensions.
    # Pure OSS plumbing — no-op when no overlay is installed. Failures
    # degrade silently so a broken overlay can never block the OSS
    # runtime from finishing finalize.
    try:
        from probos.extensions.overlay import discover_extensions, run_finalize_hooks
        discover_extensions()
        await run_finalize_hooks(runtime, config)
    except Exception:
        logger.warning(
            "AD-697: extension finalize phase failed; continuing OSS-only",
            exc_info=True,
        )

    # BF-907: every crew member's telemetry trust equals its header trust.
    try:
        from probos.startup.trust_identity import verify_crew_trust_identity

        await verify_crew_trust_identity(
            trust_network=runtime.trust_network,
            identity_registry=runtime.identity_registry,
            registry=runtime.registry,
            telemetry=runtime.introspective_telemetry,
        )
    except Exception:
        logger.warning("BF-907: the crew trust identity check failed to run; startup continues", exc_info=True)

    # AD-1270a step 2 (#1324): the Night Orders escalation receipt, from what finalization hands the runtime.
    record_activation(
        activation_receipts,
        lambda: night_orders_escalation_receipt(
            runtime, night_orders_mgr=night_orders_mgr, ward_room_router=ward_room_router
        ),
    )

    logger.info("Startup [finalize]: complete")
    return FinalizationResult(
        conn_manager=conn_manager,
        night_orders_mgr=night_orders_mgr,
        watch_manager=watch_manager,
        proactive_loop=proactive_loop,
        ward_room_router=ward_room_router,
        self_mod_manager=self_mod_manager,
        dream_adapter=dream_adapter,
    )
