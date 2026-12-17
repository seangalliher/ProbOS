"""Event member declarations: DM pairing, verification, resources and models, channels, recreation, memory security, MCP, observability and knowledge (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class ChannelMemoryNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # AD-802: DM pairing for channel-adapter inbound from unknown senders.
    PAIRING_REQUESTED = "pairing_requested"
    PAIRING_APPROVED = "pairing_approved"
    PAIRING_REVOKED = "pairing_revoked"
    VERIFICATION_PASSED = "verification_passed"  # AD-528
    VERIFICATION_FAILED = "verification_failed"  # AD-528
    VERIFICATION_REJECTED = "verification_rejected"  # AD-528b
    WORK_ITEM_QUARANTINED = "work_item_quarantined"  # AD-528b
    RESOURCE_ALLOCATED = "resource_allocated"  # AD-467
    TASK_SCHEDULED = "task_scheduled"  # AD-467
    WORKFLOW_STARTED = "workflow_started"  # AD-467
    MODEL_ROUTED = "model_routed"  # AD-463
    MODEL_FALLBACK = "model_fallback"  # AD-463
    READY_ROOM_SESSION_STARTED = "ready_room_session_started"  # AD-475
    IDEA_CAPTURED = "idea_captured"  # AD-475
    CHANNEL_MESSAGE_RECEIVED = "channel_message_received"  # AD-472
    CHANNEL_DELIVERY_FAILED = "channel_delivery_failed"  # AD-472
    DREAM_MANIFEST_UPDATED = "dream_manifest_updated"  # AD-538b
    CAPTAIN_DM_PRIORITY_QUEUED = "captain_dm_priority_queued"  # AD-572b
    RECREATION_GAME_REGISTERED = "recreation_game_registered"  # AD-526c
    RECREATION_SPECTATOR_JOINED = "recreation_spectator_joined"  # AD-526e
    RECREATION_SPECTATOR_COMMENTARY = "recreation_spectator_commentary"  # AD-526e
    ORACLE_LOOKUP_DISPATCHED = "oracle_lookup_dispatched"  # AD-696
    MEMORY_REFS_DISPATCHED = "memory_refs_dispatched"  # AD-462f
    # AD-607: Memory security framework event types (Wave 92)
    MEMORY_RECALL_ANOMALY = "memory_recall_anomaly"  # AD-607a
    MEMORY_PROVENANCE_GAP = "memory_provenance_gap"  # AD-607b
    MEMORY_ANCHOR_MISMATCH = "memory_anchor_mismatch"  # AD-607c
    MEMORY_LEAK_SUSPECTED = "memory_leak_suspected"  # AD-607d
    MEMORY_INJECTION_SUSPECTED = "memory_injection_suspected"  # AD-607h
    CONTRASTIVE_RECALL = "contrastive_recall"  # AD-655
    DEPT_PROFILE_APPLIED = "dept_profile_applied"  # AD-656
    EPS_BUDGET_EXCEEDED = "eps_budget_exceeded"  # AD-469
    EPS_REALLOCATION = "eps_reallocation"  # AD-469
    MCP_BRIDGE_INVOKE = "mcp_bridge_invoke"  # AD-449
    MCP_BRIDGE_FAILED = "mcp_bridge_failed"  # AD-449
    # AD-597: MCP App Host events
    MCP_APP_TOOL_REGISTERED = "mcp_app_tool_registered"
    MCP_APP_RESOURCE_READ = "mcp_app_resource_read"
    MCP_APP_TOOL_INVOKED = "mcp_app_tool_invoked"
    MCP_APP_EXTERNAL_DISCOVERED = "mcp_app_external_discovered"
    OPTIMIZATION_PROPOSAL_APPLIED = "optimization_proposal_applied"  # AD-659c
    OPTIMIZATION_PROPOSAL_REVERTED = "optimization_proposal_reverted"  # AD-659c
    OPTIMIZATION_REGRESSION_DETECTED = "optimization_regression_detected"  # AD-659c
    OBSERVABILITY_SNAPSHOT_PUBLISHED = "observability_snapshot_published"  # AD-641a
    OBSERVABILITY_BRIDGE_FAILED = "observability_bridge_failed"  # AD-641a
    WARD_ROOM_HEBBIAN_UPDATED = "ward_room_hebbian_updated"  # AD-641b
    WARD_ROOM_HEBBIAN_DECAYED = "ward_room_hebbian_decayed"  # AD-641b
    ENGINEERING_SENSOR_REPORT = "engineering_sensor_report"  # AD-641f
    LEARNED_SHORTCUT_REGISTERED = "learned_shortcut_registered"  # AD-641e
    LEARNED_SHORTCUT_HIT = "learned_shortcut_hit"  # AD-641e
    THREAD_PRIORITY_SCORED = "thread_priority_scored"  # AD-641c
    DELIBERATION_INITIATED = "deliberation_initiated"  # AD-641d
    DELIBERATION_ARGUMENT_SUBMITTED = "deliberation_argument_submitted"  # AD-641d
    DELIBERATION_RESOLVED = "deliberation_resolved"  # AD-641d
    EPISODE_REJECTED = "episode_rejected"  # AD-610: storage gate rejected episode
    KNOWLEDGE_CONFIRMED = "knowledge_confirmed"  # AD-444: confidence score increased
    KNOWLEDGE_CONTRADICTED = "knowledge_contradicted"  # AD-444: confidence score decreased
