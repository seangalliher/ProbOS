# AD-1393 S2b (#1973, slice 2b of AD-1393): recording coverage, reply share and the crew's latency to the Captain, read-only on the journal router

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Status:** Revision 1 (2026-12-17, after review round 1), ready for re-review. **Base:** origin/main `d4fdc705b144b340a5cef24f31819fcadc9ef951`. **Batch:** AD-1393 S2b (this), S3a (`prompts/ad-1393-s3a-shadow-attention-policy.md`), S3b (`prompts/ad-1393-s3b-attention-replay-report.md`); one broad gate for the three, each its own Builder milestone, focused check and review round, built in that order. **Dependencies:** AD-1393 S1a, S1b (#2120) and S2a (#2181, merge commit `470eb988`). S3a and S3b take nothing from this slice, and this slice takes nothing from them. **Estimated size:** about 250 lines of code (Ward Room read 55, service 4, journal read 35, pure functions 110, route 25, trackers 20) and about 300 lines of tests. **Estimated tests:** 18 functions, 24 cases, in `tests/test_ad1393_s2b_crew_attention_conversation.py`; no existing test changes.
**Allocates:** no AD or BF number (AD-1393 is #1973).

### Revision 1 (2026-12-17)

Review round 1 (gpt-6.1-sol) found one P2: per-day coverage compares two different stamps of the same post, so a post that straddles a UTC midnight counts on one day in the Ward Room and on the next in the journal, and the per-day ratio reads 0 on one side and None (or above 1) on the other, after recording is complete. **Decision: A, keep the reads and state the limit as a tested statement.** The candidate's SQL and functions are unchanged; text and one test change.

| # | Change | Reason | Read-back (executed 2026-12-17 against `d4fdc705` and the candidate in `G:\tmp\b1973-camp`) |
|---|---|---|---|
| R1 | New **D11 Two stamps per post**; D1's "Recorded" and "Coverage" rows and D5 point to it | The P2: the contract described per-day coverage without saying which stamps it compares | `ward_room/messages.py:236` `now = time.time()`, `:242-247` the INSERT with `post.created_at`, `:261` `await self._db.commit()`, `:263` `_after_post_commit`, `:280` `self._emit(EventType.WARD_ROOM_POST_CREATED, {`; `ward_room/threads.py:497` `now = time.time()`, `:520` commit, `:535` thread-created emit; `startup/communication.py:470-472` `_ward_room_emit` calls `emit_event_fn`, `:512` passes it to `WardRoomService`; `runtime.py:1983` `"timestamp": time.time()`; `cycle_posts.py:98-99` `created_at` is the event's `timestamp`, else `now()`. The event payloads carry no `created_at` (`messages.py:280-288`, `threads.py:535-543`) |
| R2 | Docstrings: Section 1 (the deleted-posts parenthetical), Section 3 (`recorded_by_day` names its stamp), Section 4 (`coverage` states the stamps and the straddle), Section 5 (the route says a near-midnight post can fall on different days) | Rule (a): the original "records each at creation" was stronger than the listener (it records from the event, after the commit, and can lose one) | `cycle_posts.py:98-99` as above; the only `DELETE FROM cycle_posts` statements are the journal's prune (AV5) |
| R3 | New test E2 `test_a_post_whose_two_stamps_straddle_a_utc_midnight_counts_on_each_side` (S1b's real listener, both real stores, chosen stamps 0.01 s either side of the start of UTC day 1001, no clock) | The reviewer: E1 gives both stores one stamp, so no test showed the seam | Executed: the new test block, copied to `G:\tmp\arch-probe-s2b\`, run with `pytest.exe G:/tmp/arch-probe-s2b -c G:/tmp/b1973-camp/pyproject.toml -o pythonpath=G:/tmp/b1973-camp/src -o addopts= -n 0 -q -p no:cacheprovider`: `26 passed` (the file's 24 cases and 2 probe checks, one of them asserting `probos.__file__` is under `G:/tmp/b1973-camp/src/`) |
| R4 | Counts: 18 functions, 24 cases (header, section 6, the PROGRESS text, section 13); mutants 23 (sections 8, 11, 13) | The original file had 17 functions and 23 cases (its section 6 table sums to 23); the four "22 cases" statements were a miscount. E2 adds one function and one case | The run in R3: 24 cases in the file |
| R5 | Mutation row M23 (the Ward Room's day number by `ROUND` instead of `CAST`), killed by E2 only; the campaign is 23 mutants | A new behaviour gets a row | Executed stdlib probe in the same run: SQLite gives `CAST(86486399.99 / 86400 AS INTEGER) = 1000`, `ROUND(86486399.99 / 86400) = 1001.0` (E2's Ward Room stamp); W1's five day-number inputs give the same day under both |
| R6 | Sections 2 (two rejected designs), 6, 9, 10 (property 8), 11, 12, 13, 14 (how to read a day off by one), 15, 16 (AV5), 17 (B6) | Kept true after R1 to R5 | The lines cited in those sections |

**Why A, and why not B or C.** Ranked by correctness: B (match ids) > C (carry the Ward Room's stamp) > A. By size and review surface: A (text and one test) < B < C. By reversibility: A and B add no schema; C changes two shipped event payloads and S1b's listener.
- **The reviewer's "ordinary reach" is right**: no fault is needed; any post made within its own write time before a UTC midnight does it. The size of the effect is bounded: one post moves across one midnight, so a day of N Ward Room posts is off by one (1/N in its ratio); in the totals the two sides cancel when both stamps are in the window; at the window's start a post can add one recorded row without its Ward Room row. How often it happens is not measured: at the live rate of about 1,700 posts a day (issue #1972) it is about 0.02 posts a second, so the expected number of straddles per midnight is 0.02 times the gap in seconds (about 0.001 for a 50 ms gap, about 0.02 for a 1 s gap); the gap itself is not measured.
- **A documented, tested limit is enough here** because the number's one reader is the Captain through this route (AV1), its purpose is to show a listener that loses posts (live check 1: a value well under 1 over the window), and an off-by-one at a midnight does not look like that on any day that holds more than a few posts. A day with few posts (the window's first or last partial day) can read low or above 1 from one straddle; D11, the `coverage` docstring and live check 1 say so.
- **B loses** on size and on a new limit of its own: both reads would return id lists instead of counts (about 12,000 posts in a 168-hour window at the live rate), with a row cap whose overflow makes coverage partial, and, by my reading, tests A2, A3, W1, J1, H1 and E1 and mutation rows M1, M2, M12, M14 and M15 would change; it is the right design if a later slice needs exact per-day coverage, and it needs no migration then.
- **C loses** on scope: it changes the payloads of the post-created and thread-created events (`messages.py:280`, `threads.py:535`) and S1b's shipped listener, three files outside this slice, and the journal keeps 14 days of rows with the old stamp.
- E2 holds the limit as a statement, not as a requirement; its comment says a read that matched ids would change it.

## 0. The cut of this batch

S2a's section 0 cut what is left of #1973 into S2a (merged), S2b, S3a and S3b, at about 500, 580 and 520 lines. This set keeps that cut and its order, with two changes, both inside the rows:

| Slice | What it changes | Size (code + tests) | Default |
|---|---|---|---|
| **S2b (this)** | a windowed Ward Room read (posts and threads per UTC day, replies by author, the Captain's posts with their first crew reply); a windowed journal read (`cycle_posts` per day and kind, `direct_message` cycles); pure functions; `GET /api/journal/crew-attention/conversation?hours=N` | about 530 | read-only; no setting |
| S3a | the pure policy and its ledger; the `crew_attention_shadow` table; the two hooks; the setting `cognitive_journal.crew_attention_shadow` (default false) | about 600 (at the guide; a fallback split is named in S3a's section 0) | setting off; shadow only |
| S3b | the replay of the policy over S3a's rows or S1's rows for any parameter set; the would-block report by thread; self-initiated multi-turn activities v1 | about 590 | read-only |

- **S2b gets its own route** instead of new keys on S2a's: S2a's H3 pins the exact key set of an unavailable report (`tests/test_ad1393_s2a_crew_attention_metrics.py:324`), and this slice reads a second store (the Ward Room), whose failure is reported apart from the journal's.
- **Multi-turn activities stay in S3b.** They are a metric (issue scope 2), but adding them here would take S2b to about 680 lines; S3b, at about 590 with them, has the room.

## 1. Problem

S2a serves cycles, token shares and loop gain (`routers/journal.py:69-84`). Three of the issue's measures have no reader:

- **Recording coverage.** S1b records each Ward Room post and thread in `cycle_posts` from the post-created and thread-created events (`cycle_posts.py:38`); a lost event leaves no row and no trace. S1b's DECISIONS entry moved the daily count to S2 because the Ward Room has no windowed count of all posts (`DECISIONS.md:397`); its one windowed post count is per author (`ward_room/threads.py:296-318`).
- **Per-agent reply share and top-3 concentration** (issue scope 2; the epic's "per-agent reply share: flatter").
- **Latency from a Captain post to the first crew reply, and of the Captain's direct messages** (the epic's "Captain → first useful reply latency: no worse", AD-1390, BF-932). Decision 5 of 2026-11-30 defines "useful" in code as a crew author, not deleted, in the thread after the Captain's post, with the first reply the Captain endorsed as the secondary measure, and the DM latency as cycle start to end plus the queue wait.

## 2. Solution

- **`ward_room/threads.py`:** `ThreadManager.get_conversation_counts(since, until, *, not_crew, limit)`: four SELECT statements on the Ward Room's connection. **`ward_room/service.py`:** a one-line delegate, as `count_posts_by_author` delegates (`service.py:366-368`).
- **`cognitive/journal.py`:** `CognitiveJournal.get_conversation_counts(since, until, *, limit)`: two SELECT statements.
- **`cognitive/crew_attention_metrics.py`:** pure functions `latency_summary`, `coverage`, `reply_share`, `captain_post_latency`, `direct_message_latency`, `conversation_report`, and the constants `NOT_CREW_AUTHORS`, `MAX_LATENCY_ROWS`.
- **`routers/journal.py`:** `GET /api/journal/crew-attention/conversation?hours=N` (1 to 168, default 24).

Heavier designs not taken:
- **A `cycle_id` column on Ward Room posts** (rejected by S1b, `DECISIONS.md:397`): a migration for rows pruned after 7 days.
- **Joining the two databases** (`ATTACH`): one connection would hold both files' locks; two reads and a join in Python on per-day counts is enough.
- **Streaming latencies into a histogram table:** a writer for a number read a few times a day; the Captain's posts are about 30 a day (`issue-1972`, "1,700 Ward Room posts, 30 of them the Captain's").
- **Matching post ids across the two stores** (Revision 1, option B): both reads would return id lists with a row cap of their own, for a one-post shift at a UTC midnight (D11).
- **Carrying the Ward Room's stamp in the post-created and thread-created events** (Revision 1, option C): changes two event payloads and S1b's listener, outside this slice.

## 3. Decisions

- **D1 Where each number comes from.**

| Number | Source | Excludes |
|---|---|---|
| Ward Room posts, threads per UTC day | `posts`, `threads` by `created_at` (deleted posts included: `cycle_posts` records each at creation) | rows the Ward Room pruned (D5) |
| Recorded posts, threads per UTC day | `cycle_posts` by `created_at` (the event's stamp, after the Ward Room's commit, D11) and `kind` (`post`, `thread`; `cycle_posts.py:35-36`) | rows the journal pruned |
| Coverage | recorded / Ward Room, per day and over the window, each side by its own stamp (D11); ids are not matched | days where the Ward Room count is 0 (ratio None) |
| Reply share | `posts` not deleted, by `author_id` | authors in `NOT_CREW_AUTHORS`; thread openings (they are in `threads`) |
| Captain post latency | posts and threads with author `captain`; the first post in the thread after it, not deleted, author not in `NOT_CREW_AUTHORS` | Captain posts past `MAX_LATENCY_ROWS` (reported as `capped`) |
| First endorsed reply | as above, and the Captain voted the reply `up` (`endorsements.voter_id = 'captain'`, as the HXI sends it, `ui/src/components/wardroom/WardRoomEndorsement.tsx:19`) | the same |
| Direct-message latency | `cycle_causes` rows of cause `priority`, sub-kind `dm`: duration `ended_at - started_at`; queue wait `started_at - intent_created_at` when `intent_created_at > 0` | rows past `MAX_LATENCY_ROWS` |

- **D2 What the author `captain` holds.** Besides the Captain's own posts, code posts under that id: the bridge alert threads (`ward_room_router.py:1323`, `:1387`), the recreation service's game threads (`recreation/service.py:201`) and shell commands (`experience/commands/commands_procedure.py:337`). They are counted as Captain posts; an alert that draws no reply shows as `unanswered`. The cycle registry records an HXI post's entry kind in memory only (`cycle_trace.py:192-205`), so no stored field tells the Captain's posts apart; the report says so in its docstring.
- **D3 What `priority/dm` holds.** `classify_cause` gives it to every `direct_message` intent (`cycle_cause.py:132-133`); the Captain's chat route builds one (`routers/agents.py:3692-3698`), and 14 other `src` lines build one too (AV2). The section is named `direct_messages`, not "the Captain's DMs".
- **D4 `NOT_CREW_AUTHORS = ("captain", "system", "")`.** The literal authors `src` passes for posts are `captain` and `system` (AV3); the empty string is the absence of an author. The Ward Room read takes the tuple as a parameter (the route passes the constant), so the Ward Room imports nothing from the metrics module and the list has one home.
- **D5 Window.** 1 to 168 hours, as S2a (`MAX_WINDOW_HOURS`). The Ward Room prunes a thread when its `last_activity` is older than `retention_days` (default 7, `ward_room/threads.py:1000-1007`), and a thread's `last_activity` is at least the time of its latest post, so a post younger than the retention is kept with its thread when the retention is the default; the coverage of a window longer than a configured retention reads low. Day numbers are `created_at // 86400` (UTC), each store by its own `created_at` (D11); the report gives each day's start time, not a date string, so the module needs no calendar.
- **D6 Percentiles.** Nearest rank: the median is the value at rank `ceil(0.5 n)`, the 90th percentile at `ceil(0.9 n)`; seconds rounded to 3 places.
- **D7 Failure.** Log-and-degrade per store, as S2a's D7: each read returns None without its store or when a statement raises an Exception (logged at DEBUG); a section that needs a missing store is `{"available": false}`; the route has no `try`.
- **D8 Cost.** The Ward Room has no index on `posts.created_at` alone (`ward_room/models.py:183-189`), so the two per-day counts and the replies count scan the `posts` table, which holds the retained threads (7 days by default, plus Captain and endorsed threads, `ward_room/threads.py:1011-1014`). The two first-reply subqueries use `idx_posts_thread_created` (`models.py:189`). The journal reads use `idx_cycle_posts_created_at` and `idx_cycle_causes_started_at` (`journal.py:226`, `:206`).
- **D9 Privacy.** Ids, times and counts: no title, body or prompt leaves either store.
- **D10 No setting.** On demand, read-only; the route answers `available: false` per section when the runtime has no journal (`cognitive_journal.enabled`) or no Ward Room.
- **D11 Two stamps per post (Revision 1).** The Ward Room stamps a post's `created_at` before its INSERT (`ward_room/messages.py:236-247`; a thread at `ward_room/threads.py:497`); the runtime stamps the post-created or thread-created event when it is emitted, after the commit (`messages.py:261-280`, `threads.py:520-535`, `runtime.py:1983`); S1b stores that event stamp as `cycle_posts.created_at` (`cycle_posts.py:98-99`). Coverage counts each store by its own stamp and matches no ids. The journal's stamp is later than the Ward Room's by the time from the stamp to the emit (three statements and a commit on the Ward Room's one connection, longer when that connection is busy; not measured). Hence: a post or thread made within that gap before a UTC midnight counts on the earlier day in the Ward Room and on the later day in the journal; each of those days is off by one, so a day's ratio can read low or above 1; when both stamps are in the window, the totals count it once on each side. One made within that gap before the window's start counts in the journal's totals only. E2 holds this as a stated limit (Revision 1 gives the reasons for keeping it).

## 4. Consumers

| Consumer | Effect |
|---|---|
| `GET /api/journal/crew-attention/conversation` (new) | The one caller of the two new reads and of `conversation_report` in this slice (AV1) |
| `GET /api/journal/crew-attention` (S2a) | Unchanged; its functions and body are not edited |
| Ward Room writers on the same connection | A write awaits behind a read in flight on aiosqlite's worker thread (B1) |
| HXI (`ui/src`) | Calls no `/api/journal` path (AV1); a panel would be the HXI lane's (section 12) |

## 5. Interface

```python
# src/probos/ward_room/threads.py (ThreadManager) and src/probos/ward_room/service.py (WardRoomService, delegate)
async def get_conversation_counts(self, since: float, until: float, *, not_crew: tuple[str, ...], limit: int) -> dict[str, Any] | None: ...
# -> {"posts_by_day": [{"day", "count"}], "threads_by_day": [{"day", "count"}],
#     "replies_by_author": [{"author_id", "replies"}],
#     "captain_posts": [{"kind", "thread_id", "created_at", "first_reply_at", "first_endorsed_at"}]}

# src/probos/cognitive/journal.py (CognitiveJournal)
async def get_conversation_counts(self, since: float, until: float, *, limit: int) -> dict[str, Any] | None: ...
# -> {"recorded_by_day": [{"day", "kind", "count"}], "dm_cycles": [{"started_at", "ended_at", "intent_created_at"}]}

# src/probos/cognitive/crew_attention_metrics.py
NOT_CREW_AUTHORS, MAX_LATENCY_ROWS (2000), DAY_SECONDS (86400)
def latency_summary(values: list[float]) -> dict[str, Any]: ...
def coverage(spoken: dict[str, Any] | None, recorded: dict[str, Any] | None) -> dict[str, Any]: ...
def reply_share(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def captain_post_latency(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def direct_message_latency(rows: list[dict[str, Any]]) -> dict[str, Any]: ...
def conversation_report(spoken: dict[str, Any] | None, recorded: dict[str, Any] | None, *, since: float, until: float) -> dict[str, Any]: ...
```

The route's body: `{"hours", "window": {"since", "until"}, "coverage", "replies", "captain_posts", "direct_messages"}`; each of the last four holds `"available"`.

## 6. Tests

`tests/test_ad1393_s2b_crew_attention_conversation.py`: 18 functions, 24 cases.

| Id | Test | Cases |
|---|---|---|
| A1 | `test_latency_summary_takes_the_nearest_rank_median_and_p90` | 2 |
| A2 | `test_coverage_lines_up_days_and_kinds_and_divides_recorded_by_ward_room` | 1 |
| A3 | `test_coverage_without_either_store_is_unavailable` | 2 |
| A4 | `test_reply_share_leaves_out_non_crew_authors_and_ranks_the_top_three` | 1 |
| A5 | `test_captain_post_latency_counts_answered_unanswered_and_endorsed` | 1 |
| A6 | `test_direct_message_latency_takes_duration_and_queue_wait` | 1 |
| A7 | `test_a_section_at_the_row_limit_says_it_is_capped` | 1 |
| W1 | `test_the_ward_room_counts_posts_and_threads_by_day_in_the_window` | 1 |
| W2 | `test_the_first_reply_is_the_first_crew_post_after_the_captains_that_is_not_deleted` | 1 |
| W3 | `test_the_first_endorsed_reply_needs_the_captains_up_vote` | 1 |
| W4 | `test_the_ward_room_read_without_a_database_or_with_a_raising_statement_gives_none` | 2 |
| J1 | `test_the_journal_counts_recorded_posts_by_day_and_kind_and_reads_the_dm_cycles` | 1 |
| J2 | `test_the_journal_read_unstarted_or_with_a_raising_statement_gives_none` | 2 |
| H1 | `test_the_route_reports_both_stores_for_the_last_hours` | 1 |
| H2 | `test_hours_outside_one_to_168_are_refused` | 3 |
| H3 | `test_without_either_store_each_section_is_unavailable` | 1 |
| E1 | `test_a_post_the_s1b_listener_did_not_record_lowers_coverage_below_one` | 1 |
| E2 | `test_a_post_whose_two_stamps_straddle_a_utc_midnight_counts_on_each_side` (Revision 1) | 1 |

A real `WardRoomService` and a real `CognitiveJournal` on `tmp_path`; Ward Room rows with chosen times are written by the test through a second connection (`aiosqlite.connect` as an async context manager), because the service stamps `created_at` with the clock (`ward_room/messages.py:242-246`). The route runs through httpx's `ASGITransport` in the test's own loop, as S2a's H tests do. E1 crosses the seam: a Ward Room post's event is recorded by S1b's own listener (`cycle_post_listener`), a second post's event is not, and the route's coverage for that day reads 0.5. E2 crosses the same seam with the two stamps a real post has (D11): the Ward Room's 0.01 s before the start of UTC day 1001, the event's 0.01 s after, recorded by S1b's listener; it reads both stores over two days and over a window that starts at that midnight, and asserts the per-day split, the totals and the window-start case. No LLM runs, nothing sleeps, no live data is read.

## 7. Implementation

### Section 1: `src/probos/ward_room/threads.py`

SEARCH (matches once: `ward_room/threads.py:314-320`):
```python
            sql = "SELECT COUNT(*) FROM posts WHERE author_id = ? AND deleted = 0"
            params = (author_id,)
        async with self._db.execute(sql, params) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else 0

    async def browse_threads(
```
REPLACE:
```python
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
```

### Section 2: `src/probos/ward_room/service.py`

SEARCH (matches once: `ward_room/service.py:366-370`):
```python
    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        """AD-614: Count posts by a specific author in a thread."""
        return await self._threads.count_posts_by_author(thread_id, author_id)

    async def get_agent_comm_stats(
```
REPLACE:
```python
    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        """AD-614: Count posts by a specific author in a thread."""
        return await self._threads.count_posts_by_author(thread_id, author_id)

    async def get_conversation_counts(
        self, since: float, until: float, *, not_crew: tuple[str, ...], limit: int,
    ) -> dict[str, Any] | None:
        """AD-1393 S2b (#1973): ``ThreadManager.get_conversation_counts`` for the window ``[since, until)``."""
        return await self._threads.get_conversation_counts(since, until, not_crew=not_crew, limit=limit)

    async def get_agent_comm_stats(
```

### Section 3: `src/probos/cognitive/journal.py`

SEARCH (matches once: `journal.py:1161-1166`):
```python
        except Exception:
            logger.debug("AD-1393 S2a: crew attention counts query failed", exc_info=True)
            return None
        return {"tokens": tokens, "cycles": cycles, "posts": posts, "held_since": held_since}

    async def get_decision_points(
```
REPLACE:
```python
        except Exception:
            logger.debug("AD-1393 S2a: crew attention counts query failed", exc_info=True)
            return None
        return {"tokens": tokens, "cycles": cycles, "posts": posts, "held_since": held_since}

    async def get_conversation_counts(self, since: float, until: float, *, limit: int) -> dict[str, Any] | None:
        """AD-1393 S2b (#1973): what this journal recorded for the window ``[since, until)``, for the crew attention metrics.

        * ``recorded_by_day``: ``cycle_posts`` rows whose ``created_at`` is in the window, by UTC day number
          (``created_at`` // 86400) and ``kind``. That ``created_at`` is the stamp of the post-created or thread-created
          event, taken after the Ward Room's commit (``cycle_posts.cycle_post_row``), not the Ward Room's own.
        * ``dm_cycles``: up to ``limit`` ``cycle_causes`` rows of cause ``priority`` and sub-kind ``dm`` (the class
          ``cycle_cause.classify_cause`` gives a ``direct_message`` intent) started in the window, oldest first.

        Two SELECT statements on this journal's connection. Returns None without a started journal, and None (logged at
        DEBUG) when a statement raises an Exception. Times and counts only.
        """
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT CAST(created_at / 86400 AS INTEGER) AS day, kind, COUNT(*) AS count
                   FROM cycle_posts
                   WHERE created_at >= ? AND created_at < ?
                   GROUP BY day, kind""",
                (since, until),
            )
            recorded_by_day = [dict(row) for row in await cursor.fetchall()]
            cursor = await self._db.execute(
                """SELECT started_at, ended_at, intent_created_at
                   FROM cycle_causes
                   WHERE cause = 'priority' AND sub_kind = 'dm' AND started_at >= ? AND started_at < ?
                   ORDER BY started_at
                   LIMIT ?""",
                (since, until, limit),
            )
            dm_cycles = [dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.debug("AD-1393 S2b: conversation counts query failed", exc_info=True)
            return None
        return {"recorded_by_day": recorded_by_day, "dm_cycles": dm_cycles}

    async def get_decision_points(
```

### Section 4: `src/probos/cognitive/crew_attention_metrics.py`

SEARCH (matches once: `crew_attention_metrics.py:21-25`):
```python
from __future__ import annotations

from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_REACTION, CAUSES
```
REPLACE:
```python
from __future__ import annotations

import math
from typing import Any, Final

from probos.cognitive.cycle_cause import CAUSE_REACTION, CAUSES
from probos.cognitive.cycle_posts import KIND_POST, KIND_THREAD
```

SEARCH (matches once: `crew_attention_metrics.py:144-152`):
```python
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
REPLACE:
```python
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
```

### Section 5: `src/probos/routers/journal.py`

SEARCH (matches once: `routers/journal.py:11`):
```python
from probos.cognitive.crew_attention_metrics import MAX_WINDOW_HOURS, crew_attention_report
```
REPLACE:
```python
from probos.cognitive.crew_attention_metrics import (
    MAX_LATENCY_ROWS,
    MAX_WINDOW_HOURS,
    NOT_CREW_AUTHORS,
    conversation_report,
    crew_attention_report,
)
```

SEARCH (matches once: `routers/journal.py:80-84`):
```python
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    counts = await journal.get_crew_attention_counts(since, until) if journal else None
    return {"hours": hours, **crew_attention_report(counts, since=since, until=until)}
```
REPLACE:
```python
    until = time.time()
    since = until - hours * 3600.0
    journal = runtime.cognitive_journal
    counts = await journal.get_crew_attention_counts(since, until) if journal else None
    return {"hours": hours, **crew_attention_report(counts, since=since, until=until)}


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
```

### Section 6: new `tests/test_ad1393_s2b_crew_attention_conversation.py`

The file registers no shared pytest state and ends each store with its own `stop()`; the second Ward Room connection is an `aiosqlite.connect` async context manager. This keeps the substrings the public-text scan rejects out of the file.

```python
"""AD-1393 S2b (#1973): recording coverage, reply share and latency to the Captain, served on the journal router.

A real ``WardRoomService`` and a real ``CognitiveJournal`` on ``tmp_path``; Ward Room rows with chosen times are written
through a second connection, because the service stamps ``created_at`` with the clock. The route runs through httpx's
ASGI transport in the test's own loop. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_metrics import (
    DAY_SECONDS,
    MAX_LATENCY_ROWS,
    NOT_CREW_AUTHORS,
    captain_post_latency,
    coverage,
    direct_message_latency,
    latency_summary,
    reply_share,
)
from probos.cognitive.cycle_cause import CycleCause
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.ward_room import WardRoomService
from probos.ward_room.threads import ThreadManager

ROUTE = "/api/journal/crew-attention/conversation"
BASE = 1000 * DAY_SECONDS  # the start of UTC day 1000
POST = "INSERT INTO posts (id, thread_id, author_id, body, created_at, deleted) VALUES (?, ?, ?, '', ?, ?)"
THREAD = "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity) VALUES (?, 'c', ?, '', '', ?, ?)"
VOTE = "INSERT INTO endorsements (id, target_id, target_type, voter_id, direction, created_at) VALUES (?, ?, 'post', ?, ?, 0)"


@asynccontextmanager
async def _ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    service = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any, ward_room: Any) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(cognitive_journal=journal, ward_room=ward_room)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _write(tmp_path: Path, sql: str, rows: list[tuple[Any, ...]]) -> None:
    async with aiosqlite.connect(str(tmp_path / "ward_room.db")) as db:
        await db.executemany(sql, rows)
        await db.commit()


async def _spoken(ward_room: WardRoomService, since: float = BASE, until: float = BASE + 2 * DAY_SECONDS) -> Any:
    return await ward_room.get_conversation_counts(since, until, not_crew=NOT_CREW_AUTHORS, limit=MAX_LATENCY_ROWS)


async def _dm_cycle(journal: CognitiveJournal, cycle_id: str, *, started_at: float, created_at: float,
                    sub_kind: str = "dm") -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id="a1", agent_type="crew",
        cause=CycleCause(cause="priority", sub_kind=sub_kind, intent_created_at=created_at),
        started_at=started_at, ended_at=started_at + 4.0, outcome="answered",
    )


async def _recorded(journal: CognitiveJournal, post_id: str, kind: str, at: float) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id="", thread_id="t", parent_id="", author_id="a1", created_at=at,
    ))


class _RaisingWardRoomDb:
    def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: posts")


class _RaisingJournalDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: cycle_posts")


# -- A: the pure report ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("values", "expected"), [
    ([10.0, 1.0, 9.0, 2.0, 8.0, 3.0, 7.0, 4.0, 6.0, 5.0], {"count": 10, "median": 5.0, "p90": 9.0, "max": 10.0}),
    ([], {"count": 0, "median": None, "p90": None, "max": None}),
])
def test_latency_summary_takes_the_nearest_rank_median_and_p90(values: list[float], expected: dict[str, Any]) -> None:
    assert latency_summary(values) == expected


def test_coverage_lines_up_days_and_kinds_and_divides_recorded_by_ward_room() -> None:
    spoken = {"posts_by_day": [{"day": 1000, "count": 4}, {"day": 1001, "count": 2}],
              "threads_by_day": [{"day": 1000, "count": 1}]}
    recorded = {"recorded_by_day": [{"day": 1000, "kind": "post", "count": 3}, {"day": 1000, "kind": "thread", "count": 1},
                                    {"day": 1001, "kind": "post", "count": 2}, {"day": 1002, "kind": "odd", "count": 1}]}
    report = coverage(spoken, recorded)
    assert report["available"] is True
    assert [day["day_start"] for day in report["days"]] == [BASE, BASE + DAY_SECONDS, BASE + 2 * DAY_SECONDS]
    first, second, third = report["days"]
    assert (first["post_coverage"], first["thread_coverage"]) == (0.75, 1.0)
    assert (second["post_coverage"], second["thread_coverage"]) == (1.0, None)
    assert third["recorded_other"] == 1 and third["post_coverage"] is None
    assert report["totals"]["ward_room_posts"] == 6 and report["totals"]["post_coverage"] == 0.8333


@pytest.mark.parametrize("missing", ["spoken", "recorded"])
def test_coverage_without_either_store_is_unavailable(missing: str) -> None:
    counts = {"posts_by_day": [], "threads_by_day": [], "recorded_by_day": []}
    spoken, recorded = (None, counts) if missing == "spoken" else (counts, None)
    assert coverage(spoken, recorded) == {"available": False}


def test_reply_share_leaves_out_non_crew_authors_and_ranks_the_top_three() -> None:
    report = reply_share([
        {"author_id": "captain", "replies": 50}, {"author_id": "system", "replies": 9}, {"author_id": "", "replies": 3},
        {"author_id": "b", "replies": 4}, {"author_id": "a", "replies": 4}, {"author_id": "c", "replies": 1},
        {"author_id": "d", "replies": 1},
    ])
    assert report["total"] == 10 and report["authors"] == 4 and report["top3_share"] == 0.9
    assert [agent["author_id"] for agent in report["agents"]] == ["a", "b", "c", "d"]
    assert report["agents"][0]["share"] == 0.4


def test_captain_post_latency_counts_answered_unanswered_and_endorsed() -> None:
    report = captain_post_latency([
        {"kind": "post", "thread_id": "t1", "created_at": 100.0, "first_reply_at": 130.0, "first_endorsed_at": 160.0},
        {"kind": "thread", "thread_id": "t2", "created_at": 200.0, "first_reply_at": 210.0, "first_endorsed_at": None},
        {"kind": "post", "thread_id": "t3", "created_at": 300.0, "first_reply_at": None, "first_endorsed_at": None},
    ])
    assert (report["posts"], report["answered"], report["unanswered"], report["capped"]) == (3, 2, 1, False)
    assert report["first_reply_s"] == {"count": 2, "median": 10.0, "p90": 30.0, "max": 30.0}
    assert report["first_endorsed_reply_s"]["count"] == 1 and report["first_endorsed_reply_s"]["max"] == 60.0


def test_direct_message_latency_takes_duration_and_queue_wait() -> None:
    report = direct_message_latency([
        {"started_at": 110.0, "ended_at": 130.0, "intent_created_at": 100.0},
        {"started_at": 210.0, "ended_at": 220.0, "intent_created_at": 0.0},
    ])
    assert report["cycles"] == 2 and report["without_created_at"] == 1
    assert report["duration_s"]["max"] == 20.0 and report["duration_s"]["median"] == 10.0
    assert report["queue_wait_s"] == {"count": 1, "median": 10.0, "p90": 10.0, "max": 10.0}


def test_a_section_at_the_row_limit_says_it_is_capped() -> None:
    posts = [{"kind": "post", "thread_id": "t", "created_at": 1.0, "first_reply_at": None, "first_endorsed_at": None}]
    cycles = [{"started_at": 1.0, "ended_at": 2.0, "intent_created_at": 0.0}]
    assert captain_post_latency(posts * MAX_LATENCY_ROWS)["capped"] is True
    assert direct_message_latency(cycles * MAX_LATENCY_ROWS)["capped"] is True
    assert captain_post_latency(posts * (MAX_LATENCY_ROWS - 1))["capped"] is False


# -- W: the Ward Room's read -------------------------------------------------------------------------------------


async def test_the_ward_room_counts_posts_and_threads_by_day_in_the_window(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, POST, [
            ("p1", "t1", "a1", BASE + 10.0, 0), ("p2", "t1", "a2", BASE + 20.0, 1),
            ("p3", "t2", "captain", BASE + DAY_SECONDS + 5.0, 0), ("p4", "t1", "a1", BASE - 1.0, 0),
            ("p5", "t1", "a1", BASE + 2 * DAY_SECONDS, 0),
        ])
        await _write(tmp_path, THREAD, [("t1", "a1", BASE, BASE), ("t2", "captain", BASE + DAY_SECONDS, BASE + DAY_SECONDS)])
        spoken = await _spoken(ward_room)
    assert spoken["posts_by_day"] == [{"day": 1000, "count": 2}, {"day": 1001, "count": 1}]
    assert spoken["threads_by_day"] == [{"day": 1000, "count": 1}, {"day": 1001, "count": 1}]
    assert sorted((r["author_id"], r["replies"]) for r in spoken["replies_by_author"]) == [("a1", 1), ("captain", 1)]


async def test_the_first_reply_is_the_first_crew_post_after_the_captains_that_is_not_deleted(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, THREAD, [("T", "a1", BASE, BASE), ("T2", "captain", BASE + 200.0, BASE + 200.0)])
        await _write(tmp_path, POST, [
            ("early", "T", "a5", BASE + 50.0, 0), ("c1", "T", "captain", BASE + 100.0, 0),
            ("sys", "T", "system", BASE + 110.0, 0), ("gone", "T", "a2", BASE + 120.0, 1),
            ("first", "T", "a3", BASE + 130.0, 0), ("later", "T", "a4", BASE + 140.0, 0),
            ("t2-reply", "T2", "a1", BASE + 260.0, 0),
        ])
        spoken = await _spoken(ward_room)
    assert spoken["captain_posts"] == [
        {"kind": "post", "thread_id": "T", "created_at": BASE + 100.0, "first_reply_at": BASE + 130.0,
         "first_endorsed_at": None},
        {"kind": "thread", "thread_id": "T2", "created_at": BASE + 200.0, "first_reply_at": BASE + 260.0,
         "first_endorsed_at": None},
    ]


async def test_the_first_endorsed_reply_needs_the_captains_up_vote(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, THREAD, [("T2", "captain", BASE + 200.0, BASE + 200.0)])
        await _write(tmp_path, POST, [("r1", "T2", "a1", BASE + 260.0, 0), ("r2", "T2", "a2", BASE + 300.0, 0)])
        await _write(tmp_path, VOTE, [("v1", "r1", "captain", "down"), ("v2", "r1", "a9", "up"), ("v3", "r2", "captain", "up")])
        spoken = await _spoken(ward_room)
    assert spoken["captain_posts"][0]["first_reply_at"] == BASE + 260.0
    assert spoken["captain_posts"][0]["first_endorsed_at"] == BASE + 300.0


@pytest.mark.parametrize("db", ["none", "raising"])
async def test_the_ward_room_read_without_a_database_or_with_a_raising_statement_gives_none(db: str) -> None:
    threads = ThreadManager(db=None if db == "none" else _RaisingWardRoomDb(), emit_fn=lambda *args: None)
    assert await threads.get_conversation_counts(0.0, 1.0, not_crew=NOT_CREW_AUTHORS, limit=10) is None


# -- J: the journal's read ---------------------------------------------------------------------------------------


async def test_the_journal_counts_recorded_posts_by_day_and_kind_and_reads_the_dm_cycles(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _recorded(journal, "p1", "post", BASE + 1.0)
        await _recorded(journal, "p2", "post", BASE + 2.0)
        await _recorded(journal, "t1", "thread", BASE + 3.0)
        await _recorded(journal, "p3", "post", BASE + DAY_SECONDS + 1.0)
        await _recorded(journal, "p0", "post", BASE - 1.0)
        await _dm_cycle(journal, "d2", started_at=BASE + 50.0, created_at=0.0)
        await _dm_cycle(journal, "d1", started_at=BASE + 10.0, created_at=BASE + 8.0)
        await _dm_cycle(journal, "cap", started_at=BASE + 20.0, created_at=BASE, sub_kind="captain")
        await _dm_cycle(journal, "d0", started_at=BASE - 5.0, created_at=BASE - 6.0)
        recorded = await journal.get_conversation_counts(BASE, BASE + 2 * DAY_SECONDS, limit=MAX_LATENCY_ROWS)
    assert sorted((r["day"], r["kind"], r["count"]) for r in recorded["recorded_by_day"]) == [
        (1000, "post", 2), (1000, "thread", 1), (1001, "post", 1),
    ]
    assert recorded["dm_cycles"] == [
        {"started_at": BASE + 10.0, "ended_at": BASE + 14.0, "intent_created_at": BASE + 8.0},
        {"started_at": BASE + 50.0, "ended_at": BASE + 54.0, "intent_created_at": 0.0},
    ]


@pytest.mark.parametrize("state", ["unstarted", "raising"])
async def test_the_journal_read_unstarted_or_with_a_raising_statement_gives_none(state: str) -> None:
    journal = CognitiveJournal(db_path=None)
    if state == "raising":
        journal._db = _RaisingJournalDb()  # the owning class's own test: a SELECT that raises
    assert await journal.get_conversation_counts(0.0, 1.0, limit=10) is None


# -- H: the route ------------------------------------------------------------------------------------------------


async def test_the_route_reports_both_stores_for_the_last_hours(tmp_path: Path) -> None:
    now = time.time()
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, THREAD, [("T", "captain", now - 600.0, now - 600.0)])
        await _write(tmp_path, POST, [("r1", "T", "a1", now - 540.0, 0), ("old", "T", "a2", now - 7200.0, 0)])
        await _recorded(journal, "T", "thread", now - 600.0)
        await _recorded(journal, "r1", "post", now - 540.0)
        await _dm_cycle(journal, "d1", started_at=now - 300.0, created_at=now - 302.0)
        async with _client(journal, ward_room) as client:
            response = await client.get(ROUTE, params={"hours": 1})
    body = response.json()
    assert response.status_code == 200 and body["hours"] == 1
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(3600.0)
    assert body["coverage"]["totals"]["post_coverage"] == 1.0 and body["coverage"]["totals"]["thread_coverage"] == 1.0
    assert body["replies"]["agents"] == [{"author_id": "a1", "replies": 1, "share": 1.0}]
    assert body["captain_posts"]["answered"] == 1 and body["captain_posts"]["first_reply_s"]["max"] == 60.0
    assert body["direct_messages"]["queue_wait_s"]["max"] == 2.0


@pytest.mark.parametrize("hours", ["0", "169", "x"])
async def test_hours_outside_one_to_168_are_refused(hours: str) -> None:
    async with _client(None, None) as client:
        response = await client.get(ROUTE, params={"hours": hours})
    assert response.status_code == 422


async def test_without_either_store_each_section_is_unavailable() -> None:
    async with _client(None, None) as client:
        body = (await client.get(ROUTE)).json()
    assert body["hours"] == 24
    for section in ("coverage", "replies", "captain_posts", "direct_messages"):
        assert body[section] == {"available": False}


# -- E: across S1b's listener, the two stores and the route ------------------------------------------------------


async def test_a_post_the_s1b_listener_did_not_record_lowers_coverage_below_one(tmp_path: Path) -> None:
    now = time.time()
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, POST, [("seen", "T", "a1", now - 120.0, 0), ("lost", "T", "a2", now - 60.0, 0)])
        record_post = cycle_post_listener(journal)
        await record_post({"type": EventType.WARD_ROOM_POST_CREATED.value, "timestamp": now - 120.0,
                           "data": {"post_id": "seen", "thread_id": "T", "author_id": "a1", "cycle_id": "c1"}})
        async with _client(journal, ward_room) as client:
            body = (await client.get(ROUTE, params={"hours": 1})).json()
    totals = body["coverage"]["totals"]
    assert (totals["ward_room_posts"], totals["recorded_posts"], totals["post_coverage"]) == (2, 1, 0.5)


async def test_a_post_whose_two_stamps_straddle_a_utc_midnight_counts_on_each_side(tmp_path: Path) -> None:
    # The limit the contract states as D11, held here as a statement, not as a requirement: the Ward Room stamps a post
    # before its write, the runtime stamps the post's event after the commit, and each store is counted by its own
    # stamp. A read that matched post ids would change this test.
    midnight = BASE + DAY_SECONDS
    later = BASE + 2 * DAY_SECONDS
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, POST, [("p", "T", "a1", midnight - 0.01, 0)])
        event = {"type": EventType.WARD_ROOM_POST_CREATED.value, "timestamp": midnight + 0.01,
                 "data": {"post_id": "p", "thread_id": "T", "author_id": "a1"}}
        await cycle_post_listener(journal)(event)
        whole = coverage(await _spoken(ward_room), await journal.get_conversation_counts(BASE, later, limit=10))
        edge = coverage(await _spoken(ward_room, midnight), await journal.get_conversation_counts(midnight, later, limit=10))
    day_keys = ("day_start", "ward_room_posts", "recorded_posts", "post_coverage")
    assert [tuple(day[k] for k in day_keys) for day in whole["days"]] == [(BASE, 1, 0, 0.0), (midnight, 0, 1, None)]
    total_keys = ("ward_room_posts", "recorded_posts", "post_coverage")
    assert tuple(whole["totals"][k] for k in total_keys) == (1, 1, 1.0)
    assert tuple(edge["totals"][k] for k in total_keys) == (0, 1, None)
```

The UTC day of `now - 120.0` and `now - 60.0` can differ when the test runs within two minutes after 00:00 UTC; E1 and H1 assert on `totals`, which do not depend on the day split. E2 reads no clock: its two stamps are chosen, 0.01 s either side of the start of UTC day 1001.

### Section 7: trackers

`PROGRESS.md`, after the AD-1393 S2a entry (`PROGRESS.md:431-433`):

```markdown
**AD-1393 S2b (2026-12-NN), #1973 -- recording coverage, reply share and the crew's latency to the Captain are served read-only at `GET /api/journal/crew-attention/conversation?hours=N`.**
- **The change.** `ThreadManager.get_conversation_counts` (with a `WardRoomService` delegate): four SELECT statements on the Ward Room (posts and threads per UTC day, replies by author, posts by the author `captain` with the time of the first crew reply after each and of the first one the Captain voted up). `CognitiveJournal.get_conversation_counts`: `cycle_posts` per day and kind, and the `priority/dm` cycles. Pure functions in `cognitive/crew_attention_metrics.py` give coverage (recorded over the Ward Room's count, per day; each store is counted by its own stamp and no ids are matched, so a post made shortly before a UTC midnight can count on different days in the two and a day's ratio can then read low or above 1), each crew author's reply share and the top three's, and median, 90th percentile and maximum latencies. Authors `captain`, `system` and "" are not crew; code also posts as `captain` (bridge alerts, game threads), and those posts count as the Captain's.
- **Not in this change.** The shadow policy (S3a); the replay, would-block report and multi-turn activities (S3b). No setting; no write; no UI. Guard `tests/test_ad1393_s2b_crew_attention_conversation.py` (18 tests, 24 cases). Contract `prompts/ad-1393-s2b-crew-attention-conversation.md`.
```

`DECISIONS.md`, after the AD-1393 S2a block (`DECISIONS.md:399-405`):

```markdown
### AD-1393 S2b -- recording coverage, reply share and the crew's latency to the Captain (2026-12-NN, #1973)

- *Scope.* `ward_room/threads.py` and `ward_room/service.py` (`get_conversation_counts`); `cognitive/journal.py` (`get_conversation_counts`); `cognitive/crew_attention_metrics.py` (S2b functions); `routers/journal.py` (`GET /api/journal/crew-attention/conversation`). Contract `prompts/ad-1393-s2b-crew-attention-conversation.md`.
- *Definitions.* Coverage is `cycle_posts` rows over Ward Room rows per UTC day, deleted posts included. Each store is counted by its own stamp: the Ward Room's `created_at`, taken before the post's write, and the `cycle_posts` row's, the post-created or thread-created event's, taken after the commit; ids are not matched, so a post made in that gap before a UTC midnight counts on different days in the two (the slice's test E2 holds this as a stated limit). A crew reply is a post not deleted whose author is not `captain`, `system` or "". The Captain-post latency runs from a post or thread by the author `captain` to the first crew reply in its thread after it; the secondary measure is the first reply the Captain voted up. The direct-message latency is the `priority/dm` cycles' duration and their queue wait from `intent_created_at`; that class holds every `direct_message` intent, the Captain's chat among them.
- *Own route.* S2a's unavailable body has a pinned key set, and the Ward Room is a second store whose failure is reported per section. Rejected: an `ATTACH` join of the two databases, a stored latency histogram, matching post ids across the two stores (id lists with a row cap of their own), and carrying the Ward Room's stamp in the two events (a change to S1b's listener and the event payloads).
```

The Builder writes the merge date for `NN`. No `roadmap.md` row (not a BF).

## 8. Mutation table

The campaign of record runs on the frozen candidate. Each mutant is one edit; each is killed by the test named.

| Id | Mutant | Killed by |
|---|---|---|
| M1 | Ward Room `posts_by_day`: `created_at < ?` to `<=` | W1 (p5 at the upper bound) |
| M2 | Ward Room `posts_by_day`: adds `AND deleted = 0` | W1 |
| M3 | Ward Room `replies_by_author`: drops `AND deleted = 0` | W1 |
| M4 | first reply: the clause `p.created_at > c.created_at` replaced by `p.created_at > 0` (any earlier post counts) | W2 (`early`) |
| M5 | first reply: drops `AND p.deleted = 0` | W2 (`gone`) |
| M6 | first reply: drops the `NOT IN` clause | W2 (`sys`) |
| M7 | first endorsed: drops `AND e.direction = 'up'` | W3 |
| M8 | first endorsed: drops `AND e.voter_id = 'captain'` | W3 |
| M9 | Captain posts: drops the `UNION ALL` threads branch | W2 |
| M10 | Ward Room `except Exception` returns `{}` | W4[raising] |
| M11 | journal `dm_cycles`: drops `AND sub_kind = 'dm'` | J1 (`cap`) |
| M12 | journal `recorded_by_day`: groups by day only (drops `kind`) | J1 |
| M13 | `_nearest_rank`: `math.ceil` to `math.floor` | A5 (two values: the p90 rank is 2, not 1); A1's ten values give the same ranks under both |
| M14 | `coverage`: ratio Ward Room over recorded | A2 |
| M15 | `coverage`: a thread kind counted as a post | A2 |
| M16 | `reply_share`: `NOT_CREW_AUTHORS` filter dropped | A4 |
| M17 | `reply_share`: ties by id descending | A4 |
| M18 | `captain_post_latency`: `unanswered` = 0 | A5 |
| M19 | `direct_message_latency`: waits include rows with `intent_created_at` 0 | A6 |
| M20 | `capped`: `>` instead of `>=` | A7 |
| M21 | route: `ward_room` read skipped (`spoken = None`) | H1 |
| M22 | route: no `le=MAX_WINDOW_HOURS` | H2[169] |
| M23 | Ward Room `posts_by_day`: `CAST(created_at / 86400 AS INTEGER)` to `ROUND(created_at / 86400)` (Revision 1) | E2 (its Ward Room stamp, 0.01 s before a midnight, rounds to the later day; W1's day-number inputs give the same day under both, executed probe in Revision 1 R5) |

The same `ROUND` mutant of the journal's day number is not listed: E2's journal stamp (0.01 s after a midnight) and J1's stamps inside its window lie in the first half of their day, where `ROUND` and `CAST` agree, and H1 and E1 assert on totals only, so no test kills it (a gap of the original contract, not of Revision 1). An `ORDER BY started_at` mutant of the DM read is not listed: the window's range predicate can make SQLite read `idx_cycle_causes_started_at` in order, so the mutant may be equivalent.

## 9. Phases, focused command and gate

1. **P0** `git rev-parse HEAD` descends from `d4fdc705`; each SEARCH block of section 7 matches exactly once.
2. **P1** Sections 1 and 2; run W1 to W4.
3. **P2** Section 3; run J1, J2.
4. **P3** Section 4; run A1 to A7.
5. **P4** Section 5; run H1 to H3, E1 and E2.
6. **P5** Section 7 (trackers).
7. **P6** Focused command, then the mutation campaign on the frozen files (record the base tree and each file's sha256).

Focused command:
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1393_s2b_crew_attention_conversation.py tests/test_ad1393_s2a_crew_attention_metrics.py tests/test_ad1393_s1b_cycle_posts.py tests/test_cognitive_journal.py tests/test_ad1347_s4_ward_room_lookup.py tests/test_bf236_dispatch_dedup_gate.py tests/test_ad1270b_architecture_fitness.py -q -n 0
```

Broad gate, once for the batch, by the orchestrator: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad1393-s2b-s3 --receipt logs/gates/ad1393-s2b-s3.receipt.json`.

Restart: needed for the new route (the Captain's). `ui/`: none. Schema: none.

**Files other lanes edit often.** `ward_room/threads.py` and `ward_room/service.py` (the Ward Room lane: a conflict is a neighbouring method added at the same anchor; keep both methods); `cognitive/journal.py` (S3a and S3b of this batch edit other places in it; their anchors do not overlap this slice's); `PROGRESS.md` and `DECISIONS.md` (every lane appends; a conflict is two entries at the same anchor, kept in merge order).

## 10. Review properties (for the Diff Reviewer)

1. Both new reads issue SELECT statements only; the slice adds no INSERT, UPDATE, DELETE, task, connection or setting.
2. Window bounds are `>=` lower and `<` upper in every windowed statement, and the Captain-post subquery takes the window twice (posts, threads) in the order its placeholders appear.
3. The first reply excludes deleted posts, posts at or before the Captain's, and authors in `not_crew`; the first endorsed reply also needs `voter_id = 'captain'` and `direction = 'up'`.
4. A section whose store is missing or whose read raised is exactly `{"available": false}`; the other sections are unaffected.
5. The Ward Room module imports nothing from `crew_attention_metrics`; the route passes `NOT_CREW_AUTHORS`.
6. Each sentence of the docstrings, the PR body and the tracker text is no wider than the line or test it cites; the Captain-post and direct-message sections say what their class holds (D2, D3).
7. No text the build writes contains the substrings the public-text scan rejects.
8. (Revision 1) The coverage text (the docstrings of Sections 1, 3, 4 and 5, the tracker text, the PR body) says each store is counted by its own stamp and what a post made near a UTC midnight does (D11), and E2 holds it with chosen stamps and no clock.

## 11. PR body (one PR for the batch; this slice's part)

```markdown
AD-1393 S2b, S3a, S3b: conversation metrics, the shadow attention policy, and its replay and would-block report

Part of #1973 (the issue stays open: its "Done when" needs a week of shadow data and a review).

S2b -- conversation metrics (read-only)
- `GET /api/journal/crew-attention/conversation?hours=N` (1 to 168): recording coverage per UTC day (Ward Room posts and threads against the journal's `cycle_posts`, each counted by its own store's stamp, so a post made shortly before a UTC midnight can count on different days in the two), each crew author's reply share and the top three's, the latency from a post by the author `captain` to the first crew reply (and to the first reply the Captain voted up), and the duration and queue wait of `direct_message` cycles.
- New reads: `ThreadManager.get_conversation_counts` (with a `WardRoomService` delegate) and `CognitiveJournal.get_conversation_counts`; SELECT statements only.
- Code also posts as `captain` (bridge alerts, game threads); those posts count as the Captain's.

<S3a and S3b parts: see their contracts' section 11.>

Evidence
- Focused commands: <S2b result>, <S3a result>, <S3b result>. Mutation campaigns: <killed>/23, <killed>/<n>, <killed>/<n>. Broad gate: <receipt and counts>.
- Reviews: <rounds per slice>.

After merge (the Captain's): deploy and restart, then the live checks in section 14 of each contract.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 12. What This Does NOT Change

- S2a's route, functions and tests; the S1 writers; the journal's schema and prune; the Ward Room's schema, writers and prune.
- S1b's listener and the post-created and thread-created event payloads (Revision 1 rejects carrying the Ward Room's stamp in them).
- Any admission, routing, scheduling or trust decision: no code outside the new route calls the new functions (AV1).
- `ui/`, configuration, the architecture baseline. A panel for these numbers is the HXI lane's: it would read the new route's body (section 5) and add no backend call.

## 13. Acceptance Criteria

- [ ] Sections 1 to 5 applied as written; each SEARCH matched once.
- [ ] 18 functions, 24 cases pass in the new file; the focused command passes.
- [ ] 23 of 23 mutants killed, campaign recorded with the base tree and file hashes.
- [ ] Review properties 1 to 7 hold.
- [ ] Trackers updated (Section 7).
- [ ] Build-time checks: grep the built files, the PR body and the tracker text, case-insensitively, for the three substrings the public-text scan rejects (rule (b) of the drafting call); expected none. The SQLite of the venv accepts the correlated subqueries (W2 proves it).
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Live check (the Captain's, after deploy and restart)

Read-only, on the serve port (default 18900):
1. `curl -s "http://127.0.0.1:18900/api/journal/crew-attention/conversation?hours=24"`: each section `available` true; `coverage.totals.post_coverage` near 1 (a value well under 1 means the S1b listener misses posts: that is the reconciliation S1b's D7 asked for; a day off by one post, a total a little above 1, or a partial first or last day that reads low or above 1 can be the two stamps of D11, not a loss); `captain_posts.unanswered` counts alerts and game threads posted as `captain` too (D2).
2. `curl -s -o NUL -w "%{time_total}" "http://127.0.0.1:18900/api/journal/crew-attention/conversation?hours=168"`: the time of the longest window (B1).

## 15. Verified Against Codebase (2026-12-17, `d4fdc705`)

```
git log --oneline -1
  d4fdc705b Merge pull request #2184 ...
grep -n "async def count_all_posts_by_author\|sql = \"SELECT COUNT(\*) FROM posts WHERE author_id = ? AND deleted = 0\"\|async def browse_threads" src/probos/ward_room/threads.py
  296, 314, 320
grep -n "^class ThreadManager\|self._db = db\|^logger = " src/probos/ward_room/threads.py
  142, 155, 17
grep -n "def __init__\|db: Any,\|emit_fn: Callable" src/probos/ward_room/threads.py   (ThreadManager)
  145-148
grep -n "regular_cutoff = now - (retention_days \* 86400)\|FROM threads WHERE pinned = 0 AND last_activity < ?\|row\[0\] == \"captain\" and retention_days_captain == 0" src/probos/ward_room/threads.py
  1001, 1007, 1013
grep -n "async def count_posts_by_author\|return await self._threads.count_posts_by_author\|async def get_agent_comm_stats\|async def start\|async def stop\|self._db.row_factory = aiosqlite.Row" src/probos/ward_room/service.py
  366, 368, 370, 87, 168, 112
grep -n "CREATE TABLE IF NOT EXISTS posts\|CREATE TABLE IF NOT EXISTS threads\|CREATE TABLE IF NOT EXISTS endorsements\|deleted INTEGER NOT NULL DEFAULT 0\|idx_posts_thread_created" src/probos/ward_room/models.py
  127, 108, 143, 135, 189
grep -n "\"INSERT INTO posts (id, thread_id, parent_id, author_id, body, created_at, author_callsign)" src/probos/ward_room/messages.py
  243
grep -n "voter_id: 'captain'" ui/src/components/wardroom/WardRoomEndorsement.tsx
  19
grep -n "new_val = 1 if direction == \"up\" else -1" src/probos/ward_room/messages.py
  601
grep -n "author_id=\"captain\"" src/probos/ward_room_router.py src/probos/recreation/service.py src/probos/experience/commands/commands_procedure.py
  ward_room_router.py:1323, :1387; recreation/service.py:201; commands_procedure.py:337
grep -n "def kind_of\|def _record" src/probos/cycle_trace.py
  192, 201
grep -n "intent=\"direct_message\"" src/probos/routers/agents.py
  3693
grep -n "elif name == \"direct_message\":\|cause, sub_kind = CAUSE_PRIORITY, \"dm\"" src/probos/cognitive/cycle_cause.py
  132, 133
grep -n "^KIND_POST\|^KIND_THREAD\|^CYCLE_POST_EVENT_TYPES\|def cycle_post_listener" src/probos/cognitive/cycle_posts.py
  35, 36, 38, 111
grep -n "intent_created_at  REAL NOT NULL DEFAULT 0.0\|idx_cycle_causes_started_at\|idx_cycle_posts_created_at" src/probos/cognitive/journal.py
  200, 206, 226
grep -n "AD-1393 S2a: crew attention counts query failed\|async def get_decision_points" src/probos/cognitive/journal.py
  1162, 1166
grep -n "^from typing import Any, Final\|^from probos.cognitive.cycle_cause import CAUSE_REACTION, CAUSES\|^def crew_attention_report\|\*\*loop_gain(counts\[\"posts\"\])" src/probos/cognitive/crew_attention_metrics.py
  23, 25, 139, 151
grep -n "^def _ratio\|^def _add\|^MAX_WINDOW_HOURS" src/probos/cognitive/crew_attention_metrics.py
  40, 48, 37
grep -n "from probos.cognitive.crew_attention_metrics import\|@router.get(\"/crew-attention\")\|counts = await journal.get_crew_attention_counts" src/probos/routers/journal.py
  11, 69, 83
grep -n "assert set(body) == {\"hours\", \"available\", \"window\"}" tests/test_ad1393_s2a_crew_attention_metrics.py
  324
grep -n "WardRoomService(db_path=str(tmp_path / \"wr.db\"))" tests/test_ad1229_message_receipts.py
  714
grep -n "Reconciliation cut" DECISIONS.md
  397
grep -n "AD-1393 S2a (2026-12-17)" PROGRESS.md ; grep -n "### AD-1393 S2a" DECISIONS.md
  431 ; 399

Revision 1 (2026-12-17, same base):
Read src/probos/ward_room/messages.py:236-288
  236 now = time.time() ; 242-247 INSERT INTO posts (... created_at ...) with post.created_at ; 261 await self._db.commit()
  263 await self._after_post_commit(...) ; 280 self._emit(EventType.WARD_ROOM_POST_CREATED, { ; 281-287 the payload: no created_at
grep -n "now = time.time()\|await self._db.commit()\|self._emit(EventType.WARD_ROOM_THREAD_CREATED" src/probos/ward_room/threads.py
  497, 520, 535 (payload 536-543: no created_at)
Read src/probos/runtime.py:1982-1985
  1983 event = {"type": event_type.value, "data": data or {}, "timestamp": time.time()}
grep -n "_ward_room_emit" src/probos/startup/communication.py
  470 def _ward_room_emit(event_type: str, data: dict) -> None: ; 472 emit_event_fn(event_type, data) ; 512 emit_event=_ward_room_emit,
Read src/probos/cognitive/cycle_posts.py:98-99
  98 seconds = _seconds(event.get("timestamp")) ; 99 created_at = now() if seconds is None else seconds
Read G:\tmp\b1973-camp\src\probos\... (the candidate): threads.py:326, journal.py:1169-1170, crew_attention_metrics.py:188-192,
  routers/journal.py:100-103, tests/...:309-319 (E1 the last function), PROGRESS.md:435-437, DECISIONS.md:407-411
Run (E2 and the M23 day numbers): pytest.exe G:/tmp/arch-probe-s2b -c G:/tmp/b1973-camp/pyproject.toml
  -o pythonpath=G:/tmp/b1973-camp/src -o addopts= -n 0 -q -p no:cacheprovider -s
  {86486399.99: (1000, 1001.0), 86486400.01: (1001, 1001.0), 86400010.0: (1000, 1000.0), ...} ; 26 passed in 1.16s
```

## 16. Absence Verified (2026-12-17)

```
AV1 CLAIM: the names get_conversation_counts, conversation_report, crew-attention/conversation are free; no ui/src code calls /api/journal
    RUN:   Grep "get_conversation_counts|conversation_report|crew-attention/conversation" src tests ui/src ; Grep "/api/journal" ui/src
    FOUND: none ; none
    HOLDS: yes (the route is the one caller of the new functions)
AV2 CLAIM: direct_message intents are built at 15 src lines, the Captain's chat route among them
    RUN:   Grep 'intent="direct_message"' src/probos
    FOUND: after_action.py:420, channels/base.py:459, federation/bridge.py:2029, cognitive_agent.py:2457,
           experience/commands/session.py:104, perception/observer.py:196, dm/pacing_scheduler.py:200, dm/reply_pipeline.py:687,
           routers/agents.py:3693, routers/chat.py:267, :620, stand_down.py:479, startup/finalize.py:3398,
           routers/thread_fanout.py:820, qualification_tests.py:53
    HOLDS: yes (15; D3 names the section direct_messages)
AV3 CLAIM: the literal post authors in src are "captain" and "system"
    RUN:   Grep 'author_id="[a-z_]+"|author_id = "[a-z_]+"' src/probos
    FOUND: 28 lines, each "captain" or "system"
    HOLDS: for literals; an author passed through a variable is not seen by this search (B2)
AV4 CLAIM: the Ward Room has no windowed count of all posts or threads
    RUN:   Grep "async def (count_|get_stats|posts_since)" src/probos/ward_room
    FOUND: count_endorsements_by_voter, count_endorsements_for_author, get_stats, count_threads (per channel),
           count_posts_by_author (per thread), count_all_posts_by_author (per author), count_pruneable
    HOLDS: yes
AV5 CLAIM (Revision 1): deleting a Ward Room post leaves its cycle_posts row; the journal deletes those rows only in its prune
    RUN:   Grep "DELETE FROM cycle_posts|cycle_posts WHERE" src
    FOUND: cognitive/journal.py:402 (retention, created_at < cutoff), :412 (row cap, oldest first); both in the prune
    HOLDS: yes
AV6 CLAIM (Revision 1): neither creation event carries the Ward Room's created_at
    RUN:   Read ward_room/messages.py:280-288 ; Grep -A 8 "WARD_ROOM_THREAD_CREATED, \{" src/probos/ward_room
    FOUND: post payload post_id, thread_id, author_id, parent_id, author_callsign, mentions, cycle_id ;
           thread payload thread_id, channel_id, author_id, title, author_callsign, thread_mode, max_responders, mentions
    HOLDS: yes (the journal has only the event's stamp: option C would change these payloads)
```

## 17. Prior Art and Blind Spots

Internal: `docs/research/crew-attention-budget-research.md` (its measures table: reply share, Captain latency); decision 5 of 2026-11-30 on #1973 (the definitions of a useful reply, the endorsed secondary measure and the DM latency); S1b's D7 and its DECISIONS entry (`DECISIONS.md:397`, the reconciliation moved here); S2a's contract (its section 0 row for this slice).

External: the problem is ProbOS-specific plumbing (two local stores, a count and a join); no outside search was spent on this slice. The batch's searches are recorded in S3a's section 17. `docs/research/reference-projects.md`, judged on 2026-12-17: overdue rows (Hermes Agent 2026-06-06, AgentSkills.io 2026-06-06, MCP Apps 2026-04-08) bear on no part of a read-only metrics route: considered, deferred; no row updated.

Blind spots:
- **B1 Shared connections.** Both reads run on their store's one connection; a Ward Room post write waits behind the posts scan (D8). Live check step 2 measures the longest window. S2a's B1 asked for the same measure on S2a's route; that result is not in this contract's inputs.
- **B2 Non-crew authors by variable.** A post whose author id is passed through a variable and is neither an agent nor `captain`/`system` would count as crew (AV3 sees literals only).
- **B3 The author `captain` is mixed** (D2). Unanswered alerts lower the answered share without any change in the crew.
- **B4 Retention.** A Ward Room `retention_days` below 7 lowers coverage for the older days of a 168-hour window (D5); the journal keeps 14 days.
- **B5 Edges.** A Captain post near the window's end has had less time to draw a reply; it counts as unanswered in that window.
- **B6 Two stamps per post (Revision 1, found by review round 1).** D11: the Ward Room's stamp precedes the event's by the post's write and commit, and coverage counts each store by its own stamp, so a post or thread made in that gap before a UTC midnight counts on different days in the two stores, and one made in that gap before the window's start counts in the journal's totals only; a post whose event is not yet recorded when the route reads the journal (the route reads the journal, then the Ward Room) counts in the Ward Room only, until a later read. E2 holds the midnight and window-start cases. The gap is not measured; a later slice that needs exact per-day coverage would match ids (option B), with no migration.
