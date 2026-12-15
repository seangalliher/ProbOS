# BF-1080: the Captain's fault order is audited where the record moves, a start cancelled in its pass gives up its connection, the store's refusal line names no order, and two named gaps get tests (#2143 D2, D5, K8, K9)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Owning issue:** #2143 (OPEN), items D2 (P4), D5 (P4), K8 (P4), K9 (P4). Wave 5, slice 3, as decided in #2143 comment 7727581141 (consult session 3ea6fb12, 2026-12-15 07:35Z); the Architect's order consult of 2026-12-15 10:40Z regrouped the remaining slices of the issue into gates of up to three slices (Revision 2), so this slice gates with the slices that its pull request names, not necessarily with BF-1078 and BF-1079.
**Number:** BF-1080 (allocated in that comment). `prompts/bf-10[78]*` lists BF-1070 to BF-1077 only (the drafting base's listing; at `2c8c44492`, the base of Revision 2, it lists BF-1070 to BF-1076, BF-1077's first prompt having left the stack at its round-three brake) and `git log --all -i --grep=BF-1080` is empty (section 11). `scripts/ad_ceiling.py` run 2026-12-15: CEILING AD-1431 (GitHub issue titles); no AD is allocated.
**Base read:** detached `a5d62fd2aed109d8dec848d3a1d678d196d69495` (main `798d32bf` plus waves 3 and 4). `git diff --stat 798d32bf HEAD` over every file this slice touches is empty, so waves 3 and 4 do not touch them. Revision 2 re-ran it on `2c8c44492ecabe7346bb760dcbaf230c4fc62127` (main plus wave 3 plus slices A and B of wave 4, the base the measurements ran on): the same diff over the same four files is empty.
**Siblings:** BF-1078 (`cognitive/cognitive_agent.py` and its tests) and BF-1079 (`routers/thread_fanout.py` and its tests). This slice shares no source, test or doc file with them, nor with BF-1075 and BF-1076 (slices A and B of wave 4: the standing-orders, proactive, runtime, Yeoman and startup files and their tests); the only shared files are the tracker ones, written in each slice's own tracker commit: `PROGRESS.md` and `DECISIONS.md` (each slice appends its own entry) and the generated ledger pair `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` (each tracker commit regenerates it).
**Status:** ready to build. **Estimated tests:** 7 new functions (9 cases) and 1 extended function in `tests/test_bf1058_fault_resolution_durable.py`: the file goes from 14 functions / 48 cases to 21 / 57.
**Files changed:** `src/probos/fault_report.py`, `src/probos/routers/faults.py`, `tests/test_bf1058_fault_resolution_durable.py`, `docs/development/fault-visibility.md` (one paragraph).

## 1. Problem (each premise re-run on this tree)

**D2 (holds).** `record_fault_resolution` (`routers/faults.py:323-370`) awaits `store.resolve(..., durable=True)` (`:351-354`) and appends the audit entry only after it returns (`:368`, `_audit_resolution`, `:173-195`). In `resolve`, a caller cancelled while its write runs is held (`fault_report.py:1059`, `_cancellation_held` `:654-670`); when the write committed, the record moves (`:1070-1074`), `FAULT_RESOLVED` is emitted (`:1086`) and only then the held cancellation is raised (`:1087-1088`). The route does not catch `CancelledError` (its handlers are `except FaultResolutionNotWritten` and `except Exception`, `:355-360`), so line 368 is never reached: the order took effect (record, row, event) and the hash-chained audit log has no entry.

**D5 (holds).** G1: every COMMIT failure in the tests is injected (`_CommitGate` raises `sqlite3.OperationalError("BF1058_COMMIT_REFUSED")` in place of the COMMIT, test `:173-174`). The store's connection comes from `SQLiteConnectionFactory.connect` (`storage/sqlite_factory.py:37`, a bare `aiosqlite.connect`), and neither it, `fault_report.py` nor `fault_issue_filings.py` sets `PRAGMA foreign_keys` (section 11), so the production connection enforces no foreign key (SQLite's default is off, per connection). G2: no test cancels the write task itself; the BF-1058 contract documents that the record then stays `open` while the row reads `dismissed`.

**K8 (holds).** `start()` (`fault_report.py:715-759`) guards everything after `connect` (`:732-757`: on `Exception` or `CancelledError` it unbinds the filings, drops `self._db`, shuts the connection and re-raises), but the start pass runs after the guard (`:758-759`). The pass catches `Exception` per record (`:615`) and lets a cancellation through; `resolve` re-raises the held cancellation. The only production caller, `startup/communication.py:675-679`, keeps the store in a local and returns it only after `start()` returns, and `communication.py` has no rollback path (no `rollback|_opened` match, section 11), so a cancelled start leaves the aiosqlite connection and its worker thread alive with no owner.

**K9 (holds).** The store's ERROR line (`fault_report.py:1063-1066`) reads "... the fault stays %s and the order is refused". The start pass (`:611-614`) is the other durable caller, so the line names an order where there is none. Its readers match `"BF-1058"` and the id only (test `:261`, `:400`, `:445`, `:491`); no test, doc or source matches `order is refused` (section 11).

## 2. Solution

- **D2:** `FaultReportStore.resolve` gains a keyword-only `on_moved: Callable[[FaultReport], None] | None = None`, called once with the record right after `_emit_fault("FAULT_RESOLVED", ...)` and before a held cancellation is raised; never when nothing moved (no match, `expect_open` refused, a refused write). It is guarded: an `Exception` from it is logged at WARNING and the move stands. The route passes `on_moved=lambda fault: _audit_resolution(runtime, fault, ...)` and drops its post-return audit call.
- **K8:** the start pass moves inside `start()`'s existing guard, after the `async with self._persistence_lock` block (it must stay outside the lock: `resolve` takes it to write). One cleanup path for every failure after `connect`.
- **K9:** "the order is refused" becomes "the move is refused".
- **D5:** G1 gets a real test (a deferred foreign key on a connection that enforces foreign keys makes SQLite itself refuse the COMMIT). G2 gets a test of what holds and stays a documented limit for the record in memory (section 3, D5.2).

**Heavier designs rejected (one line each):** see D2.1 (the options); for K8, a separate `except CancelledError` around the pass would duplicate the guard's cleanup; for G2, re-reading the row after a cancelled write would add an await on a loop that is being torn down, to repair a cache that dies with the process.

## 3. Decisions

**D2.1 Where the audit entry of a cancelled request belongs.**

| # | Option | Audit completeness | What a cancelled request records | Verdict |
|---|---|---|---|---|
| A | The store calls the caller's `on_moved` at the move, before a held cancellation is raised; the route audits there | Every order that takes effect through the route is audited exactly once, cancelled or not; none that did not take effect | Before: record, row, event, no audit entry. After: the same plus one audit entry of the unchanged `v: 1` shape. Refused, or cancelled before the write ended unwritten: nothing, as before | **Chosen** |
| B | The route holds its own cancellation around `resolve` (a task plus a hold loop) | Complete | As A | Rejected: a fifth copy of the cancellation hold that D3 already counts four of; or a cross-module import of the private `_cancellation_held` |
| C | The route catches `CancelledError` and audits when the record now reads the order's status and resolution | Over-complete: a cancellation while waiting for the observer's transition lock, with a concurrent identical order that moved the fault, writes an audit entry for a move this request did not make | A false entry is possible | Rejected: the audit log must not record a move the request did not make |
| D | Accept and document | Incomplete: the row keeps `Captain: <reason>` and the time, but the hash-chained log misses an order that took effect | As at the base | Rejected: D2 is an audit gap |
| E | Inject the audit log into the store | Complete | As A | Rejected: the store also serves the start pass and repair verification (`cognitive/repair_verification.py:266`), which write no Captain audit entry; it widens the store's dependencies |

**D2.2 Contract of `on_moved`.** Called with the cached record (the same object `resolve` returns), after `report.status/resolution/resolved_at` are set, the observer's candidate is forgotten, the default-path write (if any) has run and `FAULT_RESOLVED` is emitted, in both the durable and the default path. It runs under `self._fault_observer.transition()`; it is typed as a plain callable returning `None`, so it cannot await. `_audit_resolution` is synchronous and log-and-degrade already (`routers/faults.py:173-195`); `AuditLog.append` is synchronous and schedules its persistence (`security/audit.py:168-207`). `_emit_fault` already runs under the same lock (`fault_report.py:1086`), so a synchronous listener's exposure is unchanged in kind.

**D2.3 Ordering in the route.** The audit entry is now appended before the route's `logger.info("BF-1010: the Captain moved ...")` and before the response model is built. A response-model failure after the move (none known) would now leave an audit entry with its 500, which matches what took effect.

**D5.1 G1: a real test.** `_ForeignKeysOn` is a `ConnectionFactory` (constructor injection, the store's public seam, `fault_report.py:682-693`) whose aiosqlite connection runs `PRAGMA foreign_keys = ON`. A trigger on `UPDATE OF status` inserts a child row whose `DEFERRABLE INITIALLY DEFERRED` foreign key has no parent: the UPDATE succeeds and SQLite refuses the COMMIT with `sqlite3.IntegrityError("FOREIGN KEY constraint failed")`; the transaction stays open ("The following COMMIT fails ... The transaction remains open.", sqlite.org/foreignkeys.html), so `fault_transaction`'s ROLLBACK (`fault_issue_filings.py:122-130`) is real and succeeds. The connection differs from production only by that pragma; production cannot meet this particular refusal (no foreign keys), and its plausible COMMIT refusals (busy, I/O, full) take the same path through `commit()`.

**D5.2 G2: a test of what holds, and a recorded limit.** The trigger in production is a loop being torn down; that cannot be produced for real inside a test, so the test cancels the named write task (`bf1058-fault-resolution-write`, `fault_report.py:1057`) while it is held after its real COMMIT. What holds and is pinned: the caller gets `CancelledError` (the `except Exception` at `:1062` does not take it), not `FaultResolutionNotWritten` (which would claim a written row is unwritten), no `BF-1058` ERROR line, the row reads `dismissed`, and the next start lists nothing open. Not pinned, on purpose: the record in memory (it stays `open` until the next start) and the events. Pinning those would make the limit a contract (the anti-pattern of a test that pins the defect).

**K8.1** The guard's ERROR line ("AD-1279: opening the fault report store at %s failed after connecting ...") is reused for a cancellation in the pass; its wording is kept (follow-up F2).

**Shared contracts changed.** (1) The API shape of `FaultReportStore.resolve`: additive, keyword-only, default `None`. Consumers by enumeration: the route (`routers/faults.py:351`, passes it), the start pass (`fault_report.py:611`), `cognitive/repair_verification.py:266` (neither passes it), the `FaultWriter` protocol (`routers/faults.py:121-127`, updated), the test stand-ins `_Snapshot` (`tests/test_bf1010_fault_resolution.py:92`, `**kwargs`, forwards to the real store) and `_ResolveRaises` (`tests/test_bf1058_fault_resolution_durable.py:617`, `**kwargs`, raises first). (2) The store's ERROR text: readers listed in section 1, K9. **Not changed:** the audit entry's shape (`v: 1`, `by`, `fault_id`, `signature`, `tool_id`, `status`, `reason`) and category (`fault_resolution`, read only by the two tests' `_audited` helpers, `test_bf1010:137`, `test_bf1058:533`); the `FAULT_RESOLVED` payload; the route's responses; no schema, config field or event.

## 4. Consumers

| File | Why | In the focused command |
|---|---|---|
| `tests/test_bf1058_fault_resolution_durable.py` | the new tests; the K9 extension; route tests that count audit entries (`:553`, `:584`, `:537`, `:571`, `:621`); `_CommitGate` gains a defaulted parameter; `_ResolveRaises` | yes |
| `tests/test_bf1010_fault_resolution.py` | the route's audit shape (`:303-323`, now written by `on_moved`), an unaudited order that stands (`:435-447`, matches the WARNING on logger `probos.routers.faults`, which `_audit_resolution` still logs to), 404/409 with no audit (`:381-392`), start-pass tests (`:143-253`), `_Snapshot` | yes |
| `tests/test_ad1206_issue_filing_store.py` | the start guard: a failed start (`:494-502`), a cancelled start at the schema COMMIT (`:515-532`) that must still shut and unbind | yes |
| `tests/test_ad1279_fault_finds_its_trace.py` | the start guard's close count over fake connections and the happy path (`:619-674`) | yes |
| `tests/test_ad1169_fault_reports.py` | file-backed starts and a resolution that survives a restart (`:203-246`) | yes |
| `tests/test_ad1173_repair_verification.py` | the third production caller of `resolve` (`repair_verification.py:266`), on cache-only stores (`:241`, `:260`) | yes |

Not listed, with the reason: every other file-backed start (`test_ad1205_*`, `test_ad1206_repair_issue.py`, `test_ad1207_fault_visibility.py`, `test_ad1257_*`, `test_ad1267_*`, `test_ad1268_*`, `test_bf856_*`, `test_bf965_*`, `test_issue1419_failed_start_rollback.py`) runs the moved line only on its success path, which K8 does not change; the broad gate runs them. No test reads `fault_report.py` or `routers/faults.py` as text (section 11). No test or tool reads `docs/development/fault-visibility.md` (section 11). The UI and Playwright files that match `fault-visibility` are test ids, not the doc.

## 5. Tests

All in `tests/test_bf1058_fault_resolution_durable.py`. Imports added: `from fastapi import Response`, `from probos.fault_issue_filings import FilingUnavailable`, `from probos.routers.faults import FaultResolutionRequest, record_fault_resolution`.

| Id | Test | Cases | Premise (read) | Base | Head |
|---|---|---|---|---|---|
| D2a | `test_on_moved_sees_the_moved_record_once_after_its_event` | 2 (`durable` True, False) | `_filed` gives a started file store over one open `REAL` fault; `resolve` returns the cached object (`:1037-1042`); the event is emitted at `:1086` | red: `TypeError: FaultReportStore.resolve() got an unexpected keyword argument 'on_moved'` | one call, with the moved state and 1 event seen; a second `expect_open` call returns None and adds none |
| D2b | `test_on_moved_is_not_called_when_the_write_is_refused` | 1 | the BF-1058 trigger refuses the status UPDATE; `resolve` raises before the move (`:1060-1069`) | red: the `TypeError` escapes `pytest.raises(FaultResolutionNotWritten)` | not called; record `OPEN`; no event |
| D2c | `test_a_raising_on_moved_leaves_the_move_standing` | 1 | as D2a, the callback raises `RuntimeError` | red: `TypeError` as D2a | move, row and event stand; one WARNING with `BF-1080` and the id |
| D2d | `test_an_order_cancelled_after_its_write_ended_is_audited_once` | 2 (`after-the-commit`, `before-a-refused-commit`) | the route is awaited as a coroutine with its dependencies passed (`_captain=None`); `_CommitGate` (built after `_filed`, so the first COMMIT it sees is the write's) holds the write; `order.cancel()` cancels the waiter of `asyncio.wait` in the hold at once | after-the-commit red: `assert 0 == 1` (no audit entry); refused green | after-the-commit: one entry of the `v: 1` shape and `CancelledError`; refused: no entry, `OPEN` |
| K8 | `test_a_start_cancelled_during_its_start_pass_shuts_its_connection` | 1 | a second start over one `CALLER_INPUT` fault (`_CommitGate(write_only=True)` lets the start's own COMMIT at `:735` through and holds the pass's write after its real COMMIT); `aiosqlite.Connection.close` (`aiosqlite/core.py:199`, async) is wrapped to count calls | red: `assert 0 == 1` (no close) | one close; filings unbound (`FilingUnavailable`); `stop()` adds no close; the row is `dismissed` |
| G1 | `test_a_commit_sqlite_refuses_leaves_the_fault_as_it_was` | 1 | D5.1; the commit wrapper records only `sqlite3.IntegrityError` from the real COMMIT | green (coverage) | as base |
| G2 | `test_a_write_cancelled_after_its_commit_raises_the_cancellation_and_the_row_stands` | 1 | D5.2; the write task is found by name in `asyncio.all_tasks()` (exactly one) | green (coverage) | as base |
| K9 | `test_the_start_pass_leaves_a_caller_input_fault_open_when_its_write_is_refused`, extended | 1 (existing) | one durable `resolve` per start, so one `BF-1058` ERROR line for the id | red: `"order" not in refused[0]` is false | green |

**Red-first expectation** (section 6's test edits on the base `src`): 57 cases. New file content: 9 new cases, **6 red** (D2a x2, D2b, D2c, D2d after-the-commit, K8) and 3 green (D2d refused, G1, G2). Edited existing tests: **1 red** (K9) of the 48 existing cases; the other 47 green (the `_CommitGate` parameter defaults to the base behaviour). Total 7 red, 50 green. A different count is a finding to report, not to adjust.

**What the tests prove.** A Captain order whose route coroutine is cancelled after its write committed is audited once, with the unchanged entry; one cancelled with a refused write is not. `on_moved` runs once, after the move and its event, on both paths, never for a refused write or a fault no longer open, and an error from it costs the move nothing. A start cancelled during its pass shuts its connection and unbinds the filings. A COMMIT SQLite itself refuses leaves record, row and events as they were, and the connection takes the next write. A write task cancelled after its COMMIT gives its caller the cancellation, and the next start reads the row. The store's refusal line names no order.

**What they do not prove.** That a client's disconnect cancels the route coroutine through Starlette and the ASGI stack (BF-1058's G5 premise; D2d drives the coroutine directly); the record in memory after G2 (a recorded limit); a production connection's busy, I/O or full COMMIT refusal; the live vessel.

## 6. Implementation

Each SEARCH occurs exactly once in its base file. The four files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/fault_report.py`

**P-FLT-1** (K8; `:736-739`, the end of the guarded lock block)

SEARCH:
```python
                await self._migrate_observed_as_column()
                await self._load_cache()
                self.issue_filings.bind(self._db)
        except (Exception, asyncio.CancelledError):
```

REPLACE:
```python
                await self._migrate_observed_as_column()
                await self._load_cache()
                self.issue_filings.bind(self._db)
            # BF-1010 (#1896): after the lock block, because ``resolve`` takes the persistence lock to write.
            # BF-1080 (#2143 K8): inside the guard, so a start cancelled during the pass shuts its connection.
            await dismiss_caller_input_faults(self)
        except (Exception, asyncio.CancelledError):
```

**P-FLT-2** (K8; `:757-761`, the pass's old place)

SEARCH:
```python
            raise
        # BF-1010 (#1896): after the lock block, because ``resolve`` takes the persistence lock to write.
        await dismiss_caller_input_faults(self)

    async def _migrate_observed_as_column(self) -> None:
```

REPLACE:
```python
            raise

    async def _migrate_observed_as_column(self) -> None:
```

**P-FLT-3** (D2; `:1018-1020`, the signature)

SEARCH:
```python
        expect_open: bool = False, durable: bool = False,
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched.
```

REPLACE:
```python
        expect_open: bool = False, durable: bool = False,
        on_moved: Callable[[FaultReport], None] | None = None,
    ) -> FaultReport | None:
        """Move a fault out of ``open``. Returns None when nothing matched.
```

**P-FLT-4** (D2; `:1034-1036`, the end of the docstring)

SEARCH:
```python
        is logged and the move stands for this session (AD-1169).
        """
        async with self._fault_observer.transition():
```

REPLACE:
```python
        is logged and the move stands for this session (AD-1169).

        BF-1080 (#2143 D2): ``on_moved`` is called once with the record after it has moved and its
        ``FAULT_RESOLVED`` is emitted, before a held cancellation is raised, so a caller cancelled
        after its write committed still records what took effect. It is not called when nothing
        moved. It runs under the transition lock and cannot await; an ``Exception`` it raises is
        logged at WARNING and the move stands.
        """
        async with self._fault_observer.transition():
```

**P-FLT-5** (K9; `:1062-1066`, the refusal line)

SEARCH:
```python
                except Exception as exc:
                    logger.exception(
                        "BF-1058: the resolution of fault %s to %s was not written; the fault "
                        "stays %s and the order is refused", report.id, status, report.status,
                    )
```

REPLACE:
```python
                except Exception as exc:
                    # BF-1080 (#2143 K9): "the move", not "the order": the start pass calls this too.
                    logger.exception(
                        "BF-1058: the resolution of fault %s to %s was not written; the fault "
                        "stays %s and the move is refused", report.id, status, report.status,
                    )
```

**P-FLT-6** (D2; `:1086-1089`, after the event)

SEARCH:
```python
            self._emit_fault("FAULT_RESOLVED", report)
            if cancelled is not None:
                raise cancelled
            return report
```

REPLACE:
```python
            self._emit_fault("FAULT_RESOLVED", report)
            if on_moved is not None:
                try:
                    on_moved(report)
                except Exception:
                    logger.warning(
                        "BF-1080: the on_moved call for fault %s raised; the move stands",
                        report.id, exc_info=True,
                    )
            if cancelled is not None:
                raise cancelled
            return report
```

(`Callable` is imported already: `fault_report.py:44`.)

### Section 2: `src/probos/routers/faults.py`

**P-RTR-1** (D2; `:10-12`, the import)

SEARCH:
```python
import logging
from dataclasses import replace
from typing import Annotated, Any, Literal, Protocol, cast
```

REPLACE:
```python
import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Annotated, Any, Literal, Protocol, cast
```

**P-RTR-2** (D2; `:124-127`, the `FaultWriter` protocol)

SEARCH:
```python
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False, durable: bool = False,
    ) -> FaultReport | None: ...
```

REPLACE:
```python
    async def resolve(
        self, signature_or_id: str, *, status: FaultStatus, resolution: str = "",
        expect_open: bool = False, durable: bool = False,
        on_moved: Callable[[FaultReport], None] | None = None,
    ) -> FaultReport | None: ...
```

**P-RTR-3** (D2; `:338-342`, the route's docstring)

SEARCH:
```python
    BF-1058 (#2116 R1): the order is written before it takes effect (``durable=True``). A write
    that fails answers 503 ``fault_resolution_not_written``: the fault stays open in the store and
    on disk, nothing is audited and no ``FAULT_RESOLVED`` is emitted, so the order can be sent
    again.
    """
```

REPLACE:
```python
    BF-1058 (#2116 R1): the order is written before it takes effect (``durable=True``). A write
    that fails answers 503 ``fault_resolution_not_written``: the fault stays open in the store and
    on disk, nothing is audited and no ``FAULT_RESOLVED`` is emitted, so the order can be sent
    again.

    BF-1080 (#2143 D2): the order is audited by the store's ``on_moved`` call, once, when the record
    moves. A request cancelled while its write is in flight is held until the write ends: when the
    write committed the record moves and the order is audited before the cancellation is raised;
    when the write failed nothing moves and nothing is audited. A request cancelled before its
    write starts takes no effect and is not audited.
    """
```

**P-RTR-4** (D2; `:352-354`, the call)

SEARCH:
```python
            found.id, status=body.status, resolution=f"Captain: {body.reason}", expect_open=True,
            durable=True,
        )
```

REPLACE:
```python
            found.id, status=body.status, resolution=f"Captain: {body.reason}", expect_open=True,
            durable=True,
            on_moved=lambda fault: _audit_resolution(
                runtime, fault, status=body.status, reason=body.reason,
            ),
        )
```

**P-RTR-5** (D2; `:367-369`, the post-return audit removed)

SEARCH:
```python
    logger.info("BF-1010: the Captain moved fault %s to %s", moved.id, body.status)
    _audit_resolution(runtime, moved, status=body.status, reason=body.reason)
    response.headers["Cache-Control"] = "no-store"
```

REPLACE:
```python
    logger.info("BF-1010: the Captain moved fault %s to %s", moved.id, body.status)
    response.headers["Cache-Control"] = "no-store"
```

### Section 3: `tests/test_bf1058_fault_resolution_durable.py`

**P-TST-1** (all items; `:9-10`, module docstring)

SEARCH:
```python
BF-1067 (#2143 D1, D4): the fault store's start pass also dismisses with ``durable=True``, and an
order cancelled twice raises the first cancellation.
```

REPLACE:
```python
BF-1067 (#2143 D1, D4): the fault store's start pass also dismisses with ``durable=True``, and an
order cancelled twice raises the first cancellation.

BF-1080 (#2143 D2, D5, K8, K9): ``on_moved`` and the route's audit of a cancelled order, a COMMIT
SQLite itself refuses, a write task cancelled after its COMMIT, a start cancelled during its pass,
and the store's refusal line, which names no order.
```

**P-TST-2** (D2, K8; `:32-42`, imports)

SEARCH:
```python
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
```

REPLACE:
```python
import aiosqlite
import httpx
import pytest
from fastapi import Response

from probos import fault_report as fault_report_module
from probos.api import create_app
from probos.config import SystemConfig
from probos.events import EventType
from probos.fault_detection import ToolFaultObserver
from probos.fault_issue_filings import FilingUnavailable
from probos.fault_report import FaultReport, FaultReportStore, FaultResolutionNotWritten
from probos.routers.faults import FaultResolutionRequest, record_fault_resolution
from probos.security.audit import AuditLog
```

**P-TST-3** (K8; `:155-171`, `_CommitGate` gains `write_only`, default off)

SEARCH:
```python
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
```

REPLACE:
```python
    the write is held with its UPDATE run and not committed, and with ``refuse`` the gate then
    raises in place of the COMMIT (an injected COMMIT failure; the ROLLBACK ``fault_transaction``
    runs next is real). The store's connection is an unwrapped ``aiosqlite.Connection``.

    BF-1080 (#2143 K8): with ``write_only`` a COMMIT made by any task but the store's resolution
    write passes straight through, so the gate holds the start pass's write, not the start's own
    schema COMMIT.
    """

    def __init__(
        self, monkeypatch: pytest.MonkeyPatch, *, after: bool, refuse: bool = False, write_only: bool = False,
    ) -> None:
        self.reached = asyncio.Event()
        self.release = asyncio.Event()
        original = aiosqlite.Connection.commit

        async def _commit(conn: aiosqlite.Connection) -> None:
            task = asyncio.current_task()
            other = write_only and (task is None or task.get_name() != _HeldCancellations.WRITE)
            if self.reached.is_set() or other:
                await original(conn)
                return
```

**P-TST-4** (K9; `:489-494`, the start-pass test's ERROR check made exact)

SEARCH:
```python
    assert len(warned) == 1 and "its write was refused" in warned[0]
    assert any(
        r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault_id in r.getMessage()
        for r in caplog.records
    )
    assert _rows(db) == {fault_id: OPEN}
```

REPLACE:
```python
    assert len(warned) == 1 and "its write was refused" in warned[0]
    refused = [
        r.getMessage() for r in caplog.records
        if r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault_id in r.getMessage()
    ]
    # BF-1080 (#2143 K9): the store's line names no order; the start pass is the caller here.
    assert len(refused) == 1 and "order" not in refused[0]
    assert _rows(db) == {fault_id: OPEN}
```

**P-TST-5** (D2, D5, K8; `:621-627`, the last test; the new tests follow it)

SEARCH:
```python
async def test_another_store_error_still_answers_fault_store_unavailable(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        rig.runtime.fault_report_store = _ResolveRaises(rig.store)
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_store_unavailable"})
        assert _state(rig.fault) == OPEN and _audited(rig) == []
```

REPLACE:
```python
async def test_another_store_error_still_answers_fault_store_unavailable(tmp_path: Path) -> None:
    db = tmp_path / "faults.db"
    async with _rig(db, refuse=False) as rig:
        rig.runtime.fault_report_store = _ResolveRaises(rig.store)
        response = await _order(rig)
        assert (response.status_code, response.json()) == (503, {"detail": "fault_store_unavailable"})
        assert _state(rig.fault) == OPEN and _audited(rig) == []


# -- BF-1080 (#2143 D2, D5, K8) -------------------------------------------------------------------


class _ForeignKeysOn:
    """BF-1080 (#2143 D5, G1): a ``ConnectionFactory`` whose connection enforces foreign keys.

    The store's own factory keeps SQLite's default (no enforcement), so a deferred foreign key can
    make SQLite refuse a COMMIT only on a connection opened this way.
    """

    async def connect(self, db_path: str, *, read_only: bool = False) -> Any:
        conn = await aiosqlite.connect(db_path)
        await conn.execute("PRAGMA foreign_keys = ON")
        return conn


def _defer_a_violation_to_the_commit(db: Path) -> None:
    """Each status UPDATE inserts a child row whose deferred foreign key has no parent."""
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(
            "CREATE TABLE bf1080_parent (id INTEGER PRIMARY KEY);"
            "CREATE TABLE bf1080_child (parent INTEGER REFERENCES bf1080_parent(id) "
            "DEFERRABLE INITIALLY DEFERRED);"
            "CREATE TRIGGER bf1080_defer AFTER UPDATE OF status ON fault_reports "
            "BEGIN INSERT INTO bf1080_child (parent) VALUES (1); END;"
        )


def _stop_deferring(db: Path) -> None:
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("DROP TRIGGER bf1080_defer")
        conn.commit()


@pytest.mark.parametrize("durable", [True, False])
async def test_on_moved_sees_the_moved_record_once_after_its_event(tmp_path: Path, durable: bool) -> None:
    """BF-1080 (#2143 D2): ``on_moved`` runs once, with the record moved and its event emitted."""
    store, fault, events = await _filed(tmp_path / "faults.db")
    seen: list[tuple[bool, tuple[str, str, float | None], int]] = []

    def _moved(report: FaultReport) -> None:
        seen.append((report is fault, _state(report), len(events.resolved())))

    try:
        moved = await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
            durable=durable, on_moved=_moved,
        )
        assert moved is fault
        assert seen == [(True, ("dismissed", "Captain: r", fault.resolved_at), 1)]
        again = await store.resolve(
            fault.id, status="repaired", resolution="Captain: again", expect_open=True,
            durable=durable, on_moved=_moved,
        )
        assert again is None and len(seen) == 1  # nothing moved, so nothing is reported
    finally:
        await store.stop()


async def test_on_moved_is_not_called_when_the_write_is_refused(tmp_path: Path) -> None:
    """BF-1080 (#2143 D2): a refused write moves nothing, so ``on_moved`` is not called."""
    store, fault, events = await _filed(tmp_path / "faults.db", refuse=True)
    seen: list[FaultReport] = []
    try:
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
                durable=True, on_moved=seen.append,
            )
        assert seen == [] and _state(fault) == OPEN and events.seen == []
    finally:
        await store.stop()


async def test_a_raising_on_moved_leaves_the_move_standing(tmp_path: Path, caplog: Any) -> None:
    """BF-1080 (#2143 D2): an error from ``on_moved`` is logged; the record, the row and the event stand."""
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    caplog.set_level(logging.WARNING, logger="probos.fault_report")

    def _raises(report: FaultReport) -> None:
        raise RuntimeError("BF1080_ON_MOVED_SENTINEL")

    try:
        moved = await store.resolve(
            fault.id, status="dismissed", resolution="Captain: r", expect_open=True,
            durable=True, on_moved=_raises,
        )
        assert moved is fault and (fault.status, fault.resolution) == ("dismissed", "Captain: r")
        assert [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {fault.id: ("dismissed", "Captain: r", fault.resolved_at)}
    assert any(
        r.levelno == logging.WARNING and "BF-1080" in r.getMessage() and fault.id in r.getMessage()
        for r in caplog.records
    )


@pytest.mark.parametrize(
    ("after", "refuse"), [(True, False), (False, True)],
    ids=["after-the-commit", "before-a-refused-commit"],
)
async def test_an_order_cancelled_after_its_write_ended_is_audited_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, after: bool, refuse: bool,
) -> None:
    """BF-1080 (#2143 D2): the route audits through ``on_moved``, so a cancelled route still audits what took effect.

    The route is awaited as a coroutine with its dependencies passed, as FastAPI calls it once they
    are met, so the cancellation reaches the route itself. How a client's disconnect reaches it
    through the ASGI stack is not what this test drives.
    """
    db = tmp_path / "faults.db"
    store, fault, events = await _filed(db)
    runtime = _runtime(store)
    gate = _CommitGate(monkeypatch, after=after, refuse=refuse)
    order = asyncio.create_task(record_fault_resolution(
        body=FaultResolutionRequest(status="dismissed", reason="seen once"), response=Response(),
        fault_id=fault.id, runtime=runtime, _captain=None,
    ))
    try:
        await gate.holding(order)
        order.cancel()
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await order
        entries = [e for e in runtime.audit_log.entries if e.category == "fault_resolution"]
        if refuse:
            assert _state(fault) == OPEN and entries == [] and events.seen == []
        else:
            assert (fault.status, fault.resolution) == ("dismissed", "Captain: seen once")
            assert len(entries) == 1
            assert json.loads(entries[0].detail) == {
                "v": 1, "by": "captain", "fault_id": fault.id, "signature": fault.signature,
                "tool_id": "browser", "status": "dismissed", "reason": "seen once",
            }
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][0] == ("open" if refuse else "dismissed")


async def test_a_start_cancelled_during_its_start_pass_shuts_its_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1080 (#2143 K8): the start pass runs inside the start's guard, so a cancellation there shuts the connection."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**CALLER_INPUT)).id
    finally:
        await first.stop()
    shut: list[aiosqlite.Connection] = []
    original_close = aiosqlite.Connection.close

    async def _close(conn: aiosqlite.Connection) -> None:
        shut.append(conn)
        await original_close(conn)

    monkeypatch.setattr(aiosqlite.Connection, "close", _close)
    gate = _CommitGate(monkeypatch, after=True, write_only=True)
    store = FaultReportStore(str(db))
    start = asyncio.create_task(store.start())
    try:
        await gate.holding(start)  # the pass's write is held after its real COMMIT
        start.cancel()
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await start
        assert len(shut) == 1  # the start shut the connection it opened
        with pytest.raises(FilingUnavailable):
            await store.issue_filings.get("a" * 64)
    finally:
        gate.release.set()
        await asyncio.wait({start})
        await store.stop()
    assert len(shut) == 1  # stop after the cancelled start shuts nothing twice
    assert _rows(db)[fault_id][:2] == ("dismissed", fault_report_module.CALLER_INPUT_RECLASSIFIED)


async def test_a_commit_sqlite_refuses_leaves_the_fault_as_it_was(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1080 (#2143 D5, G1): SQLite itself refuses the COMMIT after the UPDATE ran; nothing is injected at the COMMIT."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**REAL)).id
    finally:
        await first.stop()
    _defer_a_violation_to_the_commit(db)
    events = _Events()
    store = FaultReportStore(str(db), connection_factory=_ForeignKeysOn(), emit_event=events)
    await store.start()
    refusals: list[str] = []
    original = aiosqlite.Connection.commit

    async def _recording(conn: aiosqlite.Connection) -> None:
        try:
            await original(conn)
        except sqlite3.IntegrityError as exc:
            refusals.append(str(exc))
            raise

    monkeypatch.setattr(aiosqlite.Connection, "commit", _recording)
    try:
        fault = store.get(fault_id)
        assert fault is not None and _state(fault) == OPEN
        with pytest.raises(FaultResolutionNotWritten):
            await store.resolve(
                fault_id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
            )
        assert refusals == ["FOREIGN KEY constraint failed"]  # premise: SQLite refused the COMMIT, not the UPDATE
        assert _state(fault) == OPEN and store.list_open() == [fault] and events.seen == []
        assert _rows(db) == {fault_id: OPEN}
        _stop_deferring(db)  # takes the write lock, so the refused transaction was rolled back
        moved = await store.resolve(
            fault_id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
        )
        assert moved is fault and [d["status"] for d in events.resolved()] == ["dismissed"]
    finally:
        await store.stop()
    assert _rows(db) == {fault_id: ("dismissed", "Captain: r", fault.resolved_at)}


async def test_a_write_cancelled_after_its_commit_raises_the_cancellation_and_the_row_stands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """BF-1080 (#2143 D5, G2): the write task itself is cancelled once its COMMIT has completed.

    A recorded limit, not a guarantee: the record in memory stays as it was (``open``) while the
    row reads ``dismissed`` until the next start, and this test asserts neither the record nor the
    events. It pins what holds: the caller gets the cancellation, not ``FaultResolutionNotWritten``
    (the row is written, so "not written" would be false), and the next start reads the row.
    """
    db = tmp_path / "faults.db"
    store, fault, _ = await _filed(db)
    gate = _CommitGate(monkeypatch, after=True)
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    order = asyncio.create_task(store.resolve(
        fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
    ))
    try:
        await gate.holding(order)
        assert _rows(db)[fault.id][0] == "dismissed"  # premise: the COMMIT has completed
        writes = [t for t in asyncio.all_tasks() if t.get_name() == _HeldCancellations.WRITE]
        assert len(writes) == 1  # premise: the store's write task, held at the gate
        writes[0].cancel()
        with pytest.raises(asyncio.CancelledError):
            await order
        assert not any("BF-1058" in r.getMessage() for r in caplog.records)
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db)[fault.id][:2] == ("dismissed", "Captain: r")
    assert await _open_after_restart(db) == []
```

### Section 4: `docs/development/fault-visibility.md`

**P-DOC-1** (D2; `:68-69`)

SEARCH:
```
failures and answer 200: a store with no database file (cache-only), which keeps nothing across a
restart, and a fault with no row (it was held in memory only, after its own write failed).
```

REPLACE:
```
failures and answer 200: a store with no database file (cache-only), which keeps nothing across a
restart, and a fault with no row (it was held in memory only, after its own write failed).

BF-1080: the audit entry is appended inside the store's move, once, when the record moves. A request
cancelled while its write is in flight is held until the write ends: when the write was accepted
the record moves and the order is audited before the cancellation is raised; when the write was
refused nothing moves, the fault stays open and nothing is audited. A request cancelled before its
write starts takes no effect and is not audited. One gap remains: a write task that is itself
cancelled after its COMMIT (only a loop being torn down does that) leaves the row moved and the
record in memory open until the next start, with no event and no audit entry.
```

(The added paragraph holds none of the barred words; the two lines before it are the base's text.)

## 7. Mutation table (to execute; not run)

| # | Item | Mutant (on the overlay of section 6) | Killers (read: each named assertion fails) |
|---|---|---|---|
| M1 | D2 | P-FLT-6: delete the `if on_moved is not None:` block | D2a x2 (`[] == [(True, ...)]`); D2d after-the-commit (`0 == 1`); `test_bf1010...::test_the_captain_moves_a_real_fault_with_a_reason_and_it_leaves_the_bridge_list` x2 (`len(entries) == 1`); `test_the_order_is_taken_once_the_write_is_accepted_again` |
| M2 | D2 | P-FLT-6: move the `on_moved` block below `if cancelled is not None: raise cancelled` | D2d after-the-commit only (`0 == 1`): the one property D2 adds |
| M3 | D2 | move the `on_moved` block to just after `settled = status in ("repaired", "dismissed")` (before the write and the move) | D2b (`seen == []` false: called for a refused write); D2a (state `OPEN` at the call) |
| M4 | D2 | P-FLT-6: the `on_moved` block above `self._emit_fault(...)` | D2a x2 (events seen at the call `0`, not `1`) |
| M5 | D2 | P-FLT-6: drop the `try/except Exception` around `on_moved(report)` | D2c (`RuntimeError: BF1080_ON_MOVED_SENTINEL` leaves `resolve`) |
| M6 | D2 | P-RTR-4: delete the `on_moved=...` argument | D2d after-the-commit; `test_bf1010...::test_the_captain_moves...` x2 (`len(entries) == 1`) |
| M7 | D2 | P-RTR-5 reverted (the post-return `_audit_resolution(...)` kept with `on_moved`) | `test_bf1010...::test_the_captain_moves...` x2 and `test_the_order_is_taken_once_the_write_is_accepted_again` (`len(entries) == 1` with 2) |
| M8 | K8 | P-FLT-1/2 reverted (the pass back after the guard) | K8 (`assert 0 == 1`) |
| M9 | K8 | `except (Exception, asyncio.CancelledError):` in `start()` -> `except Exception:` | K8; `tests/test_ad1206_issue_filing_store.py::test_cancelled_start_closes_and_leaves_unbound` |
| M10 | K9 | P-FLT-5: `"stays %s and the move is refused"` -> `"stays %s and the order is refused"` | K9 (`"order" not in refused[0]`) |
| M11 | D5 G2 | `fault_report.py`: `                except Exception as exc:` (after `write.result()`) -> `                except BaseException as exc:` | G2 (`FaultResolutionNotWritten` leaves `pytest.raises(asyncio.CancelledError)`); no other known killer: T13 never cancels the write task |
| M12 | D5 G1 | `fault_issue_filings.py:124`: `await connection.execute("ROLLBACK")` -> `pass` | G1 (`_stop_deferring` waits on the reserved lock and fails with `database is locked` after sqlite3's 5 s default timeout); also `test_the_order_is_taken_once_the_write_is_accepted_again` (the UPDATE path) |

**Equivalent:** none known. **Totals:** 12 to kill. BF-1058's and BF-1067's mutants stand: no line they mutate is changed except the message of P-FLT-5, whose readers match `BF-1058` and the id only. One campaign of record on the overlay of section 6 against base `a5d62fd2`, with the sha256 of the two source files and the test file; a Builder whose files match does not repeat it. Test set: `tests/test_bf1058_fault_resolution_durable.py tests/test_bf1010_fault_resolution.py tests/test_ad1206_issue_filing_store.py`. M12 costs about 5 s per killed case.

## 8. What This Does NOT Change

- `_cancellation_held`, `_write_resolution`, `fault_transaction`, the four hold helpers (D3 stays open).
- The record in memory after a write task cancelled past its COMMIT (G2's limit, follow-up F1).
- The start pass's and repair verification's calls of `resolve` (neither passes `on_moved`); the start pass writes no audit entry.
- The audit entry's shape and category, the `FAULT_RESOLVED` payload, the route's status codes and bodies, `_captain_order`, the ASGI disconnect path.
- No schema, config field, event type or new module.

## 9. Acceptance Criteria

1. Section 6 applies to base `a5d62fd2` and, as Revision 2 measured, to `2c8c44492`: every SEARCH once. After the build `git status` shows only the four files in the header (plus this prompt and the trackers in their own commits).
2. Red-first (section 6's test edits on the base `src`): 57 cases, 7 red (D2a x2, D2b, D2c, D2d after-the-commit, K8, K9), 50 green; each red fails as section 5 says.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M12 (section 7).
5. `FaultReportStore` stays at 15 direct methods and under 500 lines (section 10: 459 lines at the base, 476 predicted).
6. `uvx ruff check src/probos/fault_report.py src/probos/routers/faults.py tests/test_bf1058_fault_resolution_durable.py` reports no new finding. `scripts/check_architecture_principles.py --check` reports nothing new; `scripts/check_store_registry.py` passes (no store added).
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (6 entries, all files, no node id): `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1058_fault_resolution_durable.py tests/test_bf1010_fault_resolution.py tests/test_ad1206_issue_filing_store.py tests/test_ad1279_fault_finds_its_trace.py tests/test_ad1169_fault_reports.py tests/test_ad1173_repair_verification.py -q -n 0`

Expected: 57 cases in the first file; the base counts of the other five unchanged.

## 10. Verified Against Codebase (2026-12-15, `a5d62fd2`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
grep -n "^class |^    (async )?def |_cancellation_held|_audit_resolution|and the order is refused|dismiss_caller_input_faults|FaultResolutionNotWritten" src/probos/fault_report.py
  579: async def dismiss_caller_input_faults(store: "FaultReportStore") -> int:
  632: class FaultResolutionNotWritten(RuntimeError):
  654: async def _cancellation_held(write: asyncio.Task[None]) -> asyncio.CancelledError | None:
  673: class FaultReportStore:
  682 705 715 761 791 800 813 916 971 997 1016 1091 1099 1102 1110: the 15 direct methods
  759:         await dismiss_caller_input_faults(self)
  1065:                        "stays %s and the order is refused", report.id, status, report.status,
wc -l src/probos/fault_report.py   1131  (FaultReportStore: 673-1131, span 459; +17 lines in section 6 -> 476)
Read fault_report.py:575-813    the pass (call :611-614, except :615-621), _write_resolution :636-651, hold :654-670, __init__ :682-703, start :715-759 (guard :732-757, pass :758-759)
Read fault_report.py:1010-1131  resolve :1016-1089 (durable :1051-1069, task name :1057, error line :1063-1066, move :1070-1074, default write :1075-1085, emit :1086, raise :1087-1088), _emit_fault :1110-1131
grep -n "^from|^import|Callable" src/probos/fault_report.py
  44: from typing import TYPE_CHECKING, Any, Callable, Literal
grep -n "_audit_resolution|durable=True|FaultResolutionNotWritten" src/
  routers/faults.py:21 (import), :173 (def), :353 (durable=True), :355 (except), :368 (the audit call)
Read routers/faults.py:88-195, :323-370   FaultResolutionRequest strips the reason (:89-96); FaultWriter :121-127; _store :145-149; _AUDIT_CATEGORY :155; route :323-370
grep -n "^from|^import" src/probos/routers/faults.py   :9-12 stdlib (no Callable), :14-23
grep -n "def append|class AuditLog" src/probos/security/audit.py
  168:     def append(self, *, category: str, detail: str) -> AuditEntry:   (sync; schedules persistence :206)
Read src/probos/fault_issue_filings.py:106-130   FilingUnavailable :106; fault_transaction :110-130 (BEGIN IMMEDIATE, commit, ROLLBACK on BaseException, raise)
Read src/probos/storage/sqlite_factory.py   connect :18-38, aiosqlite.connect(target, uri=read_only) only
grep -n "async def (close|commit)\(" d:/ProbOS/.venv/Lib/site-packages/aiosqlite/core.py   191: commit, 199: close
Read d:/ProbOS/.venv/pyvenv.cfg   version_info = 3.12.13
grep -n "FaultReportStore|fault_report_store" src/probos/startup/   communication.py:673-680 (local, start, then returned :1004); shutdown.py:431
grep -n "\.resolve\([^)]*status=|\.resolve\(\s*$" src/   fault_report.py:611, routers/faults.py:351, cognitive/repair_verification.py:266 (+2 unrelated resolvers)
Read tests/test_bf1058_fault_resolution_durable.py:1-235, :400-627   helpers, T13 :403-458, start-pass test :461-497, route rig :503-533, route tests :536-627
Read tests/test_bf1010_fault_resolution.py:60-150, :205-259, :300-330, :380-447   _Snapshot :83-95, audit shape :318-323, unaudited order :435-447
Read tests/test_ad1206_issue_filing_store.py:460-533   failed and cancelled start
Read tests/test_ad1279_fault_finds_its_trace.py:615-674   start guard close counts
Read docs/development/fault-visibility.md:50-75
Read scripts/check_architecture_principles.py:155, :187-188, :557-570   src only; span = end_lineno - lineno + 1; triggers when > 500 or > 15
git ls-files --eol (the four files)   i/lf w/crlf
git diff --stat 798d32bf HEAD -- (the four files and test_bf1010)   empty
WebFetch sqlite.org/foreignkeys.html   "The following COMMIT fails ... The transaction remains open."; enforcement off by default, per connection
gh issue view 2143 --json body   D2, D5, K8, K9 as quoted in section 1; comment 7727581141 (wave 5, BF-1080 = D2, D5, K8, K9)
```

## 11. Absence Verified (2026-12-15)

```
CLAIM: the fault store's connection enforces no foreign key
RUN:   Grep "foreign_keys" src/probos/   (25 hits)
FOUND: none in fault_report.py, fault_issue_filings.py or storage/sqlite_factory.py
HOLDS: yes; the pattern is the pragma's own name in either spelling ("foreign_keys = ON", "foreign_keys=ON")

CLAIM: nothing in src, tests, docs or config matches the refusal line's "order is refused"
RUN:   Grep "fault_report\.py|routers/faults\.py|...|AD-1279: opening|and the order is refused|order is refused" over src, tests, scripts, config, docs
FOUND: fault_report.py:1065 only (plus path labels: fixtures/ad1346_store_census.py:130, test_bf776:519 docstring, docs path mentions)
HOLDS: yes

CLAIM: the name on_moved is free, and no Protocol or test mirrors resolve's signature except FaultWriter
RUN:   Grep "FaultWriter|FaultReader|on_moved|inspect\.signature\(.*resolve" over src, tests, docs, config, scripts
FOUND: routers/faults.py:113,121,145,226,248,343; "on_moved" only inside unrelated identifiers (test_ad1196:1395 "attestation_moved", test_ad1378:112 "function_moved")
HOLDS: yes

CLAIM: no test stubs the fault store's resolve except _Snapshot and _ResolveRaises
RUN:   Grep "def resolve|resolve = |\.resolve = " in the fault test files; earlier enumeration of "async def resolve\(" over tests/ (BF-1067 section 11)
FOUND: test_bf1010:92, test_bf1058:617; test_ad1205_fault_paths:1502 wraps resolve_exhausted_turn (unrelated)
HOLDS: yes

CLAIM: only the two tests read the fault_resolution audit category
RUN:   Grep "\"fault_resolution\"|'fault_resolution'" over src, ui/src, tests, scripts
FOUND: routers/faults.py:155 (the constant), test_bf1010:137, test_bf1058:533
HOLDS: yes; a quoted literal would be found; the generic audit readers (verify_chain, persistence) read every category

CLAIM: no test or tool reads the fault-visibility doc or the two source files as text
RUN:   Grep "fault-visibility" (whole repo: prompts, PROGRESS, DECISIONS, ui test ids only); Grep "getsource|read_text\(|\?raw" in the fault test files
FOUND: no reader of the doc; no source scan of fault_report.py or routers/faults.py
HOLDS: yes

CLAIM: the startup wiring has no rollback that would shut a store whose start raised
RUN:   Grep "rollback|_opened|started_stores|register_for_rollback|on_failure" src/probos/startup/communication.py
FOUND: nothing
HOLDS: yes; the store is a local until start() returns (communication.py:675-680)

CLAIM: no existing test cancels the write task or finds it by name
RUN:   Grep "all_tasks|get_name\(\)|FOREIGN KEY|DEFERRABLE|foreign_keys" in the five fault test files
FOUND: test_bf1058:211 (_HeldCancellations matches the name on asyncio.wait's argument only)
HOLDS: yes

CLAIM: FaultReportStore is not baselined in the architecture check
RUN:   Grep "fault_report|routers/faults" docs/development/architecture-baseline.yaml
FOUND: nothing
HOLDS: yes

CLAIM: BF-1080 is unused
RUN:   Glob prompts/bf-10[78]*; git log --all --oneline -i --grep=BF-1080
FOUND: BF-1070 to BF-1077 prompts only; nothing
HOLDS: yes
```

**Not verified (bridge limits):** no Python or pytest was run, so the AST census, the red-first count, the G1 error text and every killer of section 7 are predictions from the code read. Callers of `resolve` were enumerated by grep, not by an AST scan: a call through a module constant or a `getattr` would be missed (probe 2).

## 12. Check again at build time (probes for the orchestrator)

1. **Class span by AST:** `FaultReportStore` 459 lines / 15 direct methods at the base, 476 / 15 at the head. A span over 500 or a 16th method fails the architecture check: report it.
2. **Callers by AST:** every `ast.Call` in `src/` whose function is an attribute `resolve` with a keyword `on_moved`: exactly `routers/faults.py`. Every call that passes `**kwargs` to a fault store's `resolve`: none in `src/`. Another hit is an unlisted consumer.
3. **Red-first:** section 6's test edits on the base `src`, `pytest tests/test_bf1058_fault_resolution_durable.py -q -n 0`: 7 failed, 50 passed, each red as section 5 says. A D2d refused-cell or G1/G2 red at the base means a premise is wrong.
4. **G1 premise:** at the head, G1's `refusals == ["FOREIGN KEY constraint failed"]`. If it fails with `[]` and `DID NOT RAISE`, the pragma did not apply on the injected connection and G1 proves nothing: report it, do not weaken it.
5. **Static checks:** `scripts/check_architecture_principles.py --check` (no new row) and `scripts/check_store_registry.py` (passes).

## 13. Prior Art and Blind Spots

**Prior art.** Internal: BF-1058's contract (the hold, G1, G2, follow-up 3), BF-1067's (follow-ups F1, F2, which became K8 and K9) and AD-1343's `agent_stop.py` hold. External: none sought beyond the SQLite foreign-key page; this is ProbOS plumbing. The callback-at-the-commit-point shape is the one Django's `transaction.on_commit` uses (a hook registered by the caller and run by the owner of the transaction once it is durable); adopted in its smallest form, one optional callable, because the store, not the route, knows whether this request moved the record. `docs/research/reference-projects.md`: not consulted (no design reference applies to a store's audit hook); considered, deferred.

**Blind spots:**
- The audit append now runs under the observer's transition lock. `AuditLog.append` is synchronous and may call its `emit_event` synchronously; `_emit_fault` already runs there, so a listener that re-entered the store's transition would already deadlock today.
- A client disconnect may not cancel the route coroutine at all under the installed Starlette; D2 holds either way (an uncancelled route audits through `on_moved` as before).
- After K8, a cancellation during the pass logs the guard's ERROR line, whose reason ("a store with an empty cache would re-file ...") does not describe a cancellation (follow-up F2).
- G2's record in memory: recorded limit (follow-up F1).

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of the fault store's audit and start slice: the fault store audits a cancelled order and shuts a cancelled start (Refs #2143)` (this file).
2. `#2143: the Captain's fault order is audited where the record moves, a start cancelled in its pass gives up its connection, and two gaps get tests (Refs #2143)` (the two source files, the test file, the doc).
3. `#2143: the tracker entries of the fault store's audit and start slice (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1080 (2026-12-15), #2143 D2, D5, K8 and K9 -- a cancelled Captain order on a fault is audited when it took effect, and a start cancelled in its pass gives up its connection.**
- **Cause.** The Captain's fault route appended its audit entry only after the store's move returned, so a request cancelled after its write committed took effect (record, row, event) with no audit entry. A start cancelled during the fault start pass left its database connection open, because the pass ran after the start's guarded block. The store's refusal line said "the order is refused" when the start pass was the caller. Two gaps had no test: a COMMIT that SQLite itself refuses, and a write task cancelled after its COMMIT.
- **Change.** The store's move takes an optional `on_moved` call, made once after the record moves and its event is emitted and before a held cancellation is raised; the route audits there, with the entry's shape unchanged. The start pass runs inside the start's guard. The refusal line says "the move is refused". New tests cover a deferred foreign key that makes SQLite refuse the COMMIT, and a write task cancelled after its COMMIT (the caller gets the cancellation and the next start reads the row; the record in memory stays open until then, a recorded limit). Contract `prompts/bf-1080-fault-start-pass-cancel-audit-and-error-line.md`.
- **The Captain sees.** Nothing new while requests complete. An order whose request is cancelled after its write committed now leaves its audit entry.
- **Recorded, not done.** D3 of #2143 (the four hold helpers); the record in memory after a write task cancelled past its COMMIT; the start guard's error wording for a cancellation.
- Tests `tests/test_bf1058_fault_resolution_durable.py` (21; 57 collected): seven new, one extended.
```

DECISIONS.md entry:
```
### BF-1080 -- the Captain's fault order is audited where the record moves (2026-12-15, #2143 D2)
- **The rule.** The fault store's move method takes an optional `on_moved` call, made once with the record after it has moved and its fault-moved event is emitted, before a held cancellation is raised, and never when nothing moved; an error from it is logged and the move stands. The Captain's route audits through it, so every order that takes effect is audited exactly once, including one whose request is cancelled after its write committed.
- **Why.** The store already holds a caller's cancellation until the write has ended and settles the record to it; the move is the one point that knows whether this request took effect.
- **Rejected.** A fifth copy of the cancellation hold in the route (four exist already); auditing after a cancellation when the record reads the order's status (a concurrent identical order, or a cancellation while waiting for the store's lock, would be audited as this request); accepting the gap (the row keeps the reason, but the hash-chained audit log would miss an order that took effect); handing the audit log to the store (it also serves the start pass and repair verification, which write no Captain audit entry).
```

Public text check: the two entries, the doc paragraph and the three subjects are ASCII, hold none of the barred words in any form (the event is named "fault-moved event", not by its enum name), carry no angle-bracket placeholder, and no subject carries an `AD-` or `BF-` token.

**The PR:** the pull request of the batch this slice gates with (the Architect's order consult of 2026-12-15 put it with slices A and B of wave 4; the pull request names the batch), for example `#2143 wave 4: the composed department follows the ontology, the readers take it, and the fault store audits a cancelled order` (no `BF-` token). Body: `Refs #2143`, what this slice proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** After a write task cancelled past its COMMIT (G2), the record in memory stays `open` while the row reads `dismissed` until the next start. Only a loop being torn down cancels that task, so the cache dies with the process; recorded on #2143 with D5.
- **F2 (P4).** `start()`'s guard logs "failed after connecting ... because a store with an empty cache would re-file every recurring fault as new" for a cancellation during the start pass too; a wording that covers a cancellation would read better. No test pins the text.
- **D3 of #2143** stays open: the four cancellation-hold helpers.

## Revision 1 (2026-12-15, by the orchestrator, after review round 1: the prose of two blocks corrected; no code, test or design change)

1. **F1 (P2, a claim of the new text).** The route's docstring (P-RTR-3) and the documentation paragraph (P-DOC-1) said that a request cancelled before its write was accepted, or whose write was refused, "is not audited and leaves the fault open". The reviewer held the real write before its COMMIT, cancelled the route, and let the COMMIT through: the store holds the cancellation until the write ends, the write committed, and the record moved, `FAULT_RESOLVED` was emitted and one audit entry was written (the base did the same move with no entry). So cancellation before the COMMIT does not leave the fault open. Both blocks now say what the code does: a request cancelled while its write is in flight is held until the write ends (audited when the write committed, nothing moves and nothing is audited when it failed); a request cancelled before its write starts, while it waits for the store's transition lock, takes no effect and is not audited; and the documentation paragraph now also names the gap that remains (G2: a write task cancelled itself after its COMMIT, which only a loop being torn down does: the row is moved, the record in memory stays open until the next start, no event and no audit entry). The commit messages say the same. Nothing else changed: the code of every block, the tests, the mutation table and the numbers are as in the first version.

## Revision 2 (2026-12-15, by the orchestrator, after review round 2 (READY, no finding) and the Architect's order consult: the base moves, the slice gates with other slices, and the build results are measured; no code, test or design change)

- **Grouping and base.** Wave 4's slice C (BF-1077) left the stack at its round-three brake (comment 7731736552 on #2143), and the Architect's order consult of 2026-12-15 (10:40Z) regrouped the remaining slices of the issue into gates of up to three: this slice gates with slices A and B of wave 4 (BF-1075 and BF-1076), not with BF-1078 and BF-1079. The header, the commit subjects (no wave number now) and the PR line say so. The measurements below ran on `2c8c44492` (main `798d32bf` plus wave 3 plus those two slices); `git diff --stat 798d32bf 2c8c44492` over the four files this slice touches is empty, and the files are byte-identical to the drafting base `a5d62fd2`'s.
- **The oracle** applies section 6 to `2c8c44492` as 17 edits in 4 files, none of them a new file (the extended test file is one); every SEARCH occurs once; the build lab holds the emit's files (laid with the repository's line endings) on that base.
- **Red-first** (the extended file with its test edits laid on the base `src`): 7 failed, 50 passed of 57. The seven are D2a (two cases), D2b, D2c, D2d after the commit, K8 and K9, as acceptance criterion 2 predicts; all 57 pass at the head.
- **The campaign** (control: 219 cases over the three files of the test set, 0 failed): all 12 mutants are killed and every named killer failed. Cases failed per mutant: M1 10, M2 1, M3 9, M4 2, M5 1, M6 7, M7 4, M8 1, M9 2, M10 1, M11 1, M12 28.
- **The focused command** (6 files) passes at `-n 0`: 302 passed in 19 s.
- **Size.** `src` +31 -4 in two files (`fault_report.py` +20 -3, `routers/faults.py` +11 -1); the documentation +8 in `fault-visibility.md`; tests +285 -6 in `tests/test_bf1058_fault_resolution_durable.py`. `FaultReportStore` is `:673-1131` (459 lines, 15 direct methods) at the base and `:673-1148` (476 lines, 15) at the head, as section 10 predicts. The architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`.

**The next review (round 3, a delta review) re-checks:** that the code, test and documentation files of the stack equal the oracle's emit on `2c8c44492` and that the change commit is patch-identical to round 2's; the numbers above against the lab logs; the header lines and section 7, 9 and 14 sentences this revision changed (base, siblings, subjects, PR line); and that the three commit messages say what the stack holds.

## Revision 3 (2026-12-15, by the orchestrator, after review round 3 (NOT READY on one P3 finding of the record and one P4 remark): the record corrected; no code, test or design change)

1. **R3-F1 (P3, the record; a regression of Revision 2's header edit).** The siblings line extended "only `PROGRESS.md` and `DECISIONS.md` are shared" to BF-1075 and BF-1076. The reviewer intersected the file lists of the slices: four tracker files are shared, because each slice's tracker commit also regenerates the ledger pair (`docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`); `git diff --stat 2c8c44492 9daa485aa` touches both. The implementation, test and documentation files stay disjoint. The siblings line now says so: the only shared files are the four tracker files, each written in the slice's own tracker commit. BF-1079's header carries the same sentence ("they share only `PROGRESS.md` and `DECISIONS.md`"); the shared set there is the same four tracker files (BF-1079's candidate was reviewed READY and is not edited for it).
2. **R3-F2 (P4, a remark; not a defect, no change).** The full commit messages end with the standard `Co-authored-by` attribution trailer, whose address is written in angle brackets. The rule that this contract states (section 14: the entries and the subjects carry no angle-bracket placeholder) is about unfilled template tokens; a filled attribution trailer is outside its scope, and every accepted commit of these slices carries it.

**The next review (round 4, a delta review of the prompt lines named here, as the Architect's round-three brake decision of 2026-12-15 scoped it) re-checks:** the siblings line of the header against the file lists of the slices (`git diff --name-only` of the change and tracker commits of BF-1075, BF-1076, BF-1078, BF-1079 and BF-1080); that Revision 3's two items say what happened; and that nothing else of the record changed since round 3 (code, tests, documentation and the three commit messages are unchanged, and the change commit stays patch-identical to round 2's).
