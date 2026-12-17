# AD-1393 S2a (#1973, slice 2a of AD-1393): the crew attention metrics of a window, read from the journal and served read-only

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16
**Status:** ready for review. **Base:** origin/main `847b510fb0fa92572d49797766aabd7588805421`. **Dependencies:** AD-1393 S1a and S1b (merged in #2120, merge commit `690250a6`: `cycle_causes`, `cycle_posts`, `trigger_post_id`); BF-1048 (#2122, a break in the baseline, B5). **Builds after:** AD-1426 S1 (#2074). **Estimated size:** about 300 lines of code (journal 85, new module 150, route 25, trackers 20) and about 300 lines of tests. **Estimated tests:** 17 new functions, 21 cases, in `tests/test_ad1393_s2a_crew_attention_metrics.py`; no existing test changes.
**Allocates:** no AD or BF number (AD-1393 is #1973; ceiling AD-1432 from `scripts/ad_ceiling.py`, 2026-12-16).

## 0. The slicing of what is left of #1973

The decision of 2026-12-09 09:04Z on #1973 named S1a, S1b (merged) and "S2 + S3 (one batch): the metrics API with an `untagged` count; the shadow policy and its replay". S1b's D7 moved the daily reconciliation into S2. S2 and S3 together exceed the 600-line guide several times over, so they are cut into four slices, each one testable change, in this order:

| Slice | What it changes | Size (code + tests) | Default |
|---|---|---|---|
| **S2a (this contract)** | `CognitiveJournal.get_crew_attention_counts` (SELECT only); new pure `cognitive/crew_attention_metrics.py`; `GET /api/journal/crew-attention`: cycles by cause, token share by class crew-wide and per agent (with `untagged` and `unbound`), posts by the class of the cycle that made them, loop gain *g* overall and per thread, the oldest row each table holds | about 600 | read-only; no setting |
| S2b | recording coverage (a windowed Ward Room count of posts and threads per day against `cycle_posts`, S1b D7); per-agent reply share and top-3 concentration; latency from a Captain post to the first crew reply, and of the Captain's DMs (cycle start to end, plus the wait from `intent_created_at`) | about 500 | read-only |
| S3a | the pure, synchronous `AttentionPolicy.evaluate(ledger, would_be)` with the three-class ledger and AD-1396's rules at provisional parameters; a `crew_attention_shadow` table; the two hooks (the router after its guards, `_think_for_agent` after the duty-or-free choice) behind a setting that defaults off; dispatch identical with the setting on or off | about 580 | setting off; shadow only |
| S3b | the replay of the policy over S1's rows for any parameter set; the would-block report by thread on the same router; self-initiated multi-turn activities v1 (games and conversations, per decision 5 of 2026-11-30) | about 520 | read-only |

S2a and S2b may go as one batch, as S3a and S3b may; S3a's hook anchors (`ward_room_router.py` after the guards, `proactive.py` after the duty-or-free choice) are re-verified when S3a is drafted. Turning the S3a setting on is a separate decision when S3a merges.

## 1. Problem

S1a and S1b record why each cycle ran (`cycle_causes`, `journal.py:188-208`) and which cycle made each post (`cycle_posts`, `journal.py:215-227`), but no code reads them back: outside the journal's two INSERTs (`journal.py:585`, `:612`) and its prune (`:399-451`), no `src/` line names either table (AV1). The issue's measures (loop gain, token share by class) are therefore available only through hand-written SQL on the live database. The journal's existing token reads group by model, tier, agent or intent (`get_token_usage_by`, `journal.py:1044-1089`, its whitelist `:1054`), not by cause.

## 2. Solution

- **`cognitive/journal.py`:** one new read, `get_crew_attention_counts(since, until)`: four SELECT statements on the journal's own connection (no INSERT, UPDATE or DELETE): three `GROUP BY` statements over the window `[since, until)` and one table-wide `MIN` statement. Returns plain dicts, or None without a started journal or when a statement raises an Exception.
- **New `cognitive/crew_attention_metrics.py`:** pure functions that turn those counts into the report (shares, loop gain, the thread ranking). The module imports no clock and no I/O library (section 7, Section 2), so S3b's replay report can call them on replayed counts.
- **`routers/journal.py`:** `GET /api/journal/crew-attention?hours=N` (an int from 1 to 168, default 24) under the existing router (`routers/journal.py:14`).

Heavier designs not taken:
- **Aggregating in Python over raw rows.** Moves up to a week of journal rows (one per model call) across the connection; SQL `GROUP BY` returns tens of rows per window.
- **A second, read-only database connection** for the metrics. It would add a `db-connect` site to the architecture baseline and a connection lifecycle; the read is on demand, not on a cycle's path (B1 records the cost question).
- **A cached or scheduled metrics table.** A writer task and its state for numbers the Captain reads a few times a day.
- **A UI page.** The issue asks for the API; `ui/` is out of scope (decision 5 of 2026-11-30: "backend only").

## 3. Decisions

- **D1 Classes.** A journal call and a post take the cause of the cycle whose id they carry (`journal.correlation_id`, `cycle_posts.cycle_id`; both are the id `bind_cycle`/`cycle_scope` bind, `cycle_trace.py:62`, `:82`). Two classes cover ids with no cause: `untagged` (a non-empty id with no `cycle_causes` row) and `unbound` (the id ""). A post adds `not_author`: its cycle's agent is not its author (S1b D2, `cycle_posts.py:15-17`). The SQL returns these words; the module's constants `TOKEN_CLASSES` and `POST_CLASSES` list them, and J1 and J4 assert that each class the SQL returns is in those lists.
- **D2 What `untagged` holds.** Recorded sources of a non-empty id with no cause row: an HXI entry (`entry_scope(..., kind="hxi_post")`, `routers/wardroom.py:283`), a dispatched work-item run (`cognitive_agent.py:2485`), consultations and a perceive outside a bound cycle (DECISIONS.md:356), a cycle cancelled during its lifecycle (S1a, DECISIONS.md:357), and a cycle still running at the time of the query (its row is written when the lifecycle returns, `cognitive_agent.py:7871`). The report does not split them; S2b's coverage and the per-agent list let a reader see where they sit. The decision of 2026-11-30 (decision 2: "the report counts journal cycle ids with no cause row as `untagged`") is met by the `chains` count of the `untagged` class.
- **D3 Windows.** A call is in the window by `journal.timestamp`, a cycle by `started_at`, a post by `created_at`; each lower bound is inclusive and each upper bound exclusive. A call takes its cycle's class whenever the cycle started (J2): a cycle that began before the window still classes its calls inside it.
- **D4 Loop gain.** `g` = the window's reaction posts / the window's posts, where a reaction post is one whose cycle's cause is `reaction` and whose author is that cycle's agent; `None` with no post. This is the research report's measure ("reaction posts caused per post, by causal tags", `crew-attention-budget-research.md:86`) and the aggregate form of a branching ratio. `reaction_posts_with_trigger` counts the reaction posts whose cycle row names its trigger post; a reaction to a new thread has none, because the router passes "" for a thread (S1b, section 2 of its contract). Per thread, `g` is computed the same way within the thread; the report lists the 20 threads with the most reaction posts (ties by thread id) and counts all threads that hold one.
- **D5 Shares.** A token share is a class's tokens over the window's total of uncached journal tokens, `untagged` and `unbound` included (`j.cached = 0` in the SQL, as `get_token_usage_by` filters, `journal.py:1058`); `None` when the total is 0. Ratios are rounded to 4 places. `estimated_tokens` sums the rows BF-901 marks `estimated` (`journal.py:46`, `:488`). `chains` counts distinct non-empty ids per agent and class, and the crew-wide figure sums those.
- **D6 Window bound.** 1 to 168 hours (`MAX_WINDOW_HOURS`), validated by FastAPI (`Query(24, ge=1, le=...)`, the pattern at `routers/faults.py:266`); the journal keeps 14 days and 500,000 rows by default (`config_models/emergence.py:381-382`). `held_since` reports each table's oldest row, so a reader can see when the row cap has cut a window shorter than asked.
- **D7 Failure.** Log-and-degrade, as the journal's other reads (`journal.py:1087-1089`): without a started journal, or when a statement raises an Exception, `get_crew_attention_counts` returns None (logged at DEBUG) and the route returns `available: false` with its window. The route has no `try` of its own.
- **D8 Layers and architecture.** `crew_attention_metrics` imports `cycle_cause` (for `CAUSES`, `CAUSE_REACTION`); `journal` imports nothing from it; `routers/journal.py` imports it. `routers` is an unranked package for the layer rule (`check_architecture_principles.py:80-85`). The slice adds no class to the new module (functions only), no task-creation site and no database connection; `CognitiveJournal` gains one method, and its baseline row freezes triggers, not magnitudes (`architecture-baseline.yaml:579-582`, `check_architecture_principles.py:42-58`), so the baseline does not change (AV4).
- **D9 No setting.** Read-only and on demand; gated by `cognitive_journal.enabled` through `runtime.cognitive_journal` (`runtime.py:1200`), which is None without a journal.
- **D10 Names.** `crew_attention`, not `attention` or `attention_budget`: the shell's `/attention` command (`experience/shell.py:74`) and the context token budget `_resolve_attention_budget` (`cognitive_agent.py:10918`) already use those words for other things (AV2).

## 4. Consumers

| Consumer | Effect |
|---|---|
| `GET /api/journal/crew-attention` (new) | The one caller of `get_crew_attention_counts` and `crew_attention_report` in this slice (AV3) |
| The journal's writers (`record`, `record_cycle_cause`, `record_cycle_post`) | Share the connection with the new read; a write awaits behind a read in flight on aiosqlite's worker thread (B1) |
| `/api/journal` routes `/stats`, `/tokens`, `/tokens/by`, `/decisions` | Unchanged; the new route is a new path |
| HXI (`ui/src`) | Calls no `/api/journal` path (AV3); unchanged |
| AD-1393 S2b, S3b | Will call the pure functions and add their own fields |

## 5. Interface

```python
# src/probos/cognitive/journal.py
async def get_crew_attention_counts(self, since: float, until: float) -> dict[str, Any] | None: ...
# -> {"tokens": [{"agent_id", "agent_type", "cls", "calls", "tokens", "estimated_tokens", "chains"}],
#     "cycles": [{"agent_id", "cause", "sub_kind", "cycles"}],
#     "posts":  [{"thread_id", "cls", "posts", "with_trigger"}],
#     "held_since": {"journal": float | None, "cycle_causes": float | None, "cycle_posts": float | None}}

# src/probos/cognitive/crew_attention_metrics.py
TOKEN_CLASSES, POST_CLASSES, MAX_THREADS (20), MAX_WINDOW_HOURS (168)
def cycle_counts(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def token_shares(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def agent_shares(token_rows: list[dict[str, Any]], cycle_rows: list[dict[str, Any]]) -> list[dict[str, Any]]: ...
def loop_gain(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def crew_attention_report(counts: dict[str, Any] | None, *, since: float, until: float) -> dict[str, Any]: ...
```

The route's body: `{"hours", "available", "window": {"since", "until"}, "held_since", "cycles", "tokens", "agents", "posts", "loop_gain", "threads", "threads_with_reactions"}`; with `available: false`, only `hours`, `available` and `window`.

## 6. Tests

`tests/test_ad1393_s2a_crew_attention_metrics.py`: 17 functions, 21 cases.

| Id | Test | Cases |
|---|---|---|
| A1 | `test_token_shares_cover_every_class_and_add_to_one` | 1 |
| A2 | `test_an_empty_window_gives_every_class_at_zero_and_null_ratios` | 1 |
| A3 | `test_loop_gain_is_reaction_posts_over_posts` | 1 |
| A4 | `test_threads_rank_by_reaction_posts_then_id_and_stop_at_the_limit` | 1 |
| A5 | `test_each_agent_gets_its_tokens_cycles_and_shares` | 1 |
| A6 | `test_a_class_outside_the_lists_is_kept_under_its_own_name` | 2 |
| A7 | `test_counts_that_are_unavailable_give_an_unavailable_report` | 1 |
| J1 | `test_each_uncached_call_in_the_window_takes_the_class_of_its_cycle` | 1 |
| J2 | `test_a_cycle_that_started_before_the_window_classes_its_calls_in_it` | 1 |
| J3 | `test_cycles_count_by_start_cause_and_sub_kind` | 1 |
| J4 | `test_a_post_takes_its_cycles_class_only_from_that_cycles_agent` | 1 |
| J5 | `test_the_held_since_times_are_each_tables_oldest_row` | 1 |
| J6 | `test_an_unstarted_journal_or_a_query_that_raises_gives_none` | 2 |
| H1 | `test_the_route_reports_the_last_hours_from_the_journal` | 1 |
| H2 | `test_hours_outside_one_to_168_are_refused` | 3 |
| H3 | `test_without_a_journal_the_route_reports_unavailable` | 1 |
| E1 | `test_a_reaction_to_a_reaction_recorded_by_the_s1_writers_gives_its_loop_gain_on_the_route` | 1 |

A real `CognitiveJournal` on `tmp_path`, the real router through httpx's `ASGITransport` in the test's own event loop (the pattern of `tests/test_ad1071_tts_pipelining.py:63-68`), and, in E1, S1a's `classify_cause` and `record_cycle_cause` and S1b's `cycle_post_listener`. E1 crosses the seam: a notification intent is classified and recorded by S1a's code, posts are recorded from runtime-shaped events by S1b's listener, and the loop gain is read back through the route. No LLM runs, nothing sleeps, no live data is read. J6's raising case sets the journal's connection attribute to a stub on a journal that was never started (the owning class's own test; no other way to make a SELECT raise without a second connection to the file).

## 7. Implementation

### Section 1: `src/probos/cognitive/journal.py`

SEARCH (matches once: `journal.py:1085-1091`):
```python
                for row in rows
            ]
        except Exception:
            logger.debug("Journal grouped query failed", exc_info=True)
            return []

    async def get_decision_points(
```
REPLACE:
```python
                for row in rows
            ]
        except Exception:
            logger.debug("Journal grouped query failed", exc_info=True)
            return []

    async def get_crew_attention_counts(self, since: float, until: float) -> dict[str, Any] | None:
        """AD-1393 S2a (#1973): grouped counts of the window ``[since, until)`` for the crew attention metrics.

        Four SELECT statements on this journal's connection; ``crew_attention_metrics`` turns the result into the report.

        * ``tokens``: uncached journal rows with ``timestamp`` in the window, by ``agent_id`` and class. The class is
          the cause of the cycle whose id the row carries as ``correlation_id`` (whenever that cycle started);
          ``untagged`` when the id has no ``cycle_causes`` row; ``unbound`` when the id is "". Columns ``agent_id``,
          ``agent_type`` (the group's greatest), ``cls``, ``calls``, ``tokens``, ``estimated_tokens`` (BF-901 rows
          marked ``estimated``) and ``chains`` (distinct non-empty ids).
        * ``cycles``: ``cycle_causes`` rows with ``started_at`` in the window, by ``agent_id``, ``cause`` and
          ``sub_kind``.
        * ``posts``: ``cycle_posts`` rows with ``created_at`` in the window, by ``thread_id`` and class: the cause of
          the cycle whose id the row holds when that cycle's agent is the post's author; ``not_author`` when it is
          another agent's cycle; ``untagged`` and ``unbound`` as above. ``with_trigger`` counts the group's posts made
          by their own agent's cycle whose row names a trigger post.
        * ``held_since``: the oldest ``timestamp``, ``started_at`` and ``created_at`` each table holds (None when empty).

        Returns None without a started journal, and None (logged at DEBUG) when a statement raises an Exception.
        Ids, classes, times and counts only: no text of a post, a prompt or a reply.
        """
        if not self._db:
            return None
        window = (since, until)
        try:
            cursor = await self._db.execute(
                """SELECT j.agent_id AS agent_id, MAX(j.agent_type) AS agent_type,
                          CASE WHEN j.correlation_id = '' THEN 'unbound'
                               WHEN c.cycle_id IS NULL THEN 'untagged'
                               ELSE c.cause END AS cls,
                          COUNT(*) AS calls,
                          COALESCE(SUM(j.total_tokens), 0) AS tokens,
                          COALESCE(SUM(CASE WHEN j.token_source = 'estimated' THEN j.total_tokens ELSE 0 END), 0)
                              AS estimated_tokens,
                          COUNT(DISTINCT NULLIF(j.correlation_id, '')) AS chains
                   FROM journal j LEFT JOIN cycle_causes c ON c.cycle_id = j.correlation_id
                   WHERE j.timestamp >= ? AND j.timestamp < ? AND j.cached = 0
                   GROUP BY j.agent_id, cls""",
                window,
            )
            tokens = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT agent_id, cause, sub_kind, COUNT(*) AS cycles
                   FROM cycle_causes
                   WHERE started_at >= ? AND started_at < ?
                   GROUP BY agent_id, cause, sub_kind""",
                window,
            )
            cycles = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT p.thread_id AS thread_id,
                          CASE WHEN p.cycle_id = '' THEN 'unbound'
                               WHEN c.cycle_id IS NULL THEN 'untagged'
                               WHEN c.agent_id != p.author_id THEN 'not_author'
                               ELSE c.cause END AS cls,
                          COUNT(*) AS posts,
                          COALESCE(SUM(CASE WHEN c.agent_id = p.author_id AND c.trigger_post_id != ''
                                            THEN 1 ELSE 0 END), 0) AS with_trigger
                   FROM cycle_posts p LEFT JOIN cycle_causes c ON c.cycle_id = p.cycle_id
                   WHERE p.created_at >= ? AND p.created_at < ?
                   GROUP BY p.thread_id, cls""",
                window,
            )
            posts = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT (SELECT MIN(timestamp) FROM journal) AS journal,
                          (SELECT MIN(started_at) FROM cycle_causes) AS cycle_causes,
                          (SELECT MIN(created_at) FROM cycle_posts) AS cycle_posts"""
            )
            held_since = dict(await cursor.fetchone())
        except Exception:
            logger.debug("AD-1393 S2a: crew attention counts query failed", exc_info=True)
            return None
        return {"tokens": tokens, "cycles": cycles, "posts": posts, "held_since": held_since}

    async def get_decision_points(
```

### Section 2: new `src/probos/cognitive/crew_attention_metrics.py`

```python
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

from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_REACTION, CAUSES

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
```

### Section 3: `src/probos/routers/journal.py`

SEARCH (matches once: `routers/journal.py:3-10`):
```python
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends

from probos.routers.deps import get_runtime
```
REPLACE:
```python
from __future__ import annotations

import logging
import time
from typing import Any

from fastapi import APIRouter, Depends, Query

from probos.cognitive.crew_attention_metrics import MAX_WINDOW_HOURS, crew_attention_report
from probos.routers.deps import get_runtime
```

SEARCH (matches once: `routers/journal.py:58-64`):
```python
    entries = await runtime.cognitive_journal.get_decision_points(
        agent_id=agent_id,
        min_latency_ms=min_latency_ms,
        failures_only=failures_only,
        limit=min(limit, 100),
    )
    return {"entries": entries}
```
REPLACE:
```python
    entries = await runtime.cognitive_journal.get_decision_points(
        agent_id=agent_id,
        min_latency_ms=min_latency_ms,
        failures_only=failures_only,
        limit=min(limit, 100),
    )
    return {"entries": entries}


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
```

### Section 4: new `tests/test_ad1393_s2a_crew_attention_metrics.py`

The file uses no pytest decorator that registers shared test state and no connection-ending call of its own: helpers are async context managers, and the journal ends with its own `stop()`. This keeps the substrings the repository's public-text scan rejects out of the file whatever that scan's scope (section 13).

```python
"""AD-1393 S2a (#1973): the crew attention metrics of a window, read from the journal and served on the API.

A real ``CognitiveJournal`` on ``tmp_path``, the real route through httpx's ASGI transport in the test's own loop, and,
in E1, S1a's and S1b's own writers. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_metrics import (
    MAX_THREADS,
    POST_CLASSES,
    TOKEN_CLASSES,
    crew_attention_report,
    loop_gain,
    token_shares,
)
from probos.cognitive.cycle_cause import CAUSES, CycleCause, classify_cause, record_cycle_cause
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.types import IntentMessage

ROUTE = "/api/journal/crew-attention"


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(cognitive_journal=journal)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _call(
    journal: CognitiveJournal, *, entry_id: str, at: float, agent_id: str = "a1", tokens: int = 100,
    cycle_id: str = "", cached: bool = False, source: str = "measured",
) -> None:
    await journal.record(
        entry_id=entry_id, timestamp=at, agent_id=agent_id, agent_type="crew", total_tokens=tokens,
        cached=cached, correlation_id=cycle_id, token_source=source,
    )


async def _cycle(
    journal: CognitiveJournal, *, cycle_id: str, agent_id: str, cause: str, started_at: float,
    sub_kind: str = "", trigger_post_id: str = "", ended_at: float | None = None,
) -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=agent_id, agent_type="crew",
        cause=CycleCause(cause=cause, sub_kind=sub_kind, trigger_post_id=trigger_post_id),
        started_at=started_at, ended_at=started_at + 1.0 if ended_at is None else ended_at, outcome="answered",
    )


async def _post(
    journal: CognitiveJournal, *, post_id: str, thread_id: str, author_id: str, cycle_id: str, at: float,
    kind: str = "post",
) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id=cycle_id, thread_id=thread_id, parent_id="", author_id=author_id,
        created_at=at,
    ))


def _token_row(
    cls: str, tokens: int, *, agent_id: str = "a1", calls: int = 1, chains: int = 1, estimated: int = 0,
) -> dict[str, Any]:
    return {"agent_id": agent_id, "agent_type": "crew", "cls": cls, "calls": calls, "tokens": tokens,
            "estimated_tokens": estimated, "chains": chains}


def _post_row(thread_id: str, cls: str, posts: int, with_trigger: int = 0) -> dict[str, Any]:
    return {"thread_id": thread_id, "cls": cls, "posts": posts, "with_trigger": with_trigger}


def _counts(
    tokens: list[dict[str, Any]] | None = None, cycles: list[dict[str, Any]] | None = None,
    posts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {"tokens": tokens or [], "cycles": cycles or [], "posts": posts or [],
            "held_since": {"journal": None, "cycle_causes": None, "cycle_posts": None}}


class _RaisingDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: cycle_posts")


# -- A: the pure report ------------------------------------------------------------------------------------------


def test_token_shares_cover_every_class_and_add_to_one() -> None:
    shares = token_shares([
        _token_row("reaction", 600, estimated=100), _token_row("duty", 200, agent_id="a2"),
        _token_row("untagged", 100), _token_row("unbound", 100, chains=0),
    ])
    assert shares["total_tokens"] == 1000 and shares["estimated_tokens"] == 100
    assert set(shares["by_class"]) == set(TOKEN_CLASSES)
    assert shares["by_class"]["reaction"] == {"tokens": 600, "calls": 1, "chains": 1, "share": 0.6}
    assert shares["by_class"]["untagged"]["share"] == 0.1 and shares["by_class"]["unbound"]["share"] == 0.1
    assert shares["by_class"]["free"] == {"tokens": 0, "calls": 0, "chains": 0, "share": 0.0}
    assert sum(c["share"] for c in shares["by_class"].values()) == pytest.approx(1.0)


def test_an_empty_window_gives_every_class_at_zero_and_null_ratios() -> None:
    report = crew_attention_report(_counts(), since=0.0, until=3600.0)
    assert report["available"] is True and report["window"] == {"since": 0.0, "until": 3600.0}
    assert report["cycles"] == {"total": 0, "by_class": {c: 0 for c in CAUSES}, "by_sub_kind": {}}
    assert report["tokens"]["total_tokens"] == 0
    assert all(c["share"] is None for c in report["tokens"]["by_class"].values())
    assert report["posts"] == {"total": 0, "by_class": {c: 0 for c in POST_CLASSES}}
    assert report["loop_gain"] == {"g": None, "reaction_posts": 0, "posts": 0, "reaction_posts_with_trigger": 0}
    assert report["threads"] == [] and report["threads_with_reactions"] == 0 and report["agents"] == []


def test_loop_gain_is_reaction_posts_over_posts() -> None:
    gain = loop_gain([
        _post_row("t1", "reaction", 3, with_trigger=2), _post_row("t1", "unbound", 1),
        _post_row("t2", "not_author", 2, with_trigger=1), _post_row("t2", "duty", 2),
    ])
    assert gain["posts"]["total"] == 8 and gain["posts"]["by_class"]["not_author"] == 2
    assert gain["loop_gain"] == {"g": 0.375, "reaction_posts": 3, "posts": 8, "reaction_posts_with_trigger": 2}
    assert gain["threads"] == [{"thread_id": "t1", "posts": 4, "reaction_posts": 3, "g": 0.75}]
    assert gain["threads_with_reactions"] == 1


def test_threads_rank_by_reaction_posts_then_id_and_stop_at_the_limit() -> None:
    rows = [_post_row(f"t{i:02d}", "reaction", 1) for i in range(MAX_THREADS + 5)]
    rows += [_post_row("t00", "free", 9), _post_row("t99", "reaction", 4), _post_row("t98", "reaction", 4)]
    rows += [_post_row("t97", "free", 9)]
    gain = loop_gain(rows)
    ids = [t["thread_id"] for t in gain["threads"]]
    assert len(ids) == MAX_THREADS
    assert ids[:2] == ["t98", "t99"] and ids[2:] == [f"t{i:02d}" for i in range(MAX_THREADS - 2)]
    assert gain["threads_with_reactions"] == MAX_THREADS + 7


def test_each_agent_gets_its_tokens_cycles_and_shares() -> None:
    report = crew_attention_report(_counts(
        tokens=[_token_row("reaction", 300, agent_id="a2"), _token_row("free", 100, agent_id="a2"),
                _token_row("unbound", 50, agent_id="a1")],
        cycles=[{"agent_id": "a2", "cause": "priority", "sub_kind": "captain", "cycles": 2},
                {"agent_id": "a2", "cause": "priority", "sub_kind": "mention", "cycles": 3},
                {"agent_id": "a3", "cause": "duty", "sub_kind": "", "cycles": 1}],
    ), since=0.0, until=1.0)
    assert [a["agent_id"] for a in report["agents"]] == ["a1", "a2", "a3"]
    agents = {a["agent_id"]: a for a in report["agents"]}
    assert agents["a2"]["total_tokens"] == 400 and agents["a2"]["share"]["reaction"] == 0.75
    assert agents["a2"]["cycles"]["priority"] == 5 and agents["a2"]["agent_type"] == "crew"
    assert agents["a3"]["total_tokens"] == 0 and agents["a3"]["share"]["duty"] is None
    assert agents["a3"]["cycles"]["duty"] == 1
    assert report["cycles"]["by_sub_kind"] == {"duty": 1, "priority/captain": 2, "priority/mention": 3}
    assert report["cycles"]["total"] == 6


@pytest.mark.parametrize("part", ["tokens", "posts"])
def test_a_class_outside_the_lists_is_kept_under_its_own_name(part: str) -> None:
    if part == "tokens":
        report = crew_attention_report(_counts(tokens=[_token_row("later", 10)]), since=0.0, until=1.0)
        assert report["tokens"]["by_class"]["later"]["tokens"] == 10 and report["tokens"]["total_tokens"] == 10
    else:
        report = crew_attention_report(_counts(posts=[_post_row("t1", "later", 2)]), since=0.0, until=1.0)
        assert report["posts"]["by_class"]["later"] == 2 and report["posts"]["total"] == 2


def test_counts_that_are_unavailable_give_an_unavailable_report() -> None:
    assert crew_attention_report(None, since=1.0, until=2.0) == {
        "available": False, "window": {"since": 1.0, "until": 2.0},
    }


# -- J: the journal's read ---------------------------------------------------------------------------------------


async def test_each_uncached_call_in_the_window_takes_the_class_of_its_cycle(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-r", agent_id="a1", cause="reaction", started_at=1000.0)
        await _cycle(journal, cycle_id="c-d", agent_id="a1", cause="duty", started_at=1200.0)
        await _call(journal, entry_id="1", at=1000.0, cycle_id="c-r", tokens=300, source="estimated")
        await _call(journal, entry_id="2", at=1150.0, cycle_id="c-r", tokens=100)
        await _call(journal, entry_id="3", at=1200.0, cycle_id="c-d", tokens=200)
        await _call(journal, entry_id="4", at=1300.0, cycle_id="no-row", tokens=50)
        await _call(journal, entry_id="5", at=1400.0, cycle_id="", tokens=25)
        await _call(journal, entry_id="6", at=1500.0, cycle_id="c-r", tokens=999, cached=True)
        await _call(journal, entry_id="7", at=999.0, cycle_id="c-r", tokens=999)
        await _call(journal, entry_id="8", at=2000.0, cycle_id="c-r", tokens=999)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    rows = {row["cls"]: row for row in counts["tokens"]}
    assert set(rows) == {"reaction", "duty", "untagged", "unbound"} and set(rows) <= set(TOKEN_CLASSES)
    assert rows["reaction"] == {"agent_id": "a1", "agent_type": "crew", "cls": "reaction", "calls": 2,
                                "tokens": 400, "estimated_tokens": 300, "chains": 1}
    assert rows["duty"]["tokens"] == 200
    assert rows["untagged"]["tokens"] == 50 and rows["untagged"]["chains"] == 1
    assert rows["unbound"]["tokens"] == 25 and rows["unbound"]["chains"] == 0


async def test_a_cycle_that_started_before_the_window_classes_its_calls_in_it(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-f", agent_id="a1", cause="free", started_at=900.0, ended_at=1100.0)
        await _call(journal, entry_id="1", at=1050.0, cycle_id="c-f", tokens=70)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    assert [(r["cls"], r["tokens"]) for r in counts["tokens"]] == [("free", 70)]
    assert counts["cycles"] == []


async def test_cycles_count_by_start_cause_and_sub_kind(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="1", agent_id="a1", cause="priority", sub_kind="captain", started_at=1000.0)
        await _cycle(journal, cycle_id="2", agent_id="a1", cause="priority", sub_kind="captain", started_at=1500.0)
        await _cycle(journal, cycle_id="3", agent_id="a1", cause="priority", sub_kind="mention", started_at=1600.0)
        await _cycle(journal, cycle_id="4", agent_id="a2", cause="reaction", started_at=1700.0)
        await _cycle(journal, cycle_id="5", agent_id="a2", cause="reaction", started_at=2000.0)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    got = sorted((r["agent_id"], r["cause"], r["sub_kind"], r["cycles"]) for r in counts["cycles"])
    assert got == [("a1", "priority", "captain", 2), ("a1", "priority", "mention", 1), ("a2", "reaction", "", 1)]


async def test_a_post_takes_its_cycles_class_only_from_that_cycles_agent(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-a", agent_id="a1", cause="reaction", trigger_post_id="p0", started_at=1100.0)
        await _cycle(journal, cycle_id="c-b", agent_id="a2", cause="reaction", started_at=1100.0)
        await _post(journal, post_id="p1", thread_id="t1", author_id="a1", cycle_id="c-a", at=1200.0)
        await _post(journal, post_id="p2", thread_id="t1", author_id="a2", cycle_id="c-b", at=1210.0)
        await _post(journal, post_id="p3", thread_id="t1", author_id="system", cycle_id="c-a", at=1220.0)
        await _post(journal, post_id="t2", thread_id="t2", author_id="captain", cycle_id="hxi-entry", at=1230.0,
                    kind="thread")
        await _post(journal, post_id="p5", thread_id="t2", author_id="a3", cycle_id="", at=1240.0)
        await _post(journal, post_id="p6", thread_id="t2", author_id="a1", cycle_id="c-a", at=2000.0)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    got = sorted((r["thread_id"], r["cls"], r["posts"], r["with_trigger"]) for r in counts["posts"])
    assert got == [("t1", "not_author", 1, 0), ("t1", "reaction", 2, 1), ("t2", "unbound", 1, 0),
                   ("t2", "untagged", 1, 0)]
    assert {r["cls"] for r in counts["posts"]} <= set(POST_CLASSES)


async def test_the_held_since_times_are_each_tables_oldest_row(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        empty = await journal.get_crew_attention_counts(0.0, 1.0)
        await _call(journal, entry_id="1", at=500.0)
        await _call(journal, entry_id="2", at=400.0)
        await _cycle(journal, cycle_id="c", agent_id="a1", cause="free", started_at=600.0)
        await _post(journal, post_id="p", thread_id="t", author_id="a1", cycle_id="c", at=700.0)
        counts = await journal.get_crew_attention_counts(0.0, 1.0)
    assert empty is not None and counts is not None
    assert empty["held_since"] == {"journal": None, "cycle_causes": None, "cycle_posts": None}
    assert counts["held_since"] == {"journal": 400.0, "cycle_causes": 600.0, "cycle_posts": 700.0}


@pytest.mark.parametrize("case", ["unstarted", "raises"])
async def test_an_unstarted_journal_or_a_query_that_raises_gives_none(
    tmp_path: Path, case: str, caplog: Any,
) -> None:
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    if case == "raises":
        journal._db = _RaisingDb()  # the owning class's own test: a SELECT that raises, on a journal never started
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.journal"):
        assert await journal.get_crew_attention_counts(0.0, 1.0) is None
    assert ("AD-1393 S2a" in caplog.text) is (case == "raises")
```

J6 annotates `caplog` as `Any`, so pytest's own class name for it does not enter the file (rule (b) below, section 13).

```python
# -- H: the route ------------------------------------------------------------------------------------------------


async def test_the_route_reports_the_last_hours_from_the_journal(tmp_path: Path) -> None:
    now = time.time()
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c", agent_id="a1", cause="duty", started_at=now - 7200.0)
        await _call(journal, entry_id="1", at=now - 7200.0, cycle_id="c", tokens=40)
        await _call(journal, entry_id="2", at=now - 4 * 3600.0, cycle_id="c", tokens=999)
        async with _client(journal) as client:
            response = await client.get(ROUTE, params={"hours": 3})
            default = await client.get(ROUTE)
    body = response.json()
    assert response.status_code == 200 and body["hours"] == 3 and body["available"] is True
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(3 * 3600.0)
    assert body["window"]["until"] >= now
    assert body["tokens"]["total_tokens"] == 40 and body["cycles"]["by_class"]["duty"] == 1
    assert default.json()["hours"] == 24 and default.json()["tokens"]["total_tokens"] == 1039


@pytest.mark.parametrize("hours", ["0", "169", "x"])
async def test_hours_outside_one_to_168_are_refused(tmp_path: Path, hours: str) -> None:
    async with _journal(tmp_path) as journal, _client(journal) as client:
        response = await client.get(ROUTE, params={"hours": hours})
    assert response.status_code == 422


async def test_without_a_journal_the_route_reports_unavailable() -> None:
    async with _client(None) as client:
        response = await client.get(ROUTE)
    body = response.json()
    assert response.status_code == 200 and body["available"] is False and body["hours"] == 24
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(24 * 3600.0)
    assert set(body) == {"hours", "available", "window"}


# -- E: across S1a, S1b and the route ----------------------------------------------------------------------------


def _event(event_type: EventType, at: float, **data: str) -> dict[str, Any]:
    return {"type": event_type.value, "timestamp": at, "data": dict(data)}


async def _reaction(journal: CognitiveJournal, cycle_id: str, agent_id: str, *, trigger_post_id: str, at: float) -> None:
    intent = IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "t1", "trigger_post_id": trigger_post_id, "author_id": "a0"},
    )
    cause = classify_cause(intent)
    assert cause.cause == "reaction" and cause.trigger_post_id == trigger_post_id
    await record_cycle_cause(journal, cycle_id=cycle_id, agent_id=agent_id, agent_type="crew", cause=cause,
                             started_at=at, ended_at=at + 5.0, outcome="answered")


async def test_a_reaction_to_a_reaction_recorded_by_the_s1_writers_gives_its_loop_gain_on_the_route(
    tmp_path: Path,
) -> None:
    t = time.time() - 600.0
    async with _journal(tmp_path) as journal:
        record_post = cycle_post_listener(journal)
        await record_post(_event(EventType.WARD_ROOM_THREAD_CREATED, t, thread_id="t1", author_id="a0", cycle_id=""))
        await _reaction(journal, "c-a", "a1", trigger_post_id="", at=t + 10.0)
        await record_post(_event(EventType.WARD_ROOM_POST_CREATED, t + 20.0, post_id="p1", thread_id="t1",
                                 author_id="a1", cycle_id="c-a"))
        await _reaction(journal, "c-b", "a2", trigger_post_id="p1", at=t + 30.0)
        await record_post(_event(EventType.WARD_ROOM_POST_CREATED, t + 40.0, post_id="p2", thread_id="t1",
                                 author_id="a2", cycle_id="c-b"))
        await _call(journal, entry_id="1", at=t + 15.0, agent_id="a1", cycle_id="c-a", tokens=300)
        await _call(journal, entry_id="2", at=t + 35.0, agent_id="a2", cycle_id="c-b", tokens=100)
        await _call(journal, entry_id="3", at=t + 50.0, agent_id="ship", cycle_id="", tokens=100)
        async with _client(journal) as client:
            body = (await client.get(ROUTE, params={"hours": 1})).json()
    assert body["loop_gain"] == {"g": 0.6667, "reaction_posts": 2, "posts": 3, "reaction_posts_with_trigger": 1}
    assert body["threads"] == [{"thread_id": "t1", "posts": 3, "reaction_posts": 2, "g": 0.6667}]
    assert body["posts"]["by_class"]["unbound"] == 1 and body["posts"]["by_class"]["reaction"] == 2
    assert body["tokens"]["by_class"]["reaction"]["share"] == 0.8
    assert body["tokens"]["by_class"]["unbound"]["share"] == 0.2
    assert body["cycles"]["by_class"]["reaction"] == 2
```

### Section 5: trackers

`PROGRESS.md`, after the AD-1393 S1b entry (`PROGRESS.md:393-395`):

```markdown
**AD-1393 S2a (2026-12-NN), #1973 -- the crew attention metrics of a window are served read-only at `GET /api/journal/crew-attention?hours=N`: cycles by cause, token share by class crew-wide and per agent, posts by the class of the cycle that made them, and loop gain overall and per thread.**
- **The change.** `CognitiveJournal.get_crew_attention_counts(since, until)`: three windowed GROUP BY statements and one table-wide MIN statement (no write). New `cognitive/crew_attention_metrics.py`: pure functions for the shares, loop gain (reaction posts over posts; a post counts for its cycle's class when its author is that cycle's agent) and the 20 threads with the most reaction posts. A call or post whose id has no cycle row is `untagged`, one with no id `unbound`, and both stay in the token total. `hours` is 1 to 168; `held_since` gives each table's oldest row.
- **Not in this change.** Recording coverage against the Ward Room, reply share and the Captain-reply latency (S2b); the shadow policy (S3a); the replay and would-block report (S3b). No setting; no UI; the crew sees no change. Guard `tests/test_ad1393_s2a_crew_attention_metrics.py` (17 tests, 21 cases). Contract `prompts/ad-1393-s2a-crew-attention-metrics.md`.
```

`DECISIONS.md`, after the AD-1393 S1b block (`DECISIONS.md:360-365`):

```markdown
### AD-1393 S2a -- the crew attention metrics of a window, read-only on the journal router (2026-12-NN, #1973)

- *Scope.* `cognitive/journal.py` (`get_crew_attention_counts`); new `cognitive/crew_attention_metrics.py`; `routers/journal.py` (`GET /api/journal/crew-attention`); new `tests/test_ad1393_s2a_crew_attention_metrics.py`. Contract `prompts/ad-1393-s2a-crew-attention-metrics.md`.
- *Slicing.* What is left of #1973 goes as S2a (this), S2b (recording coverage, reply share, Captain-reply latency), S3a (the shadow policy, behind a setting that defaults off) and S3b (replay, would-block report, multi-turn activities).
- *Definitions.* Loop gain is reaction posts over posts in the window, a reaction post being one made by its own agent's `reaction` cycle. Token share is over the window's uncached journal tokens with `untagged` and `unbound` kept in the total. Aggregation is SQL `GROUP BY` on the journal's connection; rejected: aggregating raw rows in Python, a second read connection, a cached metrics table, a UI page.
- *Names.* `crew_attention`, because the shell's `/attention` command and the agent's context token budget (AD-1028) use those words for other things.
- *Baseline.* The figures move at two deploys that are not crew behaviour: S1's (2026-12-09) and BF-1048's (#2119, the first boot after 2026-12-10 01:06Z). A reader splits windows at those boots.
```

The Builder writes the merge date for `NN`. No `roadmap.md` row (not a BF).

## 8. Mutation table

The campaign of record runs on the frozen candidate (this drafting call ran no test). Each mutant is one edit to the candidate; each is killed by the test named.

| Id | Mutant | Killed by |
|---|---|---|
| M1 | tokens SQL: the `untagged` WHEN before the `unbound` WHEN | J1 |
| M2 | tokens SQL: drop `AND j.cached = 0` | J1 |
| M3 | tokens SQL: `j.timestamp < ?` to `<=` | J1 |
| M4 | tokens SQL: `j.timestamp >= ?` to `>` | J1 |
| M5 | tokens SQL: the join also requires `c.started_at >= 1000` (a cycle started in the window) | J2 |
| M6 | cycles SQL: filter on `ended_at` instead of `started_at` | J2 |
| M7 | posts SQL: drop the `not_author` WHEN | J4 |
| M8 | posts SQL: `with_trigger` without `c.agent_id = p.author_id` | J4 |
| M9 | `held_since`: `cycle_causes` and `cycle_posts` swapped | J5 |
| M10 | `except Exception` returns `{}` instead of None | J6[raises] |
| M11 | `_ratio` returns 0.0 for a whole of 0 | A2 |
| M12 | `token_shares` total excludes `untagged` and `unbound` | A1 |
| M13 | `loop_gain` counts `not_author` as a reaction | A3 |
| M14 | thread ranking by posts instead of reaction posts | A4 |
| M15 | thread ties ordered by id descending | A4 |
| M16 | no `[:MAX_THREADS]` | A4 |
| M17 | `_add` assigns instead of adding | A5 |
| M18 | `agent_shares` divides by the crew-wide total | A5 |
| M19 | `crew_attention_report(None)` returns `available: True` | A7 |
| M20 | route: `hours * 60.0` | H1 |
| M21 | route: no `le=MAX_WINDOW_HOURS` | H2[169] |
| M22 | route: `if journal else None` dropped | H3 |

## 9. Phases, focused command and gate

1. **P0** `git rev-parse HEAD` is a descendant of `847b510f`; each SEARCH block of section 7 matches exactly once.
2. **P1** Section 1; run J1 to J6.
3. **P2** Section 2; run A1 to A7.
4. **P3** Section 3; run H1 to H3 and E1.
5. **P4** Section 5 (trackers).
6. **P5** Focused command, then the mutation campaign of section 8 on the frozen files (record the base tree and each file's sha256).

Focused command (the changed slice and its immediate consumers):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1393_s2a_crew_attention_metrics.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad1393_s1b_cycle_posts.py tests/test_cognitive_journal.py tests/test_bf901_s2_journal_token_provenance.py tests/test_ad700b_journal_level_tag.py tests/test_ad1270b_architecture_fitness.py -q -n 0
```

Broad gate, once, by the orchestrator after review and the local commit: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad1393-s2a --receipt logs/gates/ad1393-s2a.receipt.json` (selection per **Selected gate status** in `.github/agents/orchestrator.agent.md`).

Restart: needed for the new route (the Captain's). `ui/`: none. Schema: none.

## 10. Review properties (for the Diff Reviewer)

1. `get_crew_attention_counts` issues SELECT statements only, on `self._db`; the slice adds no INSERT, UPDATE, DELETE, task-creation site or connection.
2. Each class word the SQL can return is in `TOKEN_CLASSES` or `POST_CLASSES` (J1, J4), and the CASE order puts `unbound` before `untagged`.
3. The window bounds are `>=` lower and `<` upper in all three windowed statements; the token join does not filter on the cycle's start.
4. A post counts for a cycle's class, and for `with_trigger`, only when `c.agent_id = p.author_id`.
5. The route accepts an int `hours` in 1..168 and returns 422 otherwise; without a journal it returns `available: false` and no other keys but `hours` and `window`.
6. Each sentence of the docstrings, the PR body and the tracker text is no wider than the line or test it cites (rule of #1973 since S1a round 2).
7. No text the build writes contains the substrings the public-text scan rejects.

## 11. PR body

```markdown
AD-1393 S2a: the crew attention metrics of a window, read-only on the journal router

Part of #1973 (the issue stays open for S2b, S3a and S3b).

What it does
- `CognitiveJournal.get_crew_attention_counts(since, until)`: three windowed GROUP BY statements and one table-wide MIN statement; returns None without a started journal or when a statement raises an Exception.
- New `cognitive/crew_attention_metrics.py`: pure functions for cycles by cause, token share by class (crew-wide and per agent, with `untagged` and `unbound` in the total), posts by the class of the cycle that made them, and loop gain overall and for the 20 threads with the most reaction posts.
- `GET /api/journal/crew-attention?hours=N` (1 to 168, default 24).

What it does not do
- No write, no setting, no UI. Recording coverage, reply share and Captain-reply latency are S2b; the shadow policy is S3a.

Evidence
- Focused command: <result>. Mutation campaign: <killed>/22. Broad gate: <receipt and counts>.
- Reviews: <rounds>.

After merge (the Captain's): deploy and restart, then the live check in section 14 of the contract.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What This Does NOT Change

- The S1 writers (`record_cycle_cause`, `record_cycle_post`, `cycle_post_listener`), the journal's schema and its prune.
- The four existing `/api/journal` routes and `get_token_usage_by`'s whitelist.
- Any admission, scheduling, routing or trust decision: no code outside the new route calls the new functions (AV3).
- `ui/`, configuration, the architecture baseline.

## 13. Acceptance Criteria

- [ ] Sections 1 to 3 applied as written; each SEARCH matched once.
- [ ] 17 functions, 21 cases pass in the new file; the focused command passes.
- [ ] 22 of 22 mutants killed, campaign recorded with the base tree and file hashes.
- [ ] Review properties 1 to 7 hold.
- [ ] Trackers updated (section 7, Section 5).
- [ ] Build-time checks: grep the built files, the PR body and the tracker text, case-insensitively, for the three substrings the public-text scan rejects (rule (b) of the drafting call: the stems of the words for repair, shutting and settling); expected none. `GROUP BY` on the result alias `cls` runs on the venv's SQLite (J1 proves it).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Live check (the Captain's, after deploy and restart)

Read-only, on the serve port (default 18900, `__main__.py:4710`):
1. `curl -s "http://127.0.0.1:18900/api/journal/crew-attention?hours=24"`: `available` true; `held_since.cycle_causes` and `held_since.cycle_posts` on or after the first boot that held #2120; `tokens.by_class` shares add to about 1.
2. `curl -s -o NUL -w "%{time_total}" "http://127.0.0.1:18900/api/journal/crew-attention?hours=168"`: the time of the longest window (B1). Over about 2 s, S2b moves the read to its own connection.

## 15. Verified Against Codebase (2026-12-16, `847b510f`)

```
git ls-tree origin/main docs/research/crew-attention-budget-research.md
  100644 blob d32cb3a78c1d6f01e1bac21d6c15540bda01eeef  (committed)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1432 (GitHub issue titles); NEXT: AD-1433 (none allocated here)
grep -n "CREATE TABLE IF NOT EXISTS cycle_causes\|CREATE TABLE IF NOT EXISTS cycle_posts" src/probos/cognitive/journal.py
  188: CREATE TABLE IF NOT EXISTS cycle_causes (
  215: CREATE TABLE IF NOT EXISTS cycle_posts (
grep -n "correlation_id\|token_source" src/probos/cognitive/journal.py   (schema)
  43:     correlation_id   TEXT NOT NULL DEFAULT '',
  46:     token_source     TEXT NOT NULL DEFAULT ''
grep -n "self._db.row_factory" src/probos/cognitive/journal.py
  250:        self._db.row_factory = __import__("aiosqlite").Row
grep -n "async def get_token_usage_by\|allowed = \|where = \"WHERE cached = 0\"\|Journal grouped query failed\|async def get_decision_points\|return \[dict(row)" src/probos/cognitive/journal.py
  1044: async def get_token_usage_by(
  1054: allowed = {"model", "tier", "agent_id", "agent_type", "intent"}
  1058: where = "WHERE cached = 0"
  1088: logger.debug("Journal grouped query failed", exc_info=True)
  1091: async def get_decision_points(
  1125: return [dict(row) for row in rows]
grep -n "async def record\b\|entry_id: str\|correlation_id: str = \|token_source: str = " src/probos/cognitive/journal.py
  462: async def record(   465: entry_id: str,   485: correlation_id: str = "",   488: token_source: str = "",
grep -n "async def record_cycle_cause\|async def record_cycle_post\|async def stop\|async def prune" src/probos/cognitive/journal.py
  563, 600, 330, 345
grep -n "router = APIRouter\|from fastapi import\|@router.get(\"/decisions\")" src/probos/routers/journal.py
  8: from fastapi import APIRouter, Depends   14: router = APIRouter(prefix="/api/journal", tags=["journal"])   47: @router.get("/decisions")
grep -n "def get_runtime" src/probos/routers/deps.py
  15: def get_runtime(request: Request) -> ProbOSRuntime:
grep -n "agents, journal, skills" src/probos/api.py
  364: agents, journal, skills, acm, assignments, scheduled_tasks,
grep -n "Query(50, ge=1, le=100)" src/probos/routers/faults.py
  266: limit: int = Query(50, ge=1, le=100),
grep -n "self.cognitive_journal" src/probos/runtime.py
  1200: self.cognitive_journal: CognitiveJournal | None = None
  4228: await self.cognitive_journal.prune(
grep -n "CAUSE_REACTION\|^CAUSES\|class CycleCause\|def classify_cause\|async def record_cycle_cause" src/probos/cognitive/cycle_cause.py
  33: CAUSE_REACTION: Final = "reaction"   40: CAUSES: Final = (...)   53: class CycleCause:   71: def classify_cause   162: async def record_cycle_cause(
grep -n "trigger_post = \|post = _text(params.get(\"trigger_post_id\"))\|CAUSE_REACTION, \"\"" src/probos/cognitive/cycle_cause.py
  114: post = _text(params.get("trigger_post_id"))   123: cause, sub_kind = CAUSE_REACTION, ""
grep -n "CYCLE_POST_EVENT_TYPES\|def cycle_post_row\|def cycle_post_listener\|author_id\` is the cycle" src/probos/cognitive/cycle_posts.py
  38, 70, 111; 15-17 (S2 counts a post as a cycle's only when its author_id is the cycle's agent)
grep -n "class IntentMessage\|intent: str\|params: dict" src/probos/types.py
  58, 61, 62
grep -n "def bind_cycle\|def cycle_scope" src/probos/cycle_trace.py
  62, 82
grep -n "kind=\"hxi_post\"" src/probos/routers/wardroom.py
  283: with entry_scope(getattr(runtime, "cycle_registry", None), kind="hxi_post"):
grep -n "with cycle_scope(_work_chain" src/probos/cognitive/cognitive_agent.py
  2485: with cycle_scope(_work_chain if _work_registry is not None else ""):
grep -n "cycle_causes\`\` under the same id" src/probos/cognitive/cognitive_agent.py
  7871: written to the journal's ``cycle_causes`` under the same id when the lifecycle returns
grep -n "retention_days: int = 14\|max_rows: int = 500_000" src/probos/config_models/emergence.py
  381, 382
grep -n "key: probos.cognitive.journal::CognitiveJournal" docs/development/architecture-baseline.yaml
  579 (triggers: lines, methods; disposition: debt)
grep -n "Only five packages are ranked" scripts/check_architecture_principles.py
  80
grep -n "asyncio_mode" pyproject.toml
  181: asyncio_mode = "auto"
grep -n "ASGITransport(app=a)" tests/test_ad1071_tts_pipelining.py
  67
grep -n "Loop gain" docs/research/crew-attention-budget-research.md
  86: | Loop gain *g* (reaction posts caused per post, by causal tags) | ...
grep -n "S2 counts them as untagged\|no row when the cycle is cancelled" DECISIONS.md
  356, 357
grep -n "port\", type=int, default=18900" src/probos/__main__.py
  4710
grep -n "\"/attention\"" src/probos/experience/shell.py ; grep -n "def _resolve_attention_budget" src/probos/cognitive/cognitive_agent.py
  74 ; 10918
```

## 16. Absence Verified (2026-12-16)

```
AV1 CLAIM: no src/ code reads cycle_causes or cycle_posts outside the journal's INSERTs and prune
    RUN:   Grep "cycle_causes|cycle_posts" src/
    FOUND: journal.py:188,206-208,215,225-227 (schema); :399,402,406,412,413,437,440,444,450,451 (prune);
           :585,603,612 (writers); cognitive_agent.py:7871, cycle_posts.py:112, finalize.py:4471,4473,4477 (docstrings, wiring)
    HOLDS: yes, no SELECT for a report
AV2 CLAIM: the names crew_attention / crew-attention / get_crew_attention_counts are free; attention_budget and /attention are taken
    RUN:   Grep "crew_attention|crew-attention" {src,tests,ui/src,config}; Grep "attention-budget|attention_budget|get_attention_counts" same
    FOUND: none; attention_budget at cognitive_agent.py:1732,10918,11416,11419,11666,11669, runtime.py:6617 and tests
    HOLDS: yes
AV3 CLAIM: no ui/src code calls an /api/journal path; the new functions have no caller but the route (new names, AV2)
    RUN:   Grep "/api/journal" ui/src
    FOUND: none
    HOLDS: yes
AV4 CLAIM: no test or census names /api/journal routes that the new route would trip
    RUN:   Grep "/api/journal/" tests; Grep "routers.journal|journal_token_usage|journal_stats" tests
    FOUND: none; none
    HOLDS: yes (the broad gate remains the check for repository-wide scans)
```

## 17. Prior Art and Blind Spots

Internal: `docs/research/crew-attention-budget-research.md` (its measures table, lines 84-93, is the source of loop gain and token share by class; line 82's warning that free-time figures must stay crew-level health signals and not feed trust is B2); the decisions on #1973 of 2026-11-30 (decisions 2, 4, 5) and 2026-12-09; S1a's and S1b's contracts and DECISIONS entries (`DECISIONS.md:352-365`).

External (searched 2026-12-16, two searches):
- **Branching ratio of a cascade** (Hawkes processes; [effective branching factor](https://www.emergentmind.com/topics/effective-branching-factor); offspring counted from parent links in retweet trees, [arXiv 1508.06950](https://arxiv.org/pdf/1508.06950)). Adapted: `g` is the aggregate offspring-per-event ratio from recorded causes, with no model fit; parents are recorded by S1b, not inferred, so the bias of inferred parent links ([Kleinberg et al.](https://www.cs.cornell.edu/info/people/kleinber/nips11-tree.pdf)) does not apply. Edge effects are B3.
- **OASIS** ([arXiv 2411.11581](https://arxiv.org/abs/2411.11581), camel-ai/oasis): an LLM social simulator; the search found no reply-cascade metric definition to adopt. Considered, deferred to S3b's report if its repository defines one.
- `docs/research/reference-projects.md`, judged on 2026-12-16: no listed project measures a crew's attention or reply cascades. Overdue rows (Hermes Agent 2026-06-06, MCP Apps 2026-04-08, AG-UI never) are unrelated to a read-only metrics route: considered, deferred; no row updated.

Blind spots:
- **B1 Shared connection.** The read runs on the journal's one aiosqlite connection, so a cycle's `record_cycle_cause` (awaited inside the cycle, S1a) waits behind a read in flight. The cost of a 168-hour read on the live database is unmeasured; live check step 2 measures it, and S2b moves the read to its own connection if it is over about 2 s.
- **B2 Per-agent free time.** The research says free-time figures should be crew-level signals, never per-agent performance inputs to trust (`crew-attention-budget-research.md:82`). The per-agent list is read-only; no trust or admission code reads it (AV3). A later slice that feeds it anywhere needs the Captain.
- **B3 Window edges.** Posts near the window's end have had less time to draw reactions, and reactions near its start may answer posts before it; a short window understates or overstates `g`. Longer windows reduce both.
- **B4 `untagged` is mixed** (D2): HXI entries, work items, consultations, cancelled and running cycles. S2b's coverage helps separate them.
- **B5 Baseline breaks.** Class counts move at S1's deploy and at BF-1048's (the first boot after 2026-12-10 01:06Z: `crew_dm` and `priority/captain` cycles move between agents). S2a reads no `trigger_author_id`.
- **B6 Row cap.** At 500,000 journal rows the prune can hold less than 168 hours; `held_since` shows it.

## Revision 1, 2026-12-17 (the orchestrator, after review round 1 of the built candidate; a wording correction, no design choice)

- **R2 (P3, ordinary reach), repaired.** Four sentences said all four SELECT statements are windowed: the fourth (`held_since`) is three `MIN` subqueries over whole tables with no window predicate (a request for `[100, 200)` returned `held_since.cycle_causes = 90.0`, the review's probe). They now say three windowed `GROUP BY` statements and one table-wide `MIN` statement: Section 2's first bullet, Section 5's `PROGRESS.md` text, Section 11's pull request template line, and the built `PROGRESS.md` entry. The code is unchanged.
- **R1 (P2, injected-only, not a regression), recorded, not repaired.** `get_crew_attention_counts` logs its failure at DEBUG inside the `except` body (`journal.py:1162`); a logging handler whose `emit` raises propagates out of the method and the route instead of giving `available: false` (the review executed it: RuntimeError, where a plain handler returned None). It is the house pattern of the journal's writers and an occurrence of #2116's item AD3 (a logging hook that raises inside an `except` body's `logger.debug`), recorded there in comment 7793718505. A search of `src/probos` on 2026-12-17 for `addFilter|setLogRecordFactory|logging\.Filter|\.filters` finds no line; a separate search for `logging.getLogger(__name__)` finds `journal.py:19`, which controls that the search reads the tree. The one logging handler class that defines `emit` of its own (`__main__.py:112-126`, `_BootWarningCounter`) only increments a counter.
