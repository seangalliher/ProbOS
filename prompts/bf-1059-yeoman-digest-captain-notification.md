# BF-1059: the Yeoman's proactive-scan digest reaches the Captain's notification queue, not a crew broadcast (#2116 O1)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1059. The orchestrator enumerated the numbers on 2026-12-13 at 18:52Z. The maximum in `git log --all` subjects is BF-1057. The maximum in GitHub issue titles, all states (1,687 issues), is BF-1057. The maximum in `prompts/` filenames (main plus the in-flight branch `fix/bf-1058-fault-resolution-durable-result-20261213`) is BF-1058. The roadmap Bug Tracker stops at BF-927 (it is not maintained past that). Re-checked here (A7): `git log --all -i --oneline --grep=BF-1059` returns nothing, and a Grep for `BF-1059` over this worktree (main `b5cfc9a7`) finds nothing, including in `docs/development/open-ads-report.md`. Nothing else uses BF-1059. The AD ceiling (`scripts/ad_ceiling.py`, run here) is AD-1431; no AD number is allocated.
**Decision source:** the Architect's consult of 2026-12-13, O1 option A' ("build now"), recorded on #2116 in comment 7678238132. O1's step 2 (reading a retained day of the live log) is dropped. No Captain decision is needed: the change is a BF inside the Delegated AD Execution envelope, and it weakens no security, governance or audit control.
**Base read:** main `b5cfc9a7b5f90545039500c6a2be6a2e44bcf270`. Every line number below is of that commit.
**Status:** BF-1058 (the fault order, #2116 R1 and R3; head `6c414438`) is in the same batch and touches none of the five files this prompt edits, so every SEARCH block below is main's text at `b5cfc9a7`; the batch's single gate runs on both.
**Dependencies:** none. It is independent of BF-1058: no source or test file in common. Both add an entry to PROGRESS.md and DECISIONS.md and regenerate the ledger pair, so the tracker commit of the later slice inserts above the earlier one's (the same four files).
**Estimated tests:** 6 new test functions, 6 collected cases, in `tests/test_bf1059_yeoman_digest_notification.py`. `tests/test_yeoman_agent.py` has 4 tests edited (1 of them renamed), still 25 functions. `tests/test_issue1419_failed_start_rollback.py` loses one dead fixture line. `tests/test_ad1276_yeoman_digest_task_reports.py` (8 functions) is retired (D4).
**Scope:** one slice and one commit, plus the trackers. The files are:
- `src/probos/cognitive/yeoman.py`, about 30 production lines net;
- `src/probos/config.py`, comment only;
- the three test files above, plus the new one;
- `PROGRESS.md`, `DECISIONS.md` and the ledger the generator writes.

There is no event type, route, config field, `ui/` change or `runtime.py` change.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `yeoman.py`, `config.py`, `test_yeoman_agent.py`, `test_ad1276_yeoman_digest_task_reports.py`, `PROGRESS.md` and `DECISIONS.md`. The blocks are LF; match after normalising line endings. Two SEARCH blocks hold an em dash (U+2014) exactly as main does: P-YEO-2 (the comment `# Outbound DM dispatch tasks — kept ...`) and P-TST-3 (the comment `# flush_now sometimes uses create_task for the dispatch — drain it.`). Every other SEARCH and REPLACE block is ASCII.
**Design verdict:** `Design: holds: the AD-323 queue is the Captain's own surface (NotificationQueue.notify -> snapshot at runtime.py:2497-2498/2619-2620 -> BridgeNotifications.tsx:272-279), the Scout already delivers its digest there (scout.py:306-317), and the AD-766 broadcast reaches crew subscribers, not the Captain (intent.py:1046-1055; nothing reads params "to", A1).`

---

## 1. Problem

`YeomanAgent._emit_digest` (`cognitive/yeoman.py:475-506`) builds an `IntentMessage(intent="direct_message", params={"text", "from": "yeoman", "to": "captain", "kind": "yeoman_digest", "digest"})` and broadcasts it on the intent bus, as a task (`:500-506`). Inline is used only when no loop is running (`:495-499`).

- **Nothing reads `to`.** A1: there are 0 reads of `params.get("to")` or `params["to"]` in `src/probos`. There are also 0 consumers of `kind == "yeoman_digest"` (A2) and 0 of the `digest` payload (A3). No code path delivers the broadcast to the Captain.
- **The broadcast goes to crew, not the Captain** (by reading, not run). `IntentBus._candidate_ids` (`mesh/intent.py:1046-1055`) gives an indexed intent's subscribers plus every subscriber that registered no intent list. Crew agents index `direct_message` through the `self-image-awareness` skill (`config/skills/self-image-awareness/SKILL.md:13`, added at onboarding, `agent_onboarding.py:235-240`). `CognitiveAgent` treats a `direct_message` as a 1:1 conversation (`cognitive_agent.py:821`, `:10919`). PROGRESS.md:208 (BF-1053) names "the Yeoman's broadcast digest (`from` "yeoman")" as an agent sender on that path. So a digest that ever fired would reach crew handlers as a DM from Yeo, and would put nothing in front of the Captain.
- **It does not fire on the vessel today** (A4). The only code that builds a `proactive_scan` intent is `ProactiveScanAgent.perceive` (`proactive.py:559-589`), and nothing spawns that class (#1324). The defect is latent: it is not a symptom the Captain sees today.

The Captain's own notification surface already exists. `runtime.notify` (`runtime.py:2634-2654`, AD-323) calls `NotificationQueue.notify` (`notifications.py:72-95`). That queue's snapshot is in the state payloads (`runtime.py:2497-2498`, `:2619-2620`); it is acknowledged through `routers/system.py:544-555` and rendered by `ui/src/components/bridge/BridgeNotifications.tsx:272-279`. The Scout already posts its digest there (`cognitive/scout.py:306-317`).

## 2. Solution

`_emit_digest` becomes a synchronous method. It makes one call to `runtime.notify(agent_id=self.id, title=f"Yeo digest: {N} scan(s)", detail=_render_digest_text(digest), notification_type="info")` and then logs one INFO line with counts only. A failure to queue is logged at WARNING with its traceback, and that digest is dropped. The broadcast, its task, the pending-task set and the AD-1276 failure callback are deleted. `flush_now` calls `_emit_digest` without `await`.

**Heavier designs rejected (one line each):**
- **Keep the broadcast and add a `to`-aware Captain consumer.** That needs a new subscriber and a new delivery protocol, and crew handlers would still receive the DM; the queue already exists.
- **Post to the AD-485 Captain DM channel** (the path `finalize.py` uses for "Task complete"). That gives a Ward Room thread per digest, a heavier surface for a heartbeat summary, and its own failure modes. The panel is the surface the Scout uses for the same kind of item.
- **Re-buffer the scans when `notify` fails.** That needs a retry policy and duplicate-count rules for a summary that holds no findings (D3).
- **Add an AD-1053 `suggested_action`.** There is no action for the Captain to accept; considered, deferred.

## 3. Decisions

- **D1 (delivery).** There is exactly one `runtime.notify` call per non-empty flush, and no `intent_bus.broadcast`.
  - `agent_id=self.id`. On the vessel, `registry.get(self.id)` resolves the Yeoman (`agent_fleet.py:198-218` spawns it into pool `yeoman`, `runtime.registry.get_by_pool("yeoman")`). So the card shows `agent_type` `yeoman`, and the department is `pool_groups.get_group_for_pool("yeoman")`, which is `bridge` (`fleet_organization.py:217-224`, `pool_group.py:53-55`).
  - `title` is `Yeo digest: <scan_count> scan(s)` (ASCII). The panel shows the title in full and cuts `detail` at 120 characters (`BridgeNotifications.tsx:272-279`), so the count is in the title.
  - `detail` is `_render_digest_text(digest)` as it is today (`yeoman.py:572-589`). It carries counts, scan types, `suppressed_reasons` verbatim and the queued count. The suppressed reasons are scan-type keys mapped to `DutySchedule.reason_code` values (`duty_schedule.py:111-126`: `allowed`, `outside_work_hours`, `quiet_hours_active`, `recent_scan_throttle`) or `policy_unavailable` (`proactive.py:569`). None of these is sensitive, and no scan content enters the digest (`_build_digest`, `:449-473`, copies only types, reasons, timestamps and counts). The panel renders `detail` as a React text node, which escapes it, and collapses its newlines.
  - `notification_type="info"`, with no `action_url` and no `suggested_action`, so the card shows no Accept button.
- **D2 (guard).** The only guard is `if runtime is None`, which keeps the existing warning with "no runtime" in place of "no intent_bus". `notify` is a public method of `ProbOSRuntime` (AD-323), and the standing anti-pattern list forbids `hasattr` guards on stable public methods. A test double without `notify` raises `AttributeError` inside the try, so it degrades through D3's handler (T5). This narrows the consult's sketch of T4 ("no runtime or no `notify` gives the existing warning"): the no-`notify` half is T5, and its warning is D3's.
- **D3 (failure).** Log-and-degrade. `except Exception` logs `BF-1059: the Yeoman digest could not be queued for the Captain; scan_count=N dropped` at WARNING with `exc_info`, and returns normally. The digest is not re-buffered.
  - `flush_now` clears the buffer before it builds and emits the digest (`:439-446`), so on a failure the Captain loses that window's summary: counts, scan types and duty reasons for scans that produced no findings on this path.
  - That is acceptable because the next window's digest still arrives, and a re-buffer could repeat a persistent failure every window and double-count scans.
  - The INFO line is written only on success (`try/except/else`).
- **D4 (old tests).** `tests/test_ad1276_yeoman_digest_task_reports.py` is retired, not reworked. All 8 of its tests drive the deleted mechanism: they await the broadcast task through `_pending_dispatch_tasks`, check the AD-1276 `ERROR` line from `_report_digest_task_failure`, check cancellation of that task, check the no-loop inline broadcast, and check the "no intent_bus" warning.
  - Its one lasting property, that a digest delivery failure is reported and not lost silently, carries over as T3 (WARNING with traceback).
  - Its denial-shape pin (a policy denial is `[]`, not a raise) belongs to `IntentBus.broadcast`, which this slice no longer calls. That shape stays pinned by the bus's own suites: `tests/test_bf771_intent_authorization.py` (20 `raise_on_denial` hits), `test_bf790_denial_is_not_silence.py` (8) and `test_bf813_denial_consumers.py` (7).
  - The commit message names the retirement and this reason.

The commit message, the PR text and both tracker entries point to D1-D4; they do not restate them.

**Settled questions (a)-(f) from the request:**

| | Question | Answer |
|---|---|---|
| (a) | `title` / `detail`; may `detail` carry `suppressed_reasons` verbatim | D1: the title holds the count; the detail is the existing render; the reasons are duty-schedule codes, not sensitive, and are escaped on render |
| (b) | `agent_id` | D1: `self.id` resolves in the live registry; the card shows `yeoman`, department `bridge`. An id the registry does not hold shows `unknown` and `""` (`runtime.py:2643-2645`); T6 pins the resolved form |
| (c) | When `notify` raises | D3: drop with a WARNING and traceback, no re-buffer; consistent with `flush_now` clearing first |
| (d) | Order change | Before: `flush_now` returned while the broadcast task was still pending (`:500-506`). After: the notification is queued before `flush_now` returns. The callers of `flush_now` are `_flush_after_window` (`:427`, the only one in `src`) and tests. The tests that depended on the old order are the pending-task drain in `test_yeoman_agent.py:296-299` (edited, P-TST-3) and `_settle` in the retired AD-1276 file. `stop()` no longer has dispatch tasks to cancel (P-YEO-3) |
| (e) | `_flush_after_window`'s "buffer retained" warning | **Not truthful, then or now**: `flush_now` drains the buffer before building and emitting (`:439-446`), so a fault after the drain never retained it. Once `_emit_digest` cannot raise, only a fault in the lock or in `_build_digest` reaches that handler (by reading, neither is plausible: the entries are built internally). The text becomes "scans already drained for this digest are dropped" (P-YEO-4) |
| (f) | Docstrings and docs | Edited: the module docstring `:13-17` (P-YEO-1); `stop` `:187` (P-YEO-3); `_flush_after_window` `:423` (P-YEO-4); `_emit_digest` `:476` (P-YEO-6); the `config.py:3234-3236` comment (P-CFG-1). Grepped `docs/` (A5): only `config-reference.md:1163` and `config-facade-baseline.yaml:2903` name `yeoman_digest_window_seconds`. Neither describes the delivery, so neither changes. No roadmap or dormant-class row mentions the digest (A5). Named and not changed: the LLM-facing `_ROLE_RULES` line `yeoman.py:59-60` ("single Captain DM digest") and `config/standing_orders/yeoman.md:29` (the `daily_briefing` intent, a different path). Follow-up 2 |

## 4. Consumers

| Consumer | What it must accept | Evidence |
|---|---|---|
| `NotificationQueue.notify` (through `runtime.notify`) | keyword arguments `agent_id`, `agent_type`, `department`, `title`, `detail`, `notification_type`, `action_url`; returns the item | `runtime.py:2634-2654`; `notifications.py:72-95` |
| HXI notification panel | an item with a non-empty title, plain-text detail, `notification_type` `info`, `suggested_action` `None` | `BridgeNotifications.tsx:272-284`; state `runtime.py:2497-2498`, `:2619-2620`; ack `routers/system.py:544-555` |
| The NOTIFICATION event (the websocket push) | `{"notification", "notifications", "unread_count"}` from `_emit` | `notifications.py:177-183`; `runtime.py:1462` (`on_event=self._emit_event`) |
| Every `direct_message` subscriber (crew handlers indexed through the skill, and every subscriber with no intent list) | **nothing**: the Yeoman broadcasts no intent at all | `intent.py:1046-1055`; T1 and T6 |
| `_flush_after_window` | `flush_now` returning normally when delivery fails | D3; T3 |
| `stop()` | no pending dispatch set | P-YEO-3; `tests/test_issue1419_failed_start_rollback.py:939-955` |

## 5. Tests

**New file `tests/test_bf1059_yeoman_digest_notification.py`** (full code in section 6, P-NEW-1). The Yeoman is built with `object.__new__`, as `tests/test_yeoman_agent.py:69-91` builds it. T1-T5 use a recording runtime. T6 crosses the seam with the real `ProbOSRuntime.notify`, `_find_agent` and `_get_agent_department` bound to a stub, over a real `AgentRegistry`, `PoolGroupRegistry`, `NotificationQueue` (with an `on_event` recorder) and `IntentBus(SignalManager())`. This follows the binding in `tests/test_ad1214_decision_pre_clearance.py:1082-1092` and the bus in `tests/test_ad1053_actionable_notifications.py:36-51`.

The buffer used by T1-T3 is four entries:
1. `["inbox"]`;
2. `["calendar", "teams"]`, with `{"inbox": "recent_scan_throttle"}`;
3. a queued `[]`, with `{"teams": "quiet_hours_active"}`;
4. `["inbox"]`.

This gives scans 4, types 3, suppressed 2 and queued 1, four distinct numbers, so a swapped count is caught.

| Id | Test | Holds |
|---|---|---|
| T1 | `test_a_digest_is_one_notification_and_no_broadcast` | D1: exactly one `notify`, with `agent_id` `yeoman-001`, title `Yeo digest: 4 scan(s)`, the detail's four lines, `info`, an empty `action_url`; zero broadcasts after every other task has run; the buffer is empty |
| T2 | `test_the_info_line_carries_the_counts_and_no_scan_content` | D1/D3: exactly one INFO record on `probos.cognitive.yeoman` holding `scans=4 types=3 suppressed=2 queued=1`, and no scan type or reason text |
| T3 | `test_a_notify_failure_is_logged_once_and_does_not_propagate` | D3: `flush_now` returns the digest; one `notify` attempt; one WARNING `could not be queued` with `scan_count=4` and `exc_info`; no INFO line; the buffer is not refilled; zero broadcasts |
| T4 | `test_no_runtime_drops_the_digest_with_the_no_runtime_warning` | D2: one WARNING `has no runtime to deliver the digest` with `scan_count=1`; nothing raises; the buffer is not refilled |
| T5 | `test_a_runtime_without_notify_degrades_through_the_failure_warning` | D2/D3: a runtime with an intent bus and no `notify` gives D3's WARNING (an `AttributeError` is caught), no broadcast, and the buffer is not refilled |
| T6 | `test_a_scan_reaches_the_real_notification_queue_and_no_crew_member_hears_a_dm` | **The chain**: `initialize` on the real bus, then three `_handle_proactive_scan` calls with window 0, then the flush task, then real `ProbOSRuntime.notify`, then the real queue. One snapshot item: agent `yeoman-001`, type `yeoman`, department `bridge`, the exact title, the detail's count and `Active:` line, `info`, unacknowledged, `suggested_action` `None`; `unread_count` 1; exactly one NOTIFICATION event; a crew subscriber indexed for `direct_message` heard nothing after every other task has run |

**Edited in `tests/test_yeoman_agent.py`** (P-TST-1 to P-TST-4):
- `_FakeRuntime` gains a recording `notify`.
- `_make_yeo` drops `_pending_dispatch_tasks`.
- `test_multiple_scans_collapse_into_single_dm` is renamed `..._single_notification`, and asserts one notification and no broadcast.
- `test_flush_now_empties_buffer` asserts the notification without draining tasks.
- `test_flush_now_no_op_when_buffer_empty` and `test_fully_suppressed_scan_queued_not_emitted` also assert `notifications == []`.

The file keeps 25 test functions (by reading: 25 `def test_` matches, no `parametrize`).

**Edited in `tests/test_issue1419_failed_start_rollback.py`** (P-TST-5): `:950` `yeoman._pending_dispatch_tasks = set()` is deleted, because the attribute no longer exists. The test still builds the without-`__init__` shape its docstring names.

**Retired:** `tests/test_ad1276_yeoman_digest_task_reports.py` (P-DEL-1; D4).

**Focused command** (Builder, after the slice). It covers every touched test file plus every file that imports `probos.cognitive.yeoman` (A6):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1059_yeoman_digest_notification.py tests/test_yeoman_agent.py tests/test_issue1419_failed_start_rollback.py tests/test_ad845_yeo_chat_task_creation.py tests/test_ad870_yeo_delegation_threshold.py tests/test_ad911_yeoman_notebook.py tests/test_ad912_crew_notebook_generalization.py tests/test_bf599_yeo_web_research_delegation.py tests/test_ad1240_workspace_result_lifecycle.py tests/test_config.py -q -n 0
```

`tests/fixtures/failed_start_child.py` and `tests/fixtures/runtime_lifecycle.py` import `YeomanAgent` too. They are fixtures, run by `test_issue1419_failed_start_rollback.py` and the lifecycle suites, and they set no digest attribute (A6). `tests/test_ad911_yeoman_notebook.py`'s four `direct_message` hits (`:110`, `:120`, `:127`, `:135`) are observation dicts passed to the notebook hook, unrelated to the digest (read at `:107-113`).

## 6. Implementation

### Section 1: `src/probos/cognitive/yeoman.py`

**P-YEO-1** (`:13-17`, module docstring)

SEARCH:
```python
Proactive-scan results emitted by ``ProactiveScanAgent`` (probos.proactive)
are aggregated into a single Captain digest within
``yeoman_digest_window_seconds`` so the Bridge isn't flooded one DM per
finding. Quiet-hours and out-of-work-hours scans are queued and skipped
per the existing ``DutySchedule`` policy.
```
REPLACE:
```python
Proactive-scan results emitted by ``ProactiveScanAgent`` (probos.proactive)
are aggregated into a single Captain digest within
``yeoman_digest_window_seconds`` so the Bridge isn't flooded one entry per
finding. The digest is one entry in the Captain's notification queue
(AD-323, ``runtime.notify``; BF-1059); nothing is broadcast on the intent
bus. Quiet-hours and out-of-work-hours scans are queued and skipped
per the existing ``DutySchedule`` policy.
```

**P-YEO-2** (`:175-180`, `__init__`; the SEARCH holds main's em dash)

SEARCH:
```python
        # Aggregation buffer for proactive_scan results.
        self._scan_buffer: list[dict[str, Any]] = []
        self._buffer_lock = asyncio.Lock()
        self._flush_task: asyncio.Task[None] | None = None
        # Outbound DM dispatch tasks — kept to avoid fire-and-forget.
        self._pending_dispatch_tasks: set[asyncio.Task[None]] = set()
```
REPLACE:
```python
        # Aggregation buffer for proactive_scan results.
        self._scan_buffer: list[dict[str, Any]] = []
        self._buffer_lock = asyncio.Lock()
        self._flush_task: asyncio.Task[None] | None = None
```

**P-YEO-3** (`:186-197`, `stop`)

SEARCH:
```python
    async def stop(self) -> None:
        """Cancel flush task + dispatch tasks before the agent unwires."""
        if self._flush_task is not None and not self._flush_task.done():
            self._flush_task.cancel()
            try:
                await self._flush_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        for task in list(self._pending_dispatch_tasks):
            if not task.done():
                task.cancel()
        await super().stop()
```
REPLACE:
```python
    async def stop(self) -> None:
        """Cancel the digest flush task before the agent unwires.

        BF-1059: the digest is queued synchronously (``runtime.notify``), so
        no outbound dispatch task is left to cancel.
        """
        if self._flush_task is not None and not self._flush_task.done():
            self._flush_task.cancel()
            try:
                await self._flush_task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
        await super().stop()
```

**P-YEO-4** (`:422-435`, `_flush_after_window`)

SEARCH:
```python
    async def _flush_after_window(self) -> None:
        """Wait the digest window, then emit a single Captain DM."""
        try:
            if self._digest_window_seconds > 0:
                await asyncio.sleep(self._digest_window_seconds)
            await self.flush_now()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning(
                "AD-766: YeomanAgent digest flush failed; buffer retained "
                "for the next scan-triggered flush",
                exc_info=True,
            )
```
REPLACE:
```python
    async def _flush_after_window(self) -> None:
        """Wait the digest window, then queue one Captain notification."""
        try:
            if self._digest_window_seconds > 0:
                await asyncio.sleep(self._digest_window_seconds)
            await self.flush_now()
        except asyncio.CancelledError:
            raise
        except Exception:
            # BF-1059: _emit_digest handles its own delivery failure, so only a
            # fault in the lock or in _build_digest reaches here; flush_now has
            # drained the buffer before building, so those scans are not retried.
            logger.warning(
                "AD-766: YeomanAgent digest flush failed; scans already drained "
                "for this digest are dropped",
                exc_info=True,
            )
```

**P-YEO-5** (`:445-447`, `flush_now`)

SEARCH:
```python
        digest = self._build_digest(entries)
        await self._emit_digest(digest)
        return digest
```
REPLACE:
```python
        digest = self._build_digest(entries)
        self._emit_digest(digest)
        return digest
```

**P-YEO-6** (`:475-531`, `_emit_digest` and `_report_digest_task_failure`)

SEARCH:
```python
    async def _emit_digest(self, digest: dict[str, Any]) -> None:
        """Broadcast a single Captain direct_message with the digest payload."""
        runtime = self._runtime
        if runtime is None or not hasattr(runtime, "intent_bus"):
            logger.warning(
                "AD-766: YeomanAgent has no intent_bus to emit digest; "
                "scan_count=%d dropped",
                digest.get("scan_count", 0),
            )
            return
        dm = IntentMessage(
            intent="direct_message",
            params={
                "text": _render_digest_text(digest),
                "from": "yeoman",
                "to": "captain",
                "kind": "yeoman_digest",
                "digest": digest,
            },
        )
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            await runtime.intent_bus.broadcast(dm)
            return
        task = loop.create_task(
            runtime.intent_bus.broadcast(dm),
            name=f"yeoman-digest-emit-{self.id[:8]}",
        )
        self._pending_dispatch_tasks.add(task)
        task.add_done_callback(self._pending_dispatch_tasks.discard)
        task.add_done_callback(self._report_digest_task_failure)

    def _report_digest_task_failure(self, task: asyncio.Task) -> None:
        """AD-1276: retrieve the digest broadcast's exception rather than lose it.

        ``discard`` was the only done-callback, so nothing ever called
        ``task.exception()`` and ANY failure of this broadcast vanished --
        surfacing at best as an "exception was never retrieved" warning at
        garbage-collection time, detached from the code that caused it.

        Not the cause #1253 states. A policy denial is NOT one of these
        exceptions: ``broadcast``'s default denial shape is ``[]``, and this
        call does not opt into ``raise_on_denial``. The real defect is broader
        and simpler -- every exception from this task was silent.
        """
        if task.cancelled():
            return  # cancellation is lifecycle control, not a fault
        exc = task.exception()
        if exc is None:
            return
        logger.error(
            "AD-1276: the Yeoman digest broadcast failed with %s; the Captain "
            "will not receive this digest",
            type(exc).__name__,
            exc_info=exc,
        )
```
REPLACE:
```python
    def _emit_digest(self, digest: dict[str, Any]) -> None:
        """Queue the digest as one Captain notification (BF-1059; AD-323).

        Delivered through the public ``runtime.notify``, the queue the HXI
        notification panel reads (the Scout's digest uses the same queue).
        Nothing is broadcast: the AD-766 ``direct_message`` intent's ``to`` key
        was read by no one, and a broadcast reaches crew subscribers, not the
        Captain.

        Log-and-degrade: a failure to queue is logged with its traceback and the
        digest is dropped. ``flush_now`` drained the buffer before this call, so
        the scans are not re-buffered; the next window's digest carries new
        scans only. The INFO line carries counts only, never scan content.
        """
        scan_count = digest.get("scan_count", 0)
        runtime = self._runtime
        if runtime is None:
            logger.warning(
                "AD-766: YeomanAgent has no runtime to deliver the digest; "
                "scan_count=%d dropped",
                scan_count,
            )
            return
        try:
            runtime.notify(
                agent_id=self.id,
                title=f"Yeo digest: {scan_count} scan(s)",
                detail=_render_digest_text(digest),
                notification_type="info",
            )
        except Exception:
            logger.warning(
                "BF-1059: the Yeoman digest could not be queued for the Captain; "
                "scan_count=%d dropped",
                scan_count,
                exc_info=True,
            )
        else:
            logger.info(
                "BF-1059: Yeoman digest queued for the Captain "
                "(scans=%d types=%d suppressed=%d queued=%d)",
                scan_count,
                len(digest.get("scan_types") or []),
                len(digest.get("suppressed_reasons") or {}),
                digest.get("queued_count") or 0,
            )
```

Builder notes for Section 1:
- `asyncio`, `time` and `IntentMessage` stay imported. `asyncio` is still used by `Lock`, `Task`, `sleep`, `get_running_loop` and `CancelledError`. `IntentMessage` is still used by `_handle_proactive_scan`'s annotation (`:362`). Leftovers are checked under Acceptance 5.
- The new `except Exception:` carries no `noqa` directive. Ruff reports an unused one (RUF100) because BLE001 does not fire on a handler that logs with `exc_info=True` (the build-time Revision, item 1); the `# noqa: BLE001` of `stop()` (`:196` on main `:192`) stays, because that handler does not log.
- Do not add a `hasattr(runtime, "notify")` guard (D2).

### Section 2: `src/probos/config.py`

**P-CFG-1** (`:3234-3236`, comment only)

SEARCH:
```python
    # AD-766: YeomanAgent proactive-scan digest aggregation window. Multiple
    # proactive_scan emissions arriving within this window are collapsed into
    # a single Captain DM digest. Set <= 0 to flush each scan immediately.
```
REPLACE:
```python
    # AD-766: YeomanAgent proactive-scan digest aggregation window. Multiple
    # proactive_scan emissions arriving within this window are collapsed into
    # one Captain notification (AD-323 queue; BF-1059). Set <= 0 to flush each
    # scan immediately.
```

### Section 3: `tests/test_yeoman_agent.py`

**P-TST-1** (`:56-58`)

SEARCH:
```python
class _FakeRuntime:
    def __init__(self) -> None:
        self.intent_bus = _FakeIntentBus()
```
REPLACE:
```python
class _FakeRuntime:
    def __init__(self) -> None:
        self.intent_bus = _FakeIntentBus()
        # BF-1059: the digest goes to the Captain's notification queue.
        self.notifications: list[dict[str, Any]] = []

    def notify(
        self,
        agent_id: str,
        title: str,
        detail: str = "",
        notification_type: str = "info",
        action_url: str = "",
    ) -> None:
        self.notifications.append({
            "agent_id": agent_id,
            "title": title,
            "detail": detail,
            "notification_type": notification_type,
            "action_url": action_url,
        })
```

**P-TST-2** (`:88-91`)

SEARCH:
```python
    agent._flush_task = None
    agent._pending_dispatch_tasks = set()
    YeomanAgent._live_instance_count += 1
    return agent
```
REPLACE:
```python
    agent._flush_task = None
    YeomanAgent._live_instance_count += 1
    return agent
```

**P-TST-3** (`:256-307`)

SEARCH:
```python
    async def test_multiple_scans_collapse_into_single_dm(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        await yeo.initialize(
            captain_card=None, duty_schedule=None,
            digest_window_seconds=0.0,  # Flush immediately on schedule.
        )
        for scan_types in (["inbox"], ["calendar"], ["teams"]):
            await yeo._handle_proactive_scan(IntentMessage(
                intent="proactive_scan",
                params={"scan_types": scan_types, "suppressed_reasons": {}},
            ))
        # The first scan started the flush task; wait for it.
        if yeo._flush_task:
            await yeo._flush_task

        # All three scans MUST collapse into a single Captain DM digest.
        assert len(runtime.intent_bus.broadcasts) == 1
        dm = runtime.intent_bus.broadcasts[0]
        assert dm.intent == "direct_message"
        assert dm.params["from"] == "yeoman"
        assert dm.params["to"] == "captain"
        assert dm.params["kind"] == "yeoman_digest"
        digest = dm.params["digest"]
        assert digest["scan_count"] == 3
        # Order preserved, no duplicates.
        assert digest["scan_types"] == ["inbox", "calendar", "teams"]

    @pytest.mark.asyncio
    async def test_flush_now_empties_buffer(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        await yeo.initialize(captain_card=None, duty_schedule=None)
        yeo._scan_buffer.append({
            "ts": 0.0, "scan_types": ["inbox"],
            "suppressed_reasons": {}, "queued": False,
        })
        digest = await yeo.flush_now()
        assert digest is not None
        assert yeo._scan_buffer == []
        # flush_now sometimes uses create_task for the dispatch — drain it.
        for task in list(yeo._pending_dispatch_tasks):
            await task
        assert len(runtime.intent_bus.broadcasts) == 1

    @pytest.mark.asyncio
    async def test_flush_now_no_op_when_buffer_empty(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        result = await yeo.flush_now()
        assert result is None
        assert runtime.intent_bus.broadcasts == []
```
REPLACE:
```python
    async def test_multiple_scans_collapse_into_single_notification(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        await yeo.initialize(
            captain_card=None, duty_schedule=None,
            digest_window_seconds=0.0,  # Flush immediately on schedule.
        )
        for scan_types in (["inbox"], ["calendar"], ["teams"]):
            await yeo._handle_proactive_scan(IntentMessage(
                intent="proactive_scan",
                params={"scan_types": scan_types, "suppressed_reasons": {}},
            ))
        # The first scan started the flush task; wait for it.
        if yeo._flush_task:
            await yeo._flush_task

        # BF-1059: all three scans collapse into ONE Captain notification, and
        # nothing is broadcast on the intent bus.
        assert runtime.intent_bus.broadcasts == []
        assert len(runtime.notifications) == 1
        note = runtime.notifications[0]
        assert note["agent_id"] == "yeoman-001"
        assert note["title"] == "Yeo digest: 3 scan(s)"
        assert note["notification_type"] == "info"
        assert "3 scan(s) in window." in note["detail"]
        # Order preserved, no duplicates.
        assert "Active: inbox, calendar, teams" in note["detail"]

    @pytest.mark.asyncio
    async def test_flush_now_empties_buffer(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        await yeo.initialize(captain_card=None, duty_schedule=None)
        yeo._scan_buffer.append({
            "ts": 0.0, "scan_types": ["inbox"],
            "suppressed_reasons": {}, "queued": False,
        })
        digest = await yeo.flush_now()
        assert digest is not None
        assert yeo._scan_buffer == []
        # BF-1059: the notification is queued before flush_now returns.
        assert len(runtime.notifications) == 1
        assert runtime.intent_bus.broadcasts == []

    @pytest.mark.asyncio
    async def test_flush_now_no_op_when_buffer_empty(self) -> None:
        runtime = _FakeRuntime()
        yeo = _make_yeo(runtime=runtime)
        result = await yeo.flush_now()
        assert result is None
        assert runtime.intent_bus.broadcasts == []
        assert runtime.notifications == []
```

(The SEARCH holds main's em dash in the `# flush_now sometimes uses create_task for the dispatch` comment at `:296`. The REPLACE has none.)

**P-TST-4** (`:350-352`)

SEARCH:
```python
        # ... but no flush task scheduled, so no Captain DM emitted.
        assert yeo._flush_task is None
        assert runtime.intent_bus.broadcasts == []
```
REPLACE:
```python
        # ... but no flush task scheduled, so no Captain notification queued.
        assert yeo._flush_task is None
        assert runtime.intent_bus.broadcasts == []
        assert runtime.notifications == []
```

### Section 4: `tests/test_issue1419_failed_start_rollback.py`

**P-TST-5** (`:948-951`)

SEARCH:
```python
    yeoman = object.__new__(YeomanAgent)
    yeoman._flush_task = None
    yeoman._pending_dispatch_tasks = set()
    YeomanAgent._live_instance_count += 1
```
REPLACE:
```python
    yeoman = object.__new__(YeomanAgent)
    yeoman._flush_task = None
    YeomanAgent._live_instance_count += 1
```

### Section 5: `tests/test_ad1276_yeoman_digest_task_reports.py` (delete file) (P-DEL-1)

Delete the file with `git rm tests/test_ad1276_yeoman_digest_task_reports.py`. The reason is D4; the commit message states it. If the oracle cannot apply a delete, apply this one by hand after the blocks.

### Section 6: `tests/test_bf1059_yeoman_digest_notification.py` (new file, full) (P-NEW-1)

```python
"""BF-1059 (#2116 O1): the Yeoman's digest reaches the Captain's notification queue.

Contract: prompts/bf-1059-yeoman-digest-captain-notification.md (D1-D4). The digest
is one ``runtime.notify`` call (AD-323) and no intent is broadcast. T1-T5 use a
recording runtime. T6 crosses the seam: the real ``ProbOSRuntime.notify``,
``_find_agent`` and ``_get_agent_department`` bound to a stub over a real
AgentRegistry, PoolGroupRegistry, NotificationQueue and IntentBus, as
tests/test_ad1214_decision_pre_clearance.py binds ``notify``.
"""

from __future__ import annotations

import asyncio
import functools
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.yeoman import YeomanAgent
from probos.events import EventType
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.notifications import NotificationQueue
from probos.runtime import ProbOSRuntime
from probos.substrate.pool_group import PoolGroup, PoolGroupRegistry
from probos.substrate.registry import AgentRegistry
from probos.types import IntentMessage, IntentResult

_LOGGER = "probos.cognitive.yeoman"


@pytest.fixture(autouse=True)
def _reset_yeoman_singleton() -> Any:
    YeomanAgent._live_instance_count = 0
    yield
    YeomanAgent._live_instance_count = 0


class _RecordingBus:
    """Records every broadcast; after BF-1059 the Yeoman sends none."""

    def __init__(self) -> None:
        self.broadcasts: list[IntentMessage] = []

    async def broadcast(self, intent: IntentMessage, *_a: Any, **_kw: Any) -> list[Any]:
        self.broadcasts.append(intent)
        return []


class _RecordingRuntime:
    def __init__(self, *, raises: BaseException | None = None) -> None:
        self.intent_bus = _RecordingBus()
        self.notifications: list[dict[str, Any]] = []
        self._raises = raises

    def notify(
        self,
        agent_id: str,
        title: str,
        detail: str = "",
        notification_type: str = "info",
        action_url: str = "",
    ) -> None:
        self.notifications.append({
            "agent_id": agent_id,
            "title": title,
            "detail": detail,
            "notification_type": notification_type,
            "action_url": action_url,
        })
        if self._raises is not None:
            raise self._raises


def _make_yeo(runtime: Any) -> YeomanAgent:
    """The shape tests/test_yeoman_agent.py builds, without the CognitiveAgent chain."""
    agent = object.__new__(YeomanAgent)
    agent.id = "yeoman-001"
    agent.callsign = "Yeo"
    agent.agent_type = "yeoman"
    agent.pool = "yeoman"
    agent._runtime = runtime
    agent._captain_card = None
    agent._duty_schedule = None
    agent._proactive_sub_id = ""
    agent._digest_window_seconds = 0.0
    agent._scan_buffer = []
    agent._buffer_lock = asyncio.Lock()
    agent._flush_task = None
    YeomanAgent._live_instance_count += 1
    return agent


def _entry(scan_types: list[str], suppressed: dict[str, str] | None = None, *, queued: bool = False) -> dict[str, Any]:
    return {"ts": 0.0, "scan_types": scan_types, "suppressed_reasons": dict(suppressed or {}), "queued": queued}


def _four_scans() -> list[dict[str, Any]]:
    """scans 4, types 3, suppressed 2, queued 1: four distinct counts."""
    return [
        _entry(["inbox"]),
        _entry(["calendar", "teams"], {"inbox": "recent_scan_throttle"}),
        _entry([], {"teams": "quiet_hours_active"}, queued=True),
        _entry(["inbox"]),
    ]


async def _settle() -> None:
    """Run every other task on this loop to completion (at most 2 s), so a
    broadcast scheduled as a task would be seen before the assertion."""
    others = {task for task in asyncio.all_tasks() if task is not asyncio.current_task()}
    if others:
        await asyncio.wait(others, timeout=2.0)


async def test_a_digest_is_one_notification_and_no_broadcast() -> None:
    runtime = _RecordingRuntime()
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    digest = await yeo.flush_now()
    await _settle()

    assert digest is not None and digest["scan_count"] == 4
    assert runtime.intent_bus.broadcasts == []
    assert len(runtime.notifications) == 1
    note = runtime.notifications[0]
    assert note["agent_id"] == "yeoman-001"
    assert note["title"] == "Yeo digest: 4 scan(s)"
    assert note["notification_type"] == "info"
    assert note["action_url"] == ""
    lines = note["detail"].split("\n")
    assert lines[0].endswith("4 scan(s) in window.")
    assert lines[1:] == [
        "  Active: inbox, calendar, teams",
        "  Suppressed: inbox=recent_scan_throttle, teams=quiet_hours_active",
        "  Queued (policy): 1",
    ]
    assert yeo._scan_buffer == []


async def test_the_info_line_carries_the_counts_and_no_scan_content(caplog: pytest.LogCaptureFixture) -> None:
    runtime = _RecordingRuntime()
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    with caplog.at_level(logging.INFO, logger=_LOGGER):
        await yeo.flush_now()

    infos = [r for r in caplog.records if r.name == _LOGGER and r.levelno == logging.INFO]
    assert len(infos) == 1, [r.getMessage() for r in infos]
    message = infos[0].getMessage()
    assert "scans=4 types=3 suppressed=2 queued=1" in message
    for content in ("inbox", "calendar", "teams", "quiet_hours_active", "recent_scan_throttle"):
        assert content not in message


async def test_a_notify_failure_is_logged_once_and_does_not_propagate(caplog: pytest.LogCaptureFixture) -> None:
    runtime = _RecordingRuntime(raises=RuntimeError("queue down"))
    yeo = _make_yeo(runtime)
    yeo._scan_buffer.extend(_four_scans())

    with caplog.at_level(logging.INFO, logger=_LOGGER):
        digest = await yeo.flush_now()
    await _settle()

    assert digest is not None
    assert len(runtime.notifications) == 1  # one attempt, no retry
    warnings = [
        r for r in caplog.records
        if r.levelno == logging.WARNING and "could not be queued" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "scan_count=4" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None
    assert not [r for r in caplog.records if r.levelno == logging.INFO and r.name == _LOGGER]
    assert yeo._scan_buffer == []  # D3: not re-buffered
    assert runtime.intent_bus.broadcasts == []


async def test_no_runtime_drops_the_digest_with_the_no_runtime_warning(caplog: pytest.LogCaptureFixture) -> None:
    yeo = _make_yeo(None)
    yeo._scan_buffer.append(_entry(["inbox"]))

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        digest = await yeo.flush_now()

    assert digest is not None
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "has no runtime to deliver the digest" in warnings[0]
    assert "scan_count=1" in warnings[0]
    assert yeo._scan_buffer == []  # D3: not re-buffered


async def test_a_runtime_without_notify_degrades_through_the_failure_warning(caplog: pytest.LogCaptureFixture) -> None:
    bus = _RecordingBus()
    yeo = _make_yeo(SimpleNamespace(intent_bus=bus))
    yeo._scan_buffer.append(_entry(["inbox"]))

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        digest = await yeo.flush_now()
    await _settle()

    assert digest is not None
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "could not be queued" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None and warnings[0].exc_info[0] is AttributeError
    assert bus.broadcasts == []
    assert yeo._scan_buffer == []  # D3: not re-buffered


async def test_a_scan_reaches_the_real_notification_queue_and_no_crew_member_hears_a_dm() -> None:
    registry = AgentRegistry()
    pool_groups = PoolGroupRegistry()
    pool_groups.register(PoolGroup(
        name="bridge", display_name="Bridge", pool_names={"counselor", "yeoman"}, exclude_from_scaler=True,
    ))
    events: list[tuple[str, dict[str, Any]]] = []
    queue = NotificationQueue(on_event=lambda event_type, data: events.append((event_type, data)))
    bus = IntentBus(SignalManager())
    heard: list[IntentMessage] = []

    async def _crew_member(intent: IntentMessage) -> IntentResult:
        heard.append(intent)
        return IntentResult(intent_id=intent.id, agent_id="crew-1", success=True, confidence=1.0)

    bus.subscribe("crew-1", _crew_member, intent_names=["direct_message"])
    runtime = SimpleNamespace(
        intent_bus=bus, registry=registry, pool_groups=pool_groups, notification_queue=queue,
    )
    runtime._find_agent = functools.partial(ProbOSRuntime._find_agent, runtime)
    runtime._get_agent_department = functools.partial(ProbOSRuntime._get_agent_department, runtime)
    runtime.notify = functools.partial(ProbOSRuntime.notify, runtime)

    yeo = _make_yeo(runtime)
    await registry.register(yeo)
    await yeo.initialize(captain_card=None, duty_schedule=None, digest_window_seconds=0.0)
    for scan_types in (["inbox"], ["calendar"], ["inbox", "teams"]):
        await yeo._handle_proactive_scan(IntentMessage(
            intent="proactive_scan", params={"scan_types": scan_types, "suppressed_reasons": {}},
        ))
    assert yeo._flush_task is not None
    await yeo._flush_task
    await _settle()

    snapshot = queue.snapshot()
    assert len(snapshot) == 1
    item = snapshot[0]
    assert item["agent_id"] == "yeoman-001"
    assert item["agent_type"] == "yeoman"
    assert item["department"] == "bridge"
    assert item["title"] == "Yeo digest: 3 scan(s)"
    assert "3 scan(s) in window." in item["detail"]
    assert "Active: inbox, calendar, teams" in item["detail"]
    assert item["notification_type"] == "info"
    assert item["acknowledged"] is False
    assert item["suggested_action"] is None
    assert queue.unread_count() == 1
    assert [event_type for event_type, _ in events] == [EventType.NOTIFICATION]
    assert events[0][1]["unread_count"] == 1
    assert [intent for intent in heard if intent.intent == "direct_message"] == []
```

Builder notes for Section 6:
- Keep the four-entry buffer's four distinct counts: M9 depends on them.
- Keep `_settle()` before every `broadcasts == []` or `heard` assertion: M1 restores the broadcast as a task, which runs only after the test yields.
- T6's crew subscriber is indexed for `direct_message`, as `test_ad1053_actionable_notifications.py:50` indexes its own. By reading, not run: a bare `IntentBus(SignalManager())` admits a `direct_message` fan-out to it. M1 being killed by T6 confirms that; if M1 survives T6 alone, report it rather than weakening the assertion.
- `asyncio.wait` takes a set of tasks; when there are none, `_settle` returns at once.

## 7. Mutation table (to execute; not run)

Anchors are on the post-change `yeoman.py`. The campaign runs the focused command's files. Each mutant is applied alone. T-ids are in the new file; Y-tests are in `tests/test_yeoman_agent.py`.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | In `_emit_digest`'s `else:` branch, after the `logger.info(...)`, restore the AD-766 task broadcast: `asyncio.get_running_loop().create_task(runtime.intent_bus.broadcast(IntentMessage(intent="direct_message", params={"text": _render_digest_text(digest), "from": "yeoman", "to": "captain", "kind": "yeoman_digest", "digest": digest})))` | T1 (`broadcasts == []` after `_settle`), T6 (`heard`), Y collapse test |
| M2 | Restore main's `_emit_digest` body wholesale (broadcast only, no `notify`), as an `async def`, with `flush_now` awaiting it | T1, T2, T3, T4, T5, T6, Y collapse and empties tests |
| M3 | Delete the `logger.info(...)` call (leave `else: pass`) | T2 |
| M4 | Remove the `try/except/else`: call `runtime.notify(...)` bare, then `logger.info(...)` | T3 (`RuntimeError` propagates), T5 (`AttributeError`) |
| M5 | `title=f"Yeo digest: {scan_count} scan(s)"` -> `title=""` | T1, T6, Y collapse test |
| M6 | `detail=_render_digest_text(digest)` -> `detail=""` | T1, T6, Y collapse test |
| M7 | `detail=_render_digest_text(digest)` -> `detail="Yeo digest"` (no counts) | T1, T6, Y collapse test |
| M8 | Move the `logger.info(...)` out of `else:` to after the `try` statement (logged on failure too) | T3 (no INFO line) |
| M9 | Swap the INFO arguments `len(digest.get("scan_types") or [])` and `len(digest.get("suppressed_reasons") or {})` | T2 (`types=3 suppressed=2`) |
| M10 | Add `_render_digest_text(digest)` to the INFO line: the format `"... queued=%d)"` -> `"... queued=%d) %s"` plus the argument | T2 (scan content) |
| M11 | `agent_id=self.id` -> `agent_id=self.callsign` | T1, T6 (type `unknown`, department `""`), Y collapse test |
| M12 | `notification_type="info"` -> `notification_type="action_required"` | T1, T6, Y collapse test |
| M13 | Delete the `if runtime is None:` block (its warning and `return`) | T4 (D3's warning instead of "has no runtime") |
| M14 | `        except Exception:` (the handler after the `notify` call, followed by the `BF-1059: the Yeoman digest could not be queued` warning) -> `        except RuntimeError:` | T5 (`AttributeError` propagates) |
| M15 | Add `raise` as the last line of the `except` block | T3, T5 |
| M16 | Remove `exc_info=True,` from the failure warning | T3, T5 |
| M17 | In `flush_now`, after `self._emit_digest(digest)`, re-buffer when delivery cannot happen: add `if getattr(self._runtime, "notify", None) is None: self._scan_buffer.extend(entries)` | T4, T5 (`_scan_buffer == []`) |

**Equivalent mutants:**
- **E1:** omitting `notification_type="info"`. The default of both `runtime.notify` and `NotificationQueue.notify` is `"info"` (`runtime.py:2639`, `notifications.py:79`).

**Survivors by design (text only):**
- **SV1:** docstrings and comments, and the warning text in `_flush_after_window` (P-YEO-4). That handler is reached only by a fault in the buffer lock or in `_build_digest` (injected-only: the entries are built inside the class), not by `_emit_digest`, which catches its own failure; the path is untested (gap G5).
- **SV2:** the deletions in P-YEO-2, P-YEO-3 and P-TST-5. They remove dead state, and no behaviour depends on them.

**Totals:** 17 mutants to kill (M1-M17); 1 equivalent (E1); 2 text-only survivors (SV1, SV2).

**Input matrix:**

| Dimension | Cells and tests |
|---|---|
| Delivery outcome | queued: T1, T2, T6; `notify` raises: T3; no `notify`: T5; no runtime: T4 |
| Trigger | `flush_now` direct: T1-T5; scan, then window-0 flush task: T6, Y collapse test |
| Digest contents | types, reasons and queued all present: T1, T2, T3; types only: T6; one entry: T4, T5; empty buffer: Y no-op test (no call) |
| Registry | Yeoman registered: T6 (`yeoman`, `bridge`); not consulted: T1-T5 (recording runtime) |
| Listeners | a `direct_message` crew subscriber: T6; the recording bus: T1, T3, T5 |

**Gaps (named, not covered):**
- **G1. The running vessel.** No `proactive_scan` producer runs (A4, #1324), so no digest fires live. The change is proven on the seam only.
- **G2. The HXI rendering.** No React test is added. The panel's title, its 120-character cut and its newline collapse are by reading (`BridgeNotifications.tsx:272-279`).
- **G3. The `runtime._emit_event` to websocket hop.** T6 records the queue's `on_event`. The runtime's `_emit_event` (`runtime.py:1969`) is not run.
- **G4. Unread growth.** Each window adds one unread item, and only acknowledged items are pruned (`notifications.py:192-196`). No bound is tested or claimed (follow-up 1).
- **G5. `_flush_after_window`'s exception branch.** A fault in the buffer lock or in `_build_digest` reaches it (a review probe reached it both ways: with a failing `_build_digest` the drained buffer stays empty; with a failing lock the entry stays buffered); `_emit_digest` itself no longer raises. It is not tested.
- **G6. Restart.** `NotificationQueue` lives in memory (`notifications.py:67-70`), so a restart clears queued digests. This is AD-323's existing behaviour.

## 8. What This Does NOT Change

- `runtime.notify`, `NotificationQueue`, `routers/system.py`, `BridgeNotifications.tsx`, `events.py`.
- `_handle_proactive_scan`, `_schedule_flush`, `_build_digest`, `_render_digest_text`, the quiet-hours queueing, `initialize`'s subscription, and the digest window config field (only its comment changes).
- The LLM-facing `_ROLE_RULES` text (`yeoman.py:59-60`) and `config/standing_orders/yeoman.md:29` (follow-up 2).
- The AD-752 cron feed (goes on #2143), wiring `ProactiveScanAgent` (#1324), decomposer intent validation (`agents/operations/scheduler.py:39-43` sends the text `proactive_scan <type>`, not the intent).
- `tests/fixtures/file_durations.json:280`. It keeps the retired file's entry until the next `scripts/gen_file_durations.py` run. `assign_files` looks up only collected files (`scripts/ci_shards.py:232-233`), and no test compares the keys with the disk (A8).
- `docs/development/architecture-baseline.yaml`: no row changes (Acceptance 6).

## 9. Acceptance Criteria

1. `git diff` of the commit touches only these:
   - under `src/`: P-YEO-1 to P-YEO-6 and P-CFG-1;
   - under `tests/`: P-TST-1 to P-TST-5, the delete P-DEL-1 and the new file P-NEW-1.
2. The focused command (section 5) passes at `-n 0`. The 6 new test functions (6 collected) are present and none is skipped. `tests/test_yeoman_agent.py` collects 25.
3. Red-first: the new file against main's `src/`.
   - Expected: **6 failed, 0 passed** (by reading, not run).
   - Why each fails on main:
     - T1, T2 and T6: main makes no `notify` call and logs no INFO line.
     - T3: main logs no warning, because it never calls `notify`.
     - T4: main's warning reads "no intent_bus".
     - T5: main broadcasts and logs nothing.
   - Quote T6's failure.
4. Ruff is a delta against main `b5cfc9a7`, not a "clean" claim.
   - Run `uvx ruff check --no-cache --output-format concise` on `yeoman.py`, `config.py`, `tests/test_yeoman_agent.py` and `tests/test_issue1419_failed_start_rollback.py`, at the base and at the head.
   - Pass condition: the same rules at the same or lower counts per rule, and no rule that is new. Compare by rule and message, not line number.
   - On the new test file: 0 diagnostics.
   - Measured by the orchestrator (build-time Revision, item 1): main reports 36 diagnostics on the four files (F401 3, I001 3, ISC004 4, PIE807 4, PLW1510 1, RUF012 2, RUF059 1, S110 1, SIM117 6, TRY004 1, UP037 10) and the head 36, the same rules at the same counts, because P-YEO-6's new `except Exception:` carries no `noqa` directive (the draft's `# noqa: BLE001` was reported as RUF100).
5. Leftovers. Run `uvx pyflakes` on the same four files at the base and at the head.
   - The head must report nothing the base does not.
   - The leftovers this change creates are deleted by the blocks themselves: the `_pending_dispatch_tasks` attribute and its loop, `_report_digest_task_failure`, and the dead fixture lines in P-TST-2 and P-TST-5.
   - No import becomes unused (Builder note, section 6).
   - Dead code this change did not create is named and kept: `NotificationQueue`'s docstring calls it "Persistent" though it is in memory (`notifications.py:65`, follow-up 5). Delete nothing else.
6. Architecture. `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`, at the base and at the head.
   - `YeomanAgent` (`yeoman.py:128-531`) has 12 direct methods and spans 404 lines on main. After the change it has 11 methods and about 390 lines (by reading), under `SRP_MAX_DIRECT_METHODS = 15` and `SRP_MAX_BODY_LINES = 500` (`check_architecture_principles.py:187-188`).
   - The removed `task = loop.create_task(...)` is an assignment, not a bare expression statement. `unowned-task` counts only calls whose `id()` is in `bare_call_ids` (`:652-655`, `:676`), so that call was never a finding.
   - So `unowned-task` stays 13 and no baseline row exists for it. A Grep for `yeoman` in `architecture-baseline.yaml` gives 0 hits, so no baseline edit is needed.
   - Only the report-only `broad_create_task_calls` field (`:661-662`, `:1071`) drops by 1. It is not gated, and it is not in the baseline (a Grep for `broad_create` there gives 0).
7. The mutation table is executed: M1-M17 are killed by the named tests; E1 is equivalent; SV1-SV2 are text-only.
8. PROGRESS.md and DECISIONS.md carry the entries in section 14, and `scripts/gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, main `b5cfc9a7b5f90545039500c6a2be6a2e44bcf270`)

```
Read src/probos/cognitive/yeoman.py
  13-17: module docstring ("aggregated into a single Captain digest ... flooded one DM per finding")
  22: import asyncio; 24: import time; 28-33: from probos.types import (HandlerLatencyClass, IntentDescriptor, IntentMessage, IntentResult)
  59-60: _ROLE_RULES "- Triage proactive scan results into a single Captain DM digest; do not flood the bridge."
  128-129: class YeomanAgent(CognitiveAgent)
  direct methods (Grep '^    (async )?def '): __init__ 152, stop 186, _release_singleton_slot 200, initialize 217,
    _conversational_task_protocol 299, _handle_proactive_scan 361, _schedule_flush 407, _flush_after_window 422,
    flush_now 437, _build_digest 449, _emit_digest 475, _report_digest_task_failure 508  (12; class ends 531)
  175-180: _scan_buffer / _buffer_lock / _flush_task / "# Outbound DM dispatch tasks — kept ..." / _pending_dispatch_tasks
  186-197: stop(): cancels _flush_task; loops _pending_dispatch_tasks; super().stop()
  255-270: initialize subscribes self._handle_proactive_scan to intent_names=["proactive_scan"] (DETERMINISTIC)
  362: async def _handle_proactive_scan(self, intent: IntentMessage, ...)
  422-435: _flush_after_window; warning "digest flush failed; buffer retained for the next scan-triggered flush"
  437-447: flush_now: lock; entries = list(buffer); buffer.clear(); digest = _build_digest; await _emit_digest; return digest
  449-473: _build_digest -> source, window_start, window_end, scan_count, scan_types, suppressed_reasons, queued_count
  475-506: _emit_digest: guard hasattr(runtime, "intent_bus"); IntentMessage(direct_message, to captain, kind yeoman_digest);
           no-loop inline broadcast; else loop.create_task(..., name="yeoman-digest-emit-...") + 2 done-callbacks
  508-531: _report_digest_task_failure (AD-1276)
  572-589: _render_digest_text: "Yeo digest — N scan(s) in window." / "  Active: ..." / "  Suppressed: k=v, ..." / "  Queued (policy): N"
Read src/probos/runtime.py
  1462: self.notification_queue = NotificationQueue(on_event=self._emit_event)
  2497-2498, 2619-2620: "notifications": ... snapshot / "unread_count": ...unread_count()
  2634-2654: def notify(self, agent_id, title, detail="", notification_type="info", action_url=""): _find_agent; agent_type or "unknown"; department via _get_agent_department; notification_queue.notify(...)
  2656-2666: _find_agent -> registry.get; _get_agent_department -> pool_groups.get_group_for_pool(agent.pool) or ""
Read src/probos/notifications.py
  22-61: AgentNotification fields incl. suggested_action None, acknowledged False; to_dict
  64-70: class NotificationQueue ("Persistent notification queue"); in-memory dict
  72-95: notify(...) -> AgentNotification; _emit(EventType.NOTIFICATION, n)
  167-183: snapshot (newest first); unread_count; _emit payload {notification, notifications, unread_count}
  192-196: _prune_acknowledged prunes acknowledged only
Read src/probos/cognitive/scout.py:300-317 — notification_queue.notify(agent_id=agent.id, agent_type="scout", department="science", title=..., detail=..., notification_type="info", action_url=f.url)
Read src/probos/routers/system.py:544-555 — POST /notifications/{id}/ack and /notifications/ack-all
Read ui/src/components/bridge/BridgeNotifications.tsx:266-284 — title; detail shown whole if <=120 chars else slice(0,120)+'…'; agent_type
Grep 'yeoman' src/probos/startup: agent_fleet.py:198-200 generate_pool_ids("yeoman","yeoman",1) / create pool; :208 runtime.registry.get_by_pool("yeoman")
Read src/probos/startup/fleet_organization.py:217-224 — PoolGroup(name="bridge", display_name="Bridge", pool_names={"counselor","yeoman"}, exclude_from_scaler=True, startup_phase=1)
Read src/probos/substrate/pool_group.py:17-55 — PoolGroup fields; PoolGroupRegistry.register; get_group_for_pool
Read src/probos/substrate/registry.py:24-62 — AgentRegistry(); async register(agent); get(agent_id)
Read src/probos/mesh/intent.py:236-243 (IntentBus(signal_manager, ...)); 466-480 (subscribe indexes intent_names); 1042-1055 (candidates: indexed + unindexed subscribers)
Read src/probos/agent_onboarding.py:219-246 — subscribe(agent.id, agent.handle_intent, intent_names=descriptors + cognitive-skill intents)
Grep config: config/skills/self-image-awareness/SKILL.md:13 probos-intents: "direct_message,ward_room_notification,proactive_think"
Grep cognitive_agent.py: 821 is_dm = ... or intent.intent == "direct_message"; 10919 if intent_name == "direct_message":
Read src/probos/proactive.py:548-589 — ProactiveScanAgent.perceive builds IntentMessage(intent="proactive_scan", params scan_types/suppressed_reasons); 569 policy_unavailable
Grep src/probos/duty_schedule.py:111-126 — reason_code returns allowed / outside_work_hours / quiet_hours_active / recent_scan_throttle
Read src/probos/config.py:3234-3237 — the comment and yeoman_digest_window_seconds: float = 60.0
Read scripts/check_architecture_principles.py
  187-188 SRP_MAX_BODY_LINES = 500 / SRP_MAX_DIRECT_METHODS = 15; 558-569 methods = direct FunctionDef/AsyncFunctionDef
  652-655 bare_call_ids from ast.Expr; 661-662 broad_create_task += 1; 676 unowned-task only if id(node) in bare_call_ids
  1065-1071 gating counts; broad_create_task_calls report field; 1268 prints name=current
Grep 'yeoman' docs/development/architecture-baseline.yaml -> 0; Grep 'broad_create' there -> 0
Read tests/test_yeoman_agent.py:36-91 (_FakeIntentBus, _FakeRuntime, _make_yeo with _pending_dispatch_tasks at :89), 254-307, 325-352
Read tests/test_ad1276_yeoman_digest_task_reports.py:1-179 — 8 tests, all on the broadcast task / _pending_dispatch_tasks / AD-1276 log
Read tests/test_issue1419_failed_start_rollback.py:939-955 — object.__new__(YeomanAgent); :950 _pending_dispatch_tasks = set()
Read tests/test_ad1214_decision_pre_clearance.py:1082-1092 — functools.partial(ProbOSRuntime.notify, stub)
Read tests/test_ad1053_actionable_notifications.py:36-51 — IntentBus(SignalManager()); subscribe(..., intent_names=["direct_message"])
Grep pyproject.toml:181 asyncio_mode = "auto"
git ls-files --eol: i/lf w/crlf for yeoman.py, config.py, test_yeoman_agent.py, test_ad1276_..., PROGRESS.md, DECISIONS.md
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py -> CEILING AD-1431 (GitHub issue titles), NEXT AD-1432
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: nothing in src reads an intent's "to" param
   RUN:   Grep 'params\.get\(\s*["']to["']|params\[\s*["']to["']\s*\]' src/probos
   FOUND: 0
   HOLDS: yes

A2 CLAIM: nothing consumes kind "yeoman_digest"
   RUN:   Grep 'yeoman_digest' src  ;  Grep 'yeoman_digest|Yeo digest' ui/src
   FOUND: src: config.py:3237, agent_fleet.py:233 (the window field), yeoman.py:15 (docstring), yeoman.py:491 (the producer); ui/src: 0
   HOLDS: yes

A3 CLAIM: nothing reads the broadcast's "digest" payload
   RUN:   Grep '\.get\(\s*["']digest["']|\[\s*["']digest["']\s*\]' src/probos
   FOUND: federation/ard/catalog_parse.py:55, catalog.py:41 (attestation digest), cognitive/scout.py:589 (the Scout chain ctx)
   HOLDS: yes; none reads an intent's params

A4 CLAIM: no running code builds a proactive_scan intent; ProactiveScanAgent is never spawned
   RUN:   Grep 'intent=["']proactive_scan["']' src/probos  ;  Grep 'ProactiveScanAgent' src/probos
   FOUND: proactive.py:565, :583 (inside ProactiveScanAgent.perceive); class at proactive.py:548 and a docstring mention at yeoman.py:13
   HOLDS: yes (#1324 wires it). agents/operations/scheduler.py:39-43 sends intent_text "proactive_scan <type>", not the intent

A5 CLAIM: no doc, roadmap or dormant-class row describes the digest's delivery
   RUN:   Grep 'yeoman_digest|Yeoman.*direct_message|direct_message.*Yeoman|digest.*direct_message' docs ;
          Grep '(?i)yeoman.*digest|digest.*yeoman' docs ; Grep '(?i)(dormant|inert).{0,200}(yeoman|digest)|...' docs
   FOUND: config-facade-baseline.yaml:2903, config-reference.md:1163 (the field name only); dormant/inert: 0
   HOLDS: yes

A6 CLAIM: the files that reach the removed members or import the module are the ones in the focused command (plus two fixtures)
   RUN:   Grep '_pending_dispatch_tasks|_report_digest_task_failure|_emit_digest|_render_digest_text|cognitive\.yeoman' tests (and src)
   FOUND: src: yeoman.py only. tests: fixtures/failed_start_child.py:91, fixtures/runtime_lifecycle.py:43 (import only);
          test_ad1240:34, test_ad845:31, test_ad870:22, test_ad911:33, test_ad912:30, test_bf599:27, test_config:11 (import only);
          test_issue1419:88 (import), :950 (_pending_dispatch_tasks); test_yeoman_agent.py:16, :89, :297; test_ad1276_... (22)
   HOLDS: yes

A7 CLAIM: BF-1059 is unused
   RUN:   git log --all -i --oneline --grep=BF-1059  ;  Grep 'BF-1059' (whole worktree)
   FOUND: nothing ; nothing (open-ads-report.md does not name it)
   HOLDS: yes

A8 CLAIM: no test compares file_durations.json keys with files on disk
   RUN:   Grep 'file_durations\.json' tests --glob *.py ; Read tests/test_ci_shards.py:68-78, :217-222, :593-599
   FOUND: loaders and parity checks over the committed keys; assign_files looks up collected files only (ci_shards.py:232-233)
   HOLDS: yes (by reading)

A9 CLAIM: no test pins the "buffer retained", "no intent_bus to emit" or "Captain DM digest" strings
   RUN:   Grep 'buffer retained|no intent_bus to emit|Captain DM digest|single Captain DM' (whole worktree)
   FOUND: yeoman.py:59, :423, :432, :480; config.py:3236; config/standing_orders/yeoman.md:29; prompts/archive/ad-766-...:57;
          tests/test_yeoman_agent.py:272 (a comment, replaced by P-TST-3); tests/test_ad1276_...:178 asserts "no intent_bus" (retired)
   HOLDS: yes
```

## 12. Check again at build time

On the build head:
- Every SEARCH block occurs exactly once in its file.
- Re-run A1 and A2: a new reader of `to` or `kind` would need the broadcast.
- Re-run A6: a new test that reaches `_pending_dispatch_tasks` or awaits `_emit_digest`.
- Re-run A4: if a `proactive_scan` producer has landed, the live check in section 14 becomes runnable.

## 13. Prior Art and Blind Spots

**Internal prior work:**
- **AD-323 / AD-501** (`notifications.py`, `runtime.py:2634`): **adopted**. This is the Captain's queue, with the public `notify` entry.
- **Scout digest** (`scout.py:306-317`): **adopted** as the precedent for a digest on this queue. It calls `notification_queue.notify` directly; this slice uses the public `runtime.notify`, which resolves type and department.
- **AD-1053** `suggested_action`: considered, deferred (no action to accept).
- **AD-1276 / BF-789** (#1253): its failure-reporting test is retired with the mechanism it tested; the property moves to T3 (D4).
- **BF-1053** (PROGRESS.md:208): it named the digest as an agent DM sender; that sender is removed.

**External prior art:** skipped. This is ProbOS-specific delivery plumbing: an existing internal queue replaces a broadcast that nothing reads. `docs/research/reference-projects.md` was not consulted, because the review is for design ADs, not bug fixes.

**Blind spots:**
1. **A latent crew-wide fan-out goes away** (by reading, not run). Main's broadcast would reach every crew handler indexed for `direct_message` and every unindexed subscriber (`intent.py:1046-1055`), and each would handle it as a DM from Yeo. This contract claims nothing about turns or cost saved, because nothing fires today (A4).
2. **Unread growth** once a producer is wired: one unread item per window, never pruned until acknowledged (G4, follow-up 1).
3. **The panel cuts `detail` at 120 characters** and collapses newlines. The title carries the count (D1).
4. **Queue loss on restart** (G6). A digest is a summary of a past window, so losing it is acceptable.
5. **Yeo's own instructions still say "DM digest"** (`_ROLE_RULES`). If asked, Yeo may describe the digest as a DM (follow-up 2).
6. **`suppressed_reasons` come from whoever broadcasts `proactive_scan`.** They are escaped on render and cut by the panel. A hostile producer could make `detail` long; that is not bounded here (no producer exists, A4).

## 14. Rollout

**Commits:**
- One commit holds the source blocks, the test edits, the delete and the new file. Its message names the retirement of `test_ad1276_yeoman_digest_task_reports.py` and D4's reason. The trackers go in the same commit or a second one.
- Put each entry at the top of its log: in PROGRESS.md directly under `# ProbOS Progress`; in DECISIONS.md directly under `## Era V — Civilization (Phases 31-36)`.
- Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes.
- Stage explicit paths only (`git add` the named files, and `git rm` the retired one). No roadmap row.

PROGRESS.md entry:
```
**BF-1059 (2026-12-13), #2116 O1 -- the Yeoman's proactive-scan digest goes to the Captain's notification queue, not to the crew as a broadcast DM.**
- **Cause.** `YeomanAgent._emit_digest` broadcast a `direct_message` intent with `to: "captain"`, a key nothing reads; the broadcast reaches crew subscribers, so a digest would have reached the crew as a DM from Yeo and never the Captain. No producer of `proactive_scan` runs today (#1324), so it never fired.
- **Change.** D1-D4 of `prompts/bf-1059-yeoman-digest-captain-notification.md`: one `runtime.notify` call (AD-323) titled `Yeo digest: N scan(s)` with the existing digest text, one INFO line of counts, and log-and-degrade on failure; the broadcast, its task and the AD-1276 callback are removed, and the AD-1276 digest-task test file is retired (D4).
- **The Captain sees.** Nothing new today, because no scan producer runs. Once one is wired, each digest window shows one `Yeo digest` card from the yeoman (Bridge) in the notification panel, and the crew receives no digest DM.
- **Recorded, not done.** A bound on unread digests; Yeo's role text still says "DM digest"; the AD-752 cron feed (#2143); wiring `ProactiveScanAgent` (#1324).
- Tests `tests/test_bf1059_yeoman_digest_notification.py` (6; 6 collected); 4 tests edited in `tests/test_yeoman_agent.py`, one fixture line in `tests/test_issue1419_failed_start_rollback.py`; `tests/test_ad1276_yeoman_digest_task_reports.py` retired. Contract `prompts/bf-1059-yeoman-digest-captain-notification.md`.
```

DECISIONS.md entry:
```
### BF-1059 -- the Yeoman's digest is a Captain notification, not an intent broadcast (2026-12-13, #2116 O1)

- **The rule.** D1-D4 of `prompts/bf-1059-yeoman-digest-captain-notification.md`: a non-empty digest flush makes exactly one `runtime.notify` call (agent the Yeoman, title `Yeo digest: N scan(s)`, the existing digest text, `info`) and broadcasts nothing (D1); the only guard is a missing runtime (D2); a failure to queue is logged with its traceback and the digest is dropped, not re-buffered (D3); the AD-1276 digest-task tests are retired with the task they tested (D4).
- **Why.** The Captain's own surface is the AD-323 queue the HXI panel reads, and the Scout's digest already uses it; the broadcast's `to` key had no reader and its audience was the crew.
- **Rejected.** A `to`-aware Captain consumer for the broadcast (a new protocol, and the crew still hears it); the AD-485 Captain DM channel (a Ward Room thread per heartbeat summary); re-buffering on failure (retry and double-count rules for a summary with no findings).
```

**The PR:** its own pull request. Title, for example, `BF-1059 (#2116 O1): the Yeoman's digest goes to the Captain's notification queue`. Body: `Refs #2116` (#2116 has other open items), "What the PR proves", the focused result, the mutation campaign record and the gate receipt.

**What the PR proves:**
- With the real `ProbOSRuntime.notify`, registry, pool groups, notification queue and intent bus, three scans flushed with window 0 put exactly one unacknowledged `info` item in the queue, from `yeoman` in `bridge`, with the exact title and the digest's count and types. The queue emits one NOTIFICATION event, and a crew subscriber indexed for `direct_message` hears nothing (T6).
- A digest makes one `notify` call and no broadcast, even after every task has run (T1).
- The INFO line carries the four counts and no scan content (T2).
- A failing `notify` is logged once with its traceback, propagates nothing and is not re-buffered (T3).
- A missing runtime or a runtime without `notify` degrades with a warning (T4, T5).

**What it does not prove:**
- Anything on the running vessel, where no digest fires (G1).
- The HXI rendering (G2) or the websocket hop (G3).
- Any bound on unread items (G4).
- Any count of crew turns avoided.

**Live check:** not runnable until a `proactive_scan` producer exists (#1324).
- **When one exists:** after a restart, wait one digest window after a scan.
- **Positive:** `GET /api/system/state` (or the HXI panel) shows one item with title `Yeo digest: N scan(s)` and `agent_type` `yeoman`.
- **Failure:** any `direct_message` cycle cause with trigger `from` `yeoman` in the crew's cognitive journal.
- **Inconclusive, not a pass:** no item at all also happens when no scan arrived.

**What this contract must not claim about the vessel:** that the Captain receives digests today; any count of turns or notices saved; anything about the live data directory (`%LOCALAPPDATA%\ProbOS\data`), which was not read.

## 15. Follow-ups (recorded, not filed)

1. Bound or coalesce unread Yeoman digests (for example, replace the previous unread one) before #1324 wires a producer (`notifications.py:192-196`).
2. Align `_ROLE_RULES` (`yeoman.py:59-60`) and `config/standing_orders/yeoman.md:29` with notification delivery. This is LLM-facing text, so it goes in its own change.
3. The AD-752 cron feed goes on #2143 (per the O1 decision).
4. `tests/fixtures/file_durations.json:280` drops the retired file at the next `gen_file_durations.py` run.
5. The `NotificationQueue` docstring says "Persistent" (`notifications.py:65`) though the queue lives in memory; correct the word or persist the queue under AD-323's owner.

## Revision (2026-12-13, build time, by the orchestrator: corrections before the build; no design change)

Measured by the orchestrator on 2026-12-13 against main `b5cfc9a7` (the draft's base). BF-1058 (#2116 R1 and R3, head `6c414438`) is in the same batch and changed none of the five files section 6 edits; it added its own entries to PROGRESS.md, DECISIONS.md and the ledger pair, above which the tracker step inserts:

1. **Ruff (Acceptance 4; P-YEO-6; M14).** The oracle's emit laid on a scratch checkout, `uvx ruff check --no-cache --output-format concise` on the four files reports 36 diagnostics at main (F401 3, I001 3, ISC004 4, PIE807 4, PLW1510 1, RUF012 2, RUF059 1, S110 1, SIM117 6, TRY004 1, UP037 10) and 37 at the draft's head. The extra one is `RUF100` at `yeoman.py:509`: the `# noqa: BLE001` on the new `except Exception:` is unused, because BLE001 does not fire on a handler that logs with `exc_info=True`. As the Builder note of section 1 provided, the directive is dropped: P-YEO-6's REPLACE reads `        except Exception:`, M14's anchor is that line followed by the warning call, and Acceptance 4 states the measured counts. With that change the head reports 36, the same rules at the same counts. The new test file reports 0. The `# noqa: BLE001` of `stop()` (main `:192`) stays: it is used.
2. **Pyflakes.** 3 findings at main and 3 at the head, the same three unused imports of `config.py` (`KokoroTTSConfig`, `CommandPolicyConfig`, `CommandPolicyRule`); the other four files report none.
3. **Architecture and class size.** `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` on the head. `YeomanAgent` has 12 direct methods and 404 lines on main and 11 and 395 on the head. No other file under `src/` names `_pending_dispatch_tasks` or `_report_digest_task_failure` (grep of `src`: 0 outside `yeoman.py`, and 0 inside it after the change).
4. **Red-first.** The new file against main's `src/` (a scratch checkout): 6 failed, 0 passed, as the prompt expects. T1 to T5 raise `AttributeError: 'YeomanAgent' object has no attribute '_pending_dispatch_tasks'` from main's `_emit_digest`, because the helper builds the agent without that attribute; T6 fails at its snapshot assertion (`0 == 1`). With the helper also setting the old attribute (a variant that exists only for this measurement), main's code runs and each of the six fails at its behaviour assertion: T1 a broadcast intent is sent; T2, T3, T5 and T6 no notification is queued (`0 == 1`); T4 main's warning reads "has no intent_bus to emit digest".
5. **The focused command (section 5)** on a scratch checkout holding the emit: 653 passed, 12 skipped in 274.9 s (the 6 new tests included).
6. **The delete (P-DEL-1).** The oracle emits no deletion: the file is removed by hand in the build commit (`git rm`; 179 lines on main). The only other references to its name are the historical prompt `prompts/ad-1276-bf-789-a-node-charges-its-policy-once.md:296` and `tests/fixtures/file_durations.json:280`, which section 8 already names.
7. **Mutation runs.** The two test files that hold every named killer (the new file and `tests/test_yeoman_agent.py`: 6 + 25 tests) run for each mutant; the unmutated focused command is run separately (item 5) and by the chain.
8. **Status line.** The header's Status line names the batch (BF-1058 touches none of the five files; every SEARCH block is main's text at `b5cfc9a7`).

**Unchanged:** D1-D4, every other block of section 6, the tests, the tracker entries and the acceptance criteria apart from the numbers above.

## Revision (2026-12-13, review round 1: NOT READY, F1 to F3; by the orchestrator)

Review: GPT-6.1 Sol, the whole candidate `6c414438..e48e439a` (frozen `b16-r1`, 17.5 min). No P1 or P2; three P3; `Size findings: 1`. The orchestrator verified each finding first-hand (the enumerations below) before the repair. No design change: D1-D4 and every `src/` block are untouched.

- **F1 (documentation; the header).** The Dependencies line said BF-1058 and this slice "touch no file in common". They share PROGRESS.md, DECISIONS.md and the ledger pair (`git diff --name-only b5cfc9a7 6c414438` intersects `git diff --name-only 6c414438 e48e439a` in those four files). The Line endings line said one SEARCH block holds an em dash. Two do, P-YEO-2 and P-TST-3 (an enumeration of the non-ASCII lines inside the section 6 code blocks finds those two SEARCH blocks and nothing else; the other hits are in section 10's evidence block). Both lines are corrected.
- **F2 (documentation; SV1 and G5).** They said the handler of `_flush_after_window` cannot be reached. A fault in `_build_digest` or in the buffer lock reaches it (`flush_now` runs inside that handler's `try`; the reviewer's probe reached it both ways: with a failing `_build_digest` the drained buffer stays empty, with a failing lock the entry stays buffered). SV1 and G5 now say so; the path stays untested.
- **F3 (size).** `_RecordingBus.subscribe` in P-NEW-1 has no caller: T1 to T5 never call `initialize`, and T6 subscribes on the real `IntentBus` (the only `subscribe` call in the file). It is deleted; the new test file is 265 lines.

**Unchanged:** the oracle's other 12 blocks (the emit differs from the previous round's in the new test file only), the focused command, the counts (6 functions, 6 collected) and the mutation table.
