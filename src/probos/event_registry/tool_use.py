"""Event member declarations: communication register, convergence and orders, tools, browser and credentials (AD-1433, #1991).

One contiguous run of the former ``EventType`` class body, moved unchanged. ``probos.events``
composes this class with the other declaration modules into ``EventType``.
"""


class ToolUseNames:
    """Member declarations: an upper-case name bound to its event type string."""

    # Communication register
    REGISTER_SHIFT_GRANTED = "register_shift_granted"    # AD-653
    REGISTER_SHIFT_DENIED = "register_shift_denied"      # AD-653
    CORROBORATION_VERIFIED = "corroboration_verified"  # AD-567f
    CORROBORATION_PROVENANCE_VALIDATED = "corroboration_provenance_validated"  # AD-665
    WRONG_CONVERGENCE_DETECTED = "wrong_convergence_detected"  # AD-583
    LEADERSHIP_DIVERGENCE = "leadership_divergence"  # AD-439
    WARD_ROOM_ECHO_DETECTED = "ward_room_echo_detected"  # AD-583g
    OBSERVABLE_STATE_MISMATCH = "observable_state_mismatch"  # AD-583f
    SELF_MODEL_DRIFT = "self_model_drift"  # AD-589: introspective confabulation detected
    DM_CONVERGENCE_DETECTED = "dm_convergence_detected"  # AD-623: DM thread converged
    ORDER_ISSUED = "order_issued"  # AD-440
    ORDER_REJECTED = "order_rejected"  # AD-440
    ORDER_ACKNOWLEDGED = "order_acknowledged"  # AD-440
    ORDER_DECLINED = "order_declined"  # AD-581b
    ORDER_REFUSED = "order_refused"  # AD-581b
    SENSORIUM_BUDGET_EXCEEDED = "sensorium_budget_exceeded"  # AD-666: sensorium injection over char threshold
    TOOL_PERMISSION_DENIED = "tool_permission_denied"  # AD-423b: agent lacks tool permission
    TOOL_STARTED = "tool_started"  # AD-1224: an unmatched start is an incomplete recorded attempt
    TOOL_RECORD_BUDGET_EXHAUSTED = "tool_record_budget_exhausted"  # AD-1224: explains omitted pairs
    TOOL_INVOKED = "tool_invoked"  # AD-448
    TOOL_INTERVENTION_REQUIRED = "tool_intervention_required"  # AD-706: tier-3 action awaits Captain ACK
    TOOL_FAILURE_PATTERN = "tool_failure_pattern"  # AD-1168: one tool failing the same way repeatedly
    FAULT_REPORTED = "fault_reported"  # AD-1169: a crew agent reports a tool behaving other than as advertised
    FAULT_RESOLVED = "fault_resolved"  # AD-1169: a reported fault is repaired or dismissed
    BROWSER_ACTION_EXECUTED = "browser_action_executed"        # AD-706: per-action telemetry
    BROWSER_SESSION_OPENED = "browser_session_opened"          # AD-706
    BROWSER_VERIFY_OBSERVED = "browser_verify_observed"        # AD-706c-1: vision-LLM verification result
    BROWSER_COMPUTE_USE_CLICK_PROPOSED = "browser_compute_use_click_proposed"  # AD-706c-2: coordinate predicted
    BROWSER_COMPUTE_USE_CLICK_VERIFIED = "browser_compute_use_click_verified"  # AD-706c-2: handshake succeeded
    BROWSER_COMPUTE_USE_CLICK_ABORTED = "browser_compute_use_click_aborted"    # AD-706c-2: verification disagreed
    BROWSER_COMPUTE_USE_CLICK_EXECUTED = "browser_compute_use_click_executed"  # AD-706c-2: click sent to page
    BROWSER_FILE_UPLOAD_REQUESTED = "browser_file_upload_requested"  # AD-706e: upload_file invoked
    BROWSER_DOWNLOAD_REQUESTED = "browser_download_requested"        # AD-706e: download invoked
    BROWSER_EVAL_JS_EXECUTED = "browser_eval_js_executed"            # AD-706e: eval_js executed
    CREDENTIAL_STORED = "credential_stored"                          # AD-706f: vault write
    CREDENTIAL_READ = "credential_read"                              # AD-706f: vault read (audit row)
    CREDENTIAL_READ_DENIED = "credential_read_denied"                # AD-706f: capability scope mismatch
    CREDENTIAL_DELETED = "credential_deleted"                        # AD-706f: vault delete
    CREDENTIAL_FILL_REQUESTED = "credential_fill_requested"          # AD-706f: page.fill invoked
    BROWSER_STREAM_OPENED = "browser_stream_opened"                  # AD-706a: Captain-watch viewer connected
    BROWSER_STREAM_CLOSED = "browser_stream_closed"                  # AD-706a: viewer disconnected
    BROWSER_STREAM_FRAME_DROPPED = "browser_stream_frame_dropped"    # AD-706a: viewer backpressure / frame skipped
    BROWSER_RECORDING_STARTED = "browser_recording_started"          # AD-706b: session opened with recording on
    BROWSER_RECORDING_STOPPED = "browser_recording_stopped"          # AD-706b: webm file finalized
    BROWSER_RECORDING_EXPIRED = "browser_recording_expired"          # AD-706b: reaper deleted past retention
    BROWSER_RECORDING_FAILED = "browser_recording_failed"            # AD-706b: Playwright recording errored at close
    BROWSER_BRIDGE_CONNECTED = "browser_bridge_connected"        # AD-1052b: connected to an external CDP browser
    BROWSER_BRIDGE_REFUSED = "browser_bridge_refused"            # AD-1052b: bridge connect refused (disabled/consent/allowlist/unreachable)
    BROWSER_BRIDGE_DISCONNECTED = "browser_bridge_disconnected"  # AD-1052b: bridge session torn down (disconnect, not close)
    BROWSER_INPUT_FORWARDED = "browser_input_forwarded"        # AD-1052c: Captain took the wheel (per drive-episode)
    BROWSER_INPUT_REFUSED = "browser_input_refused"            # AD-1052c: input forward refused (disabled/no-session/no-page/key)
