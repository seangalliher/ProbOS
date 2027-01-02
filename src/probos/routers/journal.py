"""ProbOS API — Cognitive Journal routes (AD-431, AD-432)."""

from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from probos.cognitive.crew_attention_metrics import (
    MAX_LATENCY_ROWS,
    MAX_WINDOW_HOURS,
    NOT_CREW_AUTHORS,
    conversation_report,
    crew_attention_report,
)
from probos.cognitive.crew_attention_policy import ShadowParams
from probos.cognitive.crew_attention_replay import (
    COST_MEASURED,
    MAX_ACTIVITY_ROWS,
    MAX_REPLAY_ROWS,
    SOURCE_SHADOW,
    activity_report,
    replay_report,
)
from probos.routers.deps import get_runtime

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/journal", tags=["journal"])


@router.get("/stats")
async def journal_stats(runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-431: Cognitive Journal statistics."""
    if not runtime.cognitive_journal:
        return {"total_entries": 0}
    return await runtime.cognitive_journal.get_stats()


@router.get("/tokens")
async def journal_token_usage(agent_id: str | None = None, runtime: Any = Depends(get_runtime)) -> dict[str, Any]:
    """AD-431: Token usage summary (ship-wide or per-agent)."""
    if not runtime.cognitive_journal:
        return {"total_tokens": 0, "total_calls": 0}
    return await runtime.cognitive_journal.get_token_usage(agent_id)


@router.get("/tokens/by")
async def journal_token_usage_by(
    group_by: str = "model", agent_id: str | None = None,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-432: Token usage grouped by model, tier, agent, or intent."""
    if not runtime.cognitive_journal:
        return {"groups": []}
    groups = await runtime.cognitive_journal.get_token_usage_by(
        group_by=group_by, agent_id=agent_id,
    )
    return {"group_by": group_by, "groups": groups}


@router.get("/decisions")
async def journal_decision_points(
    agent_id: str | None = None,
    min_latency_ms: float | None = None,
    failures_only: bool = False,
    limit: int = 20,
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-432: Notable decision points — high-latency or failed LLM calls."""
    if not runtime.cognitive_journal:
        return {"entries": []}
    entries = await runtime.cognitive_journal.get_decision_points(
        agent_id=agent_id,
        min_latency_ms=min_latency_ms,
        failures_only=failures_only,
        limit=min(limit, 100),
    )
    return {"entries": entries}


@router.get("/ward-room-reads")
async def journal_ward_room_reads(
    hours: int = Query(MAX_WINDOW_HOURS, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1438 (#2311): Ward Room posts marked read over the last ``hours`` (1 to 168, default 168), per agent and channel.

    ``never_shown`` is ``missed`` minus ``recovered``: passed in this window and not shown or pushed up to now. A
    correction counts in the window of its miss. ``missed_no_think`` is the part of ``missed`` from thinks that were
    skipped or failed, before any correction. A think counts at most the newest 500 items of a channel, so a marker that
    passed more of them is undercounted. ``mode`` is the setting now: ``off`` adds no count unless perception receipts
    are on (AD-1454), so zeros under it mean nothing without them. Rows made before it was turned off stay in the
    journal until it prunes them as usual, but only the rows it
    still holds from the last ``hours`` are reported. The counts share a table and its row cap with the receipts and,
    since AD-1458, the reply checks: at the cap the oldest rows go first, whichever they are. ``available`` is False
    without a started journal or when its read raises an Exception.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_ward_room_read_totals(since, until) if journal else None
    base = {
        "hours": hours, "window": {"since": since, "until": until},
        "mode": runtime.config.proactive_cognitive.ward_room_read_positions,
    }
    if rows is None:
        return {**base, "available": False}
    ward_room = runtime.ward_room
    names = {channel.id: channel.name for channel in await ward_room.list_channels()} if ward_room else {}
    for row in rows:
        row["channel"] = names.get(row["channel_id"], "")
        row["never_shown"] = max(0, row["missed"] - row["recovered"])
    return {
        **base, "available": True, "items": sum(row["items"] for row in rows),
        "never_shown": sum(row["never_shown"] for row in rows), "channels": rows,
    }


@router.get("/perception-receipts")
async def journal_perception_receipts(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    agent_id: str = Query("", max_length=200),
    limit: int = Query(200, ge=1, le=1000),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1454 (#2325): the receipts of thinks of the last ``hours`` (1 to 168, default 24), newest first.

    In ``receipts`` a think has one row for each source that was read (``source``, an empty ``channel_id``) and one for
    each Ward Room channel with posts that waited. ``read_up_to`` of a source is its last reading without an error, and of
    a channel where the read marker stands; ``missed`` says what that marker passed unshown. ``at_limit`` is 1 when the
    list was full, so that older items may stand behind it, and null when the row cannot say. ``cycle_id`` is the
    ``correlation_id`` of the journal's model calls.

    AD-1457: a think outside the proactive loop has a row for what came with it. Its ``source`` is ``thread`` (a Ward Room
    notice: the opening and the last replies), ``history`` (a direct message or a chat) or ``request`` (nothing came).
    ``read_up_to`` is then when that was read, or when the request was made, and ``read_at`` when the think began.
    ``left_out`` is 0 with a null ``at_limit`` when nobody counted what was left out.

    AD-1459: what the agent added itself has a row for each source that gave something: ``memories``, ``lookups`` (the
    ship's records, another chat), ``own`` (its own reads, counted as 1), ``orders`` and ``notices``. ``read_up_to`` is
    there the time at which the agent began; it read them then or later. ``label`` is equal in two rows of one ``source``
    that were shown the same items, by id; the labels of a receipt, source by source, are the fingerprint of the view. It
    is null where nothing was shown or no ids are known, as for a chat on an agent's page and for added sources.

    With receipts on, such a think has its receipt if the ship still has the writer of receipts when it ends: the writer
    is there before the first agent is made, and the stop of the ship takes it away just before it stops the journal. A
    write that fails is logged: it was not confirmed, and its rows may be there all the same. What set a think off is a
    row of its own in ``cycle_causes`` under the same ``cycle_id``, written before and without regard to the writer. There
    is none when the think was cancelled while it ran or ended after the journal stopped, and there may be none when that
    write failed or a cancellation landed in it. So a missing receipt says nothing about the cause.

    ``without_receipt`` holds the counter's other rows, which are no receipts: of a think that was skipped or that ended
    while receipts were off, and corrections (``recovery``), whose ``recovered`` takes misses back at the time of the row
    that recorded them. The channel rows of both parts, summed per agent and channel, are the numbers of
    /ward-room-reads for the same window, as long as ``limit_reached`` is False: ``limit`` counts the rows of both parts,
    and True means that older ones may be missing.

    ``enabled`` is the setting now. ``available`` is False without a started journal, without the columns of a receipt,
    or when the read raises. The receipts share a table and its row cap with the read counts and, since AD-1458, the reply
    checks (/reply-checks, not listed here): at the cap the oldest rows go first, whichever they are.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_perception_rows(since, until, agent_id=agent_id, limit=limit) if journal else None
    found = rows or []
    return {
        "hours": hours,
        "window": {"since": since, "until": until},
        "enabled": runtime.config.proactive_cognitive.perception_receipts_enabled,
        "available": rows is not None,
        "limit_reached": len(found) >= limit,
        "receipts": [row for row in found if row["read_at"] is not None],
        "without_receipt": [row for row in found if row["read_at"] is None],
    }


@router.get("/reply-checks")
async def journal_reply_checks(
    hours: int = Query(MAX_WINDOW_HOURS, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1458 (#2316): the Ward Room replies that were checked in the last ``hours`` (1 to 168, default 168), and for how
    many of them the thread had got a newer post.

    Checked are a crew member's answers to notices and its reply blocks, each just before the attempt to post it. An
    attempt that the Ward Room then refused, or that was cancelled, is counted. Other posts are not checked: among them
    an answer on the Captain's direct message page, the answer to a memory query and an argument in a deliberation.

    ``stale_share`` is ``stale`` over the replies that could be judged (``fresh`` and ``stale``), or null without one.
    ``outcomes`` has a row for each outcome with ``newer_posts``, ``mean_seconds`` and ``longest_seconds``, the time from
    the read of the context to the check. ``unknown`` is a reply for whose context nobody noted a time, and ``missing``
    one whose thread was gone or for which the Ward Room was not open. A newer post is one of somebody else (neither id
    of the agent, nor ``system``), in the same thread; that a reply came after it does not say that the reply is wrong.

    ``mode`` is the setting now: rows made before it was turned off stay until the journal prunes them. The rows share a
    table and its row cap with the read counts and the receipts: at the cap the oldest go first, whichever they are.
    ``available`` is False without a started journal, without the columns, or when the read raises.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    rows = await journal.get_reply_check_totals(since, until) if journal else None
    found = {row["outcome"]: row["replies"] for row in rows or []}
    stale = found.get("stale", 0)
    judged = stale + found.get("fresh", 0)
    replies = sum(found.values())
    return {
        "hours": hours,
        "window": {"since": since, "until": until},
        "mode": runtime.config.ward_room.reply_check,
        "available": rows is not None,
        "replies": replies,
        "stale": stale,
        "stale_share": round(stale / judged, 4) if judged else None,
        "outcomes": rows or [],
    }


@router.get("/crew-attention")
async def journal_crew_attention(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S2a (#1973): the crew attention metrics of the last ``hours`` (1 to 168, default 24).

    Cycles by cause, token share by class crew-wide and per agent, posts by the class of the cycle that made them, and
    loop gain overall and per thread (``crew_attention_metrics``), from ``get_crew_attention_counts``'s SELECT
    statements. ``available`` is False without a started journal or when a statement raises an Exception.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    counts = await journal.get_crew_attention_counts(since, until) if journal else None
    return {"hours": hours, **crew_attention_report(counts, since=since, until=until)}


@router.get("/crew-attention/replay")
async def journal_crew_attention_replay(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    source: Literal["shadow", "cycles"] = Query("shadow"),
    cost: Literal["estimated", "measured"] = Query("estimated"),
    params: str = Query("{}", max_length=2000),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S3b (#1973): the attention policy replayed over the last ``hours`` at a parameter set, and what it
    would have blocked, by thread.

    ``source`` is ``shadow`` (the rows AD-1393 S3a's shadow recorded; the report compares its decisions with theirs) or
    ``cycles`` (the ``cycle_causes`` rows AD-1393 S1a records). ``cost`` is ``estimated`` or, with ``cycles``, ``measured``.
    ``params`` is a JSON object of ``ShadowParams`` overrides. The replay reads the newest ``MAX_REPLAY_ROWS`` rows
    before the window's end, of any age the journal keeps (``truncated`` says the read was cut, so older rows were not
    seen), and ``replay_report`` replays them: shadow rows by run marker (AD-1393 S3c; ``run_ids``,
    ``rows_without_run``), and rows without one with the boots the vessel clock recorded (the end of each stasis,
    BF-1018; ``restarts``, ``first_restart``). When the shadow's decisions are repeated is stated in ``replay_report``'s
    docstring. 422 for a parameter set ``ShadowParams`` refuses or ``measured`` with ``shadow``; ``available`` is False
    without a started journal or when its read raises an Exception. Changes nothing.
    """
    if source == SOURCE_SHADOW and cost == COST_MEASURED:
        raise HTTPException(status_code=422, detail="cost=measured needs source=cycles")
    try:
        overrides = json.loads(params)
        if type(overrides) is not dict:
            raise ValueError("params must be a JSON object")
        chosen = ShadowParams().with_overrides(overrides)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    until = time.time()
    since = until - hours * 3600.0
    base = {"hours": hours, "window": {"since": since, "until": until}, "source": source, "cost": cost,
            "params": asdict(chosen)}
    journal = runtime.cognitive_journal
    rows = None
    if journal:
        read = journal.get_crew_attention_shadow_rows if source == SOURCE_SHADOW else journal.get_crew_attention_cycle_rows
        rows = await read(until, limit=MAX_REPLAY_ROWS)
    if rows is None:
        return {**base, "available": False}
    clock = runtime.vessel_clock
    boots = [interval.end_wall for interval in clock.intervals()] if clock else []
    report = replay_report(rows, chosen, source=source, measured=cost == COST_MEASURED, since=since,
                           limit=MAX_REPLAY_ROWS, boots=boots)
    return {**base, "available": True, **report}


@router.get("/crew-attention/activities")
async def journal_crew_attention_activities(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S3b (#1973): self-initiated multi-turn activities of the last ``hours``, crew-wide (games and
    conversations, v1). ``available`` is False without a started journal or when its read raises an Exception."""
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    counts = await journal.get_multi_turn_activity_counts(since, until, limit=MAX_ACTIVITY_ROWS) if journal else None
    base = {"hours": hours, "window": {"since": since, "until": until}}
    if counts is None:
        return {**base, "available": False}
    return {**base, "available": True, **activity_report(counts)}


@router.get("/crew-attention/conversation")
async def journal_crew_attention_conversation(
    hours: int = Query(24, ge=1, le=MAX_WINDOW_HOURS),
    runtime: Any = Depends(get_runtime),
) -> dict[str, Any]:
    """AD-1393 S2b (#1973): recording coverage, reply share and latency to the Captain over the last ``hours``.

    Coverage per UTC day (the Ward Room's posts and threads against the journal's ``cycle_posts``, each store counted
    by its own stamp, so a post made shortly before a UTC midnight can fall on different days in the two; see
    ``crew_attention_metrics.coverage``), each crew author's share of replies and the top three's, the latency from a
    post by the author ``captain`` to the first crew reply, and the duration and queue wait of ``direct_message`` cycles
    (``crew_attention_metrics.conversation_report``). A section is unavailable without its store or when its read
    raises an Exception.
    """
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    ward_room = runtime.ward_room
    recorded = await journal.get_conversation_counts(since, until, limit=MAX_LATENCY_ROWS) if journal else None
    spoken = (
        await ward_room.get_conversation_counts(since, until, not_crew=NOT_CREW_AUTHORS, limit=MAX_LATENCY_ROWS)
        if ward_room else None
    )
    return {"hours": hours, **conversation_report(spoken, recorded, since=since, until=until)}
