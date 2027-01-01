"""AD-1256: store declarations owned by the top-level ``probos`` modules.

This module exists because ``probos/workforce.py`` is a module rather than a
package, so it has no directory of its own to declare into. Its declaration
lives beside it here.

Data only — no import of the stores declared here.
"""

from __future__ import annotations

from probos.storage.declarations import (
    StoreCriticality,
    StoreDeclaration,
    StoreRetention,
)

STORE_DECLARATIONS: tuple[StoreDeclaration, ...] = (
    StoreDeclaration(
        id="workforce.work-items",
        title="Workforce scheduling engine store",
        owner_module="probos.workforce",
        owner_symbol="WorkItemStore",
        canonical_path="workforce.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.startup.communication.init_communication_services",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "AD-1192 owned-step operation receipts, immutable evidence, "
            "proposal/observation records, retired-child lineage and "
            "effect-attempt claims in workforce.db are retained indefinitely. "
            "AD-1325 completion_value_resolutions, "
            "completion_calibration_outcomes, completion_calibration_stats and "
            "completion_calibration_spends are likewise retained indefinitely "
            "as immutable raw calibration evidence and raw Beta counts. "
            "AD-1347 agent_work_watchers and agent_work_notices rows (created "
            "only when agent_work.enabled) are retained with their work items; "
            "a notice row records a claimed terminal notice, so deleting one "
            "could send that notice twice. "
            "Deleting or compacting these identities could replay execution, "
            "forget retired membership or lose an uncertain effect. Control, "
            "proposal manifests/acknowledgements and individual journal records "
            "are bounded to 2 MiB; raw repair evidence is retained separately "
            "without a lifetime operation-count quota."
        ),
        backup="included",
        restore="point-in-time",
        notes=(
            "Gated on config.workforce.enabled (AD-496). Separately locked "
            "from chat_threads.db ON PURPOSE and load-bearing: AD-1274's "
            "turn_promotion._post_report writes a report that chat_threads.db "
            "refused into promoted_report_outbox here, and startup/finalize.py "
            "states the reason -- 'a different file behind a different lock'. "
            "Merging these two databases would make that escape path "
            "impossible, because SQLite takes one writer per file. Any future "
            "consolidation proposal must answer this note first."
            " The four AD-1325 calibration tables are companion tables in this "
            "same store, created only when "
            "dm_agentic.economic_judgment.completion_calibration.enabled is "
            "true and owned by WorkItemStore's existing connection and "
            "lifecycle."
        ),
        companion_schema_modules=("probos.economic_calibration",),
        declared_changes=(
            (
                "booking_timestamps", "delete", "probos.workforce:WorkItemStore.delete_work_item", 1,
                "Filed in #2333: AD-1456 R2, no marker stays.",
            ),
            (
                "booking_journals", "delete", "probos.workforce:WorkItemStore.delete_work_item", 1,
                "Filed in #2333: AD-1456 R2, no marker stays.",
            ),
            (
                "completion_value_resolutions_legacy", "drop",
                "probos.economic_calibration:_CompletionCalibrationMigrator._migrate_value_resolutions", 1,
                "A migration. Each row was copied to the new layout before, in the same savepoint.",
            ),
            (
                "completion_calibration_spends_legacy", "drop",
                "probos.economic_calibration:_CompletionCalibrationMigrator._migrate_spends", 1,
                "A migration. The rows were copied to the new layout before, in the same savepoint.",
            ),
        ),
        table_records=(
            ("work_items", "current-state", "No history is named."),
            ("bookings", "current-state", "From booking_timestamps."),
            ("booking_timestamps", "history", "Rows are added and removed. No SQL statement rewrites one."),
            ("booking_journals", "history", "Rows are added and removed. No SQL statement rewrites one."),
            ("resource_requirements", "current-state", "No history is named."),
            ("owned_steps_proposals", "current-state", "No history is named."),
            ("crew_delivery_outbox", "current-state", "No history is named."),
            ("crew_trust_outbox", "current-state", "No history is named."),
            ("promoted_report_outbox", "current-state", "No history is named."),
            ("completion_calibration_stats", "current-state", "From completion_calibration_outcomes."),
            (
                "owned_steps_journal",
                "history",
                "One row for each record of a parent's owned steps. No SQL statement changes or removes one.",
            ),
            (
                "owned_steps_observations",
                "history",
                "One row for each different observation of a parent's steps. No SQL statement changes or removes one.",
            ),
            (
                "owned_steps_retired_children",
                "history",
                "One row for each child that was retired. No SQL statement changes or removes one.",
            ),
            (
                "agent_work_watchers",
                "history",
                "One row for each watcher of a work item, with the time. No SQL statement changes or removes one.",
            ),
            (
                "agent_work_notices",
                "history",
                "One row for each claim to act once for a work item: to send a notice, to decline it, or to use an "
                "approval. No SQL statement changes or removes one.",
            ),
            (
                "completion_value_resolutions",
                "history",
                "One row for each confirmed value band. No SQL statement changes or removes one. A migration copies "
                "the rows of an older layout to a new table and drops the old copy.",
            ),
            (
                "completion_calibration_outcomes",
                "history",
                "One row for each recorded outcome of a work item. No SQL statement changes or removes one.",
            ),
            (
                "completion_calibration_spends",
                "history",
                "One row for each model request of an outcome. No SQL statement changes or removes one. A migration "
                "copies the rows of an older layout to a new table and drops the old copy.",
            ),
        ),
    ),
    StoreDeclaration(
        id="fault.issue-filings",
        title="Fault issue-filing duplicate-suppression journal",
        owner_module="probos.fault_issue_filings",
        owner_symbol="FaultIssueFilings",
        canonical_path="fault_reports.db",
        criticality=StoreCriticality.REQUIRED,
        lifecycle_owner="probos.fault_report.FaultReportStore",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "Retain signature rows indefinitely for durable duplicate "
            "suppression across restarts."
        ),
        backup="included",
        restore="unknown",
        reconstruction="",
        notes=(
            "Companion table co-located with fault_reports in fault_reports.db, "
            "sharing FaultReportStore's connection and persistence lock. "
            "FaultReportStore start/stop own lifecycle; no independent companion "
            "lifecycle. Retention describes journal only. Backup inclusion is "
            "conditional on enabled snapshots; restore behavior is unverified."
        ),
        table_records=(("fault_issue_filings", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="approvals.approval-authority",
        title="Captain approval-authority records (AD-1213)",
        owner_module="probos.approval_authority",
        owner_symbol="ApprovalAuthorityStore",
        canonical_path="approval_authority.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.approval_authority.ApprovalAuthorityStore",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "No DELETE FROM: revoking or superseding a record flips its "
            "revoked flag, so every delegation and unavailability mark stays "
            "on the record. Growth is bounded by how often the Captain acts."
        ),
        backup="included",
        restore="point-in-time",
        notes=(
            "Constructed only when approval_inbox.delegated_approvals_enabled. "
            "expires_at is NOT NULL: neither a First Officer delegation nor a "
            "Captain-unavailable mark can be issued without an expiry."
        ),
        table_records=(("approval_authority", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="approvals.decision-pre-clearances",
        title="Captain decision pre-clearances (AD-1214)",
        owner_module="probos.decision_pre_clearance",
        owner_symbol="DecisionPreClearanceStore",
        canonical_path="decision_pre_clearances.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.decision_pre_clearance.DecisionPreClearanceStore",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "No DELETE FROM: revoking or superseding a pre-clearance flips its "
            "revoked flag, so every pre-clearance stays on the record. Growth is "
            "bounded by how often the Captain acts."
        ),
        backup="included",
        restore="point-in-time",
        notes=(
            "Constructed only when approval_inbox.delegated_approvals_enabled "
            "and decision_pre_clearance_enabled. expires_at and every key column "
            "are NOT NULL and CHECK-bounded, so no pre-clearance exists without "
            "an expiry or with a wildcard. It stops a notification; it confers "
            "no authority. Offers are in memory only."
        ),
        table_records=(("decision_pre_clearances", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="approvals.continue-extension-permits",
        title="Costed continue-extension permits (AD-1323)",
        owner_module="probos.continue_extension_permits",
        owner_symbol="SqliteContinueExtensionPermitStore",
        canonical_path="continue_extension_permits.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.continue_extension_permits.SqliteContinueExtensionPermitStore",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "No DELETE FROM: a permit moves requested -> active -> consumed or void by "
            "compare-and-set, so every extension stays on the record. Growth is bounded "
            "by one permit per promoted work item."
        ),
        backup="included",
        restore="point-in-time",
        notes=(
            "Constructed only when dm_agentic, economic_judgment, continue_extension and "
            "continue_or_ask are all enabled with a token budget and promotion. A permit "
            "is activated only by an approver other than the asking agent and spent once."
        ),
        table_records=(("continue_extension_permits", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="identity.key-binding",
        title="Ship DID key events and certificate signatures (AD-1196), and incoming transfer certificate marks (AD-1198)",
        owner_module="probos.identity_key_binding",
        owner_symbol="IdentityKeyBinding",
        canonical_path="identity.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.identity.AgentIdentityRegistry",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "Append-only: one row per key event and per signed certificate, and one per change of an incoming "
            "transfer certificate's standing, never deleted. Growth is bounded by births, transfers, the Captain's "
            "key actions and the chains stored for peer ships."
        ),
        backup="included",
        restore="unknown",
        reconstruction="",
        notes=(
            "Companion tables co-located with the AD-441 identity ledger in identity.db, sharing "
            "AgentIdentityRegistry's connection and ledger lock; created only when "
            "federation.identity_keys_enabled. Public keys, key events and signatures only: private "
            "keys never enter this database (OS keyring, or the explicit plaintext_dev directory). "
            "transfer_marks (AD-1198 slice 2b-ii) is created and written only by "
            "probos.identity_transfer_marks.TransferMarks, through the registry's writer, only when "
            "federation.peer_admission_enabled; its schema is declared here because identity.db has one declaration."
        ),
        table_records=(
            (
                "identity_key_events",
                "history",
                "One row for each key event of a DID. No SQL statement changes or removes one.",
            ),
            (
                "identity_signatures",
                "history",
                "One row for each signed certificate. No SQL statement changes or removes one.",
            ),
            (
                "transfer_marks",
                "history",
                "One row for each judgement that changed the recorded standing of an incoming transfer certificate, "
                "or its reason. No SQL statement changes or removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="federation.envelope-replay",
        title="Federation envelope key holds and replay windows (AD-1197)",
        owner_module="probos.federation_envelope_store",
        owner_symbol="EnvelopeStore",
        canonical_path="federation_envelopes.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.federation.envelope.EnvelopeGuard",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "One row per sender held (at most 256), with at most 4,096 key ids each, at most two replay windows per "
            "sender and one send-epoch row, updated in place and only ever forward, with two deletions (AD-1198): a "
            "re-anchor deletes one sender's replay windows (slice 2b), and an operator's reset deletes one sender's row "
            "and replay windows (slice 2c), each in one transaction."
        ),
        backup="included",
        restore="unknown",
        reconstruction="",
        notes=(
            "Constructed only when federation.envelope_signing_enabled. Public key-event histories, key ids, counters "
            "and 64-bit window masks only: no private key, envelope signature or message body. Restoring an older copy "
            "rolls replay windows back (envelopes recorded after the backup are accepted once more); deleting "
            "it forgets every hold and every recorded key id (the next envelope from each sender is a first contact), "
            "and a sender that lost its own copy restarts at epoch 1 until it rotates its key."
        ),
        table_records=(
            ("envelope_senders", "current-state", "No history is named."),
            ("envelope_windows", "current-state", "No history is named."),
            ("envelope_send_epoch", "current-state", "No history is named."),
        ),
    ),
    StoreDeclaration(
        id="acm.agent-capital",
        title="Agent Capital Management: lifecycle, transition history, identity mapping and commissioning records (AD-427, AD-441, BF-906)",
        owner_module="probos.acm",
        owner_symbol="AgentCapitalService",
        canonical_path="acm.db",
        criticality=StoreCriticality.REQUIRED,
        lifecycle_owner="probos.startup.communication.init_communication",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "No DELETE FROM in probos.acm. lifecycle, identity_mapping and commissioning_records hold at most "
            "one row per agent or slot (PRIMARY KEY). lifecycle_transitions is an append-only HR history: one row "
            "per state change, one per BF-906 commissioning and one per BF-917 role-template re-commissioning, "
            "kept as the agent's record. Growth is bounded by crew size, HR actions and role-template changes. "
            "crew_model_records (AD-1450) gets one row for the first start that saw a member and one for each change "
            "of her models, and loses none. crew_model_checks (AD-1451) gets at most one row for each such change "
            "(PRIMARY KEY), and loses none. "
            "`probos reset` (tier 2, Recommissioning) deletes the whole file."
        ),
        backup="included",
        restore="unknown",
        notes=(
            "Started without a guard in init_communication (Phase 7), so an unopenable acm.db aborts startup; "
            "stopped in startup/shutdown.py. Opened through the ConnectionFactory. Tables: lifecycle, "
            "lifecycle_transitions, identity_mapping and commissioning_records (BF-906, additive; older code "
            "ignores it). The probos doctor crew_enrollment check reads it with the adapter's read_only open. "
            "crew_model_records (AD-1450) and crew_model_checks (AD-1451), both additive, are made by "
            "probos.crew_model_records over the same connection "
            "and write lock."
        ),
        companion_schema_modules=("probos.crew_model_records",),
        table_records=(
            ("lifecycle", "current-state", "From lifecycle_transitions."),
            ("commissioning_records", "current-state", "No history is named."),
            ("crew_model_records", "current-state", "No history is named."),
            ("crew_model_checks", "current-state", "No history is named."),
            ("identity_mapping", "history", "The first id of a slot stays. No SQL statement changes or removes one."),
            (
                "lifecycle_transitions",
                "history",
                "One row for each lifecycle transition, and one for each commissioning or new commissioning of an "
                "agent, where the state stays. No SQL statement changes or removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="agent-stop.captain-orders",
        title="The Captain's stop orders for crew agents: issued, in force and lifted (AD-1343)",
        owner_module="probos.agent_stop",
        owner_symbol="AgentStopService",
        canonical_path="agent_stops.db",
        criticality=StoreCriticality.REQUIRED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        retention_note=(
            "No DELETE FROM in probos.agent_stop. One row per Captain's order; a lift updates its row and "
            "never removes it, so the table is the record of every stop. Growth is bounded by the Captain's "
            "own orders. No `probos reset` tier deletes it: a reset never lifts a stop."
        ),
        backup="included",
        restore="unknown",
        notes=(
            "Started without a guard in ProbOSRuntime.start (Phase 1a, before any agent exists), so an "
            "unopenable agent_stops.db aborts startup; closed in startup/shutdown.py, which keeps the "
            "in-memory view. Opened through the ConnectionFactory. Table: agent_stops, with a partial unique "
            "index allowing one active stop per agent. Inside the BF-758 file-read floor (the data directory)."
        ),
        table_records=(("agent_stops", "current-state", "No history is named."),),
    ),
)
