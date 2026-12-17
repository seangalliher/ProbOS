"""Event member declarations: Ward Room, skills, duty, agent lifecycle, assignments, work items, requests, attention, scheduling, notifications, sensors, bridge and counselor (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class CrewNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # Ward Room
    WARD_ROOM_PRUNED = "ward_room_pruned"
    WARD_ROOM_THREAD_CREATED = "ward_room_thread_created"
    WARD_ROOM_THREAD_UPDATED = "ward_room_thread_updated"
    WARD_ROOM_POST_CREATED = "ward_room_post_created"
    WARD_ROOM_ENDORSEMENT = "ward_room_endorsement"

    # Skill telemetry (AD-628a)
    SKILL_LOADED = "skill_loaded"
    SKILL_BLOCKED = "skill_blocked"
    SKILL_EXERCISED = "skill_exercised"
    SKILL_REGRESSION = "skill_regression"
    SKILL_DECAY = "skill_decay"
    SKILL_ACQUIRED = "skill_acquired"

    # Limited duty (AD-628g)
    LIMDU_RECOMMENDED = "limdu_recommended"

    # Dream / system mode
    SYSTEM_MODE = "system_mode"
    CAPABILITY_GAP_PREDICTED = "capability_gap_predicted"

    # Agent lifecycle
    AGENT_STATE = "agent_state"
    AGENT_WIRED = "agent_wired"  # AD-490
    AGENT_CAPACITY_APPROACHING = "agent_capacity_approaching"
    AGENT_REMOVED = "agent_removed"  # AD-880: reactive reclaim trigger
    CONDUCT_VIOLATION = "conduct_violation"  # AD-489

    # Assignments
    ASSIGNMENT_CREATED = "assignment_created"
    ASSIGNMENT_UPDATED = "assignment_updated"
    ASSIGNMENT_COMPLETED = "assignment_completed"

    # Work items / workforce
    WORK_ITEM_CREATED = "work_item_created"
    WORK_ITEM_UPDATED = "work_item_updated"
    WORK_ITEM_STATUS_CHANGED = "work_item_status_changed"
    CHAT_THREAD_MESSAGE_APPENDED = "chat_thread_message_appended"
    ARTIFACT_VERSION_ADDED = "artifact_version_added"
    WORK_ITEM_RECONCILED = "work_item_reconciled"  # AD-875
    WORK_ITEM_ASSIGNED = "work_item_assigned"
    WORK_ITEM_CLAIMED = "work_item_claimed"
    CREW_TASK_STARTED = "crew_task_started"  # AD-859
    SUBTASK_COMPLETED = "subtask_completed"  # AD-859
    CREW_TASK_COMPLETED = "crew_task_completed"  # AD-861
    CREW_ORCHESTRATION_STARTED = "crew_orchestration_started"  # AD-867
    BOOKING_STARTED = "booking_started"
    BOOKING_COMPLETED = "booking_completed"
    BOOKING_CANCELLED = "booking_cancelled"

    # Capability requests (AD-853)
    CAPABILITY_REQUEST_FILED = "capability_request_filed"
    CAPABILITY_REQUEST_DECIDED = "capability_request_decided"
    CAPABILITY_REQUEST_FULFILLED = "capability_request_fulfilled"
    # Skill requests (AD-906/907) — crew skill-acquisition approval queue +
    # holodeck-training completion wiring.
    SKILL_REQUEST_FILED = "skill_request_filed"
    SKILL_REQUEST_DECIDED = "skill_request_decided"
    SKILL_REQUEST_TRAINING_STARTED = "skill_request_training_started"
    SKILL_REQUEST_COMPLETED = "skill_request_completed"
    # Per-agent capability enablement (AD-983b) — Captain grant/revoke of a
    # tool or cognitive skill on a specific agent.
    CAPABILITY_ACCESS_RESOLVED = "capability_access_resolved"

    # Exogenous attention triggers (AD-1032) — raise the per-agent
    # AttentionFaculty's FACULTY-LOCAL arousal zone (GREEN→AMBER→RED), the
    # cognitive-layer mirror of HXI Design Principle #9 (LCARS Red-Alert
    # reconfiguration). DEFINITIONS ONLY: the live emission-site wiring (router
    # @mentions, bridge alerts, consensus/safety events, peer gossip) is a
    # deferred follow-up. The governed inlet is ``CognitiveAgent.on_exogenous_event``.
    EXOGENOUS_MENTION = "exogenous_mention"
    EXOGENOUS_ALERT = "exogenous_alert"
    EXOGENOUS_SCENE_CHANGE = "exogenous_scene_change"
    EXOGENOUS_CONSENSUS = "exogenous_consensus"
    EXOGENOUS_SAFETY = "exogenous_safety"
    EXOGENOUS_GOSSIP = "exogenous_gossip"

    # Scheduled tasks
    SCHEDULED_TASK_CREATED = "scheduled_task_created"
    SCHEDULED_TASK_CANCELLED = "scheduled_task_cancelled"
    SCHEDULED_TASK_DAG_RESUMED = "scheduled_task_dag_resumed"
    SCHEDULED_TASK_FIRED = "scheduled_task_fired"
    SCHEDULED_TASK_UPDATED = "scheduled_task_updated"
    SCHEDULED_TASK_DAG_STALE = "scheduled_task_dag_stale"

    # Notifications / tasks
    NOTIFICATION = "notification"
    NOTIFICATION_ACK = "notification_ack"
    NOTIFICATION_SNAPSHOT = "notification_snapshot"
    TASK_CREATED = "task_created"
    TASK_UPDATED = "task_updated"

    # OS-activity sensor (AD-1054) -- raw desktop foreground-window metadata.
    # Pure sensor; emitted in-process. Nothing in OSS consumes it.
    OS_ACTIVITY = "os_activity"

    # Initiative
    INITIATIVE_PROPOSAL = "initiative_proposal"

    # NL pipeline (decomposer on_event callback chain)
    DECOMPOSE_START = "decompose_start"
    DECOMPOSE_COMPLETE = "decompose_complete"

    # Bridge
    BRIDGE_ALERT = "bridge_alert"
    PROACTIVE_THOUGHT = "proactive_thought"

    # Counselor / Cognitive Health (AD-503)
    CIRCUIT_BREAKER_TRIP = "circuit_breaker_trip"
    DREAM_COMPLETE = "dream_complete"
    COUNSELOR_ASSESSMENT = "counselor_assessment"
    COUNSELOR_INTERVENTION = "counselor_intervention"  # AD-561
    SELF_MONITORING_CONCERN = "self_monitoring_concern"  # AD-506a: amber zone
    ZONE_RECOVERY = "zone_recovery"  # AD-506b: agent zone improved
    PEER_REPETITION_DETECTED = "peer_repetition_detected"  # AD-506b
