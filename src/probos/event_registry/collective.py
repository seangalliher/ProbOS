"""Event member declarations: federation hardening and memory security, then the collective cognition metrics registered after them (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class CollectiveNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # AD-479: Federation hardening event types (Wave 91)
    FEDERATION_PEER_UNREACHABLE = "federation_peer_unreachable"  # AD-479g
    FEDERATION_PEER_RECOVERED = "federation_peer_recovered"  # AD-479g
    FEDERATION_PEER_DISCOVERED = "federation_peer_discovered"  # AD-479h
    # AD-607: Federation memory security event types (Wave 92)
    FEDERATION_EPISODE_REJECTED = "federation_episode_rejected"  # AD-607f
    FEDERATION_RECALL_DP_REDACTED = "federation_recall_dp_redacted"  # AD-607i
    FEDERATION_DESIGNED_AGENT_RECEIVED = "federation_designed_agent_received"  # AD-479e
    TASK_EXECUTION_COMPLETE = "task_execution_complete"  # AD-532e: reactive trigger
    PROCEDURE_FALLBACK_LEARNING = "procedure_fallback_learning"  # AD-534b: fallback evidence
    PROCEDURE_CHALLENGE_DECIDED = "procedure_challenge_decided"  # AD-1326: a challenger promoted or retired
    GAP_IDENTIFIED = "gap_identified"  # AD-539: gap → qualification pipeline
    GAP_REMEDIATION_RECORDED = "gap_remediation_recorded"  # AD-539c: observational remediation candidate
    FLEET_GAP_SNAPSHOT_TAKEN = "fleet_gap_snapshot_taken"  # AD-539d: local-ship gap aggregation
    TRUST_CASCADE_WARNING = "trust_cascade_warning"  # AD-558: trust cascade breaker tripped
    EMERGENCE_METRICS_UPDATED = "emergence_metrics_updated"  # AD-557: emergence snapshot computed
    GROUPTHINK_WARNING = "groupthink_warning"  # AD-557: redundancy dominates
    FRAGMENTATION_WARNING = "fragmentation_warning"  # AD-557: synergy near zero
    BEHAVIORAL_METRICS_UPDATED = "behavioral_metrics_updated"  # AD-569: behavioral snapshot computed
    TELEMETRY_REPORT = "telemetry_report"  # AD-461
    ANOMALY_WINDOW_OPENED = "anomaly_window_opened"  # AD-673: anomaly window opened
    ANOMALY_WINDOW_CLOSED = "anomaly_window_closed"  # AD-673: anomaly window closed
    GAME_COMPLETED = "game_completed"  # AD-526a: Game finished
    GAME_UPDATE = "game_update"  # AD-526b: game state changed (move made)
    LLM_HEALTH_CHANGED = "llm_health_changed"  # BF-069: LLM proxy status transition
    CONVERGENCE_DETECTED = "convergence_detected"  # AD-551: cross-agent convergence
    DIVERGENCE_DETECTED = "divergence_detected"  # AD-554: cross-agent divergence
    NOTEBOOK_SELF_REPETITION = "notebook_self_repetition"  # AD-552: notebook self-repetition
    NOTEBOOK_QUALITY_UPDATED = "notebook_quality_updated"  # AD-555: quality snapshot computed
    RETRIEVAL_PRACTICE_CONCERN = "retrieval_practice_concern"  # AD-541c: recall failure streak
    REMINISCENCE_SESSION_COMPLETE = "reminiscence_session_complete"  # AD-541d: guided reminiscence
    QUALIFICATION_TEST_COMPLETE = "qualification_test_complete"  # AD-566a
    QUALIFICATION_BASELINE_SET = "qualification_baseline_set"  # AD-566a
    QUALIFICATION_DRIFT_DETECTED = "qualification_drift_detected"  # AD-566c
    QUALIFICATION_GATE_BLOCKED = "qualification_gate_blocked"  # AD-595e
    CASCADE_CONFABULATION_DETECTED = "cascade_confabulation_detected"  # AD-567f
    CONTENT_CONTAGION_FLAGGED = "content_contagion_flagged"  # AD-529
    CONTENT_QUARANTINE_RECOMMENDED = "content_quarantine_recommended"  # AD-529
    CONFABULATION_SUPPRESSED = "confabulation_suppressed"  # BF-206
