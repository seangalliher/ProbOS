"""Phase 4: Cognitive services — self-mod, feedback, memory, knowledge (AD-517).

Initializes the self-modification pipeline, episodic memory, feedback
engine, knowledge store, warm boot, records store, and strategy advisor.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from probos.startup.results import CognitiveServicesResult
from probos.substrate.identity import generate_pool_ids
from probos.substrate.vessel_clock import StasisInterval, VesselClock
from probos.utils import format_duration

if TYPE_CHECKING:
    from probos.cognitive.consultation import ConsultationProtocol
    from probos.cognitive.llm_client import BaseLLMClient
    from probos.cognitive.workflow_cache import WorkflowCache
    from probos.cognitive.working_memory import WorkingMemoryManager
    from probos.config import SystemConfig
    from probos.consensus.trust import TrustNetwork
    from probos.cycle_trace import CycleIdResolver
    from probos.mesh.intent import IntentBus
    from probos.mesh.routing import HebbianRouter
    from probos.security.secret_masking import SecretMasker
    from probos.substrate.event_log import EventLog
    from probos.substrate.pool import ResourcePool
    from probos.substrate.registry import AgentRegistry
    from probos.substrate.spawner import AgentSpawner

logger = logging.getLogger(__name__)

# AD-1340 R1: the sidecar file names, owned here (the stores are created here and
# ERASE reaches the files through the paths declared by wire_erasure_sidecar_paths).
ACTIVATION_TRACKER_DB = "activation_tracker.db"
PARTICIPANT_INDEX_DB = "participant_index.db"


def wire_erasure_sidecar_paths(episodic_memory: Any, data_dir: Path) -> None:
    """AD-1340 R1: declare the activation and participant-index files to episodic memory.

    Unconditional (not gated on ``activation_enabled`` or a successful store
    start), so ERASE can clear a store that has no open handle.
    """
    episodic_memory.set_erasure_sidecar_paths(
        activation_db_path=str(data_dir / ACTIVATION_TRACKER_DB),
        participant_index_db_path=str(data_dir / PARTICIPANT_INDEX_DB),
    )


def bind_episodic_memory_gates(
    episodic_memory: Any,
    config: "SystemConfig",
    emit_event_fn: Callable[..., Any] | None,
    *,
    cycle_registry: "CycleIdResolver | None" = None,
) -> None:
    """BF-984 (#1830): bind the store-time gates and AD-607's recall config to an EpisodicMemory.

    The one binding shared by startup (``init_cognitive_services``) and ``probos rebuild-episodic``, which builds its
    own memory. AD-610's storage gate only when ``config.storage_gate.enabled``; a gate that fails to construct is
    logged and the memory stores without it (log-and-degrade, as startup did). AD-607 (BF-938, #1680): the security
    config, the store gate and the event emitter, unconditionally and not wrapped, because an armed control that
    silently fails to bind is BF-938's defect. Every ``enforce_*`` flag defaults to False, so by default the recall
    verdict and the store gate only report (MEMORY_* events).
    """
    if config.storage_gate.enabled:
        try:
            from probos.cognitive.storage_gate import StorageGate as _StorageGate

            storage_gate = _StorageGate(
                config=config.storage_gate,
                emit_event_fn=emit_event_fn,
            )
            episodic_memory.set_storage_gate(storage_gate)
            logger.info("AD-610: StorageGate initialized and wired to EpisodicMemory")
        except Exception as exc:
            logger.warning(
                "AD-610: StorageGate failed to start: %s; continuing without write-time storage gating",
                exc,
            )

    from probos.cognitive.memory_security import MemorySecurityGate

    episodic_memory.set_security_config(config.security.memory)
    episodic_memory.set_security_gate(MemorySecurityGate(config.security.memory))
    episodic_memory.set_security_event_emitter(emit_event_fn)
    logger.info("AD-607: memory security config, store gate and event emitter bound to EpisodicMemory (BF-938)")
    # AD-1360 (#1828): the cycle-id registry store() checks a correlation id against, bound only when given. The
    # rebuild command passes none, so its episodes record "unchecked"; it writes wardroom_import, which AD-607b never
    # judges.
    if cycle_registry is not None:
        episodic_memory.set_cycle_registry(cycle_registry)


async def _run_one_migration(
    label: str,
    coro_factory: Callable[[], Any],
    timeout_s: float,
    success_template: str,
    noop_template: str,
    *,
    schema_store: Any | None = None,   # AD-818
    migration_id: str | None = None,   # AD-818
    version_hash: str | None = None,   # AD-818
    force_run: bool = False,           # BF-662
) -> None:
    """BF-295 (#748): wrap a single episodic-memory migration with start log,
    timeout, elapsed-time logging, and honest-degrade on failure.

    `coro_factory` is a zero-arg callable returning a fresh awaitable each call
    (so the helper does not consume an already-awaited coroutine).
    `success_template` is a printf-style format string consuming
    (migrated_count: int, elapsed_seconds: float).
    `noop_template` consumes (elapsed_seconds: float) and is logged when the
    migration completes successfully but reports zero migrated episodes.

    On `asyncio.TimeoutError`: WARNING + return (non-fatal).
    On any other exception: WARNING with `exc_info=True` + return (non-fatal).

    AD-818 (#751): when `schema_store`, `migration_id`, and `version_hash` are
    all set, skip the migration entirely (no scan) if the recorded schema
    version matches, and record the version on clean success (NOT on timeout or
    exception — a migration that does not complete must retry next boot).
    """
    # AD-818: short-circuit — recorded schema version matches → skip the scan.
    if (
        not force_run
        and schema_store is not None
        and migration_id is not None
        and version_hash is not None
    ):
        if await schema_store.is_current(migration_id, version_hash):
            logger.info(
                "%s: schema current (version %s) — skipping scan",
                label,
                version_hash,
            )
            return

    logger.info("%s: starting (timeout=%.0fs)", label, timeout_s)
    t0 = time.perf_counter()
    try:
        migrated = await asyncio.wait_for(coro_factory(), timeout=timeout_s)
        elapsed = time.perf_counter() - t0
        if migrated and migrated > 0:
            logger.info(success_template, migrated, elapsed)
        else:
            logger.info(noop_template, elapsed)
        # AD-818 R1: record-on-clean-success ONLY. This MUST be the final
        # statement inside the try — placing it after the try/except would
        # reference `migrated` (unbound on timeout) → UnboundLocalError boot
        # crash, and would falsely mark a timed-out migration as current.
        if schema_store is not None and migration_id is not None and version_hash is not None:
            await schema_store.record(
                migration_id,
                episode_count=int(migrated or 0),
                version_hash=version_hash,
            )
    except asyncio.TimeoutError:
        logger.warning(
            "%s: timed out after %.0fs — proceeding with degraded state",
            label,
            timeout_s,
        )
    except Exception:
        logger.warning("%s: failed (non-fatal)", label, exc_info=True)


async def _run_embedding_migration(
    episodic_memory: Any,
    timeout_s: float,
    schema_store: Any | None,
) -> None:
    """Run backend-qualified AD-584 migration through its required public API."""
    from probos.cognitive.episodic import migrate_embedding_model
    from probos.cognitive.schema_versions import MIGRATION_VERSIONS
    from probos.knowledge.embeddings import (
        get_active_embedding_backend_id,
        get_active_embedding_model_name,
    )

    active_model_name = get_active_embedding_model_name()
    active_backend_id = get_active_embedding_backend_id()
    migration_required = episodic_memory.embedding_migration_required(
        active_model_name,
        active_backend_id,
    )
    await _run_one_migration(
        "AD-584",
        lambda: migrate_embedding_model(
            episodic_memory,
            active_model_name,
            active_backend_id,
        ),
        timeout_s,
        "AD-584: Re-embedded %d episodes with new model in %.1fs",
        "AD-584: embedding model migration completed in %.1fs (no episodes needed migration)",
        schema_store=schema_store,
        migration_id="AD-584",
        version_hash=f"{MIGRATION_VERSIONS['AD-584']}:{active_backend_id}",
        force_run=migration_required,
    )


async def init_cognitive_services(
    *,
    config: "SystemConfig",
    data_dir: Path,
    registry: "AgentRegistry",
    pools: dict[str, "ResourcePool"],
    llm_client: "BaseLLMClient",
    trust_network: "TrustNetwork",
    hebbian_router: "HebbianRouter",
    episodic_memory: Any,
    intent_bus: "IntentBus",
    working_memory: "WorkingMemoryManager",
    event_log: "EventLog",
    workflow_cache: "WorkflowCache",
    qa_reports: dict[str, Any],
    identity_registry: Any = None,  # BF-103: for episode ID migration
    # Function references from runtime
    submit_intent_with_consensus_fn: Callable[..., Any],
    register_designed_agent_fn: Callable[..., Any],
    unregister_designed_agent_fn: Callable[..., Any],
    create_designed_pool_fn: Callable[..., Any],
    set_probationary_trust_fn: Callable[..., Any],
    add_skill_to_agents_fn: Callable[..., Any],
    register_tool_fn: Callable[..., Any] | None = None,  # AD-886: Skill -> ToolRegistry
    create_pool_fn: Callable[..., Any],
    emit_event_fn: Callable[..., Any] | None = None,
    ontology: Any = None,  # BF-118: for OrientationService
    cycle_registry: "CycleIdResolver | None" = None,  # AD-1360 (#1828): the runtime's registry
    vessel_clock: VesselClock | None = None,  # BF-1018: the runtime's clock, started below
    secret_masker_fn: "Callable[[], SecretMasker | None] | None" = None,  # BF-1175 (#2313): for the Oracle's results
) -> CognitiveServicesResult:
    """Initialize self-mod pipeline, feedback, memory, knowledge, and strategy."""
    logger.info("Startup [cognitive_services]: starting")

    self_mod_pipeline = None
    skill_validator = None  # BF-1036: also checks a corrected skill (AgentPatcher below)
    behavioral_monitor = None
    system_qa = None

    # AD-838c: Construct a DependencyResolver for the task path (runtime dynamic
    # install) and/or the self-mod pipeline. A single shared instance is used
    # when both are enabled so approval wiring and policy stay consistent.
    dependency_resolver = None
    dep_cfg = config.dependency
    if config.self_mod.enabled or dep_cfg.dynamic_install_enabled:
        from probos.cognitive.dependency_resolver import DependencyResolver

        if dep_cfg.dynamic_install_enabled:
            # AD-1222: the task-path resolver gates INSTALL authority, so it
            # takes the dependency tier. The self-mod branch below keeps the
            # self-mod allowlist, which gates what generated code may import.
            dependency_resolver = DependencyResolver(
                allowed_imports=dep_cfg.auto_approve_imports,
                policy=dep_cfg.dynamic_install_policy,
                deny_imports=dep_cfg.dynamic_install_deny,
            )
        else:
            dependency_resolver = DependencyResolver(
                allowed_imports=config.self_mod.allowed_imports,
            )

    # Start self-modification pipeline if enabled
    if config.self_mod.enabled:
        from probos.cognitive.agent_designer import AgentDesigner
        from probos.cognitive.code_validator import CodeValidator
        from probos.cognitive.sandbox import SandboxRunner
        from probos.cognitive.behavioral_monitor import BehavioralMonitor
        from probos.cognitive.self_mod import SelfModificationPipeline
        from probos.cognitive.skill_designer import SkillDesigner
        from probos.cognitive.skill_validator import SkillValidator

        designer = AgentDesigner(llm_client, config.self_mod)
        validator = CodeValidator(config.self_mod)
        sandbox = SandboxRunner(config.self_mod, llm_client=llm_client)
        behavioral_monitor = BehavioralMonitor()
        skill_designer = SkillDesigner(llm_client, config.self_mod)
        skill_validator = SkillValidator(config.self_mod)

        # Optional research phase
        research = None
        if config.self_mod.research_enabled:
            from probos.cognitive.research import ResearchPhase

            research = ResearchPhase(
                llm_client=llm_client,
                submit_intent_fn=submit_intent_with_consensus_fn,
                config=config.self_mod,
            )

        self_mod_pipeline = SelfModificationPipeline(
            designer=designer,
            validator=validator,
            sandbox=sandbox,
            monitor=behavioral_monitor,
            config=config.self_mod,
            register_fn=register_designed_agent_fn,
            unregister_fn=unregister_designed_agent_fn,
            create_pool_fn=create_designed_pool_fn,
            set_trust_fn=set_probationary_trust_fn,
            user_approval_fn=None,  # set by an attended shell; unset, unapproved designs are refused (BF-877)
            skill_designer=skill_designer,
            skill_validator=skill_validator,
            add_skill_fn=add_skill_to_agents_fn,
            register_tool_fn=register_tool_fn,
            research=research,
            dependency_resolver=dependency_resolver,
            event_log=event_log,
        )
        logger.info("Self-modification pipeline enabled")

        # Spawn skills pool for SkillBasedAgent
        ids = generate_pool_ids("skill_agent", "skills", 2)
        await create_pool_fn(
            "skills", "skill_agent", target_size=2,
            agent_ids=ids,
            llm_client=llm_client,
        )

        # Spawn SystemQA pool if QA enabled (AD-153: single agent)
        if config.qa.enabled:
            ids = generate_pool_ids("system_qa", "system_qa", 1)
            await create_pool_fn("system_qa", "system_qa", target_size=1, agent_ids=ids)
            qa_pool = pools.get("system_qa")
            if qa_pool and qa_pool.healthy_agents:
                agents = list(qa_pool.healthy_agents)
                if isinstance(agents[0], str):
                    system_qa = registry.get(agents[0])
                else:
                    system_qa = agents[0]

    # Start episodic memory if provided
    if episodic_memory:
        await episodic_memory.start()
        wire_erasure_sidecar_paths(episodic_memory, data_dir)

    # BF-1018: one vessel-active clock for every consumer of elapsed time. The runtime passes the
    # persistent one; a caller that passes none (a test) gets an unpersisted clock that opens no
    # database. It is started below, once the session record has been read.
    if vessel_clock is None:
        vessel_clock = VesselClock()
    if episodic_memory:
        episodic_memory.set_vessel_clock(vessel_clock)  # AD-1375: recall recency and AD-873 strength age

    # AD-567d: Create and wire activation tracker
    activation_tracker = None
    if episodic_memory and config.dreaming.activation_enabled:
        try:
            from probos.cognitive.activation_tracker import ActivationTracker

            activation_tracker = ActivationTracker(
                decay_d=config.dreaming.activation_decay_d,
                access_max_age_days=config.dreaming.activation_access_max_age_days,
                db_path=str(data_dir / ACTIVATION_TRACKER_DB),
                clock=vessel_clock,
            )
            await activation_tracker.start()
            episodic_memory.set_activation_tracker(activation_tracker)
            logger.info("AD-567d: Activation tracker started")
        except Exception:
            logger.warning("AD-567d: Activation tracker start failed (non-fatal)", exc_info=True)
            activation_tracker = None

    # AD-610's storage gate and AD-607 (BF-938, #1680), bound through the helper the rebuild command shares (BF-984).
    if episodic_memory:
        bind_episodic_memory_gates(episodic_memory, config, emit_event_fn, cycle_registry=cycle_registry)

    # AD-608: Retroactive evolver for episodic memory
    if episodic_memory and config.retroactive.enabled:
        try:
            from probos.cognitive.retroactive_evolver import RetroactiveEvolver as _RetroactiveEvolver

            retroactive_evolver = _RetroactiveEvolver(
                config=config.retroactive,
                episodic_memory=episodic_memory,
            )
            episodic_memory.set_retroactive_evolver(retroactive_evolver)
            logger.info("AD-608: RetroactiveEvolver initialized and wired to EpisodicMemory")
        except Exception as exc:
            logger.warning(
                "AD-608: RetroactiveEvolver failed to start: %s; continuing without store-time evolution",
                exc,
            )

    # AD-601: Wire Temporal Context Model
    if episodic_memory and config.memory.tcm_enabled:
        try:
            from probos.cognitive.temporal_context import TemporalContextModel, TCMConfig

            _tcm_config = TCMConfig(
                dimension=config.memory.tcm_dimension,
                drift_rate=config.memory.tcm_drift_rate,
                weight=config.memory.tcm_weight,
                fallback_watch_weight=config.memory.tcm_fallback_watch_weight,
            )
            _tcm = TemporalContextModel(config=_tcm_config)
            episodic_memory.set_tcm(_tcm)
            logger.info("AD-601: TCM wired (d=%d, rho=%.3f, w=%.2f)",
                         config.memory.tcm_dimension, config.memory.tcm_drift_rate,
                         config.memory.tcm_weight)
        except Exception:
            logger.warning("AD-601: TCM wiring failed (non-fatal)", exc_info=True)

    # AD-541f: Start eviction audit log
    eviction_audit = getattr(episodic_memory, "_eviction_audit", None) if episodic_memory else None
    if eviction_audit:
        try:
            await eviction_audit.start(db_path=str(data_dir / "eviction_audit.db"))
        except Exception:
            logger.warning("AD-541f: Eviction audit log start failed (non-fatal)", exc_info=True)

    # BF-295 (#748): each episodic-memory migration below logs start +
    # elapsed time AND runs under asyncio.wait_for. Timeout sourced from
    # config.memory.migration_timeout_s (default 300s) so the operator
    # can raise it for large stores (AD-605 enriched re-embed on a 10k+
    # store can legitimately need several minutes on CPU). Honest-degrade
    # to WARNING on timeout; boot continues.
    _migration_timeout_s = float(config.memory.migration_timeout_s)

    # Operator escape hatch (BF-2026-05-22): some migrations load the
    # entire ChromaDB collection into Python memory at once, which can
    # OOM on large stores. Setting PROBOS_SKIP_EPISODIC_MIGRATIONS=1
    # boots the runtime without running them; the operator can then
    # invoke them as a separate maintenance step when ready.
    import os as _os_for_skip
    _skip_migrations = _os_for_skip.environ.get(
        "PROBOS_SKIP_EPISODIC_MIGRATIONS", ""
    ).strip() in {"1", "true", "yes"}
    if _skip_migrations:
        logger.warning(
            "PROBOS_SKIP_EPISODIC_MIGRATIONS set; skipping episodic-memory "
            "migrations (BF-103, AD-570, AD-570b, AD-584, AD-605). Run "
            "them as maintenance when ready."
        )

    # AD-818 (#751): schema-version sidecar. When enabled, records which
    # migration ran at which version so subsequent boots can skip a migration's
    # full-collection scan when its recorded version matches. Guarded: a
    # build/start failure leaves schema_store=None so every migration runs
    # unversioned exactly as today.
    schema_store = None
    if episodic_memory and not _skip_migrations and config.memory.schema_version_tracking:
        try:
            from probos.cognitive.schema_versions import SchemaVersionStore
            schema_store = SchemaVersionStore(db_path=str(data_dir / "schema_versions.db"))
            await schema_store.start()
            logger.info("AD-818: schema-version store started")
        except Exception:
            logger.warning(
                "AD-818: schema-version store start failed (non-fatal); "
                "migrations will run unversioned",
                exc_info=True,
            )
            schema_store = None

    # BF-103: Migrate episode agent_ids from slot IDs to sovereign IDs
    if episodic_memory and identity_registry and not _skip_migrations:
        from probos.cognitive.episodic import migrate_episode_agent_ids
        from probos.cognitive.schema_versions import MIGRATION_VERSIONS
        await _run_one_migration(
            "BF-103",
            lambda: migrate_episode_agent_ids(episodic_memory, identity_registry),
            _migration_timeout_s,
            "BF-103: Migrated %d episodes to sovereign IDs in %.1fs",
            "BF-103: episode agent_id migration completed in %.1fs (no episodes needed migration)",
            schema_store=schema_store,
            migration_id="BF-103",
            version_hash=MIGRATION_VERSIONS["BF-103"],
        )

    # AD-570: Promote anchor fields to top-level ChromaDB metadata
    if episodic_memory and not _skip_migrations:
        from probos.cognitive.episodic import migrate_anchor_metadata
        from probos.cognitive.schema_versions import MIGRATION_VERSIONS
        await _run_one_migration(
            "AD-570",
            lambda: migrate_anchor_metadata(episodic_memory),
            _migration_timeout_s,
            "AD-570: Promoted anchor metadata for %d episodes in %.1fs",
            "AD-570: anchor metadata migration completed in %.1fs (no episodes needed migration)",
            schema_store=schema_store,
            migration_id="AD-570",
            version_hash=MIGRATION_VERSIONS["AD-570"],
        )

    # AD-570b: Create and wire participant index
    if episodic_memory and not _skip_migrations:
        try:
            from probos.cognitive.participant_index import ParticipantIndex

            participant_index = ParticipantIndex(
                db_path=str(data_dir / PARTICIPANT_INDEX_DB),
            )
            await participant_index.start()
            episodic_memory.set_participant_index(participant_index)
            logger.info("AD-570b: Participant index started")
        except Exception:
            logger.warning("AD-570b: Participant index start failed (non-fatal)", exc_info=True)
        else:
            # One-time migration: backfill from existing episodes
            from probos.cognitive.episodic import migrate_participant_index
            from probos.cognitive.schema_versions import MIGRATION_VERSIONS
            await _run_one_migration(
                "AD-570b",
                lambda: migrate_participant_index(episodic_memory),
                _migration_timeout_s,
                "AD-570b: Indexed participants for %d episodes in %.1fs",
                "AD-570b: participant index backfill completed in %.1fs (no episodes needed migration)",
                schema_store=schema_store,
                migration_id="AD-570b",
                version_hash=MIGRATION_VERSIONS["AD-570b"],
            )

    # AD-584: Embedding model migration (re-embed if model changed)
    if episodic_memory and not _skip_migrations:
        await _run_embedding_migration(
            episodic_memory,
            _migration_timeout_s,
            schema_store,
        )

    # AD-605: Re-embed with enriched anchor metadata (AD-818a-2: async + paginated)
    if episodic_memory and not _skip_migrations:
        from probos.cognitive.episodic import migrate_enriched_embedding
        from probos.cognitive.schema_versions import MIGRATION_VERSIONS
        await _run_one_migration(
            "AD-605",
            lambda: migrate_enriched_embedding(episodic_memory),
            _migration_timeout_s,
            "AD-605: Re-embedded %d episodes with enriched anchor text in %.1fs",
            "AD-605: enriched embedding migration completed in %.1fs (no episodes needed migration)",
            schema_store=schema_store,
            migration_id="AD-605",
            version_hash=MIGRATION_VERSIONS["AD-605"],
        )

    # BF-207: Proactive hash integrity sweep — heal stale hashes from unclean shutdown.
    # Must run AFTER all other migrations (BF-103, AD-570, AD-584, AD-605) which
    # may legitimately change metadata that affects the content hash.
    # ⚠️ MUST be the last migration. New migrations go ABOVE this block.
    if episodic_memory and config.memory.verify_content_hash and not _skip_migrations:
        from probos.cognitive.episodic import sweep_hash_integrity
        await _run_one_migration(
            "BF-207",
            lambda: sweep_hash_integrity(episodic_memory),
            _migration_timeout_s,
            "BF-207: Healed %d hash mismatches in startup sweep in %.1fs",
            "BF-207: hash integrity sweep completed in %.1fs (0 mismatches)",
        )

    # Create FeedbackEngine (AD-219)
    from probos.cognitive.feedback import FeedbackEngine

    feedback_engine = FeedbackEngine(
        trust_network=trust_network,
        hebbian_router=hebbian_router,
        episodic_memory=episodic_memory,
        event_log=event_log,
        identity_registry=identity_registry,
        agent_registry=registry,
        cycle_registry=cycle_registry,  # AD-1360 S2b (#1828)
    )

    # Create CorrectionDetector + AgentPatcher (AD-229, AD-230)
    from probos.cognitive.correction_detector import CorrectionDetector
    from probos.cognitive.agent_patcher import AgentPatcher

    correction_detector = CorrectionDetector(llm_client=llm_client)
    agent_patcher = None
    if self_mod_pipeline:
        agent_patcher = AgentPatcher(
            llm_client=llm_client,
            code_validator=self_mod_pipeline.validator,
            sandbox=self_mod_pipeline.sandbox,
            skill_validator=skill_validator,  # BF-1036: a skill patch is checked as the design checked it
        )

    # Initialize knowledge store (AD-159) and warm boot (AD-162)
    knowledge_store = None
    warm_boot_service = None
    if config.knowledge.enabled:
        try:
            from probos.knowledge.store import KnowledgeStore

            # If no explicit repo_path, use data_dir/knowledge (AD-159)
            kcfg = config.knowledge
            if not kcfg.repo_path:
                kcfg = kcfg.model_copy(update={"repo_path": str(data_dir / "knowledge")})

            knowledge_store = KnowledgeStore(kcfg)
            await knowledge_store.initialize()

            if config.knowledge.restore_on_boot:
                from probos.warm_boot import WarmBootService

                warm_boot_service = WarmBootService(
                    knowledge_store=knowledge_store,
                    trust_network=trust_network,
                    hebbian_router=hebbian_router,
                    episodic_memory=episodic_memory,
                    workflow_cache=workflow_cache,
                    config=config,
                    register_designed_agent_fn=register_designed_agent_fn,
                    create_designed_pool_fn=create_designed_pool_fn,
                    add_skill_to_agents_fn=add_skill_to_agents_fn,
                    qa_reports=qa_reports,
                    pools=pools,
                    semantic_layer=None,  # created later in structural_services phase
                )
                await warm_boot_service.restore()

            logger.info("Knowledge store initialized: %s", knowledge_store.repo_path)
        except Exception as e:
            logger.warning("Knowledge store initialization failed: %s — continuing without persistence", e)
            knowledge_store = None

    # AD-502: Detect lifecycle state — stasis vs first boot
    # BF-065: Use data_dir directly (not knowledge_store) so detection
    # works even if knowledge store is disabled or fails to initialize.
    # BF-070: Removed trust.db heuristic — runtime creates trust.db during
    # initialization before this check runs, so it was always true after a
    # reset, misclassifying first_boot as "restart".
    lifecycle_state = "first_boot"
    previous_session = None
    _shutdown_wall: float | None = None  # BF-1033: the session record's shutdown time, set where the record is accepted
    try:
        session_path = data_dir / "session_last.json"
        if session_path.exists():
            previous_session = json.loads(session_path.read_text())
            # BF-1033: a record whose shutdown time is missing, not a number, or an integer too large for a
            # float leaves this boot a first boot (KeyError, TypeError or OverflowError, logged below). The
            # stasis is measured once, after the clock starts.
            if not isinstance(previous_session["shutdown_time_utc"], (int, float)):
                raise TypeError("the session record's shutdown_time_utc is not a number")
            _shutdown_wall = float(previous_session["shutdown_time_utc"])
            lifecycle_state = "stasis_recovery"
            logger.info("AD-502: Stasis recovery detected — the session record was read; the stasis is measured once the vessel clock starts")
        else:
            logger.info("AD-502: No session record — first boot (maiden voyage)")
    except Exception:
        logger.warning("Failed to load session record for lifecycle detection", exc_info=True)

    # BF-1018: record this boot's stasis once. It starts at the later of the clock's last heartbeat
    # and the session record's shutdown time, so a crash that left a stale record no longer
    # inflates it; several stases in a row add one ledger row each.
    # BF-1033: the same interval is the stasis record the crew read. Shutdown is its start, Resume its
    # end (the instant the clock starts here, early in boot) and Duration its length; finalize renders
    # it from runtime._stasis_interval and reads no clock of its own.
    stasis_interval: StasisInterval | None = None
    try:
        boot_stasis = await vessel_clock.start(previous_shutdown_wall=_shutdown_wall)
        if lifecycle_state == "stasis_recovery" and boot_stasis is not None:
            stasis_interval = boot_stasis
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(boot_stasis.seconds))
            # BF-1041: the clock read how the run before this boot stopped (its vessel_run row).
            if boot_stasis.stop == "unclean":
                logger.warning(
                    "BF-1041: the previous stop was unclean: that run never saved the vessel clock's final mark, "
                    "so the stasis starts at the last mark it saved and may be up to %.0f s longer than the true stasis",
                    boot_stasis.heartbeat_seconds,
                )
            else:
                logger.info("BF-1041: the previous stop was %s", boot_stasis.stop)
    except Exception:
        logger.warning(
            "BF-1018: vessel clock failed to start; this boot's stasis is not excluded from memory ages, "
            "which may be partly wall-clock, and may never be recorded",
            exc_info=True,
        )
        # BF-1033: without the clock, the record runs from the session record's shutdown time to one
        # instant read here. A numeric shutdown time is what made this boot a stasis recovery above.
        _resume_wall = time.time()
        if _shutdown_wall is not None and math.isfinite(_shutdown_wall) and _shutdown_wall < _resume_wall:
            stasis_interval = StasisInterval(_shutdown_wall, _resume_wall, "session_record")
            logger.info(
                "BF-1033: stasis of %s measured from the session record, without the vessel clock",
                format_duration(stasis_interval.seconds),
            )
    stasis_duration = stasis_interval.seconds if stasis_interval is not None else 0.0
    if lifecycle_state == "stasis_recovery" and stasis_interval is None:
        logger.warning(
            "BF-1033: stasis recovery with no measured stasis: the last mark before this boot is not "
            "a finite time earlier than the boot; the stasis record shows no Duration, Shutdown or Resume"
        )

    # Initialize Ship's Records (AD-434)
    records_store = None
    if config.records.enabled:
        try:
            from probos.config import resolve_records_repo_path
            from probos.knowledge.records_store import RecordsStore

            # AD-1341: the default comes from the one resolver probos reset's promotion also reads.
            rcfg = config.records
            if not rcfg.repo_path:
                rcfg = rcfg.model_copy(update={"repo_path": str(resolve_records_repo_path(rcfg, data_dir))})
            records_store = RecordsStore(rcfg, ontology=None)
            await records_store.initialize()
            # BF-084: Seed manuals from config/manuals/ into ship-records
            manuals_dir = Path(__file__).resolve().parent.parent.parent.parent / "config" / "manuals"
            seeded = await records_store.seed_manuals(manuals_dir)
            if seeded:
                logger.info("Seeded %d manual(s) into Ship's Records", seeded)
            logger.info("ship-records started")
        except Exception as e:
            logger.warning("Ship's Records failed to start: %s — continuing without records", e)
            records_store = None

    # Wire StrategyAdvisor (AD-384) if knowledge store is available
    strategy_advisor = None
    if knowledge_store:
        from probos.cognitive.strategy_advisor import StrategyAdvisor

        strategies_dir = knowledge_store.repo_path / "strategies"
        strategies_dir.mkdir(exist_ok=True)
        strategy_advisor = StrategyAdvisor(
            strategies_dir=strategies_dir,
            hebbian_router=hebbian_router,
        )

    # AD-567g: Cognitive Re-Localization
    orientation_service = None
    if config.orientation.enabled:
        try:
            from probos.cognitive.orientation import OrientationService
            orientation_service = OrientationService(config=config, ontology=ontology)
            logger.info("AD-567g: OrientationService initialized")
        except Exception as e:
            logger.warning("OrientationService failed to start: %s — continuing without", e)

    # AD-567f: Social Verification Protocol
    social_verification = None
    if config.social_verification.enabled:
        try:
            from probos.cognitive.social_verification import SocialVerificationService
            social_verification = SocialVerificationService(
                episodic_memory=episodic_memory,
                config=config.social_verification,
                emit_event_fn=emit_event_fn,
            )
            logger.info("AD-567f: SocialVerificationService initialized")
        except Exception as e:
            logger.warning("SocialVerificationService failed to start: %s — continuing without", e)

    # AD-600: Transactive Memory expertise directory
    expertise_directory = None
    if config.expertise.enabled:
        try:
            from probos.cognitive.expertise_directory import ExpertiseDirectory as _ExpertiseDirectory

            expertise_directory = _ExpertiseDirectory(config=config.expertise)
            logger.info("AD-600: ExpertiseDirectory initialized")
        except Exception as e:
            logger.warning("AD-600: ExpertiseDirectory failed to start: %s; continuing without", e)
            expertise_directory = None

    # AD-524: Ship's Archive — cross-reset knowledge persistence
    archive_store = None
    if config.archive.enabled:
        try:
            from probos.config import resolve_archive_db_path
            from probos.knowledge.archive_store import ArchiveStore
            from probos.storage.sqlite_factory import default_factory

            # AD-1265: single source of truth for this path — the backup layer
            # declares the archive dir as its own root and must not recompute
            # the platform default independently, or an operator override
            # silently goes unbacked.
            resolved_archive_path = resolve_archive_db_path(config.archive)
            if not config.archive.db_path:
                # Only the computed default is created here, as before; an
                # operator-supplied path is used as given.
                resolved_archive_path.parent.mkdir(parents=True, exist_ok=True)
            archive_db_path = str(resolved_archive_path)

            archive_store = ArchiveStore(archive_db_path, connection_factory=default_factory)
            await archive_store.initialize()
            logger.info("AD-524: ArchiveStore initialized at %s", archive_db_path)
        except Exception as e:
            logger.warning(
                "AD-524: ArchiveStore failed to start at configured archive path; "
                "Oracle Tier 4 archive recall will be disabled and startup continues: %s",
                e,
            )
            archive_store = None

    # AD-462e: Oracle Service — cross-tier unified memory query
    oracle_service = None
    try:
        from probos.cognitive.oracle_service import OracleService
        oracle_service = OracleService(
            episodic_memory=episodic_memory,
            records_store=records_store,
            knowledge_store=knowledge_store,
            archive_store=archive_store,  # AD-524
            trust_network=trust_network,
            hebbian_router=hebbian_router,
            # AD-988: default-OFF retrieval-reason transparency gate.
            match_reason_enabled=getattr(
                config.memory, "oracle_match_reason_enabled", False,
            ),
            # AD-1138: default-OFF semantic retrieval over Ship's Records.
            records_semantic_enabled=getattr(
                config.records, "semantic_index_enabled", False,
            ),
            secret_masker_fn=secret_masker_fn,  # BF-1175 (#2313)
        )
        logger.info("AD-462e: OracleService initialized")
    except Exception as e:
        logger.warning("OracleService failed to start: %s — continuing without", e)

    # AD-594: Crew Consultation Protocol
    consultation_protocol: "ConsultationProtocol | None" = None
    if config.consultation.enabled:
        try:
            from probos.cognitive.consultation import ConsultationProtocol as _ConsultationProtocol

            consultation_protocol = _ConsultationProtocol(
                emit_event_fn=emit_event_fn,
                config=config.consultation,
            )
            logger.info("AD-594: ConsultationProtocol initialized")
        except Exception as e:
            logger.warning(
                "AD-594: ConsultationProtocol failed to start: %s; continuing without",
                e,
            )
            consultation_protocol = None

    # AD-461: Ship's Telemetry
    telemetry_service = None
    if config.telemetry.enabled:
        try:
            from probos.substrate.telemetry import TelemetryService

            telemetry_service = TelemetryService(
                emit_fn=emit_event_fn,
                report_interval_seconds=config.telemetry.report_interval_seconds,
                max_samples_per_bucket=config.telemetry.max_samples_per_bucket,
            )
            logger.info("AD-461: TelemetryService initialized")
        except Exception as e:
            logger.warning(
                "TelemetryService failed to start: %s; operation timing disabled and startup continues",
                e,
            )

    logger.info("Startup [cognitive_services]: complete")
    return CognitiveServicesResult(
        self_mod_pipeline=self_mod_pipeline,
        behavioral_monitor=behavioral_monitor,
        system_qa=system_qa,
        feedback_engine=feedback_engine,
        correction_detector=correction_detector,
        agent_patcher=agent_patcher,
        knowledge_store=knowledge_store,
        warm_boot_service=warm_boot_service,
        records_store=records_store,
        strategy_advisor=strategy_advisor,
        cold_start=False,  # determined later in dreaming phase
        fresh_boot=False,
        lifecycle_state=lifecycle_state,
        stasis_duration=stasis_duration,
        previous_session=previous_session,
        stasis_interval=stasis_interval,  # BF-1033: the one interval the stasis record shows
        semantic_layer=None,  # created in structural_services phase
        activation_tracker=activation_tracker,  # AD-567d
        social_verification=social_verification,  # AD-567f
        orientation_service=orientation_service,  # AD-567g
        oracle_service=oracle_service,  # AD-462e
        consultation_protocol=consultation_protocol,  # AD-594
        expertise_directory=expertise_directory,  # AD-600
        telemetry_service=telemetry_service,  # AD-461
        archive_store=archive_store,  # AD-524
        dependency_resolver=dependency_resolver,  # AD-838c
        schema_version_store=schema_store,  # AD-818
    )
