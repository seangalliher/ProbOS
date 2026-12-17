"""Event member declarations: pinned knowledge, boot camp, bills, cognitive dispatch, consultation, self-improvement, organization, hearing, lessons, holodeck and DAG execution (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class CognitionTrainingNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # Pinned knowledge (AD-579a)
    KNOWLEDGE_PINNED = "knowledge_pinned"  # AD-579a: pinned knowledge added
    KNOWLEDGE_UNPINNED = "knowledge_unpinned"  # AD-579a: pinned knowledge removed
    FORCED_CONSOLIDATION_TRIGGERED = "forced_consolidation_triggered"  # AD-564
    QUALITY_CONCERN = "quality_concern"  # AD-565: low notebook quality diagnostic

    # Boot camp (AD-638)
    BOOT_CAMP_ACTIVATED = "boot_camp_activated"
    SHIP_STATE_SNAPSHOT_CAPTURED = "ship_state_snapshot_captured"  # AD-683
    BOOT_CAMP_GRADUATION = "boot_camp_graduation"
    BOOT_CAMP_TIMEOUT = "boot_camp_timeout"

    # Bill System (AD-618b)
    BILL_ACTIVATED = "bill_activated"
    BILL_STEP_STARTED = "bill_step_started"
    BILL_STEP_COMPLETED = "bill_step_completed"
    BILL_STEP_FAILED = "bill_step_failed"
    BILL_COMPLETED = "bill_completed"
    BILL_FAILED = "bill_failed"
    BILL_CANCELLED = "bill_cancelled"
    BILL_ROLE_ASSIGNED = "bill_role_assigned"

    # Tiered trust (AD-640)
    TIERED_TRUST_INITIALIZED = "tiered_trust_initialized"

    # ── Agent Cognitive Queue (AD-654b) ─────────────────────────────
    QUEUE_ITEM_ENQUEUED = "queue_item_enqueued"
    QUEUE_ITEM_DEQUEUED = "queue_item_dequeued"
    QUEUE_ITEM_SHED = "queue_item_shed"
    QUEUE_OVERFLOW = "queue_overflow"

    # ── TaskEvent Dispatcher (AD-654c) ─────────────────────────────
    TASK_ROUTED = "task_routed"  # AD-438
    TASK_EVENT_DISPATCHED = "task_event_dispatched"
    TASK_EVENT_UNROUTABLE = "task_event_unroutable"

    # Sub-task protocol (AD-632a)
    SUB_TASK_COMPLETED = "sub_task_completed"
    SUB_TASK_CHAIN_COMPLETED = "sub_task_chain_completed"

    # Consultation protocol (AD-594)
    CONSULTATION_REQUESTED = "consultation_requested"
    CONSULTATION_COMPLETED = "consultation_completed"
    CONSULTATION_TIMEOUT = "consultation_timeout"
    CONSULTATION_FAILED = "consultation_failed"

    # Parallel execution dispatch (AD-594c)
    PARALLEL_DISPATCH_STARTED = "parallel_dispatch_started"
    PARALLEL_DISPATCH_PROGRESS = "parallel_dispatch_progress"
    PARALLEL_DISPATCH_BLOCKED = "parallel_dispatch_blocked"

    # Hybrid dispatch routing decisions (AD-581a)
    HYBRID_DISPATCH_DIRECT = "hybrid_dispatch_direct"
    HYBRID_DISPATCH_BROADCAST = "hybrid_dispatch_broadcast"

    # Predictive cognitive branching (AD-633)
    PREDICTION_HIT = "prediction_hit"  # AD-633b cache served pre-computed analysis
    PREDICTION_MISS = "prediction_miss"  # AD-633d cache miss; fell to LLM
    PREDICTION_FLUSHED = "prediction_flushed"  # AD-633b cache entry evicted (TTL or capacity)
    PREDICTION_ERROR_RECORDED = "prediction_error_recorded"  # AD-633h prediction diverged from outcome

    # Self-improvement pipeline (AD-482)
    CAPABILITY_PROPOSAL_CREATED = "capability_proposal_created"  # AD-482b ProposalStore.submit
    CAPABILITY_PROPOSAL_APPROVED = "capability_proposal_approved"  # AD-482c ApprovalGate.approve
    CAPABILITY_PROPOSAL_REJECTED = "capability_proposal_rejected"  # AD-482c ApprovalGate.reject
    PIVOT_REFINE_DECIDED = "pivot_refine_decided"  # AD-482e ProposalStore.transition
    EVOLUTION_LESSON_RECORDED = "evolution_lesson_recorded"  # AD-482d EvolutionStore.record_lesson
    AGENT_VERSION_PROMOTED = "agent_version_promoted"  # AD-482g AgentVersionStore.register_version + 482h promote

    # Billet management (AD-595a)
    BILLET_ASSIGNED = "billet_assigned"
    BILLET_VACATED = "billet_vacated"    # Reserved for AD-595b's vacate() — added now to keep enum changes atomic with BILLET_ASSIGNED

    # Naval Organization (AD-477)
    CAPTAINS_LOG_GENERATED = "captains_log_generated"  # AD-477
    PLAN_OF_DAY_GENERATED = "plan_of_day_generated"  # AD-477

    # Combo C (Wave 13) — additive read/write surface events
    GAME_PREFERENCE_RECORDED = "game_preference_recorded"  # AD-526d
    WORKING_MEMORY_NOTE_RECORDED = "working_memory_note_recorded"  # AD-573c
    COMMITMENT_RECORDED = "commitment_recorded"  # AD-573f

    # ── Self-Distillation (AD-487) ─────────────────────────────────
    ONTOLOGY_PROBE_RECORDED = "ontology_probe_recorded"  # AD-487
    ONTOLOGY_PROBE_RATE_LIMITED = "ontology_probe_rate_limited"  # AD-487

    # ── Creative Expression (AD-525) ───────────────────────────────
    CREATIVE_WORK_PUBLISHED = "creative_work_published"  # AD-525
    CREATIVE_SKILL_AFFINITY_QUERIED = "creative_skill_affinity_queried"  # AD-525

    # ── Hearing (AD-1378 S1) ───────────────────────────────────────
    HEARING_MUTE_CHANGED = "hearing_mute_changed"  # AD-1378 S1
    HEARING_LISTENING_CHANGED = "hearing_listening_changed"  # AD-1378 S1

    # ── Lessons (AD-1378 S2) ───────────────────────────────────────
    LESSON_CHANGED = "lesson_changed"  # AD-1378 S2
    LESSON_RECORDINGS_REMOVED = "lesson_recordings_removed"  # AD-1378 S2

    # ── Crew Development (AD-507) ──────────────────────────────────
    CURRICULUM_MODULE_QUERIED = "curriculum_module_queried"  # AD-507

    # AD-539b: Holodeck scenario generation from skill gaps
    HOLODECK_SCENARIO_GENERATED = "holodeck_scenario_generated"
    HOLODECK_SCENARIO_REGISTERED = "holodeck_scenario_registered"
    HOLODECK_SCENARIO_GAP_LINKED = "holodeck_scenario_gap_linked"
    HOLODECK_SCENARIO_OUTCOME_RECORDED = "holodeck_scenario_outcome_recorded"

    # AD-510: Holodeck team simulations — group discovery & collaboration
    TEAM_SCENARIO_REGISTERED = "team_scenario_registered"
    TEAM_SIMULATION_STARTED = "team_simulation_started"
    TEAM_SIMULATION_ROLE_ROTATED = "team_simulation_role_rotated"
    TEAM_SIMULATION_COMMUNICATION_CONSTRAINT_APPLIED = "team_simulation_communication_constraint_applied"
    TEAM_SIMULATION_DEBRIEF_RECORDED = "team_simulation_debrief_recorded"
    TEAM_SIMULATION_COMPLETED = "team_simulation_completed"

    # ── Discovery-Based Capability Building (AD-512) ───────────────
    DISCOVERY_SCENARIO_OFFERED = "discovery_scenario_offered"  # AD-512a registry
    DISCOVERY_OUTCOME_RECORDED = "discovery_outcome_recorded"  # AD-512b StrengthMap
    STRENGTH_MAP_UPDATED = "strength_map_updated"  # AD-512b StrengthMap
    CAPABILITY_CONFIDENCE_UPDATED = "capability_confidence_updated"  # AD-512e
    ZPD_SCENARIO_CALIBRATED = "zpd_scenario_calibrated"  # AD-512f

    # ── Statistical Process Control (AD-522) ───────────────────────
    SPC_RULE_VIOLATED = "spc_rule_violated"  # AD-522 v1

    # DAG execution (on_event callback chain, not _emit_event)
    NODE_START = "node_start"
    NODE_COMPLETE = "node_complete"
    NODE_FAILED = "node_failed"
    ESCALATION_START = "escalation_start"
    ESCALATION_RESOLVED = "escalation_resolved"
    ESCALATION_EXHAUSTED = "escalation_exhausted"
