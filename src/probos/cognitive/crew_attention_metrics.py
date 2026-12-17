"""AD-1393 S2a (#1973): the crew attention metrics of one window, from the cognitive journal's grouped counts.

``crew_attention_report`` turns what ``CognitiveJournal.get_crew_attention_counts`` returns into the body of
``GET /api/journal/crew-attention``: cycles by cause, token share by class (crew-wide and per agent), posts by the
class of the cycle that made them, and loop gain *g* overall and for the threads with the most reaction posts.

Definitions (the measures table of ``docs/research/crew-attention-budget-research.md`` and the decisions on #1973):

* A call or a post takes the cause of the cycle whose id it carries. ``untagged``: a non-empty id with no
  ``cycle_causes`` row (an HXI entry such as a Captain post, a work-item run, a consultation, a cycle cancelled during
  its lifecycle or still running). ``unbound``: the id "". A post whose cycle belongs to another agent than its author
  is ``not_author`` (a routing task can inherit a poster's id, AD-1393 S1b D2).
* Loop gain ``g`` is the window's reaction posts over its posts; None when the window holds no post.
* A token share is a class's tokens over the window's total of uncached journal tokens, ``untagged`` and ``unbound``
  included; None when that total is 0. Ratios are rounded to 4 places.

The window is passed in: this module imports no clock and no I/O library. A class outside the lists below is kept
under its own name. Ids, classes and counts only: no text of a post, a prompt or a reply.
"""

from __future__ import annotations

import math
from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_REACTION, CAUSES
from probos.cognitive.cycle_posts import KIND_POST, KIND_THREAD

CLASS_NOT_AUTHOR: Final = "not_author"
CLASS_UNTAGGED: Final = "untagged"
CLASS_UNBOUND: Final = "unbound"
#: The classes a token row holds when its cycle's cause is one of ``CAUSES``.
TOKEN_CLASSES: Final[tuple[str, ...]] = (*CAUSES, CLASS_UNTAGGED, CLASS_UNBOUND)
#: The classes a post row holds when its cycle's cause is one of ``CAUSES``.
POST_CLASSES: Final[tuple[str, ...]] = (*CAUSES, CLASS_NOT_AUTHOR, CLASS_UNTAGGED, CLASS_UNBOUND)
#: The report lists at most this many threads: those with the most reaction posts, ties by thread id.
MAX_THREADS: Final = 20
#: The longest window the route serves, in hours (the journal keeps 14 days by default).
MAX_WINDOW_HOURS: Final = 168


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole > 0 else None


def _zeros(classes: tuple[str, ...]) -> dict[str, int]:
    return {cls: 0 for cls in classes}


def _add(counts: dict[str, int], cls: str, n: int) -> None:
    counts[cls] = counts.get(cls, 0) + n


def cycle_counts(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Crew-wide cycles by cause and by ``cause/sub_kind`` (the cause alone when it has no sub-kind)."""
    by_class = _zeros(CAUSES)
    by_sub_kind: dict[str, int] = {}
    for row in rows:
        _add(by_class, row["cause"], row["cycles"])
        key = f"{row['cause']}/{row['sub_kind']}" if row["sub_kind"] else row["cause"]
        _add(by_sub_kind, key, row["cycles"])
    return {"total": sum(by_class.values()), "by_class": by_class, "by_sub_kind": dict(sorted(by_sub_kind.items()))}


def token_shares(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Crew-wide tokens, calls, chains and token share by class."""
    tokens = _zeros(TOKEN_CLASSES)
    calls = _zeros(TOKEN_CLASSES)
    chains = _zeros(TOKEN_CLASSES)
    estimated = 0
    for row in rows:
        _add(tokens, row["cls"], row["tokens"])
        _add(calls, row["cls"], row["calls"])
        _add(chains, row["cls"], row["chains"])
        estimated += row["estimated_tokens"]
    total = sum(tokens.values())
    by_class = {
        cls: {"tokens": tokens[cls], "calls": calls[cls], "chains": chains[cls], "share": _ratio(tokens[cls], total)}
        for cls in tokens
    }
    return {"total_tokens": total, "estimated_tokens": estimated, "by_class": by_class}


def agent_shares(token_rows: list[dict[str, Any]], cycle_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per agent, ordered by id: its type, tokens and token share by class over its own total, and cycles by cause."""
    agents: dict[str, dict[str, Any]] = {}

    def entry(agent_id: str) -> dict[str, Any]:
        return agents.setdefault(
            agent_id,
            {"agent_id": agent_id, "agent_type": "", "tokens": _zeros(TOKEN_CLASSES), "cycles": _zeros(CAUSES)},
        )

    for row in token_rows:
        agent = entry(row["agent_id"])
        agent["agent_type"] = max(agent["agent_type"], row["agent_type"])
        _add(agent["tokens"], row["cls"], row["tokens"])
    for row in cycle_rows:
        _add(entry(row["agent_id"])["cycles"], row["cause"], row["cycles"])
    report: list[dict[str, Any]] = []
    for agent_id in sorted(agents):
        agent = agents[agent_id]
        total = sum(agent["tokens"].values())
        shares = {cls: _ratio(n, total) for cls, n in agent["tokens"].items()}
        report.append({**agent, "total_tokens": total, "share": shares})
    return report


def loop_gain(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Posts by class, loop gain overall, and per thread for the ``MAX_THREADS`` threads with most reaction posts."""
    by_class = _zeros(POST_CLASSES)
    threads: dict[str, list[int]] = {}
    with_trigger = 0
    for row in rows:
        cls, n = row["cls"], row["posts"]
        _add(by_class, cls, n)
        counts = threads.setdefault(row["thread_id"], [0, 0])
        counts[0] += n
        if cls == CAUSE_REACTION:
            counts[1] += n
            with_trigger += row["with_trigger"]
    posts = sum(by_class.values())
    reactions = by_class[CAUSE_REACTION]
    ranked = sorted((item for item in threads.items() if item[1][1] > 0), key=lambda item: (-item[1][1], item[0]))
    return {
        "posts": {"total": posts, "by_class": by_class},
        "loop_gain": {
            "g": _ratio(reactions, posts),
            "reaction_posts": reactions,
            "posts": posts,
            "reaction_posts_with_trigger": with_trigger,
        },
        "threads": [
            {"thread_id": thread_id, "posts": n, "reaction_posts": r, "g": _ratio(r, n)}
            for thread_id, (n, r) in ranked[:MAX_THREADS]
        ],
        "threads_with_reactions": len(ranked),
    }


def crew_attention_report(counts: dict[str, Any] | None, *, since: float, until: float) -> dict[str, Any]:
    """The route's body for ``counts`` (``get_crew_attention_counts``'s result); ``available`` False for None."""
    window = {"since": since, "until": until}
    if counts is None:
        return {"available": False, "window": window}
    return {
        "available": True,
        "window": window,
        "held_since": counts["held_since"],
        "cycles": cycle_counts(counts["cycles"]),
        "tokens": token_shares(counts["tokens"]),
        "agents": agent_shares(counts["tokens"], counts["cycles"]),
        **loop_gain(counts["posts"]),
    }


# -- AD-1393 S2b (#1973): recording coverage, reply share and latency to the Captain ---------------------------------

#: Authors whose posts are not crew replies: the Captain's id (code also posts under it), the system's, and none.
NOT_CREW_AUTHORS: Final[tuple[str, ...]] = ("captain", "system", "")
#: The most Captain posts, and the most direct-message cycles, one window reads.
MAX_LATENCY_ROWS: Final = 2000
#: Seconds in a UTC day: day number n starts at n * DAY_SECONDS.
DAY_SECONDS: Final = 86400


def _nearest_rank(ordered: list[float], fraction: float) -> float:
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def latency_summary(values: list[float]) -> dict[str, Any]:
    """The count, median, 90th percentile (nearest rank) and maximum of ``values``, in seconds rounded to 3 places.

    The three are None when ``values`` is empty.
    """
    ordered = sorted(values)
    if not ordered:
        return {"count": 0, "median": None, "p90": None, "max": None}
    return {
        "count": len(ordered),
        "median": round(_nearest_rank(ordered, 0.5), 3),
        "p90": round(_nearest_rank(ordered, 0.9), 3),
        "max": round(ordered[-1], 3),
    }


def coverage(spoken: dict[str, Any] | None, recorded: dict[str, Any] | None) -> dict[str, Any]:
    """Per UTC day and over the window: the Ward Room's posts and threads against the journal's ``cycle_posts`` rows.

    A coverage ratio is recorded over the Ward Room's count, None when that count is 0. Unavailable unless both counts
    are given. A ``cycle_posts`` kind other than post or thread is counted under ``recorded_other``.

    The counts do not match ids: each store's rows are counted by that store's own stamp. The Ward Room's is taken
    before the post's write; the journal's is the post-created or thread-created event's, taken after the commit. A
    post or thread made within that gap before a UTC midnight counts on the earlier day in the Ward Room and on the
    later day in the journal, so each of those days is off by one and a day's ratio can read low or above 1; when both
    stamps are in the window, the totals count it once on each side. One made within that gap before the window's
    start counts in the journal's totals only.
    """
    if spoken is None or recorded is None:
        return {"available": False}
    names = ("ward_room_posts", "recorded_posts", "ward_room_threads", "recorded_threads", "recorded_other")
    days: dict[int, dict[str, int]] = {}

    def day(number: int) -> dict[str, int]:
        return days.setdefault(number, {name: 0 for name in names})

    for row in spoken["posts_by_day"]:
        day(row["day"])["ward_room_posts"] += row["count"]
    for row in spoken["threads_by_day"]:
        day(row["day"])["ward_room_threads"] += row["count"]
    for row in recorded["recorded_by_day"]:
        key = {KIND_POST: "recorded_posts", KIND_THREAD: "recorded_threads"}.get(row["kind"], "recorded_other")
        day(row["day"])[key] += row["count"]

    def ratios(counts: dict[str, int]) -> dict[str, Any]:
        return {
            **counts,
            "post_coverage": _ratio(counts["recorded_posts"], counts["ward_room_posts"]),
            "thread_coverage": _ratio(counts["recorded_threads"], counts["ward_room_threads"]),
        }

    totals = {name: sum(counts[name] for counts in days.values()) for name in names}
    return {
        "available": True,
        "days": [{"day_start": number * DAY_SECONDS, **ratios(days[number])} for number in sorted(days)],
        "totals": ratios(totals),
    }


def reply_share(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Each crew author's share of the window's replies (posts not deleted), most first (ties by id), and the share
    of the three with the most. Authors in ``NOT_CREW_AUTHORS`` are left out of the counts and the total."""
    counts: dict[str, int] = {}
    for row in rows:
        if row["author_id"] not in NOT_CREW_AUTHORS:
            _add(counts, row["author_id"], row["replies"])
    total = sum(counts.values())
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return {
        "available": True,
        "total": total,
        "authors": len(ranked),
        "top3_share": _ratio(sum(n for _, n in ranked[:3]), total),
        "agents": [{"author_id": author, "replies": n, "share": _ratio(n, total)} for author, n in ranked],
    }


def captain_post_latency(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The Captain's posts in the window, how many drew a crew reply, and the latency to the first reply and to the
    first reply the Captain voted up. ``capped`` is True when the read stopped at ``MAX_LATENCY_ROWS``."""
    replies = [row["first_reply_at"] - row["created_at"] for row in rows if row["first_reply_at"] is not None]
    endorsed = [row["first_endorsed_at"] - row["created_at"] for row in rows if row["first_endorsed_at"] is not None]
    return {
        "available": True,
        "posts": len(rows),
        "answered": len(replies),
        "unanswered": len(rows) - len(replies),
        "first_reply_s": latency_summary(replies),
        "first_endorsed_reply_s": latency_summary(endorsed),
        "capped": len(rows) >= MAX_LATENCY_ROWS,
    }


def direct_message_latency(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The window's ``priority``/``dm`` cycles: duration (start to end) and queue wait (intent creation to start, for
    rows that hold a creation time). ``capped`` is True when the read stopped at ``MAX_LATENCY_ROWS``."""
    durations = [row["ended_at"] - row["started_at"] for row in rows]
    waits = [row["started_at"] - row["intent_created_at"] for row in rows if row["intent_created_at"] > 0]
    return {
        "available": True,
        "cycles": len(rows),
        "duration_s": latency_summary(durations),
        "queue_wait_s": latency_summary(waits),
        "without_created_at": len(rows) - len(waits),
        "capped": len(rows) >= MAX_LATENCY_ROWS,
    }


def conversation_report(
    spoken: dict[str, Any] | None, recorded: dict[str, Any] | None, *, since: float, until: float,
) -> dict[str, Any]:
    """The body of ``GET /api/journal/crew-attention/conversation`` for the Ward Room's counts (``spoken``) and the
    journal's (``recorded``); a section whose store gave None is ``{"available": False}``."""
    return {
        "window": {"since": since, "until": until},
        "coverage": coverage(spoken, recorded),
        "replies": reply_share(spoken["replies_by_author"]) if spoken is not None else {"available": False},
        "captain_posts": captain_post_latency(spoken["captain_posts"]) if spoken is not None else {"available": False},
        "direct_messages": (
            direct_message_latency(recorded["dm_cycles"]) if recorded is not None else {"available": False}
        ),
    }
