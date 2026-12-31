"""MessageStore — post CRUD, endorsements, credibility, and memberships."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from typing import Any, Callable

from probos.cycle_trace import current_cycle_id  # AD-1360 (#1828)
from probos.ward_room.models import (
    WardRoomCredibility,
    WardRoomPost,
    extract_mentions,
)

logger = logging.getLogger(__name__)


class MessageStore:
    """Post lifecycle, endorsements, credibility, and channel memberships."""

    def __init__(
        self,
        db: Any,
        emit_fn: Callable[..., Any],
        episodic_memory: Any = None,
        hebbian_router: Any = None,
        format_trust_fn: Callable[..., Any] | None = None,
        identity_registry: Any = None,  # BF-103: for sovereign ID resolution
    ) -> None:
        self._db = db
        self._emit = emit_fn
        self._episodic_memory = episodic_memory
        self._hebbian_router = hebbian_router
        self._format_trust = format_trust_fn
        self._identity_registry = identity_registry
        self._social_verification: Any = None  # AD-567f: late-bound
        self._content_firewall: Any = None  # AD-529: late-bound
        self._callsign_registry: Any | None = None  # AD-453 mention links (BF-1055 D2: bound alone)

    def set_social_verification(self, svc: Any) -> None:
        """AD-567f: Late-bind social verification service."""
        self._social_verification = svc

    def attach_callsign_registry(self, callsign_registry: Any) -> None:
        """BF-1055 (#2116 F1, D2): late-bind the callsign registry the AD-453 mention links resolve through."""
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

    async def set_restriction(self, agent_id: str, restriction: str) -> None:
        """AD-529: Add a restriction to an agent's credibility record."""
        if not self._db:
            return
        async with self._db.execute(
            "SELECT restrictions FROM credibility WHERE agent_id = ?",
            (agent_id,),
        ) as cursor:
            row = await cursor.fetchone()
        if row:
            restrictions = json.loads(row[0]) if row[0] else []
            if restriction not in restrictions:
                restrictions.append(restriction)
                await self._db.execute(
                    "UPDATE credibility SET restrictions = ? WHERE agent_id = ?",
                    (json.dumps(restrictions), agent_id),
                )
                await self._db.commit()
        else:
            await self._db.execute(
                "INSERT INTO credibility (agent_id, restrictions) VALUES (?, ?)",
                (agent_id, json.dumps([restriction])),
            )
            await self._db.commit()

    async def remove_restriction(self, agent_id: str, restriction: str) -> None:
        """AD-529: Remove a restriction from an agent's credibility record."""
        if not self._db:
            return
        async with self._db.execute(
            "SELECT restrictions FROM credibility WHERE agent_id = ?",
            (agent_id,),
        ) as cursor:
            row = await cursor.fetchone()
        if row:
            restrictions = json.loads(row[0]) if row[0] else []
            if restriction in restrictions:
                restrictions.remove(restriction)
                await self._db.execute(
                    "UPDATE credibility SET restrictions = ? WHERE agent_id = ?",
                    (json.dumps(restrictions), agent_id),
                )
                await self._db.commit()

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
    # Post operations
    # ------------------------------------------------------------------

    async def create_post(
        self, thread_id: str, author_id: str, body: str,
        parent_id: str | None = None, author_callsign: str = "",
        *, grounding: str = "", wakes_crew: bool = True, origin_ref: str | None = None,
    ) -> WardRoomPost:
        """Reply to thread or nested reply to post, and return the post once its commit completed.

        #2089 A2: the steps after the commit (``_after_post_commit``) log and degrade an ``Exception``, so a return
        means the post is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        BF-1131 (#2165 M1): ``wakes_crew=False`` marks the post's event, and the router then notifies nobody of it.
        The mark is in the event because the event is sent before this returns, so the caller cannot name the post.
        AD-1443 (#2320): ``origin_ref`` is stored as given; ``WardRoomService`` has asked whether the author may read it.
        """
        if not self._db:
            raise ValueError("Ward Room not initialized")

        # Check thread exists and not locked
        async with self._db.execute(
            "SELECT locked, channel_id FROM threads WHERE id = ?", (thread_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise ValueError(f"Thread {thread_id} not found")
            if row[0]:
                raise ValueError("Thread is locked")
            thread_channel_id = row[1]

        # Check restrictions (query credibility directly)
        async with self._db.execute(
            "SELECT restrictions FROM credibility WHERE agent_id = ?",
            (author_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                restrictions = json.loads(row[0]) if row[0] else []
                if "post" in restrictions:
                    raise ValueError("Author is restricted from posting")

        # AD-529: Content firewall scan (after restriction check, before INSERT)
        if self._content_firewall:
            # Fetch thread context: recent post bodies for grounding
            _thread_ctx = ""
            try:
                async with self._db.execute(
                    "SELECT body FROM posts WHERE thread_id = ? "
                    "ORDER BY created_at DESC LIMIT 5",
                    (thread_id,),
                ) as ctx_cursor:
                    _ctx_rows = await ctx_cursor.fetchall()
                    _thread_ctx = " ".join(r[0] for r in _ctx_rows if r[0])
            except Exception:
                pass  # Degrade gracefully — scan without context
            # BF-1020 S2: ``grounding`` holds the ids the author's own found lookups returned (``LookupGrounding``);
            # it is "" for an author who looked nothing up, and the context is then the bodies alone.
            _fw_ctx = " ".join(part for part in (_thread_ctx, grounding) if part)
            _scan = self._content_firewall.scan_post(author_id=author_id, body=body, thread_context=_fw_ctx)
            if _scan.flagged:
                # BF-1020 S3 (#1931): a recalled memory names the author's own post or thread by its id. The ids of
                # the author's own records the body names are added (whether or not the context holds them as bare
                # ids: the phantom check needs ``thread <id>``) and the body is scanned again; the label and
                # record_flag below see only the last scan. Imported at use, as this module imports cut_notice.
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

        # AD-506b: Peer repetition detection
        from probos.ward_room.threads import check_peer_similarity
        peer_matches = await check_peer_similarity(
            self._db, thread_channel_id, author_id, body,
        )

        now = time.time()
        post = WardRoomPost(
            id=str(uuid.uuid4()), thread_id=thread_id, parent_id=parent_id,
            author_id=author_id, body=body, created_at=now,
            author_callsign=author_callsign, origin_ref=origin_ref,
        )
        await self._db.execute(
            "INSERT INTO posts (id, thread_id, parent_id, author_id, body, created_at, author_callsign, origin_ref) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (post.id, post.thread_id, post.parent_id, post.author_id,
             post.body, post.created_at, post.author_callsign, post.origin_ref),
        )

        # Update thread reply_count and last_activity
        await self._db.execute(
            "UPDATE threads SET reply_count = reply_count + 1, last_activity = ? WHERE id = ?",
            (now, thread_id),
        )

        # Update credibility
        await self._db.execute(
            "INSERT INTO credibility (agent_id, total_posts) VALUES (?, 1) "
            "ON CONFLICT(agent_id) DO UPDATE SET total_posts = total_posts + 1",
            (author_id,),
        )
        await self._db.commit()
        try:
            await self._after_post_commit(post, thread_channel_id, peer_matches, wakes_crew=wakes_crew)
        except Exception:  # #2089 A2: log and degrade; the post is stored, and a raise would report it not posted
            logger.warning("Ward Room post %s is stored; a step after its commit failed", post.id, exc_info=True)
        return post

    async def _after_post_commit(
        self, post: WardRoomPost, thread_channel_id: str, peer_matches: list[dict[str, Any]], *, wakes_crew: bool = True,
    ) -> None:
        """The steps of ``create_post`` after its commit, in order: the post-created event, the mention resolution,
        the peer-repetition event, the cascade and echo checks, the two episodes and the Hebbian links. A step that
        raises ends the rest; ``create_post`` logs it."""
        thread_id, author_id, parent_id = post.thread_id, post.author_id, post.parent_id
        author_callsign, body = post.author_callsign, post.body
        # BF-1057 (#2142, D4): one reading of the @mentions, with the registry's callsigns, for the event and the links
        known = self._callsign_registry.all_callsigns().values() if self._callsign_registry else None
        mentions = extract_mentions(body, known_callsigns=known)
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_POST_CREATED, {
            "post_id": post.id,
            "thread_id": thread_id,
            "author_id": author_id,
            "parent_id": parent_id,
            "author_callsign": author_callsign,
            "mentions": list(mentions),  # a copy: the event's list is not the one the links below read
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
            **({} if wakes_crew else {"wakes_crew": False}),  # BF-1131: only on a post that wakes nobody
        })

        # BF-925 (#1655): each @mention is resolved once, here, before the awaits below, and the AD-453 block
        # links these ids, so the link names the agent the post addressed even if it is replaced meanwhile.
        # BF-1055 (#2116 F1, D1): no TaskEvent is sent for a mention; the router's notification delivers it.
        mention_targets: list[str] = []
        if mentions and self._callsign_registry:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved.get("agent_id") and resolved["agent_id"] != author_id:
                    mention_targets.append(resolved["agent_id"])

        # AD-506b: Emit peer repetition event if matches found
        if peer_matches and self._emit:
            from probos.events import EventType as ET
            self._emit(ET.PEER_REPETITION_DETECTED, {
                "channel_id": thread_channel_id,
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
                "post_type": "reply",
                "thread_id": thread_id,
                "post_id": post.id,
            })

        # AD-567f: Check cascade risk when peer similarity is detected
        await self._check_cascade_risk(peer_matches, author_id, author_callsign, body, thread_channel_id)

        # AD-583f/583g: Echo chain tracing when peer similarity detected
        await self._check_echo_trace(peer_matches, thread_id, thread_channel_id)

        # AD-430a: Store reply as authoring agent's episodic memory
        if self._episodic_memory and author_id:
            try:
                from probos.types import AnchorFrame, Episode
                from probos.cognitive.episodic import resolve_sovereign_id_from_slot
                sovereign_id = resolve_sovereign_id_from_slot(author_id, self._identity_registry)
                thread_title = ""
                channel_name = ""
                try:
                    async with self._db.execute(
                        "SELECT t.title, c.name FROM threads t LEFT JOIN channels c ON t.channel_id = c.id WHERE t.id = ?",
                        (thread_id,)
                    ) as cursor:
                        row = await cursor.fetchone()
                    if row:
                        thread_title = row[0] or ""
                        channel_name = row[1] or ""
                except Exception:
                    logger.debug("Thread title lookup failed", exc_info=True)
                # BF-1020 S3 (#1931): the reply's whole length and how many of its characters user_input keeps
                # (body[:500]); imported at use, as ward_room_router.py imports cut_notice.
                from probos.ward_room.cut_notice import EPISODE_KEPT_CHARS, EPISODE_TEXT_CHARS, episode_text_counts

                text_counts = episode_text_counts(body[:500], body)
                episode = Episode(
                    user_input=f"[Ward Room reply] {channel_name} — {author_callsign or author_id}: {body[:500]}",
                    timestamp=time.time(),
                    agent_ids=[sovereign_id],
                    outcomes=[{
                        "intent": "ward_room_post",
                        "success": True,
                        "channel": channel_name,
                        "thread_title": thread_title,
                        "thread_id": thread_id,
                        "is_reply": True,
                        **text_counts,  # BF-1020 S3 (#1931): wr_text_chars and wr_kept_chars
                    }],
                    reflection=f"{author_callsign or author_id} replied in thread '{thread_title[:60]}': {body[:300]}",
                    source="direct",
                    correlation_id=current_cycle_id(),  # AD-1360 (#1828): the cycle the post is made in; "" outside one
                    anchors=AnchorFrame(
                        channel="ward_room",
                        channel_id=thread_channel_id,  # BF-963 (#1793): the channel's id, as a thread episode stores it
                        thread_id=thread_id,
                        trigger_type="ward_room_reply",
                        participants=[author_callsign or author_id],
                        trigger_agent=author_callsign or author_id,
                        department=self._resolve_author_department(author_id),
                        source_timestamp=post.created_at,  # AD-577
                        # AD-663: Provenance - the reply body is the observed content;
                        # parent post identity is already captured via thread_id
                        source_origin_id=f"wr-post:{post.id}",
                        artifact_version=hashlib.sha256(
                            (body or "").encode("utf-8")
                        ).hexdigest()[:16],
                    ),
                )
                from probos.cognitive.episodic import EpisodicMemory
                if EpisodicMemory.should_store(episode):
                    stored = await self._episodic_memory.store(episode)
                    if text_counts[EPISODE_TEXT_CHARS] > text_counts[EPISODE_KEPT_CHARS]:
                        # BF-1020 S3 (#1931): live evidence that a long reply's episode records its counts
                        logger.info(
                            "BF-1020 S3: reply episode for post %s keeps %d of the post's %d characters (store: %s)",
                            post.id[:8], text_counts[EPISODE_KEPT_CHARS], text_counts[EPISODE_TEXT_CHARS], stored,
                        )
            except Exception:
                logger.debug("Failed to store reply episode", exc_info=True)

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
                        f"[Peer echo] Your reply was similar to "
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
                        f"System detected overlap between my reply and "
                        f"{top_match['author_callsign']}'s recent contribution. "
                        f"Similarity: {top_match['similarity']:.0%}."
                    ),
                    source="direct",
                    correlation_id=current_cycle_id(),  # AD-1360 (#1828): the cycle the post is made in; "" outside one
                    anchors=AnchorFrame(
                        channel="ward_room",
                        channel_id=thread_channel_id,  # BF-963 (#1793): the channel's id, not its name
                        thread_id=thread_id,
                        trigger_type="peer_repetition",
                        trigger_agent=top_match["author_callsign"],
                        department=self._resolve_author_department(author_id),
                    ),
                )
                await self._episodic_memory.store(ep)
            except Exception:
                logger.debug("AD-506b: Failed to store peer repetition episode", exc_info=True)

        # AD-453: Record Hebbian social connections for replies
        if self._hebbian_router and author_id:
            try:
                from probos.mesh.routing import REL_SOCIAL
                from probos.events import EventType as ET
                # Get thread author for author→thread_author connection
                async with self._db.execute(
                    "SELECT author_id FROM threads WHERE id = ?", (thread_id,)
                ) as cursor:
                    trow = await cursor.fetchone()
                if trow and trow[0] and trow[0] != author_id:
                    self._hebbian_router.record_interaction(
                        source=author_id, target=trow[0],
                        success=True, rel_type=REL_SOCIAL,
                    )
                    if self._format_trust:
                        self._emit(ET.HEBBIAN_UPDATE, {
                            "source": author_id, "target": trow[0],
                            "weight": self._format_trust(self._hebbian_router.get_weight(author_id, trow[0])),
                            "rel_type": "social",
                        })
                # @mention connections
                # BF-925 (#1655): one link per agent the mention block above resolved, by the id it resolved
                # there (the CallsignRegistry attach_callsign_registry binds, which reads the live
                # AgentRegistry); resolving again here could name a replacement recycled in during the awaits
                # between. One reinforcement per mentioned agent per post (the thread author already has the
                # reply link); a self-mention, an unknown callsign, an agent that is not alive or a Ward Room
                # with no callsign registry bound records nothing (BF-1055 D3).
                if mention_targets:
                    reinforced = {trow[0]} if trow and trow[0] and trow[0] != author_id else set()
                    for mid in mention_targets:
                        if mid not in reinforced:
                            reinforced.add(mid)
                            self._hebbian_router.record_interaction(
                                source=author_id, target=mid,
                                success=True, rel_type=REL_SOCIAL,
                            )
                            if self._format_trust:
                                self._emit(ET.HEBBIAN_UPDATE, {
                                    "source": author_id, "target": mid,
                                    "weight": self._format_trust(self._hebbian_router.get_weight(author_id, mid)),
                                    "rel_type": "social",
                                })
            except Exception:
                logger.debug("Failed to record Hebbian social interaction", exc_info=True)

    async def get_post(self, post_id: str) -> dict[str, Any] | None:
        """Return a single post by ID, or None if not found. AD-426."""
        if not self._db:
            return None
        async with self._db.execute(
            "SELECT id, thread_id, author_id, body, created_at, net_score, author_callsign "
            "FROM posts WHERE id = ?",
            (post_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return None
            return {
                "id": row[0],
                "thread_id": row[1],
                "author_id": row[2],
                "body": row[3],
                "created_at": row[4],
                "net_score": row[5],
                "author_callsign": row[6],
            }

    async def edit_post(self, post_id: str, author_id: str, new_body: str) -> WardRoomPost:
        """Edit own post. Only original author can edit.

        AD-1443 (#2320): the table's own trigger keeps the earlier text, in the same statement as the update.
        """
        if not self._db:
            raise ValueError("Ward Room not initialized")

        async with self._db.execute(
            "SELECT id, thread_id, parent_id, author_id, body, created_at, edited_at, "
            "deleted, delete_reason, deleted_by, net_score, author_callsign, origin_ref "
            "FROM posts WHERE id = ?", (post_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                raise ValueError(f"Post {post_id} not found")
            if row[3] != author_id:
                raise ValueError("Only the original author can edit")

        now = time.time()
        await self._db.execute(
            "UPDATE posts SET body = ?, edited_at = ? WHERE id = ?",
            (new_body, now, post_id),
        )
        await self._db.commit()

        return WardRoomPost(
            id=row[0], thread_id=row[1], parent_id=row[2], author_id=row[3],
            body=new_body, created_at=row[5], edited_at=now,
            deleted=bool(row[7]), delete_reason=row[8], deleted_by=row[9],
            net_score=row[10], author_callsign=row[11], origin_ref=row[12],
        )

    # ------------------------------------------------------------------
    # Endorsement operations
    # ------------------------------------------------------------------

    async def endorse(
        self, target_id: str, target_type: str, voter_id: str, direction: str,
    ) -> dict[str, Any]:
        """Up/down/unvote. Returns {"net_score": int, "voter_direction": str, "changed": bool}.

        BF-934: ``changed`` is True when the stored vote differs afterwards (a new vote, a flip, an unvote that removed one) and False when it is the
        vote the voter already held, so a caller that rewards a vote can tell a repeat from a new one."""
        if not self._db:
            raise ValueError("Ward Room not initialized")

        # Get author of target to prevent self-endorsement
        if target_type == "thread":
            async with self._db.execute(
                "SELECT author_id FROM threads WHERE id = ?", (target_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    raise ValueError(f"Thread {target_id} not found")
                author_id = row[0]
        else:
            async with self._db.execute(
                "SELECT author_id FROM posts WHERE id = ?", (target_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    raise ValueError(f"Post {target_id} not found")
                author_id = row[0]

        if voter_id == author_id:
            raise ValueError("Cannot endorse own content")

        # Get existing endorsement
        existing_direction: str | None = None
        async with self._db.execute(
            "SELECT direction FROM endorsements WHERE target_id = ? AND voter_id = ?",
            (target_id, voter_id),
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                existing_direction = row[0]

        score_delta = 0
        cred_delta = 0
        changed = True

        if direction == "unvote":
            if existing_direction == "up":
                score_delta = -1
                cred_delta = -1
            elif existing_direction == "down":
                score_delta = 1
                cred_delta = 1
            await self._db.execute(
                "DELETE FROM endorsements WHERE target_id = ? AND voter_id = ?",
                (target_id, voter_id),
            )
            final_direction = "none"
            changed = existing_direction is not None  # BF-934: an unvote with no vote to remove changes nothing
        else:
            new_val = 1 if direction == "up" else -1
            if existing_direction is None:
                score_delta = new_val
                cred_delta = new_val
            elif existing_direction == direction:
                final_direction = direction
                async with self._db.execute(
                    f"SELECT net_score FROM {'threads' if target_type == 'thread' else 'posts'} WHERE id = ?",
                    (target_id,),
                ) as cursor:
                    row = await cursor.fetchone()
                    return {"net_score": row[0] if row else 0, "voter_direction": final_direction, "changed": False}  # BF-934: the vote already held
            else:
                old_val = 1 if existing_direction == "up" else -1
                score_delta = new_val - old_val
                cred_delta = new_val - old_val

            now = time.time()
            await self._db.execute(
                "INSERT INTO endorsements (id, target_id, target_type, voter_id, direction, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(target_id, voter_id) DO UPDATE SET direction = ?, created_at = ?",
                (str(uuid.uuid4()), target_id, target_type, voter_id, direction, now,
                 direction, now),
            )
            final_direction = direction

        table = "threads" if target_type == "thread" else "posts"
        if score_delta != 0:
            await self._db.execute(
                f"UPDATE {table} SET net_score = net_score + ? WHERE id = ?",
                (score_delta, target_id),
            )

        if cred_delta != 0:
            await self._update_credibility(author_id, cred_delta)

        await self._db.commit()

        async with self._db.execute(
            f"SELECT net_score FROM {table} WHERE id = ?", (target_id,),
        ) as cursor:
            row = await cursor.fetchone()
            net_score = row[0] if row else 0

        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_ENDORSEMENT, {
            "target_id": target_id,
            "target_type": target_type,
            "voter_id": voter_id,
            "direction": final_direction,
            "net_score": net_score,
        })

        return {"net_score": net_score, "voter_direction": final_direction, "changed": changed}

    # ------------------------------------------------------------------
    # Credibility
    # ------------------------------------------------------------------

    async def get_credibility(self, agent_id: str) -> WardRoomCredibility:
        """Return credibility record (create with defaults if not exists)."""
        if not self._db:
            return WardRoomCredibility(agent_id=agent_id)

        async with self._db.execute(
            "SELECT agent_id, total_posts, total_endorsements, credibility_score, restrictions "
            "FROM credibility WHERE agent_id = ?", (agent_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                restrictions = json.loads(row[4]) if row[4] else []
                return WardRoomCredibility(
                    agent_id=row[0], total_posts=row[1],
                    total_endorsements=row[2], credibility_score=row[3],
                    restrictions=restrictions,
                )
        return WardRoomCredibility(agent_id=agent_id)

    async def count_endorsements_by_voter(
        self, voter_id: str, since: float | None = None,
    ) -> int:
        """AD-630: Count endorsements GIVEN by an agent.

        Args:
            voter_id: Agent sovereign ID.
            since: Optional Unix timestamp for windowed query.

        Returns:
            Total endorsement count given.
        """
        if not self._db:
            return 0
        if since is not None:
            sql = "SELECT COUNT(*) FROM endorsements WHERE voter_id = ? AND created_at >= ?"
            params: tuple = (voter_id, since)
        else:
            sql = "SELECT COUNT(*) FROM endorsements WHERE voter_id = ?"
            params = (voter_id,)
        async with self._db.execute(sql, params) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def count_endorsements_for_author(
        self, author_id: str, since: float | None = None,
    ) -> int:
        """AD-630: Count endorsements RECEIVED by an agent.

        Joins endorsements on posts (target_type='post') to resolve
        the target author. Thread-level endorsements are attributed
        to the thread creator (first post author).

        Args:
            author_id: Agent sovereign ID.
            since: Optional Unix timestamp for windowed query.

        Returns:
            Total endorsements received.
        """
        if not self._db:
            return 0
        # Endorsements on posts authored by this agent
        sql = (
            "SELECT COUNT(*) FROM endorsements e "
            "JOIN posts p ON e.target_id = p.id AND e.target_type = 'post' "
            "WHERE p.author_id = ?"
        )
        params_list: list = [author_id]
        if since is not None:
            sql += " AND e.created_at >= ?"
            params_list.append(since)
        async with self._db.execute(sql, tuple(params_list)) as cursor:
            row = await cursor.fetchone()
            post_count = row[0] if row else 0

        # Endorsements on threads created by this agent (first post)
        sql2 = (
            "SELECT COUNT(*) FROM endorsements e "
            "JOIN threads t ON e.target_id = t.id AND e.target_type = 'thread' "
            "JOIN posts p ON p.thread_id = t.id "
            "WHERE p.author_id = ? AND p.id = ("
            "  SELECT id FROM posts WHERE thread_id = t.id ORDER BY created_at ASC LIMIT 1"
            ")"
        )
        params_list2: list = [author_id]
        if since is not None:
            sql2 += " AND e.created_at >= ?"
            params_list2.append(since)
        async with self._db.execute(sql2, tuple(params_list2)) as cursor:
            row = await cursor.fetchone()
            thread_count = row[0] if row else 0

        return post_count + thread_count

    async def _update_credibility(self, agent_id: str, endorsement_delta: int) -> None:
        """Adjust total_endorsements and recalculate credibility_score."""
        if not self._db:
            return

        await self._db.execute(
            "INSERT INTO credibility (agent_id) VALUES (?) ON CONFLICT(agent_id) DO NOTHING",
            (agent_id,),
        )

        async with self._db.execute(
            "SELECT credibility_score, total_endorsements FROM credibility WHERE agent_id = ?",
            (agent_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if not row:
                return
            score = row[0]
            total = row[1]

        new_score = score * 0.95 + (0.5 + endorsement_delta * 0.1) * 0.05
        new_score = max(0.0, min(1.0, new_score))
        new_total = total + endorsement_delta

        await self._db.execute(
            "UPDATE credibility SET credibility_score = ?, total_endorsements = ? WHERE agent_id = ?",
            (new_score, new_total, agent_id),
        )

    # ------------------------------------------------------------------
    # Membership operations
    # ------------------------------------------------------------------

    async def subscribe(self, agent_id: str, channel_id: str, role: str = "member") -> None:
        """Subscribe to channel."""
        if not self._db:
            return
        now = time.time()
        await self._db.execute(
            "INSERT INTO memberships (agent_id, channel_id, subscribed_at, last_seen, role) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(agent_id, channel_id) DO UPDATE SET role = ?",
            (agent_id, channel_id, now, now, role, role),
        )
        await self._db.commit()

    async def unsubscribe(self, agent_id: str, channel_id: str) -> None:
        """Remove membership. Cannot unsubscribe from department channels."""
        if not self._db:
            return
        async with self._db.execute(
            "SELECT channel_type FROM channels WHERE id = ?", (channel_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row and row[0] == "department":
                raise ValueError("Cannot unsubscribe from department channels")

        await self._db.execute(
            "DELETE FROM memberships WHERE agent_id = ? AND channel_id = ?",
            (agent_id, channel_id),
        )
        await self._db.commit()

    async def update_last_seen(self, agent_id: str, channel_id: str, *, up_to: float | None = None) -> None:
        """Set last_seen to now (marks all as read), or move it forward to ``up_to`` (BF-1174, #2312).

        A position at or past ``up_to`` stays, so an agent's parallel thinks cannot move it back.
        """
        if not self._db:
            return
        if up_to is not None:
            await self._db.execute(
                "UPDATE memberships SET last_seen = ? WHERE agent_id = ? AND channel_id = ? AND last_seen < ?",
                (up_to, agent_id, channel_id, up_to),
            )
            await self._db.commit()
            return
        now = time.time()
        await self._db.execute(
            "UPDATE memberships SET last_seen = ? WHERE agent_id = ? AND channel_id = ?",
            (now, agent_id, channel_id),
        )
        await self._db.commit()

    async def get_last_seen(self, agent_id: str) -> dict[str, float]:
        """AD-1438 (#2311): the agent's saved read position in each channel it belongs to (channel id -> time)."""
        if not self._db:
            return {}
        async with self._db.execute(
            "SELECT channel_id, last_seen FROM memberships WHERE agent_id = ?", (agent_id,),
        ) as cursor:
            return {row[0]: row[1] async for row in cursor}

    async def get_channel_subscriber_ids(self, channel_id: str) -> set[str]:
        """AD-621: Return agent IDs subscribed to a channel."""
        if not self._db:
            return set()
        result: set[str] = set()
        async with self._db.execute(
            "SELECT agent_id FROM memberships WHERE channel_id = ?",
            (channel_id,),
        ) as cursor:
            async for row in cursor:
                result.add(row[0])
        return result

    async def get_all_channel_members(self) -> dict[str, set[str]]:
        """AD-621: Return {channel_id: {agent_ids}} for all channels."""
        if not self._db:
            return {}
        result: dict[str, set[str]] = {}
        async with self._db.execute(
            "SELECT channel_id, agent_id FROM memberships",
        ) as cursor:
            async for row in cursor:
                result.setdefault(row[0], set()).add(row[1])
        return result

    async def get_unread_counts(self, agent_id: str) -> dict[str, int]:
        """For each subscribed channel, count threads with last_activity > last_seen."""
        if not self._db:
            return {}
        counts: dict[str, int] = {}
        async with self._db.execute(
            "SELECT m.channel_id, COUNT(t.id) "
            "FROM memberships m "
            "LEFT JOIN threads t ON t.channel_id = m.channel_id AND t.last_activity > m.last_seen "
            "WHERE m.agent_id = ? "
            "GROUP BY m.channel_id",
            (agent_id,),
        ) as cursor:
            async for row in cursor:
                counts[row[0]] = row[1]
        return counts

    async def get_unread_dms(self, agent_id: str, limit: int = 3, exchange_limit: int = 0) -> list[dict]:
        """Return DM threads with unread activity for an agent.

        AD-574: A thread is 'unread' if the most recent activity (thread
        creation or latest post) is from someone other than this agent.
        This catches Captain replies in agent-initiated threads.

        BF-164: When exchange_limit > 0, exclude threads where this agent
        already has >= exchange_limit posts — those threads are capped by
        AD-614 and the agent can never respond, so they aren't actionable.

        BF-1048 (#2119): ``author_id`` and ``author_callsign`` are the
        thread's author; ``last_author_id`` and ``last_author_callsign`` are
        the unread post's: the thread's last post that is not a System notice
        (author_id 'system'), or the thread when it has no such post. That is
        the author the WHERE clause tests, so a System notice neither makes a
        thread unread nor names its author.
        """
        if not self._db:
            return []
        prefix = agent_id[:8]
        # BF-164: optional exchange-limit filter
        exchange_filter = ""
        params: list[object] = [f"%{prefix}%", agent_id]
        if exchange_limit > 0:
            exchange_filter = (
                "  AND (SELECT COUNT(*) FROM posts p2 "
                "       WHERE p2.thread_id = t.id AND p2.author_id = ? "
                "       AND p2.deleted = 0) < ? "
            )
            params.extend([agent_id, exchange_limit])
        params.append(limit)
        async with self._db.execute(
            "SELECT t.id, t.channel_id, t.author_id, t.author_callsign, "
            "       t.title, t.body, t.created_at, lp.id, "
            # BF-1048 (#2119): the unread post's author, the one the WHERE clause below tests. posts.author_id and
            # posts.author_callsign are NOT NULL, so each falls back to the thread only when the last-post join below
            # takes no post (the thread has none, or only deleted posts and System notices).
            "       COALESCE(lp.author_id, t.author_id), COALESCE(lp.author_callsign, t.author_callsign) "
            "FROM threads t "
            "JOIN channels c ON c.id = t.channel_id "
            # The thread's last post: greatest created_at, and among equal
            # created_at the later insert (greatest rowid). Two posts can share
            # a timestamp (coarse clocks, e.g. CPython 3.12 on Windows ticks
            # every 15.6 ms), so a bare-column MAX() would take the author
            # from an arbitrary row of the tie. A correlated subquery needs no
            # window function and runs once per DM thread, not once per post.
            "LEFT JOIN posts lp ON lp.rowid = ("
            "    SELECT p3.rowid FROM posts p3"
            "    WHERE p3.thread_id = t.id AND p3.deleted = 0"
            # BF-1048 (#2119): a System notice (author_id 'system', as the router's BF-200 cap and AD-1343 stop notices
            # and AD-1347's work posts are) is not a turn of the conversation. It does not make the thread unread or
            # name the notice's author; the WHERE clause, the ORDER BY, last_post_id and both author columns follow this.
            "      AND p3.author_id != 'system'"
            "    ORDER BY p3.created_at DESC, p3.rowid DESC LIMIT 1"
            ") "
            "WHERE c.channel_type = 'dm' "
            "  AND c.name LIKE ? "
            "  AND (t.archived = 0 OR t.archived IS NULL) "
            "  AND COALESCE(lp.author_id, t.author_id) != ? "
            + exchange_filter +
            "ORDER BY COALESCE(lp.created_at, t.created_at) DESC "
            "LIMIT ?",
            tuple(params),
        ) as cursor:
            results = []
            async for row in cursor:
                results.append({
                    "thread_id": row[0],
                    "channel_id": row[1],
                    "author_id": row[2],
                    "author_callsign": row[3],
                    "title": row[4],
                    "body": row[5],
                    "created_at": row[6],
                    # AD-1393 S1b (#1973): the unread post (the thread's last, BF-1048: not a System notice), "" when the
                    # thread has no such post
                    "last_post_id": row[7] or "",
                    # BF-1048 (#2119): who wrote that post (the thread's author when it has none)
                    "last_author_id": row[8],
                    "last_author_callsign": row[9],
                })
            return results
