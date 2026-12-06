# BF-1017 S3 (#1909): a divergence advisory keeps its Ward Room thread; its updates are posts in it

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017d), saved by the orchestrator
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1017f), saved by the orchestrator
**Status:** Built on S2 (head `e4686a06` when built; drafted on `6d3d368c`). The anchors of "Check again at build time" were re-matched at the build head.
**Number:** BF-1017 (#1909), already allocated; this slice allocates none. Slice S3 of the BF-1017/BF-1024 wave (S1 BF-1024; S2 key and standing rule; S3 this; gate 1 = S1+S2+S3; S4 persistence, its own gate).
**Dependencies:** S2 (`_DivergenceStanding`, `check_divergence`), BF-1009 (`deliver_bridge_alert` returns bool; `_bridge_alert_thread_stored`), BF-691/BF-712 (injected clock).
**Estimated tests:** 1 new file, 23 functions (32 cases). Tests changed knowingly in 4 files.

---

## 1. Problem

On S2's head, an update of a standing divergence advisory goes out as a new alert, and `WardRoomRouter.deliver_bridge_alert` (`src/probos/ward_room_router.py:1203-1274`) opens a new All Hands thread for it. `deliver_bridge_alert` discards the `WardRoomThread` that `create_thread` returns (`:1232-1239`). `_emit_divergence_bridge_alert` (`src/probos/proactive.py:4132-4145`) ignores the bool it returns and logs an exception at debug. S2 writes the standing record before delivery (S2 contract D7), so a post that fails holds the key until a trigger of D3 fires.

## 2. Solution

- `WardRoomRouter.post_bridge_alert(alert) -> str | None` posts the alert and returns the id of the thread it counts the alert as posted in, the empty string when the return of `create_thread` has no readable `id` (D1), or None. `deliver_bridge_alert` returns whether the result is not None.
- An alert with a `thread_id` is an update: `create_post` into that thread. For a thread that refuses the post (missing or locked) the router calls `create_thread`.
- `BridgeAlert` gains `thread_id` (last field). `_DivergenceStanding` gains `thread_id`. `check_divergence` gives an update the record's thread.
- `BridgeAlertService.record_divergence_post(alert, thread_id)` pops the alert's in-flight entry. With a string, the raise's record takes it as its `thread_id` (None for the empty string); a record that `resolve_alert` dropped or a later raise replaced is not put back (D6). With None, it gives the raise's predecessor to any in-flight raise that named this raise as its predecessor, and puts back the replaced record if the raise's record is still the key's record.
- `_emit_divergence_bridge_alert` posts through `post_bridge_alert`, reports the outcome, and logs a failure at WARNING.

Rejected:
- The router writing the id onto the alert: `tests/test_bridge_alerts.py:429-435` delivers one alert four times, and the second delivery would become an update.
- A separate pending-key set (bf1017a D4): S2's record is written at the raise, so `check_divergence` raises no alert for a detection that `raise_reason` holds while the post is awaited (test E4). A set keyed on a post in flight would hold S2's direct tests, which report no post.
- Writing the record after the post: a detection while the post is awaited would open a second thread (E4 kills this mutant).
- BridgeAlertService posting to the Ward Room (bf1017a D4: it inverts the layering).
- Clearing `_recent` on a failed post: it touches S1's `_should_emit`.

## 3. Decisions

In this contract and in the S3 docstrings, "raises", "fails" and "failed" name an `Exception`: every S3 handler catches `Exception` only, so a `CancelledError` propagates through them (D8).

- **D1, the id travels as a return value.** `post_bridge_alert` returns the id of the thread it counts the alert as posted in (the update's thread, the `id` that `create_thread` returned, or the thread `_bridge_alert_thread_stored` found, D4), or None. When the return of `create_thread` has no `id` attribute, or one that is not a non-empty string, it logs a WARNING, continues to the notification step and the audit row as for a posted alert, and returns the empty string; `deliver_bridge_alert` returns True for it, as the base did. An `id` read that raises another error than `AttributeError` propagates (recorded limit, review round 2; `WardRoomThread.id` is a dataclass field, `ward_room/models.py:27`). Callers of `deliver_bridge_alert` and `BridgeAlertDelivery` (`records_history_watch.py:65-68`) are unchanged. The `'bridge_alert'` audit row moves with the body into `post_bridge_alert` (pin 5b).
- **D2, an update.** `create_post(thread_id=alert.thread_id, author_id="captain", body=alert.detail, author_callsign="Ship's Computer")`, with no parent. The Captain notification and the audit row are kept for an update.
- **D3, a post that raises.** `MessageStore.create_post` raises `ValueError` before its commit (`messages.py:167-190`; commit `:244`) and can raise after it (`:247-324`). `_post_bridge_alert_update` calls `count_posts_by_author(thread_id, "captain")` before the post and again after a raise:
  - A higher count returns "posted".
  - Otherwise a `ValueError` returns "refused", and `post_bridge_alert` calls `create_thread`.
  - Any other error returns "failed", as does a count that raises; `post_bridge_alert` then returns `None`.
  - Recorded limit (review round 1, F3; reworded in round 2). When the second count raises, the post's outcome is unknown, and "failed" is returned, as BF-1009's `_bridge_alert_thread_stored` returns None for a lookup that raises. `post_bridge_alert` returns None, and the producer calls `record_divergence_post(alert, None)`, also when `create_post` had committed; a later update can then post into the same thread again. Rejected: keeping the raise's record, with its thread, for a post that may not exist.
  - Inherited (F4, follow-up). `create_post` runs its INSERT before its commit, and the counts read on the same connection, so an INSERT whose later statement or commit raised is counted.
- **D4, the stored thread.** `_bridge_alert_thread_stored` returns the id of the first thread `list_threads` returns that matches BF-1009's rule (author, title, `created_at >= since`), or `None` when none matches. `list_threads` orders pinned threads first, then by `last_activity` descending (`ward_room/threads.py:252-259`). Divergence advisories share one title, so the first match can be another advisory's thread, whether or not this call stored one (recorded limit).
- **D5, the record.** `check_divergence` writes the record at the raise, as S2 does.
  - The new record takes the old record's `thread_id` when the reason is "similarity", "departments" or "standing". It takes `None` for "new" and for a key with no record.
  - It files `(raised, replaced)` under the alert's id in `_divergence_in_flight`.
- **D6, the report.** `record_divergence_post(alert, thread_id)` pops the alert's entry. An alert with no entry changes nothing.
  - With a string, it sets `raised.thread_id` to it, or to `None` for the empty string (D1).
  - With `None`, it first gives `replaced` to every other entry in `_divergence_in_flight` whose predecessor is `raised`. Then, only if the key's current record is `raised`, it puts `replaced` back unchanged, or deletes the key when `replaced` is `None`.
  - A record that `resolve_alert` dropped, or that a later raise replaced, stays as it is.
  - No clock is read.
- **D7, the retry.** `_should_emit` stamps `_recent` for every detection it passes (`bridge_alerts.py:191` at `847bcd0b`): a raise whose post fails, and a detection that the standing rule then holds. After `record_divergence_post(alert, None)`, `check_divergence` judges a detection against the key's current record only when `_should_emit` passes it: `_is_suppressed` returns False, and at least `cooldown_seconds` have passed since the latest `_recent` stamp. The clock read for that judgement is `check_divergence`'s `now` (`:786`).
- **D8, the producer.** It calls `record_divergence_post` once per alert, after `post_bridge_alert` returns or raises `Exception`. A `CancelledError` propagates with no call: the alert's entry stays in `_divergence_in_flight`, and the record its raise replaced is not put back. While the cancelled raise's record is the key's record, `check_divergence` judges against it each detection that `_should_emit` passes, and returns no alert for one that `raise_reason` holds against it, although the cancelled post may not have been made (limit; S4 does not change it).
- **D9, a detection while the post is awaited.** `check_divergence` judges it against the key's current record: the one last set by `check_divergence` (`bridge_alerts.py:808`) or `record_divergence_post` (`:855`), or none after `record_divergence_post` (`:853`) or `resolve_alert` (`:246`) deleted it (line numbers as of this slice). `raise_reason` returns None for a detection with an unchanged similarity, department set and age inside the standing period; `check_divergence` then stamps `last_detected` and returns no alert (E4). For a detection that `raise_reason` raises for "similarity", "departments" or "standing" while the first post is awaited, `check_divergence` gives the alert the record's `thread_id` at that moment (`bridge_alerts.py:803-804`); for "new" (a standing period since the record's `last_detected`, `:77-78`) it gives None (D5). For a record that started with no thread id, that is None while the record's post is awaited, and `post_bridge_alert` treats the alert as a new one (limit).
- **D10, test doubles.** The `__new__` doubles of `BridgeAlertService` (`test_ad583f`, `test_ad583g`, `test_social_verification`, `_bare` in `test_ad1270a`) and of `WardRoomRouter` (`test_ad616`, `test_ad654a`, `test_bf193`, `test_bf602`, `test_bf771`) do not reach the new methods (Absence Verified). No class-level default is added.

## Section 1: `src/probos/bridge_alerts.py`

### 1a. The record's thread (approximately :61-68; S2's region)

SEARCH:
```python
    Times are the service clock's. ``departments``, ``similarity`` and ``raised_at`` are those of the last raise;
    ``last_detected`` is the last detection that reached the rule.
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
```
REPLACE:
```python
    Times are the service clock's. ``departments``, ``similarity`` and ``raised_at`` are those of the last raise;
    ``last_detected`` is the last detection that reached the rule. ``thread_id`` (BF-1017 S3) is the Ward Room
    thread of the advisory: an update's record starts with the thread of the record it replaces, and
    ``record_divergence_post`` sets it to a string that ``post_bridge_alert`` returned (None for the empty string).
    """

    departments: tuple[str, ...]
    similarity: float
    raised_at: float
    last_detected: float
    thread_id: str | None = None
```

### 1b. `BridgeAlert.thread_id` (approximately :114-115)

SEARCH:
```python
    related_agent_id: str | None = None
    related_pool: str | None = None
```
REPLACE:
```python
    related_agent_id: str | None = None
    related_pool: str | None = None
    # BF-1017 S3 (#1909): the Ward Room thread the router tries first for an update.
    thread_id: str | None = None
```

### 1c. Constructor state (approximately :168; S2's region)

SEARCH:
```python
        self._divergence_standing: dict[str, _DivergenceStanding] = {}
```
REPLACE:
```python
        self._divergence_standing: dict[str, _DivergenceStanding] = {}
        # BF-1017 S3: alert id -> (the raise's record, the record it replaced), until record_divergence_post.
        self._divergence_in_flight: dict[str, tuple[_DivergenceStanding, _DivergenceStanding | None]] = {}
```

### 1d. `check_divergence` raise, and `record_divergence_post` (approximately :786-810; S2's region)

SEARCH:
```python
        record = self._divergence_standing.get(key)
        if record is not None:
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if reason is None:
                record.last_detected = now
                return alerts
            detail += record.update_note(reason)
        self._divergence_standing[key] = _DivergenceStanding(
            departments=depts, similarity=similarity, raised_at=now, last_detected=now
        )
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="notebook_monitor",
            alert_type="divergence_detected",
            title="Cross-Department Divergence",
            detail=detail,
            department=None,
            dedup_key=key,
        )
        self._record(a)
        alerts.append(a)
        return alerts
```
REPLACE:
```python
        record = self._divergence_standing.get(key)
        thread_id: str | None = None
        if record is not None:
            reason = record.raise_reason(
                now, similarity, depts, self._divergence_band, self._divergence_standing_period
            )
            if reason is None:
                record.last_detected = now
                return alerts
            detail += record.update_note(reason)
            if reason != "new":
                thread_id = record.thread_id  # BF-1017 S3: an update carries its record's thread id
        raised = _DivergenceStanding(
            departments=depts, similarity=similarity, raised_at=now, last_detected=now, thread_id=thread_id
        )
        self._divergence_standing[key] = raised
        a = BridgeAlert(
            id=str(uuid.uuid4()),
            severity=AlertSeverity.ADVISORY,
            source="notebook_monitor",
            alert_type="divergence_detected",
            title="Cross-Department Divergence",
            detail=detail,
            department=None,
            dedup_key=key,
            thread_id=thread_id,
        )
        # BF-1017 S3: file the raise and the record it replaced; record_divergence_post applies the post's outcome.
        self._divergence_in_flight[a.id] = (raised, record)
        self._record(a)
        alerts.append(a)
        return alerts

    def record_divergence_post(self, alert: BridgeAlert, thread_id: str | None) -> None:
        """BF-1017 S3 (#1909): apply the outcome of the post of ``alert`` to the raise ``check_divergence`` filed.

        ``thread_id`` is what ``WardRoomRouter.post_bridge_alert`` returned, None also when it raised. A string (the
        id of the thread it counts the alert as posted in, or the empty string): the raise's
        record takes it as its ``thread_id`` (None for the empty string). None: every other in-flight entry whose
        replaced record is this raise's record takes this raise's replaced record instead; then, if this raise's
        record is still the key's record, the record it replaced is put back unchanged, or the key's record is
        deleted when there was none. ``check_divergence`` judges a later detection against the key's record only
        when ``_should_emit`` passes that detection (no AD-580 suppression, and ``cooldown_seconds`` since the
        latest ``_recent`` stamp). An alert without an entry here (not raised by ``check_divergence``, or reported
        before) changes nothing. No clock is read.
        """
        entry = self._divergence_in_flight.pop(alert.id, None)
        if entry is None:
            return
        raised, replaced = entry
        if thread_id is not None:
            raised.thread_id = thread_id or None  # BF-1017 S3 r1: "" is a post whose thread id could not be read
            return
        # BF-1017 S3 r1: entries whose predecessor is this unposted raise take this raise's predecessor
        for other_id, (pending, predecessor) in list(self._divergence_in_flight.items()):
            if predecessor is raised:
                self._divergence_in_flight[other_id] = (pending, replaced)
        if self._divergence_standing.get(alert.dedup_key) is not raised:
            return  # resolve_alert dropped it, or a later raise replaced it, while the post was awaited
        if replaced is None:
            del self._divergence_standing[alert.dedup_key]
        else:
            self._divergence_standing[alert.dedup_key] = replaced
```

## Section 2: `src/probos/ward_room_router.py`

### 2a. Import (approximately :14)

SEARCH:
```python
from typing import TYPE_CHECKING, Any
```
REPLACE:
```python
from typing import TYPE_CHECKING, Any, Literal
```

### 2b. `deliver_bridge_alert` and `post_bridge_alert` (approximately :1203-1248)

SEARCH:
```python
    async def deliver_bridge_alert(self, alert: Any) -> bool:
        """Post a Bridge Alert to the Ward Room and optionally notify the Captain.

        BF-1009: returns True when the Ward Room thread was created and False when it was not (no Ward Room, no
        suitable channel, or a failed post, each logged). A failed Captain notification or audit row after the post
        is logged and the call still returns True, so a caller that asks again on False never posts an alert twice.
        A channel lookup that raises propagates; nothing has been posted then. A ``create_thread`` that raises is
        looked up first (``_bridge_alert_thread_stored``): it commits before its thread-created event and its
        checks, so a raise there can leave the thread stored, and a stored thread counts as posted.
        """
        from probos.bridge_alerts import AlertSeverity

        if not self._ward_room:
            return False

        # Determine target channel
        if alert.severity == AlertSeverity.INFO and alert.department:
            channel = await self._ward_room.get_channel_by_department(alert.department)
        else:
            channel = await self._ward_room.get_channel_by_type("ship")

        if not channel:
            logger.warning("Bridge alert: no suitable channel for %s", alert.alert_type)
            return False

        # Post as Ship's Computer
        title = f"[{alert.severity.value.upper()}] {alert.title}"
        started = time.time()  # BF-1009: a thread this post stores is created at or after this instant
        try:
            await self._ward_room.create_thread(
                channel_id=channel.id,
                author_id="captain",
                title=title,
                body=alert.detail,
                author_callsign="Ship's Computer",
                thread_mode="inform",
            )
        except Exception as e:
            if not await self._bridge_alert_thread_stored(channel.id, title, started):
                logger.warning("Bridge alert WR post failed: %s", e)
                return False
            logger.warning(  # BF-1009: its event or checks after the commit failed; the thread is posted
                "Bridge alert %s: the thread is stored, but create_thread raised after its commit: %s",
                alert.alert_type,
                e,
            )
```
REPLACE:
```python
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
        A channel lookup that raises propagates. ``create_thread`` commits before its event and checks, so one that
        raises is looked up (``_bridge_alert_thread_stored``), and a thread the lookup finds counts as posted.
        "Raises" and "failed" mean an ``Exception`` here; the handlers catch no ``CancelledError``.

        BF-1017 S3 (#1909): an alert with a ``thread_id`` is an update, and ``_post_bridge_alert_update`` is called
        with that id. When the thread refuses the post, ``create_thread`` is called for the update, and its outcome
        is returned as for a new alert. The id returned is the update's thread, the ``id`` that ``create_thread``
        returned, or the thread that ``_bridge_alert_thread_stored`` found, which can be another advisory's. A
        ``create_thread`` return without an ``id`` attribute, or with one that is not a non-empty string, is logged
        at WARNING and counts as posted: the notification step and the audit row follow, and the empty string is
        returned, which ``deliver_bridge_alert`` reports as True and which names no thread. An ``id`` read that
        raises another error than ``AttributeError`` propagates (a recorded S3 limit; ``WardRoomThread.id`` is a
        dataclass field, so only an injected Ward Room returns such an object).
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
                if not isinstance(thread_id, str) or not thread_id:
                    logger.warning(
                        "Bridge alert %s: create_thread returned no readable thread id; counted as posted",
                        alert.alert_type,
                    )
                    thread_id = ""
```

### 2c. The return value, the stored thread's id, the update helper (approximately :1273-1289)

SEARCH:
```python
            logger.error("Bridge alert %s: posted, but its audit row was not written", alert.alert_type, exc_info=True)
        return True

    async def _bridge_alert_thread_stored(self, channel_id: str, title: str, since: float) -> bool:
        """BF-1009: whether a ``create_thread`` that raised had stored the alert's thread first.

        ``ThreadManager.create_thread`` commits, then emits its thread-created event and runs its checks without a
        guard, so a raise there leaves the thread stored; reporting it refused would post the alert twice. A stored
        thread is one in the channel by the Captain's id, with this title, created at or after ``since``. A lookup
        that raises counts as not stored, and the caller asks again, as it did before this check.
        """
        try:
            threads = await self._ward_room.list_threads(channel_id)
        except Exception:  # BF-1009: log and degrade; not stored is the answer a caller can retry
            logger.warning("Bridge alert: the thread of a failed post could not be looked up", exc_info=True)
            return False
        return any(t.author_id == "captain" and t.title == title and t.created_at >= since for t in threads)
```
REPLACE:
```python
            logger.error("Bridge alert %s: posted, but its audit row was not written", alert.alert_type, exc_info=True)
        return thread_id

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

## Section 3: `src/probos/proactive.py` (approximately :4132-4145)

SEARCH:
```python
    async def _emit_divergence_bridge_alert(self, conv_result: dict) -> None:
        """AD-554: Create and deliver a divergence BridgeAlert."""
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        alerts = rt.bridge_alerts.check_divergence(conv_result)
        for alert in alerts:
            try:
                await rt.ward_room_router.deliver_bridge_alert(alert)
            except Exception:
                logger.debug("AD-554: Divergence bridge alert delivery failed", exc_info=True)
```
REPLACE:
```python
    async def _emit_divergence_bridge_alert(self, conv_result: dict) -> None:
        """AD-554: Create and deliver a divergence BridgeAlert.

        BF-1017 S3 (#1909): ``post_bridge_alert`` returns a thread id, the empty string (no readable id) or None.
        ``record_divergence_post`` gets that value, or None for an ``Exception``; a ``CancelledError`` gets no call.
        """
        rt = self._runtime
        if not rt or not hasattr(rt, 'bridge_alerts') or not rt.bridge_alerts:
            return
        if not hasattr(rt, 'ward_room_router') or not rt.ward_room_router:
            return

        alerts = rt.bridge_alerts.check_divergence(conv_result)
        for alert in alerts:
            thread_id: str | None = None
            try:
                thread_id = await rt.ward_room_router.post_bridge_alert(alert)
            except Exception:  # BF-1017 S3: log and degrade; record_divergence_post then gets None (D6)
                logger.warning("AD-554: Divergence bridge alert delivery failed", exc_info=True)
            rt.bridge_alerts.record_divergence_post(alert, thread_id)
```

## Section 4: `tests/test_bf1017_thread_ownership.py` (new file)

```python
"""BF-1017 S3 (#1909): a divergence advisory keeps its Ward Room thread, and its updates are posts in it.

``check_divergence`` writes the standing record at a raise and gives an update the thread of the record it
replaces. ``WardRoomRouter.post_bridge_alert`` returns a thread id, the empty string or None. With a string,
``record_divergence_post`` sets the ``thread_id`` of the alert's in-flight raise (None for the empty string);
with a report of None while the raise's record is the key's record, it restores what the raise replaced.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.ward_room import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_bf1009_records_history_alert import _EventLog, _real_router
from tests.test_bf1017_divergence_standing import KEY_AK, ROWS_1909, _Clock, _detection

TITLE = "[ADVISORY] Cross-Department Divergence"
_GATE_WAIT = 5.0  # seconds a test waits on the gate double before it fails
UPDATE_FROM_013 = " [update: similarity was 0.13 at the last raise]"
UPDATE_FROM_040 = " [update: similarity was 0.40 at the last raise]"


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
        self.thread_gate: asyncio.Event | None = None

    async def get_channel_by_type(self, channel_type: str) -> Any:
        return SimpleNamespace(id=f"{channel_type}-channel")

    async def get_channel_by_department(self, department: str) -> Any:
        return SimpleNamespace(id=f"{department}-channel")

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.thread_entered is not None:
            self.thread_entered.set()
        if self.thread_gate is not None:
            await self.thread_gate.wait()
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

    async def create_post(
        self, thread_id: str, author_id: str, body: str, parent_id: str | None = None, author_callsign: str = ""
    ) -> Any:
        thread = self.threads.get(thread_id)
        if thread is None:
            raise ValueError(f"Thread {thread_id} not found")
        if thread["locked"]:
            raise ValueError("Thread is locked")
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


class _ScriptedRouter:
    """``post_bridge_alert`` answers from a script: an exception is raised, a value is returned."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.posted: list[BridgeAlert] = []

    async def post_bridge_alert(self, alert: BridgeAlert) -> str | None:
        self.posted.append(alert)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _no_event(event_type: Any, data: dict[str, Any]) -> None:
    """The real Ward Room's event sink; these tests read the store."""


@contextlib.asynccontextmanager
async def _real_ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=_no_event)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


def _router(ward_room: Any) -> tuple[WardRoomRouter, _EventLog, list[dict[str, Any]]]:
    event_log = _EventLog()
    notified: list[dict[str, Any]] = []
    return _real_router(ward_room, event_log, notified), event_log, notified


def _loop(service: BridgeAlertService, router: Any) -> Any:
    from probos.proactive import ProactiveCognitiveLoop

    loop = ProactiveCognitiveLoop(interval=60, cooldown=60)
    loop.set_runtime(SimpleNamespace(bridge_alerts=service, ward_room_router=router))
    return loop


def _ak(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Keiko"), similarity)


def _service(clock: _Clock, **kwargs: Any) -> BridgeAlertService:
    kwargs.setdefault("cooldown_seconds", 1.0)
    return BridgeAlertService(clock=clock, **kwargs)


def _raise(service: BridgeAlertService, detection: dict[str, Any]) -> BridgeAlert:
    [alert] = service.check_divergence(detection)
    return alert


def _alert(thread_id: str | None = None, detail: str = "the advisory") -> BridgeAlert:
    return BridgeAlert(
        id="divergence-1",
        severity=AlertSeverity.ADVISORY,
        source="notebook_monitor",
        alert_type="divergence_detected",
        title="Cross-Department Divergence",
        detail=detail,
        department=None,
        dedup_key=KEY_AK,
        thread_id=thread_id,
    )


async def _ship_threads(ward_room: WardRoomService) -> list[Any]:
    ship = await ward_room.get_channel_by_type("ship")
    assert ship is not None
    return await ward_room.list_threads(ship.id)


async def _captain_posts(ward_room: WardRoomService, thread_id: str) -> list[str]:
    posts = await ward_room.get_posts_by_author("Ship's Computer", limit=20, thread_id=thread_id)
    return [p["body"] for p in posts]


# ---------------------------------------------------------------- the router


async def test_router_a_new_alert_opens_a_thread_and_returns_its_id() -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)

    assert await router.post_bridge_alert(_alert()) == "thread-1"
    assert await router.deliver_bridge_alert(_alert()) is True

    assert [(t["title"], t["thread_mode"]) for t in ward_room.threads.values()] == [(TITLE, "inform")] * 2
    assert ward_room.posts == []
    assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_router_an_update_is_a_post_in_its_thread() -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())

    assert await router.post_bridge_alert(_alert(first, "the update")) == first

    assert list(ward_room.threads) == [first]
    assert ward_room.posts == [
        {
            "thread_id": first,
            "author_id": "captain",
            "body": "the update",
            "author_callsign": "Ship's Computer",
            "parent_id": None,
        }
    ]
    assert (len(notified), len(event_log.rows)) == (2, 2)


@pytest.mark.parametrize("refusal", ["missing", "locked"])
async def test_router_a_thread_that_refuses_the_update_gives_way_to_a_new_thread(refusal: str) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    ward_room.threads[first]["locked"] = refusal == "locked"
    target = first if refusal == "locked" else "thread-gone"

    assert await router.post_bridge_alert(_alert(target, "the update")) == "thread-2"

    assert ward_room.threads["thread-2"]["body"] == "the update"
    assert ward_room.posts == []
    assert (len(notified), len(event_log.rows)) == (2, 2)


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


@pytest.mark.parametrize("returned", [None, SimpleNamespace()], ids=["none", "no_id"])
async def test_router_a_created_thread_without_a_readable_id_counts_as_posted_with_no_thread(
    returned: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ward_room = _WardRoom()
    create_thread = ward_room.create_thread

    async def _returns_no_id(**kwargs: Any) -> Any:
        await create_thread(**kwargs)
        return returned

    monkeypatch.setattr(ward_room, "create_thread", _returns_no_id)
    router, event_log, notified = _router(ward_room)
    caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

    assert await router.post_bridge_alert(_alert()) == ""
    assert await router.deliver_bridge_alert(_alert()) is True

    assert (len(ward_room.threads), ward_room.posts) == (2, [])
    assert (len(notified), len(event_log.rows)) == (2, 2)
    assert any(
        r.name == "probos.ward_room_router" and "no readable thread id" in r.getMessage() for r in caplog.records
    )


# ---------------------------------------------------------------- the service


@pytest.mark.parametrize("reason", ["similarity", "departments", "standing"])
def test_service_an_update_carries_the_thread_of_its_advisory(reason: str) -> None:
    clock = _Clock()
    service = _service(clock, divergence_standing_period=1000.0)
    first = _raise(service, _ak(0.13))
    assert first.thread_id is None
    service.record_divergence_post(first, "thread-1")
    clock.advance(600.0)
    if reason == "standing":
        assert service.check_divergence(_ak(0.13)) == []
        clock.advance(400.0)
        detection = _ak(0.13)
    elif reason == "departments":
        detection = _detection(("Anvil", "Keiko"), 0.13, ["engineering", "science"])
    else:
        detection = _ak(0.40)

    update = _raise(service, detection)

    assert update.thread_id == "thread-1"
    assert "[update" in update.detail


def test_service_a_first_raise_that_was_not_posted_leaves_no_record() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), None)
    clock.advance(10.0)

    again = _raise(service, _ak(0.13))

    assert (again.thread_id, "[update" in again.detail) == (None, False)


def test_service_an_update_that_was_not_posted_puts_back_the_record_it_replaced() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    service.record_divergence_post(_raise(service, _ak(0.40)), None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)
    service.record_divergence_post(retry, "thread-1")
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.40)) == []


def test_service_a_lapsed_advisory_opens_a_new_thread() -> None:
    clock = _Clock()
    service = _service(clock, divergence_standing_period=1000.0)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(1000.0)

    again = _raise(service, _ak(0.13))

    assert (again.thread_id, "[update" in again.detail) == (None, False)


@pytest.mark.parametrize("posted", [True, False], ids=["posted", "not_posted"])
def test_service_a_key_marked_done_while_its_update_is_awaited_keeps_no_record(posted: bool) -> None:
    clock = _Clock()
    service = _service(clock, resolve_clean_period=100.0)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    update = _raise(service, _ak(0.40))
    service.resolve_alert(KEY_AK)
    service.record_divergence_post(update, "thread-1" if posted else None)
    clock.advance(101.0)

    recurrence = _raise(service, _ak(0.40))

    assert (recurrence.thread_id, "[update" in recurrence.detail) == (None, False)


def test_service_a_report_for_an_alert_without_an_entry_changes_nothing() -> None:
    clock = _Clock()
    service = _service(clock)
    first = _raise(service, _ak(0.13))
    service.record_divergence_post(first, "thread-1")
    service.record_divergence_post(first, None)  # reported before
    service.record_divergence_post(dataclasses.replace(first, id="not-raised"), None)
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.13)) == []
    clock.advance(10.0)

    update = _raise(service, _ak(0.40))

    assert update.thread_id == "thread-1"


def test_service_a_post_reported_with_an_empty_thread_id_keeps_the_record_without_a_thread() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "")
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.13)) == []
    clock.advance(10.0)

    update = _raise(service, _ak(0.40))

    assert (update.thread_id, update.detail.endswith(UPDATE_FROM_013)) == (None, True)


@pytest.mark.parametrize("order", ["earlier_first", "later_first"])
def test_service_two_unposted_updates_put_back_the_posted_record_in_either_report_order(order: str) -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    earlier = _raise(service, _ak(0.40))
    clock.advance(10.0)
    later = _raise(service, _ak(0.70))
    for update in [earlier, later] if order == "earlier_first" else [later, earlier]:
        service.record_divergence_post(update, None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)


@pytest.mark.parametrize("first_report", ["thread-1", None], ids=["first_posted", "first_not_posted"])
def test_service_an_unposted_update_raised_while_the_first_post_waits_follows_the_first_report(
    first_report: str | None,
) -> None:
    clock = _Clock()
    service = _service(clock)
    first = _raise(service, _ak(0.13))
    clock.advance(10.0)
    update = _raise(service, _ak(0.40))
    assert update.thread_id is None  # D9: the first raise's record had no thread yet
    service.record_divergence_post(first, first_report)
    service.record_divergence_post(update, None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    expected = ("thread-1", True) if first_report else (None, False)
    assert (retry.thread_id, "[update" in retry.detail) == expected


def test_service_thread_id_is_the_last_field_of_bridge_alert() -> None:
    last = dataclasses.fields(BridgeAlert)[-1]
    assert (last.name, last.default) == ("thread_id", None)


# ---------------------------------------------------------------- through the proactive loop


async def test_loop_an_update_is_a_post_in_the_first_thread(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.40))

        threads = await _ship_threads(ward_room)
        assert [t.title for t in threads] == [TITLE]
        bodies = await _captain_posts(ward_room, threads[0].id)
        assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
        assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_loop_after_a_failed_first_post_an_unmuted_detection_past_the_cooldown_opens_the_advisory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        create_thread = ward_room.create_thread
        failures = [RuntimeError("database is locked")]

        async def _fails_first(**kwargs: Any) -> Any:
            if failures:
                raise failures.pop()
            return await create_thread(**kwargs)

        monkeypatch.setattr(ward_room, "create_thread", _fails_first)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        clock.advance(100.0)
        await loop._emit_divergence_bridge_alert(_ak(0.13))  # inside the 300 s cooldown
        assert await _ship_threads(ward_room) == []
        clock.advance(300.0)
        await loop._emit_divergence_bridge_alert(_ak(0.13))

        threads = await _ship_threads(ward_room)
        assert [t.title for t in threads] == [TITLE]
        assert "[update" not in threads[0].body
        assert (len(notified), len(event_log.rows)) == (1, 1)


async def test_loop_a_locked_thread_moves_the_advisory_to_a_new_thread(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        [first] = await _ship_threads(ward_room)
        await ward_room.update_thread(first.id, locked=True)
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.40))
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.70))

        threads = await _ship_threads(ward_room)
        [second] = [t for t in threads if t.id != first.id]
        assert len(threads) == 2
        assert second.body.endswith(UPDATE_FROM_013)
        assert await _captain_posts(ward_room, first.id) == []
        bodies = await _captain_posts(ward_room, second.id)
        assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_040)
        assert (len(notified), len(event_log.rows)) == (3, 3)


async def test_loop_a_repeat_that_the_standing_rule_holds_while_the_first_post_is_awaited_opens_no_thread() -> None:
    clock = _Clock()
    ward_room = _WardRoom()
    ward_room.thread_entered, ward_room.thread_gate = asyncio.Event(), asyncio.Event()
    router, _, _ = _router(ward_room)
    loop = _loop(BridgeAlertService(cooldown_seconds=0.0, clock=clock), router)

    first = asyncio.create_task(loop._emit_divergence_bridge_alert(_ak(0.13)))
    try:
        await asyncio.wait_for(ward_room.thread_entered.wait(), timeout=_GATE_WAIT)
        clock.advance(10.0)
        # A detection that opened a second thread would wait at the gate too: it fails here as a timeout, not a hang.
        await asyncio.wait_for(loop._emit_divergence_bridge_alert(_ak(0.13)), timeout=_GATE_WAIT)
    finally:
        ward_room.thread_gate.set()
    await first
    assert list(ward_room.threads) == ["thread-1"]
    clock.advance(10.0)
    await loop._emit_divergence_bridge_alert(_ak(0.40))

    assert ([p["thread_id"] for p in ward_room.posts], list(ward_room.threads)) == (["thread-1"], ["thread-1"])


async def test_loop_the_1909_rows_open_three_threads_and_an_update_is_a_post(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        start = clock()
        for offset, agents, similarity in ROWS_1909:
            clock.advance(start + offset - clock())
            await loop._emit_divergence_bridge_alert(_detection(agents, similarity))
        clock.advance(start + 18100.0 - clock())
        await loop._emit_divergence_bridge_alert(_ak(0.40))

        threads = await _ship_threads(ward_room)
        assert len(threads) == 3
        [anvil_keiko] = [t for t in threads if t.body.startswith("Anvil, Keiko from ")]
        for thread in threads:
            bodies = await _captain_posts(ward_room, thread.id)
            if thread.id == anvil_keiko.id:
                assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
            else:
                assert bodies == []
        assert (len(notified), len(event_log.rows)) == (4, 4)


async def test_loop_a_raising_post_undoes_the_record_and_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    clock = _Clock()
    router = _ScriptedRouter(RuntimeError("the channel lookup failed"), "thread-1", "thread-1")
    loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
    caplog.set_level(logging.WARNING, logger="probos.proactive")

    await loop._emit_divergence_bridge_alert(_ak(0.13))
    clock.advance(400.0)
    await loop._emit_divergence_bridge_alert(_ak(0.13))
    clock.advance(400.0)
    await loop._emit_divergence_bridge_alert(_ak(0.40))

    assert [(a.thread_id, "[update" in a.detail) for a in router.posted] == [
        (None, False),
        (None, False),
        ("thread-1", True),
    ]
    assert any(
        r.name == "probos.proactive"
        and r.levelno == logging.WARNING
        and "Divergence bridge alert delivery failed" in r.getMessage()
        for r in caplog.records
    )
```

## Section 5: tests changed knowingly

### 5a. `tests/test_ad576_llm_unavailability.py` (approximately :514-524)

SEARCH:
```python
    async def test_divergence_bridge_alert_uses_correct_attributes(self):
        """_emit_divergence_bridge_alert uses public bridge_alerts + ward_room_router."""
        loop, rt = _make_loop()
        mock_alert = MagicMock()
        rt.bridge_alerts.check_divergence = MagicMock(return_value=[mock_alert])

        conv_result = {"topic": "test", "agents": ["a1", "a2"]}
        await loop._emit_divergence_bridge_alert(conv_result)

        rt.bridge_alerts.check_divergence.assert_called_once_with(conv_result)
        rt.ward_room_router.deliver_bridge_alert.assert_called_once_with(mock_alert)
```
REPLACE:
```python
    async def test_divergence_bridge_alert_uses_correct_attributes(self):
        """_emit_divergence_bridge_alert uses public bridge_alerts + ward_room_router.

        BF-1017 S3 (#1909): it posts through post_bridge_alert and reports the thread to record_divergence_post.
        """
        loop, rt = _make_loop()
        mock_alert = MagicMock()
        rt.bridge_alerts.check_divergence = MagicMock(return_value=[mock_alert])
        rt.ward_room_router.post_bridge_alert = AsyncMock(return_value="thread-1")

        conv_result = {"topic": "test", "agents": ["a1", "a2"]}
        await loop._emit_divergence_bridge_alert(conv_result)

        rt.bridge_alerts.check_divergence.assert_called_once_with(conv_result)
        rt.ward_room_router.post_bridge_alert.assert_awaited_once_with(mock_alert)
        rt.bridge_alerts.record_divergence_post.assert_called_once_with(mock_alert, "thread-1")
        rt.ward_room_router.deliver_bridge_alert.assert_not_called()
```

### 5b. `tests/test_ad1195_eventlog_pair_freeze.py` (approximately :134)

SEARCH:
```python
    ('src/probos/ward_room_router.py', 'WardRoomRouter.deliver_bridge_alert', "'bridge_alert'", 'alert.alert_type'),
```
REPLACE:
```python
    # BF-1017 S3 (#1909): the audit row moved with the post into post_bridge_alert; deliver_bridge_alert wraps it.
    ('src/probos/ward_room_router.py', 'WardRoomRouter.post_bridge_alert', "'bridge_alert'", 'alert.alert_type'),
```

### 5c. `tests/test_bridge_alerts.py` (approximately :465)

SEARCH:
```python
        stored = [SimpleNamespace(author_id="captain", title=title, created_at=later)] if lookup == "stored" else []
```
REPLACE:
```python
        # BF-1017 S3 (#1909): the lookup returns the stored thread's id.
        stored = [SimpleNamespace(id="thread-stored", author_id="captain", title=title, created_at=later)] if lookup == "stored" else []
```

### 5d. `tests/test_bf1017_divergence_standing.py` (approximately :56-64; S2's file)

SEARCH:
```python
class _CountingRouter:
    """Stands for WardRoomRouter.deliver_bridge_alert; the real router's seam is S3's."""

    def __init__(self) -> None:
        self.delivered: list[BridgeAlert] = []

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool:
        self.delivered.append(alert)
        return True
```
REPLACE:
```python
class _CountingRouter:
    """Stands for WardRoomRouter.post_bridge_alert (BF-1017 S3); tests/test_bf1017_thread_ownership.py runs the real one."""

    def __init__(self) -> None:
        self.delivered: list[BridgeAlert] = []

    async def post_bridge_alert(self, alert: BridgeAlert) -> str:
        self.delivered.append(alert)
        return f"thread-{len(self.delivered)}"
```

## Section 6: Tests

### 6.1 Test ids and their result on the base source (B1)

B1 = Sections 4 and 5 applied; Sections 1-3 not applied. File: `tests/test_bf1017_thread_ownership.py::`.

| Id | Test | On the base source |
|---|---|---|
| R1 | `test_router_a_new_alert_opens_a_thread_and_returns_its_id` | AttributeError: `WardRoomRouter` has no `post_bridge_alert` (the lookup comes before the arguments, so `_alert` is not reached) |
| R2 | `test_router_an_update_is_a_post_in_its_thread` | AttributeError (`post_bridge_alert`) |
| R3a-b | `test_router_a_thread_that_refuses_the_update_gives_way_to_a_new_thread[missing, locked]` | AttributeError (`post_bridge_alert`) |
| R4a-b | `test_router_an_update_stored_before_its_post_raised_counts_as_posted[runtime_error, value_error]` | AttributeError (`post_bridge_alert`) |
| R5a-b | `test_router_an_update_that_fails_posts_nothing[post, count]` | AttributeError (`post_bridge_alert`) |
| R6 | `test_router_a_thread_stored_before_create_thread_raised_returns_its_id` | AttributeError (`post_bridge_alert`) |
| R7a-b | `test_router_a_created_thread_without_a_readable_id_counts_as_posted_with_no_thread[none, no_id]` | AttributeError (`post_bridge_alert`) |
| S1a-c | `test_service_an_update_carries_the_thread_of_its_advisory[similarity, departments, standing]` | AttributeError: `BridgeAlert` has no `thread_id` |
| S2 | `test_service_a_first_raise_that_was_not_posted_leaves_no_record` | AttributeError: no `record_divergence_post` |
| S3 | `test_service_an_update_that_was_not_posted_puts_back_the_record_it_replaced` | AttributeError: no `record_divergence_post` |
| S4 | `test_service_a_lapsed_advisory_opens_a_new_thread` | AttributeError: no `record_divergence_post` |
| S5a-b | `test_service_a_key_marked_done_while_its_update_is_awaited_keeps_no_record[posted, not_posted]` | AttributeError: no `record_divergence_post` |
| S6 | `test_service_a_report_for_an_alert_without_an_entry_changes_nothing` | AttributeError: no `record_divergence_post` |
| S7 | `test_service_thread_id_is_the_last_field_of_bridge_alert` | AssertionError: last field `related_pool` |
| S8 | `test_service_a_post_reported_with_an_empty_thread_id_keeps_the_record_without_a_thread` | AttributeError: no `record_divergence_post` |
| S9a-b | `test_service_two_unposted_updates_put_back_the_posted_record_in_either_report_order[earlier_first, later_first]` | AttributeError: no `record_divergence_post` |
| S10a-b | `test_service_an_unposted_update_raised_while_the_first_post_waits_follows_the_first_report[first_posted, first_not_posted]` | AttributeError: `BridgeAlert` has no `thread_id` |
| E1 | `test_loop_an_update_is_a_post_in_the_first_thread` | AssertionError: two threads |
| E2 | `test_loop_after_a_failed_first_post_an_unmuted_detection_past_the_cooldown_opens_the_advisory` | AssertionError at the second title list (empty: S2's record holds the key) |
| E3 | `test_loop_a_locked_thread_moves_the_advisory_to_a_new_thread` | ValueError at the unpack of `second` (two other threads) |
| E4 | `test_loop_a_repeat_that_the_standing_rule_holds_while_the_first_post_is_awaited_opens_no_thread` | AssertionError at the last line (`thread-2` opened) |
| E5 | `test_loop_the_1909_rows_open_three_threads_and_an_update_is_a_post` | AssertionError: four threads |
| P1 | `test_loop_a_raising_post_undoes_the_record_and_is_logged` | AssertionError: `router.posted` is empty (the base calls `deliver_bridge_alert`) |

Expected B1: 32 failed, 0 passed.

Changed pins on the base source (B1b):
- These fail: `test_ad576_llm_unavailability.py::TestBF117ConvergenceAlertFix::test_divergence_bridge_alert_uses_correct_attributes` (`post_bridge_alert` not awaited); `test_ad1195_eventlog_pair_freeze.py` (the DRIFT-3 site set); `test_bf1017_divergence_standing.py::test_the_1909_rows_through_the_proactive_loop_deliver_three_alerts` (nothing delivered).
- This passes: `test_bridge_alerts.py::...::test_a_post_that_raises_is_looked_up_and_counts_only_when_stored` (the added `id` is unread on the base).

### 6.2 Pinned unchanged and green after the edit

- `tests/test_bf1017_divergence_standing.py`, apart from 5d.
- `tests/test_bridge_alerts.py` `test_delivery_reports_whether_the_thread_was_posted` (:423-436) and `test_a_failure_after_the_post_still_reports_it_posted` (:438-453).
- `tests/test_bf1009_records_history_alert.py`, with its real Ward Room test (:618-648).
- `tests/test_ad576_llm_unavailability.py` apart from 5a; `tests/test_ad554_realtime_convergence.py`; `tests/test_emergent_detector.py::TestBF124DivergenceDedup`; `tests/test_ad580_alert_feedback.py`.

### 6.3 Tests changed knowingly (for the PR)

- **`tests/test_ad576_llm_unavailability.py`.** The divergence delivery test asserts `post_bridge_alert` and `record_divergence_post` instead of `deliver_bridge_alert`.
- **`tests/test_ad1195_eventlog_pair_freeze.py`.** The `'bridge_alert'` audit row's qualname is `WardRoomRouter.post_bridge_alert`.
- **`tests/test_bridge_alerts.py`.** The stored thread of the BF-1009 lookup test carries an `id`.
- **`tests/test_bf1017_divergence_standing.py`.** `_CountingRouter` stands for `post_bridge_alert` and returns a thread id.

## Section 7: Trackers

- **PROGRESS.md.** A new head goes above the current line 3. Its first 120 characters must not contain shipped, closed, landed or staged.
  ```
  **BF-1017 S3 (<date>), #1909 -- open, slice 3 of 4: a divergence advisory keeps its Ward Room thread; its updates are posts in it.**
  - **The change.** `WardRoomRouter.post_bridge_alert` posts a Bridge Alert and returns the id of the thread it counts the alert as posted in, the empty string when the return of `create_thread` has no `id` attribute or one that is not a non-empty string, or None; `deliver_bridge_alert` returns whether the result is not None. An alert with a `thread_id` is an update for that thread; the router calls `create_thread` for it when the thread refuses the post (missing or locked). `check_divergence` gives an update the thread of its standing record. `record_divergence_post` gives a returned string to the raise's record as its `thread_id` (None for the empty string) and puts back no record that `resolve_alert` dropped or a later raise replaced; with None, it gives the raise's predecessor to any in-flight raise that named this raise as its predecessor, and puts back the replaced record if the raise's record is still the key's record. `_emit_divergence_bridge_alert` posts through `post_bridge_alert` and logs a failure at WARNING.
  - **Unchanged.** `_should_emit`, `_is_suppressed`, `BridgeAlertDelivery`, and the callers of `deliver_bridge_alert`.
  - **Tests.** `tests/test_bf1017_thread_ownership.py`: 23 functions, 32 cases; six through the proactive loop, four of them over a real Ward Room. Changed knowingly: the AD-576 divergence delivery test, the AD-1195 freeze row, the BF-1009 stored-thread namespace, S2's `_CountingRouter`.
  - **Limits.** A Captain post in the thread between the router's two counts reads as a stored update. A second count that raises after `create_post` raised returns "failed", and the producer reports None, also for a committed post; a later update can then post into that thread again. When `create_thread` raises, `_bridge_alert_thread_stored` returns the id of the first thread in `list_threads` order (pinned, then latest activity) by the Captain with the alert's title created since the call, or None when none matches. Divergence advisories share one title, so that first match can be another advisory's thread, whether or not this call stored one, and the record then takes it as its thread. A detection that the standing rule raises against a record that started with no thread id, while that record's post is awaited, carries no thread id, and the router treats it as a new alert. A cancelled post (a `CancelledError`, which no S3 handler catches; elsewhere "raises" names an `Exception`) leaves its in-flight entry, and the record its raise replaced is not put back; while the cancelled raise's record is the key's record, `check_divergence` returns no alert for a detection that `raise_reason` holds against it, although the cancelled post may not have been made. An `id` read on the return of `create_thread` that raises another error than `AttributeError` propagates from `post_bridge_alert` (an injected Ward Room only). `_post_bridge_alert_update` posts into the record's thread whatever its channel's archived flag; the router reaches it only after `get_channel_by_type` or `get_channel_by_department` returns a channel that is not archived. Records and threads are not linked across a restart until S4.
  - **Next.** S4 (persistence), then the wave's follow-up issue. Contract `prompts/bf-1017-s3-thread-ownership.md`.
  ```
- **DECISIONS.md.** Above the first `### ` heading (`:13` at S2's head):
  ```
  ### #1909 S3 -- BF-1017: a divergence advisory keeps its Ward Room thread (<date>, #1909)

  - *Scope.* `ward_room_router.py`: `post_bridge_alert` returns a thread id or None, `_post_bridge_alert_update`, and `_bridge_alert_thread_stored` returns a matching thread's id or None; `deliver_bridge_alert` returns `post_bridge_alert(...) is not None`. `bridge_alerts.py`: `BridgeAlert.thread_id` (last field), `_DivergenceStanding.thread_id`, `record_divergence_post`, `_divergence_in_flight`. `proactive.py`: `_emit_divergence_bridge_alert`. Contract `prompts/bf-1017-s3-thread-ownership.md`.
  - *The id is a return value.* Rejected: the router writing it onto the alert, which would turn a second delivery of one alert into an update. A `create_thread` return without an `id` attribute, or with one that is not a non-empty string, counts as posted; `post_bridge_alert` returns the empty string, and the record keeps no thread. An `id` read that raises another error than `AttributeError` propagates (an injected Ward Room only).
  - *An update.* `create_post` into the record's thread as "captain", callsign "Ship's Computer"; the Captain notification and the audit row are kept. After a raise, a higher count of the Captain's posts in the thread is posted; else a `ValueError` (missing or locked thread) is followed by a `create_thread` call, and another error posts nothing.
  - *The record.* Written at the raise, as in S2. With a string report, the raise's record takes it as its `thread_id` (None for the empty string); `record_divergence_post` puts back no record that `resolve_alert` dropped or a later raise replaced. With a report of None, it gives the raise's predecessor to every in-flight raise that named this raise as its predecessor, and puts back the replaced record if the raise's record is still the key's record. With that record in place, `check_divergence` raises no alert for a detection that `raise_reason` holds while the post is awaited (E4), so bf1017a's pending-key set is not added.
  - *Retry.* A report of None puts back the record the raise replaced (none for a first raise) when the raise's record is still the key's record. `check_divergence` judges a detection against the key's current record only when `_should_emit` passes it: no AD-580 suppression, and `cooldown_seconds` since the latest `_recent` stamp, which every passed detection writes, a held one included.
  - *Unknown outcome.* A second count that raises returns "failed", by BF-1009's rule for a lookup that raises, and the producer reports None also for a committed post, so a later update can post into the same thread again. Rejected: keeping the raise's record, with its thread, for a post that may not exist.
  - *Limits.* A Captain post in the thread between the router's two counts reads as a stored update. A second count that raises after `create_post` raised returns "failed", and the producer reports None, also for a committed post; a later update can then post into that thread again. When `create_thread` raises, `_bridge_alert_thread_stored` returns the id of the first thread in `list_threads` order (pinned, then latest activity) by the Captain with the alert's title created since the call, or None when none matches. Divergence advisories share one title, so that first match can be another advisory's thread, whether or not this call stored one, and the record then takes it as its thread. A detection that the standing rule raises against a record that started with no thread id, while that record's post is awaited, carries no thread id, and the router treats it as a new alert. A cancelled post (a `CancelledError`, which no S3 handler catches; elsewhere "raises" names an `Exception`) leaves its in-flight entry, and the record its raise replaced is not put back; while the cancelled raise's record is the key's record, `check_divergence` returns no alert for a detection that `raise_reason` holds against it, although the cancelled post may not have been made. An `id` read on the return of `create_thread` that raises another error than `AttributeError` propagates from `post_bridge_alert` (an injected Ward Room only). `_post_bridge_alert_update` posts into the record's thread whatever its channel's archived flag; the router reaches it only after `get_channel_by_type` or `get_channel_by_department` returns a channel that is not archived. Records and threads are not linked across a restart until S4.
  - *Follow-ups.* The wave's follow-up issue: store writes counted before their commit; a receipt for Ward Room writes; cancelled posts under S4; updates into an archived channel's thread; the first-match order of the stored-thread lookup; an `id` read that raises on the return of `create_thread`; the `list(...)` copy in `record_divergence_post`.
  - *Reversal.* Revert the commit.
  ```
- **roadmap.md.** No row (Grep `BF-1017|BF-1024` in `docs/development/roadmap.md`: 0); #1909 is the tracker.
- **Ledger pair.** After the tracker edits, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`). BF-1017 should read open; if it reads shipped, change the tracker text, not the generator.
- **Commit subject** (the orchestrator commits): `#1909: a divergence advisory keeps its Ward Room thread; its updates are posts in it (Refs #1909)`. ASCII, with no AD- or BF- token.
- **PR text** (the wave PR, gate 1, S1 + S2 + S3):
  - Tests changed knowingly. S1: `tests/test_ad580_alert_feedback.py::TestAlertResolve::test_resolve_refires_after_clean_period`. S2: `tests/test_ad1270e2h_emergence_models.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1152_agentic_correlation.py` (S2 contract 8.3). S3: the four of 6.3.
  - After the merge the Captain restarts ProbOS. Standing records live in memory until S4, so the first divergence per key after a restart carries no thread id. S2's two config fields have defaults in `config/system.yaml`; S3 adds no config.
  - S2's calibration item (consecutive similarity deltas per key from the live "[ADVISORY] Cross-Department Divergence" threads) stays in the PR text.
  - The body cites #1909 with `Refs`.

## What This Does NOT Change

- `_should_emit`, `_is_suppressed`, `resolve_alert`, `dismiss_alert`, `mute_alert`, `_DivergenceStanding.raise_reason` and `update_note`.
- `BridgeAlertDelivery`, `RecordsHistoryWatch`, and the callers of `deliver_bridge_alert` (`counselor.py`, `dream_adapter.py`, `proactive.py:4113,4128,5343`, `_helpers.py`, `runtime.py`, `startup/finalize.py`, `threshold_alerts.py`).
- The thread title, the channel choice, `thread_mode="inform"`, the notification's fields, and the audit row's category, event and detail.
- Persistence and pruning of standing records (S4).

## Acceptance Criteria

1. An update that its thread accepts is a post in that thread, through the loop over a real Ward Room (E1, E5) and at the router (R2).
2. For a refused update the router calls `create_thread`, and the raise's record takes the new thread's id (R3, E3). A stored post after a raise counts as posted (R4). A failed post posts nothing (R5). A `create_thread` return without an `id` attribute, or with one that is not a non-empty string, counts as posted, and the record keeps no thread (R7, S8).
3. A raise reported with None while its record is still the key's record puts back the record it replaced. An in-flight raise that named it as predecessor takes its predecessor (S2, S3, S9, S10). `check_divergence` judges a detection that `_should_emit` passes (no AD-580 suppression, `cooldown_seconds` since the latest `_recent` stamp) against the key's current record, the restored one in E2 and P1. A lapse and a recurrence after `resolve_alert` raise an alert with no thread id (S4, S5).
4. A repeat that the standing rule holds while the first post is awaited opens no thread (E4). A detection that the standing rule raises against a record that started with no thread id, while that record's post is awaited, carries no thread id (D9, limit).
5. `deliver_bridge_alert` returns True or False as before (R1, R5, 6.2).
6. B1 holds: 32 failed. The mutation table is killed.
7. 6.2 stays green; 6.3 is named in the PR.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `6d3d368c`)

```
Read src/probos/bridge_alerts.py:20-279, :745-824
  57-92   _DivergenceStanding (departments, similarity, raised_at, last_detected; raise_reason, update_note)
  102-115 BridgeAlert; 114 related_agent_id, 115 related_pool
  130     _clock: Callable[[], float] = staticmethod(time.monotonic)
  165-168 BF-1017 band, period, _divergence_standing
  170-188 _should_emit; 184 self._recent[dedup_key] = now
  235-240 resolve_alert pops _divergence_standing
  760-810 check_divergence; 776 _should_emit; 779 now = self._clock(); 786 record lookup; 795 record written
Read src/probos/ward_room_router.py:1-16, :35, :395-471, :1195-1294
  14      from typing import TYPE_CHECKING, Any
  432-441 a Captain post resets the round counters of its thread
  461-463 inform threads notify no agent
  1203-1274 deliver_bridge_alert; 1232 create_thread result discarded; 1274 return True
  1276-1289 _bridge_alert_thread_stored -> bool
Read src/probos/proactive.py:63, :3598-3625, :4100-4146
  4132-4145 _emit_divergence_bridge_alert
Read src/probos/ward_room/messages.py:162-348  (ValueError :168 :176 :178 :190; commit :244; emit :247)
Read src/probos/ward_room/service.py:52-67, :271-302, :354-366, :408-487
Read src/probos/ward_room/threads.py:286-295 (count_posts_by_author), :673-692 (update_thread), :1060-1100 (get_posts_by_author)
Read src/probos/ward_room/models.py:26-43 (WardRoomThread.id)
Grep retention_days_captain: threads.py:895, :1011; config/system.yaml:908
Read src/probos/records_history_watch.py:62-69 (BridgeAlertDelivery)
Read tests/test_bridge_alerts.py:280-494
Read tests/test_bf1009_records_history_alert.py:1-66, :160-211, :610-648
Read tests/test_ad576_llm_unavailability.py:28-59, :494-525
Read tests/test_ad1195_eventlog_pair_freeze.py:38-45, :124-136
Read tests/test_bf1017_divergence_standing.py:1-130
Read PROGRESS.md:1-4; Grep "^### " DECISIONS.md -> :13
```

## Absence Verified (2026-12-06)

```
CLAIM: the new names do not exist yet
RUN:   Grep "post_bridge_alert|record_divergence_post|_divergence_in_flight" *.py (repo)
FOUND: none
HOLDS: yes

CLAIM: check_divergence and _emit_divergence_bridge_alert have one production path
RUN:   Grep "_emit_divergence_bridge_alert|check_divergence|deliver_bridge_alert|_bridge_alert_thread_stored" src
FOUND: check_divergence: bridge_alerts.py:760, proactive.py:4140; _emit_divergence_bridge_alert: proactive.py:3621, :4132;
       _bridge_alert_thread_stored: ward_room_router.py:1241, :1276
HOLDS: yes

CLAIM: tests reach _emit_divergence_bridge_alert in two files
RUN:   Grep "_emit_divergence_bridge_alert|_bridge_alert_thread_stored|check_divergence" tests
FOUND: test_ad576_llm_unavailability.py:515-523; test_bf1017_divergence_standing.py:125; check_divergence direct in ad554, emergent_detector, bf1017
HOLDS: yes (no test calls _bridge_alert_thread_stored directly)

CLAIM: nothing reads BridgeAlert's fields generically
RUN:   Grep "fields\(BridgeAlert|BridgeAlert\.__|asdict\(.*alert" *.py (repo)
FOUND: src/probos/routers/ontology.py:223 (asdict of _alert_procedures, another type)
HOLDS: yes

CLAIM: the BridgeAlertService and WardRoomRouter __new__ doubles do not reach the new code
RUN:   Grep "bridge_alert" in test_ad616, ad654a, bf193, bf602, bf771, ad583f, ad583g, social_verification, ad1270a
FOUND: imports and check_* calls in ad583f/583g/social_verification; runtime receipts in ad1270a; none in the router double files
HOLDS: yes

CLAIM: one test asserts deliver_bridge_alert for divergence
RUN:   Grep "deliver_bridge_alert\.(assert|await_|call)" tests
FOUND: ad576 :140-169, :511, :524, :553, :578-579; ad695; bf920; counselor_activation; counselor_therapeutic
HOLDS: yes -- :524 is the divergence test; the others belong to other producers

CLAIM: no raw-source test pins the changed lines
RUN:   Grep "Divergence bridge alert|deliver_bridge_alert\(alert\)" tests; Grep "bridge|create_thread|thread_stored" in bf156, bf157, ad616, ad621, bf190
FOUND: test_bridge_alerts.py calls only; ad621 department strings
HOLDS: yes

CLAIM: the test fakes whose create_thread returns None are not routed through WardRoomRouter
RUN:   Grep "WardRoomRouter|deliver_bridge_alert" in ad846, ad857, bf708, bf903
FOUND: none
HOLDS: yes

CLAIM: no roadmap row for BF-1017
RUN:   Grep "BF-1017|BF-1024" docs/development/roadmap.md
FOUND: 0
HOLDS: yes
```

## Check again at build time

- **S2's region (re-match byte for byte against S2's final head):** 1a (`_DivergenceStanding` docstring and fields), 1c (the `_divergence_standing` line), 1d (`check_divergence` from `record = ...` to `return alerts`), 5d (`_CountingRouter`). The new test file imports `KEY_AK`, `ROWS_1909`, `_Clock` and `_detection` from S2's test file.
- **S1's region:** none of these blocks touches `_should_emit`, `_is_suppressed` or `resolve_alert`.
- **Main's region:** 2a-2c and Section 3 come from main `3c9766dd`; re-match after the base merge.
- **Line endings:** the working-tree files are CRLF (Grep `\r$` on `ward_room_router.py`: 1308); the blocks are LF.

**Rechecked by the orchestrator at build time (2026-12-06, HEAD `e4686a06`, S2's repaired head on S1's `87914e03`).** The 8 SEARCH blocks of Sections 1 to 3 and the 4 of Section 5 each match exactly once at that head, and the files take the replacements and parse (checked by script; S2's repairs did not touch `bridge_alerts.py`, `ward_room_router.py`, `proactive.py` or S2's `_CountingRouter`). The new test file of Section 4 parses, is ASCII and holds 19 test functions. Every one of the 40 `BridgeAlert(` constructions in `src` and `tests` starts with the keyword `id=`, so a last field cannot shift an argument, and no code reads the dataclass's fields generically (the `asdict`, `fields(`, `vars(`, `__dict__` and `to_dict()` hits in files that mention `BridgeAlert` belong to other types). The "Verified Against Codebase" lines below were read at `6d3d368c`. Two sentences were made conditional after S2's review (D7's "raises again" and Acceptance Criterion 3's "goes out past the cooldown"), and the tracker templates of Section 7 gain a Limits bullet and a conditional Retry bullet; the entries in `PROGRESS.md` and `DECISIONS.md` equal them.

**Found after the build, before review (2026-12-06).** (1) The mutation run showed that E4 hangs instead of failing when the standing record is written only after the post (the alternative rejected in Section 2): the second detection then opens a thread and waits at the gate that the test opens only afterwards, so pytest's 180 s timeout killed the run. The waits of E4 are now bounded by `_GATE_WAIT` (5 s), and the gate opens in a `finally`, so the same fault fails with a `TimeoutError` at the second detection. (2) Table 6.1's R rows named a `TypeError` at `_alert`; on the base source the lookup `router.post_bridge_alert` fails first, with an `AttributeError`. (3) The docstring of `_DivergenceStanding` said that `thread_id` is set when `record_divergence_post` learns that the post went out; an update's record starts with the thread of the record it replaces, and the docstring now says so. Sections 1a and 4 equal the code again.

**Found in review round 1 (2026-12-06, bf1017f).** (1) A `create_thread` return without a string `id` raised AttributeError at the id read. The router now logs it, continues to the notification step and the audit row, and returns the empty string, which the record stores as None (D1, D6; R7, S8). (2) A failed raise that a later raise had replaced stayed that later raise's predecessor. `record_divergence_post` now gives the failed raise's predecessor to such entries before its current-record check (D6; S9, S10). (3) A second count that raises is recorded as a limit under BF-1009's rule (D3). (4) D7, D8, D9, Acceptance 3 and 4, the trackers and the docstrings now name the conditions (suppression, the cooldown from the latest `_recent` stamp, the standing rule), and E2 and E4 are renamed. (5) The Limits text states the title lookup, the cancellation and the archived-channel consequences.

**Found in review round 2 (2026-12-06, bf1017g).** (1) Three sentences of the round-1 text promised an outcome that a path breaks: a later lapsed raise against the restored record calls `create_thread`, not `create_post` (D3); with a later raise, the key's record is that raise's, not the cancelled one (D8); and with no matching thread `_bridge_alert_thread_stored` returns None (D4). The same kind of sentence was also repaired in D1, D7, D9, the Solution summary, Acceptance 2 to 4, the docstrings of `deliver_bridge_alert`, `post_bridge_alert`, `_bridge_alert_thread_stored`, `_post_bridge_alert_update`, `_DivergenceStanding`, `record_divergence_post` and `_emit_divergence_bridge_alert`, the tracker templates and the blind spots; each now names what the code calls, returns or stamps. `list_threads` returns pinned threads first, then by latest activity, so the first match can be another advisory's thread also when this call stored one. (2) An `id` read on the return of `create_thread` that raises another error than `AttributeError` propagates from `post_bridge_alert`; `WardRoomThread.id` is a dataclass field, so only an injected Ward Room reaches it. Recorded (D1, Limits, blind spots, follow-up). (3) The `list(...)` copy in `record_divergence_post` is not needed; recorded as a follow-up under the round-2 size rule. Only docstrings changed in `src`; the line count of `bridge_alerts.py` is unchanged.

**Found in review round 3 (2026-12-06, brake-bf1017s3-r3).** Four sentences named an outcome that a path does not give: (1) D9 gave the record's `thread_id` to every detection that `raise_reason` raises; for "new" `check_divergence` gives None (`bridge_alerts.py:803-804`). (2) "Holds a repeat" in the Rejected list, the DECISIONS template and the entry now names the condition, a detection that `raise_reason` holds. (3) A lookup that raises an `Exception` in `_bridge_alert_thread_stored` returns None, and `post_bridge_alert` returns None; nothing asks again by itself. (4) The test module docstring names the empty string and a report of None. A tool sweep of eight families of conditional-outcome wording over every S3 text surface then ruled each hit true on every path or qualified it; the same kind of sentence was also repaired in the docstrings of `deliver_bridge_alert`, `post_bridge_alert` (the unlogged no-Ward-Room return, the return value after a failed notification, the thread the lookup finds) and `_emit_divergence_bridge_alert`, and in the Solution summary. Only docstrings changed in `src` and `tests`; the line counts of the source and test files are unchanged.

**Found in review round 4 (2026-12-06, brake-bf1017s3-r4).** Three sentences named an outcome that a path does not give: (1) the S3 handlers catch `Exception`, so a `CancelledError` in `create_thread`, in the stored-thread lookup or in a count propagates; section 3, the docstrings of `post_bridge_alert`, `_bridge_alert_thread_stored` and `_post_bridge_alert_update`, the round-3 note and the Limits now say that "raises" and "failed" name an `Exception`. (2) With a string, `record_divergence_post` sets the raise's `thread_id` and puts back no record that `resolve_alert` dropped or a later raise replaced (D6); the Solution summary, the test module docstring, the summary line of `record_divergence_post`, Acceptance 2 and the tracker templates no longer say the record is kept. (3) For a refused update the router calls `create_thread` (D3), so the test module docstring no longer says an update is posted in its thread, and Acceptance 1 names an update its thread accepts; the titles keep "its updates are posts in it" as the slice's intent. The one-line comments of the same kind in `ward_room_router.py` and `bridge_alerts.py` (an update "goes into" its thread; the record "keeps" or "stands") were rewritten the same way. Only docstrings and four one-line comments changed in `src`, and a docstring in `tests`; the line counts of the source and test files are unchanged.

**Found in review round 5 (2026-12-06, brake-bf1017s3-r5).** Three findings. Surfaces changed: the round-4 note, the Solution summary, the post-merge bullet and the comment on `BridgeAlert.thread_id` (Section 1b and `bridge_alerts.py`). Only that one comment changed in `src`; the line count of `bridge_alerts.py` is unchanged.

## Prior Art and Blind Spots

- **Opsgenie alert de-duplication** (https://support.atlassian.com/opsgenie/docs/what-is-alert-de-duplication/): one open alert per alias; a repeat raises its count. Adopted in outline: one thread per standing key. Not adopted: silent counting. A D3 trigger posts and notifies, because S2 raises only for new information.
- **Grafana Slack contact point** (https://community.grafana.com/t/update-existing-firing-slack-message-when-alert-is-resolved-instead-of-sending-separate-message/129241): firing and resolved alerts go out as separate messages, and users ask for in-thread updates. That request is the case this slice serves.
- **Internal.** BF-1009 (the stored-thread lookup and "raised means posted"), AD-424 (inform threads), S2 contract D7.
- **`docs/research/reference-projects.md`.** No row concerns alerting (Grep `alert|incident|slack|pagerduty`: 0); overdue rows were not examined (date used 2026-12-06).
- **Blind spots.**
  - A Captain post in the thread between the router's two counts reads as a stored update (D3).
  - A second count that raises returns "failed" for an outcome that is unknown (D3, BF-1009's rule); the producer reports None also for a committed post, and a later update can post into the same thread again.
  - `_bridge_alert_thread_stored` takes the first match in `list_threads` order, or None (D4). Divergence advisories share one title, so the first match can be another advisory's thread, whether or not this call stored one, and the record takes it as its thread.
  - A D3 trigger against a record that started with no thread id, while that record's post is awaited, carries no thread id (D9).
  - A `CancelledError` while the post is awaited leaves its entry in `_divergence_in_flight`, and the record its raise replaced is not put back (D8). Direct callers of `check_divergence` (tests) leave entries too.
  - An `id` read on the return of `create_thread` that raises another error than `AttributeError` propagates from `post_bridge_alert`: no notification step, no audit row, and the producer reports None for a thread that `create_thread` returned (D1). `WardRoomThread.id` is a dataclass field (`ward_room/models.py:27`), so only an injected Ward Room reaches it (review round 2, recorded).
  - An update is posted into its thread whatever the archived flag of the thread's channel (`messages.py:171-178`). Routing excludes archived channels (`channels.py:354`), and `post_bridge_alert` returns None before the update when no routing channel is found.
  - Records and threads are not linked across a restart until S4.
