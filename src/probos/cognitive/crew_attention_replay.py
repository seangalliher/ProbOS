"""AD-1393 S3b (#1973): the replay of the crew attention policy over recorded rows, the would-block report by thread,
and the self-initiated multi-turn activities of a window.

Pure: the rows and the window are passed in; this module imports no clock and no I/O library.

* ``would_be_from_cycle`` turns a ``cycle_causes`` row with its measured tokens into a ``WouldBe``;
  ``crew_attention_policy.would_be_from_row`` turns a ``crew_attention_shadow`` row into one.
* ``replay`` runs AD-1393 S3a's ``AttentionPolicy`` and ``AttentionLedger`` over would-bes in the order given, on a
  ledger that starts empty, and empty again at each boot it is given (the online shadow's ledger starts empty at each
  boot, AD-1393 S3a), and returns the decisions of those at or after ``since``; earlier ones only fill the ledger.
  Its decisions equal the online ones only from a point where both ledgers started empty: the token buckets forget
  their start only once they refill to their burst, which an agent offered more than the refill never does.
* ``would_block_report`` counts decisions and reasons and lists the threads with the most decisions that are not
  ``admit``, each with the path of the thread's existing API view; with recorded decisions it counts how many the
  replay repeats.
* ``activity_report`` counts game threads and conversations crew-wide. It names no agent: free-time figures are
  crew-level health signals (the crew attention budget epic, #1972).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Final

from probos.cognitive.crew_attention_metrics import MAX_THREADS
from probos.cognitive.crew_attention_policy import (
    DECISION_ADMIT,
    DECISIONS,
    AttentionLedger,
    AttentionPolicy,
    Decision,
    ShadowParams,
    WouldBe,
    would_be_from_row,
)

SOURCE_SHADOW: Final = "shadow"
SOURCE_CYCLES: Final = "cycles"
COST_ESTIMATED: Final = "estimated"
COST_MEASURED: Final = "measured"
#: The most rows one replay reads: the newest before the window's end, so a cut drops the oldest.
MAX_REPLAY_ROWS: Final = 50_000
#: The most game threads, and the most conversations, one activity read returns.
MAX_ACTIVITY_ROWS: Final = 5_000
#: The existing Ward Room API view of one thread.
THREAD_VIEW: Final = "/api/wardroom/threads/{thread_id}"


def would_be_from_cycle(row: Mapping[str, Any], *, measured: bool) -> WouldBe:
    """The would-be cycle a ``cycle_causes`` row records; with ``measured`` its cost is the row's ``tokens``."""
    return WouldBe(
        at=row["started_at"], agent_id=row["agent_id"], cause=row["cause"], sub_kind=row["sub_kind"],
        intent_id=row["intent_id"], thread_id=row["trigger_thread_id"], trigger_post_id=row["trigger_post_id"],
        trigger_author_id=row["trigger_author_id"], duty_id=row["duty_id"],
        cost_tokens=int(row["tokens"]) if measured else None,
    )


def replay(
    would_bes: Iterable[WouldBe], params: ShadowParams, *, since: float, boots: Sequence[float] = (),
) -> list[tuple[WouldBe, Decision]]:
    """Evaluate and record each would-be in the order given (oldest first) on a new ledger, and on a new one again from
    the first would-be at or after each time in ``boots``; the pairs of those at or after ``since``."""
    policy, ledger = AttentionPolicy(params), AttentionLedger(params)
    pending, passed = sorted(boots), 0
    reported: list[tuple[WouldBe, Decision]] = []
    for would_be in would_bes:
        if passed < len(pending) and would_be.at >= pending[passed]:
            ledger = AttentionLedger(params)
            while passed < len(pending) and would_be.at >= pending[passed]:
                passed += 1
        decision = policy.evaluate(ledger, would_be)
        ledger.record(would_be, decision)
        if would_be.at >= since:
            reported.append((would_be, decision))
    return reported


def _count(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


def would_block_report(
    pairs: Sequence[tuple[WouldBe, Decision]], *, recorded: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Decisions and reasons over ``pairs``, the threads with the most decisions that are not ``admit`` (ties by id,
    at most ``MAX_THREADS``), and, given ``recorded`` (one recorded decision per pair, in order), the agreement."""
    decisions = {word: 0 for word in DECISIONS}
    reasons: dict[str, int] = {}
    threads: dict[str, dict[str, Any]] = {}
    for would_be, decision in pairs:
        _count(decisions, decision.decision)
        _count(reasons, decision.reason)
        if not would_be.thread_id:
            continue
        entry = threads.setdefault(would_be.thread_id, {
            "thread_id": would_be.thread_id, "evaluated": 0, "blocked": 0, "decisions": {}, "reasons": {},
            "agents": set(), "first_at": would_be.at, "last_at": would_be.at,
        })
        entry["evaluated"] += 1
        entry["first_at"] = min(entry["first_at"], would_be.at)
        entry["last_at"] = max(entry["last_at"], would_be.at)
        if decision.decision != DECISION_ADMIT:
            entry["blocked"] += 1
            _count(entry["decisions"], decision.decision)
            _count(entry["reasons"], decision.reason)
            entry["agents"].add(would_be.agent_id)
    ranked = sorted((t for t in threads.values() if t["blocked"] > 0), key=lambda t: (-t["blocked"], t["thread_id"]))
    agreement = None
    if recorded is not None:
        same = sum(1 for (_, decision), word in zip(pairs, recorded) if decision.decision == word)
        agreement = {"compared": len(recorded), "same": same,
                     "share": round(same / len(recorded), 4) if recorded else None}
    return {
        "evaluated": len(pairs),
        "decisions": decisions,
        "reasons": dict(sorted(reasons.items())),
        "threads": [
            {**{k: v for k, v in t.items() if k != "agents"}, "agents": len(t["agents"]),
             "thread_url": THREAD_VIEW.format(thread_id=t["thread_id"])}
            for t in ranked[:MAX_THREADS]
        ],
        "threads_blocked": len(ranked),
        "agreement": agreement,
    }


def _run_of(row: Mapping[str, Any]) -> str:
    """A shadow row's run marker (AD-1393 S3c): its ``run_id`` when that is a str, else '' (a row without one)."""
    marker = row.get("run_id", "")
    return marker if type(marker) is str else ""


def replay_report(
    rows: Sequence[Mapping[str, Any]], params: ShadowParams, *, source: str, measured: bool, since: float,
    limit: int = MAX_REPLAY_ROWS, boots: Sequence[float] = (),
) -> dict[str, Any]:
    """The replay of ``rows`` (shadow rows for ``SOURCE_SHADOW``, else cycle rows, in the order read, read with
    ``limit``) at ``params``, and its report; shadow rows also give the agreement with the decisions they recorded.

    AD-1393 S3c: shadow rows are replayed by run marker. The rows of each marker (``run_ids`` counts the markers), in
    the order given, are replayed on a ledger of their own that starts empty at the first of them; ``boots`` do not
    apply to them. The rows without one (``rows_without_run``: '' or not a str), and all cycle rows, are replayed on
    one ledger as S3b did: new at the first such row and again at each of ``boots`` after it. ``restarts`` counts the
    boots after the first row without a marker and up to the last such row, and ``first_restart`` is the earliest.
    ``replay_start`` is the first row's time (None without rows); ``truncated`` is True when ``limit`` rows were read,
    so older rows the replay did not see may exist.

    When the replay repeats the shadow's decisions, at the shadow's parameters. A run's: from its first row, when that
    row is among the rows read and no row of the run is missing before its last (a buffer drop, a write the shadow
    counted lost, a prune or the read's cut removes rows). Rows without a marker (S3b's conditions): from the first
    restart on, or from ``replay_start`` when that row is its run's first, while every boot is recorded, every boot is
    later than every row of the run before it (a row at a boot's time is replayed on the new ledger), no row of a run
    is missing before its last and the wall clock never stepped back.
    """
    shadow = source == SOURCE_SHADOW
    groups: dict[str, list[int]] = {}
    if shadow:
        would_bes = [would_be_from_row(row) for row in rows]
        for index, row in enumerate(rows):
            groups.setdefault(_run_of(row), []).append(index)
    else:
        would_bes = [would_be_from_cycle(row, measured=measured) for row in rows]
        if rows:
            groups[""] = list(range(len(rows)))
    pairs: list[tuple[WouldBe, Decision]] = []
    recorded: list[str] = []
    for marker, indexes in groups.items():
        pairs.extend(replay([would_bes[i] for i in indexes], params, since=since, boots=() if marker else boots))
        recorded.extend(rows[i]["decision"] for i in indexes if shadow and rows[i]["at"] >= since)
    unmarked = [would_bes[i] for i in groups.get("", [])]
    inside = sorted(b for b in boots if unmarked and unmarked[0].at < b <= unmarked[-1].at)
    report = would_block_report(pairs, recorded=recorded if shadow else None)
    return {"rows_read": len(rows), "truncated": len(rows) >= limit,
            "replay_start": would_bes[0].at if would_bes else None,
            "run_ids": sum(1 for marker in groups if marker), "rows_without_run": len(unmarked),
            "restarts": len(inside), "first_restart": inside[0] if inside else None, **report}


def activity_report(counts: Mapping[str, Any]) -> dict[str, Any]:
    """Crew-wide counts of game threads and conversations (AD-1393 S3b D7). Game completion is not recorded (None)."""
    games, opened = counts["games"], counts["conversations"]
    conversations = [c for c in opened if c["replies"] > 0 and c["returns"] > 0]
    dm = sum(1 for c in conversations if c["dm_replies"] > 0)
    return {
        "games": {
            "threads": len(games),
            "moves": sum(g["moves"] for g in games),
            "with_two_or_more_players": sum(1 for g in games if g["players"] >= 2),
            "completion": None,
        },
        "conversations": {
            "opened_in_free_time": len(opened),
            "answered": sum(1 for c in opened if c["replies"] > 0),
            "conversations": len(conversations),
            "kinds": {"dm": dm, "thread": len(conversations) - dm},
        },
        "capped": len(games) >= MAX_ACTIVITY_ROWS or len(opened) >= MAX_ACTIVITY_ROWS,
    }
