# #1969 and #2089 slice 1: a Ward Room write returns once its commit completed, and the Bridge alert router reads that return

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (closure1), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08 -- `tests/test_bridge_alerts.py` holds a third test of the removed lookup (`test_a_post_that_raises_is_looked_up_and_counts_only_when_stored`, 3 cases), which the batch's first focused run failed on; it is replaced by one test of the new rule and the two imports only it used go (sections 5, 6 and 10)
**Status:** Ready to build from main `0617f8b4`. Re-verify the anchors in section 12 at the build base.
**Number:** none. The work is under #1969 (the BF-1009 follow-up) and #2089 (the BF-1017 and BF-1024 follow-up); BF-1009, BF-1017 and BF-1024 are allocated. This item allocates no number.
**Dependencies:** BF-1009 (#1895), BF-1017 slices 2 to 4 (#1909) and BF-1024 (#1958), all merged.
**Items:** #1969 F1 to F7; #2089 A1, A2, A3, A6, A7, A8. #1969 can end after this slice; #2089 ends after slice 2.
**Estimated tests:** 7 new test functions (11 cases) in `tests/test_issue1969_ward_room_write_receipt.py`; in `tests/test_bf1017_thread_ownership.py` 2 test functions (3 cases) removed and 1 case removed from a third; in `tests/test_bf1009_records_history_alert.py` 1 test function (3 cases) changed and its delivery double made to suspend once; in `tests/test_bridge_alerts.py` 1 test function (3 cases) replaced by 1 (1 case).

---

## 1. Problem

- `ThreadManager.create_thread` commits (`src/probos/ward_room/threads.py:504`) and then emits `WARD_ROOM_THREAD_CREATED` (`:507`), resolves mention callsigns (`:521`) and emits `PEER_REPETITION_DETECTED` (`:556`) outside any guard; `MessageStore.create_post` does the same after its commit (`src/probos/ward_room/messages.py:244`, `:247`, `:265`, `:301`). A raise there reports a stored row as a failure to every caller (#1969 F1, #2089 A2).
- `WardRoomRouter.post_bridge_alert` infers the outcome of a raising `create_thread` by reading the first page of `list_threads` (`src/probos/ward_room_router.py:1267`, `:1311-1329`): it can miss the thread (50 rows, archived filter, a backward clock step) or take another advisory's thread of the same title (#1969 F5, #2089 A6). `_post_bridge_alert_update` counts the Captain's posts before and after a raising `create_post` (`:1344`, `:1357`): the count reads an uncommitted INSERT on the shared connection, a post by the Captain in the window, and a second count that raises turns a committed post into None (#2089 A1, A3, A8). An `id` read that raises other than `AttributeError` propagates (`:1277`, #2089 A7).
- `BridgeAlertService.check_records_history` adds a ring-log entry at each build (`src/probos/bridge_alerts.py:1168`); the watch builds again at each recheck after a refused delivery (`src/probos/records_history_watch.py:203-218`), so a lasting refusal fills the 200-entry log (#1969 F2).
- The watch awaits its delivery inside the recheck lock with no bound (`records_history_watch.py:155`, `:206`, #1969 F3), and its raised key lives in memory (`:97`), so a restart raises a lasting level once more (#1969 F4). The Captain's mute, dismissal and mark-done already outlive a restart (`bridge_alerts.py:253-278`, `:368-422`; `startup/communication.py:636`).
- Two tests are weak: the repository-read test runs only with a planted lock, which masks an index write (#1969 F6); the start-and-stop test passes only because its delivery double never suspends (#1969 F7).

## 2. Solution

- **Receipt.** `create_thread` and `create_post` run every step after their commit in a new method (`_after_thread_commit`, `_after_post_commit`) whose body is the old tail unchanged, called under one `except Exception` that logs at WARNING with the row id and returns the row. A `BaseException` (a cancellation) propagates. A return means the row is stored; an `Exception` means the commit did not complete.
- **Router.** `post_bridge_alert` counts a raising `create_thread` as not posted, with no lookup. `_post_bridge_alert_update` maps a return to "posted", a `ValueError` to "refused" and any other `Exception` to "failed", with no count. An `id` read that raises counts as a return without a readable id. `_bridge_alert_thread_stored` is deleted.
- **Ring log.** `check_records_history` keeps one entry per key: a build of a key that has an entry since the last `resolve_alert` of that key replaces the entry.
- **Watch.** Its docstring states the delivery rule after the receipt, the restart limit and the time-bound limit; the shell guide's `/alert` row states the restart limit.
- **Tests.** A real `WardRoomService` on a temporary database raises in each post-commit step; the real router reads the receipt; the records-history ring log keeps one entry; an unlocked repository read leaves the index unchanged; the delivery double suspends once and the start test waits for the delivery.

Rejected, one line each: an idempotency key (a column, an index and a migration, and it still finds an uncommitted row on the shared connection); a receipt type (a new return type for 50 call lines); keeping the lookup and the counts behind the guard (they could only meet the pending-row case, where they answer wrongly either way); a time bound on the watch's delivery (it cancels a post whose commit may still complete, which posts it twice).

## 3. Decisions

- **D1 (receipt).** The return of `create_thread` / `create_post` is the receipt. The 35 `create_thread` callers (22 files) and 15 `create_post` call lines (10 files) see one change: a step after the commit that raises an `Exception` now returns the row instead of raising. Before, that raise reached them only from an injected emitter (the runtime's `_emit_event` does not raise: `runtime.py:2190`, `:2016-2027`).
- **D2 (pending rows).** A statement or commit that raises after the INSERT can leave the row pending on the Ward Room's one shared connection, where the next commit by any writer stores it. The router reports it not posted, and a retry posts it a second time. No rollback is added: the connection has no write lock, so a rollback would discard other writers' statements.
- **D3 (cancellation).** A cancellation after the commit propagates with the row stored, as before.
- **D4 (ring log).** One records-history entry per key between `resolve_alert` calls. Entries of other producers and earlier posted entries stay.
- **D5 (watch limits).** No time bound on the delivery; one post per boot while a level holds. Both are stated in the watch's docstring.

## 4. Consumers

- `WardRoomRouter.post_bridge_alert` / `deliver_bridge_alert`: the watch (`records_history_watch.py:206`), the divergence producer (`proactive.py:4134`) and the other Bridge alert producers read True/None as before. A post-commit failure now reads as posted, and a raise before the commit as not posted.
- `routers/wardroom.py:278-293` (Captain HXI post) catches `ValueError` only: a post-commit failure now answers with the stored thread instead of a server error.
- Every other `create_thread` / `create_post` caller: the same row as on success.
- `get_recent_alerts` (status and API): one records-history entry per key until `resolve_alert`.

## 5. Tests

New file `tests/test_issue1969_ward_room_write_receipt.py`, 7 functions, 11 cases:

- N1 `test_a_raise_after_the_commit_returns_the_stored_row` (4 cases: thread-created, thread-peer, post-created, post-peer). The real store returns the row, the row is stored, and the store logs its id.
- N2 `test_a_cancellation_after_the_commit_propagates_and_the_thread_is_stored` (1).
- N3 `test_router_a_thread_whose_event_raises_after_the_commit_returns_its_own_id` (1). A same-title advisory exists; the return names the new thread.
- N4 `test_router_an_update_whose_event_raises_after_the_commit_is_one_post_in_its_thread` (2: RuntimeError, ValueError). One post, no second thread, and the router counts no posts.
- N5 `test_router_an_id_read_that_raises_counts_as_posted_with_no_thread` (1).
- N6 `test_a_delivery_refused_across_rechecks_keeps_one_ring_log_entry` (1).
- N7 `test_a_read_of_an_unlocked_repository_leaves_its_index_unchanged` (1).

Changed:
- `tests/test_bf1017_thread_ownership.py`: the double raises before it stores; `test_router_an_update_stored_before_its_post_raised_counts_as_posted` (2 cases) and `test_router_a_thread_stored_before_create_thread_raised_returns_its_id` (1) are removed (N4 and N3 cover the real store); `test_router_an_update_that_fails_posts_nothing` keeps its "post" case.
- `tests/test_bf1009_records_history_alert.py`: `_Delivered` suspends once and sets `accepted`; `test_the_watch_alerts_only_with_both_the_service_and_the_router` waits for it; the router double loses `list_threads`.
- `tests/test_bridge_alerts.py`: `test_a_post_that_raises_is_looked_up_and_counts_only_when_stored` (3 cases) is replaced by `test_a_post_that_raises_is_not_posted_and_no_thread_is_looked_up` (1 case): the router looks no thread up, so `list_threads` is never awaited and the alert is not posted; its `time` and `SimpleNamespace` imports go.

No test sleeps on a clock (`asyncio.sleep(0)` is a scheduler yield).

Focused check:
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_issue1969_ward_room_write_receipt.py tests/test_bf1009_records_history_alert.py tests/test_bf1017_thread_ownership.py tests/test_bf1017_alert_persistence.py tests/test_bf1017_divergence_standing.py tests/test_bridge_alerts.py tests/test_ward_room.py tests/test_peer_repetition_credits.py tests/test_hebbian_social.py tests/test_ad583g_source_tracing.py tests/test_bf920_cross_agent_verification.py tests/test_bf925_silent_guards.py tests/test_ad529_contagion_firewall.py tests/test_bf1021_content_firewall_ids.py tests/test_bf103_episode_id_mismatch.py tests/test_bf164_stale_unread_dm.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_store_writes.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_bf957_records_git_signal.py tests/test_api_wardroom.py tests/test_ad654d_internal_emitters.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py
```

How the set was built: ripgrep over `tests/` for `post_bridge_alert|deliver_bridge_alert|_post_bridge_alert_update|check_records_history|RecordsHistoryWatch|get_recent_alerts` (26 files), and for `WardRoomService\(|ThreadManager\(|MessageStore\(` (57 files). From those, the set keeps the files that drive the router or watch, or that create threads and posts through peer, mention, firewall, Hebbian or episode steps, plus the AD-1346 store census and the AD-1195 event-log freeze. Limit: the other files of those two lists run in the broad gate.

## 6. Implementation

### Section 1: `src/probos/ward_room/threads.py`

**P-TM-1** (the contract in the docstring)

SEARCH:
```python
    ) -> WardRoomThread:
        """Create thread in channel."""
```
REPLACE:
```python
    ) -> WardRoomThread:
        """Create thread in channel and return it once its commit completed.

        #1969 F1: the steps after the commit (``_after_thread_commit``) log and degrade an ``Exception``, so a return
        means the thread is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        """
```

**P-TM-2** (the guard and the head of the new method)

SEARCH:
```python
        await self._db.commit()

        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
```
REPLACE:
```python
        await self._db.commit()
        try:
            await self._after_thread_commit(thread, peer_matches)
        except Exception:  # #1969 F1: log and degrade; the thread is stored, and a raise would report it refused
            logger.warning("Ward Room thread %s is stored; a step after its commit failed", thread.id, exc_info=True)
        return thread

    async def _after_thread_commit(self, thread: WardRoomThread, peer_matches: list[dict[str, Any]]) -> None:
        """The steps of ``create_thread`` after its commit, in order: the thread-created event, the mention
        TaskEvents, the peer-repetition event, the cascade and echo checks and the two episodes. A step that raises
        ends the rest; ``create_thread`` logs it."""
        channel_id, author_id, title, body = thread.channel_id, thread.author_id, thread.title, thread.body
        author_callsign, thread_mode, channel_name = thread.author_callsign, thread.thread_mode, thread.channel_name
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_THREAD_CREATED, {
```

**P-TM-3** (the end of the new method)

SEARCH:
```python
            except Exception:
                logger.debug("AD-506b: Failed to store peer repetition episode", exc_info=True)

        return thread

    async def update_thread(
```
REPLACE:
```python
            except Exception:
                logger.debug("AD-506b: Failed to store peer repetition episode", exc_info=True)

    async def update_thread(
```

### Section 2: `src/probos/ward_room/messages.py`

**P-MS-1**

SEARCH:
```python
    ) -> WardRoomPost:
        """Reply to thread or nested reply to post."""
```
REPLACE:
```python
    ) -> WardRoomPost:
        """Reply to thread or nested reply to post, and return the post once its commit completed.

        #2089 A2: the steps after the commit (``_after_post_commit``) log and degrade an ``Exception``, so a return
        means the post is stored and an ``Exception`` means the commit did not complete. A cancellation propagates.
        """
```

**P-MS-2**

SEARCH:
```python
        await self._db.commit()

        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_POST_CREATED, {
```
REPLACE:
```python
        await self._db.commit()
        try:
            await self._after_post_commit(post, thread_channel_id, peer_matches)
        except Exception:  # #2089 A2: log and degrade; the post is stored, and a raise would report it not posted
            logger.warning("Ward Room post %s is stored; a step after its commit failed", post.id, exc_info=True)
        return post

    async def _after_post_commit(
        self, post: WardRoomPost, thread_channel_id: str, peer_matches: list[dict[str, Any]],
    ) -> None:
        """The steps of ``create_post`` after its commit, in order: the post-created event, the mention TaskEvents,
        the peer-repetition event, the cascade and echo checks, the two episodes and the Hebbian links. A step that
        raises ends the rest; ``create_post`` logs it."""
        thread_id, author_id, parent_id = post.thread_id, post.author_id, post.parent_id
        author_callsign, body = post.author_callsign, post.body
        from probos.events import EventType
        self._emit(EventType.WARD_ROOM_POST_CREATED, {
```

**P-MS-3**

SEARCH:
```python
            except Exception:
                logger.debug("Failed to record Hebbian social interaction", exc_info=True)
        return post

    async def get_post(self, post_id: str) -> dict[str, Any] | None:
```
REPLACE:
```python
            except Exception:
                logger.debug("Failed to record Hebbian social interaction", exc_info=True)

    async def get_post(self, post_id: str) -> dict[str, Any] | None:
```

### Section 3: `src/probos/ward_room_router.py`

**P-RT-1**

SEARCH:
```python
        A channel lookup that raises propagates. ``create_thread`` commits before its event and checks, so one that
        raises is looked up (``_bridge_alert_thread_stored``), and a thread the lookup finds counts as posted.
        "Raises" and "failed" mean an ``Exception`` here; the handlers catch no ``CancelledError``.
```
REPLACE:
```python
        A channel lookup that raises propagates. #1969 F1: ``ThreadManager.create_thread`` returns once its commit
        completed, whatever its steps after the commit do, so a return counts as posted and an ``Exception`` counts
        as not posted. A statement or commit of the store that raises after its INSERT can leave the thread pending on
        the Ward Room's shared connection, where a later commit stores it; a retry of the alert then posts it a second
        time (BF-1009's rule: an outcome that is not known is reported as not posted).
        "Raises" and "failed" mean an ``Exception`` here; the handlers catch no ``CancelledError``.
```

**P-RT-2**

SEARCH:
```python
        is returned as for a new alert. The id returned is the update's thread, the ``id`` that ``create_thread``
        returned, or the thread that ``_bridge_alert_thread_stored`` found, which can be another advisory's. A
        ``create_thread`` return without an ``id`` attribute, or with one that is not a non-empty string, is logged
        at WARNING and counts as posted: the notification step and the audit row follow, and the empty string is
        returned, which ``deliver_bridge_alert`` reports as True and which names no thread. An ``id`` read that
        raises another error than ``AttributeError`` propagates (a recorded S3 limit; ``WardRoomThread.id`` is a
        dataclass field, so only an injected Ward Room returns such an object).
        """
```
REPLACE:
```python
        is returned as for a new alert. The id returned is the update's thread or the ``id`` that ``create_thread``
        returned. A ``create_thread`` return without an ``id`` attribute, with one that is not a non-empty string, or
        whose ``id`` read raises an ``Exception`` (#2089 A7), is logged at WARNING and counts as posted: the
        notification step and the audit row follow, and the empty string is returned, which ``deliver_bridge_alert``
        reports as True and which names no thread.
        """
```

**P-RT-3**

SEARCH:
```python
        if thread_id is None:
            started = time.time()  # BF-1009: a thread this post stores is created at or after this instant
            try:
                thread = await self._ward_room.create_thread(
                    channel_id=channel.id,
                    author_id="captain",
                    title=title,
                    body=alert.detail,
                    author_callsign="Ship's Computer",
                    thread_mode="inform",
                )
            except Exception as e:
                thread_id = await self._bridge_alert_thread_stored(channel.id, title, started)
                if thread_id is None:
                    logger.warning("Bridge alert WR post failed: %s", e)
                    return None
                logger.warning(  # BF-1009: its event or checks after the commit failed; the thread is posted
                    "Bridge alert %s: the thread is stored, but create_thread raised after its commit: %s",
                    alert.alert_type,
                    e,
                )
            else:
                thread_id = getattr(thread, "id", None)  # BF-1017 S3 r1: an injected Ward Room may return no thread
```
REPLACE:
```python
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
```

**P-RT-4** (the lookup deleted; the update reads the receipt)

SEARCH:
```python
    async def _bridge_alert_thread_stored(self, channel_id: str, title: str, since: float) -> str | None:
        """BF-1009: the id of the first thread that matches a ``create_thread`` that raised, or None.

        ``ThreadManager.create_thread`` commits, then emits its thread-created event and runs its checks without a
        guard, so a raise there leaves the thread stored; reporting it refused would post the alert twice. A stored
        thread is one in the channel by the Captain's id, with this title, created at or after ``since``; BF-1017 S3
        takes the first such thread in the order ``list_threads`` returns (pinned first, then latest activity), and
        None when no thread it returns matches. Every divergence advisory has one title, so the first match can be
        another advisory's thread, whether or not this call stored one (a recorded S3 limit). An ``Exception`` from
        the lookup is logged, and the method returns None, as for no match; ``post_bridge_alert`` then returns None.
        """
        try:
            threads = await self._ward_room.list_threads(channel_id)
        except Exception:  # BF-1009: log and degrade; not stored is the answer a caller can retry
            logger.warning("Bridge alert: the thread of a failed post could not be looked up", exc_info=True)
            return None
        return next(
            (t.id for t in threads if t.author_id == "captain" and t.title == title and t.created_at >= since), None
        )

    async def _post_bridge_alert_update(self, thread_id: str, body: str) -> Literal["posted", "refused", "failed"]:
        """BF-1017 S3 (#1909): post an alert's update into its thread as the Ship's Computer.

        ``MessageStore.create_post`` raises ``ValueError`` before its commit (no Ward Room, a missing or locked
        thread, a restricted author), and its event and checks after the commit can raise too. The Captain's posts
        in the thread are counted before the post and again after an ``Exception``: a higher count is "posted".
        Otherwise a ``ValueError`` is "refused", and the caller calls ``create_thread``; another error is "failed",
        as is a count that raises, and the caller returns None. A second count that raises leaves the post's outcome
        unknown and returns "failed", as ``_bridge_alert_thread_stored`` returns None for a lookup that raises (a
        recorded S3 limit: the producer then reports None also for a committed post, and a later update can post
        into this thread again). "Raises" means an ``Exception`` here; the handlers catch no ``CancelledError``.
        """
        try:
            before = await self._ward_room.count_posts_by_author(thread_id, "captain")
        except Exception:  # log and degrade: create_post is not called, and "failed" is returned
            logger.warning("Bridge alert update: the posts of thread %s could not be counted", thread_id, exc_info=True)
            return "failed"
        try:
            await self._ward_room.create_post(
                thread_id=thread_id,
                author_id="captain",
                body=body,
                author_callsign="Ship's Computer",
            )
        except Exception as e:
            try:
                stored = await self._ward_room.count_posts_by_author(thread_id, "captain") > before
            except Exception:  # log and degrade: the outcome is unknown; "failed", as BF-1009's lookup returns None
                logger.warning(
                    "Bridge alert update: thread %s not counted after create_post raised; the post may be stored",
                    thread_id,
                    exc_info=True,
                )
                return "failed"
            if stored:
                logger.warning("Bridge alert update: the post is stored, but create_post raised after its commit: %s", e)
                return "posted"
            if isinstance(e, ValueError):
                logger.info("Bridge alert update: thread %s refused the post (%s); create_thread follows", thread_id, e)
                return "refused"
            logger.warning("Bridge alert update into thread %s failed: %s", thread_id, e)
            return "failed"
        return "posted"
```
REPLACE:
```python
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
```

### Section 4: `src/probos/bridge_alerts.py`

**P-BA-1**

SEARCH:
```python
        self._alert_log: list[BridgeAlert] = []
        self._max_log = 200
```
REPLACE:
```python
        self._alert_log: list[BridgeAlert] = []
        self._max_log = 200
        # #1969 F2: the ring-log entry of each records-history key built since resolve_alert last saw that key.
        self._records_history_logged: dict[str, BridgeAlert] = {}
```

**P-BA-2**

SEARCH:
```python
        self._resolved[dedup_key] = self._clock()
        # BF-1017: a key marked done loses its standing divergence advisory; its next raise opens a new one.
        self._divergence_standing.pop(dedup_key, None)
```
REPLACE:
```python
        self._resolved[dedup_key] = self._clock()
        # BF-1017: a key marked done loses its standing divergence advisory; its next raise opens a new one.
        self._divergence_standing.pop(dedup_key, None)
        self._records_history_logged.pop(dedup_key, None)  # #1969 F2: the key's next build is a new log entry
```

**P-BA-3**

SEARCH:
```python
        ``is_suppressed``, and resolves the key itself (AD-580) when the readings are back under their thresholds.
        """
```
REPLACE:
```python
        ``is_suppressed``, and resolves the key itself (AD-580) when the readings are back under their thresholds.
        #1969 F2: the ring log holds one entry per key until ``resolve_alert``; a build of a key with an entry
        replaces that entry, so a delivery the router refuses at each recheck adds no entries.
        """
```

**P-BA-4**

SEARCH:
```python
                f"Operator steps: {RECORDS_OPERATOR_STEPS_URL}. ProbOS removes no lock and commits no backlog.",
            )),
            department="engineering",
            dedup_key=key,
        )
        self._record(a)
        return [a]
```
REPLACE:
```python
                f"Operator steps: {RECORDS_OPERATOR_STEPS_URL}. ProbOS removes no lock and commits no backlog.",
            )),
            department="engineering",
            dedup_key=key,
        )
        previous = self._records_history_logged.get(key)  # #1969 F2: one ring-log entry per key (docstring)
        if previous is not None:
            self._alert_log = [entry for entry in self._alert_log if entry is not previous]
        self._records_history_logged[key] = a
        self._record(a)
        return [a]
```

### Section 5: `src/probos/records_history_watch.py`

**P-RW-1**

SEARCH:
```python
- **Raised means posted.** A key counts as raised only when ``WardRoomRouter.deliver_bridge_alert`` returns True
  (the Ward Room thread was created). A refused or failed delivery is logged once and asked again at the next
  recheck; the router never reports a posted alert as refused, so a retry never posts it twice.
```
REPLACE:
```python
- **Raised means posted.** A key counts as raised only when ``WardRoomRouter.deliver_bridge_alert`` returns True
  (the Ward Room thread was created). A refused or failed delivery is logged once and asked again at the next
  recheck. The router reports a post as refused only when ``create_thread`` raised, which it does only when its
  commit did not complete; a commit that raised can leave the thread pending on the Ward Room's shared connection,
  where a later commit stores it, and the next recheck then posts the alert a second time.
```

**P-RW-2**

SEARCH:
```python
- **It repairs nothing.** It removes no lock and commits no backlog (BF-957, decision 4).
"""
```
REPLACE:
```python
- **It repairs nothing.** It removes no lock and commits no backlog (BF-957, decision 4).
- **A restart raises again.** The raised key lives in memory, so after a restart a level that still holds is raised
  once more: one Ward Room thread and one Captain notification per boot. The Captain's mute, dismissal and mark-done
  outlive the restart (``BridgeAlertService``'s state file, BF-1017 S4), and the watch asks ``is_suppressed`` first.
- **No time bound on a delivery.** The delivery is awaited inside the recheck lock, so a Ward Room call that never
  returns holds the lock, and no later recheck runs until ``stop`` cancels it. The Ward Room's connection sets
  ``busy_timeout`` to 5000 ms (``WardRoomService.start``), so a write lock held elsewhere raises instead of waiting
  without end. A bound would cancel a post whose commit may still complete and count it as not posted, and the next
  recheck would post it a second time.
"""
```

### Section 6: `docs/getting-started/shell.md`

**P-DOC-1**

SEARCH:
```markdown
| `/alert` | Bridge alert suppression: dismiss, resolve, mute, unmute, list |
```
REPLACE:
```markdown
| `/alert` | Bridge alert suppression: dismiss, resolve, mute, unmute, list. Suppression outlives a restart. The Ship's Records history alert keeps its raised state in memory: while the history stays stopped, each restart posts it once more unless it is suppressed. |
```

### Section 7: `tests/test_bf1009_records_history_alert.py`

**P-T9-1** (the delivery double suspends once)

SEARCH:
```python
class _Delivered(list):
    """The watch's ``deliver``, shaped like ``WardRoomRouter.deliver_bridge_alert``.

    Keeps each accepted alert and returns True. ``refuse_next`` returns False once (the router logged a failed post),
    and ``fail_next`` raises once (a failure before the post).
    """

    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False
        self.refuse_next = False

    async def __call__(self, alert: BridgeAlert) -> bool:
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("the Ward Room is unavailable")
        if self.refuse_next:
            self.refuse_next = False
            return False
        self.append(alert)
        return True
```
REPLACE:
```python
class _Delivered(list):
    """The watch's ``deliver``, shaped like ``WardRoomRouter.deliver_bridge_alert``.

    It suspends once, as the router's Ward Room calls do (#1969 F7). Keeps each accepted alert, sets ``accepted`` and
    returns True. ``refuse_next`` returns False once (the router logged a failed post), and ``fail_next`` raises once
    (a failure before the post).
    """

    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False
        self.refuse_next = False
        self.accepted = asyncio.Event()

    async def __call__(self, alert: BridgeAlert) -> bool:
        await asyncio.sleep(0)  # a scheduler yield, not a clock wait
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("the Ward Room is unavailable")
        if self.refuse_next:
            self.refuse_next = False
            return False
        self.append(alert)
        self.accepted.set()
        return True
```

**P-T9-2** (the router double has no lookup to answer)

SEARCH:
```python
class _WardRoom:
    """The Ward Room behind a real ``WardRoomRouter``: ``locked`` makes ``create_thread`` raise, as SQLite does.

    ``list_threads`` answers the router's lookup after a raising post, as ``WardRoomService.list_threads`` does.
    """
```
REPLACE:
```python
class _WardRoom:
    """The Ward Room behind a real ``WardRoomRouter``: ``locked`` makes ``create_thread`` raise, as SQLite does."""
```

**P-T9-3**

SEARCH:
```python
        self.threads.append({**kwargs, "created_at": time.time()})
        return SimpleNamespace(id=f"thread-{len(self.threads)}")

    async def list_threads(self, channel_id: str) -> list[Any]:
        return [SimpleNamespace(**t) for t in self.threads if t["channel_id"] == channel_id]
```
REPLACE:
```python
        self.threads.append({**kwargs, "created_at": time.time()})
        return SimpleNamespace(id=f"thread-{len(self.threads)}")
```

**P-T9-4**

SEARCH:
```python
        assert watch.raised_key == STOPPED  # create_thread raised after its commit; the stored thread is posted
```
REPLACE:
```python
        assert watch.raised_key == STOPPED  # the event raised after the commit; create_thread returned the thread
```

**P-T9-5** (#1969 F7: wait for the delivery, not the reading)

SEARCH:
```python
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.alert_level == LEVEL_FAIL
    finally:
        await watch.stop()
```
REPLACE:
```python
        assert await watch.wait_first_reading(60.0)
        assert watch.last_reading is not None and watch.last_reading.alert_level == LEVEL_FAIL
        if alerts_on and router_on:  # #1969 F7: the first reading is signalled before its delivery; wait for it
            await asyncio.wait_for(delivered.accepted.wait(), 60.0)
    finally:
        await watch.stop()
```

### Section 8: `tests/test_bf1017_thread_ownership.py`

**P-T17-1**

SEARCH:
```python
class _WardRoom:
    """The Ward Room calls the router makes, in memory; a test switches failures on."""

    def __init__(self) -> None:
        self.threads: dict[str, dict[str, Any]] = {}
        self.posts: list[dict[str, Any]] = []
        self.post_error: Exception | None = None  # create_post raises it
        self.post_stores_first = False  # create_post stores the post before it raises post_error
        self.count_error: Exception | None = None  # count_posts_by_author raises it
        self.thread_error: Exception | None = None  # create_thread stores the thread, then raises it
        self.thread_entered: asyncio.Event | None = None
```
REPLACE:
```python
class _WardRoom:
    """The Ward Room calls the router makes, in memory; a test switches failures on.

    ``create_thread`` and ``create_post`` raise before they store, as the real ones do: a real one returns once its
    commit completed (#1969, #2089), which ``tests/test_issue1969_ward_room_write_receipt.py`` checks.
    """

    def __init__(self) -> None:
        self.threads: dict[str, dict[str, Any]] = {}
        self.posts: list[dict[str, Any]] = []
        self.post_error: Exception | None = None  # create_post raises it before it stores the post
        self.thread_entered: asyncio.Event | None = None
```

**P-T17-2**

SEARCH:
```python
        thread_id = f"thread-{len(self.threads) + 1}"
        self.threads[thread_id] = {**kwargs, "id": thread_id, "locked": False, "created_at": time.time()}
        if self.thread_error is not None:
            raise self.thread_error
        return SimpleNamespace(id=thread_id)

    async def list_threads(self, channel_id: str) -> list[Any]:
        return [SimpleNamespace(**t) for t in self.threads.values() if t["channel_id"] == channel_id]

    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        if self.count_error is not None:
            raise self.count_error
        return sum(1 for p in self.posts if p["thread_id"] == thread_id and p["author_id"] == author_id)
```
REPLACE:
```python
        thread_id = f"thread-{len(self.threads) + 1}"
        self.threads[thread_id] = {**kwargs, "id": thread_id, "locked": False, "created_at": time.time()}
        return SimpleNamespace(id=thread_id)
```

**P-T17-3**

SEARCH:
```python
        if self.post_error is not None and not self.post_stores_first:
            raise self.post_error
        self.posts.append(
            {
                "thread_id": thread_id,
                "author_id": author_id,
                "body": body,
                "author_callsign": author_callsign,
                "parent_id": parent_id,
            }
        )
        if self.post_error is not None:
            raise self.post_error
        return SimpleNamespace(id=f"post-{len(self.posts)}")
```
REPLACE:
```python
        if self.post_error is not None:
            raise self.post_error
        self.posts.append(
            {
                "thread_id": thread_id,
                "author_id": author_id,
                "body": body,
                "author_callsign": author_callsign,
                "parent_id": parent_id,
            }
        )
        return SimpleNamespace(id=f"post-{len(self.posts)}")
```

**P-T17-4** (the inference tests give way to the real-store tests N3 and N4)

SEARCH:
```python
@pytest.mark.parametrize(
    "error",
    [RuntimeError("the post-created listener failed"), ValueError("a check after the commit failed")],
    ids=["runtime_error", "value_error"],
)
async def test_router_an_update_stored_before_its_post_raised_counts_as_posted(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    ward_room.post_error, ward_room.post_stores_first = error, True
    caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

    assert await router.post_bridge_alert(_alert(first, "the update")) == first

    assert ([p["body"] for p in ward_room.posts], list(ward_room.threads)) == (["the update"], [first])
    assert (len(notified), len(event_log.rows)) == (2, 2)
    assert any(
        r.name == "probos.ward_room_router" and "create_post raised after its commit" in r.getMessage()
        for r in caplog.records
    )


@pytest.mark.parametrize("failure", ["post", "count"])
async def test_router_an_update_that_fails_posts_nothing(failure: str) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    if failure == "post":
        ward_room.post_error = RuntimeError("database is locked")
    else:
        ward_room.count_error = RuntimeError("database is locked")

    assert await router.post_bridge_alert(_alert(first, "the update")) is None
    assert await router.deliver_bridge_alert(_alert(first, "the update")) is False

    assert (ward_room.posts, list(ward_room.threads)) == ([], [first])
    assert (len(notified), len(event_log.rows)) == (1, 1)


async def test_router_a_thread_stored_before_create_thread_raised_returns_its_id() -> None:
    ward_room = _WardRoom()
    ward_room.thread_error = RuntimeError("the thread-created listener failed")
    router, event_log, notified = _router(ward_room)

    assert await router.post_bridge_alert(_alert()) == "thread-1"
    assert (len(notified), len(event_log.rows)) == (1, 1)
```
REPLACE:
```python
async def test_router_an_update_that_fails_posts_nothing() -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    ward_room.post_error = RuntimeError("database is locked")

    assert await router.post_bridge_alert(_alert(first, "the update")) is None
    assert await router.deliver_bridge_alert(_alert(first, "the update")) is False

    assert (ward_room.posts, list(ward_room.threads)) == ([], [first])
    assert (len(notified), len(event_log.rows)) == (1, 1)
```

### Section 8a: `tests/test_bridge_alerts.py`

**P-TB-1** (the test that was the only user of both imports goes, so they go)

SEARCH:
```python
import logging
import time
from types import SimpleNamespace
```
REPLACE:
```python
import logging
```

**P-TB-2** (the lookup test gives way to one test of the new rule; N3 covers the real store)

SEARCH:
```python
    @pytest.mark.parametrize("lookup", ["stored", "not stored", "lookup raises"])
    async def test_a_post_that_raises_is_looked_up_and_counts_only_when_stored(self, lookup, caplog):
        """BF-1009: create_thread can raise after its commit; only a thread the lookup finds counts as posted."""
        title = "[ALERT] Ship's Records git: history has stopped"
        later, earlier = time.time() + 60.0, time.time() - 60.0
        near_misses = [  # each differs from the posted thread in one field
            SimpleNamespace(author_id="captain", title=title, created_at=earlier),
            SimpleNamespace(author_id="captain", title="[ALERT] Another alert", created_at=later),
            SimpleNamespace(author_id="crew-1", title=title, created_at=later),
        ]
        # BF-1017 S3 (#1909): the lookup returns the stored thread's id.
        stored = [SimpleNamespace(id="thread-stored", author_id="captain", title=title, created_at=later)] if lookup == "stored" else []
        ward_room, event_log, notify_fn = _bf1009_ward_room(), MagicMock(spec=EventLog), MagicMock()
        event_log.log = AsyncMock()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("the thread-created listener failed"))
        ward_room.list_threads = AsyncMock(
            return_value=near_misses + stored,
            side_effect=RuntimeError("database is locked") if lookup == "lookup raises" else None,
        )
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        posted = await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert())

        ward_room.list_threads.assert_awaited_once_with("ship-ch")
        assert posted is (lookup == "stored")
        assert (notify_fn.call_count, event_log.log.await_count) == ((1, 1) if lookup == "stored" else (0, 0))
        messages = [r.getMessage() for r in caplog.records if r.name == "probos.ward_room_router"]
        assert any("WR post failed" in m for m in messages) is (lookup != "stored")
        assert any("raised after its commit" in m for m in messages) is (lookup == "stored")
```
REPLACE:
```python
    async def test_a_post_that_raises_is_not_posted_and_no_thread_is_looked_up(self, caplog):
        """BF-1009, #1969: create_thread raises only before its commit completed (a step after it is guarded in the store), so the alert counts as not posted and the router looks no thread up."""
        ward_room, event_log, notify_fn = _bf1009_ward_room(), MagicMock(spec=EventLog), MagicMock()
        event_log.log = AsyncMock()
        ward_room.create_thread = AsyncMock(side_effect=RuntimeError("the thread-created listener failed"))
        ward_room.list_threads = AsyncMock()
        caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

        posted = await _bf1009_router(ward_room, event_log, notify_fn).deliver_bridge_alert(_bf1009_alert())

        assert posted is False
        ward_room.list_threads.assert_not_awaited()
        assert (notify_fn.call_count, event_log.log.await_count) == (0, 0)
        assert any("WR post failed" in r.getMessage() for r in caplog.records if r.name == "probos.ward_room_router")
```

### Section 9: `tests/test_issue1969_ward_room_write_receipt.py` (new file, full)

**P-T-1** (`tests/test_issue1969_ward_room_write_receipt.py`), CREATE:
```python
"""#1969 and #2089 (follow-ups of BF-1009 and BF-1017): a Ward Room write returns once its commit completed.

``ThreadManager.create_thread`` and ``MessageStore.create_post`` run their steps after the commit under one guard that
logs and degrades an ``Exception``; a cancellation propagates. ``WardRoomRouter.post_bridge_alert`` counts a return as
posted and an ``Exception`` as not posted, with no thread lookup and no post count. The records-history alert keeps
one ring-log entry per key until ``resolve_alert`` (#1969 F2), and a read of an unlocked repository leaves its index
as it was (#1969 F6). Every Ward Room here is a real ``WardRoomService`` on a database under ``tmp_path``, and every
repository a temporary one with git isolated from the host's configuration; no test waits on a clock.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from probos.events import EventType
from probos.knowledge.records_git_reading import read_records_git
from probos.ward_room import WardRoomService
from tests.test_bf1009_records_history_alert import (
    STOPPED,
    _Clock,
    _EventLog,
    _real_router,
    _records,
    _store,
    _watch,
)
from tests.test_bf1017_thread_ownership import TITLE, _alert, _captain_posts, _ship_threads
from tests.test_bf957_records_git_signal import _git, _isolate_git, _plant_lock

BODY = "the aft coolant loop pressure keeps rising past the evening watch limit"  # test value
STORE_LOGGERS = {"thread": "probos.ward_room.threads", "post": "probos.ward_room.messages"}
STORED_AFTER_A_FAILED_STEP = "is stored; a step after its commit failed"
ROUTER_LOGGER = "probos.ward_room_router"


class _Emit:
    """The Ward Room's event sink. It records each event type and raises ``error`` for the types in ``failing``."""

    def __init__(self) -> None:
        self.failing: set[Any] = set()
        self.error: BaseException = RuntimeError("a listener failed")
        self.seen: list[Any] = []

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        self.seen.append(event_type)
        if event_type in self.failing:
            raise self.error


@pytest.fixture(autouse=True)
def _hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate_git(monkeypatch, tmp_path_factory.mktemp("issue1969-git-home"))


@contextlib.asynccontextmanager
async def _ward_room(tmp_path: Path, emit: _Emit) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=emit)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


async def _ship_id(ward_room: WardRoomService) -> str:
    ship = await ward_room.get_channel_by_type("ship")
    assert ship is not None
    return ship.id


# ---------------------------------------------------------------- the store's receipt


@pytest.mark.parametrize(
    ("entry", "event"),
    [
        ("thread", EventType.WARD_ROOM_THREAD_CREATED),
        ("thread", EventType.PEER_REPETITION_DETECTED),
        ("post", EventType.WARD_ROOM_POST_CREATED),
        ("post", EventType.PEER_REPETITION_DETECTED),
    ],
    ids=["thread-created", "thread-peer", "post-created", "post-peer"],
)
async def test_a_raise_after_the_commit_returns_the_stored_row(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, entry: str, event: Any
) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        ship_id = await _ship_id(ward_room)
        first = await ward_room.create_thread(ship_id, "agent-a", "first", BODY)
        emit.seen.clear()
        emit.failing = {event}
        caplog.set_level(logging.WARNING, logger=STORE_LOGGERS[entry])

        if entry == "thread":  # agent-b repeats agent-a's body: a peer match
            row = await ward_room.create_thread(ship_id, "agent-b", "second", BODY)
            assert row.id in {t.id for t in await ward_room.list_threads(ship_id)}
        else:
            row = await ward_room.create_post(first.id, "agent-b", BODY)
            assert await ward_room.get_post(row.id) is not None

        assert event in emit.seen  # premise: the step that raised ran after the commit
        assert any(
            r.name == STORE_LOGGERS[entry] and STORED_AFTER_A_FAILED_STEP in r.getMessage() and row.id in r.getMessage()
            for r in caplog.records
        )


async def test_a_cancellation_after_the_commit_propagates_and_the_thread_is_stored(tmp_path: Path) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        ship_id = await _ship_id(ward_room)
        emit.failing, emit.error = {EventType.WARD_ROOM_THREAD_CREATED}, asyncio.CancelledError()

        with pytest.raises(asyncio.CancelledError):
            await ward_room.create_thread(ship_id, "agent-a", "cancelled after its commit", BODY)

        titles = [t.title for t in await ward_room.list_threads(ship_id)]
        assert titles.count("cancelled after its commit") == 1


# ---------------------------------------------------------------- the router reads the receipt


async def test_router_a_thread_whose_event_raises_after_the_commit_returns_its_own_id(tmp_path: Path) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        earlier = await router.post_bridge_alert(_alert())  # another advisory's thread, with the same title
        emit.failing = {EventType.WARD_ROOM_THREAD_CREATED}

        returned = await router.post_bridge_alert(_alert(detail="the second advisory"))

        threads = {t.id: t.body for t in await _ship_threads(ward_room) if t.title == TITLE}
        assert earlier in threads and returned in threads and returned != earlier
        assert threads[returned] == "the second advisory"
        assert (len(notified), len(event_log.rows)) == (2, 2)


@pytest.mark.parametrize(
    "error",
    [RuntimeError("the post-created listener failed"), ValueError("a check after the commit failed")],
    ids=["runtime_error", "value_error"],
)
async def test_router_an_update_whose_event_raises_after_the_commit_is_one_post_in_its_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        first = await router.post_bridge_alert(_alert())
        assert first  # premise: the advisory's thread
        emit.failing, emit.error = {EventType.WARD_ROOM_POST_CREATED}, error

        async def _no_count(*args: Any, **kwargs: Any) -> int:
            raise AssertionError("the router counts no posts")

        monkeypatch.setattr(ward_room, "count_posts_by_author", _no_count)

        assert await router.post_bridge_alert(_alert(first, "the update")) == first

        assert [t.id for t in await _ship_threads(ward_room) if t.title == TITLE] == [first]
        assert await _captain_posts(ward_room, first) == ["the update"]
        assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_router_an_id_read_that_raises_counts_as_posted_with_no_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with _ward_room(tmp_path, _Emit()) as ward_room:
        create_thread = ward_room.create_thread

        class _Unreadable:
            @property
            def id(self) -> str:
                raise RuntimeError("the id cannot be read")

        async def _returns_unreadable(**kwargs: Any) -> Any:
            await create_thread(**kwargs)
            return _Unreadable()

        monkeypatch.setattr(ward_room, "create_thread", _returns_unreadable)
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        caplog.set_level(logging.WARNING, logger=ROUTER_LOGGER)

        assert await router.post_bridge_alert(_alert()) == ""

        assert [t.title for t in await _ship_threads(ward_room)].count(TITLE) == 1
        assert (len(notified), len(event_log.rows)) == (1, 1)
        assert any(r.name == ROUTER_LOGGER and "no readable thread id" in r.getMessage() for r in caplog.records)


# ---------------------------------------------------------------- the records-history alert


async def test_a_delivery_refused_across_rechecks_keeps_one_ring_log_entry(tmp_path: Path) -> None:
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)

    for _ in range(3):  # the router refused the post at three rechecks
        delivered.refuse_next = True
        await watch.recheck()
        clock.advance(600.0)  # past the 300 s cooldown
    assert [a.dedup_key for a in service.get_recent_alerts()] == [STOPPED]

    await watch.recheck()  # accepted
    assert watch.raised_key == STOPPED
    assert [a.id for a in service.get_recent_alerts()] == [a.id for a in delivered]

    service.resolve_alert(STOPPED)  # the Captain marks it done; a later build of the key is a new entry
    clock.advance(4000.0)  # past the 3600 s clean period, counted from the last detection
    assert watch.last_reading is not None
    [again] = service.check_records_history(watch.last_reading)
    assert [a.id for a in service.get_recent_alerts()] == [delivered[0].id, again.id]


async def test_a_read_of_an_unlocked_repository_leaves_its_index_unchanged(tmp_path: Path) -> None:
    repo = (await _store(tmp_path)).repo_path
    tracked = repo / "reports" / "tracked.md"
    tracked.parent.mkdir(parents=True, exist_ok=True)
    tracked.write_text("kept\n", encoding="utf-8")
    _git(repo, "add", "reports/tracked.md")
    _git(repo, "commit", "-m", "a tracked file")
    later = tracked.stat().st_mtime_ns + 5_000_000_000
    os.utime(tracked, ns=(later, later))  # the same content with a newer time: git status would refresh the entry
    index = repo / ".git" / "index"
    assert not (repo / ".git" / "index.lock").exists()  # premise: no lock masks an index write
    before = (index.read_bytes(), index.stat().st_mtime_ns)

    reading = read_records_git(repo, _records(tmp_path))

    assert reading.complete  # premise: both git commands ran
    assert (index.read_bytes(), index.stat().st_mtime_ns) == before
```

### Section 10: `PROGRESS.md`

**P-PG-1** (the entry directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**#1969 and #2089 slice 1 (2026-12-08) -- a Ward Room write returns once its commit completed, and the Bridge alert router reads that return.**
- **Cause.** `ThreadManager.create_thread` and `MessageStore.create_post` committed, then ran their events and checks with no guard, so a step that raised reported a stored row as a failure. The Bridge alert router inferred the outcome instead: it looked a raising thread up in the first page of `list_threads` and counted the Captain's posts around a raising update, which could take another advisory's thread or count an uncommitted post. A refused records-history delivery added one ring-log entry per recheck.
- **Change.** Both store methods run every step after the commit in `_after_thread_commit` / `_after_post_commit` under one guard that logs at WARNING and returns the row; a cancellation propagates. The router counts a return as posted and an `Exception` as not posted, with no lookup and no count, and an `id` read that raises counts as a return without a readable id. `check_records_history` keeps one ring-log entry per key until `resolve_alert`.
- **Accepted limits.** A statement or commit that raises after the INSERT can leave the row pending on the Ward Room's shared connection, where a later commit stores it; the alert is then posted a second time. The records-history watch has no time bound on its delivery and raises its alert once per boot while the level holds; its module docstring states both, and the shell guide's `/alert` row the second.
- **Tests.** `tests/test_issue1969_ward_room_write_receipt.py`; the router double of `tests/test_bf1017_thread_ownership.py` raises before it stores; the delivery double of `tests/test_bf1009_records_history_alert.py` suspends once; `tests/test_bridge_alerts.py` replaces its lookup test with one test of the new rule. Contract `prompts/followup-ward-room-write-receipt.md`.
```

### Section 11: `DECISIONS.md`

**P-DC-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1969 and #2089 -- the return of a Ward Room write is its receipt (2026-12-08)

- **Receipt.** `create_thread` and `create_post` return once their commit completed; every step after the commit runs under one log-and-degrade guard, and a cancellation propagates. A return means stored and an `Exception` means the commit did not complete. No return type, parameter or column changes for the 35 `create_thread` callers and the 15 `create_post` call lines. Rejected: an idempotency key (a column, an index and a migration, and it still finds an uncommitted row on the shared connection); a receipt type (a new return type for every caller); keeping the router's lookup and counts behind the guard (they could only meet the pending-row case, where they answer wrongly either way).
- **Pending rows.** A statement or commit that raises after the INSERT can leave the row pending on the Ward Room's one shared connection. The connection has no write lock, so a rollback would discard other writers' statements; none is added. The router reports the row not posted (BF-1009's rule), so the worst outcome is a second post, never an alert counted as posted that is not stored.
- **Ring log.** One records-history entry per key between `resolve_alert` calls; a later build replaces the entry.
- **Watch limits.** No time bound on the delivery (a bound cancels a post whose commit may still complete); one post per boot while the level holds (the Captain's suppression is persisted since BF-1017 S4).
```

After P-PG-1 and P-DC-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build tree alone, and the focused check is run. N1 to N7 are the functions of the new file in the order of section 5.

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-TM-2: the try/except removed (the call bare) | N1 thread-created, thread-peer; N3; test_bf1009 `test_a_post_that_raises_after_its_commit_is_posted_once_through_the_real_ward_room` |
| M2 | P-TM-2: `except Exception` becomes `except BaseException` | N2 |
| M3 | P-MS-2: the try/except removed | N1 post-created, post-peer; N4 both cases |
| M4 | P-RT-3: the `except Exception` branch returns `""` instead of None | test_bf1009 `test_through_the_real_router_the_alert_is_posted_exactly_once[post]`; test_bf1017 `test_loop_after_a_failed_first_post_an_unmuted_detection_past_the_cooldown_opens_the_advisory` |
| M5 | P-RT-3: the `id` read's try/except removed | N5 |
| M6 | P-RT-4: the `except ValueError` branch returns "failed" | test_bf1017 `test_router_a_thread_that_refuses_the_update_gives_way_to_a_new_thread` (both), `test_loop_a_locked_thread_moves_the_advisory_to_a_new_thread` |
| M7 | P-RT-4: the `except Exception` branch returns "refused" | test_bf1017 `test_router_an_update_that_fails_posts_nothing` |
| M8 | P-RT-4: a `count_posts_by_author` call before `create_post` under `except Exception: return "failed"`, as at the base | N4 both cases |
| M9 | P-BA-4: `self._records_history_logged[key] = a` deleted | N6 |
| M10 | P-BA-2: the `_records_history_logged.pop` deleted | N6 |
| M11 | P-BA-4: the list filter over `self._alert_log` deleted | N6 |
| M12 | `src/probos/knowledge/records_git_reading.py:172`: `"GIT_OPTIONAL_LOCKS": "0"` becomes `"1"` | N7 |
| M13 | P-T9-5: the wait on `delivered.accepted` deleted | test_bf1009 `test_the_watch_alerts_only_with_both_the_service_and_the_router[True-True]` |

## 8. What This Does NOT Change

- The signatures and return types of `create_thread`, `create_post` and the 50 call lines; the Ward Room schema; the order of the steps after the commit.
- The raise-after-commit shape of `edit_post`, `endorse`, `update_thread` (`threads.py:709`) and `prune_old_threads`; the same injected-only reach, out of scope.
- The pending-row case (D2), the watch's time bound and restart behaviour (D5): stated, not changed.
- `proactive.py`, `bridge_alert_state.py`, `backup_inventory.py`, `record_divergence_post`: slice 2.
- Registry counts: architecture `srp-size=93` (ThreadManager, MessageStore, WardRoomRouter and BridgeAlertService already carry both triggers), `layer-import=0`, `db-connect=30`, `unowned-task=13`; AD-1346 `declarations=29, store modules=75, undeclared=46, baselined=46` (no SQL write statement changes scope; no new store module or file write).

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `0617f8b4`; every `.py` parses.
2. The focused check (section 5) passes, with N1 to N7 (11 cases) passing.
3. M1 to M13 are each killed by the test named in section 7.
4. `scripts/check_architecture_principles.py` reports the counts of section 8.
5. One broad gate with a receipt (the orchestrator's).
6. After the merge, the live check in section 12 holds.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. In `create_thread` and `create_post` no statement after `await self._db.commit()` runs outside `_after_thread_commit` / `_after_post_commit`; the call sits under `except Exception` that logs at WARNING with the row id and returns the row; a `BaseException` propagates.
2. The bodies of the two new methods are the old tails, line for line, apart from the prologue that binds the same names from the row (each equals the local it replaces: the row is built from those locals after the firewall changed `body`) and the removed `return`; no step order changes; no SQL write statement moves into them.
3. `post_bridge_alert` returns None for any `Exception` from `create_thread`, calls no lookup, and treats an `id` read that raises like a missing id; the notification and the audit row run for every return counted as posted.
4. `_post_bridge_alert_update` calls no count; every `ValueError` that `MessageStore.create_post` raises for a refusal is raised before its INSERT.
5. `check_records_history` removes only the entry it logged for the same key since the last `resolve_alert` of that key; entries of other producers stay.
6. Every docstring and doc line states only what the code does (D2, D5, the `/alert` row).
7. No new task, connection, import across layers or class over a new size trigger.

PR body (the orchestrator ends #1969 by hand after the live check; #2089 stays open for slice 2):
```
#1969 and #2089 slice 1: ThreadManager.create_thread and MessageStore.create_post return once their commit completed (their steps after the commit log and degrade an Exception; a cancellation propagates), and WardRoomRouter.post_bridge_alert reads that return instead of looking a thread up or counting posts. The records-history alert keeps one ring-log entry per key until resolve_alert. The watch's restart and time-bound limits are stated in its docstring and the shell guide. Two tests are strengthened (an unlocked index read; a delivery double that suspends).

Refs #1969
Refs #2089
```

Tracking: `PROGRESS.md` (P-PG-1), `DECISIONS.md` (P-DC-1), the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-08, base `0617f8b4`)

- `src/probos/ward_room/threads.py`: imports `:5-15` (`Any` `:11`, `WardRoomThread` `:15`); `ThreadManager` `:142`, `self._emit = emit_fn` `:156`; `list_threads` 244-262 (limit 50 `:245`, archived filter `:253`, order `:259`); `create_thread` 434-672: docstring `:440`, `peer_matches` `:479`, thread built 481-487 with the firewall-changed `body`, INSERT `:488`, commit `:504`, `WARD_ROOM_THREAD_CREATED` `:507`, callsign resolve `:521`, `PEER_REPETITION_DETECTED` `:556`, checks `:575`, `:578`, episodes 580-670 (`channel_name` `:639`, `:647`), `return thread` `:672`; `update_thread` `:674`.
- `src/probos/ward_room/messages.py`: imports 5-17 (`WardRoomPost` `:15`); `MessageStore` `:22`; `create_post` 162-473: docstring `:166`, refusals 167-190, `peer_matches` `:215`, post built 219-224, INSERT `:225`, commit `:244`, `WARD_ROOM_POST_CREATED` `:247`, peer event `:301`, Hebbian 426-472, `return post` `:473`; `get_post` `:475`.
- `src/probos/ward_room/service.py`: `start` busy_timeout `:94`; `create_thread` 423-431; `create_post` 477-483; `count_posts_by_author` `:364`.
- `src/probos/protocols.py:47-49`: `EventEmitterMixin._emit` calls `_emit_event` with no guard.
- `src/probos/runtime.py`: `_emit_event` 1969-2014; `_check_night_order_escalation` guarded 2176-2201; `_emit_event_local` 2016.
- `src/probos/ward_room_router.py`: `deliver_bridge_alert` 1203-1210; `post_bridge_alert` 1212-1309 (lookup `:1267`, `id` read `:1277`); `_bridge_alert_thread_stored` 1311-1329; `_post_bridge_alert_update` 1331-1373 (counts `:1344`, `:1357`); `cleanup_tracking` `:1375`.
- `src/probos/bridge_alerts.py`: `_alert_log`/`_max_log` 170-171; `_record` 214-218; `resolve_alert` 260-266; mute and dismissal writes 253-278; state file 338-422; `record_divergence_post` 934-967 (`list(...)` `:959`); `check_records_history` 1139-1169; `get_recent_alerts` 1171-1173.
- `src/probos/records_history_watch.py`: docstring 1-25; `_raised` `:97`; lock `:103`; `recheck` 153-179; `_apply` 187-221 (delivery `:206`).
- `src/probos/startup/communication.py:625-637`: `state_path=data_dir / STATE_FILENAME`.
- `src/probos/proactive.py:4118-4137`: `_emit_divergence_bridge_alert`.
- `src/probos/knowledge/records_git_reading.py`: `read_records_git` `:153`; `_git_read_sync` 168-172 (`GIT_OPTIONAL_LOCKS` `:172`).
- `scripts/check_architecture_principles.py:187-188` (500 lines, 15 methods); `docs/development/architecture-baseline.yaml`: BridgeAlertService `:348`, MessageStore `:1010`, ThreadManager `:1027`, WardRoomRouter `:1036`, each with triggers `lines` and `methods`.
- Tests read: `tests/test_bf1009_records_history_alert.py` 1-216, 565-670, 818-864; `tests/test_bf1017_thread_ownership.py` 1-305, 455-600; `tests/test_bf1017_alert_persistence.py` 20-39, 440-491; `tests/test_bf957_records_git_signal.py` `_git` 35-39, `_plant_lock` 50-55, `_isolate_git` 93-107; `tests/test_ad1346_admission_store_census.py` 1-31, 150-189; `tests/fixtures/ad1346_store_census.py:202-254`; `tests/fixtures/ad1343_seam_census.py:25-42`.
- `pyproject.toml:9`: `requires-python = ">=3.12"` (`asyncio.wait_for` awaits in the calling task, so N's F7 change is deterministic).
- Census: `.create_thread(` in `src`: 38 lines (2 `ChatThreadStore`, 1 delegation `service.py:429`, 35 Ward Room callers in 22 files); `.create_post(` in `src`: 15 call lines in 10 files, plus the delegation `service.py:483` and a docstring `consultation/refs.py:9`.

## 11. Absence Verified (2026-12-08)

- **A1. CLAIM:** nothing outside `ward_room_router.py` names `_bridge_alert_thread_stored` or `_post_bridge_alert_update`.
  - RUN: ripgrep `_bridge_alert_thread_stored|_post_bridge_alert_update` over `src`, `tests`, `docs`, `scripts`.
  - FOUND: `ward_room_router.py:1218, 1221, 1224, 1250, 1267, 1311, 1331, 1339` only.
  - HOLDS: yes.
- **A2. CLAIM:** the Ward Room has no write lock and no rollback.
  - RUN: ripgrep `rollback|_write_lock|asyncio\.Lock\(` over `src/probos/ward_room`.
  - FOUND: none.
  - HOLDS: yes (D2).
- **A3. CLAIM:** no test reads the source of `create_thread`, `create_post` or the router's Bridge alert methods.
  - RUN: ripgrep `getsource\((ThreadManager|MessageStore|.*create_thread|.*create_post|WardRoomRouter\.post_bridge|WardRoomRouter\._post)` over `tests`.
  - FOUND: `test_graduated_zones.py:91`, `:101` (`get_posts_by_author` only).
  - HOLDS: yes.
- **A4. CLAIM:** no census keys a row on a call moved into the new methods.
  - RUN: ripgrep `ward_room/threads|ward_room/messages|ThreadManager|MessageStore|WARD_ROOM_THREAD_CREATED|WARD_ROOM_POST_CREATED` over `tests/fixtures`.
  - FOUND: `ad1346_store_census.py:202-254` (SQL write scopes; the INSERTs and commits stay in `create_thread` / `create_post`), `ad1346_file_write_census.py:182` (prune), `ad1343_seam_registry.py` (`_route_to_agents` only).
  - HOLDS: yes.
- **A5. CLAIM:** no `__new__` test double calls `resolve_alert` or `check_records_history`.
  - RUN: ripgrep `BridgeAlertService\.__new__` over `tests`, then `resolve_alert|check_records_history` in the 3 files found.
  - FOUND: `test_ad583f_observable_state.py:260`, `test_ad583g_source_tracing.py:286`, `test_social_verification.py:496, 522`; none calls either.
  - HOLDS: yes.
- **A6. CLAIM:** only the new file and `test_bf1009` use `_Delivered`; only `test_bf1017_alert_persistence.py` imports from `test_bf1017_thread_ownership.py`, and not the double.
  - RUN: ripgrep `test_bf1017_thread_ownership import|test_bf1009_records_history_alert import` over `tests`.
  - FOUND: `test_bf1017_alert_persistence.py:24` (TITLE, UPDATE_FROM_013, `_captain_posts`, `_loop`, `_real_ward_room`, `_router`, `_ship_threads`); `test_bf1017_thread_ownership.py:26` (`_EventLog`, `_real_router`).
  - HOLDS: yes.

## 12. Check again at build time

- Each SEARCH occurs exactly once at the build base: in particular `await self._db.commit()` followed by the `WARD_ROOM_THREAD_CREATED` / `WARD_ROOM_POST_CREATED` lines, `# ProbOS Progress` and `Civilization (Phases 31-36)`.
- The slices that land before this one (gate scripts, shutdown, self-modification) touch none of the files of section 6 except the trackers, whose anchors take entries directly under them.
- `scripts/check_architecture_principles.py` counts after the build equal section 8.

Live check (the Captain, after deploy and restart; data in `%LOCALAPPDATA%\ProbOS\data`):
1. Post a thread as the Captain in the HXI Ward Room: it appears once and the request answers without an error.
2. Over the first day, search `%LOCALAPPDATA%\ProbOS\data\logs\probos.log` for `a step after its commit failed`. Expected: zero lines. Any line names a thread or post id that exists in the Ward Room; before this change that failure surfaced as an exception to the caller.
3. Search the same log for `Bridge alert WR post failed` and `Bridge alert update into thread`. Expected: none in normal running.
4. A divergence advisory that updates appears as a post in its first thread (BF-1017 behaviour, unchanged).

Counts as repaired: 1 to 4 hold. The injected faults of #1969 and #2089 are not reachable on the live vessel; N1 to N7 carry them.

## 13. Prior Art and Blind Spots

- External search: none run. The problem is the write path of one store and its one caller. Two general patterns were weighed from the Architect's knowledge, without a source fetched: idempotency keys for retried writes (rejected in section 2: schema cost, and no help with an uncommitted row) and the outbox rule that a notification after a commit must not fail the write (adopted in the guard). `docs/research/reference-projects.md` was not examined in this consult.
- Blind spots, each one line:
  - The same raise-after-commit shape in `edit_post`, `endorse`, `update_thread` and `prune_old_threads`: considered, deferred (injected-only reach, out of scope).
  - aiosqlite raises `ValueError` on a closed connection, which maps to "refused"; the following `create_thread` raises on the same closed connection, so nothing posts twice.
  - The HXI live refresh rides on the thread-created event; when that step fails the thread shows on the next reload.
