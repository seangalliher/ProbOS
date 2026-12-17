"""Event member declarations: attachments, vision and peer observation, agentic loop, security, operations, backup, secrets and audit (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class PerceptionSecurityNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # AD-733-1: AttachmentStore retention telemetry.
    ATTACHMENT_REAPED = "attachment_reaped"                          # AD-733-1: per-sweep summary
    ATTACHMENT_STORE_DISK_FULL = "attachment_store_disk_full"        # AD-733-1: ENOSPC on write
    VISION_CAPABILITY_PROPOSED = "vision_capability_proposed"  # AD-720d-2.1: agent requests vision capability
    VISION_CAPABILITY_RESOLVED = "vision_capability_resolved"  # AD-720d-2.1: Captain approves or denies
    VISION_INTENT_DIVERGENCE_OBSERVED = "vision_intent_divergence_observed"  # AD-722a-1: vision-LLM intent-vs-render
    RENDER_DIVERGENCE_OBSERVED = "render_divergence_observed"  # AD-728: vision-LLM render coherence mirror
    PEER_OBSERVATION_RECORDED = "peer_observation_recorded"  # AD-729: peer avatar perception
    PEER_OBSERVATION_DECLINED = "peer_observation_declined"  # AD-729: capability gate / opt-out denial
    PEER_OBSERVATION_PERMISSION_REQUESTED = "peer_observation_permission_requested"  # AD-729: speak-freely protocol
    PEER_OBSERVATION_PERMISSION_GRANTED = "peer_observation_permission_granted"  # AD-729: speak-freely protocol
    PEER_OBSERVATION_PERMISSION_DENIED = "peer_observation_permission_denied"  # AD-729: speak-freely protocol
    CROSS_AGENT_DIVERGENCE_OBSERVED = "cross_agent_divergence_observed"  # AD-722a-6: peer perception of intent-vs-presentation
    PEER_OBSERVATION_CERTIFIED = "peer_observation_certified"  # AD-729b: training-module pass
    PEER_OBSERVATION_CERTIFICATION_REVOKED = "peer_observation_certification_revoked"  # AD-729b: training-module revocation
    PEER_OBSERVATION_PATTERN_FLAGGED = "peer_observation_pattern_flagged"  # AD-729c: pattern detector hit
    PEER_OBSERVATION_INTERVENTION_TIER_1 = "peer_observation_intervention_tier_1"  # AD-729c: private coaching
    PEER_OBSERVATION_INTERVENTION_TIER_2 = "peer_observation_intervention_tier_2"  # AD-729c: recertification triggered
    PEER_OBSERVATION_INTERVENTION_TIER_3 = "peer_observation_intervention_tier_3"  # AD-729c: bridge alert
    SELF_RENDER_COHERENCE_OBSERVED = "self_render_coherence_observed"  # AD-722e-2: vision-LLM digital-vs-render
    DIVERGENCE_OBSERVED_CHAIN = "divergence_observed_chain"  # AD-722a-2: chain-path divergence
    APPEARANCE_REVISION_MEDIATED = "appearance_revision_mediated"  # AD-721d-2: Counselor-mediated avatar revision
    BROWSER_SESSION_CLOSED = "browser_session_closed"          # AD-706
    AGENTIC_TOOL_CALL_STARTED = "agentic_tool_call_started"      # AD-545
    AGENTIC_TOOL_CALL_COMPLETED = "agentic_tool_call_completed"  # AD-545
    AGENTIC_LOOP_ITERATION = "agentic_loop_iteration"            # AD-545
    ACTION_RISK_DENIED = "action_risk_denied"  # AD-676
    DECISION_QUEUE_PAUSED = "decision_queue_paused"  # AD-445
    COMPENSATION_TRIGGERED = "compensation_triggered"  # AD-446
    TOOL_LOCKED = "tool_locked"  # AD-423b: LOTO lock acquired
    TOOL_UNLOCKED = "tool_unlocked"  # AD-423b: LOTO lock released
    TOOL_CONTEXT_CREATED = "tool_context_created"  # AD-423c: fired during onboarding
    KNOWLEDGE_TIER_LOADED = "knowledge_tier_loaded"  # AD-585: tiered knowledge load
    CONTEXT_PROVENANCE_INJECTED = "context_provenance_injected"  # AD-677
    DISCLOSURE_FILTERED = "disclosure_filtered"  # AD-679
    THREAT_DETECTED = "threat_detected"  # AD-455
    TRUST_INTEGRITY_VIOLATION = "trust_integrity_violation"  # AD-455
    SECURITY_INPUT_REJECTED = "security_input_rejected"  # AD-455
    RED_TEAM_CAMPAIGN_COMPLETE = "red_team_campaign_complete"  # AD-455
    CONFIG_CHANGED = "config_changed"  # AD-468
    SHIP_NAMED = "ship_named"  # AD-499
    AGENT_SELF_NAMED = "agent_self_named"  # AD-499
    VALIDATION_RECONCILIATION_REQUESTED = "validation_reconciliation_requested"  # AD-451
    VALIDATION_OUTCOME_VERIFIED = "validation_outcome_verified"  # AD-451
    DAMAGE_CONTROL_ACTIVATED = "damage_control_activated"  # AD-457
    MAINTENANCE_SCHEDULED = "maintenance_scheduled"  # AD-457
    PERFORMANCE_THRESHOLD_BREACHED = "performance_threshold_breached"  # AD-457
    SERVICE_TIER_DEGRADED = "service_tier_degraded"  # AD-459
    SERVICE_TIER_RESTORED = "service_tier_restored"  # AD-459
    SUBSYSTEM_PAUSED = "subsystem_paused"  # AD-459b
    SUBSYSTEM_RESUMED = "subsystem_resumed"  # AD-459b
    PREFLIGHT_FAILED = "preflight_failed"  # AD-458
    INFODYNAMIC_REPORT = "infodynamic_report"  # AD-491
    BACKUP_COMPLETE = "backup_complete"  # AD-466
    BACKUP_FAILED = "backup_failed"  # AD-466
    SECRET_ROTATED = "secret_rotated"  # AD-456
    SECRET_MASKED = "secret_masked"  # AD-1337: tool output had a known credential value masked, or was withheld
    EGRESS_BLOCKED = "egress_blocked"  # AD-456
    CLASSIFICATION_DISCLOSURE_BLOCKED = "classification_disclosure_blocked"  # AD-530
    BOUNDARY_VIOLATION_DETECTED = "boundary_violation_detected"  # AD-511
    DUTY_SCOPE_QUERIED = "duty_scope_queried"  # AD-508
    WORKSPACE_TERM_REGISTERED = "workspace_term_registered"  # AD-478
    AUDIT_RECORDED = "audit_recorded"  # AD-456
    SANDBOX_LIMIT_EXCEEDED = "sandbox_limit_exceeded"  # AD-456b
    SANDBOX_CAPABILITY_DENIED = "sandbox_capability_denied"  # AD-456b
    CREDENTIAL_TIER_DENIED = "credential_tier_denied"  # AD-456c
    AUDIT_PERSISTED = "audit_persisted"  # AD-456d
