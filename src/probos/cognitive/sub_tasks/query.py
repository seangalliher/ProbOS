"""AD-632b: Query Sub-Task Handler — deterministic data retrieval (zero LLM calls).

Routes `spec.context_keys` to ProbOS service methods via a dispatch table.
Open/Closed: new query operations are added by registering new keys in
`_QUERY_OPERATIONS` — zero changes to `__call__()`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import asdict
from typing import Any, Callable, Coroutine

from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.security.secret_masking import RouteTextMask, secret_masker_of

logger = logging.getLogger(__name__)


def _ctx(context: dict, key: str, default: str = "") -> str:
    """Resolve a key from context, falling back to nested params dict."""
    val = context.get(key, "")
    if not val:
        params = context.get("params")
        if isinstance(params, dict):
            val = params.get(key, "")
    return val or default

# Type alias for async query operation functions
QueryOperation = Callable[
    [Any, SubTaskSpec, dict],  # runtime, spec, context
    Coroutine[Any, Any, dict],
]


# ---------------------------------------------------------------------------
# Individual query operations — each maps to exactly one ProbOS service method
# ---------------------------------------------------------------------------


async def _query_thread_metadata(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve thread metadata from WardRoomService."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    thread_id = _ctx(context, "thread_id")
    if not thread_id:
        raise ValueError("thread_id required for thread_metadata query")

    thread = await ward_room.get_thread(thread_id)
    if thread is None:
        raise ValueError(f"Thread not found: {thread_id}")

    return {"thread_metadata": thread}


async def _query_thread_activity(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve recent activity for a channel."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    channel_id = _ctx(context, "channel_id")
    if not channel_id:
        raise ValueError("channel_id required for thread_activity query")

    since = context.get("since", 0.0)
    limit = context.get("limit", 10)
    posts = await ward_room.get_recent_activity(channel_id, since, limit=limit)
    return {"thread_activity": posts}


async def _query_comm_stats(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve agent communication statistics."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
    if not agent_id:
        raise ValueError("agent_id required for comm_stats query")

    since = context.get("since")
    stats = await ward_room.get_agent_comm_stats(agent_id, since=since)
    return {"comm_stats": stats}


async def _query_credibility(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve agent credibility from WardRoomService."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
    if not agent_id:
        raise ValueError("agent_id required for credibility query")

    cred = await ward_room.get_credibility(agent_id)
    # WardRoomCredibility is a dataclass — convert to plain dict
    return {"credibility": asdict(cred)}


async def _query_unread_counts(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve unread message counts per channel."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
    if not agent_id:
        raise ValueError("agent_id required for unread_counts query")

    counts = await ward_room.get_unread_counts(agent_id)
    return {"unread_counts": counts}


async def _query_unread_dms(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve unread direct messages."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
    if not agent_id:
        raise ValueError("agent_id required for unread_dms query")

    limit = context.get("limit", 3)
    dms = await ward_room.get_unread_dms(agent_id, limit=limit)
    return {"unread_dms": dms}


async def _query_trust_score(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve trust score for an agent."""
    trust = getattr(runtime, "trust_network", None)
    if trust is None:
        raise _ServiceUnavailableError("TrustNetwork")

    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
    if not agent_id:
        raise ValueError("agent_id required for trust_score query")

    score = trust.get_score(agent_id)  # sync method
    return {"trust_score": {"score": score}}


async def _query_trust_summary(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve trust summary for all agents."""
    trust = getattr(runtime, "trust_network", None)
    if trust is None:
        raise _ServiceUnavailableError("TrustNetwork")

    summary = trust.summary()  # sync method
    return {"trust_summary": summary}


async def _query_posts_by_author(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """Retrieve recent posts by a specific author callsign."""
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        raise _ServiceUnavailableError("WardRoomService")

    callsign = context.get("author_callsign", "")
    if not callsign:
        raise ValueError("author_callsign required for posts_by_author query")

    limit = context.get("limit", 5)
    posts = await ward_room.get_posts_by_author(callsign, limit=limit)
    return {"posts_by_author": posts}


async def _query_self_monitoring(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """AD-646b: Self-monitoring for chain ward_room path.

    DM threads: check agent's recent posts for self-repetition (Jaccard).
    All threads: report cognitive zone if not green.
    """
    result_parts: list[str] = []

    # DM self-monitoring: check for self-repetition in thread
    channel_name = _ctx(context, "channel_name")
    if channel_name.startswith("dm-"):
        ward_room = getattr(runtime, "ward_room", None)
        if ward_room:
            try:
                callsign = context.get("callsign", "") or _ctx(context, "callsign")
                thread_id = _ctx(context, "thread_id")
                if callsign and thread_id:
                    posts = await ward_room.get_posts_by_author(
                        callsign, limit=3, thread_id=thread_id,
                    )
                    if posts and len(posts) >= 2:
                        from probos.cognitive.similarity import jaccard_similarity, text_to_words
                        word_sets = [text_to_words(p["body"]) for p in posts]
                        total_sim = 0.0
                        pair_count = 0
                        for j in range(len(word_sets)):
                            for k in range(j + 1, len(word_sets)):
                                total_sim += jaccard_similarity(word_sets[j], word_sets[k])
                                pair_count += 1
                        if pair_count > 0:
                            avg_sim = total_sim / pair_count
                            if avg_sim >= 0.4:
                                result_parts.append(
                                    f"WARNING: Your last {len(posts)} messages in this thread "
                                    f"show {avg_sim:.0%} self-similarity. You may be repeating "
                                    "yourself. If you and the other person agree, conclude the "
                                    "conversation naturally. Do NOT restate conclusions you've "
                                    "already communicated. If there's nothing new to add, "
                                    "respond with exactly: [NO_RESPONSE]"
                                )
            except Exception:
                logger.debug("AD-646b: DM self-monitoring query failed", exc_info=True)

    return {"self_monitoring": "\n".join(result_parts) if result_parts else ""}


async def _query_oracle_lookup(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """AD-696: Agentic Oracle retrieval — on-demand Ship's Records query.

    Reads ``oracle_query_text`` (required) and optional ``oracle_tiers`` from
    context. Returns ``{"oracle_lookup": <formatted str>}``. Tier-2
    log-and-degrade: returns empty string on any of four failure modes:
    (1) ``runtime.oracle`` not attached, (2) ``oracle_query_text`` empty,
    (3) ``context["_recall_tier"]`` below ``RecallTier.ORACLE``, (4) Oracle
    raises. Emits ``ORACLE_LOOKUP_DISPATCHED`` only on a non-empty dispatch.
    """
    # Empty-input short-circuit (DLog #11)
    query_text = (context.get("oracle_query_text") or "").strip()
    if not query_text:
        return {"oracle_lookup": ""}

    # Recall-tier gate (DLog #5)
    from probos.earned_agency import RecallTier
    tier = context.get("_recall_tier")
    if tier != RecallTier.ORACLE:
        logger.debug(
            "AD-696: oracle_lookup denied — recall_tier=%s (need ORACLE)", tier,
        )
        return {"oracle_lookup": ""}

    # Public Oracle seam (DLog #7)
    oracle = getattr(runtime, "oracle", None)
    if oracle is None:
        logger.debug("AD-696: oracle_lookup — runtime.oracle not attached")
        return {"oracle_lookup": ""}

    tiers = context.get("oracle_tiers")  # optional list[str] | None
    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")

    try:
        formatted = await oracle.query_formatted(
            query_text=query_text,
            agent_id=agent_id,
            k_per_tier=3,
            tiers=tiers,
            max_chars=2000,
        )
    except Exception:
        logger.warning(
            "AD-696: oracle_lookup query failed for agent %s", agent_id,
            exc_info=True,
        )
        return {"oracle_lookup": ""}

    if not formatted:
        return {"oracle_lookup": ""}

    # Emit on successful non-empty dispatch (DLog #11)
    emit_fn = context.get("_emit_event_fn")
    if emit_fn is not None:
        try:
            from probos.events import EventType
            emit_fn(EventType.ORACLE_LOOKUP_DISPATCHED, {
                "agent_id": agent_id,
                "agent_type": context.get("_agent_type", ""),
                "query_text": query_text,
                "tiers": tiers or [],
                "result_chars": len(formatted),
            })
        except Exception:
            logger.warning("AD-696: ORACLE_LOOKUP_DISPATCHED emit failed", exc_info=True)

    return {"oracle_lookup": formatted}


async def _query_oracle_refs(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """AD-462f: Memory-refs retrieval — lightweight projection of Oracle results.

    Reads ``oracle_query_text`` (required) and optional ``oracle_tiers`` from
    context. Returns ``{"oracle_refs": <formatted refs str>}``. Tier-2
    log-and-degrade: returns empty string on (1) ``runtime.oracle`` not
    attached, (2) ``oracle_query_text`` empty, (3) ``context["_recall_tier"]``
    below ``RecallTier.ENHANCED``, (4) Oracle raises. Emits
    ``MEMORY_REFS_DISPATCHED`` only on a non-empty dispatch.

    Tier gate is intentionally lower than ``oracle_lookup`` (AD-696, ORACLE
    only) — refs are cheaper than full lookups, so Lieutenant+ rank can
    query refs as an early-screen step. Per AD-462f DLog #7.
    """
    query_text = (context.get("oracle_query_text") or "").strip()
    if not query_text:
        return {"oracle_refs": ""}

    from probos.earned_agency import RecallTier, _TIER_ORDER
    tier = context.get("_recall_tier")
    if tier is None or _TIER_ORDER.get(tier, -1) < _TIER_ORDER[RecallTier.ENHANCED]:
        logger.debug(
            "AD-462f: oracle_refs denied — recall_tier=%s (need ENHANCED+)", tier,
        )
        return {"oracle_refs": ""}

    oracle = getattr(runtime, "oracle", None)
    if oracle is None:
        logger.debug("AD-462f: oracle_refs — runtime.oracle not attached")
        return {"oracle_refs": ""}

    tiers = context.get("oracle_tiers")
    agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")

    try:
        refs = await oracle.query_refs(
            query_text=query_text,
            agent_id=agent_id,
            k_per_tier=3,
            tiers=tiers,
        )
    except Exception:
        logger.warning(
            "AD-462f: oracle_refs query failed for agent %s", agent_id,
            exc_info=True,
        )
        return {"oracle_refs": ""}

    if not refs:
        return {"oracle_refs": ""}

    formatted = oracle.format_refs(refs)

    emit_fn = context.get("_emit_event_fn")
    if emit_fn is not None:
        try:
            from probos.events import EventType
            emit_fn(EventType.MEMORY_REFS_DISPATCHED, {
                "agent_id": agent_id,
                "agent_type": context.get("_agent_type", ""),
                "query_text": query_text,
                "tiers": tiers or [],
                "ref_count": len(refs),
            })
        except Exception:
            logger.warning("AD-462f: MEMORY_REFS_DISPATCHED emit failed", exc_info=True)

    return {"oracle_refs": formatted}


async def _query_introspective_telemetry(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """AD-646b: Introspective telemetry for self-referential ward room threads.

    Only fires when the thread content matches introspective patterns (AD-588).
    Returns rendered telemetry text or empty string.
    """
    title = _ctx(context, "title")
    text = _ctx(context, "text")
    thread_text = f"{title} {text}".strip()

    if not thread_text:
        return {"introspective_telemetry": ""}

    from probos.cognitive.cognitive_agent import CognitiveAgent
    if not CognitiveAgent._is_introspective_query(thread_text):
        return {"introspective_telemetry": ""}

    telemetry_svc = getattr(runtime, '_introspective_telemetry', None)
    if not telemetry_svc:
        return {"introspective_telemetry": ""}

    try:
        agent_id = context.get("_agent_id", "") or _ctx(context, "agent_id")
        # BF-907: the slot id; the memory domain resolves the sovereign id itself.
        snapshot = await telemetry_svc.get_full_snapshot(agent_id)
        rendered = telemetry_svc.render_telemetry_context(snapshot)
        return {"introspective_telemetry": rendered or ""}
    except Exception:
        logger.debug("AD-646b: introspective telemetry query failed", exc_info=True)
        return {"introspective_telemetry": ""}


async def _query_ward_room_lookup(
    runtime: Any, spec: SubTaskSpec, context: dict,
) -> dict:
    """AD-1347 S4 (#1627): one Ward Room thread or post by id, live or archived.

    Reads ``ward_room_lookup_ref`` (ANALYZE names it; ``_maybe_dispatch_ward_room_lookup``
    copies it here) and the asking agent from ``_agent_id`` only: a ``params`` agent id is
    never the asker. BF-1020 S2: ``ward_room_lookup_offset``, copied with the ref, picks the
    section of the record's own text; it too is read from the context only. The Ward Room
    decides what the agent may see. AD-1440 (#2338): while ``_ward_room_rooms_offered`` is
    True, a reference that is not an id is a room's name, and the answer is that room's
    newest threads, for which no offset is read; the switch too is read from the context
    only. Returns
    ``{"ward_room_lookup": <text>}``: empty when no id was asked for, otherwise the record
    or one line saying why there is none, with ``"ward_room_lookup_outcome"``, the
    ``LookupResult.outcome`` (BF-922, #1639: BF-204 grounds on the text only for a record,
    never on a failed lookup's echo of the reference). Never raises, so the QUERY step
    stays a success.
    """
    ref = _ctx(context, "ward_room_lookup_ref")
    if not isinstance(ref, str) or not ref.strip():
        return {"ward_room_lookup": ""}
    from probos.ward_room.lookup import (
        LOOKUP_UNAVAILABLE,
        LookupResult,
        masked_lookup,
        normalize_ref,
        parse_offset,
        render_lookup,
    )

    # AD-1440 (#2338): not an id, so a room's name. A list has no sections, so an offset sent with it is not read, and
    # the BF-1020 S2 line below, which repeats the reference, is not reached for a name the model gave.
    a_room = context.get("_ward_room_rooms_offered") is True and normalize_ref(ref) is None
    # BF-1020 S2 (#1931): the section ANALYZE asked for, from the context only (never ``params``).
    offset = 0 if a_room else parse_offset(context.get("ward_room_lookup_offset"))

    requester = context.get("_agent_id", "")
    ward_room = getattr(runtime, "ward_room", None)
    if ward_room is None:
        result = LookupResult(LOOKUP_UNAVAILABLE, "")
    else:
        try:
            if a_room:
                result = await ward_room.list_room(requester, ref)
            else:
                result = await ward_room.lookup_record(requester, ref)
        except Exception:
            logger.warning("AD-1347: ward_room_lookup failed for agent %s", requester, exc_info=True)
            result = LookupResult(LOOKUP_UNAVAILABLE, "")
    # AD-1337 S6 (#1754): the text goes into the chain's prompts, which no seam covers, so the record and the asked
    # reference are masked before render_lookup cuts or repeats them. In a worker thread: an archived body can be long.
    mask = RouteTextMask(secret_masker_of(runtime), route="ward_room_lookup")
    result = await asyncio.to_thread(masked_lookup, result, mask, ref)
    if not mask.settle():
        result = LookupResult(LOOKUP_UNAVAILABLE, "")
    rendered = render_lookup(result, offset)
    if offset != 0:  # BF-1020 S2: a later section, or an offset parse_offset refused (None), for the live check
        logger.info(
            "BF-1020 S2: ward_room_lookup by %s for %r read from offset %s: %s", requester, ref, offset, result.outcome,
        )
    return {"ward_room_lookup": rendered, "ward_room_lookup_outcome": result.outcome}


# ---------------------------------------------------------------------------
# Dispatch table — Open/Closed: add new operations here, no __call__ changes
# ---------------------------------------------------------------------------

_QUERY_OPERATIONS: dict[str, QueryOperation] = {
    "thread_metadata": _query_thread_metadata,
    "thread_activity": _query_thread_activity,
    "comm_stats": _query_comm_stats,
    "credibility": _query_credibility,
    "unread_counts": _query_unread_counts,
    "unread_dms": _query_unread_dms,
    "trust_score": _query_trust_score,
    "trust_summary": _query_trust_summary,
    "posts_by_author": _query_posts_by_author,
    "self_monitoring": _query_self_monitoring,                   # AD-646b
    "introspective_telemetry": _query_introspective_telemetry,  # AD-646b
    "oracle_lookup": _query_oracle_lookup,                       # AD-696
    "oracle_refs": _query_oracle_refs,                           # AD-462f
    "ward_room_lookup": _query_ward_room_lookup,                 # AD-1347 S4
}


# ---------------------------------------------------------------------------
# Internal error for service unavailability
# ---------------------------------------------------------------------------

class _ServiceUnavailableError(Exception):
    """Raised when a required runtime service is not available."""
    def __init__(self, service_name: str) -> None:
        self.service_name = service_name
        super().__init__(f"{service_name} not available")


# ---------------------------------------------------------------------------
# QueryHandler — the SubTaskHandler implementation
# ---------------------------------------------------------------------------

class QueryHandler:
    """Deterministic data retrieval handler — zero LLM calls.

    Receives a runtime reference at construction (DIP). Dispatches
    `spec.context_keys` to query operations via `_QUERY_OPERATIONS` table.

    Usage::

        handler = QueryHandler(runtime)
        executor.register_handler(SubTaskType.QUERY, handler)
    """

    def __init__(self, runtime: Any) -> None:
        self._runtime = runtime

    async def __call__(
        self,
        spec: SubTaskSpec,
        context: dict,
        prior_results: list[SubTaskResult],
    ) -> SubTaskResult:
        """Execute query operations specified by spec.context_keys."""
        start = time.monotonic()

        if self._runtime is None:
            return SubTaskResult(
                sub_task_type=SubTaskType.QUERY,
                name=spec.name,
                result={},
                tokens_used=0,
                duration_ms=0.0,
                success=False,
                error="Runtime not available",
                tier_used="",
            )

        if not spec.context_keys:
            # No operations requested — return empty success
            duration = (time.monotonic() - start) * 1000
            return SubTaskResult(
                sub_task_type=SubTaskType.QUERY,
                name=spec.name,
                result={},
                tokens_used=0,
                duration_ms=duration,
                success=True,
                tier_used="",
            )

        merged_result: dict[str, Any] = {}
        errors: list[str] = []

        # Dispatch only known operation keys — other context_keys are data
        # keys that the executor uses for context filtering (passthrough)
        operation_keys = [k for k in spec.context_keys if k in _QUERY_OPERATIONS]

        if not operation_keys:
            # context_keys had values, but none are known operations
            unknown = [k for k in spec.context_keys if k not in _QUERY_OPERATIONS]
            if unknown:
                duration = (time.monotonic() - start) * 1000
                return SubTaskResult(
                    sub_task_type=SubTaskType.QUERY,
                    name=spec.name,
                    result={},
                    tokens_used=0,
                    duration_ms=duration,
                    success=False,
                    error=f"Unknown operation key: {', '.join(unknown)}",
                    tier_used="",
                )

        for key in operation_keys:
            operation = _QUERY_OPERATIONS[key]
            try:
                data = await operation(self._runtime, spec, context)
                merged_result.update(data)
            except _ServiceUnavailableError as exc:
                errors.append(f"{key}: {exc}")
                logger.debug("AD-632b: Service unavailable for '%s': %s", key, exc)
            except Exception as exc:
                errors.append(f"{key}: {exc}")
                logger.warning("AD-632b: Query operation '%s' failed: %s", key, exc)

        duration = (time.monotonic() - start) * 1000
        success = len(errors) == 0

        return SubTaskResult(
            sub_task_type=SubTaskType.QUERY,
            name=spec.name,
            result=merged_result,
            tokens_used=0,
            duration_ms=duration,
            success=success,
            error="; ".join(errors) if errors else "",
            tier_used="",
        )
