"""Phase 7: Communication & services — tasks, ward room, skills, ACM, ontology (AD-517).

Creates the persistent task store, workforce engine, Ward Room, assignment
service, bridge alerts, cognitive journal, skill framework, Agent Capital
Management, and vessel ontology.  Also wires ship commissioning (AD-441b)
and deferred crew birth certificates.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Literal

from probos.events import EventType
from probos.startup.results import CommunicationResult
from probos.types import Priority

if TYPE_CHECKING:
    from probos.approval_authority import ApprovalAuthorityStore
    from probos.config import SystemConfig
    from probos.continue_extension_permits import SqliteContinueExtensionPermitStore
    from probos.decision_pre_clearance import DecisionPreClearanceStore
    from probos.execution.command_approvals import SqliteCommandApprovalStore  # AD-1328 S2b
    from probos.identity import AgentIdentityRegistry
    from probos.mesh.intent import IntentBus
    from probos.protocols import EventLogQueryAuditSink, EventLogReaderProtocol
    from probos.security.secret_masking import SecretMasker
    from probos.substrate.registry import AgentRegistry
    from probos.tools.event_log_access import EventLogCaller
    from probos.tools.registry import ToolRegistry
    from probos.tools.work_item_pull_tool import PullResourceResolver
    from probos.workforce import BookableResource, WorkItemStore

logger = logging.getLogger(__name__)


async def _noop_handler(**kwargs: Any) -> None:
    """Placeholder handler for ontology-seeded tools.

    AD-423c will replace these with real service bindings during
    onboarding when ToolContext is established.
    """
    return None


def _register_event_log_query_tool(
    *,
    tool_registry: "ToolRegistry",
    enabled: bool,
    event_log_reader: "EventLogReaderProtocol | None",
    event_log_audit_sink: "EventLogQueryAuditSink | None",
    oracle: Any = None,
) -> None:
    """AD-1129; AD-1400 slice A: the tool reads through ``oracle``, which is given the governed read here."""
    if (
        not enabled
        or event_log_reader is None
        or event_log_audit_sink is None
        or tool_registry.get("event_log_query") is not None
    ):
        return
    from probos.tools.event_log_access import EVENT_LOG_DEPARTMENTS, EVENT_LOG_RANK_PERMISSIONS
    from probos.tools.event_log_query_tool import EventLogQueryTool, GovernedEventLogRead

    if oracle is not None:
        oracle.attach_event_log_read(
            GovernedEventLogRead(reader=event_log_reader, audit_sink=event_log_audit_sink).read
        )
    tool_registry.register(
        EventLogQueryTool(
            reader=event_log_reader,
            audit_sink=event_log_audit_sink,
            oracle=oracle,
        ),
        provider="event_log",
        tags=[
            "event_log_query",
            "event_log",
            "diagnostics",
            "read_only",
        ],
        allowed_departments=EVENT_LOG_DEPARTMENTS,
        default_permissions=dict(EVENT_LOG_RANK_PERMISSIONS),
    )


def _event_log_caller_of(
    *, registry: "AgentRegistry", ontology: Any, trust_network: Any, tool_registry: "ToolRegistry",
) -> "Callable[[str], EventLogCaller | None]":
    """AD-1447 (#2320): who a Ward Room id is to the EventLog, or None for one that is no registered agent.

    The department and the rank are those of an agentic run, and the permission is the one that the tool registry finds
    on ``event_log_query``, the Captain's grants and switch-offs included: what the agent's own call of that tool has.
    """
    from probos.cognitive.agentic_dispatch import AgenticIdentityUnresolved, resolve_agentic_identity
    from probos.tools.event_log_access import EventLogCaller

    def caller_of(agent_id: str) -> EventLogCaller | None:
        try:
            identity = resolve_agentic_identity(
                agent_id=agent_id, agent_registry=registry, ontology=ontology, trust_network=trust_network,
            )
        except AgenticIdentityUnresolved:
            return None
        held = tool_registry.resolve_permission(
            agent_id, "event_log_query",
            agent_department=identity.department, agent_rank=identity.rank, agent_types=[identity.agent_type],
        )
        return EventLogCaller(actor_id=agent_id, department=identity.department, rank=identity.rank, held=held)

    return caller_of


def _attach_reply_sources(
    *,
    ward_room: Any,
    tool_registry: "ToolRegistry",
    event_log_reader: "EventLogReaderProtocol | None",
    event_log_audit_sink: "EventLogQueryAuditSink | None",
    records_store: Any,
    registry: "AgentRegistry",
    ontology: Any,
    trust_network: Any,
) -> None:
    """AD-1443, AD-1447 (#2320): give the Ward Room what a reply can name as its source beside a post.

    A record is read under BF-679's reader identity. An event is read by the governed read, for the caller that the
    reader's own ``event_log_query`` would see; on a vessel without that tool no event can be named.
    """
    if ward_room is None or ontology is None:
        return
    from probos.cognitive.oracle_service import make_reader_identity_resolver
    from probos.tools.event_log_query_tool import GovernedEventLogRead
    from probos.ward_room.origins import EventOrigins, RecordOrigins

    events: EventOrigins | None = None
    if (
        event_log_reader is not None
        and event_log_audit_sink is not None
        and trust_network is not None
        and tool_registry.get("event_log_query") is not None
    ):
        events = EventOrigins(
            read=GovernedEventLogRead(reader=event_log_reader, audit_sink=event_log_audit_sink).read_event,
            caller_of=_event_log_caller_of(
                registry=registry, ontology=ontology, trust_network=trust_network, tool_registry=tool_registry,
            ),
        )
    if records_store is None and events is None:
        return
    ward_room.attach_record_origins(
        RecordOrigins(
            records=records_store,
            reader_of=make_reader_identity_resolver(registry=registry, ontology=ontology),
            events=events,
        ),
    )


def _register_oracle_query_tool(
    *,
    tool_registry: "ToolRegistry",
    enabled: bool,
    oracle: Any,
) -> None:
    """AD-1139: register the read-only Oracle consult tool (default-OFF).

    Mirrors :func:`_register_event_log_query_tool` in shape. Two differences,
    both deliberate: the grant covers **all six departments** — a commons that
    excludes half the ship is not a commons, and a narrower grant would
    silently starve some crew children of Σ — and ``ensign`` holds ``read``
    upward, because the crew children this exists for are ensigns.
    """
    if (
        not enabled
        or oracle is None
        or tool_registry.get("oracle_query") is not None
    ):
        return
    from probos.tools.oracle_query_tool import OracleQueryTool

    tool_registry.register(
        OracleQueryTool(oracle=oracle),
        provider="oracle",
        tags=[
            "oracle_query",
            "oracle",
            "knowledge",
            "read_only",
        ],
        allowed_departments=(
            "engineering",
            "science",
            "medical",
            "security",
            "operations",
            "bridge",
        ),
        default_permissions={
            "ensign": "read",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )


def _register_read_record_tool(
    *,
    tool_registry: "ToolRegistry",
    enabled: bool,
    records_store: Any,
    registry: "AgentRegistry",
    ontology: Any,
    secret_masker_fn: Callable[[], SecretMasker | None] | None = None,  # BF-1139: the tool asks it at each call
) -> None:
    """BF-1015 S1 (#1904): register ``read_record`` beside ``oracle_query`` (default-OFF; the same flag).

    The read half of a records search: ``oracle_query`` names a records entry's path and ``read_record`` reads it whole,
    so one flag offers both. The same six departments and rank grants as ``oracle_query`` (read from ``ensign``
    upward). The reader resolver is BF-679's
    :func:`probos.cognitive.oracle_service.make_reader_identity_resolver`, as ``publish_finding`` uses it. Without a
    records store, an agent registry or an ontology there is nothing to read or no reader to name, so it is skipped.
    """
    if (
        not enabled
        or records_store is None
        or registry is None
        or ontology is None
        or tool_registry.get("read_record") is not None
    ):
        return
    from probos.cognitive.oracle_service import make_reader_identity_resolver
    from probos.tools.read_record_tool import ReadRecordTool

    tool_registry.register(
        ReadRecordTool(
            records_store=records_store,
            secret_masker_fn=secret_masker_fn,
            reader_resolver=make_reader_identity_resolver(registry=registry, ontology=ontology),
        ),
        provider="records",
        tags=["read_record", "records", "knowledge", "read_only"],
        allowed_departments=("engineering", "science", "medical", "security", "operations", "bridge"),
        default_permissions={
            "ensign": "read",
            "lieutenant": "read",
            "commander": "read",
            "senior_officer": "read",
        },
    )


def _register_publish_finding_tool(
    *,
    tool_registry: "ToolRegistry",
    enabled: bool,
    records_store: Any,
    registry: "AgentRegistry",
    ontology: Any,
    source_node: str,
    max_per_hour: int,
    max_content_chars: int,
    max_per_hour_ship: int = 40,
    quality_engine: Any = None,
    similarity_threshold: float = 0.8,
    staleness_hours: float = 72.0,
    max_scan_entries: int = 20,
) -> None:
    """AD-1140: register the governed commons-write tool (default-OFF).

    Mirrors :func:`_register_oracle_query_tool` — the same six departments, for
    the same two reasons: a commons that excludes half the ship is not a
    commons, and a narrower grant would corrupt the AD-1143 ablation by
    measuring "some agents had Σ" instead of "Σ vs no Σ". ``ensign`` holds
    ``write`` upward because the crew children this exists for are ensigns; the
    DD-7 bounds carried in the constructor are the actual governance
    instrument.

    The callsign resolver is BF-679's
    :func:`probos.cognitive.oracle_service.make_reader_identity_resolver`,
    reused rather than duplicated so an agent authors a record under exactly the
    identity Oracle Tier 2 later resolves it back to. Without an ontology there
    is no authoritative ``agent_id -> callsign`` translation, so registration is
    skipped rather than authoring records under an unproven identity.
    """
    if (
        not enabled
        or records_store is None
        or registry is None
        or ontology is None
        or tool_registry.get("publish_finding") is not None
    ):
        return
    from probos.cognitive.oracle_service import make_reader_identity_resolver
    from probos.tools.publish_finding_tool import PublishFindingTool

    tool_registry.register(
        PublishFindingTool(
            records_store=records_store,
            callsign_resolver=make_reader_identity_resolver(
                registry=registry, ontology=ontology,
            ),
            source_node=source_node,
            max_per_hour=max_per_hour,
            max_per_hour_ship=max_per_hour_ship,
            max_content_chars=max_content_chars,
            quality_engine=quality_engine,
            similarity_threshold=similarity_threshold,
            staleness_hours=staleness_hours,
            max_scan_entries=max_scan_entries,
        ),
        provider="records",
        tags=[
            "publish_finding",
            "records",
            "knowledge",
            "write",
        ],
        allowed_departments=(
            "engineering",
            "science",
            "medical",
            "security",
            "operations",
            "bridge",
        ),
        default_permissions={
            "ensign": "write",
            "lieutenant": "write",
            "commander": "write",
            "senior_officer": "write",
        },
    )


def _register_work_item_pull_tools(
    *,
    tool_registry: ToolRegistry,
    work_item_store: WorkItemStore | None,
    pull_resource_resolver: PullResourceResolver | None,
) -> None:
    if work_item_store is None or not callable(pull_resource_resolver):
        return
    from probos.tools.work_item_pull_tool import ClaimWorkItemTool, DiscoverWorkItemsTool

    for tool_class, permission in (
        (DiscoverWorkItemsTool, "read"), (ClaimWorkItemTool, "write"),
    ):
        tool = tool_class(
            store=work_item_store, pull_resource_resolver=pull_resource_resolver,
        )
        if tool_registry.get(tool.tool_id) is not None:
            continue
        tool_registry.register(
            tool,
            provider="workforce",
            tags=[tool.tool_id, "workforce", permission],
            allowed_departments=(
                "engineering", "science", "medical", "security", "operations", "bridge",
            ),
            default_permissions={
                "ensign": permission,
                "lieutenant": permission,
                "commander": permission,
                "senior_officer": permission,
            },
        )


async def _start_approval_authority_store(
    config: "SystemConfig", data_dir: Path,
) -> "ApprovalAuthorityStore | None":
    """AD-1213: the Captain's expiring approval-authority records; None while off."""
    if not config.approval_inbox.delegated_approvals_enabled:
        return None
    from probos.approval_authority import ApprovalAuthorityStore

    store = ApprovalAuthorityStore(db_path=str(data_dir / "approval_authority.db"))
    await store.start()
    logger.info("AD-1213: approval-authority store started")
    return store


async def _start_decision_pre_clearance_store(
    config: "SystemConfig", data_dir: Path,
) -> "DecisionPreClearanceStore | None":
    """AD-1214: the Captain's decision pre-clearances; None unless both flags are on."""
    inbox = config.approval_inbox
    if not (inbox.delegated_approvals_enabled and inbox.decision_pre_clearance_enabled):
        return None
    from probos.decision_pre_clearance import DecisionPreClearanceStore

    store = DecisionPreClearanceStore(db_path=str(data_dir / "decision_pre_clearances.db"))
    await store.start()
    logger.info("AD-1214: decision pre-clearance store started")
    return store


async def _start_continue_extension_permit_store(
    config: "SystemConfig", data_dir: Path,
) -> "SqliteContinueExtensionPermitStore | None":
    """AD-1323: the costed continue-extension permits; None unless fully armed."""
    agentic = config.dm_agentic
    if getattr(agentic, "enabled", False) is not True:
        return None
    from probos.cognitive.costed_continue_ask import continue_extension_armed

    if not continue_extension_armed(
        agentic,
        promote_after_seconds=agentic.promote_to_task_after_seconds,
        token_budget=agentic.token_budget,
    ):
        return None
    from probos.continue_extension_permits import SqliteContinueExtensionPermitStore

    store = SqliteContinueExtensionPermitStore(
        db_path=str(data_dir / "continue_extension_permits.db"),
        ttl_seconds=agentic.economic_judgment.continue_extension.permit_ttl_seconds,
    )
    await store.start()
    logger.info("AD-1323: continue-extension permit store started")
    return store


async def _start_command_approval_store(
    config: "SystemConfig", data_dir: Path,
) -> "SqliteCommandApprovalStore | None":
    """AD-1328 S2b: command approvals; None unless execution.command_policy has rules,
    so a runtime without a policy creates no database (zero-config boot unchanged)."""
    if not config.execution.command_policy.rules:
        return None
    from probos.execution.command_approvals import SqliteCommandApprovalStore

    store = SqliteCommandApprovalStore(db_path=str(data_dir / "command_approvals.db"))
    await store.start()
    logger.info("AD-1328: command approval store started")
    return store


async def init_communication(
    *,
    config: "SystemConfig",
    data_dir: Path,
    checkpoint_dir: Path,
    registry: "AgentRegistry",
    identity_registry: "AgentIdentityRegistry | None",
    episodic_memory: Any,
    hebbian_router: Any,
    emit_event_fn: Callable[..., Any],
    process_natural_language_fn: Callable[..., Any],
    register_workforce_resources_fn: Callable[..., Any],
    journal_prune_loop_fn: Callable[[], Any],
    event_log_reader: "EventLogReaderProtocol | None",
    event_log_audit_sink: "EventLogQueryAuditSink | None",
    background_register: Callable[[asyncio.Task], None] | None = None,
    nats_bus: Any = None,  # AD-637c: NATS event bus for JetStream ward room dispatch
    oracle: Any = None,  # AD-1139: OracleService for the read-only consult tool
    records_store: Any = None,  # AD-1140: RecordsStore for the commons-write tool
    secret_masker_fn: Callable[[], SecretMasker | None] | None = None,  # BF-1139 (#1754): for read_record
    notebook_quality_engine: Any = None,  # AD-1140: AD-555 quality metrics sink
    pull_resource_resolver: Callable[
        [str, Literal["discover", "claim", "assign", "resume"], bool],
        BookableResource | None,
    ] | None = None,
    admission: object = None,  # AD-1346 M3e4d6 (D322): the shadow admission service or None, handed to the capability request store and, from AD-1346 M3e4d8 (D336), to the work item store
    vessel_clock: Any = None,  # BF-1180 (#2337): the runtime's VesselClock, for the Ward Room's retention age
    trust_network: Any = None,  # AD-1447 (#2320): the rank of a reader of events; None: no reply can name an event
) -> CommunicationResult:
    """Start communication services, scheduling, and identity commissioning.

    Returns a CommunicationResult with all created services.
    """
    logger.info("Startup [communication]: starting")

    # --- Persistent Task Store (Phase 25a) ---
    persistent_task_store = None
    if config.persistent_tasks.enabled:
        from probos.persistent_tasks import PersistentTaskStore

        persistent_task_store = PersistentTaskStore(
            db_path=str(data_dir / "scheduled_tasks.db"),
            emit_event=emit_event_fn,
            process_fn=process_natural_language_fn,
            tick_interval=config.persistent_tasks.tick_interval_seconds,
            checkpoint_dir=checkpoint_dir,
        )
        await persistent_task_store.start()
        logger.info("persistent-task-store started")
    else:
        # Fallback: still scan checkpoints for logging (original AD-405 behavior)
        from probos.cognitive.checkpoint import scan_checkpoints

        stale = scan_checkpoints(checkpoint_dir)
        if stale:
            logger.info(
                "Found %d incomplete DAG checkpoint(s) from previous session",
                len(stale),
            )
            for cp in stale:
                completed = sum(
                    1 for s in cp.node_states.values()
                    if s.get("status") == "completed"
                )
                logger.info(
                    "  - DAG %s: '%s' (%d/%d nodes completed)",
                    cp.dag_id[:8], cp.source_text[:60],
                    completed, len(cp.node_states),
                )

    # --- Workforce Scheduling Engine (AD-496) ---
    work_item_store = None
    if config.workforce.enabled:
        from probos.workforce import WorkItemStore

        work_item_store = WorkItemStore(
            db_path=str(data_dir / "workforce.db"),
            emit_event=emit_event_fn,
            tick_interval=config.workforce.tick_interval_seconds,
            config={
                "custom_work_types": config.workforce.custom_work_types,
                "custom_templates": config.workforce.custom_templates,
                "completion_calibration": (
                    config.dm_agentic.economic_judgment.completion_calibration.model_dump()
                ),
            },
            pull_resource_resolver=pull_resource_resolver,
            admission=admission,  # AD-1346 M3e4d8 (D336): the work item store's check; None checks nothing
        )
        await work_item_store.start()
        logger.info("workforce-scheduling-engine started")

    # --- Ward Room (AD-407) ---
    ward_room = None
    if config.ward_room.enabled:
        from probos.ward_room import WardRoomService

        # Ward room event emitter — routes to WebSocket + JetStream (AD-637c).
        # When NATS is connected, events publish to JetStream for durable delivery.
        # When NATS is disconnected, falls back to create_task direct dispatch.
        _ward_room_router_ref: list[Any] = [None]  # mutable ref for fallback path only

        # AD-616: Semaphore bounds concurrent route_event() calls (fallback path only)
        _ward_room_semaphore = asyncio.Semaphore(
            getattr(config.ward_room, 'router_concurrency_limit', 10)
        )

        # AD-637c: Task set holds references to publish tasks (prevents GC + silent loss)
        _wardroom_publish_tasks: set[asyncio.Task] = set()

        def _ward_room_emit(event_type: str, data: dict) -> None:
            # Step 1: Always emit to WebSocket (synchronous)
            emit_event_fn(event_type, data)

            # Step 2: Route to WardRoomRouter via NATS or fallback
            if nats_bus and nats_bus.connected:
                # AD-637c: JetStream publish — durable, ordered, backpressure-aware
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    logger.warning("AD-637c: Ward room emit called outside event loop, skipping NATS publish")
                    return
                # Coerce EventType enum to string value (Python 3.11+ str(enum) returns name, not value)
                event_str = event_type.value if hasattr(event_type, 'value') else str(event_type)
                payload = {"event_type": event_str, **data}
                subject = f"wardroom.events.{event_str}"
                # AD-637f: Priority header for observability
                _author = data.get("author_id", "")
                _mentions = data.get("mentions", [])
                _is_captain = _author == "captain"
                _was_mentioned = "captain" in [
                    m.lower() for m in _mentions if isinstance(m, str)
                ]
                _priority = Priority.classify(
                    is_captain=_is_captain,
                    was_mentioned=_was_mentioned,
                )
                headers = {"X-Priority": _priority.value}
                task = loop.create_task(nats_bus.js_publish(subject, payload, headers=headers))
                _wardroom_publish_tasks.add(task)
                task.add_done_callback(_wardroom_publish_tasks.discard)
            else:
                # Fallback: direct dispatch via create_task (original behavior)
                router = _ward_room_router_ref[0]
                if router:
                    async def _bounded_route() -> None:
                        async with _ward_room_semaphore:
                            await router.route_event_coalesced(event_type, data)
                    asyncio.create_task(_bounded_route())

        ward_room = WardRoomService(
            db_path=str(data_dir / "ward_room.db"),
            emit_event=_ward_room_emit,
            episodic_memory=episodic_memory,
            hebbian_router=hebbian_router,
            identity_registry=identity_registry,  # BF-103
            vessel_clock=vessel_clock,  # BF-1180
        )
        await ward_room.start()
        # Stash the mutable ref so finalize phase can wire the router
        ward_room._ward_room_router_ref = _ward_room_router_ref  # type: ignore[attr-defined]
        logger.info("ward-room started")

        # AD-425: Auto-subscribe crew agents to department + All Hands channels
        from probos.cognitive.standing_orders import get_department
        from probos.crew_utils import is_crew_agent

        wr_channels = await ward_room.list_channels()
        all_hands_id = None
        proposals_ch_id = None
        recreation_ch_id = None
        creative_ch_id = None
        dept_channel_map: dict[str, str] = {}
        for ch in wr_channels:
            if ch.name == "All Hands":
                all_hands_id = ch.id
            elif ch.name == "Improvement Proposals":
                proposals_ch_id = ch.id
            elif ch.name == "Recreation":
                recreation_ch_id = ch.id
            elif ch.name == "Creative":
                creative_ch_id = ch.id
            elif ch.channel_type == "department" and ch.department:
                dept_channel_map[ch.department] = ch.id

        # AD-621: Pre-compute agent_types that report to captain (bridge officers).
        # OntologyLoader is used because VesselOntologyService isn't created yet.
        _ad621_bridge_agents: set[str] = set()
        try:
            from probos.ontology.loader import OntologyLoader as _OntLoader

            _ont_dir = Path(__file__).resolve().parent.parent.parent.parent / "config" / "ontology"
            if _ont_dir.exists():
                _ont_loader = _OntLoader(_ont_dir)
                await _ont_loader.initialize()
                for _atype, _assignment in _ont_loader.assignments.items():
                    _post = _ont_loader.posts.get(_assignment.post_id)
                    if _post and _post.reports_to == "captain":
                        _ad621_bridge_agents.add(_atype)
        except Exception:
            pass  # Graceful degradation — no cross-dept subscriptions

        for agent in registry.all():
            if not is_crew_agent(agent):
                continue
            dept = get_department(agent.agent_type)
            if dept and dept in dept_channel_map:
                await ward_room.subscribe(agent.id, dept_channel_map[dept])
            # AD-621: Bridge officers (reports_to: captain) get all department channels.
            # Channel visibility is about observation (being in the room),
            # not capability access — separate concern from clearance.
            # Ontology service isn't created yet, so use OntologyLoader directly.
            if _ad621_bridge_agents and agent.agent_type in _ad621_bridge_agents:
                for dept_ch_id in dept_channel_map.values():
                    await ward_room.subscribe(agent.id, dept_ch_id)
            if all_hands_id:
                await ward_room.subscribe(agent.id, all_hands_id)
            if proposals_ch_id:
                await ward_room.subscribe(agent.id, proposals_ch_id)
            # AD-526a: Subscribe all crew to social channels
            if recreation_ch_id:
                await ward_room.subscribe(agent.id, recreation_ch_id)
            if creative_ch_id:
                await ward_room.subscribe(agent.id, creative_ch_id)

        # AD-416: Start Ward Room pruning loop
        archive_dir = data_dir / "ward_room_archive"
        await ward_room.start_prune_loop(config.ward_room, archive_dir)

        # AD-485: Archive old DM messages periodically
        async def _dm_archive_loop() -> None:
            while True:
                await asyncio.sleep(3600)
                try:
                    archived = await ward_room.archive_dm_messages(max_age_hours=24)
                    if archived:
                        logger.info("Archived %d old DM messages", archived)
                except Exception as e:
                    logger.debug("DM archival failed: %s", e)

        # BF-881 (#1452): hold the task and register it as the journal task below is, so
        # the AD-824 sweep cancels it at shutdown; it was fire-and-forget and outlived
        # the runtime.
        _dm_archive_task = asyncio.create_task(
            _dm_archive_loop(), name="ward-room-dm-archive-loop"
        )
        if background_register is not None:
            background_register(_dm_archive_task)

    # --- Assignment Service (AD-408) ---
    assignment_service = None
    if config.assignments.enabled:
        from probos.assignment import AssignmentService

        assignment_service = AssignmentService(
            db_path=str(data_dir / "assignments.db"),
            emit_event=emit_event_fn,
            ward_room=ward_room,
        )
        await assignment_service.start()
        logger.info("assignment-service started")

    # --- Bridge Alerts (AD-410) ---
    bridge_alerts = None
    if config.bridge_alerts.enabled and ward_room:
        from probos.bridge_alert_state import STATE_FILENAME
        from probos.bridge_alerts import BridgeAlertService

        bridge_alerts = BridgeAlertService(
            cooldown_seconds=config.bridge_alerts.cooldown_seconds,
            trust_drop_threshold=config.bridge_alerts.trust_drop_threshold,
            trust_drop_alert_threshold=config.bridge_alerts.trust_drop_alert_threshold,
            resolve_clean_period=config.bridge_alerts.resolve_clean_period,
            default_dismiss_duration=config.bridge_alerts.default_dismiss_duration,
            divergence_similarity_band=config.bridge_alerts.divergence_similarity_band,
            divergence_standing_period=config.bridge_alerts.divergence_standing_period,
            state_path=data_dir / STATE_FILENAME,  # BF-1017 S4 (#1909): read at construction
        )
        logger.info("bridge-alerts started")

    # --- Clearance Grant Store (AD-622) ---
    clearance_grant_store = None
    from probos.clearance_grants import ClearanceGrantStore

    clearance_grant_store = ClearanceGrantStore(
        db_path=str(data_dir / "clearance_grants.db"),
    )
    await clearance_grant_store.start()
    logger.info("clearance-grant-store started")

    # --- Clinical Notes Store (AD-904) ---
    from probos.cognitive.clinical_notes_store import ClinicalNotesStore

    clinical_notes_store = ClinicalNotesStore(
        db_path=str(data_dir / "clinical_notes.db"),
    )
    await clinical_notes_store.start()
    logger.info("clinical-notes-store started")

    # --- Capability Request Store (AD-853) ---
    from probos.capability_request import CapabilityRequestStore

    capability_request_store = CapabilityRequestStore(
        db_path=str(data_dir / "capability_requests.db"),
        emit_event=emit_event_fn,
        admission=admission,  # AD-1346 M3e4d6 (D322): the capability request store's two checks
    )
    await capability_request_store.start()
    logger.info("capability-request-store started")

    # --- Fault Report Store (AD-1169) ---
    # The crew could already say "I need a capability I don't have"; this is
    # where "what I have is broken" lands. Unconditional and cheap: an empty
    # store costs one SQLite file and no work until a fault is filed.
    from probos.fault_report import FaultReportStore

    fault_report_store = FaultReportStore(
        db_path=str(data_dir / "fault_reports.db"),
        emit_event=emit_event_fn,
    )
    await fault_report_store.start()
    logger.info("fault-report-store started")

    # --- Skill Request Store (AD-906) ---
    # Gated dark behind config.skill_requests.enabled (Pydantic default False):
    # when off, no store is constructed and the router returns 503.
    skill_request_store = None
    if config.skill_requests and config.skill_requests.enabled:
        from probos.skill_request import SkillRequestStore

        skill_request_store = SkillRequestStore(
            db_path=str(data_dir / "skill_requests.db"),
            emit_event=emit_event_fn,
        )
        await skill_request_store.start()
        logger.info("skill-request-store started (AD-906)")

    # --- Approval Authority Store (AD-1213) ---
    # Gated dark behind approval_inbox.delegated_approvals_enabled (Pydantic
    # default False): when off, no store exists and the Captain's controls 503.
    approval_authority_store = await _start_approval_authority_store(config, data_dir)

    # --- Decision Pre-Clearance Store (AD-1214) ---
    # Gated dark behind approval_inbox.decision_pre_clearance_enabled, which also
    # needs delegated_approvals_enabled (both default False): when off, no store
    # exists, every delegated decision notifies the Captain, and the routes 503.
    decision_pre_clearance_store = await _start_decision_pre_clearance_store(config, data_dir)
    continue_extension_permit_store = await _start_continue_extension_permit_store(config, data_dir)  # AD-1323

    # --- Tool Registry (AD-423a) ---
    from probos.tools.registry import ToolRegistry

    tool_registry = ToolRegistry()
    # Ontology seeding deferred until after VesselOntologyService init below

    # --- Cognitive Journal (AD-431) ---
    cognitive_journal = None
    if config.cognitive_journal.enabled:
        from probos.cognitive.journal import CognitiveJournal

        cognitive_journal = CognitiveJournal(
            db_path=str(data_dir / "cognitive_journal.db"),
        )
        await cognitive_journal.start()
        _journal_task = asyncio.create_task(
            journal_prune_loop_fn(), name="cognitive-journal-prune-loop"
        )
        if background_register is not None:
            background_register(_journal_task)
        logger.info("cognitive-journal started")

    # --- Knowledge Edge Store (AD-687) ---
    knowledge_edges = None
    if config.knowledge_edges.enabled:
        from probos.knowledge.edges import SQLiteKnowledgeEdgeStore

        knowledge_edges = SQLiteKnowledgeEdgeStore(
            db_path=str(data_dir / Path(config.knowledge_edges.db_path).name),
        )
        await knowledge_edges.start()
        logger.info("knowledge-edges started (db=%s)", knowledge_edges.db_path)

    # --- Skill Framework (AD-428) ---
    from probos.skill_framework import SkillRegistry, AgentSkillService

    skills_db = str(data_dir / "skills.db")
    skill_registry = SkillRegistry(db_path=skills_db)
    skill_service = AgentSkillService(db_path=skills_db, registry=skill_registry)
    await skill_registry.start()
    await skill_registry.register_builtins()
    await skill_service.start()
    logger.info("skill-framework started")

    # --- Cognitive Skill Catalog (AD-596a) ---
    from probos.cognitive.skill_catalog import CognitiveSkillCatalog

    skills_dir = Path(__file__).resolve().parent.parent.parent.parent / "config" / "skills"
    cognitive_catalog = CognitiveSkillCatalog(
        skills_dir=skills_dir,
        db_path=str(data_dir / "cognitive_skills.db"),
    )
    await cognitive_catalog.start()
    logger.info("cognitive-skill-catalog started")

    # --- Skill Grant Store (AD-983b) — per-agent cognitive-skill grants ---
    from probos.cognitive.skill_grants import SkillGrantStore

    skill_grant_store = SkillGrantStore(
        db_path=str(data_dir / "skill_grants.db"),
    )
    await skill_grant_store.start()
    cognitive_catalog.set_grant_store(skill_grant_store)
    logger.info("skill-grant-store started")

    # --- Intent Grant Store (AD-1005/AD-1007) — per-agent mesh-capability
    #     grants/restrictions. The authorization substrate the AD-1007 capability
    #     gate reads (conversational [MESH] path + agentic-loop mesh tools).
    from probos.cognitive.intent_grants import IntentGrantStore

    intent_grant_store = IntentGrantStore(
        db_path=str(data_dir / "intent_grants.db"),
    )
    await intent_grant_store.start()
    logger.info("intent-grant-store started")

    # --- Action Approval Store (AD-1154) — standing, TTL-bounded approvals for
    #     a specific tool ACTION shape, scoped to (agent, tool, action, scope).
    #     Neither ToolPermissionStore nor IntentGrantStore can express this: both
    #     key on a CAPABILITY (may this agent hold this tool / intent) and have
    #     no action or scope column. Read only by the AD-1154 approval-inbox
    #     wrapper; started unconditionally so a config flag flipped at runtime
    #     finds a live store, and empty ⇒ no rule matches ⇒ no behaviour change.
    from probos.tools.action_approvals import ActionApprovalStore

    action_approval_store = ActionApprovalStore(
        db_path=str(data_dir / "action_approvals.db"),
    )
    await action_approval_store.start()
    logger.info("action-approval-store started")

    # --- Command Approval Store (AD-1328 S2b) -- the Captain's decisions on escalated
    #     run_command calls and the runs they admitted. Only with policy rules.
    command_approval_store = await _start_command_approval_store(config, data_dir)

    # --- Lifecycle-hook bus (AD-1004 substrate / AD-1012 wiring) ---
    # Off by default (config.hooks.enabled=False) -> hook_bus stays None and the
    # dispatch path keeps its inline AD-1007 capability gate (byte-identical).
    # When enabled, the bus becomes the pluggable PreDispatch gate: the
    # capability gate is registered as the canonical reference handler, and
    # Capability-Pack hooks (#948) + a future consensus handler attach at the
    # same lifecycle point (most-restrictive-wins).
    hook_bus = None
    if config.hooks.enabled:
        from probos.hooks import HookBus, HookEvent
        from probos.hooks.handlers import make_capability_gate_handler

        hook_bus = HookBus()
        hook_bus.register(
            HookEvent.PRE_DISPATCH,
            make_capability_gate_handler(intent_grant_store),
            handler_id="capability_gate",
        )
        logger.info(
            "hook-bus wired (AD-1012): PreDispatch capability gate registered"
        )

    # --- Agent Capital Management (AD-427) ---
    from probos.acm import AgentCapitalService

    acm = AgentCapitalService(data_dir=data_dir)
    await acm.start()
    logger.info("acm started")

    # AD-441: Wire identity registry to ACM
    if acm and identity_registry:
        acm.set_identity_registry(identity_registry)

    # --- Vessel Ontology (AD-429a) ---
    ontology = None
    ontology_dir = Path(__file__).resolve().parent.parent.parent.parent / "config" / "ontology"
    if ontology_dir.exists():
        from probos.ontology import VesselOntologyService

        ontology = VesselOntologyService(ontology_dir, data_dir=data_dir)
        await ontology.initialize()
        # Wire all registered agents to their ontology posts
        for agent in registry.all():
            ontology.wire_agent(agent.agent_type, agent.id)
        logger.info("ontology initialized")
    if work_item_store is not None:  # BF-1076 (#2143 J7): registered once the ontology exists, which names each department
        await register_workforce_resources_fn(work_item_store, ontology=ontology)

    # --- AD-423a: Seed tool registry from ontology tool capabilities ---
    if ontology:
        from probos.tools.adapters import DirectServiceAdapter
        from probos.tools.protocol import ToolType

        for tc in ontology.get_tool_capabilities():
            _type_map = {
                "ship_computer": ToolType.INFRA_SERVICE,
                "ward_room": ToolType.COMMUNICATION,
                "dreaming_engine": ToolType.INFRA_SERVICE,
            }
            adapter = DirectServiceAdapter(
                tool_id=tc.id,
                name=tc.name,
                description=tc.description,
                handler=_noop_handler,
                tool_type=_type_map.get(tc.provider, ToolType.INFRA_SERVICE),
            )
            tool_registry.register(
                adapter,
                provider=tc.provider,
                tags=[tc.id, tc.provider],
            )

    # --- Tool Permission Store (AD-423b) ---
    from probos.tools.permissions import ToolPermissionStore

    tool_permission_store = ToolPermissionStore(
        db_path=str(data_dir / "tool_permissions.db"),
    )
    await tool_permission_store.start()
    tool_registry.set_permission_store(tool_permission_store)
    tool_registry.set_event_callback(emit_event_fn)

    _register_event_log_query_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_dispatch.orchestrator_enabled,
        event_log_reader=event_log_reader,
        event_log_audit_sink=event_log_audit_sink,
        oracle=oracle,  # AD-1400 slice A
    )
    _register_oracle_query_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.oracle_query_enabled,
        oracle=oracle,
    )
    _register_read_record_tool(  # BF-1015 S1: the read half of the records search, under the same flag
        tool_registry=tool_registry,
        secret_masker_fn=secret_masker_fn,
        enabled=config.agentic_tools.oracle_query_enabled,
        records_store=records_store,
        registry=registry,
        ontology=ontology,
    )
    _attach_reply_sources(
        ward_room=ward_room,
        tool_registry=tool_registry,
        event_log_reader=event_log_reader,
        event_log_audit_sink=event_log_audit_sink,
        records_store=records_store,
        registry=registry,
        ontology=ontology,
        trust_network=trust_network,  # AD-1447: from the runtime
    )
    _register_publish_finding_tool(
        tool_registry=tool_registry,
        enabled=config.agentic_tools.publish_finding_enabled,
        records_store=records_store,
        registry=registry,
        ontology=ontology,
        source_node=config.federation.node_id,
        max_per_hour=config.agentic_tools.publish_finding_max_per_hour,
        max_per_hour_ship=config.agentic_tools.publish_finding_max_per_hour_ship,
        max_content_chars=config.agentic_tools.publish_finding_max_content_chars,
        quality_engine=notebook_quality_engine,
        similarity_threshold=config.records.notebook_similarity_threshold,
        staleness_hours=config.records.notebook_staleness_hours,
        max_scan_entries=config.records.notebook_max_scan_entries,
    )
    _register_work_item_pull_tools(
        tool_registry=tool_registry,
        work_item_store=work_item_store,
        pull_resource_resolver=pull_resource_resolver,
    )
    logger.info("tool-permission-store started")

    logger.info("tool-registry started (%d tools)", tool_registry.count())

    # --- Ship Commissioning (AD-441b) ---
    if ontology and identity_registry:
        vi = ontology.get_vessel_identity()
        # AD-499: route ontology-supplied vessel name through ShipNamingPolicy
        chosen_vessel_name = vi.name
        if config.naming.enabled:
            from probos.naming import ShipNamingPolicy
            ship_policy = ShipNamingPolicy()
            decision = ship_policy.select(
                instance_id=vi.instance_id,
                override_name=config.naming.captain_ship_override or vi.name,
            )
            chosen_vessel_name = decision.name
            try:
                emit_event_fn(EventType.SHIP_NAMED, {
                    "vessel_name": decision.name,
                    "source": decision.source,
                    "instance_id": vi.instance_id,
                })
            except Exception:
                logger.warning("AD-499: SHIP_NAMED emit failed", exc_info=True)
        await identity_registry.start(
            instance_id=vi.instance_id,
            vessel_name=chosen_vessel_name,
            version=config.system.version,
        )

        # AD-441c: Issue deferred crew birth certificates
        from probos.crew_utils import is_crew_agent as _is_crew

        for agent in registry.all():
            if _is_crew(agent, ontology) and not getattr(agent, 'did', ''):
                try:
                    from probos.cognitive.standing_orders import get_department as _get_dept

                    dept = ontology.get_agent_department(agent.agent_type) or ""
                    post = ontology.get_post_for_agent(agent.agent_type)
                    post_id = post.id if post else ""
                    if not dept:
                        dept = _get_dept(agent.agent_type) or "unassigned"

                    _callsign = getattr(agent, 'callsign', '') or agent.agent_type
                    cert = await identity_registry.resolve_or_issue(
                        slot_id=agent.id,
                        agent_type=agent.agent_type,
                        callsign=_callsign,
                        instance_id=vi.instance_id,
                        vessel_name=vi.name,
                        department=dept,
                        post_id=post_id,
                        baseline_version=config.system.version,
                    )
                    agent.sovereign_id = cert.agent_uuid
                    agent.did = cert.did
                except Exception as e:
                    logger.debug("Deferred identity skipped for %s: %s", agent.id, e)

    # --- Wire ontology ↔ skill service (AD-429b) ---
    if ontology and skill_service:
        ontology.set_skill_service(skill_service)

    logger.info("Startup [communication]: complete")
    return CommunicationResult(
        persistent_task_store=persistent_task_store,
        work_item_store=work_item_store,
        ward_room=ward_room,
        assignment_service=assignment_service,
        bridge_alerts=bridge_alerts,
        cognitive_journal=cognitive_journal,
        knowledge_edges=knowledge_edges,
        skill_registry=skill_registry,
        skill_service=skill_service,
        acm=acm,
        ontology=ontology,
        clearance_grant_store=clearance_grant_store,
        clinical_notes_store=clinical_notes_store,
        capability_request_store=capability_request_store,
        fault_report_store=fault_report_store,
        skill_request_store=skill_request_store,
        tool_registry=tool_registry,
        tool_permission_store=tool_permission_store,
        cognitive_skill_catalog=cognitive_catalog,
        skill_grant_store=skill_grant_store,
        intent_grant_store=intent_grant_store,
        action_approval_store=action_approval_store,
        hook_bus=hook_bus,
        approval_authority_store=approval_authority_store,
        decision_pre_clearance_store=decision_pre_clearance_store,
        continue_extension_permit_store=continue_extension_permit_store,  # AD-1323
        command_approval_store=command_approval_store,  # AD-1328 S2b
    )
