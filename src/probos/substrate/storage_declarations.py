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
    ),
)
