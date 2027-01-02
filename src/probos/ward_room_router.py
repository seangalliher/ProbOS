"""AD-515: Ward Room event routing extracted from ProbOSRuntime.

Routes Ward Room events (threads, posts) to relevant crew agents via the intent bus.
Multi-layered loop prevention: depth cap, selective targeting, once-per-round, cooldown.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Literal

from probos.admission.seam import shadow_at  # AD-1346 M3c
from probos.agent_stop import SEAM_WARD_ROOM, active_stop
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, observe_attention  # AD-1393 S3a
from probos.cognitive.view_note import ViewNote, items_label
from probos.crew_utils import is_crew_agent
from probos.knowledge.claim_currency import ClaimCurrencyMonitor, context_read_now, note_context_read  # AD-1458
from probos.mesh.intent import IntentAuthorizationDenied

if TYPE_CHECKING:
    from probos.admission import AdmissionService
    from probos.agent_stop import AgentStopService, StopRecord
    from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
    from probos.cognitive.ward_room_read_shadow import WardRoomReadShadow
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import SystemConfig
    from probos.consensus.trust import TrustNetwork
    from probos.crew_profile import CallsignRegistry
    from probos.mesh.intent import IntentBus
    from probos.ontology import VesselOntologyService
    from probos.proactive import ProactiveCognitiveLoop
    from probos.substrate.event_log import EventLog
    from probos.substrate.registry import AgentRegistry
    from probos.ward_room import WardRoomService

logger = logging.getLogger(__name__)

#: BF-1020 S4 (#1931): the notification thread context shows this many of a thread's latest replies.
_CONTEXT_REPLIES = 5


def _reply_time(post: Any) -> float:
    """BF-1020 S4: a reply's ``created_at`` when it is an int or a float (a bool is neither), else 0.0."""
    value = post.get("created_at") if isinstance(post, dict) else getattr(post, "created_at", None)
    return float(value) if type(value) in (int, float) else 0.0


def _replies_in_order(posts: object) -> list[Any]:
    """BF-1020 S4 (#1931): every reply in ``get_thread``'s post tree, oldest first.

    ``get_thread`` lists a reply made to a post under that post's ``children``, not at the top level, so the top
    level alone leaves such replies out (the HXI's reply button sends a ``parent_id``). The walk takes each
    top-level post and then its children, depth first; a stable sort by ``_reply_time`` then puts the replies in
    the order they were written, and replies with the same time keep the walk's order. A ``posts`` value that is
    not a list or tuple holds no replies, and a ``children`` value that is not one adds none.
    """
    if not isinstance(posts, (list, tuple)):
        return []
    walked: list[Any] = []
    stack = list(reversed(posts))
    while stack:
        post = stack.pop()
        walked.append(post)
        children = post.get("children") if isinstance(post, dict) else getattr(post, "children", None)
        if isinstance(children, (list, tuple)):
            stack.extend(reversed(children))
    return sorted(walked, key=_reply_time)


def _notice_post_ids(thread_id: str, thread_detail: Any) -> list[str]:
    """AD-1438 (#2311): the ids of what a notice's context holds: the thread's opening and the last replies.

    The post that set the notice off is there only when it is one of them: when later replies push it out of the
    context, the agent is not given its text. Without the thread's detail the context holds no post.
    """
    if not thread_detail:
        return []
    shown = _replies_in_order(thread_detail.get("posts", []))[-_CONTEXT_REPLIES:]
    replies = [post.get("id", "") if isinstance(post, dict) else getattr(post, "id", "") for post in shown]
    return [thread_id, *replies]


class WardRoomRouter:
    """Routes Ward Room events to crew agents via intents."""

    _WARD_ROOM_COOLDOWN_SECONDS = 30  # Minimum seconds between responses per agent (captain-triggered)
    # AD-1343: the Captain's stop. A class default so a router built without it routes as before.
    _agent_stops: "AgentStopService | None" = None
    # AD-1346 M3c: the shadow admission service, handed in beside the stop; None (the class default) shadows nothing.
    _admission: "AdmissionService | None" = None
    # AD-1393 S3a (#1973): the shadow attention policy; None (the class default) observes nothing.
    _attention_shadow: "CrewAttentionShadow | None" = None
    # AD-1458 (#2316): None, the default setting, notes nothing.
    _claim_currency: ClaimCurrencyMonitor | None = None
    # AD-1438 (#2311): the counter of posts marked read but never shown; None (the class default) is told nothing.
    _read_shadow: "WardRoomReadShadow | None" = None
    # AD-1457 (#2325): True while perception receipts are on: a notice then says how its thread was cut.
    _note_views: bool = False

    def __init__(
        self,
        *,
        ward_room: WardRoomService,
        registry: AgentRegistry,
        intent_bus: IntentBus,
        trust_network: TrustNetwork,
        ontology: VesselOntologyService | None,
        callsign_registry: CallsignRegistry,
        episodic_memory: EpisodicMemory | None,
        event_emitter: Callable,
        event_log: EventLog,
        config: SystemConfig,
        notify_fn: Callable | None = None,
        proactive_loop: ProactiveCognitiveLoop | None = None,
        agent_stops: "AgentStopService | None" = None,
        admission: "AdmissionService | None" = None,
        attention_shadow: "CrewAttentionShadow | None" = None,
        claim_currency: ClaimCurrencyMonitor | None = None,
        read_shadow: "WardRoomReadShadow | None" = None,
        note_views: bool = False,
    ) -> None:
        self._ward_room = ward_room
        self._registry = registry
        self._intent_bus = intent_bus
        self._trust_network = trust_network
        self._ontology = ontology
        self._callsign_registry = callsign_registry
        self._episodic_memory = episodic_memory
        self._event_emitter = event_emitter
        self._event_log = event_log
        self._config = config
        self._notify_fn = notify_fn
        self._proactive_loop = proactive_loop
        self._agent_stops = agent_stops
        self._admission = admission
        self._attention_shadow = attention_shadow
        self._claim_currency = claim_currency
        self._read_shadow = read_shadow
        self._note_views = note_views

        # State
        self._cooldowns: dict[str, float] = {}  # agent_id -> last_response_timestamp
        self._thread_rounds: dict[str, int] = {}  # thread_id -> current agent round count
        self._round_participants: dict[str, set[str]] = {}  # "thread_id:round" -> set of agent_ids
        self._coalesce_timers: dict[str, asyncio.TimerHandle] = {}  # AD-616: thread_id -> pending timer
        # BF-1159 (#2165 M22): the posts behind that timer: thread_id -> author_id -> the author's latest event
        self._coalesce_waiting: dict[str, dict[str, dict[str, Any]]] = {}
        self._coalesce_ms: int = getattr(config.ward_room, 'event_coalesce_ms', 200)
        # BF-602: Track in-flight coalesced _fire() tasks so their exceptions are
        # retrieved (not fire-and-forget) and can be cancelled on shutdown.
        self._coalesce_fire_tasks: set[asyncio.Task[None]] = set()
        # BF-602: Set during shutdown — suppresses all Ward Room routing so a
        # coalesce timer firing after the ward_room DB closes can't hit a dead
        # aiosqlite connection ("no active connection").
        self._stopping: bool = False
        self._channel_members: dict[str, set[str]] = {}  # AD-621: channel_id -> {agent_ids}
        # BF-198: Track threads each agent has already responded to.
        # Shared between router path and proactive loop to prevent double-response.
        # Key: (agent_id, thread_id), Value: timestamp of response.
        self._responded_threads: dict[tuple[str, str], float] = {}
        self._last_responded_eviction: float = time.time()
        self._cap_notices_posted: set[tuple[str, str]] = set()  # BF-200: (thread_id, cap_name)

        # BF-236: Round-scoped post tracker — dispatch-level semantic dedup.
        # Tracks which agents have already POSTED (not just been dispatched) in
        # the current conversational round for each thread. Cleared on Captain
        # repost alongside _round_participants. Key: (agent_id, thread_id).
        # Separate from BF-198 _responded_threads (different invariant, different
        # lifecycle — _responded_threads serves proactive-loop dedup with 600s
        # eviction; this tracker resets per-round).
        self._posted_in_round: dict[tuple[str, str], float] = {}
        self._last_posted_in_round_eviction: float = time.time()
        # BF-188: Captain delivery coordination — agent-reply routing waits
        # until Captain's routing to all targets completes
        self._captain_delivery_done: asyncio.Event = asyncio.Event()
        self._captain_delivery_done.set()  # Initially done (no Captain routing in progress)

    # ------------------------------------------------------------------
    # BF-602: Shutdown teardown
    # ------------------------------------------------------------------

    def stop(self) -> None:
        """BF-602: Quiesce Ward Room routing for shutdown.

        Sets the stopping flag (suppresses any further routing), cancels all
        pending coalesce timers, and cancels in-flight ``_fire()`` tasks. Called
        early in shutdown (alongside BF-296 Phase A intent-dispatch close) so a
        coalesce timer scheduled by a dream-cycle post can't fire after the
        ward_room DB connection is closed and crash with "no active connection".
        Synchronous and idempotent — safe to call more than once.
        """
        self._stopping = True
        for handle in self._coalesce_timers.values():
            handle.cancel()
        self._coalesce_timers.clear()
        self._coalesce_waiting.clear()
        for task in list(self._coalesce_fire_tasks):
            task.cancel()
        self._coalesce_fire_tasks.clear()

    # ------------------------------------------------------------------
    # BF-198: Responded-thread tracker (prevents router/proactive double-post)
    # ------------------------------------------------------------------

    def record_agent_response(self, agent_id: str, thread_id: str) -> None:
        """BF-198: Record that agent has responded to thread."""
        if not agent_id or not thread_id:
            return
        self._responded_threads[(agent_id, thread_id)] = time.time()

    def has_agent_responded(self, agent_id: str, thread_id: str) -> bool:
        """BF-198: Check if agent already responded to thread."""
        if not agent_id or not thread_id:
            return False
        return (agent_id, thread_id) in self._responded_threads

    def _evict_stale_responses(self, max_age: float = 600.0) -> None:
        """BF-198: Evict response records older than ``max_age`` seconds."""
        cutoff = time.time() - max_age
        self._responded_threads = {
            k: v for k, v in self._responded_threads.items() if v > cutoff
        }
        self._last_responded_eviction = time.time()

    def _maybe_evict_stale_responses(self, interval: float = 60.0) -> None:
        """BF-198: Periodic eviction — runs at most once per ``interval`` seconds."""
        if time.time() - self._last_responded_eviction >= interval:
            self._evict_stale_responses()

    # ------------------------------------------------------------------
    # BF-236: Round-scoped post tracker (dispatch-level semantic dedup)
    # ------------------------------------------------------------------

    def record_round_post(self, agent_id: str, thread_id: str) -> None:
        """BF-236: Record that agent posted in the current round of a thread.

        Called by WardRoomPostPipeline after create_post (Step 8).
        """
        if not agent_id or not thread_id:
            return
        self._posted_in_round[(agent_id, thread_id)] = time.time()

    def has_posted_in_round(self, agent_id: str, thread_id: str) -> bool:
        """BF-236: Check if agent already posted in the current round."""
        if not agent_id or not thread_id:
            return False
        return (agent_id, thread_id) in self._posted_in_round

    def _clear_round_posts_for_thread(self, thread_id: str) -> None:
        """BF-236: Clear round-post records for a thread (Captain repost)."""
        self._posted_in_round = {
            k: v for k, v in self._posted_in_round.items()
            if k[1] != thread_id
        }

    def _evict_stale_round_posts(self, max_age: float = 120.0) -> None:
        """BF-236: Evict round-post records older than max_age seconds."""
        cutoff = time.time() - max_age
        self._posted_in_round = {
            k: v for k, v in self._posted_in_round.items() if v > cutoff
        }
        self._last_posted_in_round_eviction = time.time()

    def _maybe_evict_round_posts(self, interval: float = 60.0) -> None:
        """BF-236: Periodic eviction — runs at most once per interval seconds.

        Interval (60s) is half of max_age (120s) so stale entries are caught
        within one round of typical conversation flow. Shorter ratio than
        BF-198's 60s/600s because round-post records are transient (cleared
        on Captain repost) and the 120s max_age only needs to cover a
        long-tailed LLM handler followed by post.
        """
        if time.time() - self._last_posted_in_round_eviction >= interval:
            self._evict_stale_round_posts()

    # ------------------------------------------------------------------
    # AD-654a: Public wrappers for WardRoomPostPipeline cross-module calls
    # ------------------------------------------------------------------

    async def extract_recreation_commands(
        self, agent: Any, text: str, callsign: str,
    ) -> str:
        """Public wrapper for _extract_recreation_commands (AD-654a)."""
        return await self._extract_recreation_commands(agent, text, callsign)

    def update_cooldown(self, agent_id: str) -> None:
        """Record ward-room cooldown timestamp for *agent_id* (AD-654a)."""
        self._cooldowns[agent_id] = time.time()

    # ------------------------------------------------------------------
    # BF-200: Cap notification posting
    # ------------------------------------------------------------------

    async def _post_cap_notification(
        self, thread_id: str, agent_id: str, cap_name: str,
    ) -> None:
        """BF-200: Post a system notice when a response cap silences an agent."""
        if not self._ward_room:
            return
        # Deduplicate: only post once per (thread, cap_name)
        cap_key = (thread_id, cap_name)
        if cap_key in self._cap_notices_posted:
            return
        self._cap_notices_posted.add(cap_key)

        # Evict if set grows large
        if len(self._cap_notices_posted) > 500:
            self._cap_notices_posted.clear()

        callsign = ""
        if agent_id:
            # Try to get callsign from the agent registry
            try:
                agent = self._registry.get(agent_id)
                if agent:
                    callsign = getattr(agent, 'callsign', '') or agent_id[:8]
            except Exception:
                callsign = agent_id[:8]

        if cap_name == "thread_post_limit":
            max_posts = getattr(self._config.ward_room, 'max_thread_posts', 50)
            body = (
                f"[System] This thread has reached {max_posts} posts. "
                "To continue this discussion, start a new thread."
            )
        elif callsign:
            body = (
                f"[System] Thread response limit reached for {callsign}. "
                "To continue this discussion, start a new thread or DM."
            )
        else:
            body = (
                "[System] Thread response limit reached. "
                "To continue this discussion, start a new thread or DM."
            )
        try:
            await self._ward_room.create_post(
                thread_id=thread_id,
                author_id="system",
                body=body,
                author_callsign="System",
            )
        except Exception:
            logger.debug("BF-200: Failed to post cap notification", exc_info=True)

    async def _post_stop_notice(self, thread_id: str, agent_id: str, stopped: "StopRecord") -> None:
        """AD-1343: tell a thread once that an agent it addressed is stopped by the Captain."""
        if not self._ward_room:
            return
        notice_key = (thread_id, f"agent_stop:{stopped.stop_id}")
        if notice_key in self._cap_notices_posted:
            return
        self._cap_notices_posted.add(notice_key)
        agent = self._registry.get(agent_id)
        callsign = (getattr(agent, "callsign", "") if agent is not None else "") or agent_id[:8]
        try:
            await self._ward_room.create_post(
                thread_id=thread_id,
                author_id="system",
                body=f"[System] {stopped.notice(callsign)}",
                author_callsign="System",
                wakes_crew=False,  # BF-1131 (#2165 M1): it informs the thread; it is not a turn for the crew to answer
            )
        except Exception:
            logger.warning(
                "AD-1343: the stop notice for %s in thread %s was not posted", agent_id, thread_id[:8],
                exc_info=True,
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def populate_membership_cache(self) -> None:
        """AD-621: Build channel→agents membership cache from DB.

        Called once from finalize.py after startup subscriptions are set.
        Provides O(1) lookup for find_targets() without async DB queries.
        """
        try:
            self._channel_members = await self._ward_room.get_all_channel_members()
        except Exception:
            self._channel_members = {}

    def _get_channel_subscribers(self, channel_id: str) -> set[str]:
        """AD-621: Get agent IDs subscribed to a channel from cache."""
        return self._channel_members.get(channel_id, set())

    def get_cooldowns(self) -> dict[str, float]:
        """Return a copy of current agent cooldowns."""
        return dict(self._cooldowns)

    async def route_event_coalesced(self, event_type: str, data: dict[str, Any]) -> None:
        """AD-616: Coalesce rapid-fire post events per thread.

        Thread creation events and non-post events are routed immediately.
        Post events are delayed by coalesce_ms — if another post arrives for the
        same thread within the window, the timer resets. When it runs out, the
        latest post of each author is routed, one after another in the order
        of arrival (BF-1159).
        """
        # BF-602: Stop scheduling Ward Room routing once shutdown has begun — a
        # timer firing after the ward_room DB closes hits a dead connection.
        if self._stopping:
            return

        # Thread creation and non-post events: route immediately. BF-1131: so is a post that wakes nobody. route_event
        # ignores it, and below it would take the place of a waiting post of its own author ("system").
        if event_type != "ward_room_post_created" or self._coalesce_ms <= 0 or data.get("wakes_crew") is False:
            await self.route_event(event_type, data)
            return

        thread_id = data.get("thread_id", "")
        if not thread_id:
            await self.route_event(event_type, data)
            return

        # BF-1159 (#2165 M22): a post takes the place of a waiting post of its own author only, and goes to the end, so
        # the posts that wait stand in the order in which they arrived.
        waiting = self._coalesce_waiting.setdefault(thread_id, {})
        author = data.get("author_id", "")
        waiting.pop(author, None)
        waiting[author] = data

        # Cancel any pending timer for this thread
        existing = self._coalesce_timers.pop(thread_id, None)
        if existing:
            existing.cancel()

        # Schedule routing after the coalesce window
        loop = asyncio.get_running_loop()

        async def _fire(batch: dict[str, dict[str, Any]]) -> None:
            # BF-602: A coalesce timer can fire during shutdown after the
            # ward_room DB connection is closed. Guard + log-and-degrade so a
            # late post can't crash with "no active connection" as an
            # unretrieved task exception.
            if self._stopping:
                return
            # BF-1159: one after another. A member's routing writes the round count after its dispatch, so one that ran
            # beside the Captain's would overwrite his reset.
            for post in batch.values():
                try:
                    await self.route_event(event_type, post)
                except asyncio.CancelledError:
                    raise
                except Exception:  # BF-1159: the next author's post is still routed
                    logger.warning(
                        "BF-602: coalesced Ward Room routing for thread %s failed "
                        "(likely shutdown race); degrading",
                        thread_id,
                        exc_info=True,
                    )

        def _spawn_fire() -> None:
            # BF-602: Hold a reference to the task so its exception is retrieved
            # and it can be cancelled by stop(); drop the reference on done.
            if self._stopping:
                return
            # BF-1159: the window ends here, not at the task's first step. A post that arrives between the two starts a
            # window of its own, which this one must not take. A timer that is no longer the thread's takes nothing.
            if self._coalesce_timers.get(thread_id) is not handle:
                return
            del self._coalesce_timers[thread_id]
            batch = self._coalesce_waiting.pop(thread_id, {})
            task = asyncio.create_task(_fire(batch))
            self._coalesce_fire_tasks.add(task)
            task.add_done_callback(self._coalesce_fire_tasks.discard)

        handle = loop.call_later(
            self._coalesce_ms / 1000.0,
            _spawn_fire,
        )
        self._coalesce_timers[thread_id] = handle

    async def route_event(self, event_type: str, data: dict[str, Any]) -> None:
        """Route Ward Room events to relevant crew agents as intents.

        AD-407d: Supports both Captain->Agent and Agent->Agent routing
        with multi-layered loop prevention (depth cap, selective targeting,
        once-per-round, cooldown, [NO_RESPONSE]).
        """
        if not self._ward_room:
            return

        # BF-602: Suppress routing once shutdown has begun — the ward_room DB
        # connection may already be closed (get_thread/get_channel would raise
        # "no active connection").
        if self._stopping:
            return

        # BF-198: Periodic eviction of stale responded-thread records
        self._maybe_evict_stale_responses()
        self._maybe_evict_round_posts()  # BF-236

        # AD-416: Clean up tracking dicts when threads are pruned
        if event_type == "ward_room_pruned":
            pruned_ids = set(data.get("pruned_thread_ids", []))
            if pruned_ids:
                self.cleanup_tracking(pruned_ids)
            return

        # Only route new threads and new posts (not endorsements, mod actions)
        if event_type not in ("ward_room_thread_created", "ward_room_post_created"):
            return

        # BF-1131 (#2165 M1): a post marked as waking nobody notifies no agent and spends no agent round. Only the stop
        # notice is marked; any other post by "system" is routed as before.
        if data.get("wakes_crew") is False:
            return

        author_id = data.get("author_id", "")
        is_captain = (author_id == "captain")
        is_agent_post = not is_captain and author_id != ""

        thread_id = data.get("thread_id", "")

        # Captain posts reset the round counter (must happen before depth check)
        if is_captain and thread_id:
            self._thread_rounds[thread_id] = 0
            # Clear round participation tracking for this thread
            keys_to_clear = [k for k in self._round_participants
                             if k.startswith(f"{thread_id}:")]
            for k in keys_to_clear:
                del self._round_participants[k]
            # BF-236: Clear round-post records so agents can respond to
            # Captain follow-ups in the same thread.
            self._clear_round_posts_for_thread(thread_id)

        thread_read_at = time.time() if self._note_views else 0.0  # AD-1457: before either read of the thread
        # AD-1458 (#2316): before the thread is read, so that a post which lands meanwhile counts as newer.
        context_read_at = context_read_now(self._claim_currency)

        # --- Get channel info ---
        channel_id = data.get("channel_id", "")
        thread_detail = None
        if event_type == "ward_room_post_created":
            # Posts don't include channel_id — look up the thread
            if thread_id:
                thread_detail = await self._ward_room.get_thread(thread_id)
                if thread_detail and "thread" in thread_detail:
                    channel_id = thread_detail["thread"].get("channel_id", "")

        if not channel_id:
            return

        # AD-424: Determine thread mode
        thread_mode = data.get("thread_mode", "discuss")
        if thread_detail and "thread" in thread_detail:
            thread_mode = thread_detail["thread"].get("thread_mode", "discuss")

        # AD-424: INFORM threads — no agent notification at all
        if thread_mode == "inform":
            return

        # Find the channel to determine routing scope
        channel = await self._ward_room.get_channel(channel_id)
        if not channel:
            return

        # --- Layer 1: Thread depth tracking ---
        # BF-156: DM channels bypass thread depth cap — private conversations
        # should not be artificially truncated.
        max_rounds = getattr(self._config.ward_room, 'max_agent_rounds', 3)
        if is_agent_post and thread_id and channel.channel_type != "dm":
            current_round = self._thread_rounds.get(thread_id, 0)
            if current_round >= max_rounds:
                logger.debug(
                    "Ward Room: thread %s hit agent round limit (%d), silencing",
                    thread_id[:8], max_rounds,
                )
                # BF-200: Notify thread that cap was hit
                await self._post_cap_notification(thread_id, "", "agent_round_limit")
                return

        # --- Layer 2: Selective targeting ---
        if is_captain:
            target_agent_ids = self.find_targets(
                channel=channel,
                author_id=author_id,
                mentions=data.get("mentions", []),
                thread_mode=thread_mode,
            )
        else:
            target_agent_ids = self.find_targets_for_agent(
                channel=channel,
                author_id=author_id,
                mentions=data.get("mentions", []),
            )

        if not target_agent_ids:
            return

        # AD-424: the responder cap of a DISCUSS thread. BF-1072 (#2143 C2): _route_to_agents counts it on the
        # notices that pass its filters, so a filtered target leaves no slot empty.
        thread_max_responders = data.get("max_responders", 0)
        if thread_detail and "thread" in thread_detail:
            thread_max_responders = thread_detail["thread"].get("max_responders", 0)
        responder_cap = thread_max_responders if thread_mode == "discuss" and thread_max_responders > 0 else 0

        # AD-623: DM convergence gate — thread-level check (before per-agent loop)
        if channel and channel.channel_type == "dm" and thread_id:
            try:
                convergence = await self._ward_room.check_dm_convergence(thread_id)
                if convergence and convergence.get("converged"):
                    logger.info(
                        "AD-623: DM thread %s converged (sim=%.3f, exchanges=%d)",
                        thread_id[:8],
                        convergence["similarity"],
                        convergence["exchange_count"],
                    )
                    self._event_emitter(
                        "dm_convergence_detected",
                        {
                            "thread_id": thread_id,
                            "channel_id": channel.id if channel else "",
                            "similarity": convergence["similarity"],
                            "exchange_count": convergence["exchange_count"],
                        },
                    )
                    # BF-200: Notify DM thread that convergence ended it
                    await self._post_cap_notification(thread_id, "", "dm_convergence")
                    return  # Thread is done — no more routing
            except Exception:
                logger.debug("AD-623: convergence gate check failed", exc_info=True)

        # --- Build thread context ---
        title = data.get("title", "")
        thread_context = ""
        view: ViewNote | None = None
        if thread_id:
            if not thread_detail:
                thread_detail = await self._ward_room.get_thread(thread_id)
            if thread_detail:
                thread_obj = thread_detail.get("thread", {})
                posts = thread_detail.get("posts", [])
                title = title or (thread_obj.get("title", "") if isinstance(thread_obj, dict) else getattr(thread_obj, "title", ""))
                body = thread_obj.get("body", "") if isinstance(thread_obj, dict) else getattr(thread_obj, "body", "")
                thread_context = f"Thread: {title}\n{body}"
                # BF-1020 S4 (#1931): every reply, a reply made to a post included, oldest first. The last
                # _CONTEXT_REPLIES are shown, after one line that counts the replies before them.
                from probos.ward_room.cut_notice import earlier_replies_notice  # at use, as cognitive_agent.py imports it

                replies = _replies_in_order(posts)
                recent_posts = replies[-_CONTEXT_REPLIES:]
                stored = thread_detail.get("total_post_count")
                total = stored if type(stored) is int and stored >= len(replies) else len(replies)
                if self._note_views:  # AD-1457: the opening and these replies are shown; each stored reply is counted
                    view = ViewNote(
                        shown=1 + len(recent_posts),
                        left_out=total - len(recent_posts),
                        read_at=thread_read_at,
                        at_limit=False if type(stored) is int else None,
                        label=items_label([thread_id, *(  # AD-1459: the opening and the replies that are shown
                            post.get("id") if isinstance(post, dict) else getattr(post, "id", None)
                            for post in recent_posts
                        )]),
                    )
                notice = earlier_replies_notice(len(recent_posts), total)
                if notice:
                    thread_context += "\n" + notice
                    # Logged while the context is built, before BF-201's cap and the recipient checks: it says what
                    # the context holds, not that anyone received it.
                    logger.info(
                        "BF-1020 S4: notification context for thread %s prepared with the last %d of %d replies",
                        thread_id[:8], len(recent_posts), total,
                    )
                for p in recent_posts:
                    p_id = p.get("id", "") if isinstance(p, dict) else getattr(p, "id", "")
                    p_callsign = p.get("author_callsign", "") if isinstance(p, dict) else getattr(p, "author_callsign", "")
                    p_body = p.get("body", "") if isinstance(p, dict) else getattr(p, "body", "")
                    # AD-629: Include post ID so agents can construct [ENDORSE post_id UP/DOWN]
                    _id_prefix = f"[{p_id[:8]}] " if p_id else ""
                    thread_context += f"\n{_id_prefix}{p_callsign}: {p_body}"

        # --- Send intents to target agents ---

        # Layer 4: Use longer cooldown for agent-triggered responses
        agent_cooldown = getattr(self._config.ward_room, 'agent_cooldown_seconds', 45)
        cooldown = agent_cooldown if is_agent_post else self._WARD_ROOM_COOLDOWN_SECONDS

        # Layer 3: Per-thread round participation
        current_round = self._thread_rounds.get(thread_id, 0)
        round_key = f"{thread_id}:{current_round}"
        round_participants = self._round_participants.setdefault(round_key, set())

        # BF-173: Enforce max_agent_rounds — stop notifying after N agent-only rounds
        max_rounds = getattr(self._config.ward_room, 'max_agent_rounds', 3)
        if is_agent_post and current_round >= max_rounds:
            logger.debug(
                "BF-173: Thread %s hit max agent rounds (%d/%d), suppressing notifications",
                thread_id[:8], current_round, max_rounds,
            )
            return

        # BF-188: Agent-reply routing waits for Captain delivery to complete
        if is_agent_post:
            try:
                await asyncio.wait_for(self._captain_delivery_done.wait(), timeout=120.0)
            except asyncio.TimeoutError:
                logger.warning("BF-188: Timed out waiting for Captain delivery, proceeding")

        # BF-157: Track which agents were explicitly @mentioned
        mentioned_agent_ids: set[str] = set()
        mentions = data.get("mentions", [])
        if mentions and self._callsign_registry:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved.get("agent_id"):
                    mentioned_agent_ids.add(resolved["agent_id"])

        # BF-188: Signal Captain delivery in progress
        if is_captain:
            self._captain_delivery_done.clear()

        try:
            await self._route_to_agents(
                target_agent_ids, is_captain, is_agent_post,
                mentioned_agent_ids, channel, thread_id, channel_id,
                event_type, title, author_id, data, thread_context,
                cooldown, current_round, round_participants, thread_detail,
                context_read_at=context_read_at,
                responder_cap=responder_cap, view=view,
            )
        finally:
            # BF-188: Signal Captain delivery complete (even on error)
            if is_captain:
                self._captain_delivery_done.set()

    async def _route_to_agents(
        self,
        target_agent_ids, is_captain, is_agent_post,
        mentioned_agent_ids, channel, thread_id, channel_id,
        event_type, title, author_id, data, thread_context,
        cooldown, current_round, round_participants, thread_detail=None,
        context_read_at: float | None = None,
        *, responder_cap: int = 0, view: ViewNote | None = None,
    ):
        """Route intents to target agents — extracted for BF-188 try/finally.

        BF-193: Three-phase structure — pre-filter, dispatch, process.
        Captain messages dispatch concurrently; non-Captain sequential.

        BF-1072 (#2143 C2): a ``responder_cap`` above 0 (AD-424's cap of a discuss thread) ends Phase 1 once that many
        notices have passed the filters; the targets after that point are not visited. 0 is no cap.
        """
        from probos.types import IntentMessage
        now = time.time()

        # ---------------------------------------------------------------
        # BF-201: Total thread post cap (replaces per-agent and department gate)
        # DM channels use dm_exchange_limit only, not the thread post cap.
        # ---------------------------------------------------------------
        if channel and channel.channel_type != "dm":
            max_posts = getattr(self._config.ward_room, 'max_thread_posts', 50)
            if thread_detail:
                post_count = len(thread_detail.get("posts", []))
                if post_count >= max_posts:
                    await self._post_cap_notification(thread_id, "", "thread_post_limit")
                    return  # Stop routing entirely — thread is full

        # ---------------------------------------------------------------
        # Phase 1: Pre-filter eligible agents and build intents
        # ---------------------------------------------------------------
        eligible: list[tuple[str, IntentMessage]] = []
        # AD-1393 S1b (#1973): the post that set this routing off, carried to each notice as ``trigger_post_id`` ("" for
        # a new thread, whose id is the trigger). Not as ``post_id``: the agent's reply reads that key as the post it
        # nests under (ward_room_pipeline.py), and nesting does not change here.
        trigger_post_id = data.get("post_id") or ""

        for agent_id in target_agent_ids:
            # BF-156/157: @mentioned agents and DM recipients bypass cooldown/caps.
            is_direct_target = (
                agent_id in mentioned_agent_ids
                or (channel and channel.channel_type == "dm")
            )

            # AD-1343: a stopped agent is not notified; a thread that addressed it is told once.
            stopped = active_stop(self._agent_stops, agent_id, SEAM_WARD_ROOM)
            # AD-1346 M3c: the shadow decision beside the check, with what the check did; it blocks nothing.
            shadow_at(self._admission, presented_id=agent_id, work_kind="ward_room_notice", seam=SEAM_WARD_ROOM, origin="captain" if is_captain else "agent" if is_agent_post else "system", origin_id=author_id, refused=stopped is not None)
            if stopped is not None:
                if is_direct_target:
                    await self._post_stop_notice(thread_id, agent_id, stopped)
                continue

            # AD-614: DM thread exchange limit
            if channel and channel.channel_type == "dm":
                try:
                    dm_limit = getattr(
                        self._config.ward_room, 'dm_exchange_limit', 6
                    )
                    agent_post_count = await self._ward_room.count_posts_by_author(
                        thread_id, agent_id
                    )
                    if agent_post_count >= dm_limit:
                        logger.debug(
                            "AD-614: %s hit DM exchange limit (%d/%d) in thread %s",
                            agent_id[:12], agent_post_count, dm_limit, thread_id[:8],
                        )
                        # BF-200: Notify thread that cap was hit
                        await self._post_cap_notification(thread_id, agent_id, "dm_exchange_limit")
                        continue
                except Exception:
                    logger.debug("AD-614: exchange limit check failed", exc_info=True)

            # Layer 4: Per-agent cooldown
            if not is_direct_target:
                last_response = self._cooldowns.get(agent_id, 0)
                if now - last_response < cooldown:
                    continue

            # Layer 3: Agent already responded in this round of this thread
            if not is_direct_target and is_agent_post and agent_id in round_participants:
                continue

            # BF-236: Semantic dispatch dedup — skip agent if it already posted
            # in the current round of this thread. Recorded by pipeline after
            # create_post. Cleared on Captain repost. Separate from BF-198's
            # _responded_threads (proactive-loop dedup, 600s window). NOT gated
            # on is_agent_post — duplicates occur on Captain-authored threads too.
            # Explicit dispatch (@mention, DM) bypasses — same as cooldown/round gates.
            if not is_direct_target and self.has_posted_in_round(agent_id, thread_id):
                logger.debug(
                    "BF-236: %s already posted in round for thread %s, skipping",
                    agent_id[:12], thread_id[:8],
                )
                continue

            intent = IntentMessage(
                intent="ward_room_notification",
                params={
                    "event_type": event_type,
                    "thread_id": thread_id,
                    "channel_id": channel_id,
                    "channel_name": channel.name,
                    "title": title,
                    "author_id": author_id,
                    "author_callsign": data.get("author_callsign", ""),
                    "was_mentioned": agent_id in mentioned_agent_ids,
                    "is_captain": is_captain,  # AD-654b: For Priority.classify()
                    "is_dm_channel": getattr(channel, 'channel_type', '') == "dm",
                    "trigger_post_id": trigger_post_id,  # AD-1393 S1b (#1973)
                    **({} if view is None else view.as_param()),  # AD-1457
                },
                context=thread_context,
                target_agent_id=agent_id,
                # BF-193: Captain messages get extended TTL to survive chain
                # slot contention when agents are busy with DM/proactive chains.
                ttl_seconds=120.0 if is_captain else 30.0,
            )
            # AD-1393 S3a (#1973): the shadow attention policy's decision on this notice; it awaits nothing and its
            # result is not read, so the notice below is the same with the shadow on or off.
            observe_attention(self._attention_shadow, intent, seam=ATTENTION_SEAM_WARD_ROOM)
            # AD-1458 (#2316): kept beside the notice and not in it, so no prompt and no kept decision can see it.
            note_context_read(self._claim_currency, intent.id, context_read_at)
            eligible.append((agent_id, intent))
            # BF-1072 (#2143 C2): the cap counts these notices, so a target the filters above skip takes no slot.
            if responder_cap > 0 and len(eligible) >= responder_cap:
                break

        if not eligible:
            return

        # ---------------------------------------------------------------
        # Phase 2: Dispatch — async fire-and-forget via JetStream (AD-654a)
        # ---------------------------------------------------------------
        # Agents receive notifications via durable JetStream consumers and
        # post their own responses via WardRoomPostPipeline. The router's
        # job ends at dispatch — no result collection needed.
        dispatched = 0
        for index, (agent_id, intent) in enumerate(eligible):
            try:
                # BF-771: opt in to the raise so a denied recipient is not
                # counted as dispatched, which would inflate the round counter.
                admission = await self._intent_bus.dispatch_async(
                    intent, raise_on_denial=True
                )
            except IntentAuthorizationDenied as exc:
                # BF-771: per recipient. A denial used to propagate out of the
                # loop, so refusing ONE agent silently cancelled the dispatch to
                # every agent after it in the list -- a policy about one crew
                # member becoming an outage for the rest of the room.
                logger.info(
                    "BF-771: ward room dispatch to %s denied by '%s'; "
                    "continuing with the remaining %d recipient(s)",
                    agent_id[:12], exc.reason, len(eligible) - index - 1,
                )
            else:
                # BF-815: a denial was already excluded above, but the bus also
                # drops silently on a closed bus, a missing handler and the
                # pending-task cap. Those counted as dispatched too -- the same
                # round-counter inflation BF-771 fixed for denials. Admission is
                # not the same as the call returning.
                if admission is not None and not admission.admitted:
                    logger.warning(
                        "BF-815: ward room dispatch to %s was not admitted "
                        "(%s); not counted toward the round",
                        agent_id[:12], admission.reason,
                    )
                else:
                    dispatched += 1
                    if self._read_shadow is not None:  # AD-1438 (#2311)
                        self._read_shadow.note_pushed(agent_id, _notice_post_ids(thread_id, thread_detail))

        # ---------------------------------------------------------------
        # Phase 3: Removed (AD-654a)
        # ---------------------------------------------------------------
        # Agents now process responses and post via WardRoomPostPipeline.
        # Router dispatch is complete. Round tracking for agent-to-agent
        # loop prevention remains in route_event_coalesced eligibility checks.

        # AD-654a: Round tracking for agent-to-agent loop prevention.
        # In async dispatch, we don't know exactly when agents respond.
        # Increment the round counter on agent-authored events ONLY when
        # at least one agent was dispatched to (otherwise round counter
        # inflates on events where all agents are filtered out).
        #
        # BF-771: keyed on DISPATCHED, not on `eligible`. Once a denial stopped
        # propagating out of the loop, an all-denied batch still looked like a
        # round, so the budget drained and the thread went quiet with zero
        # deliveries -- eligibility is not delivery.
        if is_agent_post and dispatched:
            self._thread_rounds[thread_id] = current_round + 1

    async def _extract_recreation_commands(
        self,
        agent: Any,
        text: str,
        callsign: str,
    ) -> str:
        """BF-123: Extract CHALLENGE/MOVE tags from Ward Room response text.

        The Ward Room router response path only extracted endorsements and DMs.
        CHALLENGE/MOVE tags were posted as raw text because this path bypasses
        ``_extract_and_execute_actions()`` in proactive.py.
        """
        rt = getattr(self._proactive_loop, '_runtime', None) if self._proactive_loop else None
        if not rt:
            return text

        # BF-120: Strip markdown formatting that wraps structured tags
        text = re.sub(r'[`*]{1,3}\[', '[', text)
        text = re.sub(r'\][`*]{1,3}', ']', text)

        # --- Rank gate (same as proactive.py) ---
        from probos.crew_profile import Rank
        agent_trust = self._trust_network.get_score(agent.id) if self._trust_network else 0.5
        rank = Rank.from_trust(agent_trust)
        rec_min_rank_str = "ensign"
        if hasattr(self._config, 'communications'):
            rec_min_rank_str = self._config.communications.recreation_min_rank
        rec_min_rank = Rank[rec_min_rank_str.upper()] if rec_min_rank_str.upper() in Rank.__members__ else Rank.ENSIGN
        _RANK_ORDER = [Rank.ENSIGN, Rank.LIEUTENANT, Rank.COMMANDER, Rank.SENIOR]
        if _RANK_ORDER.index(rank) < _RANK_ORDER.index(rec_min_rank):
            return text  # Below minimum rank — don't parse recreation commands

        rec_svc = getattr(rt, 'recreation_service', None)
        if not rec_svc:
            return text

        # --- CHALLENGE ---
        from probos.callsign_grammar import CHALLENGE_TAG_PATTERN as challenge_pattern  # BF-1073 (#2143 F12)
        for match in re.finditer(challenge_pattern, text):
            target_callsign = match.group(1)
            game_type = match.group(2)
            try:
                target_agent = None
                if self._callsign_registry:
                    target_agent = self._callsign_registry.resolve(target_callsign)
                if not target_agent:
                    logger.debug("BF-123: Target callsign %s not found", target_callsign)
                    continue
                # Create Recreation channel thread
                rec_ch = None
                if self._ward_room:
                    rec_ch = await self._ward_room.get_channel_by_name("Recreation")
                thread_id = ""
                if rec_ch and self._ward_room:
                    thread = await self._ward_room.create_thread(
                        channel_id=rec_ch.id,
                        author_id=agent.id,
                        title=f"[Challenge] {callsign} challenges {target_callsign} to {game_type}!",
                        body=f"{callsign} has challenged {target_callsign} to a game of {game_type}! Reply to accept.",
                        author_callsign=callsign,
                    )
                    thread_id = thread.id if thread else ""
                game_info = await rec_svc.create_game(
                    game_type=game_type,
                    challenger=callsign,
                    opponent=target_callsign,
                    thread_id=thread_id,
                )
                logger.info("BF-123: %s challenged %s to %s (game %s)",
                            callsign, target_callsign, game_type, game_info["game_id"])
                # AD-573: Register game engagement in working memory
                try:
                    wm = getattr(agent, 'working_memory', None)
                    if wm:
                        from probos.cognitive.agent_working_memory import ActiveEngagement
                        wm.add_engagement(ActiveEngagement(
                            engagement_type="game",
                            engagement_id=game_info["game_id"],
                            summary=f"Playing {game_type} against {target_callsign}",
                            state={
                                "game_type": game_type,
                                "opponent": target_callsign,
                            },
                        ))
                except Exception:
                    logger.debug("BF-123: Working memory game engagement failed", exc_info=True)
            except Exception as e:
                logger.warning("BF-123: CHALLENGE failed for %s: %s", callsign, e)
        text = re.sub(challenge_pattern, '', text).strip()

        # --- MOVE ---
        move_pattern = r'\[MOVE\s+(\S+)\]'
        for match in re.finditer(move_pattern, text):
            position = match.group(1)
            try:
                player_game = rec_svc.get_game_by_player(callsign)
                if player_game and player_game.get("state", {}).get("current_player") == callsign:
                    game_info = await rec_svc.make_move(
                        game_id=player_game["game_id"],
                        player=callsign,
                        move=position,
                    )
                    # Post board update to Recreation channel
                    if self._ward_room and player_game.get("thread_id"):
                        board = rec_svc.render_board(player_game["game_id"]) if not game_info.get("result") else ""
                        result = game_info.get("result")
                        if result:
                            status = result.get("status", "")
                            winner = result.get("winner", "")
                            body = f"Game over! {'Winner: ' + winner if winner else 'Draw!'}"
                        else:
                            _next = game_info['state']['current_player']
                            # BF-212: @mention next player so they receive the notification
                            body = f"```\n{board}\n```\nYour move, @{_next}"
                        try:
                            await self._ward_room.create_post(
                                thread_id=player_game["thread_id"],
                                author_id=agent.id,
                                body=body,
                                author_callsign=callsign,
                            )
                        except Exception:
                            logger.debug("BF-123: Board update post failed", exc_info=True)
                    # BF-125: Game-over WM cleanup handled by GAME_COMPLETED subscriber.
                else:
                    logger.debug("BF-123: No active game for %s", callsign)
            except Exception as e:
                logger.warning("BF-123: MOVE failed for %s: %s", callsign, e)
        text = re.sub(move_pattern, '', text).strip()

        return text

    def find_targets(
        self,
        channel: Any,
        author_id: str,
        mentions: list[str] | None = None,
        thread_mode: str = "discuss",
    ) -> list[str]:
        """Determine which crew agents should be notified about a Ward Room event."""
        target_ids: list[str] = []

        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                # BF-1072 (#2143 C3): one target per agent, however often or in whatever case it is named.
                if (resolved and resolved["agent_id"] and resolved["agent_id"] != author_id
                        and resolved["agent_id"] not in target_ids):
                    target_ids.append(resolved["agent_id"])

        # BF-016a: If Captain @mentions specific agents, only target those.
        if mentions and target_ids:
            return target_ids

        # 2. Route based on channel type (ambient — no @mentions)
        if channel.channel_type == "ship":
            # Ship-wide channel: notify all crew agents
            for agent in self._registry.all():
                if (agent.is_alive
                        and agent.id != author_id
                        and agent.id not in target_ids
                        and hasattr(agent, 'handle_intent')
                        and is_crew_agent(agent, self._ontology)):
                    # AD-357: Earned Agency trust-tier gating
                    effective_same_dept = (thread_mode == "discuss")
                    if self._config.earned_agency.enabled:
                        from probos.earned_agency import can_respond_ambient
                        from probos.crew_profile import Rank
                        _agent_rank = Rank.from_trust(self._trust_network.get_score(agent.id))
                        if not can_respond_ambient(_agent_rank, is_captain_post=True,
                                                   same_department=effective_same_dept):
                            continue
                    target_ids.append(agent.id)

        elif channel.channel_type == "department" and channel.department:
            # AD-621: Department channel — notify all subscribed agents.
            # Subscription is the gate (set at startup by communication.py).
            # Home-department agents AND cross-department subscribers both receive.
            from probos.cognitive.standing_orders import get_department
            _subscribed_ids = self._get_channel_subscribers(channel.id)
            for agent in self._registry.all():
                if (agent.is_alive
                        and agent.id != author_id
                        and agent.id not in target_ids
                        and hasattr(agent, 'handle_intent')
                        and is_crew_agent(agent, self._ontology)
                        and agent.id in _subscribed_ids):
                    # AD-357: Earned Agency trust-tier gating
                    # Cross-department subscribers get same_department=False
                    # (higher response threshold — observe more, respond selectively).
                    _home_dept = ((self._ontology.get_agent_department(agent.agent_type) if self._ontology else None)
                                  or get_department(agent.agent_type))
                    _same_dept = (_home_dept == channel.department)
                    if self._config.earned_agency.enabled:
                        from probos.earned_agency import can_respond_ambient
                        from probos.crew_profile import Rank
                        _agent_rank = Rank.from_trust(self._trust_network.get_score(agent.id))
                        if not can_respond_ambient(_agent_rank, is_captain_post=True,
                                                   same_department=_same_dept):
                            continue
                    target_ids.append(agent.id)

        elif channel.channel_type == "dm":
            # AD-574: DM channel — notify the other participant (no EA gating)
            for agent in self._registry.all():
                if (agent.is_alive
                        and agent.id != author_id
                        and agent.id not in target_ids
                        and hasattr(agent, 'handle_intent')
                        and is_crew_agent(agent, self._ontology)
                        and agent.id[:8] in channel.name):
                    target_ids.append(agent.id)

        return target_ids

    def find_targets_for_agent(
        self,
        channel: Any,
        author_id: str,
        mentions: list[str] | None = None,
    ) -> list[str]:
        """Determine targets for agent-authored posts (narrower than Captain posts).

        AD-407d: Agent posts only notify:
        1. @mentioned agents (always)
        2. DM channel: the other participant
        3. Department peers (if in a department channel)
        4. Never ship-wide broadcast for agent-to-agent
        """
        target_ids: list[str] = []

        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                # BF-1072 (#2143 C3): one target per agent, however often or in whatever case it is named.
                if (resolved and resolved["agent_id"] and resolved["agent_id"] != author_id
                        and resolved["agent_id"] not in target_ids):
                    target_ids.append(resolved["agent_id"])

        # 2. DM channel: notify the other participant
        if channel.channel_type == "dm":
            # Find the other agent in this DM channel by checking all agents
            for agent in self._registry.all():
                if (agent.id != author_id
                        and agent.is_alive
                        and hasattr(agent, 'handle_intent')
                        and is_crew_agent(agent, self._ontology)):
                    # Check if this agent's ID prefix appears in the DM channel name
                    if agent.id[:8] in channel.name:
                        if agent.id not in target_ids:
                            target_ids.append(agent.id)
                        break
            return target_ids

        # 3. Department channel: notify subscribed peers
        if channel.channel_type == "department" and channel.department:
            from probos.cognitive.standing_orders import get_department
            _subscribed_ids = self._get_channel_subscribers(channel.id)
            for agent in self._registry.all():
                if (agent.is_alive
                        and agent.id != author_id
                        and agent.id not in target_ids
                        and hasattr(agent, 'handle_intent')
                        and is_crew_agent(agent, self._ontology)
                        and agent.id in _subscribed_ids):
                    # AD-357: Earned Agency trust-tier gating
                    _home_dept = ((self._ontology.get_agent_department(agent.agent_type) if self._ontology else None)
                                  or get_department(agent.agent_type))
                    _same_dept = (_home_dept == channel.department)
                    if self._config.earned_agency.enabled:
                        from probos.earned_agency import can_respond_ambient
                        from probos.crew_profile import Rank
                        _agent_rank = Rank.from_trust(self._trust_network.get_score(agent.id))
                        if not can_respond_ambient(_agent_rank, is_captain_post=False,
                                                   same_department=_same_dept):
                            continue
                    target_ids.append(agent.id)

        return target_ids

    async def handle_propose_improvement(
        self, intent: Any, agent: Any,
    ) -> dict[str, Any]:
        """AD-412: Handle a crew improvement proposal — post to #Improvement Proposals."""
        if not self._ward_room:
            return {"success": False, "error": "Ward Room not available"}

        params = intent.params if hasattr(intent, "params") else intent.get("params", {})
        title = params.get("title", "Untitled Proposal")
        rationale = params.get("rationale", "")
        affected_systems = params.get("affected_systems", [])
        priority = params.get("priority_suggestion", "medium")

        # Validate required fields
        if not rationale:
            return {"success": False, "error": "Proposal requires a rationale"}

        # Find #Improvement Proposals channel
        proposals_ch = await self._ward_room.get_channel_by_name("Improvement Proposals")

        if not proposals_ch:
            return {"success": False, "error": "Improvement Proposals channel not found"}

        # BF-934: the extraction now runs on every cycle's output, so an agent that repeats a proposal repeats its title: the proposal it
        # filed stays the one proposal (same author, same title, case and spacing aside, among the channel's threads).
        author_id = agent.id if hasattr(agent, "id") else "unknown"
        wanted = " ".join(f"[Proposal] {title}".split()).casefold()
        for filed in await self._ward_room.list_threads(proposals_ch.id, limit=100):
            if filed.author_id == author_id and " ".join(filed.title.split()).casefold() == wanted:
                return {"success": False, "error": "Proposal already filed", "duplicate_of": filed.id}

        # Get callsign for attribution
        callsign = ""
        if self._callsign_registry:
            callsign = self._callsign_registry.get_callsign(
                getattr(agent, "agent_type", "unknown")
            )

        # Format structured proposal body
        systems_str = ", ".join(affected_systems) if affected_systems else "Not specified"
        body = (
            f"**Proposed by:** {callsign or getattr(agent, 'agent_type', 'unknown')}\n"
            f"**Priority:** {priority}\n"
            f"**Affected Systems:** {systems_str}\n\n"
            f"**Rationale:**\n{rationale}"
        )

        # Create thread in proposals channel (DISCUSS mode)
        thread = await self._ward_room.create_thread(
            channel_id=proposals_ch.id,
            author_id=author_id,
            title=f"[Proposal] {title}",
            body=body,
            author_callsign=callsign,
            thread_mode="discuss",
        )

        return {
            "success": True,
            "thread_id": thread.id,
            "channel": "Improvement Proposals",
            "title": title,
        }

    def extract_endorsements(self, text: str) -> tuple[str, list[dict[str, str]]]:
        """Extract [ENDORSE post_id UP/DOWN] blocks from agent response text.

        Returns (cleaned_text, endorsements_list).
        """
        endorsements: list[dict[str, str]] = []
        pattern = re.compile(r'\[ENDORSE\s+(\S+)\s+(UP|DOWN)\]', re.IGNORECASE)
        for match in pattern.finditer(text):
            endorsements.append({
                "post_id": match.group(1),
                "direction": match.group(2).lower(),
            })
        cleaned = pattern.sub('', text).strip()
        return cleaned, endorsements

    async def process_endorsements(
        self, endorsements: list[dict[str, str]], agent_id: str,
    ) -> None:
        """AD-426: Execute endorsement decisions and emit trust signals."""
        if not self._ward_room:
            return

        for e in endorsements:
            post_id = e["post_id"]
            direction = e["direction"]  # "up" or "down"
            try:
                result = await self._ward_room.endorse(
                    target_id=post_id,
                    target_type="post",
                    voter_id=agent_id,
                    direction=direction,
                )
                net_score = result.get("net_score", 0)

                # BF-934: a vote the Ward Room already held is not a new endorsement and earns its author nothing again. The proactive
                # extraction now runs on every cycle's output, however often the same output repeats.
                if not result["changed"]:
                    logger.debug("BF-934: Endorsement of %s by %s is the vote already held; no trust signal", post_id, agent_id)
                    continue

                # AD-426 Pillar 3: Bridge endorsement to trust signal
                post_detail = await self._ward_room.get_post(post_id)
                if post_detail and self._trust_network:
                    author_id = post_detail.get("author_id", "")
                    if author_id and author_id != "captain":
                        success = (direction == "up")
                        try:
                            self._trust_network.record_outcome(
                                agent_id=author_id,
                                success=success,
                                weight=0.05,  # Light signal — social endorsement
                                intent_type="ward_room_endorsement",
                                source="ward_room_endorsement",
                                verifier_id=agent_id,
                            )
                        except RuntimeError as exc:
                            if str(exc) != "trust_write_in_progress":
                                raise
                            logger.warning(
                                "AD-1130: Ward Room endorsement trust signal "
                                "skipped for author=%s voter=%s because a durable "
                                "trust write is in progress; the endorsement "
                                "remains committed",
                                author_id,
                                agent_id,
                            )
                        else:
                            logger.debug(
                                "AD-426: Trust signal for %s from endorsement by %s (%s, net=%d)",
                                author_id, agent_id, direction, net_score,
                            )
            except ValueError as exc:
                # Self-endorsement, post not found, etc.
                logger.debug("AD-426: Endorsement skipped for %s: %s", post_id, exc)
            except Exception:
                logger.debug("AD-426: Endorsement failed for %s", post_id, exc_info=True)

    async def deliver_bridge_alert(self, alert: Any) -> bool:
        """Post a Bridge Alert to the Ward Room and optionally notify the Captain.

        BF-1009: True when the alert counts as posted and False when it does not. BF-1017 S3 (#1909):
        ``post_bridge_alert`` returns a thread id, the empty string or None; this method keeps the bool that
        ``BridgeAlertDelivery`` and the other callers read.
        """
        return await self.post_bridge_alert(alert) is not None

    async def post_bridge_alert(self, alert: Any) -> str | None:
        """Post a Bridge Alert to the Ward Room, optionally notify the Captain, and return a thread id or None.

        BF-1009: None when the alert is not counted as posted (no Ward Room, no suitable channel, a failed post).
        A failed Captain notification or audit row after the post is logged and leaves the return value as it was.
        A channel lookup that raises propagates. #1969 F1: ``ThreadManager.create_thread`` returns once its commit
        completed, whatever its steps after the commit do, so a return counts as posted and an ``Exception`` counts
        as not posted. A statement or commit of the store that raises after its INSERT can leave the thread pending on
        the Ward Room's shared connection, where a later commit stores it; a retry of the alert then posts it a second
        time (BF-1009's rule: an outcome that is not known is reported as not posted).
        "Raises" and "failed" mean an ``Exception`` here; the handlers catch no ``CancelledError``.

        BF-1017 S3 (#1909): an alert with a ``thread_id`` is an update, and ``_post_bridge_alert_update`` is called
        with that id. When the thread refuses the post, ``create_thread`` is called for the update, and its outcome
        is returned as for a new alert. The id returned is the update's thread or the ``id`` that ``create_thread``
        returned. A ``create_thread`` return without an ``id`` attribute, with one that is not a non-empty string, or
        whose ``id`` read raises an ``Exception`` (#2089 A7), is logged at WARNING and counts as posted: the
        notification step and the audit row follow, and the empty string is returned, which ``deliver_bridge_alert``
        reports as True and which names no thread.
        """
        from probos.bridge_alerts import AlertSeverity

        if not self._ward_room:
            return None

        # Determine target channel
        if alert.severity == AlertSeverity.INFO and alert.department:
            channel = await self._ward_room.get_channel_by_department(alert.department)
        else:
            channel = await self._ward_room.get_channel_by_type("ship")

        if not channel:
            logger.warning("Bridge alert: no suitable channel for %s", alert.alert_type)
            return None

        # Post as Ship's Computer
        title = f"[{alert.severity.value.upper()}] {alert.title}"
        thread_id: str | None = None
        if alert.thread_id:  # BF-1017 S3: an update is tried in its advisory's thread first
            outcome = await self._post_bridge_alert_update(alert.thread_id, alert.detail)
            if outcome == "failed":
                return None
            if outcome == "posted":
                thread_id = alert.thread_id
        if thread_id is None:
            try:
                thread = await self._ward_room.create_thread(
                    channel_id=channel.id,
                    author_id="captain",
                    title=title,
                    body=alert.detail,
                    author_callsign="Ship's Computer",
                    thread_mode="inform",
                )
            except Exception as e:  # #1969 F1: create_thread raises only when its commit did not complete
                logger.warning("Bridge alert WR post failed: %s", e)
                return None
            else:
                try:  # BF-1017 S3 r1 and #2089 A7: an injected Ward Room may return no thread, or an unreadable id
                    thread_id = getattr(thread, "id", None)
                except Exception:
                    logger.debug(
                        "Bridge alert %s: the created thread's id read raised", alert.alert_type, exc_info=True
                    )
                    thread_id = None
                if not isinstance(thread_id, str) or not thread_id:
                    logger.warning(
                        "Bridge alert %s: create_thread returned no readable thread id; counted as posted",
                        alert.alert_type,
                    )
                    thread_id = ""

        # Captain notification for advisory/alert severity
        if alert.severity in (AlertSeverity.ADVISORY, AlertSeverity.ALERT):
            if self._notify_fn:
                notif_type = "action_required" if alert.severity == AlertSeverity.ALERT else "info"
                try:
                    self._notify_fn(
                        agent_id=alert.related_agent_id or "system",
                        title=alert.title,
                        detail=alert.detail,
                        notification_type=notif_type,
                    )
                except Exception:  # BF-1009: log and degrade; the thread is posted, and False would post it twice
                    logger.warning(
                        "Bridge alert %s: the Captain notification failed after the post", alert.alert_type, exc_info=True
                    )

        try:
            await self._event_log.log(
                category="bridge_alert",
                event=alert.alert_type,
                detail=f"severity={alert.severity.value} {alert.title}",
            )
        except Exception:  # BF-1009: the thread is posted; raising writes no row either, and a retry would post twice
            logger.error("Bridge alert %s: posted, but its audit row was not written", alert.alert_type, exc_info=True)
        return thread_id

    async def _post_bridge_alert_update(self, thread_id: str, body: str) -> Literal["posted", "refused", "failed"]:
        """BF-1017 S3 (#1909): post an alert's update into its thread as the Ship's Computer.

        ``MessageStore.create_post`` checks its refusals before its INSERT and raises ``ValueError`` for them (no Ward
        Room, a missing or locked thread, a restricted author), and returns once its commit completed (#2089 A2: its
        steps after the commit log and degrade an ``Exception``). A return is "posted". A ``ValueError`` is "refused",
        and the caller calls ``create_thread``; another ``Exception`` is "failed", and the caller returns None. A
        statement or commit that raises after the INSERT can leave the post pending on the Ward Room's shared
        connection, where a later commit stores it; "failed" is then the report for a post stored later. "Raises"
        means an ``Exception`` here; the handlers catch no ``CancelledError``.
        """
        try:
            await self._ward_room.create_post(
                thread_id=thread_id,
                author_id="captain",
                body=body,
                author_callsign="Ship's Computer",
            )
        except ValueError as e:
            logger.info("Bridge alert update: thread %s refused the post (%s); create_thread follows", thread_id, e)
            return "refused"
        except Exception as e:
            logger.warning("Bridge alert update into thread %s failed: %s", thread_id, e)
            return "failed"
        return "posted"

    def cleanup_tracking(self, pruned_thread_ids: set[str]) -> None:
        """Remove in-memory tracking entries for pruned threads (AD-416)."""
        for tid in pruned_thread_ids:
            self._thread_rounds.pop(tid, None)
            keys_to_remove = [k for k in self._round_participants
                              if k.startswith(f"{tid}:")]
            for k in keys_to_remove:
                del self._round_participants[k]
        # BF-201: Clean up cap notification dedup state for pruned threads
        self._cap_notices_posted = {
            (tid, cap) for tid, cap in self._cap_notices_posted
            if tid not in pruned_thread_ids
        }
        # BF-236: Clean up round-post records for pruned threads
        self._posted_in_round = {
            k: v for k, v in self._posted_in_round.items()
            if k[1] not in pruned_thread_ids
        }
