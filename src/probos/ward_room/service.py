"""WardRoomService — thin facade over ChannelManager, ThreadManager, MessageStore."""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from typing import Any

import aiosqlite

from probos.admission.seam import check_at
from probos.admission.taxonomy import EFFECT_STORE_WRITE
from probos.config import format_trust
from probos.protocols import ConnectionFactory, DatabaseConnection, EventEmitterMixin
from probos.visiting_officers import (
    CAP_DM_RECEIVE,
    CAP_DM_SEND,
    CAP_WARD_ROOM_POST,
    CAP_WARD_ROOM_READ,
    is_visiting_identity,
    require_visitor_capability,
)
from probos.ward_room.channels import ChannelManager
from probos.ward_room.erase import EraseReport, empty_log
from probos.ward_room.find import FindReport, find_in_ward_room
from probos.ward_room.lookup import LookupGrounding, LookupResult, WardRoomRecordLookup, lookup_grounding
from probos.ward_room.origins import ORIGIN_REFUSED, RecordOriginReader
from probos.ward_room.messages import MessageStore
from probos.ward_room.models import (
    WardRoomChannel,
    WardRoomCredibility,
    WardRoomPost,
    WardRoomThread,
    _SCHEMA,
)
from probos.ward_room.receipt_facts import DmFactsPage, DmReceiptFacts
from probos.ward_room.threads import ThreadManager

logger = logging.getLogger(__name__)

# BF-903 (#1581): the channel type a visiting officer's write lands in. Read only for a visiting
# officer, so a crew write costs no query; a DM channel needs dm.send, any other ward_room.post.
_CHANNEL_TYPE_OF_CHANNEL = "SELECT channel_type FROM channels WHERE id = ?"
_CHANNEL_TYPE_OF_THREAD = "SELECT c.channel_type FROM threads t JOIN channels c ON c.id = t.channel_id WHERE t.id = ?"
_CHANNEL_TYPE_OF_POST = "SELECT c.channel_type FROM posts p JOIN threads t ON t.id = p.thread_id JOIN channels c ON c.id = t.channel_id WHERE p.id = ?"


class WardRoomService(EventEmitterMixin):
    """Ship's Computer communication fabric — Reddit-style threaded discussions."""

    _admission: object = None  # AD-1346 M3e4b (D233, set_admission): None checks nothing

    def __init__(
        self,
        db_path: str | None = None,
        emit_event: Any = None,
        episodic_memory: Any = None,
        ontology: Any = None,
        hebbian_router: Any = None,
        connection_factory: ConnectionFactory | None = None,
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
        vessel_clock: Any = None,  # BF-1180: the runtime's VesselClock; None ages threads in calendar time
    ):
        self._vessel_clock = vessel_clock
        self.db_path = db_path
        self._db: DatabaseConnection | None = None
        self._emit_event = emit_event
        self._episodic_memory = episodic_memory
        self._ontology = ontology
        self._hebbian_router = hebbian_router
        self._connection_factory = connection_factory
        self._identity_registry = identity_registry
        if self._connection_factory is None:
            from probos.storage.sqlite_factory import default_factory
            self._connection_factory = default_factory

        # Sub-services (created in start())
        self._channels: ChannelManager | None = None
        self._threads: ThreadManager | None = None
        self._messages: MessageStore | None = None
        self._last_stats: dict[str, Any] | None = None
        self._stats_version = 0  # AD-1446: goes up when rows may have gone; see _drop_stats
        self._receipt_facts: DmReceiptFacts | None = None  # AD-1229: built in start()
        self._visiting_officers: Any = None  # BF-903: AD-701's registry, attached by finalize when it is on
        self._archive_dir: Any = None  # AD-1347 S4: where the prune writes its archive; set by start_prune_loop
        self._lookup_grounding = LookupGrounding()  # BF-1020 S2: the ids each reader's found lookups returned
        self._record_origins: RecordOriginReader | None = None  # AD-1443: see attach_record_origins

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def start(self) -> None:
        """Open DB, run schema, create default channels, wire sub-services."""
        if self.db_path:
            self._db = await self._connection_factory.connect(self.db_path)
            # AD-615: WAL mode for concurrent read/write performance.
            # Matches trust.py:161, routing.py:74 pattern (BF-099 canonical).
            await self._db.execute("PRAGMA journal_mode=WAL")
            await self._db.execute("PRAGMA busy_timeout=5000")
            # AD-615: WAL-safe synchronous downgrade — only WAL checkpoints
            # require full fsync. Reduces write latency ~50% under sustained
            # load without sacrificing durability.
            await self._db.execute("PRAGMA synchronous=NORMAL")
            # AD-615: Verify WAL mode was accepted (can fail on network filesystems)
            async with self._db.execute("PRAGMA journal_mode") as cursor:
                row = await cursor.fetchone()
                actual_mode = row[0] if row else "unknown"
                if actual_mode != "wal":
                    logger.warning(
                        "Ward Room DB: WAL mode not accepted (got %s) — "
                        "concurrent performance may be degraded",
                        actual_mode,
                    )
                else:
                    logger.debug("Ward Room DB: WAL mode enabled")
            # AD-1445 (#2359): freed bytes are overwritten. An erase asks whether this holds, and is refused if not.
            await self._db.execute("PRAGMA secure_delete=ON")
            await self._db.execute("PRAGMA foreign_keys = ON")
            self._db.row_factory = aiosqlite.Row
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
            # AD-424: Schema migration — add thread_mode and max_responders if missing
            try:
                await self._db.execute("ALTER TABLE threads ADD COLUMN thread_mode TEXT NOT NULL DEFAULT 'discuss'")
            except sqlite3.OperationalError:
                pass
            try:
                await self._db.execute("ALTER TABLE threads ADD COLUMN max_responders INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError:
                pass
            # AD-1443 (#2320): a reply's source, for a table made before it. Asked for first, so a failed ALTER is raised.
            async with self._db.execute("PRAGMA table_info(posts)") as cursor:
                post_columns = {row[1] async for row in cursor}
            if "origin_ref" not in post_columns:
                await self._db.execute("ALTER TABLE posts ADD COLUMN origin_ref TEXT")
            # AD-485: archived flag for DM message archival
            try:
                await self._db.execute("ALTER TABLE threads ADD COLUMN archived INTEGER NOT NULL DEFAULT 0")
            except sqlite3.OperationalError:
                pass
            await self._db.commit()
            # AD-613: Index on archived column (must be after ALTER TABLE above)
            await self._db.execute(
                "CREATE INDEX IF NOT EXISTS idx_threads_channel_archived "
                "ON threads(channel_id, archived)"
            )
            await self._db.commit()

        # Wire sub-services (share DB connection)
        self._messages = MessageStore(
            db=self._db,
            emit_fn=self._emit,
            episodic_memory=self._episodic_memory,
            hebbian_router=self._hebbian_router,
            format_trust_fn=format_trust,
            identity_registry=self._identity_registry,
        )
        self._channels = ChannelManager(
            db=self._db,
            ontology=self._ontology,
            subscribe_fn=self._messages.subscribe,
        )
        self._threads = ThreadManager(
            db=self._db,
            emit_fn=self._emit,
            episodic_memory=self._episodic_memory,
            hebbian_router=self._hebbian_router,
            format_trust_fn=format_trust,
            channel_cache=self._channels._channel_cache,
            identity_registry=self._identity_registry,
            vessel_clock=self._vessel_clock,
        )

        await self._channels._ensure_default_channels()
        await self._channels._refresh_channel_cache()
        # Share refreshed cache reference with threads
        self._threads._channel_cache = self._channels._channel_cache
        # AD-1229: body-free DM receipt facts over the same connection; runs nothing until asked.
        self._receipt_facts = DmReceiptFacts(db=self._db)

    async def stop(self) -> None:
        self._receipt_facts = None  # AD-1229: it reads through the connection closed below
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def is_started(self) -> bool:
        """Whether the Ward Room database connection is active."""
        return self._db is not None

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f / BF-113: Delegate social verification wiring to sub-services."""
        if self._threads:
            self._threads.set_social_verification(svc)
        if self._messages:
            self._messages.set_social_verification(svc)

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry into the message store, for the AD-453
        mention links. The Ward Room sends no TaskEvent, so it holds no dispatcher. BF-1057 (#2142, D4): and into the
        thread manager; both read the @mentions of the events they emit with the registry's callsigns."""
        if self._threads:
            self._threads.attach_callsign_registry(callsign_registry)
        if self._messages:
            self._messages.attach_callsign_registry(callsign_registry)

    def set_echo_services(
        self,
        thread_echo_analyzer: Any = None,
        observable_state_verifier: Any = None,
        bridge_alerts: Any = None,
        ward_room_router: Any = None,
        belief_shadow: Any = None,  # AD-1426 S3 (#2074): the runtime's BeliefShadowRecorder, or None
    ) -> None:
        """AD-583f/583g: Delegate echo detection wiring to sub-services."""
        if self._threads:
            self._threads.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
                belief_shadow=belief_shadow,
            )
        if self._messages:
            self._messages.set_echo_services(
                thread_echo_analyzer=thread_echo_analyzer,
                observable_state_verifier=observable_state_verifier,
                bridge_alerts=bridge_alerts,
                ward_room_router=ward_room_router,
                belief_shadow=belief_shadow,
            )

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    async def get_stats(self) -> dict[str, Any]:
        """Return basic Ward Room stats for monitoring."""
        if self._last_stats:
            return dict(self._last_stats)
        return await self._build_stats()

    async def _build_stats(self) -> dict[str, Any]:
        """Build stats from DB."""
        if not self._db:
            return {"total_threads": 0, "total_posts": 0, "total_endorsements": 0,
                    "oldest_thread_at": None, "db_size_bytes": 0}

        import os
        began = self._stats_version  # AD-1446: read before the first count
        stats: dict[str, Any] = {}

        async with self._db.execute("SELECT COUNT(*) FROM threads") as cur:
            stats["total_threads"] = (await cur.fetchone())[0]
        async with self._db.execute("SELECT COUNT(*) FROM posts") as cur:
            stats["total_posts"] = (await cur.fetchone())[0]
        async with self._db.execute("SELECT COUNT(*) FROM endorsements") as cur:
            stats["total_endorsements"] = (await cur.fetchone())[0]
        async with self._db.execute("SELECT MIN(created_at) FROM threads") as cur:
            row = await cur.fetchone()
            stats["oldest_thread_at"] = row[0] if row and row[0] else None
        if self.db_path:
            loop = asyncio.get_running_loop()
            stats["db_size_bytes"] = await loop.run_in_executor(
                None, lambda: os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
            )
        else:
            stats["db_size_bytes"] = 0

        if began == self._stats_version:  # AD-1446: else rows may have gone meanwhile, and these counts are older
            self._last_stats = stats
        return stats

    def _drop_stats(self) -> None:
        """AD-1446 (#2359): rows may have gone. The kept count goes, and a count that is under way will not be kept.

        The erase and both retention methods call it in a ``finally``, so it never waits.
        """
        self._stats_version += 1
        self._last_stats = None

    # ------------------------------------------------------------------
    # Late-init wiring
    # ------------------------------------------------------------------

    def set_ontology(self, ontology: Any) -> None:
        """Inject ontology reference (constructed after WardRoom)."""
        self._ontology = ontology

    def attach_visiting_officers(self, registry: Any) -> None:
        """BF-903 (#1581): late-bind AD-701's registry, which finalize builds after the Ward Room.

        Unattached (and whenever AD-701 is off), a visiting officer's DID is refused at every
        guarded entry. A crew member's or the Captain's id is never looked up either way.
        """
        self._visiting_officers = registry

    def set_admission(self, service: object) -> None:
        """AD-1346 M3e4b (D233): the service the four content-write entries hand ``check_at``; None checks nothing. AD-1346 M3e4d5 (D315): it hands it on to the channel manager when ``start`` has built one."""
        self._admission = service
        if self._channels is not None:  # AD-1346 M3e4d5 (D315): the channel manager's two checks; before start there is none
            self._channels.set_admission(service)

    def _require_visitor(self, actor_id: str, capability: str, entry: str) -> None:
        """BF-903: refuse a visiting officer whose session lacks ``capability`` at ``entry``; anyone else passes."""
        require_visitor_capability(
            actor_id,
            capability,
            surface=f"ward_room.{entry}",
            identity_registry=self._identity_registry,
            visiting_officers=self._visiting_officers,
        )

    async def _require_visitor_write(self, actor_id: str, entry: str, query: str, key: str) -> None:
        """BF-903: a visiting officer's write needs dm.send in a DM channel and ward_room.post elsewhere."""
        if not is_visiting_identity(self._identity_registry, actor_id):
            return
        channel_type = ""
        if self._db is not None:
            async with self._db.execute(query, (key,)) as cursor:
                row = await cursor.fetchone()
            channel_type = row[0] if row else ""
        capability = CAP_DM_SEND if channel_type == "dm" else CAP_WARD_ROOM_POST
        self._require_visitor(actor_id, capability, entry)

    # ------------------------------------------------------------------
    # Channel delegation
    # ------------------------------------------------------------------

    async def list_channels(self, agent_id: str | None = None) -> list[WardRoomChannel]:
        self._require_visitor(agent_id or "", CAP_WARD_ROOM_READ, "list_channels")  # BF-903
        return await self._channels.list_channels(agent_id)

    async def create_channel(
        self, name: str, channel_type: str, created_by: str,
        department: str = "", description: str = "",
    ) -> WardRoomChannel:
        return await self._channels.create_channel(name, channel_type, created_by, department, description)

    async def get_channel(self, channel_id: str) -> WardRoomChannel | None:
        return await self._channels.get_channel(channel_id)

    async def get_or_create_dm_channel(
        self, agent_a_id: str, agent_b_id: str,
        callsign_a: str = "", callsign_b: str = "",
    ) -> WardRoomChannel:
        for participant in (agent_a_id, agent_b_id):  # BF-903: a visiting officer in a DM must be able to receive it
            self._require_visitor(participant, CAP_DM_RECEIVE, "get_or_create_dm_channel")
        return await self._channels.get_or_create_dm_channel(agent_a_id, agent_b_id, callsign_a, callsign_b)

    def get_channel_snapshot(self) -> list[dict[str, Any]]:
        return self._channels.get_channel_snapshot() if self._channels else []

    async def archive_channel(self, channel_id: str) -> None:
        """Archive a channel by ID (LoD-safe public API)."""
        if self._channels:
            await self._channels.archive_channel(channel_id)

    async def get_channel_by_name(self, name: str) -> WardRoomChannel | None:
        """Get a channel by name (LoD-safe public API)."""
        if self._channels:
            return await self._channels.get_channel_by_name(name)
        return None

    async def get_channel_by_department(self, department: str) -> WardRoomChannel | None:
        """AD-616: Get channel by department (LoD-safe public API)."""
        if self._channels:
            return await self._channels.get_channel_by_department(department)
        return None

    async def get_channel_by_type(self, channel_type: str) -> WardRoomChannel | None:
        """AD-616: Get channel by type (LoD-safe public API)."""
        if self._channels:
            return await self._channels.get_channel_by_type(channel_type)
        return None

    # ------------------------------------------------------------------
    # Thread delegation
    # ------------------------------------------------------------------

    async def list_threads(
        self, channel_id: str, limit: int = 50, offset: int = 0, sort: str = "recent",
        include_archived: bool = False,
    ) -> list[WardRoomThread]:
        return await self._threads.list_threads(channel_id, limit, offset, sort, include_archived)

    async def count_threads(self, channel_id: str) -> int:
        """AD-613: Return thread count for a channel without fetching rows."""
        return await self._threads.count_threads(channel_id)

    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        """AD-614: Count posts by a specific author in a thread."""
        return await self._threads.count_posts_by_author(thread_id, author_id)

    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None:
        """AD-1458 (#2316): ``ThreadManager.count_newer_posts``: the posts later than ``after`` by others than ``not_by``,
        the two ids of one agent."""
        return await self._threads.count_newer_posts(thread_id, after, not_by=not_by)

    async def get_conversation_counts(
        self, since: float, until: float, *, not_crew: tuple[str, ...], limit: int,
    ) -> dict[str, Any] | None:
        """AD-1393 S2b (#1973): ``ThreadManager.get_conversation_counts`` for the window ``[since, until)``."""
        return await self._threads.get_conversation_counts(since, until, not_crew=not_crew, limit=limit)

    async def get_agent_comm_stats(
        self, agent_id: str, since: float | None = None,
    ) -> dict[str, int | float]:
        """AD-630: Aggregate communication stats for leadership feedback.

        Args:
            agent_id: Agent sovereign ID.
            since: Optional Unix timestamp. If provided, stats cover
                   the window [since, now]. If None, all-time stats.

        Returns:
            Dict with keys: posts_total, endorsements_given,
            endorsements_received, credibility_score.
        """
        posts_total = await self._threads.count_all_posts_by_author(agent_id, since)
        endorsements_given = await self._messages.count_endorsements_by_voter(agent_id, since)
        endorsements_received = await self._messages.count_endorsements_for_author(agent_id, since)
        cred = await self._messages.get_credibility(agent_id)
        return {
            "posts_total": posts_total,
            "endorsements_given": endorsements_given,
            "endorsements_received": endorsements_received,
            "credibility_score": cred.credibility_score,
        }

    async def check_dm_convergence(self, thread_id: str) -> dict | None:
        """AD-623: Check if a DM thread has converged."""
        from probos.ward_room.threads import check_dm_convergence
        if not self._db:
            return None
        return await check_dm_convergence(self._db, thread_id)

    async def browse_threads(
        self, agent_id: str, channels: list[str] | None = None,
        thread_mode: str | None = None, limit: int = 10,
        since: float = 0.0, sort: str = "recent",
    ) -> list[WardRoomThread]:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "browse_threads")  # BF-903
        return await self._threads.browse_threads(agent_id, channels, thread_mode, limit, since, sort)

    async def get_recent_activity(
        self, channel_id: str, since: float, limit: int = 10,
    ) -> list[dict[str, Any]]:
        return await self._threads.get_recent_activity(channel_id, since, limit)

    async def get_posts_by_author(
        self,
        author_callsign: str,
        limit: int = 5,
        since: float | None = None,
        thread_id: str | None = None,
    ) -> list[dict]:
        """Get recent posts by a specific author."""
        return await self._threads.get_posts_by_author(author_callsign, limit, since, thread_id)

    async def create_thread(
        self, channel_id: str, author_id: str, title: str, body: str,
        author_callsign: str = "", thread_mode: str = "discuss", max_responders: int = 0,
    ) -> WardRoomThread:
        await self._require_visitor_write(author_id, "create_thread", _CHANNEL_TYPE_OF_CHANNEL, channel_id)  # BF-903
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=author_id)  # AD-1346 M3e4b (D231): the thread's store-write check, in shadow, after BF-903's guard; it blocks nothing
        return await self._threads.create_thread(
            channel_id, author_id, title, body, author_callsign, thread_mode, max_responders,
            grounding=self._lookup_grounding.grounding_text(author_id),
        )

    async def update_thread(self, thread_id: str, **updates: Any) -> WardRoomThread | None:
        return await self._threads.update_thread(thread_id, **updates)

    async def get_thread(self, thread_id: str, **kwargs: Any) -> dict[str, Any] | None:
        return await self._threads.get_thread(thread_id, **kwargs)

    async def archive_dm_messages(self, max_age_hours: int = 24) -> int:
        return await self._threads.archive_dm_messages(max_age_hours)

    async def prune_old_threads(
        self, retention_days: int = 7, retention_days_endorsed: int = 30,
        retention_days_captain: int = 0, archive_path: str | None = None,
    ) -> dict[str, Any]:
        try:
            result = await self._threads.prune_old_threads(
                retention_days, retention_days_endorsed, retention_days_captain, archive_path,
            )
        finally:
            self._drop_stats()  # AD-1446: however this pass ended, for its batches are committed one by one
        await self._build_stats()  # AD-1446: after this pass
        return result

    async def count_pruneable(
        self, retention_days: int = 7, retention_days_endorsed: int = 30,
        retention_days_captain: int = 0,
    ) -> int:
        return await self._threads.count_pruneable(retention_days, retention_days_endorsed, retention_days_captain)

    async def start_prune_loop(self, config: Any, archive_dir: Any) -> None:
        self._archive_dir = archive_dir  # AD-1347 S4: the lookup reads what the prune writes
        await self._threads.start_prune_loop(config, archive_dir)

    async def stop_prune_loop(self) -> None:
        await self._threads.stop_prune_loop()

    async def run_prune(self, *, approve_up_to: int | None = None) -> dict[str, Any]:
        """BF-1180 (#2337): one retention pass now, or why there was none. ``ThreadManager.run_prune`` says how."""
        try:
            result = await self._threads.run_prune(approve_up_to=approve_up_to)
        finally:
            self._drop_stats()  # AD-1446: however the pass ended, a held one too
        if result["status"] == "completed":
            await self._build_stats()  # AD-1446: after a completed pass
        return result

    async def erase_record(self, kind: str, record_id: str) -> EraseReport | None:
        """AD-1445 (#2359): the Captain's erase of one reply or one thread by its whole id. None: no such record.

        ``kind`` is ``lookup.KIND_POST`` or ``KIND_THREAD``. Raises ``EraseRefused`` when nothing was erased, and
        ``EraseIncomplete`` when the live text is gone and the same request must do the rest.
        """
        try:
            report = await self._threads.erase_record(kind, record_id)
        finally:
            self._drop_stats()  # AD-1446: however it ended, and without counting here
        if report is not None:
            await empty_log(self._connection_factory, self.db_path)
        return report

    async def find_records_by_text(self, text: str) -> FindReport:
        """AD-1446 (#2359): the Captain's search for the ids that his erase takes, live and in every archive file.

        For his guarded route only: it asks nobody whether a reader may see a record. Reads only, over a connection of
        its own. ValueError for a text that ``find_pattern`` refuses.
        """
        return await find_in_ward_room(self._connection_factory, self.db_path, self._archive_dir, text)

    async def prune_report(self) -> dict[str, Any]:
        """BF-1180: what the next retention pass would move. Reads only."""
        return await self._threads.prune_report()

    async def lookup_record(self, requester_id: str, ref: str) -> LookupResult:
        """AD-1347 S4: one thread or post by id, live or archived, as ``requester_id`` may see it."""
        result = await self._record_lookup().lookup(requester_id, ref, archive_dir=self._archive_dir)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # BF-1020 S2: for this reader's posts
        return result

    async def list_room(self, requester_id: str, room: str) -> LookupResult:
        """AD-1440 (#2338): the newest threads of an open room by its name, as ``requester_id`` may see them. Reads only."""
        result = await self._record_lookup().list_room(requester_id, room)
        self._lookup_grounding.note(requester_id, lookup_grounding(result))  # the ids it listed, for this reader's posts
        return result

    def _record_lookup(self) -> WardRoomRecordLookup:
        return WardRoomRecordLookup(
            db=self._db, channels=self._channels, members=self._messages,
            identity_registry=self._identity_registry,
            records=self._record_origins,
        )

    def attach_record_origins(self, records: RecordOriginReader | None) -> None:
        """AD-1443 (#2320): let a reply name a Ship's Records entry as its source. Without it none can be named or shown."""
        self._record_origins = records

    async def readable_origin(self, author_id: str, origin_ref: str) -> str | None:
        """AD-1443: ``origin_ref`` as a reply by ``author_id`` stores it, or None when that author cannot read it."""
        return await self._record_lookup().readable_origin(author_id, origin_ref, archive_dir=self._archive_dir)

    async def _checked_origin(self, author_id: str, origin_ref: str | None) -> str | None:
        """AD-1443: the source to store. None or "" is none given; one the author cannot read raises ``ValueError``."""
        if not origin_ref:
            return None
        readable = await self.readable_origin(author_id, origin_ref)
        if readable is None:
            logger.info("AD-1443: a reply by %s names a source it cannot read; it is refused", author_id)
            raise ValueError(ORIGIN_REFUSED)
        return readable

    # ------------------------------------------------------------------
    # Message delegation
    # ------------------------------------------------------------------

    async def create_post(
        self, thread_id: str, author_id: str, body: str,
        parent_id: str | None = None, author_callsign: str = "",
        *, wakes_crew: bool = True,  # BF-1131: MessageStore.create_post says what it does
        origin_ref: str | None = None,  # AD-1443: post:<id> or record:<path>; ValueError if the author cannot read it
    ) -> WardRoomPost:
        await self._require_visitor_write(author_id, "create_post", _CHANNEL_TYPE_OF_THREAD, thread_id)  # BF-903
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=author_id)  # AD-1346 M3e4b (D231): the post's store-write check, in shadow, after BF-903's guard; it blocks nothing
        return await self._messages.create_post(
            thread_id, author_id, body, parent_id, author_callsign,
            grounding=self._lookup_grounding.grounding_text(author_id), wakes_crew=wakes_crew,
            origin_ref=await self._checked_origin(author_id, origin_ref),
        )

    async def get_post(self, post_id: str) -> dict[str, Any] | None:
        return await self._messages.get_post(post_id)

    async def edit_post(self, post_id: str, author_id: str, new_body: str) -> WardRoomPost:
        await self._require_visitor_write(author_id, "edit_post", _CHANNEL_TYPE_OF_POST, post_id)  # BF-903
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=author_id)  # AD-1346 M3e4b (D231): the edit's store-write check, in shadow, after BF-903's guard; it blocks nothing
        return await self._messages.edit_post(post_id, author_id, new_body)

    async def endorse(
        self, target_id: str, target_type: str, voter_id: str, direction: str,
    ) -> dict[str, Any]:
        self._require_visitor(voter_id, CAP_WARD_ROOM_POST, "endorse")  # BF-903
        check_at(self._admission, effect=EFFECT_STORE_WRITE, presented_id=voter_id)  # AD-1346 M3e4b (D231): the endorsement's store-write check, in shadow, after BF-903's guard; it blocks nothing
        return await self._messages.endorse(target_id, target_type, voter_id, direction)

    async def get_credibility(self, agent_id: str) -> WardRoomCredibility:
        return await self._messages.get_credibility(agent_id)

    async def subscribe(self, agent_id: str, channel_id: str, role: str = "member") -> None:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "subscribe")  # BF-903
        await self._messages.subscribe(agent_id, channel_id, role)

    def check_subscribe(self, agent_id: str) -> None:
        """BF-903 (A4): raise ``VisitorScopeRefused`` exactly where ``subscribe(agent_id, ...)`` would, and do nothing else.

        A caller that subscribes several members, or writes its own rows first, checks every member before its
        first side effect, so a refused visiting officer changes nothing (``AssignmentService``).
        """
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, entry="subscribe")  # BF-903 (A4): subscribe's check, with no side effect

    async def unsubscribe(self, agent_id: str, channel_id: str) -> None:
        await self._messages.unsubscribe(agent_id, channel_id)

    async def update_last_seen(self, agent_id: str, channel_id: str, *, up_to: float | None = None) -> None:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "update_last_seen")  # BF-903
        await self._messages.update_last_seen(agent_id, channel_id, up_to=up_to)

    async def get_unread_counts(self, agent_id: str) -> dict[str, int]:
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "get_unread_counts")  # BF-903
        return await self._messages.get_unread_counts(agent_id)

    async def get_last_seen(self, agent_id: str) -> dict[str, float]:
        """AD-1438 (#2311): the agent's saved read position in each channel it belongs to."""
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "get_last_seen")  # BF-903
        return await self._messages.get_last_seen(agent_id)

    async def list_items_between(
        self, agent_id: str, channel_id: str, after: float, up_to: float,
    ) -> list[dict[str, Any]]:
        """AD-1438 (#2311): the threads and posts of a channel in a window, as ids, authors and times."""
        self._require_visitor(agent_id, CAP_WARD_ROOM_READ, "list_items_between")  # BF-903
        return await self._threads.list_items_between(agent_id, channel_id, after, up_to)

    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Agent IDs subscribed to a channel."""
        return await self._messages.get_channel_subscriber_ids(channel_id)

    async def get_all_channel_members(self) -> dict[str, set[str]]:
        """AD-621: {channel_id: {agent_ids}} for membership cache."""
        return await self._messages.get_all_channel_members()

    async def get_unread_dms(self, agent_id: str, limit: int = 3, exchange_limit: int = 0) -> list[dict]:
        self._require_visitor(agent_id, CAP_DM_RECEIVE, "get_unread_dms")  # BF-903
        return await self._messages.get_unread_dms(agent_id, limit, exchange_limit=exchange_limit)

    async def dm_receipt_facts(
        self, author_id: str, *, since: float, limit: int, channel_names: tuple[str, ...] = (),
    ) -> DmFactsPage:
        """AD-1229: delivery and reply facts for DM threads ``author_id`` wrote -- never their text."""
        if self._receipt_facts is None:
            return DmFactsPage(threads=(), truncated=False)
        return await self._receipt_facts.threads_by_author(
            author_id, since=since, limit=limit, channel_names=channel_names,
        )
