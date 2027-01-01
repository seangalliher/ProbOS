"""AD-1256: store declarations owned by the ward room.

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
        id="ward-room.threads",
        title="Ward Room threads, posts and endorsements",
        owner_module="probos.ward_room.threads",
        owner_symbol="ThreadManager",
        canonical_path="ward_room.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.ward_room.threads.ThreadManager",
        retention=StoreRetention.BOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Real, tiered and self-owned: retention_days=7 for regular posts, "
            "30 for endorsed, and 0 (never) for Captain posts, in days the ship "
            "ran, applied by ThreadManager.start_prune_loop when a pass is due; "
            "a ship's first pass that would move threads waits for the Captain "
            "(BF-1180)."
        ),
        notes=(
            "The prune loop archives to dated ``archives/ward_room_*.db`` "
            "sidecars, which AD-1265 treats as immutable-but-included. Those "
            "sidecars have no retention of their own and no declared "
            "lifecycle -- they are the store's undeclared tail, and the honest "
            "record of that is this note rather than a field, because nothing "
            "in this slice measures or prunes them."
        ),
        companion_schema_modules=("probos.ward_room.models",),
        declared_changes=(
            (
                "post_earlier_bodies", "delete",
                "probos.ward_room.models:trigger posts_delete_takes_earlier_bodies", 1,
                "Filed in #2333: AD-1456 R6, a marker is not certain.",
            ),
            (
                "post_earlier_bodies", "delete", "probos.ward_room.models:trigger mod_actions_erase_takes_the_text", 1,
                "The Captain's erase (AD-754), which comes first. The row in mod_actions that fires it stays.",
            ),
            (
                "{}", "update", "probos.ward_room.messages:MessageStore.endorse", 1,
                "The table is threads or posts, and both are current states.",
            ),
        ),
        table_records=(
            ("channels", "current-state", "No history: a channel is archived in place."),
            (
                "threads",
                "current-state",
                "No history of its flags and counters. Title and body are written once. A retention pass can archive a "
                "thread before it goes; an erase leaves a row in mod_actions and no text.",
            ),
            (
                "posts",
                "current-state",
                "From post_earlier_bodies for an earlier text. An erase blanks the post and leaves a row in "
                "mod_actions, without content (AD-754).",
            ),
            (
                "endorsements",
                "current-state",
                "No history: a vote is changed or withdrawn in place, and goes with its thread.",
            ),
            (
                "memberships",
                "current-state",
                "No history: role and last_seen are set in place, and leaving a channel removes the row "
                "(#2312, #2325).",
            ),
            (
                "credibility",
                "current-state",
                "From posts and endorsements for the totals. No history of the restrictions.",
            ),
            (
                "prune_state",
                "current-state",
                "No history: one row with the time of the last completed retention pass.",
            ),
            (
                "post_earlier_bodies",
                "history",
                "A trigger adds a row at each edit. Rows go with their post, and by the Captain's erase, which comes "
                "first (AD-754).",
            ),
            (
                "mod_actions",
                "history",
                "One row for each erase: ids, a time and a set reason, no text. No SQL statement changes or removes "
                "one; a full reset (tier 3) copies the database to archives/ and deletes it.",
            ),
        ),
    ),
)
