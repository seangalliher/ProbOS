"""BF-1018: store declarations owned by the substrate layer.

Data only -- no import of the stores declared here. See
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
        id="substrate.event-log",
        title="Event log",
        owner_module="probos.substrate.event_log",
        owner_symbol="EventLog",
        canonical_path="events.db",
        criticality=StoreCriticality.REQUIRED,
        lifecycle_owner="probos.startup.infrastructure.boot_infrastructure",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "event_log.retention_days (default 7, in days the ship ran) and "
            "event_log.max_rows (default 100,000), by EventLog.prune about "
            "once an hour while the ship runs."
        ),
        notes=(
            "Reset tier 1 (a soft reset) removes the file, and the ids of the "
            "new log start again at 1."
        ),
        declared_changes=(
            (
                "events", "delete", "probos.substrate.event_log:EventLog._delete_head", 1,
                "The retention pass. The same transaction writes the truncation anchor first (BF-942): the last row "
                "that goes. Only the last pass is kept there.",
            ),
            (
                "events", "delete", "probos.substrate.event_log:EventLog.wipe", 1,
                "Filed in #2333: AD-1456 R4, no marker stays.",
            ),
        ),
        table_records=(
            (
                "events",
                "history",
                "One row for each event, in a hash chain. The retention pass removes the oldest rows and leaves the "
                "truncation anchor (BF-942); wipe() empties the log.",
            ),
            (
                "events_truncation_anchor",
                "current-state",
                "From events: the last row that the last retention pass removed. Each pass overwrites the one before, "
                "so earlier passes have no history here.",
            ),
        ),
    ),
    StoreDeclaration(
        id="substrate.vessel-clock",
        title="Vessel clock stasis ledger",
        owner_module="probos.substrate.vessel_clock",
        owner_symbol="VesselClock",
        canonical_path="vessel_clock.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only by design: one stasis_interval row per boot that "
            "follows a stop, one row per past stasis an operator adds with "
            "probos record-stasis, one vessel_alive row the heartbeat updates in "
            "place, and one vessel_run row (BF-1041) that start() sets to "
            "running and a stop() that saves its final mark sets to stopped "
            "clean. A row that a boot wrote keeps the two marks its start was "
            "chosen from; a row an operator added has none. Deleting an "
            "interval would make every earlier memory older in vessel-active "
            "time, so the module holds no DELETE FROM. Growth is at most one "
            "small row per restart, and one per past stasis an operator adds."
        ),
        notes=(
            "Reset tier 2 (Recommissioning) removes the file with "
            "session_last.json; a soft reset keeps both. Started by Phase 4 "
            "(init_cognitive_services) and stopped by shutdown()."
        ),
        table_records=(
            ("vessel_run", "current-state", "No history is named."),
            ("vessel_alive", "current-state", "No history is named."),
            ("stasis_interval", "history", "One row for each stasis that a start inferred or an operator added. No SQL "
             "statement changes or removes one."),
        ),
    ),
)
