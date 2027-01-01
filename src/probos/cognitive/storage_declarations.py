"""AD-1256: store declarations owned by the cognitive layer.

Data only — no import of the stores declared here. See
``probos.storage.declarations`` for why these fields are inert.
"""

from __future__ import annotations

from probos.storage.declarations import (
    StoreCriticality,
    StoreDeclaration,
    StoreRetention,
)

STORE_DECLARATIONS: tuple[StoreDeclaration, ...] = (
    StoreDeclaration(
        id="cognitive.activation-tracker",
        title="ACT-R episode activation log",
        owner_module="probos.cognitive.activation_tracker",
        owner_symbol="ActivationTracker",
        canonical_path="activation_tracker.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.startup.cognitive_services.init_cognitive_services",
        retention=StoreRetention.BOUNDED,
        backup="excluded",
        restore="reconstructed",
        retention_note=(
            "180-day self-retention plus a prune pass, and the bound "
            "demonstrably does not hold: activation_tracker.py caps each pass "
            "at max_prune_fraction=0.10 of total episodes, so a store that "
            "gains rows faster than 10% per pass never catches up. Measured at "
            "1.03 GB across 6,820,292 rows in its sole table "
            "(backup_inventory.py). This store is the reason retention is a "
            "declared field rather than an assumed property."
        ),
        reconstruction=(
            "None. The table repopulates organically as ACT-R logs episode "
            "accesses against episodes that live in ChromaDB, which AD-823 "
            "snapshots separately. Losing it degrades activation ranking and "
            "destroys nothing, which is why AD-1265 excludes it from backup."
        ),
        notes=(
            "Gated on config.dreaming.activation_enabled. The single largest "
            "backup decision in AD-1265 by bytes."
        ),
        declared_changes=(
            (
                "episode_access_log", "delete",
                "probos.cognitive.activation_tracker:ActivationTracker.cleanup_old_accesses", 1,
                "Rows past the age limit of this store go, and no marker stays. Bounded on purpose: the field "
                "reconstruction says that losing the table destroys nothing.",
            ),
            (
                "episode_access_log", "delete",
                "probos.cognitive.activation_tracker:ActivationTracker.delete_episode_accesses", 1,
                "The accesses of an episode go when it is evicted or erased, and stale ones when it is restored. What "
                "the field reconstruction says of the table holds for them too.",
            ),
        ),
        table_records=(
            ("episode_access_log", "history", "Rows are added and removed. No SQL statement rewrites one."),
        ),
    ),
    StoreDeclaration(
        id="cognitive.eviction-audit",
        title="Working-memory eviction audit trail",
        owner_module="probos.cognitive.eviction_audit",
        owner_symbol="EvictionAuditLog",
        canonical_path="eviction_audit.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.startup.cognitive_services.init_cognitive_services",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Deliberately unbounded: the module contains no DELETE FROM, and "
            "an audit trail that deletes its own history is not an audit "
            "trail. 140.1 MB across 323,066 rows at AD-1265's measurement. "
            "AD-1265 considered and rejected excluding it from backup for "
            "exactly this reason -- an audit trail is by definition not "
            "reconstructible."
        ),
        notes="Verified unbounded: git grep 'DELETE FROM' finds nothing here.",
        table_records=(
            (
                "eviction_audit",
                "history",
                "One row for each attempt to evict or overwrite an episode, and one for each tier from 2 up that a "
                "reset reached. No SQL statement changes or removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.journal",
        title="Cognitive journal",
        owner_module="probos.cognitive.journal",
        owner_symbol="CognitiveJournal",
        canonical_path="cognitive_journal.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.startup.communication.init_communication_services",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "A prune loop runs beside the store "
            "(startup/communication.py names the cognitive-journal-prune-loop "
            "task). 152.3 MB across 350,567 rows at AD-1265's measurement, so "
            "the bound is loose; AD-1265/1266's size census is what would turn "
            "'has a delete path' into evidence that it works."
        ),
        notes=(
            "Gated on config.cognitive_journal.enabled. AD-1265 rejected "
            "excluding it from backup: the journal IS the record, and there is "
            "no upstream to replay it from."
        ),
        declared_changes=(
            (
                "journal", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "chain_traces", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "causal_templates", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "cycle_causes", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "cycle_posts", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "ward_room_reads", "delete", "probos.cognitive.journal:CognitiveJournal.prune", 2,
                "Filed in #2333: AD-1452 R5, no marker stays.",
            ),
            (
                "journal", "delete", "probos.cognitive.journal:CognitiveJournal.wipe", 1,
                "Filed in #2333: AD-1456 R4, no marker stays.",
            ),
        ),
        table_records=(
            (
                "journal",
                "history",
                "One row for each model call. The retention pass removes old rows and leaves no marker; wipe() empties "
                "the table.",
            ),
            ("chain_traces", "history", "One row for each chain step. The retention pass leaves no marker."),
            ("causal_templates", "history", "One row for each template. The retention pass leaves no marker."),
            (
                "optimization_proposals",
                "current-state",
                "From optimization_decisions for what the watchdog decided. Otherwise no history: a proposal is "
                "replaced whole as it is decided, applied or reverted.",
            ),
            (
                "optimization_decisions",
                "history",
                "One row for each watchdog observation. No SQL statement changes or removes one; a reset of tier 2 "
                "or 3 deletes the database.",
            ),
            ("cycle_causes", "history", "One row for each cycle. The retention pass leaves no marker."),
            ("cycle_posts", "history", "One row for each post of a cycle. The retention pass leaves no marker."),
            (
                "crew_attention_shadow",
                "working-record",
                "A shadow measurement (AD-1393). It decides nothing and can be measured again.",
            ),
            ("ward_room_reads", "history", "One row for each read. The retention pass leaves no marker."),
        ),
    ),
    StoreDeclaration(
        id="cognitive.episode-fts",
        title="Episode full-text search sidecar",
        owner_module="probos.cognitive.episodic",
        owner_symbol="EpisodicMemory",
        canonical_path="episode_fts.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.cognitive.episodic.EpisodicMemory",
        retention=StoreRetention.EXTERNAL,
        backup="included",
        restore="unknown",
        retention_note=(
            "Rows expire only when the episodes they index expire; this "
            "FTS5 sidecar (AD-567b) has no retention of its own."
        ),
        notes=(
            "Restore is 'unknown' rather than 'reconstructed' on purpose. It "
            "is derived data, so reconstruction looks obvious, but AD-1265 "
            "measured that the only repopulation path is EpisodicMemory's "
            "internal seed and there is no rebuild entry point -- so "
            "reconstructibility is not operationally established, and claiming "
            "it would be the kind of assumed-derived reasoning that loses "
            "data. Promotion condition: AD-1266 demonstrates a rebuild."
        ),
        table_records=(("episode_fts", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="cognitive.standing-interests",
        title="Agent standing interests (AD-1228)",
        owner_module="probos.cognitive.standing_interest_store",
        owner_symbol="StandingInterestStore",
        canonical_path="standing_interests.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.cognitive.standing_interest_store.StandingInterestStore",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Live rows only: at most max_per_agent per agent, each with a NOT NULL expires_at "
            "at most the TTL ceiling. Revoke, expiry and a delivered one-shot delete the row; "
            "expired rows are deleted at start and by every register that writes, and no read "
            "returns one. Agent-authored, so unlike AD-1213/1214 nothing is kept soft-revoked "
            "(BF-735)."
        ),
        notes=(
            "Constructed only when proactive_cognitive.enabled, standing_interests_enabled, a "
            "Ward Room and a tool registry exist. Pending notices and edge/debounce state are in "
            "memory; resume() re-queues work-item notices after a restart."
        ),
        table_records=(("standing_interests", "current-state", "No history is named."),),
    ),
    StoreDeclaration(
        id="cognitive.elastic-teams",
        title="Elastic team specs, slots and worker attempts (AD-1286)",
        owner_module="probos.cognitive.elastic_team_store",
        owner_symbol="ElasticTeamStore",
        canonical_path="elastic_teams.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.cognitive.elastic_team_store.ElasticTeamStore",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Insert-only by design: team specs, slots, attempts and outcomes are provenance, and "
            "twelve triggers abort every UPDATE, every DELETE and every INSERT that would replace "
            "an existing row (REPLACE / INSERT OR REPLACE, including through a secondary unique "
            "key); the tables are WITHOUT ROWID, so no implicit rowid exists to replace a row "
            "through, and the module has no delete path. Growth is "
            "bounded per session by each slot's budget.max_attempts (at most 1,024) and by the "
            "number of spec revisions authored. Retention and teardown policy belongs to the "
            "AD-1288/AD-1290 lifecycle, which may add an archival path; this AD adds none."
        ),
        notes=(
            "Constructed only when agentic_dispatch.orchestrator_enabled wires CrewSessionService "
            "(startup/finalize.py). Inert until AD-1288 commissions attempts; a default runtime "
            "never creates the file."
        ),
        table_records=(
            (
                "elastic_team_specs",
                "history",
                "One row for each revision of a team. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_worker_slots",
                "history",
                "One row for each slot of a revision. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_worker_attempts",
                "history",
                "One row for each attempt. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "elastic_attempt_outcomes",
                "history",
                "One row for each outcome. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.repair-evidence",
        title="First trusted digest per repair evidence reference (AD-1299 S1b)",
        owner_module="probos.cognitive.repair_evidence_store",
        owner_symbol="RepairEvidenceLinkStore",
        canonical_path="repair_evidence.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="unowned",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Insert-only by design: six triggers abort every UPDATE, every DELETE and every replacing "
            "INSERT on both WITHOUT ROWID tables, and the module has no delete path. Growth is at most "
            "two rows per evidence reference (the first trusted digest and the first different digest), "
            "and references are created per candidate per gate run or review round. Archival belongs to "
            "the S4 release lifecycle; this slice adds none."
        ),
        notes=(
            "Not wired: nothing constructs or starts the store in production until AD-1299 S2 admission, "
            "so a default runtime never creates the file (lifecycle_owner is the 'unowned' sentinel). "
            "Detection only: a writer with ProbOS's OS identity can delete the file, which resets the "
            "first trusted digests (D-B2)."
        ),
        table_records=(
            (
                "repair_evidence_first_digests",
                "history",
                "One row for each candidate, kind and evidence reference: the first trusted digest. No SQL statement "
                "changes or removes one, and triggers refuse it.",
            ),
            (
                "repair_evidence_digest_changes",
                "history",
                "One row for each candidate, kind and evidence reference whose digest changed: the first different "
                "one. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.profile-qualifications",
        title="Execution profiles, evaluation evidence and invalidations (AD-1287 S1)",
        owner_module="probos.cognitive.profile_qualification_store",
        owner_symbol="ProfileQualificationStore",
        canonical_path="profile_qualifications.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="unowned",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Insert-only by design: twelve triggers abort every UPDATE, every DELETE and every replacing "
            "INSERT on the four WITHOUT ROWID tables, and the module has no delete path. Growth is one row "
            "per registered profile, one per evaluation run, one per invalidation and one per learned attempt "
            "outcome (S3); no retention or lifecycle cap bounds evaluation runs or learned outcomes per profile "
            "(only the 2**53 - 1 sequence limit does). Archival belongs to a "
            "later lifecycle slice; S1 and S3 add none."
        ),
        notes=(
            "Not wired: nothing constructs or starts the store in production until AD-1288 commission "
            "admission calls admit_current_qualified_attempt, so a default runtime never creates the file "
            "(lifecycle_owner is the 'unowned' sentinel). start() accepts an empty file, exactly the S1 layout "
            "(to which it adds the S3 outcome table and triggers in the same transaction) or exactly the S1+S3 "
            "layout, refuses any other file and issues no schema or data write to it; the S1 code refuses a file "
            "the S3 code has started. Each row the store uses to decide or return a result is re-verified and one that "
            "does not verify is refused, except that a learned attempt whose stored profile differs from the one "
            "named is refused as a conflict without verifying that row; a missing row, or a store stamp rewritten "
            "within range, is not detected, and evaluators are not authenticated."
        ),
        table_records=(
            (
                "execution_profiles",
                "history",
                "One row for each registered profile. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_evaluations",
                "history",
                "One row for each evaluation run. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_invalidations",
                "history",
                "One row for each invalidation. No SQL statement changes or removes one, and triggers refuse it.",
            ),
            (
                "profile_outcomes",
                "history",
                "One row for each learned outcome. No SQL statement changes or removes one, and triggers refuse it.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.procedure-challenges",
        title="Procedure challengers and their head-to-head evidence (AD-1326)",
        owner_module="probos.cognitive.procedure_challenges",
        owner_symbol="ProcedureChallengeLedger",
        canonical_path="procedures/procedures_challenges.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.cognitive.procedure_store.ProcedureStore",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Nothing is deleted: a retired challenger keeps its evidence (#1510). Growth is one "
            "challenge row per FIX evolution, at most dreaming.procedure_challenger_max_pending_per_champion "
            "pending per champion; at most dreaming.procedure_challenger_max_judge_calls_per_cycle / 2 "
            "comparison rows per dream cycle; and one cycle row per dream cycle that judged, deferred or "
            "decided something. Archival belongs to a later lifecycle slice; this one adds none."
        ),
        notes=(
            "Opened and closed by ProcedureStore.start/stop beside procedures.db through the store's "
            "ConnectionFactory, on its own connection, so its writes never share procedures.db's "
            "transactions. ProcedureStore holds that connection as a direct attribute, which BF-882's "
            "last-resort close reaches when the store's stop() fails in a startup rollback. A ledger that fails to open leaves ProcedureStore running and FIX evolution on "
            "its legacy handling. The two files are copied separately; the backup copies in sorted path "
            "order, so this file (named to sort after procedures.db) is copied second and, when both "
            "online backups succeed, a restored ledger is never older than procedures.db; the raw-copy "
            "fallback can copy an older image. While this ledger is open and readable, "
            "ProcedureStore.find_matching refuses any challenger it holds retired, and any it holds "
            "pending unless procedures.db already holds that challenger's completed promotion (its "
            "champion inactive and superseded by it), so no undecided challenger routes; with the ledger "
            "closed or unreadable, procedures.db alone decides (fail-open). When the challenger service "
            "is enabled (dreaming.procedure_challenger_enabled) and a dream reaches its step, a pair from "
            "different moments is reconciled: the step records a promotion procedures.db already holds "
            "(restored_promotion), deactivates any other routable pending challenger and retires orphans "
            "with their evidence (challenger_missing, champion_inactive); with the service disabled the "
            "ledger is left as restored and routing still follows the rule above. A ledger newer than "
            "procedures.db leaves the older routing in place."
        ),
        table_records=(
            ("procedure_challenges", "current-state", "No history is named."),
            (
                "procedure_comparisons",
                "history",
                "One row for each comparison with the champion. No SQL statement changes or removes one.",
            ),
            (
                "procedure_challenge_cycles",
                "history",
                "One row for each dream cycle that judged, deferred or decided something. No SQL statement changes or "
                "removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.episode-archive",
        title="Episode archive: evicted episodes kept out of recall (AD-1340)",
        owner_module="probos.cognitive.episode_archive",
        owner_symbol="EpisodeArchive",
        canonical_path="episode_archive.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.cognitive.episodic.EpisodicMemory",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Unbounded by design (AD-1340): dream pruning and capacity eviction move episodes here "
            "instead of deleting them, and nothing in the loop drops archived content. Rows leave only "
            "by the Captain's erasure (AD-754), which overwrites them (PRAGMA secure_delete=ON), and by "
            "a Tier 2 reset, which deletes the file. A retention window is the Captain's policy (AD-1340 "
            "S5) and the default is none. Estimated at about 150 MB compressed if every episode pruned to "
            "date had been archived (an estimate, not a measurement); S3 surfaces the real size."
        ),
        notes=(
            "Opened and closed by EpisodicMemory.start/stop beside episode_fts.db, through an injected "
            "ConnectionFactory. Gated on memory.eviction_disposition: in 'delete' mode the file is "
            "opened only if it already exists (so erasure can clear it) and is never created. Backed up "
            "as INCLUDED; erased content persists in earlier snapshots until they age out, as ChromaDB's "
            "does. Never read by default recall."
        ),
        declared_changes=(
            (
                "archive_access", "delete", "probos.cognitive.episode_archive:EpisodeArchive.erase", 1,
                "Filed in #2333: AD-1456 R5, a marker is not certain.",
            ),
        ),
        table_records=(
            ("episode_archive", "current-state", "No history is named."),
            ("archive_access", "history", "Rows are added and removed. No SQL statement rewrites one."),
        ),
    ),
    StoreDeclaration(
        id="cognitive.drill-calendar",
        title="Drill calendar change record (AD-628i)",
        owner_module="probos.cognitive.drill_calendar_store",
        owner_symbol="DrillCalendarStore",
        canonical_path="drill_calendar.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only by design: one drill_event row per change (a drill scheduled, executed or "
            "marked missed), each holding the drill's whole state, its actor and both clocks. The rows "
            "are the status history, so the module holds no UPDATE and no DELETE FROM. Growth is one "
            "small row per change; LIMDU schedules one drill for each recent regression record "
            "whose skill maps to a registered test, in each recommendation."
        ),
        notes=(
            "Built only when the skill service and the qualification harness exist. Started by "
            "DrillCalendar.load() in ProbOSRuntime.start and stopped by shutdown() (step 'drill "
            "calendar store stop'). Schema version in PRAGMA user_version; a file this code cannot "
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
        table_records=(
            (
                "drill_event",
                "history",
                "One row for each change of a drill. No SQL statement changes or removes one.",
            ),
            (
                "drill_notice",
                "history",
                "One row for each missed drill whose notice was delivered; the first stays. No SQL statement changes "
                "or removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.qualification",
        title="Crew qualification results and the crew-wide drift check record (AD-566a, BF-1019)",
        owner_module="probos.cognitive.qualification",
        owner_symbol="QualificationStore",
        canonical_path="qualification_results.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "No delete path: the module holds no DELETE FROM. qualification_results keeps every "
            "test result, because drift analysis reads each agent's recent history against its "
            "baseline (7,225 rows on the reference vessel, per issue 1930); set_baseline updates "
            "only the is_baseline flag. drift_check_run is append-only, one small row per "
            "finished crew-wide check (weekly by default)."
        ),
        notes=(
            "Started in ProbOSRuntime.start (AD-566a); a start failure leaves the runtime without "
            "the harness and the drift scheduler. Stopped by shutdown() (step 'qualification store "
            "stop'), after the drift scheduler. BF-1019's drift_check_run is created at start when "
            "missing, so a file from before it gains the table on the next boot. AD-1374 S1's "
            "notice_state column is added at start when missing; rows already there read ''. "
            "AD-1374 S2b's qualification_session_trace is created at start when missing too: one "
            "row per qualification session of an agent with a sovereign id, append-only, no probe "
            "text; its one reader is qualification.session_trace_line."
        ),
        table_records=(
            ("qualification_results", "current-state", "No history is named."),
            (
                "drift_check_run",
                "history",
                "One row for each crew-wide check that ended. No SQL statement changes or removes one.",
            ),
            (
                "qualification_session_trace",
                "history",
                "One row for each session where the agent's sovereign id matched at the start and at the end. No SQL "
                "statement changes or removes one.",
            ),
        ),
    ),
    StoreDeclaration(
        id="cognitive.belief-shadow",
        title="Belief revision shadow ledger: the change each revision hook would make (AD-1426)",
        owner_module="probos.cognitive.belief_shadow_store",
        owner_symbol="BeliefShadowStore",
        canonical_path="belief_shadow.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only: one belief_shadow_event row per recorded change, and no UPDATE. Each append deletes "
            "the rows older than belief_revision.shadow_retention_days (default 90) in the same transaction. "
            "A divergent notebook pair gives two rows each time AD-554 reports it; an AD-403 episode pair gives "
            "one row when a dream first links it; an AD-583f mismatch gives a row per post, provider and claim "
            "digest, and the docstring of BeliefShadowRecorder.record_observable_mismatch states when a repeat "
            "gives another (its memory of keys is bounded and starts empty at each boot)."
        ),
        notes=(
            "Built only while belief_revision.enabled is true, by build_belief_shadow in ProbOSRuntime.start. "
            "Opened through the ConnectionFactory for each call and closed before it returns, so shutdown has "
            "no step for it. Schema version in PRAGMA user_version; a file of another version, or a "
            "version-0 file holding schema objects, is never written. Reset tier 2 removes it; a soft reset "
            "keeps it."
        ),
        table_records=(
            ("belief_shadow_event", "working-record", "A shadow measurement. A write removes the rows past their age."),
        ),
    ),
    StoreDeclaration(
        id="cognitive.deliberation-shadow",
        title="Deliberation shadow: how each group chat fan-out spread and converged (AD-1428)",
        owner_module="probos.cognitive.deliberation_shadow_store",
        owner_symbol="DeliberationShadowStore",
        canonical_path="deliberation_shadow.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only: per measured group chat fan-out, one deliberation_shadow_event row, (AD-1428 S3b) one "
            "retraction_shadow_event row and (AD-1428 S3) one independence_shadow_event row per converged reading of "
            "the gate, and no UPDATE. Each write deletes its table's rows older than "
            "group_chat.deliberation_metrics_retention_days (default 90) in the same transaction. No reply text, "
            "callsign, agent id, episode id, claim, source or conflict id is stored."
        ),
        notes=(
            "Built only while group_chat.deliberation_metrics_enabled is true, by build_deliberation_shadow in "
            "ProbOSRuntime.start; group_chat_fanout writes it after its rounds. Opened through the ConnectionFactory "
            "for each call and released before it returns, so shutdown has no step for it. Schema version in PRAGMA "
            "user_version; a file of another version, a version-0 file holding schema objects, or a version-1 file "
            "whose deliberation table lacks a column the store's statements name is never written; start() adds the "
            "retraction table to a version-1 file written before AD-1428 S3b. The retraction reading only reads the "
            "event log. Reset tier 2 removes it; a soft reset keeps it."
        ),
        table_records=(
            (
                "deliberation_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
            (
                "retraction_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
            (
                "independence_shadow_event",
                "working-record",
                "A shadow measurement. A write removes the rows past their age.",
            ),
        ),
    ),
)
