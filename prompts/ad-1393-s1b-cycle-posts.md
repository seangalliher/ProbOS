# AD-1393 S1b (#1973, slice 1b of AD-1393 S1): each Ward Room post and thread records the cycle that made it, and each notice the post that set it off

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09
**Revised by:** the orchestrator (Copilot SDK, Sonnet 5.5), 2026-12-09: review round 1 of S1a was repaired (its amendment A2, commit `840a95f0`), so the base, the S1a lines the PR body quotes (never raises, cancellation, test counts) and the S1a-head citations follow that head. No S1b decision changed. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment B1: S1a's round-1 classes (F1 cancellation, F2 an odd input raising before a `try`) checked against S1b: the listener and `record_cycle_post` claims now read "raises no Exception; a cancellation goes on", the row is built inside the listener's `try`, the time converts without a raise (`_seconds`), the event type is read by exact type; D10, R6, L3, L4 and M34-M39 added; P1 holds unchanged. The orchestrator, 2026-12-09, after S1a's mutation campaign: L4 waits for the write with a bound (`asyncio.wait_for(store.written.wait(), timeout=10)`), because a test that hangs when the write is never made is ended by pytest-timeout's thread method, which on Windows kills the whole pytest process instead of failing the test (measured on S1a's I6 under mutant M20: 183 s and no result); a test that fails fast has a verdict. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment B2 (S1a review round 2, R2-1 to R2-3, checked against S1b): R2-1 does not apply (`cycle_post_row` reads no attribute of the event, only exact dicts through `.get`; `record_cycle_post` reads the row's fields inside its `try`, J5); D10's "cannot raise" and "the listener's first statement is its `try`" narrowed; the claim that a cancellation inside aiosqlite's await cannot be landed is withdrawn: L5 lands one with S1a's `_BlocksInTheInsert` and kills M40; S1a's quoted lines and counts follow A3. 23 functions, 39 cases. The orchestrator, 2026-12-09: S1b is laid on S1a's head after A3 (`0488bc42`); blind spot B3 is corrected after the BF-082 probe (BF-1048, #2119: the notice goes to the replier or to nobody, not to the unread agent as a non-Captain); the mutation rows M2 and M23 name only the tests that kill them (campaign c1 on the interim candidate: E1 makes its thread outside a cycle and emits no other event type); the evidence lines into S1a's files follow the new head. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment B3 (S1b review round 1, F1 to F3): F1 is a pre-existing consumer defect outside S1b (`EvidenceCollector._extract_payload` does not unwrap the runtime's `data`, so the default-off classifier skips the runtime's post event at its key check) and goes to #2116 as AD2; the consumers row says so. F2 is narrowed with no code change, as S1a's R2-1: `cycle_post_row` checks each value it reads by exact type but not the dicts' keys, a str-subclass key's `__eq__` can raise inside `dict.get`, and the listener's `try` contains it; L3 now feeds two such events with no patch (23 functions, 40 cases), R6's name says values, and M14 is also killed by L3. F3: D8 states the per-event task and the NATS subscriptions the runtime makes for the listener, and AV15 shows S1b's code adds no task-creation site, no connection and no baseline key. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment B4 (S1b review round 2, R2-1): the claim that `cycle_post_row` does no I/O but the clock is withdrawn, because `dict.get` may run a stored key's `__eq__` (any key with a looked-up name's hash, a str subclass among them), which may raise or do I/O; the docstrings, section 2, D10 and P3 now say what the builder calls (`now()` when the event's time is missing or unusable), that the listener's `try` contains an Exception from such a key but not work already done, that each value checked is read from the event, and that the runtime builds its events with exact `str` keys; no code or test change. The orchestrator, 2026-12-09, after the first broad gate (it failed one test of 61,401: BF-987's census, `tests/test_bf987_drain_prunes_finished_tasks.py`, found that `_Host.drain` is a `while` loop awaiting only an `asyncio.gather` over a set it does not prune): `_Host.drain` prunes the finished tasks with `difference_update`, the idiom the census names, and the census test joins section 8's focused command (40 files); this is a test change separate from B4. 23 functions, 40 cases. `claude-architect` (Claude Code, Opus 5.5), 2026-12-09, amendment B5 (S1b review round 3, R3-1 to R3-4; brake decision continue): R3-2, the docstring of `test_finalize_wires_the_recorder_before_the_nats_event_wiring` now says the scan pins the order D6 chose, since a listener added after the wiring also gets a NATS subscription (`add_event_listener`); R3-3, D7, AV7 and the DECISIONS.md block now say no Ward Room method counts all posts and threads in a window, naming the windowed per-author `count_all_posts_by_author`; R3-4, AV3 records the 27 lines its second search gives and why none is a notification's param; a pass over every recorded search, explanatory clause and existence claim also corrected AV4, AV5, AV8 and AV11 (shorthand or wrong recorded results; AV4, AV8 and AV11 now cite the green gate on `0032a5a1`) and section 1's "Nothing records which cycle made a post" (a reply's or thread's episode stores the cycle id beside the post or thread id); R3-1 (a logging hook that raises in an `except` body's `logger.debug` escapes "raises no Exception", the same in S1a and the journal's other writers) goes to #2116 as AD3: the code's docstrings stay, D6 and P3 point to it. No executable change; 23 functions, 40 cases.
**Status:** ready to build. **Base:** the S1a candidate `0488bc42` (tree `c0c59f88`) on main `4bf3d151`. **Dependencies:** AD-1393 S1a (batch partner: `cycle_causes.trigger_post_id`, `classify_cause`, `MAX_ID_CHARS`); AD-1360 (`cycle_trace`); BF-708 (borrowed-method hosts). **Estimated tests:** 23 new functions, 40 cases, in `tests/test_ad1393_s1b_cycle_posts.py`; no existing test changes.
**Allocates:** no AD or BF number (AD-1393 is #1973).

## 1. Problem

S2 cannot compute loop gain, reply share or posts per cycle from S1a's rows alone:
- `cycle_causes.trigger_post_id` stays empty. No notification carries the post that set it off: the router's params `ward_room_router.py:747-760`, `notice_intent` `drill_due_checker.py:339-356`, and the BF-082 reroute `proactive.py:1324-1343`, whose rows carry no post id (`messages.py:955-963`).
- No record S2 can join gives the cycle that made each post. The two writers (`MessageStore.create_post` `messages.py:162-268`, `ThreadManager.create_thread` `threads.py:434-526`) emit post-created and thread-created events (`messages.py:279-286`, `threads.py:535-543`) without the id bound where the post was made. They already read that id for their episodes: a reply's episode stores it as `correlation_id` (`messages.py:397`) beside `source_origin_id` `wr-post:<post id>` (`messages.py:409`), and a thread's beside `wr-thread:<thread id>` (`threads.py:640`, `:651`). A reply's episode is made only when episodic memory is wired and the post has an author, and kept only when `EpisodicMemory.should_store` admits it (`messages.py:359`, `:416`); it lives in the author's episodic memory, not in the journal S2 reads.

## 2. Solution

- **Ward Room writers:** each created event gains `"cycle_id": current_cycle_id()` ("" outside any bound id).
- **New `src/probos/cognitive/cycle_posts.py`:**
  - `cycle_post_row(event)`: checks each value it reads from the event by exact type (no subclass, no mock) and calls `now()` (the clock) when the event's time is missing or unusable. It does not check the dicts' keys: `dict.get` may run a stored key's `__eq__` (a str subclass equal in value to a name it looks up, for one), which may raise or do I/O; the listener's `try` contains an Exception from it, not work already done (D10, L3).
  - `cycle_post_listener(journal)`: the runtime event listener; raises no Exception (a cancellation goes on).
- **`cognitive/journal.py`:**
  - Table `cycle_posts`, created if missing, with three indexes.
  - `record_cycle_post` (`INSERT OR IGNORE`).
  - `prune` gives the table the journal's retention and row cap.
- **`startup/finalize.py`:** `_wire_cycle_post_recorder` adds the listener before the NATS event wiring, only with a real journal and a Ward Room.
- **Router:** each `ward_room_notification` gains `trigger_post_id` (the event's `post_id`; "" for a new thread). `notice_intent` gains the same key with "".
- **BF-082:** `get_unread_dms` rows gain `last_post_id` (`lp.id`), and the reroute passes it as the event's `post_id`.

Heavier designs not taken:
- **A `cycle_id` column on Ward Room `posts`.** A Ward Room schema migration for data its prune deletes after 7 days (`config_models/crew.py:319`), while S2 reads the journal (14 days).
- **The Ward Room writing the journal.** A Ward Room → cognitive dependency.
- **Recording at each agent post site.** 55 call sites in 29 files; the two writers see every post.
- **A daily reconciliation task.** Needs new Ward Room count methods and runtime state. Moved to S2 as on-demand coverage (D7).

## 3. Decisions

- **D1 Key.** `cycle_posts.post_id` is the post's id; a thread's row uses the thread id (its opening body is its first post). Both are `uuid4` strings. A redelivered event keeps the first row.
- **D2 Recorded, never guessed.** The row holds the id bound at the writer:
  - a cognitive cycle's;
  - a finished cycle's, bound again by `cycle_scope`;
  - an HXI entry id;
  - or "" (untagged).

  A routing task can inherit a poster's context (the fallback path's `create_task` and `call_later` copy it, `communication.py:509`). So a system notice may carry the poster's id under another author. S2 counts a post as a cycle's only when `author_id = cycle_causes.agent_id`.
- **D3 Param name.** `trigger_post_id`, never `post_id`. `cognitive_agent.py:7700` passes `params.get("post_id")` to the pipeline, which nests the reply under it (`ward_room_pipeline.py:386`), and AD-1347 S2 takes it as filed work's origin (`ward_room_pipeline.py:295`). Neither changes here.
- **D4 BF-082.** The reroute stays a thread-created event. It carries `post_id` only when the unread item is a post; a thread with no post is its own trigger.
- **D5 Storage.** Same as S1a's D5:
  - in `cognitive_journal.db` (`cognitive.journal`, bounded, `storage_declarations.py:68-91`);
  - same prune loop (`runtime.py:4214-4232`);
  - ids and one time only, no text;
  - `wipe()` unchanged.
- **D6 Delivery.** The listener is a coroutine function. The runtime's in-memory path runs it as a task it holds (BF-639, `runtime.py:2026-2028`); the NATS path awaits it (`runtime.py:1909-1915`). It is added before `_setup_nats_event_subscriptions` (`finalize.py:7149-7153`). Loss (boot before the wiring, a subscription failure) shows in S2's coverage. The listener raises no Exception: it builds and writes the row inside one `try` (a logging hook that raises in the `except` body's `logger.debug` is outside this claim, as in S1a and the journal's other writers: #2116 AD3). A cancellation goes on: the in-memory task ends cancelled and nothing awaits it (AV14); the NATS callback's `except Exception` (`runtime.py:1916`) passes it to the client. One that lands after the INSERT is queued on aiosqlite's thread may still leave the row, which is true of the post: its event follows the Ward Room's commit. A second delivery (a JetStream redelivery) keeps the first row (D1); the two paths never both deliver (`runtime.py:1998`).
- **D7 Reconciliation cut.** No Ward Room method counts all posts and threads created in a window (AV7): `get_stats` gives totals (`service.py:221-244`), `count_posts_by_author` counts per thread (`service.py:365`), and the one windowed post count, `count_all_posts_by_author(author_id, since)` (`threads.py:297-319`, called by `get_agent_comm_stats`, `service.py:369-383`), counts one author's undeleted posts and no threads. S2 computes coverage on demand: rows in `cycle_posts` against `posts` + `threads` created in a window of 7 days or less. Section 13 has the manual check.
- **D8 Layers and architecture.**
  - `cycle_posts` imports `cycle_cause` (for `MAX_ID_CHARS`), `journal` and `probos.events` (core); `journal` imports nothing from it.
  - `cycle_trace` is already imported by both writers (`messages.py:12`, `threads.py:14`).
  - S1b's code adds no task-creation site and no database connection (AV15); its rows go through the journal's connection (`record_cycle_post`, `self._db`). The runtime runs the listener as it runs every event listener: on the in-memory path one held task per post-created or thread-created event, which ends when the listener returns (D6, `runtime.py:2026-2028`); with NATS, `_setup_nats_event_subscriptions` starts one subscribe task (`runtime.py:1950`) that adds one JetStream subscription per event type, without a durable name (`runtime.py:1920-1928`).
  - No new srp-size key: every class touched is baselined with lines and methods (`architecture-baseline.yaml:579`, `870`, `1010`, `1028`, `1037`), and S1b does not change the baseline (AV15).
- **D9 No setting.** Measurement only, gated by `cognitive_journal.enabled` (no real journal, no listener). Nothing the crew sees changes.
- **D10 Nothing new raises at the writers or before a `try`** (S1a round 1, F1 and F2).
  - `current_cycle_id()` is `ContextVar.get` with the default "" (`cycle_trace.py:37`, `:57-59`). Only `bind_cycle` (an exact non-empty `str`, `:64-66`) and `cycle_scope` (a `str`, `:88-89`) set it (AV13), so it returns a `str`, and `ContextVar.get` with a default does not raise. Each writer reads it synchronously in its event payload, after its commit (`messages.py:263`, `threads.py:521`) and inside the `try` that logs a failed after-commit step (`messages.py:264-267`, `threads.py:522-525`). It adds no `await`, so no new point where a writer can be cancelled: a writer stores, returns and raises as at base (P1).
  - S1b binds nothing. Before its `try` the listener only assigns `post_id = ""`; it calls `cycle_post_row` inside the `try`. The builder checks each value it reads from the event by exact type and converts the time without a raise (`_seconds`: an int too large for a float, which `float` and `math.isfinite` reject with OverflowError, is `now()`). It does not check the dicts' keys: when an exact dict holds a key with the hash of a name it looks up (a str subclass equal in value to it, for one), `dict.get` may run that key's `__eq__`, which may raise or do I/O. An Exception it raises stays in the listener's `try` (L3, both dicts, no patch); what it has already done is not undone, and a BaseException goes on, as a cancellation does. The events the runtime builds have exact `str` keys: the two writers (AV12) build their payloads with literal keys (`messages.py:279`, `threads.py:535`), the runtime wraps them under literal keys (`runtime.py:1980`), and the NATS path delivers decoded JSON (`nats_bus.py:1021`).

## 4. Consumers

| Consumer | Effect |
|---|---|
| `WardRoomRouter.route_event` / `_route_to_agents` | Reads `post_id` from the event; params gain one key; routing unchanged |
| HXI WebSocket (`ws_event_stream.py:43-56` allowlist covers two other events; `useStore.ts:4135-4148` reads `thread_id`) | Extra key ignored |
| EvidenceCollector (`on_ward_room_post`, registered only when `emergence_collector.enabled`, default False: `config_models/emergence.py:136`, `finalize.py:1352-1402`) | Unchanged by S1b. `_extract_payload` (`evidence_collector.py:284-294`) takes a `payload` dict or the event as flat, not the runtime's `data` (`runtime.py:1980`), so its required-key check (`:113-123`) skips the runtime's post event with or without `cycle_id`; pre-existing, #2116 AD2 |
| JetStream WARDROOM / SYSTEM_EVENTS, durable router (`event_persistence.py:453,455` undeclared) | Opaque JSON; not persisted |
| `cycle_cause.classify_cause` and its body `_classify` (S1a) | Fills `trigger_post_id`; classes unchanged |
| `_self_post_ward_room_response` (`cognitive_agent.py:7700`) | Still reads no `post_id`: replies nest as before |
| `get_unread_dms` callers (`proactive.py:1276`; `sub_tasks/query.py:141`, a query op no chain requests) | One more key |
| AD-1393 S2 | Joins `cycle_posts` to `cycle_causes` (E2 holds the join) |

## 5. Tests

`tests/test_ad1393_s1b_cycle_posts.py`: 23 functions, 40 cases.

| Id | Test | Cases |
|---|---|---|
| R1 | `test_a_post_event_makes_a_post_row_with_the_id_bound_where_it_was_made` | 1 |
| R2 | `test_a_thread_event_makes_a_thread_row_keyed_by_the_thread_id` | 1 |
| R3 | `test_events_that_are_not_a_post_or_thread_make_no_row` | 6 |
| R4 | `test_the_row_time_is_the_events_time_or_now` | 4 |
| R5 | `test_an_id_that_is_not_a_str_is_recorded_untagged` | 3 |
| R6 | `test_the_row_builder_reads_only_values_of_exact_types_and_converts_any_time_without_a_raise` | 4 |
| J1 | `test_the_journal_keeps_the_first_row_for_a_post` | 1 |
| J2 | `test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows` | 1 |
| J3 | `test_prune_drops_post_rows_past_the_retention` | 1 |
| J4 | `test_prune_caps_post_rows_oldest_first` | 1 |
| J5 | `test_an_unstarted_journal_or_a_row_without_fields_records_nothing_and_raises_nothing` | 1 |
| L1 | `test_the_listener_writes_one_row_per_post_or_thread_event_and_passes_over_others` | 1 |
| L2 | `test_a_write_that_raises_is_logged_and_passed_over` | 1 |
| L3 | `test_an_event_the_row_builder_cannot_read_is_logged_and_passed_over` | 2 |
| L4 | `test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_posts_row` | 1 |
| L5 | `test_a_cancel_inside_the_journals_post_insert_goes_on_through_its_handler` | 1 |
| W1 | `test_the_recorder_is_wired_only_with_a_real_journal_and_a_ward_room` | 4 |
| W2 | `test_finalize_wires_the_recorder_before_the_nats_event_wiring` | 1 |
| P1 | `test_a_post_and_a_thread_carry_the_id_bound_where_they_were_made` | 1 |
| E1 | `test_a_post_made_in_a_cycle_reaches_the_journal_through_the_runtimes_event_path` | 1 |
| N1 | `test_a_routed_notice_names_the_post_that_set_it_off_and_keeps_its_cause` | 1 |
| N2 | `test_an_unread_dm_notice_names_its_latest_post_and_a_bare_thread_none` | 1 |
| E2 | `test_a_notice_joins_the_cycle_that_made_its_post` | 1 |

Real `CognitiveJournal` and `WardRoomService` on `tmp_path`, the real router (the AD-628i `_crew` harness), and the runtime's real emission methods on a BF-708 host. No LLM runs, nothing sleeps (L5 holds aiosqlite's worker thread on an event the test sets, bounded at 10 s, through S1a's `_BlocksInTheInsert`), no live data is read. E2 crosses both slices: a post made in cycle A, then the router's notice, then B's cycle row, then the join gives A.

## 6. Implementation

### Section 0: event types

None. Two existing payloads gain a key (Section 2).

### Section 1: new module

CREATE: `src/probos/cognitive/cycle_posts.py`
```python
"""AD-1393 S1b (#1973): which cognitive cycle made each Ward Room post and thread, kept in the cognitive journal.

The Ward Room's two writers (``MessageStore.create_post``, ``ThreadManager.create_thread``) put the id bound where a post
or thread is made on its created event as ``cycle_id`` (``cycle_trace.current_cycle_id()``: a cognitive cycle's, a
finished cycle's bound again by ``cycle_scope``, an HXI entry id, or "" outside all of them). This module holds two parts:

* ``cycle_post_row`` maps such an event to a ``CyclePost``, or None for any other event. It checks each value it
  reads from the event by exact type (a subclass or a mock of one is not one) and calls ``now()`` (the clock) when
  the event's time is missing or unusable. It does not check the dicts' keys: ``dict.get`` may run a stored key's
  ``__eq__`` (a str subclass equal in value to a name it looks up, for one), which may raise or do I/O; the
  listener's ``try`` contains an Exception from it, not work it has already done.
* ``cycle_post_listener`` returns the runtime event listener that writes the row through
  ``CognitiveJournal.record_cycle_post``. It raises no Exception; a cancellation goes on.

The row holds the id it was given, never a guess; "" is untagged. A routing task can inherit a poster's context, so a
system notice may carry that poster's id under another author: AD-1393 S2 counts a post as a cycle's only when its
``author_id`` is the cycle's agent. Measurement only: this module's code changes no post, thread or notification.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final

from probos.cognitive.cycle_cause import MAX_ID_CHARS
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType

logger = logging.getLogger(__name__)

KIND_POST: Final = "post"
KIND_THREAD: Final = "thread"
#: The events a row is made from; the Ward Room emits them after its commit.
CYCLE_POST_EVENT_TYPES: Final = (EventType.WARD_ROOM_POST_CREATED.value, EventType.WARD_ROOM_THREAD_CREATED.value)


@dataclass(frozen=True)
class CyclePost:
    """One Ward Room post or thread and the id bound where it was made ("" = untagged)."""

    post_id: str
    kind: str
    cycle_id: str = ""
    thread_id: str = ""
    parent_id: str = ""
    author_id: str = ""
    created_at: float = 0.0


def _text(value: object) -> str:
    return value[:MAX_ID_CHARS] if type(value) is str else ""


def _seconds(value: object) -> float | None:
    """``value`` as seconds when it is exactly an int or a float (a bool is not) and finite; else None. An int too large
    for a float is None too: ``float`` and ``math.isfinite`` raise OverflowError on it."""
    if type(value) is not int and type(value) is not float:
        return None
    try:
        seconds = float(value)
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) else None


def cycle_post_row(event: object, *, now: Callable[[], float] = time.time) -> CyclePost | None:
    """The row of a post-created or thread-created event; None for any other event or one without its id.

    ``event`` is the runtime's event dict (``{"type", "data", "timestamp"}``, the same over NATS and in memory). A post's
    row is keyed by the post id, a thread's by the thread id. ``created_at`` is the event's ``timestamp`` when it is a
    finite int or float that converts (a bool is not), else ``now()``. Ids are cut to ``MAX_ID_CHARS``; a non-str id is
    "". Each value read from the event is checked by exact type (a ``dict`` event and data, a ``str`` type and ids):
    a subclass or a mock of one is not one. The dicts' keys are not checked: ``dict.get`` may run a stored key's
    ``__eq__`` (a str subclass equal in value to a name it looks up, for one), which may raise or do I/O;
    ``cycle_post_listener`` builds the row inside its ``try``, which contains an Exception from it, not work already
    done.
    """
    if type(event) is not dict:
        return None
    data = event.get("data")
    if type(data) is not dict:
        return None
    event_type = event.get("type")
    if type(event_type) is not str:
        return None
    if event_type == EventType.WARD_ROOM_POST_CREATED.value:
        kind, post_id, parent_id = KIND_POST, _text(data.get("post_id")), _text(data.get("parent_id"))
    elif event_type == EventType.WARD_ROOM_THREAD_CREATED.value:
        kind, post_id, parent_id = KIND_THREAD, _text(data.get("thread_id")), ""
    else:
        return None
    if not post_id.strip():
        return None
    seconds = _seconds(event.get("timestamp"))
    created_at = now() if seconds is None else seconds
    return CyclePost(
        post_id=post_id,
        kind=kind,
        cycle_id=_text(data.get("cycle_id")),
        thread_id=_text(data.get("thread_id")),
        parent_id=parent_id,
        author_id=_text(data.get("author_id")),
        created_at=created_at,
    )


def cycle_post_listener(journal: CognitiveJournal) -> Callable[[Any], Awaitable[None]]:
    """The runtime event listener for ``CYCLE_POST_EVENT_TYPES``: one ``cycle_posts`` row per event, through ``journal``.

    A coroutine function, so the runtime's in-memory path runs it as a task it holds (BF-639) and its NATS path awaits
    it. Raises no Exception: the row is built and written inside one ``try``, an event that is not a row is passed over,
    and a failure is logged at DEBUG; AD-1393 S2's recording coverage (rows against the posts and threads made) shows
    any loss. A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may still leave
    the row, which is true of the post (its event follows the Ward Room's commit).
    """

    async def on_ward_room_record(event: Any) -> None:
        post_id = ""
        try:
            row = cycle_post_row(event)
            if row is None:
                return
            post_id = row.post_id
            await journal.record_cycle_post(row)
        except Exception:
            logger.debug("AD-1393 S1b: post %s was not recorded", post_id or "(unread event)", exc_info=True)

    return on_ward_room_record
```

### Section 2: the Ward Room writers and `get_unread_dms`

**W1** (`src/probos/ward_room/messages.py`)

SEARCH:
```
            "parent_id": parent_id,
            "author_callsign": author_callsign,
            "mentions": extract_mentions(body),
        })
```
REPLACE:
```
            "parent_id": parent_id,
            "author_callsign": author_callsign,
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the post is made; "" outside one
        })
```

**W2** (`src/probos/ward_room/threads.py`)

SEARCH:
```
            "thread_mode": thread_mode,
            "mentions": extract_mentions(body),
        })
```
REPLACE:
```
            "thread_mode": thread_mode,
            "mentions": extract_mentions(body),
            "cycle_id": current_cycle_id(),  # AD-1393 S1b (#1973): the id bound where the thread is made; "" outside one
        })
```

**W3** (`src/probos/ward_room/messages.py`)

SEARCH:
```
            "SELECT t.id, t.channel_id, t.author_id, t.author_callsign, "
            "       t.title, t.body, t.created_at "
            "FROM threads t "
```
REPLACE:
```
            "SELECT t.id, t.channel_id, t.author_id, t.author_callsign, "
            "       t.title, t.body, t.created_at, lp.id "
            "FROM threads t "
```

**W4** (`src/probos/ward_room/messages.py`)

SEARCH:
```
                    "body": row[5],
                    "created_at": row[6],
                })
```
REPLACE:
```
                    "body": row[5],
                    "created_at": row[6],
                    # AD-1393 S1b (#1973): the unread post (the thread's last), "" when the thread has no post yet
                    "last_post_id": row[7] or "",
                })
```

### Section 3: the notices

**R1** (`src/probos/ward_room_router.py`)

SEARCH:
```
        # ---------------------------------------------------------------
        # Phase 1: Pre-filter eligible agents and build intents
        # ---------------------------------------------------------------
        eligible: list[tuple[str, IntentMessage]] = []
```
REPLACE:
```
        # ---------------------------------------------------------------
        # Phase 1: Pre-filter eligible agents and build intents
        # ---------------------------------------------------------------
        eligible: list[tuple[str, IntentMessage]] = []
        # AD-1393 S1b (#1973): the post that set this routing off, carried to each notice as ``trigger_post_id`` ("" for
        # a new thread, whose id is the trigger). Not as ``post_id``: the agent's reply reads that key as the post it
        # nests under (ward_room_pipeline.py), and nesting does not change here.
        trigger_post_id = data.get("post_id") or ""
```

**R2** (`src/probos/ward_room_router.py`)

SEARCH:
```
                    "is_captain": is_captain,  # AD-654b: For Priority.classify()
                    "is_dm_channel": getattr(channel, 'channel_type', '') == "dm",
                },
```
REPLACE:
```
                    "is_captain": is_captain,  # AD-654b: For Priority.classify()
                    "is_dm_channel": getattr(channel, 'channel_type', '') == "dm",
                    "trigger_post_id": trigger_post_id,  # AD-1393 S1b (#1973)
                },
```

**R3** (`src/probos/cognitive/drill_due_checker.py`)

SEARCH:
```
            "is_captain": False,
            "is_dm_channel": False,
        },
```
REPLACE:
```
            "is_captain": False,
            "is_dm_channel": False,
            "trigger_post_id": "",  # AD-1393 S1b (#1973): a new thread has no post; the router sends the same
        },
```

**R4** (`src/probos/proactive.py`)

SEARCH:
```
                    "title": dm["title"],
                    "body": dm["body"],
                }
```
REPLACE:
```
                    "title": dm["title"],
                    "body": dm["body"],
                }
                # AD-1393 S1b (#1973): the unread post, so the cycle this notice starts records it as its trigger; a
                # thread with no post yet is its own trigger. The event stays thread-created, so a reply nests under nothing.
                if dm.get("last_post_id"):
                    event_data["post_id"] = dm["last_post_id"]
```

### Section 4: `src/probos/cognitive/journal.py`

**J1**

SEARCH:
```
class CognitiveJournal:
    """Append-only SQLite journal for LLM reasoning traces."""

    def __init__(self, db_path: str | None = None, connection_factory: ConnectionFactory | None = None) -> None:
```
REPLACE:
```
# AD-1393 S1b (#1973): which cycle made each Ward Room post and thread (net-new table). Ids and one time only; no text.
# post_id is the post's id, or the thread's for kind 'thread'; cycle_id '' is untagged.
_SCHEMA_CYCLE_POSTS = """
CREATE TABLE IF NOT EXISTS cycle_posts (
    post_id     TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    cycle_id    TEXT NOT NULL DEFAULT '',
    thread_id   TEXT NOT NULL DEFAULT '',
    parent_id   TEXT NOT NULL DEFAULT '',
    author_id   TEXT NOT NULL DEFAULT '',
    created_at  REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cycle_posts_cycle ON cycle_posts(cycle_id);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_created_at ON cycle_posts(created_at);
CREATE INDEX IF NOT EXISTS idx_cycle_posts_thread ON cycle_posts(thread_id);
"""


class CognitiveJournal:
    """Append-only SQLite journal for LLM reasoning traces."""

    def __init__(self, db_path: str | None = None, connection_factory: ConnectionFactory | None = None) -> None:
```

**J2**

SEARCH:
```
        await self._db.commit()

    async def _migrate_ad700b(self) -> None:
        """AD-700b: Add level + level_rank columns to journal if missing."""
```
REPLACE:
```
        # AD-1393 S1b: which cycle made each Ward Room post (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CYCLE_POSTS)
        await self._db.commit()

    async def _migrate_ad700b(self) -> None:
        """AD-700b: Add level + level_rank columns to journal if missing."""
```

**J3**

SEARCH:
```
                deleted += cursor.rowcount

        # AD-660: extend retention + row-cap to causal_templates
```
REPLACE:
```
                deleted += cursor.rowcount

        # AD-1393 S1b: the same retention and row cap for cycle_posts, oldest created first
        if retention_days > 0:
            cursor = await self._db.execute(
                "DELETE FROM cycle_posts WHERE created_at < ?", (cutoff,)
            )
            deleted += cursor.rowcount
        if max_rows > 0:
            cursor = await self._db.execute("SELECT COUNT(*) FROM cycle_posts")
            row = await cursor.fetchone()
            total_posts = row[0] if row else 0
            if total_posts > max_rows:
                excess = total_posts - max_rows
                cursor = await self._db.execute(
                    "DELETE FROM cycle_posts WHERE rowid IN "
                    "(SELECT rowid FROM cycle_posts ORDER BY created_at ASC LIMIT ?)",
                    (excess,),
                )
                deleted += cursor.rowcount

        # AD-660: extend retention + row-cap to causal_templates
```

**J4**

SEARCH:
```
    async def get_recent_chain_traces(
        self,
        *,
        limit: int = 50,
```
REPLACE:
```
    async def record_cycle_post(self, post: Any) -> None:
        """AD-1393 S1b (#1973): the row of one Ward Room post or thread and the id bound where it was made.

        ``post`` is a ``cycle_posts.CyclePost`` or any object with its fields (this module imports nothing from that
        one). A second row for the same post (a redelivered event) is ignored; the first is kept. Raises no Exception
        (logged at DEBUG). A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may
        still leave the row, which is true of the post.
        """
        if not self._db:
            return
        try:
            await self._db.execute(
                """INSERT OR IGNORE INTO cycle_posts
                   (post_id, kind, cycle_id, thread_id, parent_id, author_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (post.post_id, post.kind, post.cycle_id, post.thread_id, post.parent_id, post.author_id, post.created_at),
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S1b: cycle post record failed", exc_info=True)

    async def get_recent_chain_traces(
        self,
        *,
        limit: int = 50,
```

### Section 5: `src/probos/startup/finalize.py`

**F1**

SEARCH:
```
        logger.debug("AD-567g: Warm boot orientation failed", exc_info=True)
    return oriented


async def finalize_startup(
```
REPLACE:
```
        logger.debug("AD-567g: Warm boot orientation failed", exc_info=True)
    return oriented


def _wire_cycle_post_recorder(*, runtime: Any) -> bool:
    """AD-1393 S1b (#1973): record which cycle made each Ward Room post and thread in the journal's ``cycle_posts``.

    Adds ``cycle_posts.cycle_post_listener`` for the post-created and thread-created events when the runtime has a real
    ``CognitiveJournal`` (``cognitive_journal.enabled``; the type is checked, so a test runtime's mock is not one) and a
    Ward Room. Called before the NATS event wiring, so the listener gets its subscription. Returns whether it was wired.
    """
    from probos.cognitive.cycle_posts import CYCLE_POST_EVENT_TYPES, cycle_post_listener
    from probos.cognitive.journal import CognitiveJournal

    journal = getattr(runtime, "cognitive_journal", None)
    if not issubclass(type(journal), CognitiveJournal) or getattr(runtime, "ward_room", None) is None:
        return False
    runtime.add_event_listener(cycle_post_listener(journal), event_types=CYCLE_POST_EVENT_TYPES)
    logger.info("AD-1393 S1b: Ward Room posts and threads are recorded with the cycle that made them")
    return True


async def finalize_startup(
```

**F2**

SEARCH:
```
    # AD-637d: System Events subscription wiring (stream ensured in startup/nats.py)
    # Placed after ALL add_event_listener() calls (game completion, Counselor, etc.)
    # so _setup_nats_event_subscriptions() catches every registered listener.
```
REPLACE:
```
    # AD-1393 S1b (#1973): which cycle made each Ward Room post and thread; added before the NATS wiring below.
    _wire_cycle_post_recorder(runtime=runtime)

    # AD-637d: System Events subscription wiring (stream ensured in startup/nats.py)
    # Placed after ALL add_event_listener() calls (game completion, Counselor, etc.)
    # so _setup_nats_event_subscriptions() catches every registered listener.
```

### Section 6: new tests

CREATE: `tests/test_ad1393_s1b_cycle_posts.py`
```python
"""AD-1393 S1b (#1973): each Ward Room post and thread records the cycle that made it, and each notice the post that set
it off."""

from __future__ import annotations

import ast
import asyncio
import contextlib
import inspect
import logging
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cycle_cause import MAX_ID_CHARS, classify_cause
from probos.cognitive.cycle_posts import (
    CYCLE_POST_EVENT_TYPES,
    KIND_POST,
    KIND_THREAD,
    CyclePost,
    cycle_post_listener,
    cycle_post_row,
)
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig
from probos.cycle_trace import CycleIdRegistry, bind_cycle, unbind_cycle
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_cycle_post_recorder
from probos.types import IntentResult
from probos.ward_room.service import WardRoomService
from tests.test_ad1393_s1a_cycle_causes import _BlocksInTheInsert
from tests.test_ad628i_drill_due_checker import _crew, _route
from tests.test_bf239_ward_room_engagement_tracking import _make_agent

_SRC = Path(__file__).resolve().parents[1] / "src" / "probos"
_CYCLE = "aaaaaaaaaaaa"
_POST_EVENT = "ward_room_post_created"
_THREAD_EVENT = "ward_room_thread_created"
_READER = "reader-0000000000001"
_WRITER = "writer-0000000000001"


def _event(event_type: str, timestamp: Any = 1_000.0, **data: Any) -> dict[str, Any]:
    return {"type": event_type, "data": data, "timestamp": timestamp}


def _post(post_id: str = "post-1", *, cycle_id: str = _CYCLE, created_at: float = 1_000.0) -> CyclePost:
    return CyclePost(
        post_id=post_id, kind=KIND_POST, cycle_id=cycle_id, thread_id="thread-1", author_id="agent-a",
        created_at=created_at,
    )


def _rows(path: Path) -> dict[str, dict[str, Any]]:
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return {row["post_id"]: dict(row) for row in db.execute("SELECT * FROM cycle_posts")}


@pytest.fixture
async def journal(tmp_path: Path) -> Any:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    yield store
    await store.stop()


class _Host:
    """BF-708 shape: the runtime's unmodified emission methods on a minimal object, and what the wiring reads."""

    add_event_listener = ProbOSRuntime.add_event_listener
    _emit_event = ProbOSRuntime._emit_event
    _emit_event_local = ProbOSRuntime._emit_event_local
    _check_night_order_escalation = ProbOSRuntime._check_night_order_escalation

    def __init__(self, *, cognitive_journal: Any = None, ward_room: Any = None) -> None:
        self._event_listeners: list[Any] = []
        self._live_event_listeners: list[Any] = []
        self._event_listener_tasks: set[asyncio.Task[Any]] = set()
        self._nats_publish_tasks: set[asyncio.Task[Any]] = set()
        self._nats_events_wired = False
        self.nats_bus = None
        self.cognitive_journal = cognitive_journal
        self.ward_room = ward_room

    async def drain(self) -> None:
        """Await every listener task the host started (never a sleep), pruning the finished ones (BF-987)."""
        while self._event_listener_tasks:
            pending = tuple(self._event_listener_tasks)
            try:
                await asyncio.gather(*pending)
            finally:
                self._event_listener_tasks.difference_update(task for task in pending if task.done())


# -- R: the row an event makes ---------------------------------------------------------------------------------------


def test_a_post_event_makes_a_post_row_with_the_id_bound_where_it_was_made() -> None:
    long_id = "p" * (MAX_ID_CHARS + 5)
    row = cycle_post_row(_event(
        _POST_EVENT, post_id=long_id, thread_id="thread-1", parent_id="post-0", author_id="agent-a",
        author_callsign="A", mentions=["Tucker"], cycle_id=_CYCLE,
    ))
    assert row == CyclePost(
        post_id="p" * MAX_ID_CHARS, kind=KIND_POST, cycle_id=_CYCLE, thread_id="thread-1", parent_id="post-0",
        author_id="agent-a", created_at=1_000.0,
    )


def test_a_thread_event_makes_a_thread_row_keyed_by_the_thread_id() -> None:
    row = cycle_post_row(_event(
        _THREAD_EVENT, timestamp=2_000, thread_id="thread-9", channel_id="ch", author_id="captain", title="T",
        thread_mode="discuss", mentions=[], cycle_id="bbbbbbbbbbbb",
    ))
    assert row == CyclePost(
        post_id="thread-9", kind=KIND_THREAD, cycle_id="bbbbbbbbbbbb", thread_id="thread-9", parent_id="",
        author_id="captain", created_at=2_000.0,
    )


@pytest.mark.parametrize("event", [
    pytest.param(_POST_EVENT, id="not-a-dict"),
    pytest.param({"type": _POST_EVENT, "data": None, "timestamp": 1.0}, id="data-not-a-dict"),
    pytest.param(_event(_POST_EVENT, post_id="", thread_id="thread-1"), id="blank-post-id"),
    pytest.param(_event(_POST_EVENT, post_id=7, thread_id="thread-1"), id="post-id-not-a-str"),
    pytest.param(_event(_THREAD_EVENT, channel_id="ch"), id="thread-without-id"),
    pytest.param(_event("ward_room_thread_updated", post_id="post-1", thread_id="thread-1"), id="other-event"),
])
def test_events_that_are_not_a_post_or_thread_make_no_row(event: Any) -> None:
    assert cycle_post_row(event) is None


@pytest.mark.parametrize(("timestamp", "expected"), [
    pytest.param(1_500, 1_500.0, id="int"),
    pytest.param(True, 42.0, id="bool-is-not-a-time"),
    pytest.param(float("nan"), 42.0, id="not-finite"),
    pytest.param("1500", 42.0, id="str"),
])
def test_the_row_time_is_the_events_time_or_now(timestamp: Any, expected: float) -> None:
    row = cycle_post_row(_event(_POST_EVENT, timestamp=timestamp, post_id="post-1", thread_id="thread-1"), now=lambda: 42.0)
    assert row is not None and row.created_at == expected


@pytest.mark.parametrize("cycle_id", [
    pytest.param(None, id="absent"),
    pytest.param(MagicMock(), id="mock"),
    pytest.param(12, id="int"),
])
def test_an_id_that_is_not_a_str_is_recorded_untagged(cycle_id: Any) -> None:
    data: dict[str, Any] = {"post_id": "post-1", "thread_id": "thread-1"}
    if cycle_id is not None:
        data["cycle_id"] = cycle_id
    row = cycle_post_row({"type": _POST_EVENT, "data": data, "timestamp": 1.0})
    assert row is not None and row.cycle_id == ""


class _OddStr(str):
    """A str subclass whose comparison raises: as the type or an id it is not read (R6); as a dict key, ``dict.get``
    runs its ``__eq__`` and the listener's ``try`` contains the raise (L3)."""

    def __eq__(self, other: object) -> bool:
        raise RuntimeError("compared")

    __hash__ = str.__hash__


class _OddDict(dict):  # type: ignore[type-arg]
    """A dict subclass whose reads raise: only an exact dict is read."""

    def get(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("read")


@pytest.mark.parametrize(("event", "expected"), [
    pytest.param(
        _event(_POST_EVENT, timestamp=10**400, post_id="post-1", thread_id="thread-1"), 42.0,
        id="int-time-too-large-is-now",
    ),
    pytest.param(
        {"type": _OddStr(_POST_EVENT), "data": {"post_id": "post-1"}, "timestamp": 1.0}, None, id="type-a-str-subclass",
    ),
    pytest.param(
        {"type": _POST_EVENT, "data": _OddDict(post_id="post-1"), "timestamp": 1.0}, None, id="data-a-dict-subclass",
    ),
    pytest.param(_event(_POST_EVENT, post_id=_OddStr("post-1"), thread_id="thread-1"), None, id="id-a-str-subclass"),
])
def test_the_row_builder_reads_only_values_of_exact_types_and_converts_any_time_without_a_raise(
    event: Any, expected: float | None,
) -> None:
    row = cycle_post_row(event, now=lambda: 42.0)
    assert (None if row is None else row.created_at) == expected


# -- J: the journal table --------------------------------------------------------------------------------------------


async def test_the_journal_keeps_the_first_row_for_a_post(journal: CognitiveJournal, tmp_path: Path) -> None:
    await journal.record_cycle_post(_post())
    await journal.record_cycle_post(_post(cycle_id="bbbbbbbbbbbb"))  # a redelivered event
    assert _rows(tmp_path / "cognitive_journal.db") == {"post-1": {
        "post_id": "post-1", "kind": "post", "cycle_id": _CYCLE, "thread_id": "thread-1", "parent_id": "",
        "author_id": "agent-a", "created_at": 1_000.0,
    }}


async def test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    path = tmp_path / "cognitive_journal.db"
    old = CognitiveJournal(db_path=str(path))
    await old.start()
    await old.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.execute("DROP TABLE cycle_posts")
        db.execute(
            "INSERT INTO cycle_causes (cycle_id, agent_id, cause, started_at, ended_at) VALUES ('c1', 'a1', 'free', 1.0, 2.0)"
        )
        db.commit()
    for _ in range(2):  # the second start changes nothing
        store = CognitiveJournal(db_path=str(path))
        await store.start()
        await store.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        indexes = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'cycle_posts' AND name LIKE 'idx_%'"
        )}
        kept = db.execute("SELECT cycle_id FROM cycle_causes").fetchall()
    assert indexes == {"idx_cycle_posts_cycle", "idx_cycle_posts_created_at", "idx_cycle_posts_thread"}
    assert kept == [("c1",)]
    assert _rows(path) == {}


async def test_prune_drops_post_rows_past_the_retention(journal: CognitiveJournal, tmp_path: Path) -> None:
    now = time.time()
    await journal.record_cycle_post(_post("old", created_at=now - 20 * 86_400))
    await journal.record_cycle_post(_post("new", created_at=now - 86_400))
    deleted = await journal.prune(retention_days=14, max_rows=0)
    assert deleted == 1 and set(_rows(tmp_path / "cognitive_journal.db")) == {"new"}


async def test_prune_caps_post_rows_oldest_first(journal: CognitiveJournal, tmp_path: Path) -> None:
    for offset, post_id in enumerate(("first", "second", "third")):
        await journal.record_cycle_post(_post(post_id, created_at=1_000.0 + offset))
    deleted = await journal.prune(retention_days=0, max_rows=2)
    assert deleted == 1 and set(_rows(tmp_path / "cognitive_journal.db")) == {"second", "third"}


async def test_an_unstarted_journal_or_a_row_without_fields_records_nothing_and_raises_nothing(
    journal: CognitiveJournal, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    await CognitiveJournal(db_path=None).record_cycle_post(_post())  # never started: no connection
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.journal"):
        await journal.record_cycle_post(SimpleNamespace(post_id="post-1"))
    assert _rows(tmp_path / "cognitive_journal.db") == {}
    assert "AD-1393 S1b: cycle post record failed" in caplog.text


# -- L: the listener -------------------------------------------------------------------------------------------------


async def test_the_listener_writes_one_row_per_post_or_thread_event_and_passes_over_others(
    journal: CognitiveJournal, tmp_path: Path,
) -> None:
    listener = cycle_post_listener(journal)
    assert inspect.iscoroutinefunction(listener)  # the runtime runs it as a task it holds (BF-639)
    await listener(_event(_THREAD_EVENT, thread_id="thread-1", author_id="captain"))
    await listener(_event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE))
    await listener(_event("ward_room_endorsement", post_id="post-2", thread_id="thread-1"))
    await listener("not an event")
    rows = _rows(tmp_path / "cognitive_journal.db")
    assert {key: (row["kind"], row["cycle_id"]) for key, row in rows.items()} == {
        "thread-1": ("thread", ""), "post-1": ("post", _CYCLE),
    }


async def test_a_write_that_raises_is_logged_and_passed_over(
    journal: CognitiveJournal, caplog: pytest.LogCaptureFixture,
) -> None:
    listener = cycle_post_listener(journal)
    with (
        patch.object(journal, "record_cycle_post", AsyncMock(side_effect=RuntimeError("disk"))) as record,
        caplog.at_level(logging.DEBUG, logger="probos.cognitive.cycle_posts"),
    ):
        await listener(_event(_POST_EVENT, post_id="post-1", thread_id="thread-1"))
    assert record.await_count == 1
    assert "AD-1393 S1b: post post-1 was not recorded" in caplog.text


@pytest.mark.parametrize("event", [
    pytest.param(
        {"type": _POST_EVENT, _OddStr("data"): {"post_id": "post-1", "thread_id": "thread-1"}, "timestamp": 1.0},
        id="event-key-a-str-subclass",
    ),
    pytest.param(
        {"type": _POST_EVENT, "data": {_OddStr("post_id"): "post-1", "thread_id": "thread-1"}, "timestamp": 1.0},
        id="data-key-a-str-subclass",
    ),
])
async def test_an_event_the_row_builder_cannot_read_is_logged_and_passed_over(
    event: dict[Any, Any], journal: CognitiveJournal, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    # An exact dict holding a str-subclass key: ``dict.get`` compares the name it looks up with that key, which runs the
    # key's ``__eq__`` inside ``cycle_post_row`` (no patch). The listener's ``try`` contains what it raises.
    listener = cycle_post_listener(journal)
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.cycle_posts"):
        await listener(event)
    assert "RuntimeError: compared" in caplog.text  # the builder raised from the key's __eq__, not elsewhere
    assert "AD-1393 S1b: post (unread event) was not recorded" in caplog.text
    assert _rows(tmp_path / "cognitive_journal.db") == {}


class _HoldsAfterThePostWrite(CognitiveJournal):
    """A real journal whose post write commits its row and then holds, so the cancellation lands in the listener's await
    of the write after ``CognitiveJournal.record_cycle_post`` has returned (L5 lands one inside that method)."""

    def __init__(self, db_path: str) -> None:
        super().__init__(db_path=db_path)
        self.written = asyncio.Event()

    async def record_cycle_post(self, post: Any) -> None:
        await super().record_cycle_post(post)
        self.written.set()
        await asyncio.Event().wait()


async def test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_posts_row(tmp_path: Path) -> None:
    store = _HoldsAfterThePostWrite(str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        task = asyncio.create_task(cycle_post_listener(store)(
            _event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE),
        ))
        await asyncio.wait_for(store.written.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        await store.stop()
    assert {key: row["cycle_id"] for key, row in _rows(tmp_path / "cognitive_journal.db").items()} == {"post-1": _CYCLE}


async def test_a_cancel_inside_the_journals_post_insert_goes_on_through_its_handler(tmp_path: Path) -> None:
    """The cancellation lands while the INSERT runs on aiosqlite's thread, inside ``CognitiveJournal.record_cycle_post``'s
    own ``try`` (L4's lands after that method returned). It goes on; released, the INSERT finishes, and the next commit
    (another post's row) keeps the first post's row."""
    store = _BlocksInTheInsert(str(tmp_path / "cognitive_journal.db"), "cycle_posts")
    await store.start()
    try:
        task = asyncio.create_task(cycle_post_listener(store)(
            _event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE),
        ))
        await asyncio.wait_for(store.inside.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        store.release.set()
        await store.record_cycle_post(_post("post-2"))
    finally:
        store.release.set()
        await store.stop()
    assert {key: row["cycle_id"] for key, row in _rows(tmp_path / "cognitive_journal.db").items()} == {
        "post-1": _CYCLE, "post-2": _CYCLE,
    }


# -- W: the wiring ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("journal_kind", "with_ward_room", "wired"), [
    pytest.param("real", True, True, id="real-journal-and-ward-room"),
    pytest.param("none", True, False, id="no-journal"),
    pytest.param("spec-mock", True, False, id="spec-mock-journal"),
    pytest.param("real", False, False, id="no-ward-room"),
])
def test_the_recorder_is_wired_only_with_a_real_journal_and_a_ward_room(
    journal_kind: str, with_ward_room: bool, wired: bool,
) -> None:
    journal_like = {
        "real": CognitiveJournal(db_path=None), "none": None, "spec-mock": MagicMock(spec=CognitiveJournal),
    }[journal_kind]
    host = _Host(cognitive_journal=journal_like, ward_room=MagicMock() if with_ward_room else None)
    assert _wire_cycle_post_recorder(runtime=host) is wired
    assert [types for _fn, types in host._event_listeners] == (
        [frozenset(CYCLE_POST_EVENT_TYPES)] if wired else []
    )


def test_finalize_wires_the_recorder_before_the_nats_event_wiring() -> None:
    """Source scan of production source (a parsed AST; the order is a shared contract no unit run can observe): the
    recorder is wired once, before ``_setup_nats_event_subscriptions``, the order D6 chose. The scan pins that order
    only; a listener added after that wiring also gets a NATS subscription when NATS is connected
    (``add_event_listener``)."""
    tree = ast.parse((_SRC / "startup" / "finalize.py").read_bytes())
    body = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "finalize_startup")

    def lines(name: str) -> list[int]:
        return sorted(
            node.lineno for node in ast.walk(body)
            if isinstance(node, ast.Call) and (
                (isinstance(node.func, ast.Name) and node.func.id == name)
                or (isinstance(node.func, ast.Attribute) and node.func.attr == name)
            )
        )

    wires, nats = lines("_wire_cycle_post_recorder"), lines("_setup_nats_event_subscriptions")
    assert len(wires) == 1 and len(nats) == 1 and wires[0] < nats[0]


# -- P, E, N: crossing the Ward Room, the runtime's event path, the router and the cycle -----------------------------


async def test_a_post_and_a_thread_carry_the_id_bound_where_they_were_made(tmp_path: Path) -> None:
    events: list[tuple[str, dict[str, Any]]] = []
    ws = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ws.start()
    try:
        channel = (await ws.list_channels())[0]
        outside = await ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four?", author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)
        try:
            inside = await ws.create_thread(channel.id, "agent-a", "Coolant", "Coolant is nominal.", author_callsign="A")
            post = await ws.create_post(outside.id, "agent-a", "All quiet on deck four.", author_callsign="A")
        finally:
            unbind_cycle(token)
        late = await ws.create_post(outside.id, "captain", "Thank you.", author_callsign="Captain")
    finally:
        await ws.stop()
    created = {
        (event_type, data.get("post_id") or data["thread_id"]): data["cycle_id"]
        for event_type, data in events if event_type in (_POST_EVENT, _THREAD_EVENT)
    }
    assert created == {
        (_THREAD_EVENT, outside.id): "", (_THREAD_EVENT, inside.id): _CYCLE,
        (_POST_EVENT, post.id): _CYCLE, (_POST_EVENT, late.id): "",
    }


async def test_a_post_made_in_a_cycle_reaches_the_journal_through_the_runtimes_event_path(
    journal: CognitiveJournal, tmp_path: Path,
) -> None:
    host = _Host(cognitive_journal=journal)
    ws = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=host._emit_event)
    await ws.start()
    host.ward_room = ws
    try:
        assert _wire_cycle_post_recorder(runtime=host) is True
        channel = (await ws.list_channels())[0]
        thread = await ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four?", author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)
        try:
            post = await ws.create_post(thread.id, "agent-a", "All quiet on deck four.", author_callsign="A")
        finally:
            unbind_cycle(token)
        await host.drain()
    finally:
        await ws.stop()
    rows = _rows(tmp_path / "cognitive_journal.db")
    assert {key: (row["kind"], row["cycle_id"], row["thread_id"], row["author_id"]) for key, row in rows.items()} == {
        thread.id: ("thread", "", thread.id, "captain"), post.id: ("post", _CYCLE, thread.id, "agent-a"),
    }


async def test_a_routed_notice_names_the_post_that_set_it_off_and_keeps_its_cause(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="captain", title="Pumps", body="@Tucker status of the pumps?",
            author_callsign="Captain",
        )
        await _route(crew)  # the thread-created event, through the real router
        on_thread = {intent.target_agent_id: intent for intent in crew.sent}
        crew.sent.clear()
        post = await crew.ward_room.create_post(thread.id, "captain", "@Tucker and the coolant?", author_callsign="Captain")
        [data] = [data for event_type, data in crew.events if event_type == _POST_EVENT]
        await crew.router.route_event(_POST_EVENT, data)
        on_post = {intent.target_agent_id: intent for intent in crew.sent}
    finally:
        await crew.ward_room.stop()
    assert crew.tucker.id in on_thread and crew.tucker.id in on_post
    assert {intent.params["trigger_post_id"] for intent in on_thread.values()} == {""}
    assert {intent.params["trigger_post_id"] for intent in on_post.values()} == {post.id}
    # the reply nests under nothing, as before: the pipeline reads ``post_id`` as the parent (ward_room_pipeline.py)
    assert not any("post_id" in intent.params for intent in (*on_thread.values(), *on_post.values()))
    causes = [classify_cause(intent) for intent in (on_thread[crew.tucker.id], on_post[crew.tucker.id])]
    assert [(c.cause, c.sub_kind, c.trigger_thread_id, c.trigger_post_id) for c in causes] == [
        ("priority", "captain", thread.id, ""), ("priority", "captain", thread.id, post.id),
    ]


async def test_an_unread_dm_notice_names_its_latest_post_and_a_bare_thread_none(tmp_path: Path) -> None:
    ws = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ws.start()
    router = SimpleNamespace(route_event=AsyncMock())
    try:
        channel = await ws.get_or_create_dm_channel(_WRITER, _READER, "Bones", "Troi")
        bare = await ws.create_thread(channel.id, _WRITER, "Hello", "First words.", author_callsign="Bones")
        replied = await ws.create_thread(channel.id, _WRITER, "Rounds", "Rounds at 0800.", author_callsign="Bones")
        latest = await ws.create_post(replied.id, _WRITER, "And at 1600.", author_callsign="Bones")
        rt = SimpleNamespace(config=SystemConfig(), ward_room=ws, ward_room_router=router)
        agent = SimpleNamespace(id=_READER, agent_type="counselor", callsign="Troi")
        await ProactiveCognitiveLoop()._check_unread_dms(agent, rt)
    finally:
        await ws.stop()
    routed = {call.args[1]["thread_id"]: call.args for call in router.route_event.await_args_list}
    assert set(routed) == {bare.id, replied.id}
    assert {args[0] for args in routed.values()} == {_THREAD_EVENT}
    assert routed[replied.id][1]["post_id"] == latest.id
    assert "post_id" not in routed[bare.id][1]


async def test_a_notice_joins_the_cycle_that_made_its_post(journal: CognitiveJournal, tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    listener = cycle_post_listener(journal)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="captain", title="Pumps", body="Status of the pumps?",
            author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)  # O'Brien's cycle
        try:
            await crew.ward_room.create_post(
                thread.id, crew.obrien.id, "@Tucker the pumps need a drill.", author_callsign="O'Brien",
            )
        finally:
            unbind_cycle(token)
        for event_type, data in list(crew.events):
            await listener({"type": event_type, "data": data, "timestamp": time.time()})
        [data] = [data for event_type, data in crew.events if event_type == _POST_EVENT]
        crew.sent.clear()
        await crew.router.route_event(_POST_EVENT, data)
    finally:
        await crew.ward_room.stop()
    [notice] = [intent for intent in crew.sent if intent.target_agent_id == crew.tucker.id]
    agent = _make_agent()
    agent.id = crew.tucker.id
    agent._runtime = SimpleNamespace(cognitive_journal=journal, cycle_registry=CycleIdRegistry())
    answered = IntentResult(intent_id=notice.id, agent_id=agent.id, success=True, result="Drill set for 0900.")
    with patch.object(agent, "_run_cognitive_lifecycle", AsyncMock(return_value=answered)):
        await agent._run_cycle_bound_lifecycle(notice)
    with contextlib.closing(sqlite3.connect(tmp_path / "cognitive_journal.db")) as db:
        joined = db.execute(
            "SELECT c.agent_id, c.cause, c.sub_kind, p.cycle_id, p.author_id, p.kind "
            "FROM cycle_causes c JOIN cycle_posts p ON p.post_id = c.trigger_post_id"
        ).fetchall()
    assert joined == [(crew.tucker.id, "priority", "mention", _CYCLE, crew.obrien.id, "post")]
```

### Section 7: trackers

**P-T1** (`PROGRESS.md`; directly after S1a's entry, above BF-1030 S3b's)

SEARCH:
```
**BF-1030 S3b (2026-12-09), #1869 K-GATE-FLAKE, #1967 -- the stall-watchdog tests end their stalls away from every faulthandler dump.**
```
REPLACE:
```
**AD-1393 S1b (2026-12-09), #1973 -- each Ward Room post and thread records the cycle that made it, and each notice the post that set it off, so loop gain and reply share can be measured.**
- **The change.** The Ward Room's post-created and thread-created events carry `cycle_id` (the id bound where the post was made; "" outside one). New `cognitive/cycle_posts.py`: `cycle_post_row` and `cycle_post_listener`, wired by `finalize._wire_cycle_post_recorder` before the NATS event wiring, only with a real journal. `cognitive/journal.py`: table `cycle_posts` (post or thread id, kind, cycle id, thread, parent, author, time; no text) with the journal's retention and row cap. Every `ward_room_notification` carries `trigger_post_id` (router, `notice_intent`, and the BF-082 reroute through `get_unread_dms`' new `last_post_id`); never `post_id`, which the reply reads as its parent.
- **Not in this change.** The daily reconciliation (S2's on-demand recording coverage), metrics and API (S2), the shadow scheduler (S3). No setting; nothing the crew sees changes; replies nest as before. Guard `tests/test_ad1393_s1b_cycle_posts.py`. Contract `prompts/ad-1393-s1b-cycle-posts.md`.

**BF-1030 S3b (2026-12-09), #1869 K-GATE-FLAKE, #1967 -- the stall-watchdog tests end their stalls away from every faulthandler dump.**
```

**P-T2** (`DECISIONS.md`; directly after S1a's entry, above BF-1030 S3b's)

SEARCH:
```
### BF-1030 S3b -- short-bound stall-watchdog tests end their stalls away from every dump; the plugin keeps its re-arm policy (2026-12-09, #1869, #1967)
```
REPLACE:
```
### AD-1393 S1b -- each Ward Room post records the cycle that made it, each notice its trigger post (2026-12-09, #1973)

- *Scope.* New `src/probos/cognitive/cycle_posts.py`; `cognitive/journal.py` (`_SCHEMA_CYCLE_POSTS`, `record_cycle_post`, `prune`); `ward_room/messages.py` (post event, `get_unread_dms`), `ward_room/threads.py` (thread event); `ward_room_router.py`, `cognitive/drill_due_checker.py`, `proactive.py` (`trigger_post_id`); `startup/finalize.py` (`_wire_cycle_post_recorder`); new `tests/test_ad1393_s1b_cycle_posts.py`. Contract `prompts/ad-1393-s1b-cycle-posts.md`.
- *Recorded, never guessed.* A row holds the id bound at the Ward Room writer ("" = untagged). A routing task can inherit a poster's context, so S2 counts a post as a cycle's only when its author is the cycle's agent.
- *Param name.* `trigger_post_id`, never `post_id`: the agent's reply reads `post_id` as the post it nests under, and nesting does not change here.
- *Reconciliation cut.* A daily count needs a count of all posts and threads created in a window, which the Ward Room does not have (its one windowed post count, `count_all_posts_by_author`, counts one author's posts); S2 computes recording coverage on demand. Rejected: a `cycle_id` column on Ward Room posts (a migration for data pruned after 7 days), the Ward Room writing the journal (a layer dependency), recording at the 55 post call sites.

### BF-1030 S3b -- short-bound stall-watchdog tests end their stalls away from every dump; the plugin keeps its re-arm policy (2026-12-09, #1869, #1967)
```

The ledger pair is regenerated afterwards by `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

| # | Mutation | Killed by |
|---|---|---|
| M1 | post event without `cycle_id` | P1; E1; E2 |
| M2 | thread event without `cycle_id` | P1 |
| M3 | `cycle_id` fixed to "" | P1; E1; E2 |
| M4 | `type(event) is not dict` removed | R3 not-a-dict |
| M5 | `type(data) is not dict` removed | R3 data-not-a-dict |
| M6 | blank-id check removed | R3 blank-post-id, thread-without-id |
| M7 | thread row keyed by `data["post_id"]` | R2; E1 |
| M8 | another event type makes a row | R3 other-event; L1 |
| M9 | `_text` does not cut | R1 |
| M10 | a bool timestamp accepted | R4 bool |
| M11 | `isfinite` dropped | R4 not-finite |
| M12 | timestamp ignored (always `now()`) | R1; R4 int |
| M13 | a non-str cycle id kept (`str(...)`) | R5 |
| M14 | listener `except` removed | L2; L3 |
| M15 | `OR IGNORE` -> `OR REPLACE` | J1 |
| M16 | table not created in `start` | J1; J2 |
| M17 | an index dropped | J2 |
| M18 | age prune removed | J3 |
| M19 | cap removed, or `DESC` | J4 |
| M20 | `record_cycle_post` `except` removed | J5 |
| M21 | wiring type check -> `isinstance` or removed | W1 spec-mock |
| M22 | wiring Ward Room check removed | W1 no-ward-room |
| M23 | wired for other event types | W1 |
| M24 | wiring call removed from `finalize_startup`, or after the NATS wiring | W2 |
| M25 | router `trigger_post_id` removed | N1; E2; `test_ad628i_drill_due_checker.py:536` |
| M26 | router key named `post_id` | N1; E2 |
| M27 | router value from `thread_id` | N1 |
| M28 | `notice_intent` key missing | `test_ad628i_drill_due_checker.py:536` |
| M29 | BF-082 `post_id` not set | N2 |
| M30 | BF-082 `post_id` set to "" for a bare thread (`"last_post_id" in dm`) | N2 |
| M31 | `lp.id` not selected, or `t.id` selected | N2 |
| M32 | `author_id` dropped from the row | R1; E1; E2 |
| M33 | a thread row's parent non-empty, or a post's parent dropped | R1; R2 |
| M34 | `_seconds`' `except OverflowError` removed | R6 int-time-too-large-is-now |
| M35 | the event type's exact-`str` check removed | R6 type-a-str-subclass |
| M36 | `type(data) is not dict` -> `isinstance` | R6 data-a-dict-subclass |
| M37 | `_text`'s `type(value) is str` -> `isinstance` | R6 id-a-str-subclass |
| M38 | the listener builds the row before its `try` | L3 |
| M39 | the listener's `except Exception` -> `except BaseException` (the cancellation swallowed) | L4; L5 |
| M40 | `CognitiveJournal.record_cycle_post`'s `except Exception` -> `except BaseException` (the cancellation swallowed) | L5 |

R1 to R6, J1 to J5, L1 to L5, W1 to W2, P1, E1, N1, N2 and E2 are the tests in section 5's order.

Not killed, and recorded:
- `if not self._db: return` removed in `record_cycle_post`: the `except` catches `None.execute` (same behaviour).
- `data.get("post_id") or ""` against a type check: they differ only for a non-str value, which no producer emits.

## 8. Focused command and gate

How the set was built:
- The two new test files (S1b, S1a).
- Every test file that drives the Ward Room writers' events, the router, `notice_intent`, the BF-082 reroute or `get_unread_dms`.
- Journal and retention.
- The startup-wiring scans and the helper module.
- The architecture and census scans, and BF-987's census of drain loops (`tests/test_bf987_drain_prunes_finished_tasks.py` reads every test file under `tests/`: the first broad gate failed on this slice's own `drain` before that file was in this command).

40 files.

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1393_s1b_cycle_posts.py tests/test_ad1393_s1a_cycle_causes.py tests/test_cognitive_journal.py tests/test_database_retention.py tests/test_ad628i_drill_due_checker.py tests/test_unread_dms.py tests/test_combo_c_ad575c_dm_self_ref.py tests/test_bf164_stale_unread_dm.py tests/test_bf257_dm_receive_rate_limiter.py tests/test_ward_room_dms.py tests/test_ad1229_message_receipts_e2e.py tests/test_ward_room.py tests/test_ward_room_agents.py tests/test_ad616_router_hot_path.py tests/test_ad623_dm_convergence.py tests/test_ad637c_wardroom_nats.py tests/test_ad637d_system_events_nats.py tests/test_bf193_parallel_captain_dispatch.py tests/test_bf201_thread_post_cap.py tests/test_bf236_dispatch_dedup_gate.py tests/test_bf602_ward_room_shutdown_quiesce.py tests/test_bf1020_s4_notification_replies.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad1343_agent_stop.py tests/test_ad1360_s2a_producers.py tests/test_issue1969_ward_room_write_receipt.py tests/test_ad454_evidence_collector.py tests/test_events.py tests/test_ad1270a_startup_receipts.py tests/test_ad1228_standing_interests.py tests/test_bf239_ward_room_engagement_tracking.py tests/test_ad1324_srp_layout.py tests/test_layer_boundaries.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_bf987_drain_prunes_finished_tasks.py -q -n 0
```

Then:
1. Regenerate the ledger pair with `scripts/gen_ad_ledger.py`.
2. Once S1a and S1b are each reviewed and committed, run one broad gate for the batch: `scripts/run_test_gate.py --label ad1393-s1 --receipt logs/gates/ad1393-s1.receipt.json`.

## 9. What This Does NOT Change

- Reply nesting (`parent_id`), routing, cooldowns, rounds, caps, admission, priorities, TTLs, prompts, episodes and trust.
- The BF-082 reroute's `author_id` (the thread's author; see B3 and BF-1048, #2119).
- The Ward Room schema and its prune; the typed event dataclasses (`events.py:799-828`, unused by the producer).
- `wipe()`, the storage declaration and config. No new setting; `config/system.yaml` is not touched.
- S1a's files other than `journal.py`, whose blocks anchor on lines S1a did not add.

## 10. Acceptance Criteria

- Every block in section 6 applies, and each SEARCH occurs exactly once at the S1a head (`0488bc42`).
- The focused command passes. The architecture counts are unchanged.
- Diff Reviewer properties:
  - **P1:** for any post or thread, the Ward Room stores, returns and raises exactly as at base; each created event's payload is a superset of the base payload, with `cycle_id` equal to `current_cycle_id()` at the writer.
  - **P2:** every `ward_room_notification` the router builds has `trigger_post_id` (the event's `post_id`, or ""), and none has a `post_id` key. `notice_intent`'s params equal the router's for a new thread.
  - **P3:** at most one `cycle_posts` row per post or thread id. A second delivery keeps the first row. The listener and `CognitiveJournal.record_cycle_post` raise no Exception for any event or row (an Exception a logging hook raises in their `except` body's `logger.debug` is outside this property, as for S1a and the journal's other writers: #2116 AD3); a cancellation goes on through both (L4, L5; one that lands after the INSERT is queued may leave the row, which is true of the post). The listener builds the row inside its `try`: `cycle_post_row` checks each value it reads from the event by exact type, and an Exception that a stored key's `__eq__` raises in its `dict.get` lookups (a str subclass equal in value to a looked-up name, for one) stays in that `try` (L3); what that `__eq__` has already done, I/O included, is not undone. The listener is added only with a real `CognitiveJournal` and a Ward Room, before `_setup_nats_event_subscriptions`.
  - **P4:** the table holds no text from a post or thread; ids are cut to 128 characters.
  - **P5:** start on a journal from before this change keeps every row and adds the table and its three indexes. Prune uses the journal's `retention_days` and `max_rows`.
  - **P6:** no existing test file changes. No test calls an LLM, reads live data or sleeps; L5's barrier on aiosqlite's worker thread waits on an event the test sets, bounded at 10 s.
- PR body (the batch):

```
AD-1393 S1 (#1973): every cognitive cycle records why it ran, and every Ward Room post the cycle that made it

S1a
- New cognitive/cycle_cause.py: classify_cause (Ward Room notification -> priority/captain, priority/mention, priority/crew_dm or reaction; proactive think -> duty or free; game move -> free/game; DM -> priority/dm; else other; call reserved; raises no Exception), cycle_outcome, and record_cycle_cause (raises no Exception; passes over a missing or mock journal).
- cognitive/journal.py: table cycle_causes (ids, classes, times, an outcome word; no text), pruned with the journal's retention and row cap.
- cognitive_agent._run_cycle_bound_lifecycle writes one row per cycle under the id its journal rows carry; an error row when the lifecycle raises; none when cancelled while the lifecycle runs (a cancellation that lands in the write may leave the row, which is true of the cycle).
- Commits docs/research/crew-attention-budget-research.md unaltered (sha256: <recorded by the Builder>).

S1b
- The Ward Room's post-created and thread-created events carry cycle_id (the id bound where the post was made; "" outside one).
- New cognitive/cycle_posts.py and journal table cycle_posts (post or thread id, kind, cycle id, thread, parent, author, time; no text), written by a runtime event listener (raises no Exception; a cancellation goes on) wired before the NATS event wiring, only with a real journal; same retention and row cap.
- Every ward_room_notification carries trigger_post_id (router, notice_intent, and the BF-082 unread-DM reroute through get_unread_dms' last_post_id). Never post_id, which the reply reads as its parent: replies nest exactly as before.
- The daily reconciliation moves to S2 as on-demand recording coverage.

- No setting and nothing the crew sees changes. The baseline week counts from this merge.
- Tests: tests/test_ad1393_s1a_cycle_causes.py (19 functions, 49 cases), tests/test_ad1393_s1b_cycle_posts.py (23 functions, 40 cases); real journal, Ward Room, router and handle_intent on tmp_path; no LLM. One test joins a notice's cycle to the cycle that made its post.

Refs #1973
```

- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 11. Verified Against Codebase (2026-12-09, `840a95f0`; the lines into S1a's `cycle_cause.py` and `cognitive_agent.py` follow `0488bc42`, the head after amendment A3)

```
Read ward_room/messages.py:162-268      create_post; INSERT :245; after-commit :265
Read ward_room/messages.py:270-286      _after_post_commit emits WARD_ROOM_POST_CREATED (W1 anchor :283-286)
Read ward_room/messages.py:12, :397     current_cycle_id imported; episode correlation_id = current_cycle_id()
Read ward_room/messages.py:903-964      get_unread_dms: LEFT JOIN posts lp :939-943; SELECT :929-930 (W3); dict :955-963 (W4)
Read ward_room/threads.py:434-543       create_thread; INSERT :506; emit :535-543 (W2 anchor :541-543); import :14
Read ward_room/service.py:424-490       create_thread/create_post signatures unchanged by this change
Read ward_room/service.py:221-244, :365 get_stats totals; count_posts_by_author per thread (Q4)
Read cycle_trace.py:1-19, :57-59, :129-134   stdlib-only, any layer; current_cycle_id; entry_scope (HXI)
Read routers/wardroom.py:283, :355      entry_scope(kind="hxi_post") around Captain create_thread/create_post
Grep proactive.py:1616, :1677           cycle_scope for a think's posts
Read startup/communication.py:471-513   _ward_room_emit: emit_event_fn then NATS publish or create_task fallback
Read runtime.py:3394-3405               emit_event_fn=self._emit_event
Read runtime.py:1750-1769, :1903-1967   add_event_listener; NATS subscription per type; _setup_nats_event_subscriptions
Read runtime.py:1969-2055               _emit_event dict shape {"type","data","timestamp"}; local listener tasks held (BF-639)
Read runtime.py:4214-4232               _journal_prune_loop (Q4 owner); config_models/emergence.py:378-383 journal 14 d, 500k, 3600 s
Read startup/communication.py:715-729   journal start; prune task registered
Read startup/finalize.py:1399-1402      precedent: add_event_listener for WARD_ROOM_POST_CREATED
Read startup/finalize.py:4457-4467      F1 anchor; finalize_startup
Read startup/finalize.py:7149-7155      F2 anchor; _setup_nats_event_subscriptions (only call, :7153)
Read ward_room_router.py:359-423        coalescing (blind spot B2)
Read ward_room_router.py:425-700        route_event gates; find_targets_for_agent :1045-1081 (mention first)
Read ward_room_router.py:683-767        _route_to_agents; R1 anchor :683-686; params :747-760 (R2 anchor :757-760)
Read cognitive/drill_due_checker.py:329-356   notice_intent (R3 anchor :350-352)
Read tests/test_ad628i_drill_due_checker.py:161-233, :536-551   _crew, _route; the equality test
Read proactive.py:1263-1355             _check_unread_dms; event_data :1324-1331 (R4 anchor); route_event :1341
Read proactive.py:1357-1386             BF-257 budget reads config attributes
Read cognitive_agent.py:7671-7707       _self_post_ward_room_response; post_id=intent.params.get("post_id") :7700
Read cognitive_agent.py:8227-8229       self-post inside the lifecycle (bound cycle)
Read ward_room_pipeline.py:286-296, :386-393   post_id -> AD-1347 origin; parent_id when post_created
Grep cognitive_agent.py:10899, :11259, :11504, :11803-11805   notification prompt branch returns before generic Parameters:
Read cognitive/journal.py:160-283       schema; class (J1 anchor :212-215); start (J2 anchor :280-283)
Read cognitive/journal.py:324-420       prune (J3 anchor :376-378)
Read cognitive/journal.py:505-571       record_chain_trace; record_cycle_cause (S1a); J4 anchor :560-563
Read cognitive/cycle_cause.py:71-146    classify_cause wraps _classify, which reads trigger_post_id into the record only (S1a head, repaired)
Read cognitive/storage_declarations.py:68-91   cognitive.journal declaration, no table list
Read ws_event_stream.py:43-56, :470-542        exact-key allowlist (two other events only)
Read ui/src/store/useStore.ts:4135-4148        HXI reads thread_id only
Read cognitive/evidence_collector.py:113-123, :284-294   required-key check; _extract_payload takes payload or flat, not data (consumers row)
Read startup/finalize.py:1337-1402; config_models/emergence.py:136   collector listener only when emergence_collector.enabled (default False)
Read event_persistence.py:453, :455     both events undeclared (not durable)
Read events.py:798-828                  typed dataclasses (unused by the producer)
Read scripts/check_architecture_principles.py:42-55, :187-188   no magnitude gated; srp thresholds 500/15
Grep docs/development/architecture-baseline.yaml:579, :870, :1010, :1028, :1037   touched classes baselined (lines, methods)
Grep tests/fixtures/ad1346_store_census.py:119   journal.py file row
Read tests/test_ad1270a_startup_receipts.py:364-399   begin < first _wire_ call (the new call is late)
Read tests/test_ad1228_standing_interests.py:109-135  BF-708 _EmitHost shape
Read tests/test_bf239_ward_room_engagement_tracking.py:25-47   _make_agent
Read tests/test_unread_dms.py:134-179   _check_unread_dms harness
Read ward_room/service.py:317-323; ward_room/channels.py:30   DM channel name dm-<a8>-<b8>
Read types.py:58-87                     IntentMessage, IntentResult fields
Read cycle_trace.py:37, :57-66, :88-89  ContextVar default ""; bind_cycle exact non-empty str; cycle_scope binds a str (D10)
Read ward_room/messages.py:263-268, threads.py:521-526   commit, then the after-commit step in a try that logs Exception (D10)
Read runtime.py:1909-1918, :1998-2014   NATS callback awaits the listener under except Exception; NATS and local paths exclusive (D6)
Read runtime.py:1920-1928, :1950, :2016-2031   one JetStream subscription per listed type (durable None); subscribe task; one held task per local call (D8)
Read mesh/nats_bus.py:1019-1021         JetStream handler decodes json.loads(msg.data) (exact str keys, D10)
Read startup/communication.py:471-509   _ward_room_emit: emit_event_fn synchronous; router only in tasks (D10)
Read cognitive/cycle_cause.py:67-103    S1a's _text, classify_cause guard, _epoch (the pattern R6, L3, L4 mirror)
Read tests/test_ad1393_s1a_cycle_causes.py:449-481   S1a I6's holding journal (L4's model)
Grep PROGRESS.md:7, DECISIONS.md:21     tracker anchors (BF-1030 S3b headings, one each)
```

## 12. Absence Verified (2026-12-09)

```
AV1  CLAIM: no new name exists at the S1a head
     RUN:   Grep "cycle_posts|CyclePost|cycle_post_row|cycle_post_listener|record_cycle_post|_wire_cycle_post_recorder|last_post_id|test_ad1393_s1b|CYCLE_POST_EVENT_TYPES" (repo)
     FOUND: predictive_branching/engine.py:74 (a docstring idea, no key read) and its archived prompt
     HOLDS: yes
AV2  CLAIM: the two writers are the only inserts of posts and threads
     RUN:   Grep "INSERT (OR \w+ )?INTO (posts|threads)\b" src -> threads.py:506, messages.py:245
     HOLDS: yes
AV3  CLAIM: no notification sets post_id; one reader reads it
     RUN:   Grep 'params\.get\("post_id"|params\["post_id"\]|"post_id": data' src -> cognitive_agent.py:7700
     RUN:   git show 0488bc42:<file> | grep -n post_id, for ward_room_router.py, ward_room/threads.py, ward_room/service.py -> 27 lines: router 9 (:600 a comment on the [ENDORSE] prompt; :1174-1247 [ENDORSE] parsing and its trust signal); threads 13 (result dicts :30-77, :404, :423, :1105-1152; the peer-repetition event :592 and the repetition episode :684; id lists :954-979); service 5 (get_post, edit_post :492-498)
     RUN:   Grep src/probos/ward_room "IntentMessage|ward_room_notification" -> none; the router's notification params (:747-760) hold no post_id
     FOUND: none of the 27 builds or reads a notification's params (round 3, R3-4: the earlier result "none" was wrong)
     HOLDS: yes
AV4  CLAIM: no existing test fails when the created events gain cycle_id
     RUN:   Grep tests "(WARD_ROOM_(POST|THREAD)_CREATED|ward_room_(post|thread)_created)(\.value)?\"?,\s*\{" (0032a5a1) -> 13 lines in test_ad637c_wardroom_nats.py, test_bf236_dispatch_dedup_gate.py, test_bf602_ward_room_shutdown_quiesce.py (round 3: the earlier first search was shorthand, and the second gives no match as written)
     PROVEN: the broad gate ad1393-s1-b on 0032a5a1 (61,401 passed, 0 failed) ran every existing test file unchanged (P6)
     HOLDS: yes
AV5  CLAIM: notification params are compared whole only by the drill equality test
     RUN:   Grep tests "\.params == \{|params\) == \{|sorted\(.*\.params\)|set\(.*\.params\)" -> 11 lines (ad1053:131, ad1378_s1_e2e:198, ad448:43, ad480:459, ad700a:66, :94, ad869:184, ad983d:121, bf889:794, bf990:176, cognitive_agent_skills:286); none compares a dict with a thread_id key, so none is a ward_room_notification's params
     HOLDS: yes
AV6  CLAIM: no HXI or WebSocket consumer rejects an extra key
     RUN:   Grep src "ward_room_post_created|ward_room_thread_created" -> no ws/projector file; ws_event_stream.py:43-56 allowlist names two other events
     HOLDS: yes
AV7  CLAIM: no Ward Room method counts all posts and threads created in a window
     RUN:   Grep src/probos/ward_room "async def count_|async def get_stats" (0488bc42) -> service.py:221 get_stats (totals), :361 count_threads (per channel), :365 count_posts_by_author (per thread), :454 count_pruneable; threads.py:275 count_threads, :286 count_posts_by_author, :297 count_all_posts_by_author (one author's undeleted posts, optional since: the one windowed post count; service.py:369-383 get_agent_comm_stats calls it), :1024 count_pruneable (threads past retention); messages.py:712, :736 count_endorsements_by_voter / count_endorsements_for_author (one agent's endorsements, optional since)
     HOLDS: yes for the claim as narrowed (round 3, R3-3: the earlier claim "no count over a time window" and its result omitted count_all_posts_by_author)
AV8  CLAIM: no existing test fails when get_unread_dms rows gain last_post_id
     RUN:   Grep tests "get_unread_dms" (0032a5a1) -> 8 files: test_ad1229_message_receipts_e2e, test_ad632b_query_handler, test_bf164_stale_unread_dm, test_bf903_ward_room_scope, test_combo_c_ad575c_dm_self_ref, test_proactive, test_unread_dms, test_ward_room_dms (round 3: the earlier line named 6 files and an elided pattern)
     PROVEN: the broad gate ad1393-s1-b on 0032a5a1 (61,401 passed, 0 failed) ran each of them unchanged (P6)
     HOLDS: yes
AV9  CLAIM: no chain step requests unread_dms (no prompt renders the new key)
     RUN:   Grep "unread_dms" config/** src/probos/cognitive/** -> sub_tasks/query.py only
     HOLDS: yes
AV10 CLAIM: nothing hashes or dedups intents by their whole params
     RUN:   Grep src "(json\.dumps|repr|hash|sha\w*|md5)\([^)]*\.params|sorted\([^)]*params\.items" -> escalation.py:62, prompt_builder.py:300,:312 (task/descriptor params)
     HOLDS: yes
AV11 CLAIM: no existing test that counts or compares event listeners fails with finalize's new listener
     RUN:   Grep tests "len\(.*_event_listeners\)|_event_listeners\)? ?==" -> ad637d:275; ad1228:1526, :1548, :1576; ad1133:1221-1441 (`_live_event_listeners`, another list, runtime.py:1469) (round 3: the earlier pattern was shorthand and its result omitted ad1133)
     PROVEN: the broad gate ad1393-s1-b on 0032a5a1 (61,401 passed, 0 failed)
     HOLDS: yes
AV12 CLAIM: the two writers are the only emitters of the post-created and thread-created events
     RUN:   Grep src "WARD_ROOM_(THREAD|POST)_CREATED|ward_room_(thread|post)_created\"" -> emits threads.py:535, messages.py:279; proactive.py:1342 calls route_event directly; drill_due_checker.py:342 is a param; the rest are readers and declarations
     HOLDS: yes
AV13 CLAIM: only bind_cycle and cycle_scope set CURRENT_CYCLE_ID (so current_cycle_id() returns a str)
     RUN:   Grep src "CURRENT_CYCLE_ID\.set\(" -> cycle_trace.py:66, :89
     HOLDS: yes
AV14 CLAIM: nothing awaits or cancels the in-memory listener tasks (a cancelled listener task propagates to no caller)
     RUN:   Grep src "_event_listener_tasks" -> runtime.py:1474, :2027-2028, :2048-2049, :2219 (escalation adds its own task)
     HOLDS: yes
AV15 CLAIM: S1b's source adds no task-creation site and no database connection, and S1b changes no architecture baseline or config
     RUN:   git diff 0488bc42 3ce9a0ca -- src/probos/ | grep -n -E "^\+.*(connect\(|create_task|ensure_future|call_later|add_done_callback|Thread\()" -> none
     RUN:   Grep src/probos/cognitive/cycle_posts.py "connect|create_task|ensure_future|call_later|Thread\(" -> none
     RUN:   git diff 0488bc42 3ce9a0ca --stat -- docs/development/architecture-baseline.yaml config/ -> none
     HOLDS: yes
```

## 13. Check again at build time (and the live check, the Captain's)

At build time:
- If S1a's review changed `journal.py`, `PROGRESS.md` or `DECISIONS.md`, re-run each SEARCH. J1 to J4, P-T1 and P-T2 anchor on lines S1a did not add.
- If S1a renames `MAX_ID_CHARS` or `classify_cause`, update `cycle_posts.py` and the test imports.

Live check (Captain, after deploy and restart; read-only on `%LOCALAPPDATA%\ProbOS\data`):
1. `cognitive_journal.db`: `SELECT kind, cycle_id = '' AS untagged, COUNT(*) FROM cycle_posts WHERE created_at > strftime('%s','now','-1 day') GROUP BY 1, 2;`
2. Coverage by hand until S2 ships. `ward_room.db`: `SELECT (SELECT COUNT(*) FROM posts WHERE created_at > strftime('%s','now','-1 day')) + (SELECT COUNT(*) FROM threads WHERE created_at > strftime('%s','now','-1 day'));`. Expect it to equal query 1's total, give or take posts made at the window's edge; fewer recorded rows means lost events.
3. `cognitive_journal.db`: `SELECT COUNT(*) FROM cycle_causes WHERE trigger_post_id != '' AND started_at > strftime('%s','now','-1 hour');`. Expect most `reaction` and `priority` rows.

## 14. Prior Art and Blind Spots

Internal:
- AD-1360 (`cycle_trace`, `entry_scope`): the id at the writer. Adopted.
- S1a's `cycle_causes` and `trigger_post_id`: the other end of the join. Adopted.
- AD-628i's `_crew` harness and BF-708's borrowed-method host: real router and real event path in tests. Adopted.
- S1a round 1 (F1 a claim that did not hold under cancellation, F2 an odd input raising before a `try`; amendment A2): the same claims and guards here (D6, D10, R6, L3, L4). Adopted.

External: S1a's review (2026-12-09) holds: OpenTelemetry span links ([Datadog](https://docs.datadoghq.com/tracing/trace_collection/span_links/), [SigNoz](https://signoz.io/docs/traces-management/guides/span-links/)). `trigger_post_id` is a link to a post another cycle made, not a parent. No new searches were run: recording an event into a row is ProbOS-specific plumbing. Reference projects judged on 2026-12-09, the same day as S1a: none applies; no row updates.

Blind spots:
- **B1:** a post made before `finalize` wires the listener (boot posts), or lost on a NATS subscription failure, has no row. S2's coverage shows it.
- **B2:** the router coalesces a burst of posts per thread (`ward_room_router.py:359-423`): only the last post of a burst is ever a trigger. S2's loop gain counts routed posts.
- **B3:** the BF-082 reroute sends the thread's author (`messages.py:929`, `:958`), not the unread post's. When the unread agent opened the thread, `find_targets_for_agent` excludes that author (`ward_room_router.py:1069-1081`). The notice then goes to the peer who replied: that peer's cycle records its own post as `trigger_post_id`, with the unread agent as `trigger_author_id`. After a Captain reply it goes to nobody. These cycles are `priority`/`crew_dm` (`cycle_cause.py:115-116`), never `reaction`. For `crew_dm` rows dated before BF-1048 merges, S2 must not read `trigger_author_id` as the trigger post's author. This predates S1b and is not fixed here (BF-1048, #2119).
- **B4:** HXI posts carry an entry id that has no `cycle_causes` row. S2 classes them by author.
- **B5:** system notices may carry an inherited poster's id (D2). S2 requires the author to equal the cycle's agent.
- **B6:** HXI clients now receive an opaque 12-hex `cycle_id` on these events. It is the same id episodes already store as `correlation_id`.
