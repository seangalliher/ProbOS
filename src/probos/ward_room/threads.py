"""ThreadManager — thread CRUD, browsing, pruning, and archival."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
import uuid
from typing import Any, Callable, NamedTuple

from probos.cognitive.similarity import jaccard_similarity, text_to_words
from probos.cycle_trace import current_cycle_id  # AD-1360 (#1828)
from probos.execution.workspace_results import await_result_task  # BF-1180: the shared wait that outlasts a cancel
from probos.substrate.vessel_clock import VesselClock, retention_cutoff, utc_text
from probos.ward_room.erase import EraseReport, erase_from_ward_room  # AD-1445 (#2359)
from probos.ward_room.lookup import ARCHIVE_GLOB, MAX_ARCHIVE_BYTES, MAX_LINE_BYTES
from probos.ward_room.models import WardRoomThread, extract_mentions
from probos.ward_room.unread import MAX_WINDOW_ITEMS  # AD-1438 (#2311)

logger = logging.getLogger(__name__)

#: BF-1180 (#2337): threads archived and deleted in one commit. A pass over a backlog is many short
#: transactions, and one that fails repeats at most this many archive records.
PRUNE_BATCH_THREADS = 100
#: BF-1180: ids bound in one statement, below SQLite's variable limit on every build (999 before 3.32).
MAX_SQL_IDS = 500
#: BF-1180: seconds after a start before the first look, so that a pass that is due does not compete with the start.
PRUNE_START_DELAY_SECONDS = 300.0

# BF-1180: every column of the pruned rows goes to the archive, because the prune then deletes them.
_THREAD_COLUMNS = (
    "id", "channel_id", "author_id", "author_callsign", "title", "body", "created_at", "last_activity",
    "thread_mode", "net_score", "reply_count", "max_responders", "locked", "pinned", "archived", "channel_name",
)
_POST_COLUMNS = (
    "id", "parent_id", "author_id", "author_callsign", "body", "created_at", "edited_at", "deleted",
    "delete_reason", "deleted_by", "net_score", "origin_ref",
)
_ENDORSEMENT_COLUMNS = ("target_id", "target_type", "voter_id", "direction", "created_at")
#: BF-1180: a thread the pass may move. It binds the cutoff of every thread, then the one of a thread voted up.
_PRUNEABLE = "pinned = 0 AND last_activity < ? AND (net_score <= 0 OR last_activity < ?)"
#: BF-1180: a thread's posts and votes as one text: the number of posts, their newest edit time, the number of votes
#: and their newest time. The pass reads it with the rows it archives and deletes the thread only if it is unchanged.
#: Limit (#2333): a change that leaves this text the same is missed. This can happen when two writes fall in one clock
#: tick, or after the clock stepped back.
_THREAD_STATE = (
    "((SELECT COUNT(*) || ' ' || COALESCE(MAX(edited_at), 0) FROM posts WHERE thread_id = threads.id) || ' ' || "
    "(SELECT COUNT(*) || ' ' || COALESCE(MAX(created_at), 0) FROM endorsements WHERE target_id = threads.id "
    "OR target_id IN (SELECT id FROM posts WHERE thread_id = threads.id)))"
)
_THREADS_SQL = (
    "SELECT " + ", ".join(_THREAD_COLUMNS) + ", " + _THREAD_STATE
    + " FROM threads WHERE " + _PRUNEABLE + " AND id IN ({ids}) ORDER BY last_activity, id"
)
_POSTS_SQL = (
    "SELECT thread_id, " + ", ".join(_POST_COLUMNS) + " FROM posts WHERE thread_id IN ({ids}) ORDER BY created_at, id"
)
_ENDORSEMENTS_SQL = "SELECT id, " + ", ".join(_ENDORSEMENT_COLUMNS) + " FROM endorsements WHERE target_id IN ({ids})"
_EARLIER_BODY_COLUMNS = ("body", "written_at", "replaced_at")
#: AD-1443 (#2320): what the posts said before their edits, oldest first. An edit moves ``_THREAD_STATE`` by its time.
_EARLIER_BODIES_SQL = (
    "SELECT post_id, " + ", ".join(_EARLIER_BODY_COLUMNS)
    + " FROM post_earlier_bodies WHERE post_id IN ({ids}) ORDER BY post_id, id"
)


class _PruneSelection(NamedTuple):
    """BF-1180 (#2337): the threads of one pass, chosen once. The report counts them, and the pass moves no other."""

    ids: list[str]  # oldest activity first
    cutoffs: tuple[float, float]  # what ``_PRUNEABLE`` binds
    now: float


def _archive_lines(records: list[dict[str, Any]]) -> list[bytes]:
    """Each record as its archive line: ASCII JSON and a newline."""
    return [(json.dumps(record) + "\n").encode("ascii") for record in records]


def _archive_size(archive_dir: Any) -> tuple[int, int]:
    """The number of the archive's monthly files and their bytes."""
    from pathlib import Path

    root = Path(archive_dir)
    sizes = [path.stat().st_size for path in root.glob(ARCHIVE_GLOB)] if root.is_dir() else []
    return len(sizes), sum(sizes)


# ------------------------------------------------------------------
# AD-506b: Standalone peer repetition detection (shared by threads + messages)
# ------------------------------------------------------------------

async def check_peer_similarity(
    db: Any, channel_id: str, author_id: str, body: str,
    window_seconds: float = 600.0, threshold: float = 0.5,
) -> list[dict[str, Any]]:
    """Check if body is similar to recent posts by OTHER authors in this channel.

    Returns list of matches: [{author_id, author_callsign, body_preview, similarity, post_id, timestamp}]
    ``timestamp`` is the matched row's created_at (BF-920: the cascade check names the earliest).
    Empty list = no peer similarity detected.
    """
    try:
        since = time.time() - window_seconds
        body_words = text_to_words(body)
        if not body_words:
            return []

        matches: list[dict[str, Any]] = []

        # Check recent threads by other authors
        async with db.execute(
            "SELECT id, author_id, author_callsign, body, created_at FROM threads "
            "WHERE channel_id = ? AND created_at > ? AND author_id != ? "
            "ORDER BY created_at DESC LIMIT 20",
            (channel_id, since, author_id),
        ) as cursor:
            async for row in cursor:
                sim = jaccard_similarity(body_words, text_to_words(row[3] or ""))
                if sim >= threshold:
                    matches.append({
                        "author_id": row[1],
                        "author_callsign": row[2] or row[1][:8],
                        "body_preview": (row[3] or "")[:100],
                        "similarity": sim,
                        "post_id": row[0],
                        "timestamp": row[4],  # threads.created_at (BF-920)
                    })

        # Check recent replies by other authors
        async with db.execute(
            "SELECT p.id, p.author_id, p.author_callsign, p.body, p.created_at FROM posts p "
            "JOIN threads t ON p.thread_id = t.id "
            "WHERE t.channel_id = ? AND p.created_at > ? AND p.author_id != ? AND p.deleted = 0 "
            "ORDER BY p.created_at DESC LIMIT 20",
            (channel_id, since, author_id),
        ) as cursor:
            async for row in cursor:
                sim = jaccard_similarity(body_words, text_to_words(row[3] or ""))
                if sim >= threshold:
                    matches.append({
                        "author_id": row[1],
                        "author_callsign": row[2] or row[1][:8],
                        "body_preview": (row[3] or "")[:100],
                        "similarity": sim,
                        "post_id": row[0],
                        "timestamp": row[4],  # posts.created_at (BF-920)
                    })

        matches.sort(key=lambda m: m["similarity"], reverse=True)
        return matches
    except Exception:
        logger.debug("AD-506b: Peer similarity check failed", exc_info=True)
        return []


async def check_dm_convergence(
    db: Any, thread_id: str, window: int = 3, threshold: float = 0.55,
) -> dict[str, Any] | None:
    """AD-623: Detect mutual agreement in DM threads.

    Looks at the last ``window`` consecutive exchange pairs (A->B, B->A) in a
    DM thread. If the average Jaccard similarity across pairs >= threshold,
    the conversation has converged — both sides are restating the same position.

    Returns {"converged": True, "similarity": float, "exchange_count": int}
    if convergence detected, None otherwise.
    """
    try:
        async with db.execute(
            "SELECT author_id, body FROM posts "
            "WHERE thread_id = ? ORDER BY created_at DESC LIMIT ?",
            (thread_id, window * 2 + 2),
        ) as cursor:
            posts = [(row[0], row[1] or "") async for row in cursor]

        if len(posts) < 4:
            return None  # Need at least 2 exchange pairs

        # Reverse to chronological order
        posts.reverse()

        # Find consecutive exchange pairs (different authors)
        pairs: list[float] = []
        i = 0
        while i < len(posts) - 1 and len(pairs) < window:
            a_author, a_body = posts[i]
            b_author, b_body = posts[i + 1]
            if a_author != b_author:  # Different authors = exchange pair
                sim = jaccard_similarity(text_to_words(a_body), text_to_words(b_body))
                pairs.append(sim)
            i += 1

        if len(pairs) < 2:
            return None  # Need at least 2 exchange pairs to detect convergence

        avg_sim = sum(pairs) / len(pairs)
        if avg_sim >= threshold:
            return {
                "converged": True,
                "similarity": round(avg_sim, 3),
                "exchange_count": len(pairs),
            }

        return None
    except Exception:
        logger.debug("AD-623: DM convergence check failed", exc_info=True)
        return None


class ThreadManager:
    """Thread lifecycle: create, list, browse, prune, archive."""

    def __init__(
        self,
        db: Any,
        emit_fn: Callable[..., Any],
        episodic_memory: Any = None,
        hebbian_router: Any = None,
        format_trust_fn: Callable[..., Any] | None = None,
        channel_cache: list[dict[str, Any]] | None = None,
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
        vessel_clock: VesselClock | None = None,  # BF-1180: threads age in time the ship ran; None: calendar time
    ) -> None:
        self._vessel_clock = vessel_clock
        self._prune_lock = asyncio.Lock()  # BF-1180: one retention pass at a time
        self._db = db
        self._emit = emit_fn
        self._episodic_memory = episodic_memory
        self._hebbian_router = hebbian_router
        self._format_trust = format_trust_fn
        self._channel_cache = channel_cache if channel_cache is not None else []
        self._prune_task: asyncio.Task | None = None
        self._prune_config: Any = None
        self._archive_dir: Any = None
        self._last_stats: dict[str, Any] | None = None
        self._identity_registry = identity_registry
        self._social_verification: Any = None  # AD-567f: late-bound
        self._content_firewall: Any = None  # AD-529: late-bound
        self._callsign_registry: Any | None = None  # BF-1057 (#2142, D4): late-bound; the callsigns @mentions are read with

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1057 (#2142, D4): late-bind the callsign registry whose callsigns the thread-created event's @mentions are
        read with; unbound, they are read as ``@word``."""
        self._callsign_registry = callsign_registry

    def set_content_firewall(self, firewall: Any) -> None:
        """AD-529: Late-bind content contagion firewall."""
        self._content_firewall = firewall

    def set_echo_services(
        self,
        thread_echo_analyzer: Any = None,
        observable_state_verifier: Any = None,
        bridge_alerts: Any = None,
        ward_room_router: Any = None,
        belief_shadow: Any = None,  # AD-1426 S3 (#2074): the runtime's BeliefShadowRecorder, or None
    ) -> None:
        """AD-583f/583g: Late-bind echo detection and state verification services."""
        self._thread_echo_analyzer = thread_echo_analyzer
        self._observable_state_verifier = observable_state_verifier
        self._bridge_alerts = bridge_alerts
        self._ward_room_router = ward_room_router
        self._belief_shadow = belief_shadow

    async def _check_cascade_risk(
        self, peer_matches: list[dict], author_id: str,
        author_callsign: str, post_body: str, channel_id: str,
    ) -> None:
        """AD-567f: Delegate cascade check to shared helper (BF-113 DRY).

        BF-920: the helper no longer emits the cascade event (the service
        owns it); it raises the Bridge alert through the bridge_alerts and
        router that set_echo_services late-binds.
        """
        from probos.ward_room._helpers import check_and_alert_cascade_risk
        await check_and_alert_cascade_risk(
            self._social_verification,
            bridge_alerts=getattr(self, '_bridge_alerts', None),
            ward_room_router=getattr(self, '_ward_room_router', None),
            author_id=author_id, author_callsign=author_callsign,
            post_body=post_body, channel_id=channel_id,
            peer_matches=peer_matches,
            identity_registry=self._identity_registry,
        )

    async def _check_echo_trace(
        self, peer_matches: list[dict], thread_id: str, channel_id: str,
    ) -> None:
        """AD-583f/583g: Delegate to helper for echo tracing."""
        from probos.ward_room._helpers import check_and_trace_echo
        await check_and_trace_echo(
            getattr(self, '_thread_echo_analyzer', None),
            getattr(self, '_observable_state_verifier', None),
            self._emit,
            getattr(self, '_bridge_alerts', None),
            getattr(self, '_ward_room_router', None),
            thread_id=thread_id,
            channel_id=channel_id,
            peer_matches=peer_matches,
            belief_shadow=getattr(self, '_belief_shadow', None),  # AD-1426 S3: set with the echo services
        )

    @staticmethod
    def _resolve_author_department(author_id: str) -> str:
        """AD-567g: Resolve department for Ward Room episode anchors."""
        from probos.ward_room._helpers import resolve_author_department
        return resolve_author_department(author_id)

    # ------------------------------------------------------------------
    # List / browse
    # ------------------------------------------------------------------

    async def list_threads(
        self, channel_id: str, limit: int = 50, offset: int = 0, sort: str = "recent",
        include_archived: bool = False,
    ) -> list[WardRoomThread]:
        """Threads in channel. Pinned first, then sorted by last_activity or net_score."""
        if not self._db:
            return []

        order_col = "net_score" if sort == "top" else "last_activity"
        archive_filter = "" if include_archived else "AND (archived = 0 OR archived IS NULL) "
        sql = (
            "SELECT id, channel_id, author_id, title, body, created_at, last_activity, "
            "pinned, locked, thread_mode, max_responders, reply_count, net_score, "
            "author_callsign, channel_name "
            f"FROM threads WHERE channel_id = ? {archive_filter}"
            f"ORDER BY pinned DESC, {order_col} DESC "
            "LIMIT ? OFFSET ?"
        )
        threads: list[WardRoomThread] = []
        async with self._db.execute(sql, (channel_id, limit, offset)) as cursor:
            async for row in cursor:
                threads.append(WardRoomThread(
                    id=row[0], channel_id=row[1], author_id=row[2],
                    title=row[3], body=row[4], created_at=row[5],
                    last_activity=row[6], pinned=bool(row[7]), locked=bool(row[8]),
                    thread_mode=row[9], max_responders=row[10],
                    reply_count=row[11], net_score=row[12],
                    author_callsign=row[13], channel_name=row[14],
                ))
        return threads

    async def count_threads(self, channel_id: str) -> int:
        """AD-613: Return thread count for a channel without fetching rows."""
        if not self._db:
            return 0
        async with self._db.execute(
            "SELECT COUNT(*) FROM threads WHERE channel_id = ? AND NOT archived",
            (channel_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        """AD-614: Count posts by a specific author in a thread."""
        if not self._db:
            return 0
        async with self._db.execute(
            "SELECT COUNT(*) FROM posts WHERE thread_id = ? AND author_id = ? AND deleted = 0",
            (thread_id, author_id),
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def count_newer_posts(self, thread_id: str, after: float, *, not_by: tuple[str, str]) -> int | None:
        """AD-1458 (#2316): how many posts of others the thread got later than ``after``. No text is read.

        ``not_by`` is the two ids of one agent: its slot's and its ``sovereign_id``, or the first twice. Posts under either,
        posts by ``system`` (notices, the Ship's Computer) and deleted posts do not count. None when there is no such
        thread, or when the Ward Room is not open.
        """
        if not self._db:
            return None
        async with self._db.execute(
            """SELECT (SELECT COUNT(*) FROM posts p
                       WHERE p.thread_id = t.id AND p.created_at > ?
                         AND p.author_id NOT IN (?, ?)
                         AND p.author_id != 'system'
                         AND p.deleted = 0)
               FROM threads t WHERE t.id = ?""",
            (after, *not_by, thread_id),
        ) as cursor:
            row = await cursor.fetchone()
        return int(row[0]) if row else None

    async def count_all_posts_by_author(
        self, author_id: str, since: float | None = None,
    ) -> int:
        """AD-630: Count all posts by an author across all threads.

        Args:
            author_id: Agent sovereign ID.
            since: Optional Unix timestamp — only count posts after this time.

        Returns:
            Total post count.
        """
        if not self._db:
            return 0
        if since is not None:
            sql = "SELECT COUNT(*) FROM posts WHERE author_id = ? AND deleted = 0 AND created_at >= ?"
            params: tuple = (author_id, since)
        else:
            sql = "SELECT COUNT(*) FROM posts WHERE author_id = ? AND deleted = 0"
            params = (author_id,)
        async with self._db.execute(sql, params) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def get_conversation_counts(
        self, since: float, until: float, *, not_crew: tuple[str, ...], limit: int,
    ) -> dict[str, Any] | None:
        """AD-1393 S2b (#1973): what the Ward Room holds for the window ``[since, until)``, for the crew attention metrics.

        * ``posts_by_day`` and ``threads_by_day``: posts and threads created in the window, by UTC day number
          (``created_at`` // 86400), deleted posts included (deleting a post leaves its ``cycle_posts`` row).
        * ``replies_by_author``: the window's posts that are not deleted, by author.
        * ``captain_posts``: up to ``limit`` posts and threads whose author is ``captain``, oldest first, each with the
          time of the first post in its thread after it that is not deleted and whose author is not in ``not_crew``
          (``first_reply_at``) and of the first such post the Captain voted up (``first_endorsed_at``); None when there
          is none. Code also posts under the author ``captain`` (bridge alerts, game threads); they are counted.

        SELECT statements only. Returns None without a database, and None (logged at DEBUG) when a statement raises an
        Exception. Ids, times and counts only: no title or body.
        """
        if not self._db:
            return None
        window = (since, until)
        marks = ", ".join("?" for _ in not_crew)
        reply = (
            "p.thread_id = c.thread_id AND p.created_at > c.created_at AND p.deleted = 0 "
            f"AND p.author_id NOT IN ({marks})"
        )
        try:
            async with self._db.execute(
                "SELECT CAST(created_at / 86400 AS INTEGER) AS day, COUNT(*) FROM posts "
                "WHERE created_at >= ? AND created_at < ? GROUP BY day",
                window,
            ) as cursor:
                posts_by_day = [{"day": row[0], "count": row[1]} for row in await cursor.fetchall()]
            async with self._db.execute(
                "SELECT CAST(created_at / 86400 AS INTEGER) AS day, COUNT(*) FROM threads "
                "WHERE created_at >= ? AND created_at < ? GROUP BY day",
                window,
            ) as cursor:
                threads_by_day = [{"day": row[0], "count": row[1]} for row in await cursor.fetchall()]
            async with self._db.execute(
                "SELECT author_id, COUNT(*) FROM posts "
                "WHERE created_at >= ? AND created_at < ? AND deleted = 0 GROUP BY author_id",
                window,
            ) as cursor:
                replies_by_author = [{"author_id": row[0], "replies": row[1]} for row in await cursor.fetchall()]
            async with self._db.execute(
                f"""SELECT c.kind, c.thread_id, c.created_at,
                           (SELECT MIN(p.created_at) FROM posts p WHERE {reply}) AS first_reply_at,
                           (SELECT MIN(p.created_at) FROM posts p WHERE {reply}
                                AND EXISTS (SELECT 1 FROM endorsements e WHERE e.target_id = p.id
                                            AND e.voter_id = 'captain' AND e.direction = 'up')) AS first_endorsed_at
                    FROM (SELECT 'post' AS kind, thread_id, created_at FROM posts
                          WHERE author_id = 'captain' AND created_at >= ? AND created_at < ?
                          UNION ALL
                          SELECT 'thread' AS kind, id AS thread_id, created_at FROM threads
                          WHERE author_id = 'captain' AND created_at >= ? AND created_at < ?) c
                    ORDER BY c.created_at LIMIT ?""",
                (*not_crew, *not_crew, *window, *window, limit),
            ) as cursor:
                captain_posts = [
                    {"kind": row[0], "thread_id": row[1], "created_at": row[2], "first_reply_at": row[3],
                     "first_endorsed_at": row[4]}
                    for row in await cursor.fetchall()
                ]
        except Exception:
            logger.debug("AD-1393 S2b: Ward Room conversation counts query failed", exc_info=True)
            return None
        return {
            "posts_by_day": posts_by_day,
            "threads_by_day": threads_by_day,
            "replies_by_author": replies_by_author,
            "captain_posts": captain_posts,
        }

    async def browse_threads(
        self,
        agent_id: str,
        channels: list[str] | None = None,
        thread_mode: str | None = None,
        limit: int = 10,
        since: float = 0.0,
        sort: str = "recent",
    ) -> list[WardRoomThread]:
        """Browse threads across one or more channels (AD-425)."""
        if not self._db:
            return []

        if channels is None:
            channel_ids: list[str] = []
            async with self._db.execute(
                "SELECT channel_id FROM memberships WHERE agent_id = ?",
                (agent_id,),
            ) as cursor:
                async for row in cursor:
                    channel_ids.append(row[0])
            if not channel_ids:
                return []
        else:
            channel_ids = channels

        placeholders = ", ".join("?" for _ in channel_ids)
        sql = (
            "SELECT id, channel_id, author_id, title, body, created_at, last_activity, "
            "pinned, locked, thread_mode, max_responders, reply_count, net_score, "
            "author_callsign, channel_name "
            f"FROM threads WHERE channel_id IN ({placeholders}) AND last_activity > ?"
        )
        params: list[Any] = list(channel_ids) + [since]

        if thread_mode:
            sql += " AND thread_mode = ?"
            params.append(thread_mode)

        order_clause = "net_score DESC, last_activity DESC" if sort == "top" else "last_activity DESC"
        sql += f" ORDER BY {order_clause} LIMIT ?"
        params.append(limit)

        threads: list[WardRoomThread] = []
        async with self._db.execute(sql, params) as cursor:
            async for row in cursor:
                threads.append(WardRoomThread(
                    id=row[0], channel_id=row[1], author_id=row[2],
                    title=row[3], body=row[4], created_at=row[5],
                    last_activity=row[6], pinned=bool(row[7]), locked=bool(row[8]),
                    thread_mode=row[9], max_responders=row[10],
                    reply_count=row[11], net_score=row[12],
                    author_callsign=row[13], channel_name=row[14],
                ))
        return threads

    async def get_recent_activity(
        self, channel_id: str, since: float, limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Recent threads + posts in a channel since a timestamp."""
        if not self._db:
            return []

        items: list[dict[str, Any]] = []

        async with self._db.execute(
            "SELECT id, author_callsign, title, body, created_at, thread_mode, net_score "
            "FROM threads WHERE channel_id = ? AND created_at > ? "
            "ORDER BY created_at DESC LIMIT ?",
            (channel_id, since, limit),
        ) as cursor:
            async for row in cursor:
                items.append({
                    "type": "thread",
                    "author": row[1] or "unknown",
                    "title": row[2][:200],
                    "body": row[3][:500],
                    # BF-1020 S1 (#1931): the whole lengths before the cuts above, for the cut notice.
                    "title_chars": len(row[2]),
                    "body_chars": len(row[3]),
                    "created_at": row[4],
                    "thread_mode": row[5],
                    "net_score": row[6],
                    "post_id": row[0],
                    "thread_id": row[0],
                })

        async with self._db.execute(
            "SELECT p.id, p.author_callsign, p.body, p.created_at, p.net_score, p.thread_id "
            "FROM posts p JOIN threads t ON p.thread_id = t.id "
            "WHERE t.channel_id = ? AND p.created_at > ? AND p.deleted = 0 "
            "ORDER BY p.created_at DESC LIMIT ?",
            (channel_id, since, limit),
        ) as cursor:
            async for row in cursor:
                items.append({
                    "type": "reply",
                    "author": row[1] or "unknown",
                    "body": row[2][:500],
                    "body_chars": len(row[2]),  # BF-1020 S1 (#1931): the whole body's length, for the cut notice
                    "created_at": row[3],
                    "net_score": row[4],
                    "post_id": row[0],
                    "thread_id": row[5],
                })

        items.sort(key=lambda x: x["created_at"], reverse=True)
        return items[:limit]

    async def list_items_between(
        self, agent_id: str, channel_id: str, after: float, up_to: float,
    ) -> list[dict[str, Any]]:
        """AD-1438 (#2311): each thread and post of a channel made after ``after`` and at or before ``up_to``, oldest first.

        At most the newest ``MAX_WINDOW_ITEMS`` of them: a list of that length may leave older ones out. ``answered`` is
        True when ``agent_id`` posted in the item's thread after the item was made. A deleted post is listed with
        ``deleted`` True, because it moved its thread's ``last_activity`` too. Ids, authors and times; no text.
        """
        if not self._db:
            return []
        window = (channel_id, after, up_to)
        async with self._db.execute(
            "WITH newest AS ("
            "  SELECT t.id AS post_id, t.id AS thread_id, t.author_id AS author_id, t.author_callsign AS author, "
            "         t.created_at AS made, 0 AS deleted "
            "  FROM threads t WHERE t.channel_id = ? AND t.created_at > ? AND t.created_at <= ? "
            "  UNION ALL "
            "  SELECT p.id, p.thread_id, p.author_id, p.author_callsign, p.created_at, p.deleted "
            "  FROM posts p JOIN threads t ON t.id = p.thread_id "
            "  WHERE t.channel_id = ? AND p.created_at > ? AND p.created_at <= ? "
            "  ORDER BY 5 DESC, 1 DESC LIMIT ?) "
            "SELECT n.post_id, n.thread_id, n.author_id, n.author, n.made, n.deleted, "
            "       EXISTS(SELECT 1 FROM posts o WHERE o.thread_id = n.thread_id AND o.author_id = ? "
            "              AND o.deleted = 0 AND o.created_at > n.made) "
            "FROM newest n ORDER BY n.made, n.post_id",
            (*window, *window, MAX_WINDOW_ITEMS, agent_id),
        ) as cursor:
            return [
                {
                    "post_id": row[0], "thread_id": row[1], "author_id": row[2], "author": row[3],
                    "created_at": row[4], "deleted": bool(row[5]), "answered": bool(row[6]),
                }
                async for row in cursor
            ]

    # ------------------------------------------------------------------
    # Create / update / get
    # ------------------------------------------------------------------

    async def create_thread(
        self, channel_id: str, author_id: str, title: str, body: str,
        author_callsign: str = "",
        thread_mode: str = "discuss",
        max_responders: int = 0,
        *,
        grounding: str = "",
    ) -> WardRoomThread:
        """Create thread in channel and return it once its commit completed.

        #1969 F1: the steps after the commit (``_after_thread_commit``) log and degrade an ``Exception``, so a return
        means the thread is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        """
        if not self._db:
            raise ValueError("Ward Room not initialized")

        # Check channel exists and not archived
        async with self._db.execute(
            "SELECT id, name, archived FROM channels WHERE id = ?", (channel_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise ValueError(f"Channel {channel_id} not found")
            if row[2]:
                raise ValueError("Channel is archived")
            channel_name = row[1]

        # Check restrictions (query credibility directly)
        async with self._db.execute(
            "SELECT restrictions FROM credibility WHERE agent_id = ?",
            (author_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                import json as _json
                restrictions = _json.loads(row[0]) if row[0] else []
                if "post" in restrictions:
                    raise ValueError("Author is restricted from posting")

        # AD-529: Content firewall scan (after restriction check, before INSERT)
        if self._content_firewall:
            # Thread context for new threads = the title and the ids the author's own found lookups returned
            # (BF-1020 S2, ``LookupGrounding``); "" leaves the title alone.
            _thread_ctx = title or ""
            _fw_ctx = " ".join(part for part in (_thread_ctx, grounding) if part)
            _scan = self._content_firewall.scan_post(author_id=author_id, body=body, thread_context=_fw_ctx)
            if _scan.flagged:
                # BF-1020 S3 (#1931): the ids of the author's own records the body names are added and the body is
                # scanned again (``lookup.own_record_grounding``); imported at use, as this module imports cut_notice.
                from probos.ward_room.lookup import own_record_grounding

                _own = await own_record_grounding(self._db, author_id, body)
                if _own:
                    _scan = self._content_firewall.scan_post(
                        author_id=author_id, body=body,
                        thread_context=" ".join(part for part in (_fw_ctx, _own) if part),
                    )
            if _scan.flagged:
                body = f"[UNVERIFIED — {', '.join(_scan.reasons)}] {body}"
                self._content_firewall.record_flag(author_id, _scan)

        # AD-506b: Peer repetition detection (detection, not suppression)
        peer_matches = await check_peer_similarity(self._db, channel_id, author_id, body)

        now = time.time()
        thread = WardRoomThread(
            id=str(uuid.uuid4()), channel_id=channel_id, author_id=author_id,
            title=title, body=body, created_at=now, last_activity=now,
            author_callsign=author_callsign, channel_name=channel_name,
            thread_mode=thread_mode, max_responders=max_responders,
        )
        await self._db.execute(
            "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, "
            "last_activity, author_callsign, channel_name, thread_mode, max_responders) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (thread.id, thread.channel_id, thread.author_id, thread.title,
             thread.body, thread.created_at, thread.last_activity,
             thread.author_callsign, thread.channel_name,
             thread.thread_mode, thread.max_responders),
        )

        # Update credibility
        await self._db.execute(
            "INSERT INTO credibility (agent_id, total_posts) VALUES (?, 1) "
            "ON CONFLICT(agent_id) DO UPDATE SET total_posts = total_posts + 1",
            (author_id,),
        )
        await self._db.commit()
        try:
            await self._after_thread_commit(thread, peer_matches)
        except Exception:  # #1969 F1: log and degrade; the thread is stored, and a raise would report it refused
            logger.warning("Ward Room thread %s is stored; a step after its commit failed", thread.id, exc_info=True)
        return thread

    async def _after_thread_commit(self, thread: WardRoomThread, peer_matches: list[dict[str, Any]]) -> None:
        """The steps of ``create_thread`` after its commit, in order: the thread-created event, the peer-repetition
        event, the cascade and echo checks and the two episodes. A step that raises ends the rest; ``create_thread``
        logs it. BF-1055 (#2116 F1): no mention TaskEvent is sent; the router's notification delivers an @mention."""
        channel_id, author_id, title, body = thread.channel_id, thread.author_id, thread.title, thread.body
        author_callsign, thread_mode, channel_name = thread.author_callsign, thread.thread_mode, thread.channel_name
        known = self._callsign_registry.all_callsigns().values() if self._callsign_registry else None  # BF-1057 (D3)
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
            "thread_id": thread.id,
            "channel_id": channel_id,
            "author_id": author_id,
            "title": title,
            "author_callsign": author_callsign,
            "thread_mode": thread_mode,
            "max_responders": thread.max_responders,  # BF-1056 (#2116 F2): the creation's notices are capped (D1)
            "mentions": extract_mentions(body, known_callsigns=known),  # BF-1057 (#2142, D1)
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
        })

        # AD-506b: Emit peer repetition event if matches found
        if peer_matches and self._emit:
            from probos.events import EventType as ET
            self._emit(ET.PEER_REPETITION_DETECTED, {
                "channel_id": channel_id,
                "author_id": author_id,
                "author_callsign": author_callsign,
                "matches": [
                    {
                        "author": m["author_callsign"],
                        "similarity": m["similarity"],
                        "post_id": m["post_id"],
                    }
                    for m in peer_matches[:3]
                ],
                "match_count": len(peer_matches),
                "top_similarity": peer_matches[0]["similarity"],
                "post_type": "thread",
                "thread_id": thread.id,
            })

        # AD-567f: Check cascade risk when peer similarity is detected
        await self._check_cascade_risk(peer_matches, author_id, author_callsign, body, channel_id)

        # AD-583f/583g: Echo chain tracing when peer similarity detected
        await self._check_echo_trace(peer_matches, thread.id, channel_id)

        # AD-430a: Store thread creation as authoring agent's episodic memory
        if self._episodic_memory and author_id:
            try:
                from probos.types import AnchorFrame, Episode
                from probos.cognitive.episodic import resolve_sovereign_id_from_slot
                sovereign_id = resolve_sovereign_id_from_slot(author_id, self._identity_registry)
                ch_name = ""
                for ch in self._channel_cache:
                    if ch.get("id") == channel_id:
                        ch_name = ch.get("name", "")
                        break
                # BF-1020 S3 (#1931): user_input ends with the title, the start of the thread's text as the S1 notice
                # counts it (the title, a newline and the body); imported at use, as ward_room_router.py imports it.
                from probos.ward_room.cut_notice import episode_text_counts

                text_counts = episode_text_counts(title, f"{title}\n{body}" if title and body else (title or body))
                episode = Episode(
                    user_input=f"[Ward Room] {ch_name} — {author_callsign or author_id}: {title}",
                    timestamp=time.time(),
                    agent_ids=[sovereign_id],
                    outcomes=[{
                        "intent": "ward_room_post",
                        "success": True,
                        "channel": ch_name,
                        "thread_title": title,
                        "thread_id": thread.id,
                        "is_reply": False,
                        "thread_mode": thread_mode,
                        **text_counts,  # BF-1020 S3 (#1931): wr_text_chars and wr_kept_chars
                    }],
                    reflection=f"{author_callsign or author_id} posted to {ch_name}: {title[:100]}",
                    source="direct",
                    correlation_id=current_cycle_id(),  # AD-1360 (#1828): the cycle the thread is made in; "" outside one
                    anchors=AnchorFrame(
                        channel="ward_room",
                        channel_id=channel_id,
                        thread_id=thread.id,
                        trigger_type="ward_room_post",
                        participants=[author_callsign or author_id],
                        trigger_agent=author_callsign or author_id,
                        department=self._resolve_author_department(author_id),
                        source_timestamp=thread.created_at,  # AD-577
                        # AD-663: Provenance - the thread is the root artifact
                        source_origin_id=f"wr-thread:{thread.id}",
                        artifact_version=hashlib.sha256(
                            (title or "").encode("utf-8")
                        ).hexdigest()[:16],
                    ),
                )
                from probos.cognitive.episodic import EpisodicMemory
                if EpisodicMemory.should_store(episode):
                    await self._episodic_memory.store(episode)
            except Exception:
                logger.debug("Failed to store thread creation episode", exc_info=True)

        # AD-506b: Store peer repetition episode for the repeating agent
        if peer_matches and self._episodic_memory and author_id:
            top_match = peer_matches[0]
            try:
                from probos.types import AnchorFrame, Episode
                from probos.cognitive.episodic import resolve_sovereign_id_from_slot
                sovereign_id_rep = resolve_sovereign_id_from_slot(author_id, self._identity_registry)
                ep = Episode(
                    timestamp=time.time(),
                    user_input=(
                        f"[Peer echo] Your post in {channel_name} was similar to "
                        f"{top_match['author_callsign']}'s recent post "
                        f"(similarity {top_match['similarity']:.0%})"
                    ),
                    agent_ids=[sovereign_id_rep],
                    outcomes=[{
                        "intent": "peer_repetition",
                        "success": True,
                        "channel": channel_name,
                        "similar_to_author": top_match["author_callsign"],
                        "similarity": top_match["similarity"],
                        "post_id": top_match.get("post_id", ""),
                    }],
                    reflection=(
                        f"System detected overlap between my post and "
                        f"{top_match['author_callsign']}'s recent contribution. "
                        f"Similarity: {top_match['similarity']:.0%}."
                    ),
                    source="direct",
                    correlation_id=current_cycle_id(),  # AD-1360 (#1828): the cycle the thread is made in; "" outside one
                    anchors=AnchorFrame(
                        channel="ward_room",
                        channel_id=channel_id,
                        thread_id=thread.id if thread else "",
                        trigger_type="peer_repetition",
                        trigger_agent=top_match["author_callsign"],
                        department=self._resolve_author_department(author_id),
                    ),
                )
                await self._episodic_memory.store(ep)
            except Exception:
                logger.debug("AD-506b: Failed to store peer repetition episode", exc_info=True)

    async def update_thread(
        self, thread_id: str, **updates: Any,
    ) -> WardRoomThread | None:
        """Update thread fields (AD-424). Captain-level operation."""
        if not self._db:
            return None
        allowed = {"locked", "thread_mode", "max_responders", "pinned"}
        filtered = {k: v for k, v in updates.items() if k in allowed}
        if not filtered:
            return None

        sets = ", ".join(f"{k} = ?" for k in filtered)
        vals = list(filtered.values())
        vals.append(thread_id)
        await self._db.execute(f"UPDATE threads SET {sets} WHERE id = ?", vals)
        await self._db.commit()

        async with self._db.execute(
            "SELECT id, channel_id, author_id, title, body, created_at, last_activity, "
            "pinned, locked, thread_mode, max_responders, reply_count, net_score, "
            "author_callsign, channel_name FROM threads WHERE id = ?", (thread_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            thread = WardRoomThread(
                id=row[0], channel_id=row[1], author_id=row[2],
                title=row[3], body=row[4], created_at=row[5],
                last_activity=row[6], pinned=bool(row[7]), locked=bool(row[8]),
                thread_mode=row[9], max_responders=row[10],
                reply_count=row[11], net_score=row[12],
                author_callsign=row[13], channel_name=row[14],
            )

        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_UPDATED, {
            "thread_id": thread_id,
            "updates": filtered,
        })
        return thread

    async def get_thread(self, thread_id: str, *, post_limit: int = 100) -> dict[str, Any] | None:
        """Thread with all posts as nested children tree."""
        if not self._db:
            return None

        async with self._db.execute(
            "SELECT id, channel_id, author_id, title, body, created_at, last_activity, "
            "pinned, locked, thread_mode, max_responders, reply_count, net_score, "
            "author_callsign, channel_name "
            "FROM threads WHERE id = ?", (thread_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            thread_dict = {
                "id": row[0], "channel_id": row[1], "author_id": row[2],
                "title": row[3], "body": row[4], "created_at": row[5],
                "last_activity": row[6], "pinned": bool(row[7]), "locked": bool(row[8]),
                "thread_mode": row[9], "max_responders": row[10],
                "reply_count": row[11], "net_score": row[12],
                "author_callsign": row[13], "channel_name": row[14],
            }

        posts: list[dict[str, Any]] = []
        # AD-613: Count total posts for pagination metadata
        async with self._db.execute(
            "SELECT COUNT(*) FROM posts WHERE thread_id = ?", (thread_id,)
        ) as cursor:
            total_row = await cursor.fetchone()
            total_post_count = total_row[0] if total_row else 0

        # AD-613: Paginate posts — fetch most recent N by default
        async with self._db.execute(
            "SELECT id, thread_id, parent_id, author_id, body, created_at, edited_at, "
            "deleted, delete_reason, deleted_by, net_score, author_callsign "
            "FROM posts WHERE thread_id = ? ORDER BY created_at DESC LIMIT ?",
            (thread_id, post_limit),
        ) as cursor:
            async for row in cursor:
                posts.append({
                    "id": row[0], "thread_id": row[1], "parent_id": row[2],
                    "author_id": row[3], "body": row[4], "created_at": row[5],
                    "edited_at": row[6], "deleted": bool(row[7]),
                    "delete_reason": row[8], "deleted_by": row[9],
                    "net_score": row[10], "author_callsign": row[11],
                    "children": [],
                })

        # Reverse to chronological order after DESC LIMIT fetch
        posts.reverse()

        by_id: dict[str, dict] = {p["id"]: p for p in posts}
        roots: list[dict] = []
        for post in posts:
            parent = post["parent_id"]
            if parent and parent in by_id:
                by_id[parent]["children"].append(post)
            else:
                roots.append(post)

        return {"thread": thread_dict, "posts": roots, "total_post_count": total_post_count}

    async def get_thread_posts_temporal(self, thread_id: str) -> list[dict[str, Any]]:
        """Return all posts in a thread, flat and ordered by created_at.

        Unlike get_thread() which nests into a tree, this returns a flat list
        suitable for temporal flow analysis. Includes parent_id for reply-chain
        reconstruction. The thread's own body is included as the first entry.

        AD-583g: Foundation for source tracing — trace how content propagates
        through a thread over time.
        """
        if not self._db:
            return []

        # Include the thread body as the first entry
        result: list[dict[str, Any]] = []
        async with self._db.execute(
            "SELECT id, channel_id, author_id, body, created_at, "
            "author_callsign FROM threads WHERE id = ?", (thread_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return []
            result.append({
                "id": row[0],
                "thread_id": row[0],
                "parent_id": None,
                "author_id": row[2],
                "author_callsign": row[5] or "",
                "body": row[3] or "",
                "created_at": row[4],
            })

        # Flat list of all posts ordered by time
        async with self._db.execute(
            "SELECT id, thread_id, parent_id, author_id, body, created_at, "
            "author_callsign FROM posts WHERE thread_id = ? ORDER BY created_at",
            (thread_id,)
        ) as cursor:
            async for row in cursor:
                result.append({
                    "id": row[0],
                    "thread_id": row[1],
                    "parent_id": row[2],
                    "author_id": row[3],
                    "author_callsign": row[6] or "",
                    "body": row[4] or "",
                    "created_at": row[5],
                })

        return result

    # ------------------------------------------------------------------
    # DM archival
    # ------------------------------------------------------------------

    async def archive_dm_messages(self, max_age_hours: int = 24) -> int:
        """Archive DM thread posts older than max_age_hours. Returns count archived."""
        if not self._db:
            return 0
        cutoff = time.time() - (max_age_hours * 3600)

        async with self._db.execute(
            "SELECT id FROM channels WHERE channel_type = 'dm'"
        ) as cursor:
            dm_channel_ids = [row[0] async for row in cursor]

        if not dm_channel_ids:
            return 0

        placeholders = ','.join('?' * len(dm_channel_ids))
        async with self._db.execute(
            f"UPDATE threads SET archived = 1 WHERE channel_id IN ({placeholders}) "
            f"AND created_at < ? AND (archived = 0 OR archived IS NULL)",
            (*dm_channel_ids, cutoff),
        ) as cursor:
            count = cursor.rowcount

        await self._db.commit()
        return count

    # ------------------------------------------------------------------
    # Pruning (AD-416)
    # ------------------------------------------------------------------

    async def prune_old_threads(
        self,
        retention_days: int = 7,
        retention_days_endorsed: int = 30,
        retention_days_captain: int = 0,
        archive_path: str | None = None,
    ) -> dict[str, Any]:
        """Prune old threads, optionally archiving to JSONL first.

        BF-1180 (#2337): a thread's age is time the ship ran (``vessel_clock``). This is the pass alone, for a
        caller that has settled whether it may run: the ship's own passes go through ``run_prune``.
        """
        if not self._db:
            return {"threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0, "archived_to": None}
        selection = await self._select_pruneable(retention_days, retention_days_endorsed, retention_days_captain)
        return await self._prune_selection(selection, archive_path)

    async def _select_pruneable(
        self, retention_days: int, retention_days_endorsed: int, retention_days_captain: int,
    ) -> _PruneSelection:
        """The threads past their retention now, oldest activity first."""
        now = time.time()
        cutoffs = (
            retention_cutoff(self._vessel_clock, retention_days, now),
            retention_cutoff(self._vessel_clock, retention_days_endorsed, now),
        )
        async with self._db.execute(
            "SELECT id, author_id FROM threads WHERE " + _PRUNEABLE + " ORDER BY last_activity, id", cutoffs,
        ) as cursor:
            ids = [row[0] async for row in cursor if row[1] != "captain" or retention_days_captain != 0]
        return _PruneSelection(ids, cutoffs, now)

    async def _select_by_config(self) -> _PruneSelection:
        """The threads the ship's own next pass would move."""
        config = self._prune_config
        return await self._select_pruneable(
            config.retention_days, config.retention_days_endorsed, config.retention_days_captain,
        )

    async def _prune_selection(self, selection: _PruneSelection, archive_path: str | None) -> dict[str, Any]:
        """Archive and delete the selected threads, ``PRUNE_BATCH_THREADS`` at a time, oldest first.

        Each batch is archived, deleted and committed before the next, and emits its own event. A cancel waits for
        the batch at work to end and then ends the pass, so nothing of it still runs when the caller goes on.
        """
        totals: dict[str, Any] = {
            "threads_pruned": 0, "posts_pruned": 0, "endorsements_pruned": 0, "archived_to": None,
        }
        if not selection.ids:
            return totals
        pruned_ids: list[str] = []
        for start in range(0, len(selection.ids), PRUNE_BATCH_THREADS):
            ids = selection.ids[start:start + PRUNE_BATCH_THREADS]
            batch = await await_result_task(asyncio.create_task(self._prune_batch(ids, selection, archive_path)))
            for key in ("threads_pruned", "posts_pruned", "endorsements_pruned"):
                totals[key] += batch[key]
            pruned_ids.extend(batch["pruned_thread_ids"])
        return {**totals, "archived_to": archive_path, "pruned_thread_ids": pruned_ids}

    async def _rows_in(self, sql: str, ids: list[str], *leading: Any) -> list[Any]:
        """The rows of ``sql``, whose ``{ids}`` takes at most ``MAX_SQL_IDS`` ids a statement."""
        rows: list[Any] = []
        for start in range(0, len(ids), MAX_SQL_IDS):
            chunk = ids[start:start + MAX_SQL_IDS]
            async with self._db.execute(
                sql.format(ids=", ".join("?" for _ in chunk)), (*leading, *chunk),
            ) as cursor:
                rows.extend([row async for row in cursor])
        return rows

    async def _archive_records(
        self, thread_ids: list[str], selection: _PruneSelection,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        """The archive record of each thread that is still pruneable, and its ``_THREAD_STATE`` in the same order.

        The state is read before the posts and the votes, so a change between the reads shows at the delete,
        within the limit of ``_THREAD_STATE``.
        """
        records: dict[str, dict[str, Any]] = {}
        states: list[str] = []
        for row in await self._rows_in(_THREADS_SQL, thread_ids, *selection.cutoffs):
            *values, state = row
            columns = dict(zip(_THREAD_COLUMNS, values))
            thread_id = columns.pop("id")
            records[thread_id] = {
                "thread_id": thread_id, **columns, "endorsements": [], "posts": [], "pruned_at": selection.now,
            }
            states.append(state)
        thread_of = {thread_id: thread_id for thread_id in records}  # an endorsement's target -> its thread
        post_of: dict[str, dict[str, Any]] = {}  # AD-1443: a post's id -> its archive entry
        for row in await self._rows_in(_POSTS_SQL, list(records)):
            post = dict(zip(_POST_COLUMNS, row[1:]))
            records[row[0]]["posts"].append(post)
            thread_of[post["id"]] = row[0]
            post_of[post["id"]] = post
        for row in await self._rows_in(_EARLIER_BODIES_SQL, list(post_of)):  # AD-1443: a post without any has no key
            earlier = dict(zip(_EARLIER_BODY_COLUMNS, row[1:]))
            post_of[row[0]].setdefault("earlier_bodies", []).append(earlier)
        for row in await self._rows_in(_ENDORSEMENTS_SQL, list(thread_of)):
            endorsement = {"endorsement_id": row[0], **dict(zip(_ENDORSEMENT_COLUMNS, row[1:]))}
            records[thread_of[endorsement["target_id"]]]["endorsements"].append(endorsement)
        return list(records.values()), states

    async def _prune_batch(
        self, thread_ids: list[str], selection: _PruneSelection, archive_path: str | None,
    ) -> dict[str, Any]:
        """Archive one batch, then delete each archived thread that passes the check below, and commit.

        One statement deletes a thread with its posts and their votes (the trigger in ``models.py``). Every writer of
        this store shares the connection and its commits, so whatever is committed here or by another writer is a
        whole thread, and nothing is ever rolled back under another writer. The delete asks the rules and compares
        ``_THREAD_STATE`` again. A thread that the rules now keep, or whose state changed, stays as it is; a later pass
        that takes it archives it whole. The same holds after a
        delete that failed. Limits (#2333): a change that leaves ``_THREAD_STATE`` the same is missed, and the lookup
        stops at ``MAX_RAW_MATCHES``.
        """
        records, states = await self._archive_records(thread_ids, selection)
        if archive_path and records:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self._write_archive_sync, archive_path, records)
        batch_ids = [record["thread_id"] for record in records]
        try:
            await self._db.executemany(
                "DELETE FROM threads WHERE id = ? AND " + _PRUNEABLE + " AND " + _THREAD_STATE + " = ?",
                [(thread_id, *selection.cutoffs, state) for thread_id, state in zip(batch_ids, states)],
            )
        finally:
            await self._db.commit()
        kept = {row[0] for row in await self._rows_in("SELECT id FROM threads WHERE id IN ({ids})", batch_ids)}
        moved = [record for record in records if record["thread_id"] not in kept]
        gone = [record["thread_id"] for record in moved]
        summary = {
            "threads_pruned": len(gone),
            "posts_pruned": sum(len(record["posts"]) for record in moved),
            "endorsements_pruned": sum(len(record["endorsements"]) for record in moved),
            "archived_to": archive_path,
            "pruned_thread_ids": gone,
        }
        if gone:
            from probos.events import EventType
            self._emit(EventType.WARD_ROOM_PRUNED, summary)
        return summary

    async def count_pruneable(
        self,
        retention_days: int = 7,
        retention_days_endorsed: int = 30,
        retention_days_captain: int = 0,
    ) -> int:
        """Dry-run count of pruneable threads."""
        if not self._db:
            return 0
        selection = await self._select_pruneable(retention_days, retention_days_endorsed, retention_days_captain)
        return len(selection.ids)

    async def prune_report(self) -> dict[str, Any]:
        """BF-1180 (#2337): what the next pass would move, and what the archive would then hold. Reads only."""
        if self._prune_config is None or not self._db:
            raise RuntimeError("BF-1180: the Ward Room prune is not set up")
        return await self._report_on(await self._select_by_config())

    async def _report_on(self, selection: _PruneSelection) -> dict[str, Any]:
        """The report of a pass over ``selection``. ``threads`` is the most that pass can move."""
        config, threads = self._prune_config, len(selection.ids)
        async with self._db.execute("SELECT id, channel_type FROM channels") as cursor:
            channel_types = {row[0]: row[1] async for row in cursor}
        loop = asyncio.get_running_loop()
        posts = endorsements = added = largest = 0
        by_type: dict[str, int] = {}
        activity: list[float] = []
        for start in range(0, threads, PRUNE_BATCH_THREADS):
            records, _ = await self._archive_records(selection.ids[start:start + PRUNE_BATCH_THREADS], selection)
            sizes = [len(line) for line in await loop.run_in_executor(None, _archive_lines, records)]
            added += sum(sizes)
            largest = max([largest, *sizes])
            for record in records:
                posts += len(record["posts"])
                endorsements += len(record["endorsements"])
                activity.append(record["last_activity"])
                kind = channel_types.get(record["channel_id"], "unknown")
                by_type[kind] = by_type.get(kind, 0) + 1
        files, size = await loop.run_in_executor(None, _archive_size, self._archive_dir)
        last = await self._last_prune_completed()
        return {
            "held": last is None and threads > 0,
            "last_completed_at": None if last is None else utc_text(last),
            "threads": threads,
            "posts": posts,
            "endorsements": endorsements,
            "threads_by_channel_type": by_type,
            "oldest_activity": utc_text(min(activity)) if activity else None,
            "newest_activity": utc_text(max(activity)) if activity else None,
            "archive_enabled": bool(config.archive_enabled),
            "archive_files": files,
            "archive_bytes": size,
            "archive_bytes_added": added if config.archive_enabled else 0,
            "lookup_reads_bytes": MAX_ARCHIVE_BYTES,
            "largest_record_bytes": largest,
            "lookup_reads_record_bytes": MAX_LINE_BYTES,
        }

    async def run_prune(self, *, approve_up_to: int | None = None) -> dict[str, Any]:
        """BF-1180 (#2337): one retention pass, or why there was none (``status``).

        ``"completed"``: the pass ran, and its time is stored. ``"held"``: no pass has ever completed on this
        ship and this one would move more threads than ``approve_up_to`` (None: none), so nothing moved; the
        Captain approves the first pass by number. ``"unavailable"``: the vessel clock has no loaded ledger (a
        thread's age would count the time the ship was off) or the store is not open.

        The threads are chosen once: a thread that ages after the report waits for the next pass. A failure
        propagates and stores no time, and so does a cancel that comes before the last batch has ended; the pass
        then stays due. The lock is free only when the pass has stopped working.
        """
        async with self._prune_lock:
            clock, config = self._vessel_clock, self._prune_config
            if not self._db or config is None or (clock is not None and not clock.ready):
                return {"status": "unavailable"}
            selection = await self._select_by_config()
            if await self._last_prune_completed() is None:
                report = await self._report_on(selection)
                if report["threads"] > (approve_up_to or 0):
                    return {"status": "held", "report": report}
            result = await self._prune_selection(selection, self._archive_file())
            await await_result_task(asyncio.create_task(self._record_prune_completed()))
            return {"status": "completed", **result}

    async def erase_record(self, kind: str, record_id: str) -> EraseReport | None:
        """AD-1445 (#2359): erase one reply or one thread, live and in every archive file. None: no such record.

        ``ward_room/erase.py`` has the steps and the errors. The lock is the prune's, so no pass moves a thread to a file
        meanwhile, and a cancel waits for the work at hand to end, as in ``_prune_selection``.
        """
        async with self._prune_lock:  # AD-1445: the erase and a retention pass, one at a time
            return await await_result_task(
                asyncio.create_task(erase_from_ward_room(self._db, self._archive_dir, kind, record_id)),
            )

    def _archive_file(self) -> str | None:
        """This month's archive file, or None when archiving is off."""
        if not self._prune_config.archive_enabled:
            return None
        from datetime import datetime
        from pathlib import Path

        return str(Path(self._archive_dir) / f"ward_room_archive_{datetime.now():%Y-%m}.jsonl")

    async def _last_prune_completed(self) -> float | None:
        """When the last pass completed, or None when none has on this ship."""
        async with self._db.execute("SELECT last_completed_at FROM prune_state WHERE singleton = 1") as cursor:
            row = await cursor.fetchone()
        return float(row[0]) if row else None

    async def _record_prune_completed(self) -> None:
        await self._db.execute(
            "INSERT INTO prune_state (singleton, last_completed_at) VALUES (1, ?) "
            "ON CONFLICT(singleton) DO UPDATE SET last_completed_at = excluded.last_completed_at",
            (time.time(),),
        )
        await self._db.commit()

    async def _seconds_until_prune(self) -> float:
        """Seconds until the next pass is due, 0 when it is due now.

        The interval is calendar time: it says how often to look, not how old a thread is. A stored time in the
        future (the wall clock moved back) counts as due.
        """
        last = await self._last_prune_completed()
        if last is None:
            return 0.0
        elapsed = time.time() - last
        if elapsed < 0:
            return 0.0
        return max(0.0, float(self._prune_config.prune_interval_seconds) - elapsed)

    async def start_prune_loop(self, config: Any, archive_dir: Any) -> None:
        """Start background pruning task (AD-416)."""
        self._prune_config = config
        self._archive_dir = archive_dir
        self._prune_task = asyncio.create_task(self._prune_loop())

    async def _prune_loop(self) -> None:
        """Run a pass when one is due (BF-1180: the time of the last one is stored, so a restart does not reset it)."""
        wait = PRUNE_START_DELAY_SECONDS
        while True:
            await asyncio.sleep(wait)
            wait = float(self._prune_config.prune_interval_seconds)
            try:
                due_in = await self._seconds_until_prune()
                if due_in > 0:
                    wait = due_in
                    continue
                self._log_prune(await self.run_prune())
            except Exception:
                logger.warning(
                    "BF-1180: the Ward Room prune failed; it stays due and is tried again after the next start "
                    "or in %.0f s",
                    wait, exc_info=True,
                )

    @staticmethod
    def _log_prune(result: dict[str, Any]) -> None:
        if result["status"] == "held":
            logger.warning(
                "BF-1180: the first Ward Room prune is held for the Captain; it would move %d threads. Report: %s. "
                "To approve it: POST /api/ward-room/prune with {\"approve_up_to\": %d}",
                result["report"]["threads"], json.dumps(result["report"]), result["report"]["threads"],
            )
        elif result["status"] == "unavailable":
            logger.warning("BF-1180: the Ward Room was not pruned: the vessel clock has no loaded ledger")
        elif result["threads_pruned"] > 0:
            logger.info(
                "Ward Room pruned: %d threads, %d posts archived to %s",
                result["threads_pruned"], result["posts_pruned"], result["archived_to"],
            )

    async def stop_prune_loop(self) -> None:
        """Cancel the prune task."""
        if self._prune_task:
            self._prune_task.cancel()
            try:
                await self._prune_task
            except asyncio.CancelledError:
                pass
            self._prune_task = None

    async def get_posts_by_author(
        self,
        author_callsign: str,
        limit: int = 5,
        since: float | None = None,
        thread_id: str | None = None,
    ) -> list[dict]:
        """Get recent posts by a specific author across all channels.

        Returns list of dicts with keys: channel_id, thread_id, post_id,
        body, created_at, parent_id.
        """
        if not self._db:
            return []
        since_ts = since or 0.0
        try:
            posts: list[dict] = []
            if thread_id:
                # AD-623: Filter by specific thread
                async with self._db.execute(
                    """
                    SELECT p.id, p.thread_id, p.body, p.created_at, p.parent_id,
                           t.channel_id
                    FROM posts p
                    JOIN threads t ON p.thread_id = t.id
                    WHERE p.author_callsign = ? AND p.created_at > ?
                          AND p.thread_id = ?
                    ORDER BY p.created_at DESC
                    LIMIT ?
                    """,
                    (author_callsign, since_ts, thread_id, limit),
                ) as cursor:
                    async for row in cursor:
                        posts.append({
                            "post_id": row[0],
                            "thread_id": row[1],
                            "body": row[2],
                            "created_at": row[3],
                            "parent_id": row[4],
                            "channel_id": row[5],
                        })
            else:
                async with self._db.execute(
                    """
                    SELECT p.id, p.thread_id, p.body, p.created_at, p.parent_id,
                           t.channel_id
                    FROM posts p
                    JOIN threads t ON p.thread_id = t.id
                    WHERE p.author_callsign = ? AND p.created_at > ?
                    ORDER BY p.created_at DESC
                    LIMIT ?
                    """,
                    (author_callsign, since_ts, limit),
                ) as cursor:
                    async for row in cursor:
                        posts.append({
                            "post_id": row[0],
                            "thread_id": row[1],
                            "body": row[2],
                            "created_at": row[3],
                            "parent_id": row[4],
                            "channel_id": row[5],
                        })
            return posts
        except Exception:
            logger.debug("Failed to query posts by author %s", author_callsign, exc_info=True)
            return []

    @staticmethod
    def _write_archive_sync(archive_path: str, records: list[dict]) -> None:
        """Write pruned thread records to JSONL archive (sync, run in executor)."""
        import os
        os.makedirs(os.path.dirname(archive_path) if os.path.dirname(archive_path) else ".", exist_ok=True)
        lines = _archive_lines(records)
        with open(archive_path, "a+b") as f:
            if f.seek(0, os.SEEK_END) > 0:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":  # BF-1180: a torn last line must not swallow the next record
                    f.write(b"\n")
            f.writelines(lines)
            f.flush()
            os.fsync(f.fileno())  # BF-1180: on disk before the rows are deleted
