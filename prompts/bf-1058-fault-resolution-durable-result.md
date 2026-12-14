# BF-1058: a fault resolution the Captain orders is written before it takes effect, and answers 503 when it is not (#2116 R1, with R3)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Number:** BF-1058, allocated by the orchestrator (enumeration of 2026-12-13 14:50Z: `git log --all` subjects, issue titles in all states, `prompts/bf-*.md`, the roadmap; BF-1057 is #2142 slice 1). Re-checked here: `git log --all -i --oneline --grep=BF-1058` returns nothing. A Grep for `BF-1058` over this worktree finds, besides this prompt, one line once BF-1057 has merged: `docs/development/open-ads-report.md:32` (`| BF | **BF-1057** | **BF-1058** | ...`), the generated report's next-free BF number, which is not a use (the orchestrator re-ran it at main `b5cfc9a7`; see the build-time Revision at the end).
**Status:** BF-1057 is merged (pull request #2145, merge commit `b5cfc9a7`, 17:38Z) and touched none of the four files this prompt edits (`git diff --stat bbaf0ef0 b5cfc9a7 -- <those files>` is empty), so every SEARCH block below is main's text; built on that main.
**Dependencies:** none.
**Scope:** one slice, one commit. R1 (the store and the route) and R3 (one test's order). Files: `src/probos/fault_report.py`, `src/probos/routers/faults.py`, `docs/development/fault-visibility.md`, the new `tests/test_bf1058_fault_resolution_durable.py`, one test in `tests/test_bf1010_fault_resolution.py`, `PROGRESS.md`, `DECISIONS.md` and the ledger the generator writes. No config, event type, `ui/` or schema change.
**Estimated tests:** 13 new functions (47 collected), 1 edited (round 1 revision: T13 added; see the Revision at the end).

---

## 1. Problem

`FaultReportStore.resolve` (`src/probos/fault_report.py:968-1008`) moves the cached record first (`:989-991`), forgets the observer's candidate (`:992-993`), then writes the row inside `fault_transaction` (`:994-1001`). A failed write is logged at WARNING and swallowed (`:1002-1006`), and the store then emits `FAULT_RESOLVED` (`:1007`) and returns the report (`:1008`).

The Captain's order route (`src/probos/routers/faults.py:323-360`) calls it with `expect_open=True` (`:346-348`). It maps an exception to 503 (`:349-350`) and `None` to 409 (`:351-352`). Any returned report gives 200 and an audit entry (`:353-360`). After a failed write it therefore answers 200 and audits the order while the row stays `open`. Review round 1 of BF-1010 reproduced this with a real SQLite refusal of the UPDATE: the API answered 200, the cache read `dismissed`, the disk row stayed `open`, and a restart brought the fault back with no Captain resolution (#2116 R1; taken from the issue, not re-run here).

A second gap in the same method: while the write awaits, the cached record already reads as moved, so `list_open` and `get` (`:1010-1027`, both synchronous and unlocked) report a resolution that is not yet on disk.

R3 (#2116, P3): `test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on` (`tests/test_bf1010_fault_resolution.py:209-220`) builds its snapshot from `store.list_open()`, which sorts by `last_seen_at` descending (`fault_report.py:1010-1016`). The failing record (`first`) is therefore visited last whenever the two `time.time()` stamps differ, and first only when they are equal (a stable sort keeps insertion order). So a pass that stopped at the first failure can still pass this test.

## 2. Solution

A keyword `durable: bool = False` on `resolve`. With it, the row is written **first**, and the record, the observer and the event change only after the write commits. A write that fails raises a new `FaultResolutionNotWritten(RuntimeError)` and changes nothing in memory. The route passes `durable=True` and maps that exception to 503 `fault_resolution_not_written`, which it raises before `_audit_resolution` can run. The durable write runs in a task of its own, and a cancellation of the caller is held until that task has ended: the record is settled to what the write did, then the cancellation is raised (the AD-1343 pattern, `agent_stop.py:179-210`). Without `durable`, the code path runs today's statements in today's order, except that the clipped resolution and the timestamp are computed before the status moves (a `str` resolution, which all three callers pass, cannot make that raise; see F8 in the round 1 Revision).

R3: the test builds its snapshot as `[first, second]` explicitly, so the failing record is visited first.

Heavier designs rejected:
- **A second method (`resolve_durably`)**: duplicates the lookup and the `expect_open` check, so one rule would live in two places. A keyword keeps one lock scope and one check.
- **Apply first, roll back on failure** (`hearing/control.py:272-275` restores before any await, but there the write is synchronous): here the write awaits, so a reader during the write would see the move (killed by T3). A concurrent `file_fault` could also replace the cache entry under the same signature mid-write, which the rollback would not see.
- **Applied until restart** (`routers/agent_stop.py:118-122`): see D2.
- **Durable by default for every caller**: changes the start pass and `verify_and_close` (out of scope; see section 8).

## 3. Decisions

- **D1. The API form is a keyword, not a second method.** It matches the protocol in the router (`FaultWriter.resolve`, `faults.py:124-127`, which gains the same keyword). The only fault-store fake in the tests forwards `**kwargs` (`tests/test_bf1010_fault_resolution.py:92-95`). The existing callers pass no `durable` and keep the default path (A1 lists them).
- **D2. Failure keeps the prior state; it does not apply until restart.** The precedents split by direction. `agent_stop` applies a **stop** until restart (`agent_stop.py:118-122`), and hearing applies a **mute** until restart (`hearing.py:113-114`): both are the restrictive, safe direction. Hearing refuses an **unmute** that could not be written and keeps the agent muted (`audio/hearing/control.py:49-50`, `:272-275`; `hearing.py:111-112`): that is the relaxing direction. A fault resolution relaxes: it clears a warning from the Bridge list and the observer's candidate. Applied-until-restart would also block the retry. The record would read `dismissed`, so a second order answers 409 `fault_not_open` (`faults.py:351-352`), and the Captain could not get the order written until a restart. T9 pins the retry that keeping the prior state allows.
- **D3. What failure means.**
  - Failure is any `Exception` from the write. That covers a refused UPDATE and a commit that fails inside `fault_transaction` (`fault_issue_filings.py:118-130`), and it covers `FilingUnavailable` when the store was opened over a file but has no connection (`_db` is `None` after `stop()`, `fault_report.py:743-750`, or before `start()`; `fault_transaction` raises at `fault_issue_filings.py:116-117`).
  - On failure the store logs at ERROR with `BF-1058` and the fault id, raises `FaultResolutionNotWritten(fault_id)` from the cause, and changes nothing: status, resolution and `resolved_at` stay as they were, with no `forget` and no `FAULT_RESOLVED`.
  - The route answers 503 `{"detail": "fault_resolution_not_written"}` with `Cache-Control: no-store`, and writes no audit entry and no `logger.info` line.
  - **A cancellation of the caller** (round 1 revision, F1). aiosqlite completes a COMMIT it has begun even when its caller is cancelled, so a cancellation says nothing about whether the row moved. The write therefore runs in a task of its own; `_cancellation_held` waits for it through `asyncio.wait` and keeps the caller's `CancelledError` instead of passing it on. Once the write has ended, `resolve` settles the record to its outcome (moved, forgotten and emitted after a commit; unchanged and logged after a failure) and then raises the held cancellation, not `FaultResolutionNotWritten`. The caller stays inside `transition()` throughout, so no second order enters while the outcome is unknown. T13 pins it.
  - Only a cancellation of the write task itself (a closing loop cancels every task) leaves the outcome unknown: `write.result()` raises `CancelledError`, which is not an `Exception`, and the record stays as it was (by reading, G2).
- **D4. Two cases that are not failures.**
  - **A cache-only store** (`db_path=""`, `fault_report.py:681-682`) has no file, so a durable resolution applies as today. Nothing in that store survives a restart: the fault does not, and neither does its resolution.
  - **An UPDATE that matches no row** (the fault was held "in memory for this session only" after `_persist_new` failed, `:942-947`) raises nothing and the move stands. There is no row a restart could bring back. Refusing would make such a fault impossible to dismiss. T5 and T6 pin both cases.
- **D5. Locks: what a concurrent reader can see.**
  - `resolve` holds `self._fault_observer.transition()` (`fault_detection.py:510-514`) for the lookup, the `expect_open` check, the write and the apply. The write takes `_persistence_lock` inside `fault_transaction` (`fault_issue_filings.py:115`).
  - With `durable`, a reader of the cache during the write sees the prior state, because nothing is applied until the write task has ended (T3, with the write held at its COMMIT by a gate). Only the synchronous cache methods `get` and `list_open` (`fault_report.py:1010-1027`) take no lock. The two GET routes take a detached snapshot (`replace(...)`, `routers/faults.py:271`, `:291-292`) before their first await, then wait for the store's persistence lock through the issue-receipt lookup (`_issue`, `faults.py:226-228` -> `FaultIssueFilings.get`, `fault_issue_filings.py:179-182`, built over the same lock at `fault_report.py:649`). A GET that began during the write therefore waits for the commit and answers the `open` snapshot it took before it.
  - Between the commit and the apply, a reader sees the row moved and the record not yet moved. The window spans several event-loop iterations, not one step: the aiosqlite thread hands the commit back, the write task leaves `fault_transaction` (releasing the persistence lock), ends, and the caller resumes from `asyncio.wait` and applies (by reading, G4). The order is not answered until the apply has run.
  - A second order waits on the transition lock, which the caller holds until the record is settled (also when the caller is cancelled), and then meets the `expect_open` check (T11, T13).
- **D6. Scope.**
  - R1 and R3 form one slice: R3 is a one-test reorder in the file whose fake R1's keyword passes through.
  - R2 (`verify_and_close` overwrites a Captain resolution) stays out. The issue assigns it to S2c of #1352, where `verify_and_close` gets its first production caller. Today it has none (A1: `cognitive/repair_verification.py:266-270` is reached only from tests).
  - R4 (a lone surrogate answers 500) is a framework boundary for all routes, also out.

## 4. Consumers

| Consumer | Today | After BF-1058 | Pinned by |
|---|---|---|---|
| The order route `record_fault_resolution` (`faults.py:323-360`) | 200 + audit after a failed write | 503 `fault_resolution_not_written`, no audit, fault open | T8, T10, T11 |
| `FaultResolution` response model (`faults.py:99-106`) | unchanged | unchanged; built only on success | existing `test_the_captain_moves_a_real_fault_...` |
| `FaultWriter` protocol (`faults.py:121-127`) | `expect_open` keyword | gains `durable: bool = False` | type surface only (the route casts, `:338`) |
| The audit log (`_audit_resolution`, `faults.py:173-195`) | entry after a failed write | no entry on 503 | T8, T9, T10, T11 |
| `FAULT_RESOLVED` (`events.py:245`; listener `cognitive/repair_dispatch.py:124`; not persisted: a member of the AD-1195 `GRANDFATHERED` snapshot, `event_persistence.py:119`, entry `:258`, so it has no persistence declaration and is not routed) | emitted after a failed write | not emitted on a failed durable write; emitted once when a cancelled order's write committed | T1, T3, T8, T13 |
| The start pass `dismiss_caller_input_faults` (`fault_report.py:579-622`, call `:605-608`) | default path | unchanged (no `durable`) | T7 (the default path), existing BF-1010 pass tests |
| `verify_and_close` (`repair_verification.py:266-270`) | default path | unchanged (R2 out) | T7, existing `tests/test_ad1173_repair_verification.py` |
| `_Snapshot` fake (`test_bf1010_fault_resolution.py:83-95`) | forwards `**kwargs` | unchanged | the BF-1010 file runs in the focused command |
| HXI | sends no order (A2) | nothing changes | A2 |
| `docs/development/fault-visibility.md:57-62` | lists 200/404/409/503-absent | adds the 503 for an order not written | section 6, Section 3 |

## 5. Tests

New file `tests/test_bf1058_fault_resolution_durable.py`. Every test runs the real `FaultReportStore`, over a SQLite file in `tmp_path` or as a cache-only store. A real trigger refuses the status UPDATE (the repo's precedent on this table: `tests/test_ad1205_fault_paths.py:2253`). A commit gate (`_CommitGate`, wrapping `aiosqlite.Connection.commit`) holds a write in flight on an `asyncio.Event`, before or after the real COMMIT; its refused form raises in place of the COMMIT, and the ROLLBACK that follows is real. The route tests run the real router through `create_app` and `httpx.ASGITransport` with a real `AuditLog`.

| Id | Test | Cells |
|---|---|---|
| T1 | `test_a_durable_resolution_that_is_not_written_leaves_the_fault_as_it_was` | failure {refused UPDATE, stopped store} x status {dismissed, repaired, diagnosing} x `expect_open` {on, off} x key {id, signature} = 24. Raises `FaultResolutionNotWritten`; record, list, `get`, events, `forget` calls, disk row and a restart all say open; ERROR log names BF-1058 and the id |
| T2 | `test_a_written_durable_resolution_moves_the_record_and_the_row_together` | status x key = 6. Cache and disk agree on status, clipped resolution (2,500 -> 2,000) and `resolved_at`; one exact `FAULT_RESOLVED`; `forget` once if settled; exactly one call of `_write_resolution`; restart list |
| T3 | `test_a_reader_sees_the_fault_open_while_its_durable_write_waits` | outcome {written, COMMIT refused in the gate} = 2. The UPDATE has run and the gate holds its COMMIT: record, list, `get` and events show the prior state; then the outcome |
| T4 | `test_a_durable_resolution_of_a_fault_no_longer_open_writes_nothing` | already resolved + `expect_open`: `None`; record, events, `forget` and disk unchanged |
| T5 | `test_a_cache_only_store_takes_a_durable_resolution` | D4 cache-only |
| T6 | `test_a_durable_resolution_of_a_fault_with_no_row_stands` | D4 no row |
| T7 | `test_without_durable_a_failed_write_still_moves_the_fault_for_the_session` | failure {refused, stopped} = 2. Today's default path pinned: moved, emitted, forgotten, disk open, one `_write_resolution` call for refused and none for stopped, WARNING only for refused, no BF-1058 log |
| T8 | `test_a_refused_order_answers_503_and_takes_no_effect` | status {dismissed, repaired} = 2. 503 body and header; record, list, detail, audit, events, disk |
| T9 | `test_the_order_is_taken_once_the_write_is_accepted_again` | refused, then accepted: 200, one audit, one event, disk moved (D2's retry) |
| T10 | `test_an_order_on_a_stopped_store_answers_503` | the store has no connection |
| T11 | `test_two_concurrent_orders_take_effect_at_most_once` | outcome {written, refused} = 2. Codes {200, 409} or {503, 503}; audit, events, disk |
| T12 | `test_another_store_error_still_answers_fault_store_unavailable` | an exception that is not `FaultResolutionNotWritten` keeps today's 503 code |
| T13 | `test_a_cancelled_order_settles_the_fault_as_its_write_ended` | cancelled {after the real COMMIT, before the COMMIT, before a COMMIT the gate refuses} = 3. The order raises `CancelledError` in all three. Written: record, list, one event, `forget`, disk and a restart all say dismissed. Refused: all say open, an ERROR log names BF-1058 |
| R3 | `test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on` (edited) | failing record visited first |

**Focused command (one run, after the build):**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1058_fault_resolution_durable.py tests/test_bf1010_fault_resolution.py tests/test_ad1169_fault_reports.py tests/test_ad1205_fault_observer.py tests/test_ad1207_fault_visibility.py tests/test_ad1173_repair_verification.py -n 0 -q
```
The new file contributes 47 collected tests (13 functions). The other five files are the store's, the observer's, the read routes' and `verify_and_close`'s existing tests, run to show that the default path is unchanged.

## 6. Implementation

### Section 1: `src/probos/fault_report.py`

**P-FR-1** (main `:620-626`): the exception and the one resolution write, each defined once at module level, beside the store. The write is a module-level function, not a method: see the architecture-check Revision at the end.

SEARCH:
```python
            "or a policy's refusal; each record is kept with its resolution", moved,
        )
    return moved


class FaultReportStore:
    """Durable, coalescing store of fault reports.
```
REPLACE:
```python
            "or a policy's refusal; each record is kept with its resolution", moved,
        )
    return moved


class FaultResolutionNotWritten(RuntimeError):
    """BF-1058 (#2116 R1): a ``durable`` resolution whose write failed; the fault was left as it was."""


async def _write_resolution(
    db: Any, lock: asyncio.Lock, fault_id: str, status: str, resolution: str,
    resolved_at: float | None,
) -> None:
    """BF-1058 (#2116 R1): write one fault resolution in its own transaction.

    ``db`` and ``lock`` are a ``FaultReportStore``'s connection and persistence lock. Raises
    whatever ``fault_transaction`` or the UPDATE raises (``FilingUnavailable`` when ``db`` is
    None), so ``FaultReportStore.resolve`` decides whether a failure refuses the order or is logged.
    """
    async with fault_transaction(db, lock) as conn:
        await conn.execute(
            "UPDATE fault_reports SET status = ?, resolution = ?, "
            "resolved_at = ? WHERE id = ?",
            (status, resolution, resolved_at, fault_id),
        )


async def _cancellation_held(write: asyncio.Task[None]) -> asyncio.CancelledError | None:
    """BF-1058 (#2116 R1): wait until ``write`` has ended, holding the caller's cancellation.

    aiosqlite completes a COMMIT it has begun even when its caller is cancelled, so a resolution
    whose caller stopped waiting may be on disk all the same. The write runs in a task of its own
    and a cancellation of the caller is not passed to it: it is kept and returned, and
    ``FaultReportStore.resolve`` raises it once the record matches what the write did (the AD-1343
    pattern of ``agent_stop.py``). ``asyncio.wait`` neither cancels ``write`` nor raises its error.
    Unbounded, as an uncancelled write is.
    """
    cancellation: asyncio.CancelledError | None = None
    while not write.done():
        try:
            await asyncio.wait({write})
        except asyncio.CancelledError as exc:
            cancellation = cancellation or exc
    return cancellation


class FaultReportStore:
    """Durable, coalescing store of fault reports.
```

**P-FR-2** (main `:968-1008`): the whole method.

SEARCH:
```python
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False,
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched.

        BF-1010: with ``expect_open`` the fault moves only while its status is ``open`` or
        ``diagnosing``; otherwise it is left as it is and None is returned. The check and the
        change run under the same lock, so two such callers cannot both move one open fault.
        """
        async with self._fault_observer.transition():
            report = self._cache.get(signature_or_id)
            if report is None:
                report = next(
                    (r for r in self._cache.values() if r.id == signature_or_id),
                    None,
                )
            if report is None:
                return None
            if expect_open and report.status not in ("open", "diagnosing"):
                return None
            report.status = status
            report.resolution = str(resolution or "")[:_ERROR_MAX]
            report.resolved_at = time.time() if status in ("repaired", "dismissed") else None
            if status in ("repaired", "dismissed"):
                self._fault_observer.forget(report.signature)
            if self._db:
                try:
                    async with fault_transaction(self._db, self._persistence_lock) as db:
                        await db.execute(
                            "UPDATE fault_reports SET status = ?, resolution = ?, "
                            "resolved_at = ? WHERE id = ?",
                            (report.status, report.resolution, report.resolved_at, report.id),
                        )
                except Exception:
                    logger.warning(
                        "AD-1169: could not persist resolution of fault %s",
                        report.id, exc_info=True,
                    )
            self._emit_fault("FAULT_RESOLVED", report)
            return report
```
REPLACE:
```python
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False, durable: bool = False,
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched.

        BF-1010: with ``expect_open`` the fault moves only while its status is ``open`` or
        ``diagnosing``; otherwise it is left as it is and None is returned. The check and the
        change run under the same lock, so two such callers cannot both move one open fault.

        BF-1058 (#2116 R1): with ``durable`` the row is written first and the record moves only
        after the write commits, so a reader never sees a move whose write has not committed. A
        write that fails, including on a store opened over a file whose connection is gone, raises
        ``FaultResolutionNotWritten``; the record, the observer's candidate and the events are
        left as they were. The write runs in a task of its own: a cancellation of the caller is
        held until it has ended, the record is settled to what it did, and the cancellation is
        then raised. A cache-only store (``db_path=""``) has no file to write, and an UPDATE that
        matches no row raises nothing; in both the move stands. Without ``durable`` a failed write
        is logged and the move stands for this session (AD-1169).
        """
        async with self._fault_observer.transition():
            report = self._cache.get(signature_or_id)
            if report is None:
                report = next(
                    (r for r in self._cache.values() if r.id == signature_or_id),
                    None,
                )
            if report is None:
                return None
            if expect_open and report.status not in ("open", "diagnosing"):
                return None
            settled = status in ("repaired", "dismissed")
            clipped = str(resolution or "")[:_ERROR_MAX]
            resolved_at = time.time() if settled else None
            cancelled: asyncio.CancelledError | None = None
            if durable and self.db_path:
                write = asyncio.create_task(
                    _write_resolution(
                        self._db, self._persistence_lock,
                        report.id, status, clipped, resolved_at,
                    ),
                    name="bf1058-fault-resolution-write",
                )
                cancelled = await _cancellation_held(write)
                try:
                    write.result()  # CancelledError only if the write itself was cancelled
                except Exception as exc:
                    logger.exception(
                        "BF-1058: the resolution of fault %s to %s was not written; the fault "
                        "stays %s and the order is refused", report.id, status, report.status,
                    )
                    if cancelled is not None:
                        raise cancelled from exc
                    raise FaultResolutionNotWritten(report.id) from exc
            report.status = status
            report.resolution = clipped
            report.resolved_at = resolved_at
            if settled:
                self._fault_observer.forget(report.signature)
            if not durable and self._db:
                try:
                    await _write_resolution(
                        self._db, self._persistence_lock,
                        report.id, report.status, report.resolution, report.resolved_at,
                    )
                except Exception:
                    logger.warning(
                        "AD-1169: could not persist resolution of fault %s",
                        report.id, exc_info=True,
                    )
            self._emit_fault("FAULT_RESOLVED", report)
            if cancelled is not None:
                raise cancelled
            return report
```

Builder notes for Section 1:
- The default path (`durable=False`) runs today's statements in today's order after the three values are computed: apply, `forget`, write when `self._db`, log on failure, emit. It creates no task and `cancelled` stays None. Do not reorder it.
- The durable write is an assigned `asyncio.create_task`, not a bare one, and the caller waits for it until it ends, so it is owned (`unowned-task` counts only bare-expression scheduling: `scripts/check_architecture_principles.py:93`, `:676`). Do not use `asyncio.ensure_future` (`:195-199`) and do not return before the task has ended.
- `logger.exception` is called inside the `except` block, so it logs at ERROR with the traceback (no `exc_info=True`, ruff G201).
- `durable and self.db_path`, not `self._db`: a store with a file and no connection must refuse (T1 stopped, T10). The cache-only store must not (T5). On a store with a file and no connection `self._db` is None, so `_write_resolution` receives None and `fault_transaction` raises `FilingUnavailable` (`fault_issue_filings.py:116-117`), which the durable leg turns into `FaultResolutionNotWritten`.
- Do not add a `rowcount` check (D4, T6).
- `_write_resolution` and `_cancellation_held` stay module-level functions (P-FR-1). Do not make either a method: `FaultReportStore` has 15 direct methods on main, the limit of the architecture check's `srp-size` rule (`scripts/check_architecture_principles.py:188`), and a 16th fails `check_architecture_principles.py --check`.

### Section 2: `src/probos/routers/faults.py`

**P-RF-1** (main `:21`)

SEARCH:
```python
from probos.fault_issue_filings import IssueFiling, IssueReceipt, valid_issue_receipt, valid_occurrence_count
from probos.fault_report import FaultReport, FaultStatus
from probos.routers.auth import require_crew_scope
```
REPLACE:
```python
from probos.fault_issue_filings import IssueFiling, IssueReceipt, valid_issue_receipt, valid_occurrence_count
from probos.fault_report import FaultReport, FaultResolutionNotWritten, FaultStatus
from probos.routers.auth import require_crew_scope
```

**P-RF-2** (main `:121-127`)

SEARCH:
```python
class FaultWriter(FaultReader, Protocol):
    """BF-1010: a fault store the Captain's order can move a fault in."""

    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False,
    ) -> FaultReport | None: ...
```
REPLACE:
```python
class FaultWriter(FaultReader, Protocol):
    """BF-1010: a fault store the Captain's order can move a fault in."""

    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False, durable: bool = False,
    ) -> FaultReport | None: ...
```

**P-RF-3** (main `:331-352`)

SEARCH:
```python
    """BF-1010: the Captain dismisses one open fault or marks it repaired, with a reason.

    The record stays in the store with ``Captain: <reason>`` as its resolution and leaves the
    Bridge list. 404 for an unknown id; 409 ``fault_not_open`` for a fault that is no longer
    ``open`` or ``diagnosing`` (its record is not changed); 503 while the store is absent or
    raises. The store emits ``FAULT_RESOLVED``; this route emits nothing.
    """
    store = cast(FaultWriter, _store(runtime))
    try:
        found = store.get(fault_id)
    except Exception:
        raise _unavailable() from None
    if found is None:
        raise HTTPException(404, "fault_not_found", headers={"Cache-Control": "no-store"})
    try:
        moved = await store.resolve(
            found.id, status=body.status, resolution=f"Captain: {body.reason}", expect_open=True,
        )
    except Exception:
        raise _unavailable() from None
```
REPLACE:
```python
    """BF-1010: the Captain dismisses one open fault or marks it repaired, with a reason.

    The record stays in the store with ``Captain: <reason>`` as its resolution and leaves the
    Bridge list. 404 for an unknown id; 409 ``fault_not_open`` for a fault that is no longer
    ``open`` or ``diagnosing`` (its record is not changed); 503 while the store is absent or
    raises. The store emits ``FAULT_RESOLVED``; this route emits nothing.

    BF-1058 (#2116 R1): the order is written before it takes effect (``durable=True``). A write
    that fails answers 503 ``fault_resolution_not_written``: the fault stays open in the store and
    on disk, nothing is audited and no ``FAULT_RESOLVED`` is emitted, so the order can be sent
    again.
    """
    store = cast(FaultWriter, _store(runtime))
    try:
        found = store.get(fault_id)
    except Exception:
        raise _unavailable() from None
    if found is None:
        raise HTTPException(404, "fault_not_found", headers={"Cache-Control": "no-store"})
    try:
        moved = await store.resolve(
            found.id, status=body.status, resolution=f"Captain: {body.reason}", expect_open=True,
            durable=True,
        )
    except FaultResolutionNotWritten:
        raise HTTPException(
            503, "fault_resolution_not_written", headers={"Cache-Control": "no-store"},
        ) from None
    except Exception:
        raise _unavailable() from None
```

Builder notes for Section 2: keep `except FaultResolutionNotWritten` above `except Exception` (T8 vs T12). The store logs the failure at ERROR, so the route adds no log line.

### Section 3: `docs/development/fault-visibility.md`

**P-DOC-1** (main `:59-62`)

SEARCH:
```
log and answers 200 with `{id, status, resolution, resolved_at}`. An unknown id answers 404
`fault_not_found`; a fault no longer open answers 409 `fault_not_open` and is not changed; an
absent store answers 503. The record stays in the store and leaves the list. A later occurrence
of its signature opens a new record.
```
REPLACE:
```
log and answers 200 with `{id, status, resolution, resolved_at}`. An unknown id answers 404
`fault_not_found`; a fault no longer open answers 409 `fault_not_open` and is not changed; an
absent store answers 503. The record stays in the store and leaves the list. A later occurrence
of its signature opens a new record.

BF-1058: the order is written before it takes effect. When the write fails, including on a store
opened over a database file whose connection is gone (stopped, or not yet started), the route
answers 503 `fault_resolution_not_written`: the fault stays open in the store and on disk, nothing
is audited and no `FAULT_RESOLVED` is emitted, so the order can be sent again. Two cases are not
failures and answer 200: a store with no database file (cache-only), which keeps nothing across a
restart, and a fault with no row (it was held in memory only, after its own write failed).
```

### Section 4: `tests/test_bf1010_fault_resolution.py` (R3, one test)

**P-TR-3** (main `:209-216`)

SEARCH:
```python
async def test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on(caplog: Any) -> None:
    store = FaultReportStore()
    first = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:window")
    second = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:filter_required")
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    moved = await dismiss_caller_input_faults(_Snapshot(store, store.list_open(), failing=(first.id,)))
    assert moved == 1
```
REPLACE:
```python
async def test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on(caplog: Any) -> None:
    store = FaultReportStore()
    first = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:window")
    second = await store.file_fault(tool_id="event_log_query", error_text="event_log_query_invalid:filter_required")
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    # BF-1058 (#2116 R3): the failing record is visited first, so a pass that stopped at the
    # first failure fails here; ``list_open`` would order the two by their timestamps.
    moved = await dismiss_caller_input_faults(_Snapshot(store, [first, second], failing=(first.id,)))
    assert moved == 1
```

### Section 5: `tests/test_bf1058_fault_resolution_durable.py` (new file, full)

```python
"""BF-1058 (#2116 R1): a fault resolution the Captain orders is written before it takes effect.

``FaultReportStore.resolve(..., durable=True)`` writes the row first and moves the cached record
only after the write commits; a failed write raises ``FaultResolutionNotWritten`` and leaves the
record, the observer's candidate and the events as they were. The order route passes
``durable=True`` and answers 503 ``fault_resolution_not_written``. A cancelled caller's order is
settled to what its write did before the cancellation is raised.

Every test runs the real ``FaultReportStore`` over a SQLite file in ``tmp_path`` (or the
cache-only store). A real SQLite trigger refuses the status UPDATE. ``_CommitGate`` holds a write
in flight at its COMMIT on an ``asyncio.Event`` (no second connection holds a SQLite lock, so no
verdict waits on SQLite's busy timeout). The route tests run the real router through
``create_app`` and ``httpx.ASGITransport`` with a real ``AuditLog``. No test sleeps or calls a
model.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest

from probos import fault_report as fault_report_module
from probos.api import create_app
from probos.config import SystemConfig
from probos.events import EventType
from probos.fault_detection import ToolFaultObserver
from probos.fault_report import FaultReport, FaultReportStore, FaultResolutionNotWritten
from probos.security.audit import AuditLog

TOKEN = "correct"
CAPTAIN = {"Authorization": f"Bearer {TOKEN}"}
REAL = {"tool_id": "browser", "error_text": "Opening the page failed: unknown action"}
OPEN = ("open", "", None)


def _rows(db: Path) -> dict[str, tuple[str, str, float | None]]:
    """Every stored record as ``id -> (status, resolution, resolved_at)``, read with a plain sqlite3 connection."""
    with closing(sqlite3.connect(db)) as conn:
        return {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute("SELECT id, status, resolution, resolved_at FROM fault_reports")
        }


def _refuse_status_updates(db: Path) -> None:
    """A real SQLite refusal of every UPDATE that sets ``status``; the occurrence UPDATE sets none."""
    with closing(sqlite3.connect(db)) as conn:
        conn.execute(
            "CREATE TRIGGER bf1058_refuse BEFORE UPDATE OF status ON fault_reports "
            "BEGIN SELECT RAISE(ABORT, 'BF1058_REFUSED'); END"
        )
        conn.commit()


def _accept_status_updates(db: Path) -> None:
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DROP TRIGGER bf1058_refuse")
        conn.commit()


class _Events:
    """The store's ``emit_event``: records every ``(event_type, data)`` it is called with."""

    def __init__(self) -> None:
        self.seen: list[tuple[Any, dict[str, Any]]] = []

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        self.seen.append((event_type, data))

    def resolved(self) -> list[dict[str, Any]]:
        return [data for event_type, data in self.seen if event_type is EventType.FAULT_RESOLVED]


async def _filed(db: Path, *, refuse: bool = False) -> tuple[FaultReportStore, FaultReport, _Events]:
    """A store restarted over one open fault; the status UPDATE is refused when ``refuse``."""
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**REAL)).id
    finally:
        await first.stop()
    if refuse:
        _refuse_status_updates(db)
    events = _Events()
    store = FaultReportStore(str(db), emit_event=events)
    await store.start()
    fault = store.get(fault_id)
    assert fault is not None and (fault.status, fault.resolution, fault.resolved_at) == OPEN
    return store, fault, events


async def _open_after_restart(db: Path) -> list[str]:
    store = FaultReportStore(str(db))
    await store.start()
    try:
        return [r.id for r in store.list_open()]
    finally:
        await store.stop()


def _state(fault: FaultReport) -> tuple[str, str, float | None]:
    return (fault.status, fault.resolution, fault.resolved_at)


@pytest.fixture
def forgotten(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every signature ``ToolFaultObserver.forget`` is called with; the real method still runs."""
    calls: list[str] = []
    original = ToolFaultObserver.forget

    def _recording(self: ToolFaultObserver, signature: str) -> None:
        calls.append(signature)
        original(self, signature)

    monkeypatch.setattr(ToolFaultObserver, "forget", _recording)
    return calls


@pytest.fixture
def writes(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Every ``(fault_id, status)`` the module-level ``_write_resolution`` is called with; the real write still runs."""
    calls: list[tuple[str, str]] = []
    original = fault_report_module._write_resolution

    async def _recording(
        db: Any, lock: asyncio.Lock, fault_id: str, status: str, resolution: str, resolved_at: float | None,
    ) -> None:
        calls.append((fault_id, status))
        await original(db, lock, fault_id, status, resolution, resolved_at)

    monkeypatch.setattr(fault_report_module, "_write_resolution", _recording)
    return calls


class _CommitGate:
    """Holds the first aiosqlite COMMIT until ``release`` is set; later COMMITs pass straight through.

    ``after``: the real COMMIT runs first, so the write is held once its row is durable. Otherwise
    the write is held with its UPDATE run and not committed, and with ``refuse`` the gate then
    raises in place of the COMMIT (an injected COMMIT failure; the ROLLBACK ``fault_transaction``
    runs next is real). The store's connection is an unwrapped ``aiosqlite.Connection``.
    """

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *, after: bool, refuse: bool = False) -> None:
        self.reached = asyncio.Event()
        self.release = asyncio.Event()
        original = aiosqlite.Connection.commit

        async def _commit(conn: aiosqlite.Connection) -> None:
            if self.reached.is_set():
                await original(conn)
                return
            if after:
                await original(conn)
            self.reached.set()
            await self.release.wait()
            if refuse:
                raise sqlite3.OperationalError("BF1058_COMMIT_REFUSED")
            if not after:
                await original(conn)

        monkeypatch.setattr(aiosqlite.Connection, "commit", _commit)

    async def holding(self, order: asyncio.Task[Any]) -> None:
        """Return once the write is held at the gate; fail, not hang, if the order ends first."""
        reached = asyncio.create_task(self.reached.wait())
        try:
            await asyncio.wait({order, reached}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            reached.cancel()
        assert self.reached.is_set() and not order.done(), "premise: the write is held at its COMMIT"


# -- the store ------------------------------------------------------------------------------------


@pytest.mark.parametrize("key", ["id", "signature"])
@pytest.mark.parametrize("expect_open", [True, False])
@pytest.mark.parametrize("status", ["dismissed", "repaired", "diagnosing"])
@pytest.mark.parametrize("failure", ["refused", "stopped"])
async def test_a_durable_resolution_that_is_not_written_leaves_the_fault_as_it_was(
    tmp_path: Path, caplog: Any, forgotten: list[str],
    failure: str, status: str, expect_open: bool, key: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db, refuse=failure == "refused")
    if failure == "stopped":
        await store.stop()
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    try:
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                getattr(fault, key), status=status, resolution="Captain: r",
                expect_open=expect_open, durable=True,
            )
        assert _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault.id]
        assert store.get(fault.signature) is fault
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    assert any(
        r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault.id in r.getMessage()
        for r in caplog.records
    )
    assert _rows(db) == {fault.id: OPEN}
    assert await _open_after_restart(db) == [fault.id]


@pytest.mark.parametrize("key", ["id", "signature"])
@pytest.mark.parametrize("status", ["dismissed", "repaired", "diagnosing"])
async def test_a_written_durable_resolution_moves_the_record_and_the_row_together(
    tmp_path: Path, forgotten: list[str], writes: list[tuple[str, str]], status: str, key: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    settled = status != "diagnosing"
    try:
        moved = await store.resolve(
            getattr(fault, key), status=status, resolution="x" * 2500, expect_open=True, durable=True,
        )
        assert moved is fault
        assert (fault.status, fault.resolution) == (status, "x" * 2000)
        assert (fault.resolved_at is not None) is settled
        assert events.seen == [(EventType.FAULT_RESOLVED, {
            "fault_id": fault.id, "tool_id": "browser", "signature": fault.signature,
            "occurrences": 1, "status": status,
        })]
        assert forgotten == ([fault.signature] if settled else [])
        assert writes == [(fault.id, status)]  # one write per durable order, not a second default one
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: (status, "x" * 2000, fault.resolved_at)}
    assert await _open_after_restart(db) == ([] if settled else [fault.id])


@pytest.mark.parametrize("refuse", [False, True])
async def test_a_reader_sees_the_fault_open_while_its_durable_write_waits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, refuse: bool,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    gate = _CommitGate(monkeypatch, after=False, refuse=refuse)
    order = asyncio.create_task(store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ))
    try:
        await gate.holding(order)  # the UPDATE has run; its COMMIT is held
        assert _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault.id]
        assert store.get(fault.id) is fault
        assert events.seen == []
        gate.release.set()
        if refuse:
            with pytest.raises(FaultResolutionNotWritten):
                await order
            assert _state(fault) == OPEN
        else:
            assert await order is fault
            assert fault.status == "dismissed"
            assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][0] == ("open" if refuse else "dismissed")


async def test_a_durable_resolution_of_a_fault_no_longer_open_writes_nothing(
    tmp_path: Path, forgotten: list[str],
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    try:
        assert await store.resolve(fault.id, status="repaired", resolution="verified", durable=True) is fault
        stamped = fault.resolved_at
        events.seen.clear()
        forgotten.clear()
        assert await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        ) is None
        assert _state(fault) == ("repaired", "verified", stamped)
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: ("repaired", "verified", stamped)}


async def test_a_cache_only_store_takes_a_durable_resolution(forgotten: list[str]) -> None:
    events = _Events()
    store = FaultReportStore(emit_event=events)
    await store.start()
    fault = await store.file_fault(**REAL)
    events.seen.clear()
    assert await store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ) is fault
    assert fault.status == "dismissed" and store.list_open() == []
    assert [d["status"] for d in events.resolved()] == ["dismissed"]
    assert forgotten == [fault.signature]


async def test_a_durable_resolution_of_a_fault_with_no_row_stands(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DELETE FROM fault_reports WHERE id = ?", (fault.id,))
        conn.commit()
    try:
        # The UPDATE matches no row and raises nothing; there is no row a restart could bring back (D4).
        assert await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        ) is fault
        assert fault.status == "dismissed"
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {}


@pytest.mark.parametrize("failure", ["refused", "stopped"])
async def test_without_durable_a_failed_write_still_moves_the_fault_for_the_session(
    tmp_path: Path, caplog: Any, forgotten: list[str], writes: list[tuple[str, str]], failure: str,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db, refuse=failure == "refused")
    if failure == "stopped":
        await store.stop()
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    try:
        assert await store.resolve(fault.id, status="dismissed", resolution="r") is fault
        assert (fault.status, fault.resolution) == ("dismissed", "r") and fault.resolved_at is not None
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
        assert forgotten == [fault.signature]
        # One write per default order while the store has a connection; none once it has stopped.
        assert writes == ([(fault.id, "dismissed")] if failure == "refused" else [])
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: OPEN}
    warned = [r for r in caplog.records if "AD-1169: could not persist resolution" in r.getMessage()]
    assert len(warned) == (1 if failure == "refused" else 0)
    assert not any("BF-1058" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize(
    ("after", "refuse"), [(True, False), (False, False), (False, True)],
    ids=["after-the-commit", "before-the-commit", "before-a-refused-commit"],
)
async def test_a_cancelled_order_settles_the_fault_as_its_write_ended(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, forgotten: list[str],
    after: bool, refuse: bool,
) -> None:
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    gate = _CommitGate(monkeypatch, after=after, refuse=refuse)
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    order = asyncio.create_task(store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ))
    try:
        await gate.holding(order)
        if after:
            assert _rows(db)[fault.id][0] == "dismissed"  # premise: the row is durable before the cancel
        order.cancel()
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await order
        if refuse:
            assert _state(fault) == OPEN
            assert [r.id for r in store.list_open()] == [fault.id]
            assert events.seen == [] and forgotten == []
            assert any(
                r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault.id in r.getMessage()
                for r in caplog.records
            )
        else:
            assert (fault.status, fault.resolution) == ("dismissed", "Captain: r")
            assert fault.resolved_at is not None and store.list_open() == []
            assert [d["status"] for d in events.resolved()] == ["dismissed"]
            assert forgotten == [fault.signature]
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db) == {fault.id: OPEN if refuse else ("dismissed", "Captain: r", fault.resolved_at)}
    assert await _open_after_restart(db) == ([fault.id] if refuse else [])


# -- the Captain's order --------------------------------------------------------------------------


def _runtime(store: Any) -> SimpleNamespace:
    runtime = SimpleNamespace(
        config=SystemConfig(), fault_report_store=store, attachment_store=None,
        credential_store=None, audit_log=AuditLog(),
    )
    runtime.config.auth.crew_scope_token = TOKEN
    return runtime


@asynccontextmanager
async def _rig(db: Path, *, refuse: bool) -> AsyncIterator[SimpleNamespace]:
    store, fault, events = await _filed(db, refuse=refuse)
    runtime = _runtime(store)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(runtime)), base_url="http://test",
        ) as client:
            yield SimpleNamespace(client=client, runtime=runtime, store=store, fault=fault, events=events)
    finally:
        await store.stop()


async def _order(rig: SimpleNamespace, status: str = "dismissed") -> httpx.Response:
    return await rig.client.post(
        f"/api/faults/{rig.fault.id}/resolution",
        json={"status": status, "reason": "seen once"}, headers=CAPTAIN,
    )


def _audited(rig: SimpleNamespace) -> list[Any]:
    return [entry for entry in rig.runtime.audit_log.entries if entry.category == "fault_resolution"]


@pytest.mark.parametrize("status", ["dismissed", "repaired"])
async def test_a_refused_order_answers_503_and_takes_no_effect(tmp_path: Path, status: str) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=True) as rig:
        response = await _order(rig, status)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_resolution_not_written"})
        assert response.headers["cache-control"] == "no-store"
        assert _state(rig.fault) == OPEN
        listing = (await rig.client.get("/api/faults", headers=CAPTAIN)).json()
        assert [row["id"] for row in listing["faults"]] == [rig.fault.id]
        detail = (await rig.client.get(f"/api/faults/{rig.fault.id}", headers=CAPTAIN)).json()["fault"]
        assert detail["status"] == "open"
        assert _audited(rig) == [] and rig.events.seen == []
        fault_id = rig.fault.id
    assert _rows(db) == {fault_id: OPEN}


async def test_the_order_is_taken_once_the_write_is_accepted_again(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=True) as rig:
        assert (await _order(rig)).status_code == 503
        _accept_status_updates(db)
        response = await _order(rig)
        assert response.status_code == 200
        assert response.json() == {
            "id": rig.fault.id, "status": "dismissed",
            "resolution": "Captain: seen once", "resolved_at": rig.fault.resolved_at,
        }
        entries = _audited(rig)
        assert len(entries) == 1 and json.loads(entries[0].detail)["status"] == "dismissed"
        assert [d["status"] for d in rig.events.resolved()] == ["dismissed"]
        fault_id, stamped = rig.fault.id, rig.fault.resolved_at
    assert _rows(db) == {fault_id: ("dismissed", "Captain: seen once", stamped)}


async def test_an_order_on_a_stopped_store_answers_503(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        await rig.store.stop()
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_resolution_not_written"})
        assert _state(rig.fault) == OPEN
        assert _audited(rig) == [] and rig.events.seen == []
        fault_id = rig.fault.id
    assert _rows(db) == {fault_id: OPEN}


@pytest.mark.parametrize("refuse", [False, True])
async def test_two_concurrent_orders_take_effect_at_most_once(tmp_path: Path, refuse: bool) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=refuse) as rig:
        first, second = await asyncio.gather(_order(rig, "dismissed"), _order(rig, "repaired"))
        codes = sorted([first.status_code, second.status_code])
        fault_id = rig.fault.id
        if refuse:
            assert codes == [503, 503]
            assert _state(rig.fault) == OPEN
            assert _audited(rig) == [] and rig.events.seen == []
            expected = OPEN
        else:
            assert codes == [200, 409]
            winner = (first if first.status_code == 200 else second).json()["status"]
            assert rig.fault.status == winner
            assert len(_audited(rig)) == 1 and len(rig.events.resolved()) == 1
            expected = (winner, "Captain: seen once", rig.fault.resolved_at)
    assert _rows(db) == {fault_id: expected}


class _ResolveRaises:
    """The real store, except that ``resolve`` raises an error that is not ``FaultResolutionNotWritten``."""

    def __init__(self, store: FaultReportStore) -> None:
        self.store = store
        self.issue_filings = store.issue_filings

    def list_open(self) -> list[FaultReport]:
        return self.store.list_open()

    def get(self, signature_or_id: str) -> FaultReport | None:
        return self.store.get(signature_or_id)

    async def resolve(self, signature_or_id: str, **kwargs: Any) -> FaultReport | None:
        raise RuntimeError("BF1058_RESOLVE_SENTINEL")


async def test_another_store_error_still_answers_fault_store_unavailable(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        rig.runtime.fault_report_store = _ResolveRaises(rig.store)
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_store_unavailable"})
        assert _state(rig.fault) == OPEN and _audited(rig) == []
```

Builder notes for Section 5:
- T3 and T13 hold the write with `_CommitGate`, which patches `aiosqlite.Connection.commit` on the class (the store's connection is the unwrapped `aiosqlite.Connection` that `storage/sqlite_factory.py:37-38` returns, kept at `fault_report.py:683`). The gate waits on an `asyncio.Event`; no second connection holds a SQLite lock, so no verdict depends on sqlite3's 5 s busy timeout and no test needs `process_timing` (`pyproject.toml:201`: a verdict that must finish inside a wall-clock bound). `holding` returns once the gate is reached and fails, rather than hangs, if the order ends first. Do not add a sleep or a yield count.
- T13 cancels the order while the write is held, then releases the gate; `Task.cancel()` cancels the future the order waits on at once, so the cancellation lands before the write ends without any yield count. Its refused cell injects the COMMIT failure in the gate; it is not a real SQLite COMMIT refusal (G1).
- `writes` patches the module attribute `fault_report._write_resolution`; `resolve` looks the name up when it calls it.
- `create_app(SimpleNamespace(...))` and the `_runtime` shape are copied from `tests/test_bf1010_fault_resolution.py:103-120`. Keep them as written.

## 7. Mutation table (to execute; not run)

Anchors are on the post-change files. Apply each mutant alone and run the focused command.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `faults.py`: `            durable=True,` -> `            durable=False,` | T8 (200, not 503), T10, T11 refused (200 + 409) |
| M2 | `faults.py`: `            503, "fault_resolution_not_written", headers={"Cache-Control": "no-store"},` -> `            503, "fault_store_unavailable", headers={"Cache-Control": "no-store"},` | T8, T10 (both read the answer's error string; T11 refused checks the status codes only: measured, see the build-time Revision) |
| M3 | `faults.py`: swap the two `except` clauses (the generic one first) | T8, T10 (`fault_store_unavailable`) |
| M4 | `faults.py`: call `_audit_resolution(runtime, found, status=body.status, reason=body.reason)` before the `try:` around `store.resolve` | T8, T10, T11 refused (one audit entry); T9 (two entries) |
| M5 | `fault_report.py`: apply first, roll back on failure. Move the three `report.* =` lines and the `forget` above `if durable and self.db_path:`, and in its `except` restore the three prior values before `raise` | T3 (record reads `dismissed` while the write waits); also T1's settled cells (`forget` ran before the failed write). A variant that also defers `forget` is killed by T3 alone |
| M6 | `fault_report.py`: apply first, no rollback (move the apply lines above the durable block) | T1 (record `dismissed`), T3, T8 |
| M7 | `fault_report.py`: `            if durable and self.db_path:` -> `            if durable and self._db:` | T1 `stopped` cells (no raise), T10 (200) |
| M8 | `fault_report.py`: `            if durable and self.db_path:` -> `            if durable:` | T5 (`FilingUnavailable` -> raises on the cache-only store) |
| M9 | `fault_report.py`: `                    raise FaultResolutionNotWritten(report.id) from exc` -> `                    raise` | T1 (wrong type), T8 (`fault_store_unavailable`) |
| M10 | `fault_report.py`: same anchor -> `                    return None` | T1 (no raise), T8 (409) |
| M11 | `fault_report.py`: `                    logger.exception(` -> `                    logger.warning(` | T1 (no ERROR record), T13 refused |
| M12 | `fault_report.py`: insert `                    self._emit_fault("FAULT_RESOLVED", report)` before the `raise FaultResolutionNotWritten` line | T1, T8 (`events.seen` not empty) |
| M13 | `fault_report.py`: insert `                    self._fault_observer.forget(report.signature)` before the same `raise` | T1 settled cells (`forgotten` not empty) |
| M14 | `fault_report.py`: `            if not durable and self._db:` -> `            if not durable and self.db_path:` | T7 `stopped` (a `FilingUnavailable` warning is logged: 1, not 0) |
| M15 | `fault_report.py`: `        expect_open: bool = False, durable: bool = False,` -> `        expect_open: bool = False, durable: bool = True,` | T7 (raises), `tests/test_bf1010_fault_resolution.py` start-pass tests by reading |
| M16 | `fault_report.py` (the durable leg's call, its argument line): `                        report.id, status, clipped, resolved_at,` -> `                        report.id, report.status, clipped, resolved_at,` | T2 (disk `open`), T9, T11 written |
| M17 | `fault_report.py`: same anchor -> `                        report.id, status, resolution, resolved_at,` | T2 (disk holds 2,500 characters) |
| M18 | `fault_report.py`: move `            if expect_open and report.status not in ("open", "diagnosing"):` and its `return None` below the durable block | T4 (disk overwritten to `dismissed`) |
| M19 | `fault_report.py`: end the `async with self._fault_observer.transition():` block after the `expect_open` check, so the write and the apply run outside the lock | T11 written ([200, 200]) |
| M20 | `fault_report.py` module-level `_write_resolution`: `        await conn.execute(` -> `        cursor = await conn.execute(`, and after the call add `        if cursor.rowcount == 0:` / `            raise FaultResolutionNotWritten(fault_id)` | T6 (raises) |
| M21 | `fault_report.py` `dismiss_caller_input_faults` (unchanged code, main `:614`): `            continue` -> `            break` | R3 (`moved == 0`; `second` stays open). Before R3's edit this test let the mutant survive whenever `list_open` put `second` first |
| M22 | `fault_report.py` `_cancellation_held`: `            cancellation = cancellation or exc` -> `            raise` (the caller's cancellation is delivered at once and the apply is skipped) | T13 all three cells: written cells read `open` in the cache; the refused cell has no BF-1058 ERROR record |
| M23 | `fault_report.py` `resolve`: delete the two lines `            if cancelled is not None:` / `                raise cancelled` (above `            return report`) | T13 written cells (`await order` returns the report: DID NOT RAISE `CancelledError`) |
| M24 | `fault_report.py` `resolve`: delete the two lines `                    if cancelled is not None:` / `                        raise cancelled from exc` | T13 refused (`FaultResolutionNotWritten` in place of `CancelledError`) |
| M25 | `fault_report.py` `_cancellation_held`: `    while not write.done():` -> `    if not write.done():` | T13 written cells (one hold only: the helper returns while the write runs, `write.result()` raises `InvalidStateError`, an `Exception`, so the record stays `open`) |
| M26 (was E1) | `fault_report.py`: `            if not durable and self._db:` -> `            if self._db:` | T2 all six cells (`writes` holds two calls: the durable write and a second, identical default write) |

**Not killed, with the reason:** none. The named gaps below are cells no test covers, not surviving mutants.
- **G1.** A real SQLite COMMIT refusal (for example a deferred constraint, which review round 1 ran: the UPDATE succeeds, the COMMIT fails, the ROLLBACK runs and the store raises `FaultResolutionNotWritten`) is not covered by these tests. T3's and T13's refused cells inject the COMMIT failure in the gate after the UPDATE has run; the ROLLBACK `fault_transaction` runs next is real (`fault_issue_filings.py:118-130`).
- **G2.** A cancellation of the write task itself (a closing loop cancels every task) is not tested. `write.result()` then raises `CancelledError`, which is not an `Exception`: the record stays as it was and whether the row committed is unknown, so a restart may drop the fault (by reading). A cancellation of the caller is tested (T13).
- **G3.** A direct `file_fault` (`cognitive/continue_or_ask.py:249`, outside the transition lock) that arrives during a durable write sees the record still open, so its occurrence is added to the record the order then moves. Under the default path it would open a fresh record. Not tested; blind spot 2.
- **G4.** Between the commit and the apply, a reader sees the record open while the row has moved. The window spans several event-loop iterations (the aiosqlite thread hands the commit back, the write task leaves `fault_transaction` and releases the persistence lock, ends, and the caller resumes from `asyncio.wait`). The order is not yet answered, and a second order waits on the transition lock the caller still holds (by reading).
- **G5.** A cancelled order whose write committed takes effect (record, row, event; T13) but writes no audit entry, because the route is cancelled before `_audit_resolution` runs. Main has the same outcome: its apply-first order also leaves the route before the audit. Not tested at the route; follow-up 3.

Campaign size: 26 mutants (M1-M26), no equivalent mutant, 5 named gaps.

**Input matrix (the orchestrator's dimensions) -> where each cell is covered:**

| Dimension | Cells | Covered by |
|---|---|---|
| the write failing | real SQLite refusal; exception from `fault_transaction` (no connection); COMMIT failure injected in the gate (real ROLLBACK); cache-only store; no row | T1/T7/T8/T9/T11 (refusal), T1/T7/T10 (stopped), T3/T13 (injected COMMIT failure), T5, T6; a real COMMIT refusal is G1 |
| status | `repaired`, `dismissed`, `diagnosing` (`open` -> `open` is not a resolution any caller sends; by reading it follows `diagnosing`'s branch) | T1, T2; route statuses T8 |
| `expect_open` | on, off | T1 (both); T2/T3/T4 on |
| key | id, signature | T1, T2 |
| already resolved | durable + `expect_open` | T4 (store), existing BF-1010 409 test (route) |
| concurrency | two orders; a reader during the write; a caller cancelled before or after the COMMIT | T11, T3, T13 |
| writes per order | one per durable order; one per default order with a connection, none without | T2, T7 |
| cache and disk after failure | both open, plus restart | T1, T8, T10, T11 |
| event and audit | neither on failure | T1, T3, T8, T10, T11; one each on success T2, T9, T11 |
| existing callers | default path unchanged on failure | T7; the start pass and `verify_and_close` files in the focused command |

## 8. What This Does NOT Change

- `verify_and_close` (R2, with #1352 S2c) and the start pass `dismiss_caller_input_faults`: both stay on the default path. The start pass's "it stays open until the next start" warning (`fault_report.py:610-613`) is reached only when `resolve` raises. Whether the pass should adopt `durable=True` is follow-up 1.
- `file_fault`, `_persist_new`, `_persist_occurrence`, `list_open`, `get`, the schema, the events and their payloads.
- The read routes, `FaultResolution`, `FaultResolutionRequest`, `_captain_order`, `_audit_resolution`.
- R4 (validation errors that echo an unencodable value).
- `ui/`: the HXI sends no order (A2).

## 9. Acceptance Criteria

1. The focused command in section 5 passes at `-n 0`, with 47 tests collected from the new file (13 functions).
2. Every mutant in section 7 (M1-M26) is killed by the test named, or the Builder reports the survivor with its output.
2a. Ruff delta: `uvx ruff check --no-cache src/probos/fault_report.py src/probos/routers/faults.py tests/test_bf1010_fault_resolution.py` reports 20 diagnostics at main `b5cfc9a7` (B008 4, BLE001 6, F401 2, FURB167 1, G201 1, I001 2, UP035 1, UP037 3) and 20 at the head, the same set; the new test file's own count is reported.
3. `git diff --stat` shows only the files in the Scope line.
4. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, main `bbaf0ef0ebd5de91086c26e72d63da0db8ec5b0a`)

```
git rev-parse HEAD
  bbaf0ef0ebd5de91086c26e72d63da0db8ec5b0a
src/probos/fault_report.py
  :61   FaultStatus = Literal["open", "diagnosing", "repaired", "dismissed"]
  :66   _ERROR_MAX = 2000
  :579  async def dismiss_caller_input_faults(store: "FaultReportStore") -> int:
  :605-608 done = await store.resolve(report.id, status="dismissed", resolution=CALLER_INPUT_RECLASSIFIED, expect_open=True,)
  :609-614 except Exception: logger.warning("BF-1010: could not dismiss caller-input fault %s; it stays open ..."); continue
  :625  class FaultReportStore:
  :648  self._persistence_lock = asyncio.Lock()
  :655  self._fault_observer = ToolFaultObserver(publish=self.file_fault)
  :681-682 if not self.db_path: return            (cache-only mode)
  :743-750 async def stop(self) ... self._db = None
  :942-947 "AD-1169: could not persist fault %s against %r; it is held in memory for this session only"
  :968-1008 async def resolve(... expect_open: bool = False,) -> FaultReport | None:  (quoted whole in P-FR-2)
  :1010-1016 def list_open(self) ... sorted(..., key=lambda r: r.last_seen_at, reverse=True)
  :1021 def get(self, signature_or_id: str) -> FaultReport | None:
  :1040-1046 self._emit_event(getattr(EventType, event_name), {"fault_id", "tool_id", "signature", "occurrences", "status"})
src/probos/fault_issue_filings.py
  :106  class FilingUnavailable(RuntimeError):
  :110-130 async def fault_transaction(connection, lock): async with lock: if connection is None: raise FilingUnavailable(...); BEGIN IMMEDIATE; yield; commit; except BaseException: ROLLBACK; raise
src/probos/fault_detection.py
  :500  class ToolFaultObserver:
  :510-514 async def transition(self) -> AsyncIterator[None]: async with self._lock: yield
  :516  def forget(self, signature: str) -> None:
src/probos/routers/faults.py
  :21   from probos.fault_report import FaultReport, FaultStatus
  :99-106 class FaultResolution(BaseModel)
  :121-127 class FaultWriter(FaultReader, Protocol) ... expect_open: bool = False,
  :137-142 def _unavailable() -> HTTPException: ... HTTPException(503, "fault_store_unavailable", ...)
  :173  def _audit_resolution(runtime: Any, fault: FaultReport, *, status: str, reason: str) -> None:
  :323-360 record_fault_resolution (quoted in P-RF-3); :346-348 resolve(... expect_open=True,); :349-350 except Exception -> _unavailable(); :358 _audit_resolution(...)
src/probos/routers/agent_stop.py:118-122   if not outcome.durable: raise HTTPException(503, detail={**body, "code": "stop_not_durable", "applied_until_restart": True})
src/probos/routers/hearing.py:111-114      except MuteNotSavedError: 503 "mute_store_write_failed"; ... "mute_not_durable", "applied_until_restart": True
src/probos/audio/hearing/control.py:49-50  class MuteNotSavedError(RuntimeError): """An unmute could not be written; the agent is still muted (5a-6)."""
src/probos/audio/hearing/control.py:272-275 except Exception as exc:  # tier 2: back to muted before any await ... raise MuteNotSavedError(agent_id) from exc
src/probos/cognitive/repair_verification.py:251, :266-270   async def verify_and_close ... await store.resolve(str(getattr(fault, "id", "")), status="repaired", resolution=result.render(),)
src/probos/cognitive/continue_or_ask.py:249 report = await store.file_fault(
src/probos/events.py:245           FAULT_RESOLVED = "fault_resolved"
src/probos/event_persistence.py:258 "FAULT_RESOLVED",
src/probos/cognitive/repair_dispatch.py:124 if event_type == "fault_resolved":
src/probos/storage/sqlite_factory.py:37 conn = await aiosqlite.connect(target, uri=read_only)
docs/development/fault-visibility.md:57-62 (quoted in P-DOC-1)
tests/test_bf1010_fault_resolution.py
  :83-95 class _Snapshot ... async def resolve(self, signature_or_id: str, **kwargs: Any)
  :103-120 _runtime / rig (shape copied)
  :209-220 test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on (quoted in P-TR-3)
tests/test_ad1205_fault_paths.py:2253 "CREATE TRIGGER fail_insert BEFORE INSERT ON fault_reports "   (trigger precedent)
PROGRESS.md:1 "# ProbOS Progress"; DECISIONS.md:11 "## Era V — Civilization (Phases 31-36)"
```

## 11. Absence Verified (2026-12-13)

```
A1 CLAIM: the production callers of FaultReportStore.resolve are exactly three: the start pass, the order route, verify_and_close.
   RUN:   Grep 'status="(repaired|dismissed|diagnosing)"' src/probos  -> fault_report.py:606, repair_verification.py:268
          Grep '[a-z_]*(store|faults?|fault_report_store|reports)\.resolve\(' src/probos -> fault_report.py:605, routers/faults.py:346, repair_verification.py:266 (+ unrelated authority.py:1724, crew_orchestrator.py:3689)
          Grep 'fault_report_store|FaultReportStore|FaultWriter' src/probos -> 13 files; Grep 'resolve\b' over the 10 not named above
          (finalize, runtime, storage_declarations, shutdown, results, communication, fault_detection, repair_dispatch, repair_brief, continue_or_ask)
          -> only Path.resolve and other resolvers (runtime.py:4758 resolver.resolve(source, ...), etc.)
   HOLDS: yes. verify_and_close has no caller under src/ (#2116 R2 records the same).
A2 CLAIM: no client in the repo sends the order route other than the tests.
   RUN:   Grep '/resolution|api/faults' ui/src -> useFaultReports.ts:60 (LIST = '/api/faults', reads) and test files' read fixtures
          Grep 'faults/[^"\']*resolution|/resolution"' over the repo excluding prompts/docs/Reviews/logs -> PROGRESS.md, tests/test_bf1010_fault_resolution.py, src/probos/routers/faults.py
   HOLDS: yes. The HXI shows no order outcome to change.
A3 CLAIM: no test pins the default path's failed resolution write.
   RUN:   Grep 'could not persist resolution|RAISE\(ABORT|CREATE TRIGGER' tests -> fault_reports only at test_ad1205_fault_paths.py:2253 (BEFORE INSERT); no hit for the resolution message
   HOLDS: yes. T7 is the first.
A4 CLAIM: no source-scan test reads fault_report.py or routers/faults.py.
   RUN:   Grep 'fault_report\.py|routers/faults\.py|routers" / "faults|"faults\.py"' tests -> fixtures/ad1346_store_census.py:130 (path key only), test_bf776_rationale_boundaries.py:519 (docstring)
   HOLDS: yes.
A5 CLAIM: no fault-store fake would break on the new keyword.
   RUN:   Grep 'FaultWriter|inspect\.signature\(.*resolve|record_fault_resolution' tests -> only test_ad738f_per_agent_voices.py:137 (KokoroBackend, unrelated)
          Grep 'async def resolve\(' tests -> the only fault-store fake is test_bf1010_fault_resolution.py:92 (**kwargs); test_ad1205_fault_paths.py:1502 patches resolve_exhausted_turn
   HOLDS: yes.
A6 CLAIM: BF-1058, FaultResolutionNotWritten and fault_resolution_not_written are unused.
   RUN:   git log --all -i --oneline --grep=BF-1058 -> (none); Grep 'BF-1058|FaultResolutionNotWritten|fault_resolution_not_written' over the worktree -> no hit before this file; at main b5cfc9a7 (after BF-1057 merged) one line, the generated report's next-free number: docs/development/open-ads-report.md:32 (re-run by the orchestrator)
   HOLDS: yes (that line is not a use).
A7 CLAIM: no event-type, config or schema change is needed.
   RUN:   the change reuses EventType.FAULT_RESOLVED (events.py:245) and the existing UPDATE columns; resolve's SQL is unchanged text.
   HOLDS: yes.
```

## 12. Check again at build time

- `git rev-parse HEAD` still descends from `bbaf0ef0` with no change to the four files edited here (`git log bbaf0ef0..HEAD -- src/probos/fault_report.py src/probos/routers/faults.py docs/development/fault-visibility.md tests/test_bf1010_fault_resolution.py` is empty). Otherwise stop and report.
- Every SEARCH block occurs exactly once.

## 13. Prior Art and Blind Spots

**Internal prior art (applied):** the keep-prior-state refusal of hearing's unmute (`audio/hearing/control.py:272-275`, AD-1378 S1 5a-6), which D2 adopts for the relaxing direction; `agent_stop`'s applied-until-restart for a stop (AD-1343 S1), which D2 rejects for this direction with the reason given; the expected-state guard of #1352 S2c (`expect_open`, BF-1010), which T4 keeps ahead of the write.
**External prior art:** skipped. This is a bug fix in ProbOS plumbing, and "write, then acknowledge" is the general rule the fix applies, not a design question. The `docs/research/reference-projects.md` review applies to design ADs, not to this BF.

**Blind spots:**
1. The start pass logs "it stays open until the next start" only when `resolve` raises (`fault_report.py:609-613`). A failed write on the default path leaves the cache `dismissed` until restart, and the next start retries it. Whether the pass should pass `durable=True` is follow-up 1, not done here.
2. G3: an occurrence filed directly (`continue_or_ask.py:249`) during a durable write is added to the record being moved. The default path would open a fresh record for it. Not tested, and no claim is made about how often it happens.
3. The 503 does not tell the Captain whether a retry will succeed. T9 shows only that a retry succeeds once the store accepts the write.
4. D4's no-row case dismisses a fault whose resolution is recorded nowhere durable. Its fault was not durable either.

5. (Round 1.) A cancelled caller waits until its write has ended; the wait is unbounded, as an uncancelled write's is (SQLite's busy timeout bounds only a lock wait). A cancelled order whose write committed has no audit entry (G5), as on main.

**Follow-ups (one line each, not filed here):**
1. The start pass to use `durable=True` (its warning text would then hold for a failed write too).
2. R2 with #1352 S2c: `verify_and_close` to pass `expect_open=True`, and probably `durable=True`.
3. (Round 1.) The audit entry of an order whose route is cancelled after the write committed (G5); and one shared public "hold the caller's cancellation through a write" helper in place of the module-private copies (`agent_stop._held_through`, `federation/envelope._written`, `execution/workspace_results.await_result_task`, now `fault_report._cancellation_held`).

## 14. Rollout

**Commit:** one commit with Sections 1-5 and the trackers. Put each entry at the top of its log (PROGRESS.md directly under `# ProbOS Progress` at `:1`; DECISIONS.md directly under `## Era V` at `:11`). Then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes. Stage explicit paths only.

PROGRESS.md entry:
```
**BF-1058 (2026-12-13), #2116 R1 and R3 -- a fault resolution the Captain orders is written before it takes effect.**
- **Cause.** `FaultReportStore.resolve` moved the cached record, then logged and swallowed a failed write, so the order route answered 200 and audited an order whose row stayed `open`; a restart brought the fault back.
- **Change.** D1-D5 of `prompts/bf-1058-fault-resolution-durable-result.md`: `resolve(..., durable=True)` writes first and raises `FaultResolutionNotWritten` on a failed write, leaving the record, the observer and the events unchanged; the route passes it and answers 503 `fault_resolution_not_written`, with no audit entry. The durable write runs in a task of its own; a cancelled caller is held until it ends, the record is settled to what it did, then the cancellation is raised. Callers without `durable` (the start pass, `verify_and_close`) keep today's path. R3: the BF-1010 failure test visits the failing record first.
- **The Captain sees.** An order whose write fails answers 503 `fault_resolution_not_written` and the fault stays in the Bridge list; sending it again succeeds once the store accepts the write. The HXI sends no order, so nothing changes there.
- **Recorded, not done.** R2 (with #1352 S2c); the start pass on `durable=True` (follow-up 1).
- Tests `tests/test_bf1058_fault_resolution_durable.py` (13; 47 collected); one test edited in `tests/test_bf1010_fault_resolution.py`. Contract `prompts/bf-1058-fault-resolution-durable-result.md`.
```

DECISIONS.md entry:
```
### BF-1058 -- a Captain's fault order that is not written takes no effect (2026-12-13, #2116 R1)

- **The rule.** D2-D4 of `prompts/bf-1058-fault-resolution-durable-result.md`: a `durable` resolution writes first and changes nothing when the write fails; a cache-only store and an UPDATE that matches no row are not failures. A cancellation of the caller is held until the write has ended, the record is settled to what the write did, and the cancellation is then raised (the AD-1343 pattern of `agent_stop.py`), because aiosqlite finishes a COMMIT it has begun.
- **Why.** The route answered 200 and audited an order the disk did not hold. A resolution relaxes (it clears a warning), so it follows hearing's unmute, which is refused and keeps the prior state, not `agent_stop`'s stop, which applies until restart. Applying until restart would also make a retry answer 409.
- **Rejected.** A second method (two copies of the lookup and the `expect_open` check); apply-then-roll-back (a reader during the awaited write would see the move); durable by default for every caller (changes the start pass and `verify_and_close`, out of scope).
```

**What the PR proves:** with the real store over SQLite and the real router, a status UPDATE refused by a real trigger, or a store with no connection, leaves the fault open in the cache, the list, the detail route, the disk and after a restart. In that case the route answers 503 `fault_resolution_not_written` with no audit entry and no `FAULT_RESOLVED` (T1, T8, T10). While the write's COMMIT is held, readers of the cache see the prior state (T3). A retry after the store accepts writes again succeeds (T9). Two concurrent orders take effect at most once (T11). An order whose caller is cancelled before or after the COMMIT ends with the record and the row in agreement (T13). One write per durable order (T2). The default path, used by the start pass and `verify_and_close`, is unchanged on failure (T7). **What it does not prove:** a real SQLite COMMIT refusal, a cancellation of the write task itself, a racing direct `file_fault`, the audit of a cancelled order (G1-G3, G5); anything on the running vessel.

## Revision (2026-12-13, build time, by the orchestrator: corrections before the build; no design change)

Measured by the orchestrator on 2026-12-13 against main `bbaf0ef0` (the draft's base; BF-1057 has since merged as `b5cfc9a7` and changed none of the four files section 6 edits; it added its own entries to PROGRESS.md, DECISIONS.md and the ledger pair, above which the tracker step inserts): the oracle applies section 6 as 8 edits and one new file; the new file plus the five existing files of the focused command pass on a scratch checkout holding the emit (318 passed, the new file collects 44); the mutation campaign (M1-M21 and E1, run by `b15_mutants.py` on that checkout, control 318 passed) killed every row with every named test failing, except as noted below, and E1 survived as section 7 says.

- **Label shape.** Section 4's block label `P-T-R3` is not a label the oracle reads (`P-TR-3` is); renamed, here and in section 10's list.
- **Section 7, row M2.** It named T11 as a killer. T11 refused checks the status codes (503 and 503), not the error string, so M2 (the wrong error string) leaves it passing; T8 and T10 kill M2. The row now names those two.
- **Header and section 11, A6.** After BF-1057 merged, `git grep -n BF-1058` at main `b5cfc9a7` finds one line besides this prompt: `docs/development/open-ads-report.md:32`, the generated report's next-free BF number (the same class of line round 1 of BF-1057 found for BF-1057). It is not a use. The claim is qualified in both places; `FaultResolutionNotWritten` and `fault_resolution_not_written` have no hit.
- **Status line.** It said BF-1057 merges first; it has (#2145), and `git diff --stat bbaf0ef0 b5cfc9a7` over the four files section 6 edits is empty.
- **Unchanged:** `src/` blocks, D1-D6, the tests, the tracker entries, the acceptance criteria.

## Revision (2026-12-13, hard stop of the chain: the architecture check)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13

**Finding (the orchestrator's chain, 17:41Z, stack head `9e86354e`).** `check_architecture_principles.py --check` reported `NEW VIOLATION [srp-size] probos.fault_report::FaultReportStore`. The rule counts the direct `FunctionDef`/`AsyncFunctionDef` children of a class body and fires above 15 (`scripts/check_architecture_principles.py:188` `SRP_MAX_DIRECT_METHODS = 15`, `:558-569`). `FaultReportStore` has exactly 15 on main; v2's P-FR-2 added `_write_resolution` as a 16th method. Every other check passed on that head. The defect is in the shape of the contract, not its behaviour.

**Decision: option 1, a module-level private coroutine `_write_resolution(db, lock, fault_id, status, resolution, resolved_at)`, defined in P-FR-1 between `FaultResolutionNotWritten` and the class.** Ranked:
1. **Module-level function (chosen).** It keeps one copy of the UPDATE (DRY) and a named anchor for M20, and it leaves the class at 15 methods. It has the same shape as the helper it wraps: `fault_transaction(connection, lock)` (`fault_issue_filings.py:110-113`) is a module-level coroutine that takes the connection and the lock as arguments. The module already holds module-level helpers beside the class (`_row_to_report` `:554`, `dismiss_caller_input_faults` `:579`). The arguments are read from `self` in `resolve`, in the same module, so no private attribute is read across a module boundary. `db: Any` matches the store's own `self._db: Any = None` (`fault_report.py:647`), so no import is added (`asyncio` and `Any` are imported at `:36` and `:44`).
2. **A coroutine nested in `resolve`.** This also passes the check (a nested def is not a direct child), but it rebuilds a closure on every call, hides the write inside a 60-line method and gives M20 no stable anchor. Rejected.
3. **The UPDATE written twice inline.** Two copies of one rule (DRY). M20 would then have to mutate the durable copy only, and the two copies could drift apart. Rejected.
4. **A baseline row.** This accepts debt that option 1 removes at no cost. Accepting debt is a governance decision the delegated envelope does not cover. Not taken, and no Captain decision is needed, because option 1 exists.

**Behaviour: unchanged.** The method version evaluated `self._db` and `self._persistence_lock` when it was called, with no `await` before `fault_transaction` read them. The function version evaluates the same two attributes at the same call, in the same coroutine step. A store with a file and no connection still passes `None`, so `fault_transaction` still raises `FilingUnavailable` (`fault_issue_filings.py:116-117`) and the durable leg still refuses. The SQL text, the transaction, the lock, the order of both legs, the logs and the events are identical. D1-D6 do not move.

**What changed in this file.**
- P-FR-1: the header now reads main `:620-626`, the measured span of its SEARCH text (it said `:621-627`; the oracle matches text, not lines). The SEARCH is unchanged and still occurs once on main `b5cfc9a7`. The REPLACE adds the module-level `_write_resolution` after the exception.
- P-FR-2: both legs call `await _write_resolution(self._db, self._persistence_lock, ...)`, with the arguments on their own line so that M16 and M17 keep a one-line anchor. The method `_write_resolution` is removed from the class. The Builder notes say why it stays at module level and how the stopped store reaches `FilingUnavailable`. The SEARCH is unchanged.
- Section 7: M16 and M17 now anchor on the durable call's argument line `                        report.id, status, clipped, resolved_at,`, which occurs once in the post-change file (the default leg's argument line is `report.id, report.status, report.resolution, report.resolved_at,`). M20 now names the module-level function and its line `        await conn.execute(`, which also occurs once (the class's own writes use `db.execute`, and `conn.execute` has no hit on main). The killers are unchanged.
- **Unchanged and still true:** M1-M15, M18, M19, M21 and their killers. M21's main `:614` does not move, because the insertion is below it. E1 (`if not durable and self._db:` is still the anchor, and a second identical UPDATE is still invisible). G1-G4 and the input matrix: none of them names the helper. Sections 2-5: the tests never name `_write_resolution` (grep of section 5: no hit) and patch only `ToolFaultObserver.forget`, so no test changes. The tests still collect 44 cases, and the assertions, the route, D1-D6, the trackers and the acceptance criteria are unchanged.

**Sizes.** `fault_report.py` gains about 44 lines (P-FR-1 +22: the exception 4 and the function 18 with its blank lines; `resolve` +22). The class span goes from 426 to about 448 (limit 500) with 15 direct methods (limit 15). v2 was +33 lines, with a span of 455 and 16 methods. The other files are unchanged from v2.

**Sweep for the same class of defect (each check a repo rule counts, against every block in section 6):**
- `srp-size`: section 6 defines classes `FaultResolutionNotWritten` (1 line of body, 0 methods) and, in `routers/faults.py`, edits only the signature of the existing `FaultWriter.resolve` (no new method). It adds no method to any class under `src/`. `FaultReportStore` is at 15 of 15 and about 448 of 500 lines. Any later slice that adds a method must first move one out.
- `db-connect` (`sqlite3.connect`/`aiosqlite.connect` under `src/`, `:192`): no new call under `src/`. The `sqlite3.connect` calls are in the new test file, and the rule does not scan tests (`:1033` scans `src_root`; tests feed only the report-only `source-text-tests`).
- `unowned-task` (`:199`): no `create_task` under `src/`. The `asyncio.create_task` in T3 is in a test and is awaited.
- `layer-import`: `routers/faults.py` widens an existing `from probos.fault_report import` line (main `:21`) to add `FaultResolutionNotWritten`. That is the same edge, so no new layer edge.
- `check_store_registry.py`: no new table, schema, store class or connection. The module gains one module-scope name (`_write_resolution`) and loses none, and the symbol index (`:362-383`) only resolves declared names.
- Private access (report-only): the new call reads `self._db` and `self._persistence_lock` with receiver `self`, which the rule skips (`:625-626`).

**Not verified here (orchestrator to run):** the oracle on the amended section 6, the focused command (44 collected from the new file), the chain (expect `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`), and the campaign M1-M21 and E1 with the new M16, M17 and M20 anchors. Only M16, M17 and M20 changed their mutant text, but `fault_report.py` differs from v2's emit, so rerun every row on that file (M5-M21 and E1). M1-M4 (`routers/faults.py`) need no rerun if that file and the tests match v2's emit byte for byte.

## Revision (2026-12-13, review round 1: NOT READY, F1 to F8; by `claude-architect`)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13

**Design: holds: the defect was one unguarded await (the caller awaited the write directly, so a cancellation landing after aiosqlite's COMMIT unwound the apply); the write-first order, D1-D4 and the lock scope stay, and the fix wraps that await in the repo's existing hold-the-cancellation pattern (`agent_stop.py:179-210`, AD-1198 A-1 `federation/envelope.py:339-358`).** D3 gains the cancellation rule and D5 is corrected; neither changes the shape. The review's finding was that the record was settled by whoever survived the cancellation. Now it is settled by the write's outcome, so the review's shape does not recur.

Review: GPT-6.1 Sol, whole candidate `b5cfc9a7..73e734a6` (frozen `b15-r1`). The orchestrator reproduced F1 first-hand (`G:\tmp\probe_cancel_commit.py`: candidate cache `open` / disk `dismissed`; main `dismissed` / `dismissed`).

### F1 (P2, regression): a cancellation at the commit boundary leaves a durable resolution unapplied

**Decision: the write runs in a task of its own. The caller waits for it through `asyncio.wait`, keeping its own cancellation, settles the record to the write's outcome, and then raises the held cancellation.** Ranked:
1. **Hold the caller's cancellation through the write (chosen).** New module-level `_cancellation_held(write)` (P-FR-1). In `resolve`, `write = asyncio.create_task(_write_resolution(...))`, then `cancelled = await _cancellation_held(write)`, then `write.result()`. A failure is logged with `logger.exception` and raises the held cancellation if there is one, else `FaultResolutionNotWritten`. On success the record is applied, `forget` runs and the event is emitted, and then the held cancellation is raised. **The lock question** from the request is answered by construction: the caller never leaves `async with transition()` before the record is settled, because `_cancellation_held` absorbs the cancellation instead of unwinding. So the lock stays with the caller, and a second order cannot enter while the outcome is unknown. Only the write is in a task, not the lookup or the apply. The task is assigned and waited for to its end (owned). `asyncio.wait` does not cancel the task it waits on and does not raise its error, so no blind `except Exception` is needed (no BLE001).
2. **(a) as posed: shield the whole critical section, with the lock inside the shielded unit.** This gives the same consistency, but on a cancel the caller returns at once while the inner task runs on with no owner. The caller's frame is gone, and the task's exception is never retrieved, so asyncio logs "Task exception was never retrieved" after the store's own ERROR. The lookup and the `expect_open` check would also move into the task. Option 1 gives the same guarantee with the caller as the owner. Rejected.
3. **(c) on cancel, re-read the row and apply when it holds the order.** The re-read is another cancellable await, and it would be a second source of truth beside the write's own outcome. Rejected.
4. **(b) apply under a "pending" mark before the commit.** A reader would see a state the disk does not hold, which reopens the visibility defect that T3 pins. Rejected.
5. **(d) record it as a limit.** Main is consistent in this timing and the candidate is not, so this is a regression, and the convergence rule fixes regressions. Rejected.

**Default path: unchanged by F1.** It creates no task, `cancelled` stays None, and the trailing `if cancelled is not None` never fires.
**Changed:** P-FR-1 (`_cancellation_held` added after `_write_resolution`), P-FR-2 (the durable leg; the trailing raise; the docstring), Builder notes for Section 1, D3 (the cancellation rule replaces the false "nothing has been applied by then"), D5, section 2, the section 4 `FAULT_RESOLVED` row, the PROGRESS and DECISIONS entries, blind spot 5, follow-up 3, and the "What the PR proves" paragraph. **New test T13** `test_a_cancelled_order_settles_the_fault_as_its_write_ended` has 3 cells: cancelled after the real COMMIT (the review's and the orchestrator's case, with a premise that the row is durable before the cancel), cancelled before the COMMIT, and cancelled before a COMMIT that the gate refuses. **Red-first by reading:** on the candidate, the cancel is thrown into the gate's `release.wait()` inside the order's own task, `fault_transaction` runs ROLLBACK after the COMMIT (sqlite3 raises "no transaction is active", which AD-1206 logs) and re-raises, so the cache stays `open` and the written cells fail at `fault.status == "dismissed"`. **New mutants:** M22 (cancellation delivered at once), M23 (the trailing raise deleted), M24 (the failure-branch raise of the cancellation deleted), M25 (`while` -> `if`). The killers are in section 7. G2 now names only a cancellation of the write task itself. G4 is corrected (several loop iterations, not a handoff in one step). G5 is new: a cancelled order whose write committed has no audit entry, the same as on main.

### F2 (P3): T3's unmarked five-second scheduling dependency

**Decision: remove the dependency rather than mark it.** T3 now holds the write with `_CommitGate`, which waits on an `asyncio.Event` inside `aiosqlite.Connection.commit` after the UPDATE has run. The second `sqlite3` connection is gone, and with it the BEGIN IMMEDIATE wait under sqlite3's 5 s busy timeout. `gate.holding(order)` is the explicit synchronization the review asked for: it returns once the write is at the gate, and fails rather than hangs if the order ends first. No yield count remains. `process_timing` (`pyproject.toml:201`) marks a verdict that must finish inside a wall-clock bound, and none is left, so neither T3 nor T13 is marked. **Which other test holds a lock for a stretch:** none. T11's two orders share one connection under the persistence lock, with no SQLite busy wait. T6's DELETE, `_refuse_status_updates` and `_accept_status_updates` (T9) each run while the store's connection is idle. T13's premise read (`_rows` in the after-the-commit cell) runs after the COMMIT, with no open transaction. If the orchestrator measures a residual wall-clock bound, mark that test then. The "same coroutine step" wording is removed from D5 and G4, and the module docstring and the Builder notes no longer describe a blocker connection. T3's refused cell now injects the COMMIT failure in the gate (real ROLLBACK). The real trigger refusal stays in T1, T7, T8, T9 and T11.

### F3 (P3): E1 was not equivalent

**Reclassified as M26.** A `writes` fixture records every call of the module-level `_write_resolution` and still runs the real write. T2 asserts `writes == [(fault.id, status)]`, which kills M26 in all six cells (two calls). T7 asserts one call for the refused default order and none for the stopped store, so M14 now has a second killer too. Section 7 no longer lists an equivalent mutant, and the campaign is 26 mutants and 5 named gaps.

### F4 (P3): docs claimed 503 whenever no database is open

P-DOC-1 now says 503 for a failed write, including on a store opened over a database file whose connection is gone (stopped, or not yet started). It names the two cases that answer 200: a cache-only store, and a fault with no row.

### F5 (P3): "the read routes ... none takes a lock" was false

D5 now restricts "no lock" to the synchronous `get` and `list_open`. The GET routes snapshot synchronously (`routers/faults.py:271`, `:291-292`) and then wait for the persistence lock through `_issue` -> `FaultIssueFilings.get` -> `fault_transaction` (`faults.py:226-228`, `fault_issue_filings.py:179-182`). `FaultIssueFilings` is built over the store's own lock at `fault_report.py:649`. A GET that began during the write answers its earlier `open` snapshot after the commit.

### F6 (P3): `FAULT_RESOLVED` called "persisted"

Corrected in section 4: it is not persisted. It is a member of the AD-1195 `GRANDFATHERED` snapshot, so it has no declaration and is not routed. Measured at main `b5cfc9a7`: `GRANDFATHERED` opens at `event_persistence.py:119` and closes at `:468`, and the entry is `:258` inside it (the request cited `:113`/`:252`; in this worktree they read as above). No persistence is added.

### F7 (P3): "a COMMIT failure cannot be injected" was false

G1 now reads "a real SQLite COMMIT refusal is not covered by these tests" and cites the review's deferred-constraint run. **No real-COMMIT case was added.** A deferred constraint in SQLite is a deferred foreign key, which the store's connection enforces only under `PRAGMA foreign_keys=ON`. Whether it does was not established here, so a test that depends on it is not "cheap and real" under this call. T3's and T13's refused cells do cover an injected COMMIT failure after a real UPDATE, with a real ROLLBACK. Count consequence: none beyond T13.

### F8 (P3): "unchanged line for line" was false

**Decision: narrow the claim and keep the code.** Restoring main's order would need either a second copy of the clipping and the clock read on the default leg or a branch around them. The only observable difference is a `resolution` whose `str()` raises, and every caller passes a `str`: `CALLER_INPUT_RECLASSIFIED` (`fault_report.py:576`, a literal), the route's f-string (`faults.py`, P-RF-3), and `VerificationResult.render() -> str` (`repair_verification.py:50`, called at `:269`). A computation that raises before the status moves is also the safer of the two orders. Section 2 and the Builder notes say so.

### Ruff (G201)

The durable leg uses `logger.exception(` inside its `except` block (ERROR with traceback, no `exc_info=True`). M11 is now `logger.exception(` -> `logger.warning(`, with killers T1 and the T13 refused cell. T1 asserts the record's level and text, not the call, so it needs no change. Acceptance 2a states the delta as 20 -> 20 on the three files, with main's rule counts.

### Counts (re-derived)

New file: 13 functions, 47 collected (T1 24, T2 6, T3 2, T4-T6 1 each, T7 2, T8 2, T9 1, T10 1, T11 2, T12 1, T13 3). Updated: the Estimated tests line, section 5 (the table, the T3 and T13 rows, "47 collected"), acceptance 1 and 2, section 7 (26 mutants, 0 equivalent, 5 gaps) and PROGRESS "(13; 47 collected)". `fault_report.py`: by reading, `resolve` grows by about 11 lines over v3, so the class span is about 459 of 500 with 15 direct methods. `_cancellation_held` adds about 19 module-level lines. `unowned-task` stays 13: the new `create_task` is assigned, and the rule counts only bare-expression calls (`check_architecture_principles.py:93`, `:676`). The new file's `asyncio.create_task` calls are under `tests/`, which the rule does not scan.

### Anchors (moved or new; each occurs once in the post-change `fault_report.py`, and none of the new strings has a hit on main, by Grep of `logger\.exception\(|while not write\.done|cancellation = cancellation`: 0)

- M9/M10 `                    raise FaultResolutionNotWritten(report.id) from exc`: unchanged text.
- M11 `                    logger.exception(`: new.
- M12/M13 insert "before the `raise FaultResolutionNotWritten` line": that line now follows the two-line cancellation check. Insert directly above it. The killers are unchanged, because T1 has no cancellation.
- M16/M17 `                        report.id, status, clipped, resolved_at,`: unchanged at 24 spaces (inside `asyncio.create_task(` / `_write_resolution(`).
- M20 `        await conn.execute(`: unchanged.
- M22 `            cancellation = cancellation or exc`, M25 `    while not write.done():`, M23 (12/16 spaces) and M24 (20/24 spaces): the two `if cancelled is not None:` lines differ by indentation.
- **Rerun on the new emit:** every row M5-M26 (`fault_report.py` and the test file changed). M1-M4 too, because the test file changed (T2, T3 and T7 gained or changed assertions, but none of them is an M1-M4 killer, so a rerun is a check, not an expectation of change).

### Sweep for the same classes of claim (Grep of this file for `cannot|lock-free|takes no lock|none takes|persisted|equivalent|line for line|same (coroutine )?step|never sees|no test can|whenever|SQLite lock|blocker|sleep\(0\)`)

- "cannot": `:179`/`:223` "two such callers cannot both move one open fault" holds (one lock, T11).
- "never sees": the docstring said "a reader never sees a move that is not on disk". The no-row case is a committed write with no row, so it now reads "a move whose write has not committed", which holds by construction (the apply follows `write.result()`).
- "persisted": fixed (F6).
- "equivalent": only "no equivalent mutant" remains.
- "line for line": fixed (F8).
- "same step": removed (F2, G4).
- "none takes a lock": fixed (F5).
- Timing without a marker: none left (F2).
- A docs claim a cell contradicts: P-DOC-1 fixed (F4). The route docstring (P-RF-3: "503 ... the fault stays open ... so the order can be sent again") holds for both 503 causes, T8 and T10.
- The earlier blocks keep their historical text: the hard-stop block's "E1 ... still invisible" and its "44 collected" are superseded here, not rewritten.

**Re-run here from earlier blocks:** `fault_transaction` (`fault_issue_filings.py:110-130`: lock, `None` -> `FilingUnavailable`, BEGIN IMMEDIATE, commit inside the `try`, ROLLBACK on `BaseException`). `TASK_CREATE_CALLEES` (`check_architecture_principles.py:198-199`). The store's connection is an unwrapped `aiosqlite.Connection` (`sqlite_factory.py:37-38`, `fault_report.py:683`). The candidate's `resolve` (`b15-r1/src/probos/fault_report.py:1019-1034`) matches v3's P-FR-2 text. HEAD is `b5cfc9a7`.

**Not verified here (the orchestrator to run):** the oracle on the amended sections 1, 3 and 5. The focused command (47 collected from the new file). T13 red-first on `b15-r1`: by reading, all three cells fail. The two written cells fail at `fault.status == "dismissed"`. The refused cell fails at the BF-1058 ERROR assertion: the cancel lands in the gate inside the order's own task, `fault_transaction` rolls back, and the `CancelledError` passes the candidate's `except Exception` without a log. The cancellation probe on the new head (expect cache and disk both `dismissed`). The ruff delta (20 -> 20). Pyflakes (2 -> 2). The chain (expect `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; class at 15 methods, about 459 lines). The campaign M1-M26. Whether `asyncio.wait` waiting on a task from a task that has a pending, absorbed cancellation behaves as read on the vessel's Python (it is the shape `agent_stop._held_through` already runs, with `shield` in place of `wait`).
