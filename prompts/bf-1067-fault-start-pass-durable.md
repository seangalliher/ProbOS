# BF-1067: the fault store's start pass writes before it moves a caller-input fault, and the cancellation test pins the first of two (#2143 D1, D4)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2143 (OPEN), section D, items D1 (P3) and D4 (P3, injected-only). Wave 1, slice 3 of three under one gate, as decided in #2143 comment 7718068487 (design holds; BF-1065 to BF-1067 allocated; no AD number).
**Number:** BF-1067 (allocated in that comment). `prompts/bf-106[5-9]*` matches nothing on this base and `git log --all --grep=BF-1067` is empty (section 11).
**Base read:** main `f2c01b63c5fe3d1785774e68b2a885c29b0a8d89` (BF-1062 complete; BF-1058's durable path and its tests in it). Every anchor below is against that tree.
**Siblings:** BF-1065 (`cognitive_agent.py`, `config/skills/leadership-feedback/SKILL.md`) and BF-1066 (`tools/permissions.py`, `tools/registry.py`, `routers/agents.py`) are drafted on the same base. This slice touches none of their files, so the three can be built in any order.
**Status:** ready to build. **Estimated tests:** 1 new function (1 case) and 1 extended function (T13, 3 cases, unchanged parametrization) in `tests/test_bf1058_fault_resolution_durable.py`: the file goes from 13 functions / 47 cases to 14 / 48.
**Files changed:** `src/probos/fault_report.py` (the start pass only), `tests/test_bf1058_fault_resolution_durable.py`, `docs/development/fault-visibility.md` (one sentence).

## 1. Problem

**D1.** `dismiss_caller_input_faults` (`fault_report.py:579-622`) moves each caller-input fault through `store.resolve(..., expect_open=True)` without `durable` (`:605-608`). On that default path `resolve` moves the cached record first (`:1063-1067`), then writes; a failed write is logged as `AD-1169: could not persist resolution` and swallowed (`:1068-1078`), and `FAULT_RESOLVED` is emitted (`:1079`). So a refused write at start leaves the record `dismissed` in memory (out of the Bridge list, the observer's candidate forgotten, an event emitted) while its row stays `open`; the next start loads the row and tries again. The pass's own warning (`:610-613`, "it stays open until the next start") is reached only when `resolve` raises, which the default path never does for a failed write. BF-1058 recorded this as its follow-up 1 (`prompts/bf-1058-fault-resolution-durable-result.md:1050`; PROGRESS.md:77).

**D4.** `_cancellation_held` keeps the first `CancelledError` it takes (`fault_report.py:661-662`: `cancellation = cancellation or exc`). T13 (`tests/test_bf1058_fault_resolution_durable.py:356-397`) cancels the order once, so the mutant `cancellation = exc` (keep the last) passes all 47 cases (review round 2 R2-1 of BF-1058; the orchestrator reproduced it: 47 passed).

## 2. Solution

- **D1:** the pass passes `durable=True`. `resolve`'s durable branch (`:1044-1062`) then writes first and raises `FaultResolutionNotWritten` (a `RuntimeError`, `:625`) on a failed write, which the pass's existing `except Exception` (`:609`) catches per record. The warning is reworded for a refused write. The docstring states the durable rule and narrows "Nothing raises" to "nothing but a cancellation" (true at the base too).
- **D4:** test only. T13 delivers two cancellations, each taken by the write hold on its own, and asserts that the one the order raises is the first. No production change.

**Heavier designs rejected (one line each):**
- A separate `except FaultResolutionNotWritten` branch with its own message: the store already logs the cause at ERROR (`:1056-1059`); one branch with one message covers both cases and adds no mutant surface.
- Retrying the write within the same start: the next start already retries from the row, and a refusal is rarely transient.
- Testing `_cancellation_held` directly: D4's mutant must be killed through T13's real order, where the cancellations arrive.

## 3. Decisions

**D1.1 What the start pass does on each path, after this slice** (the real `FaultReportStore`; `db_path` is always set when the pass runs from `start()`, because `start()` returns at `:722-723` before the pass on a cache-only store):

| Path | Record (cache, `list_open`) | Observer candidate | `FAULT_RESOLVED` | Row | Log | Counted |
|---|---|---|---|---|---|---|
| write commits | `dismissed` + `CALLER_INPUT_RECLASSIFIED` + time | forgotten | once | `dismissed` | INFO count | yes |
| write refused or fails (`FaultResolutionNotWritten`) | unchanged (`open`/`diagnosing`) | kept | none | unchanged (the transaction rolls back, `fault_issue_filings.py:118-130`) | ERROR `BF-1058` from the store + WARNING `BF-1010` from the pass | no |
| record no longer open when the lock is held | unchanged | kept | none | unchanged | none | no |
| another `Exception` from `resolve` | unchanged: every raise point of the durable branch precedes the move (`:1029-1062`); after the move only `forget` (dict deletes, `fault_detection.py:516-519`) and `_emit_fault` (guarded, `:1121-1124`) run, and the default write is skipped (`not durable`, `:1068`) | kept | none | unchanged | WARNING `BF-1010` | no |
| cancellation of the start during the write | settled to what the write did, then the cancellation propagates out of the pass and out of `start()` (as at the base, where the awaited default write also propagated it) | per the write | per the write | per the write | per BF-1058 | n/a |

Claims are scoped to the real store. A stand-in whose `resolve` raises (BF-1010's `_Snapshot`) changes nothing before it raises, so "stays open" holds there too. A direct call of the pass on a cache-only store takes the durable branch's cache-only case (`:1044`: no `db_path`, no write) and moves the record, as at the base.

**D1.2 Audit.** The start pass writes no audit entry at the base or after this slice: `fault_report.py` has no audit reference (section 11); the audit entry belongs to the Captain's route (`routers/faults.py:173`, `_audit_resolution`), which this slice does not touch.

**D1.3 The new warning:** `"BF-1010: could not dismiss caller-input fault %s (its write was refused, or the store raised); it stays open and the next start tries it again"`, with `exc_info=True` kept for the second case. "The next start tries it again" holds when the row is still `open`, which is the refused-write case (rolled back) and the raise-before-write case.

**D4.1 Two cancellations, delivered separately.** A second `Task.cancel` issued before the task has taken the first is merged into it (`tasks.py:242`: the waiter is already cancelled, so only `_must_cancel` is set). T13 therefore waits, through `_HeldCancellations.cancel`, until the hold has taken each cancellation and waits on the write again, and asserts both were taken (`held.taken == [("first",), ("second",)]`) before it releases the gate. `_HeldCancellations` wraps `asyncio.wait` through `monkeypatch`, runs the real wait, re-raises every exception, and records only a `CancelledError` raised while waiting on the task named `bf1058-fault-resolution-write` (`fault_report.py:1050`). It waits on an `asyncio.Event`, not on a yield count.

**D4.2 Where the raised cancellation is read.** Inside the order task: the order coroutine records the `CancelledError` that `resolve` raises and re-raises it. The assertion therefore does not rest on how a task hands its own `CancelledError` to its awaiter (`futures.py:132-135` in the Python implementation); it rests only on `Task.cancel(msg)` cancelling the waiter with that message (`tasks.py:242`, `futures.py:137-140`), so the hold takes `CancelledError("first")` and then `CancelledError("second")`.

## 4. Consumers

Every test file that exercises a changed symbol (`dismiss_caller_input_faults`, the `resolve` call it makes, its warning, `_cancellation_held` through T13), found by the greps of section 11:

| File | Why | In the focused command |
|---|---|---|
| `tests/test_bf1058_fault_resolution_durable.py` | the new D1 test; T13 extended; its other 12 functions drive `resolve(durable=True)` and the refusing trigger this slice reuses | yes |
| `tests/test_bf1010_fault_resolution.py` | the pass's own tests: starts over seeded caller-input faults (`:143`, `:175`, `:401`), the per-record failure test that matches the WARNING by `BF-1010` and the id (`:209-222`), the stand-in `_Snapshot` whose `resolve(**kwargs)` now receives `durable=True` (`:92-95`; its store is cache-only, so the move stands), and the moved-after-listing test (`:246`) | yes |
| `tests/test_ad1169_fault_reports.py` | starts and restarts file-backed stores (`:202-245`); the pass runs with no caller-input candidate | yes |
| `tests/test_ad1206_issue_filing_store.py` | starts stores through an odd `connection_factory`, including a failed and a cancelled start (`:77`, `:496`, `:517`); the pass runs after the guarded block | yes |
| `tests/test_ad1279_fault_finds_its_trace.py` | starts over a fake connection whose cache is empty, and a real restart (`:611-670`) | yes |

Not listed, with the reason: every other file-backed start (`test_ad1205_fault_observer.py`, `test_ad1205_fault_paths.py`, `test_ad1206_repair_issue.py`, `test_ad1207_fault_visibility.py`, `test_ad1257_defect_follows_failure.py`, `test_ad1267_*`, `test_ad1268_*`, `test_bf856_*`, `test_bf965_*`) files no caller-input or policy-refusal error (none appears in the `_invalid:|refused:` enumeration), so its pass loops over no record and the changed line is not reached. No test stubs the fault store's `resolve` other than `_Snapshot` and BF-1058's `_ResolveRaises` (`:504-519`, a route test). No test reads `fault_report.py` as text or matches the old warning text.

## 5. Tests

All in `tests/test_bf1058_fault_resolution_durable.py`.

**NEW-D1 `test_the_start_pass_leaves_a_caller_input_fault_open_when_its_write_is_refused`** (1 case).
- *Premise (read):* a store filed and stopped over a file holds one `open` row for `event_log_query` / `event_log_query_invalid:window`, which `is_caller_input_error` marks (`tools/protocol.py:97,106-115`). `_refuse_status_updates` installs a real SQLite trigger that aborts every `UPDATE OF status` (`:56-63`); `start()`'s own statements set no status (T1 of BF-1058 starts over the same trigger, `:85-100,192-218`). `start()` ends with the pass (`fault_report.py:752`), which calls `resolve`; the durable branch's `fault_transaction` gets the abort from the UPDATE, rolls back and re-raises; `resolve` raises `FaultResolutionNotWritten`; the pass catches it. The `writes` fixture asserts the write was attempted (1 call at base and head), so the test cannot pass by the pass skipping the record.
- *Asserts:* after `start()`: one write attempted; the record is `OPEN`; `list_open()` is that one id; no event; no `forget`. Logs: exactly one `BF-1010:` WARNING naming the id and containing `its write was refused`; one `BF-1058` ERROR naming the id. The row is `OPEN`. With the trigger dropped, the next start lists nothing open and the row reads `dismissed` with `CALLER_INPUT_RECLASSIFIED`.
- *Red at the base:* the default path moves the record before its write fails, so `assert fault is not None and _state(fault) == OPEN` fails: `AssertionError` (`('dismissed', 'caller input, reclassified under AD-1356 S1.2 / BF-948', <time>) == ('open', '', None)`). *Green at the head:* the durable branch leaves the record as it was.

**T13 `test_a_cancelled_order_settles_the_fault_as_its_write_ended`, extended** (3 cases: after the commit, before the commit, before a refused commit).
- *Premise (read):* `gate.holding(order)` returns with the write held at its COMMIT and the order waiting in `_cancellation_held`'s `asyncio.wait({write})` (`fault_report.py:658-662`). `held.cancel(order, "first")` cancels the order with a message and returns only once the hold has taken it and the order is not done (it waits on the write again); the same for `"second"`. `held.taken == [("first",), ("second",)]` proves both reached the hold separately. The order coroutine records the `CancelledError` that `resolve` raises.
- *Asserts added:* the two premises above, and `[exc.args for exc in raised] == [("first",)]`. Every earlier assertion is kept as it was.
- *At the base:* green in all 3 cells (the base keeps the first). *Against M4 (`cancellation = exc`):* red in all 3 cells: `AssertionError` (`[('second',)] == [('first',)]`).

**Red-first expectation** (section 6's test edits on the base `src`): 48 cases, **1 red** (NEW-D1, the `AssertionError` above), 47 green (T13's 3 cells included). A different count, or a red elsewhere in the focused command, is a finding to report, not to adjust.

**What the tests prove.** With a real SQLite refusal of the status UPDATE at start, the start pass leaves the caller-input fault open in the store's memory, its list and its row, emits no event, keeps the observer's candidate, logs one warning, and the next start with the write accepted moves it. Of two cancellations taken separately by the write hold, the order raises the first, in all three cells of T13.

**What they do not prove.** A real COMMIT refusal (G1, item D5); a cancellation of the write task itself (G2, item D5); a start cancelled during the pass (follow-up F1); a refusal on one record followed by a success on the next within one start over a file (the pass's `continue` is pinned at cache level by BF-1010's `:209` test); the live vessel's store.

## 6. Implementation

Each SEARCH occurs exactly once in its base file. The three files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/fault_report.py`

**P-FLT-1** (`:582-613`, the start pass's docstring, call and warning)

SEARCH:
```python
    Such a fault was filed before AD-1356 S1.2 and BF-948 taught both detectors to skip a caller's
    input error and a policy's refusal; the detectors file none today, so nothing else moves it out
    of the Bridge list. Each record goes through ``FaultReportStore.resolve`` with ``expect_open``,
    so it keeps its data, gains ``CALLER_INPUT_RECLASSIFIED`` and the time, and emits
    ``FAULT_RESOLVED``; a record no longer open is left as it is. Returns the number moved.

    Log-and-degrade: a failure to list the faults, or on one record, is logged at WARNING and the
    other records are still tried. Nothing raises to the caller, so the store's start stands.
    """
    try:
        candidates = [
            report for report in store.list_open()
            if is_caller_input_error(report.tool_id, report.error_text)
        ]
    except Exception:
        logger.warning(
            "BF-1010: could not list the open faults to dismiss caller-input ones; "
            "they stay open until the next start", exc_info=True,
        )
        return 0
    moved = 0
    for report in candidates:
        try:
            done = await store.resolve(
                report.id, status="dismissed", resolution=CALLER_INPUT_RECLASSIFIED,
                expect_open=True,
            )
        except Exception:
            logger.warning(
                "BF-1010: could not dismiss caller-input fault %s; it stays open "
                "until the next start", report.id, exc_info=True,
            )
            continue
```

REPLACE:
```python
    Such a fault was filed before AD-1356 S1.2 and BF-948 taught both detectors to skip a caller's
    input error and a policy's refusal; the detectors file none today, so nothing else moves it out
    of the Bridge list. Each record goes through ``FaultReportStore.resolve`` with ``expect_open``,
    so it keeps its data, gains ``CALLER_INPUT_RECLASSIFIED`` and the time, and emits
    ``FAULT_RESOLVED``; a record no longer open is left as it is. Returns the number moved.

    BF-1067 (#2143 D1): also with ``durable``, so the row is written before the record moves. A
    write that is refused or fails raises ``FaultResolutionNotWritten`` and leaves the record, the
    observer's candidate and the events as they were; the next start, which reads the row, tries
    the record again.

    Log-and-degrade: a failure to list the faults, or on one record (a refused write included), is
    logged at WARNING and the other records are still tried. Nothing but a cancellation raises to
    the caller, so the store's start stands.
    """
    try:
        candidates = [
            report for report in store.list_open()
            if is_caller_input_error(report.tool_id, report.error_text)
        ]
    except Exception:
        logger.warning(
            "BF-1010: could not list the open faults to dismiss caller-input ones; "
            "they stay open until the next start", exc_info=True,
        )
        return 0
    moved = 0
    for report in candidates:
        try:
            done = await store.resolve(
                report.id, status="dismissed", resolution=CALLER_INPUT_RECLASSIFIED,
                expect_open=True, durable=True,
            )
        except Exception:
            logger.warning(
                "BF-1010: could not dismiss caller-input fault %s (its write was refused, or the "
                "store raised); it stays open and the next start tries it again",
                report.id, exc_info=True,
            )
            continue
```

### Section 2: `tests/test_bf1058_fault_resolution_durable.py`

**P-TST-1** (`:5-7`, module docstring)

SEARCH:
```python
record, the observer's candidate and the events as they were. The order route passes
``durable=True`` and answers 503 ``fault_resolution_not_written``. A cancelled caller's order is
settled to what its write did before the cancellation is raised.
```

REPLACE:
```python
record, the observer's candidate and the events as they were. The order route passes
``durable=True`` and answers 503 ``fault_resolution_not_written``. A cancelled caller's order is
settled to what its write did before the cancellation is raised.

BF-1067 (#2143 D1, D4): the fault store's start pass also dismisses with ``durable=True``, and an
order cancelled twice raises the first cancellation.
```

**P-TST-2** (`:43-44`)

SEARCH:
```python
REAL = {"tool_id": "browser", "error_text": "Opening the page failed: unknown action"}
OPEN = ("open", "", None)
```

REPLACE:
```python
REAL = {"tool_id": "browser", "error_text": "Opening the page failed: unknown action"}
OPEN = ("open", "", None)
#: BF-1067: an error ``is_caller_input_error`` marks, so a store start dismisses its fault.
CALLER_INPUT = {"tool_id": "event_log_query", "error_text": "event_log_query_invalid:window"}
```

**P-TST-3** (`:175-182`, the end of `_CommitGate`; the new helper class follows it)

SEARCH:
```python
    async def holding(self, order: asyncio.Task[Any]) -> None:
        """Return once the write is held at the gate; fail, not hang, if the order ends first."""
        reached = asyncio.create_task(self.reached.wait())
        try:
            await asyncio.wait({order, reached}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            reached.cancel()
        assert self.reached.is_set() and not order.done(), "premise: the write is held at its COMMIT"
```

REPLACE:
```python
    async def holding(self, order: asyncio.Task[Any]) -> None:
        """Return once the write is held at the gate; fail, not hang, if the order ends first."""
        reached = asyncio.create_task(self.reached.wait())
        try:
            await asyncio.wait({order, reached}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            reached.cancel()
        assert self.reached.is_set() and not order.done(), "premise: the write is held at its COMMIT"


class _HeldCancellations:
    """BF-1067 (#2143 D4): the args of each ``CancelledError`` the write hold takes while it waits on the write.

    Wraps ``asyncio.wait`` through ``monkeypatch``: the real wait runs and every exception is
    re-raised, so the hold behaves as without it; only a cancellation raised while waiting on the
    task named ``WRITE`` is recorded. ``cancel`` returns once the hold has taken that cancellation
    and waits on the write again, so a second one is delivered on its own, not merged into the first.
    """

    WRITE = "bf1058-fault-resolution-write"

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.taken: list[tuple[Any, ...]] = []
        self._took = asyncio.Event()
        original = asyncio.wait
        self._wait = original

        async def _wait(fs: Any, *args: Any, **kwargs: Any) -> Any:
            try:
                return await original(fs, *args, **kwargs)
            except asyncio.CancelledError as exc:
                if any(isinstance(f, asyncio.Task) and f.get_name() == self.WRITE for f in fs):
                    self.taken.append(exc.args)
                    self._took.set()
                raise

        monkeypatch.setattr(asyncio, "wait", _wait)

    async def cancel(self, order: asyncio.Task[Any], message: str) -> None:
        """Cancel ``order`` with ``message``; fail, not hang, if the order ends instead of waiting again."""
        self._took.clear()
        order.cancel(message)
        took = asyncio.create_task(self._took.wait())
        try:
            await self._wait({order, took}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            took.cancel()
        assert self._took.is_set() and not order.done(), (
            f"premise: the hold took {message!r} and waits on the write again"
        )
```

**P-TST-4** (`:356-397`, T13 extended; NEW-D1 follows it)

SEARCH:
```python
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
```

REPLACE:
```python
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
    held = _HeldCancellations(monkeypatch)
    caplog.set_level(logging.ERROR, logger="probos.fault_report")
    raised: list[asyncio.CancelledError] = []

    async def _ordered() -> FaultReport | None:
        try:
            return await store.resolve(
                fault.id, status="dismissed", resolution="Captain: r", expect_open=True, durable=True,
            )
        except asyncio.CancelledError as exc:
            raised.append(exc)
            raise

    order = asyncio.create_task(_ordered())
    try:
        await gate.holding(order)
        if after:
            assert _rows(db)[fault.id][0] == "dismissed"  # premise: the row is durable before the cancel
        # BF-1067 (#2143 D4): two cancellations, each taken by the hold on its own; the first is raised.
        await held.cancel(order, "first")
        await held.cancel(order, "second")
        assert held.taken == [("first",), ("second",)]  # premise: both reached the hold separately
        gate.release.set()
        with pytest.raises(asyncio.CancelledError):
            await order
        assert [exc.args for exc in raised] == [("first",)]
        if refuse:
```

**P-TST-5** (`:392-397`, the end of T13; NEW-D1 follows it)

SEARCH:
```python
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db) == {fault.id: OPEN if refuse else ("dismissed", "Captain: r", fault.resolved_at)}
    assert await _open_after_restart(db) == ([fault.id] if refuse else [])
```

REPLACE:
```python
    finally:
        gate.release.set()
        await asyncio.wait({order})
        await store.stop()
    assert _rows(db) == {fault.id: OPEN if refuse else ("dismissed", "Captain: r", fault.resolved_at)}
    assert await _open_after_restart(db) == ([fault.id] if refuse else [])


async def test_the_start_pass_leaves_a_caller_input_fault_open_when_its_write_is_refused(
    tmp_path: Path, caplog: Any, forgotten: list[str], writes: list[tuple[str, str]],
) -> None:
    """BF-1067 (#2143 D1): the start pass dismisses with ``durable=True``, so a refused write moves nothing."""
    db = tmp_path / "faults.db"
    first = FaultReportStore(str(db))
    await first.start()
    try:
        fault_id = (await first.file_fault(**CALLER_INPUT)).id
    finally:
        await first.stop()
    _refuse_status_updates(db)
    events = _Events()
    store = FaultReportStore(str(db), emit_event=events)
    caplog.set_level(logging.WARNING, logger="probos.fault_report")
    await store.start()  # the start pass runs at its end
    try:
        assert writes == [(fault_id, "dismissed")]  # premise: the pass tried the write the trigger refuses
        fault = store.get(fault_id)
        assert fault is not None and _state(fault) == OPEN
        assert [r.id for r in store.list_open()] == [fault_id]
        assert events.seen == [] and forgotten == []
    finally:
        await store.stop()
    warned = [
        r.getMessage() for r in caplog.records
        if r.levelno == logging.WARNING and r.getMessage().startswith("BF-1010:") and fault_id in r.getMessage()
    ]
    assert len(warned) == 1 and "its write was refused" in warned[0]
    assert any(
        r.levelno == logging.ERROR and "BF-1058" in r.getMessage() and fault_id in r.getMessage()
        for r in caplog.records
    )
    assert _rows(db) == {fault_id: OPEN}
    _accept_status_updates(db)
    assert await _open_after_restart(db) == []  # the next start, its write accepted, moves it
    assert _rows(db)[fault_id][:2] == ("dismissed", fault_report_module.CALLER_INPUT_RECLASSIFIED)
```

P-TST-4 and P-TST-5 are disjoint: P-TST-4 ends at T13's `        if refuse:` (`:379`) and P-TST-5 begins at its `    finally:` (`:392`); `:380-391` stay as they are. Each SEARCH is unique in the file: `held = `, `_HeldCancellations` and `CALLER_INPUT` do not occur in the base file, and the `finally:` block with `assert await _open_after_restart(db) == ([fault.id] if refuse else [])` occurs only in T13.

### Section 3: `docs/development/fault-visibility.md`

**P-DOC-1** (`:71-73`)

SEARCH:
```markdown
Each fault store start dismisses every `open` or `diagnosing` record whose error carries its own
tool's caller-input or policy-refusal mark (`is_caller_input_error`), with the resolution
`caller input, reclassified under AD-1356 S1.2 / BF-948`.
```

REPLACE:
```markdown
Each fault store start dismisses every `open` or `diagnosing` record whose error carries its own
tool's caller-input or policy-refusal mark (`is_caller_input_error`), with the resolution
`caller input, reclassified under AD-1356 S1.2 / BF-948`. Each record's row is written before the
record moves. When that write is refused or fails, the record stays open in the store and in the
Bridge list, no fault event is emitted, one warning is logged, and the next start tries it again.
```

(The two added sentences hold none of the barred words; the three lines before them are the base's text, unchanged.)

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-FLT-1: delete `, durable=True` from the pass's call | NEW-D1 (`AssertionError`: the record reads `dismissed`) |
| M2 | P-FLT-1: the pass's warning text back to the base's `"...; it stays open " "until the next start"` | NEW-D1 (`"its write was refused" in warned[0]` is false) |
| M3 | P-FLT-1: `        except Exception:` (the per-record one) -> `        except FaultResolutionNotWritten:` | `tests/test_bf1010_fault_resolution.py::test_a_failure_on_one_fault_leaves_it_open_and_the_pass_goes_on` (`RuntimeError: BF1010_RESOLVE_SENTINEL` leaves the pass) |
| M4 | `fault_report.py:662`: `            cancellation = cancellation or exc` -> `            cancellation = exc` | T13, all 3 cells (`[('second',)] == [('first',)]`) |
| M5 | P-FLT-1: `expect_open=True, durable=True,` -> `durable=True,` | `tests/test_bf1010_fault_resolution.py::test_the_pass_leaves_a_fault_moved_after_it_was_listed` (the repaired fault is moved to `dismissed`; its `_Snapshot` store is cache-only, so the durable branch moves it) |
| M22 (rerun, BF-1058) | `_cancellation_held`: `            cancellation = cancellation or exc` -> `            raise` | T13, all 3 cells: the first `held.cancel` premise (`not order.done()`: the order ends with the first cancellation) |
| M23 (rerun) | `resolve`: delete `            if cancelled is not None:` / `                raise cancelled` (above `            return report`) | T13 written cells (`DID NOT RAISE <class 'asyncio.exceptions.CancelledError'>`) |
| M24 (rerun) | `resolve`: delete `                    if cancelled is not None:` / `                        raise cancelled from exc` | T13 refused cell (`FaultResolutionNotWritten` leaves `pytest.raises(asyncio.CancelledError)`) |
| M25 (rerun) | `_cancellation_held`: `    while not write.done():` -> `    if not write.done():` | T13, all 3 cells: the first `held.cancel` premise (the helper returns while the write runs; `write.result()` raises `InvalidStateError`; the order ends) |

**Equivalent:** none known. **Totals:** 9 to kill. M22-M25 are BF-1058's mutants, rerun because T13 changed; their killers above are predictions from the code read. BF-1058's other mutants stand: the lines they mutate are unchanged and a changed test can only add kills (M11, `logger.exception` -> `logger.warning`, gains NEW-D1's ERROR assertion as a killer; not rerun). One campaign of record on the overlay of section 6 against base `f2c01b63`, with the sha256 of `fault_report.py` and of the test file; a Builder whose files match does not repeat it. Test set: `tests/test_bf1058_fault_resolution_durable.py tests/test_bf1010_fault_resolution.py`.

## 8. What This Does NOT Change

- `FaultReportStore.resolve`, `_cancellation_held`, `_write_resolution`, `start()`'s guarded block, the store's ERROR line (follow-up F2).
- `verify_and_close` (#1352 S2c, R2 of #2116) stays on the default path.
- The Captain's route (`routers/faults.py`) and its audit entry; D2, D3 and D5 of #2143 stay as recorded.
- No event, schema, config field, API shape or new import in `src`.

## 9. Acceptance Criteria

1. Section 6 applies to base `f2c01b63`: every SEARCH once. After the build `git status` shows only the three files in the header (plus this prompt and the trackers in their own commits).
2. Red-first (section 6's test edits on the base `src`): 48 cases, 1 red (NEW-D1, the `AssertionError` of section 5), 47 green.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M5 and M22-M25 (section 7). M4's red is T13's `[('second',)] == [('first',)]` in all three cells.
5. A refused write at start leaves the fault open in the store's memory (NEW-D1).
6. `uvx ruff check src/probos/fault_report.py tests/test_bf1058_fault_resolution_durable.py` is clean. `scripts/check_architecture_principles.py --check` reports nothing new (no method or function is added in `src`).
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1058_fault_resolution_durable.py tests/test_bf1010_fault_resolution.py tests/test_ad1169_fault_reports.py tests/test_ad1206_issue_filing_store.py tests/test_ad1279_fault_finds_its_trace.py -q -n 0
```

Expected: 48 cases in the first file, the base counts of the other four unchanged.

## 10. Verified Against Codebase (2026-12-14, `f2c01b63`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
grep -n "durable|def |_cancellation_held|cancellation = |stays open|CancelledError|FaultResolutionNotWritten" src/probos/fault_report.py
  579: async def dismiss_caller_input_faults(store: "FaultReportStore") -> int:
  611:                 "BF-1010: could not dismiss caller-input fault %s; it stays open "
  625: class FaultResolutionNotWritten(RuntimeError):
  647: async def _cancellation_held(write: asyncio.Task[None]) -> asyncio.CancelledError | None:
  662:             cancellation = cancellation or exc
  1009:     async def resolve(
  1011:         expect_open: bool = False, durable: bool = False,
  1044:             if durable and self.db_path:
Read fault_report.py:575-669   the pass (call :605-608, except :609-614), _write_resolution, _cancellation_held (:657-663)
Read fault_report.py:706-753   start(): returns at :722-723 with no db_path; guarded block :725-750; the pass at :752
Read fault_report.py:1005-1083 resolve: durable write :1044-1062 (task name :1050), move :1063-1067, default write :1068-1078, emit :1079
Read fault_report.py:1103-1124 _emit_fault: guarded, logs at DEBUG
grep -n "def forget|def transition" src/probos/fault_detection.py
  511:     async def transition(self) -> AsyncIterator[None]:
  516:     def forget(self, signature: str) -> None:      (dict deletes only, :517-519)
Read src/probos/fault_issue_filings.py:111-130   fault_transaction: BEGIN IMMEDIATE, commit, ROLLBACK on BaseException, raise
grep -n "def is_caller_input_error|CALLER_INPUT_ERROR_MARK|POLICY_REFUSAL_MARK" src/probos/tools/protocol.py
  97: CALLER_INPUT_ERROR_MARK: str = "_invalid:"
  103: POLICY_REFUSAL_MARK: str = " refused: "
  106: def is_caller_input_error(tool_id: object, error: object) -> bool:
grep -n "def _audit_resolution" src/probos/routers/faults.py
  173: def _audit_resolution(runtime: Any, fault: FaultReport, *, status: str, reason: str) -> None:
Read tests/test_bf1058_fault_resolution_durable.py:1-402   helpers :47-183 (_refuse_status_updates :56-63, _accept_status_updates :66-69, _Events :72-82, _filed :85-100, _open_after_restart :103-109, forgotten :116-127, writes :130-143, _CommitGate :146-182), T1 :188-218, T13 :356-397
Read tests/test_bf1010_fault_resolution.py:1-300, :400-433   _Snapshot :83-95 (resolve(**kwargs)), pass tests :143-253, live test :401-432
grep -n "T13|M22|M23|M24|M25" prompts/bf-1058-fault-resolution-durable-result.md
  8: **Estimated tests:** 13 new functions (47 collected) ...
  90: | T13 | test_a_cancelled_order_settles_the_fault_as_its_write_ended | cancelled {after the real COMMIT, before the COMMIT, before a COMMIT the gate refuses} = 3 ...
  1018-1021: M22-M25 as quoted in section 7
Read docs/development/fault-visibility.md:48-74   the start-pass paragraph :71-73
git ls-files --eol (the three files)   i/lf w/crlf
Read d:/ProbOS/.venv/pyvenv.cfg   version_info = 3.12.13
grep -n "def _make_cancelled_error|_cancelled_exc|_cancel_message" <uv cpython-3.12>/Lib/asyncio/futures.py
  126: def _make_cancelled_error(self):   132-135 hands over a saved exception; 137-140 CancelledError(self._cancel_message)
grep -n "_cancelled_exc|def cancel(self, msg|_fut_waiter.cancel(msg" <uv cpython-3.12>/Lib/asyncio/tasks.py
  210: def cancel(self, msg=None):   242: if self._fut_waiter.cancel(msg=msg):   326: self._cancelled_exc = exc
grep -n "requires-python|filterwarnings|asyncio_mode|addopts" pyproject.toml
  9: requires-python = ">=3.12"   181: asyncio_mode = "auto"   196: addopts = "-n 16 --dist=loadfile"   (no filterwarnings)
gh issue view 2143 --json body   section D, items D1-D5 as quoted in section 1
```

## 11. Absence Verified (2026-12-14)

```
CLAIM: no test outside BF-1010's file restarts a file-backed fault store over a caller-input or policy-refusal fault
RUN:   Grep "FaultReportStore\(\s*(str\(|db|path|tmp|f\"|os\.|db_path|connection_factory)" tests/  (file-backed starts: 13 files)
       Grep "fault_reports\.db|faults\.db" tests/ src/  (adds test_bf856, test_ad1268, test_ad1267_one_pending)
       Grep -c "_invalid:|refused:|is_caller_input_error" tests/  (95 files)
FOUND: the intersection is test_bf1010_fault_resolution.py only (test_bf1058's REAL is browser / "Opening the page failed")
HOLDS: yes; test_ad1279's TOOL/CONTROL_ERROR are run_python / "unknown browser action: 'key_type'" (:61,:66)

CLAIM: no test stubs the fault store's resolve except _Snapshot (BF-1010) and _ResolveRaises (BF-1058)
RUN:   Grep "async def resolve\(" tests/
FOUND: test_bf1010:92, test_bf1058:517; the other 11 hits are other classes (referent gate, peer requests, install sources, shell escalation, ad731a, bf729, a continue_or_ask wrapper in test_ad1205_fault_paths:1502)
HOLDS: yes

CLAIM: no test patches FaultReportStore or the fault_report module except BF-1058's writes fixture
RUN:   Grep "setattr\((FaultReportStore|fault_report_module|probos\.fault_report|\"probos\.fault_report)|\.resolve = |\"resolve\"" tests/
FOUND: test_bf1058:142 (_write_resolution); every other hit patches Path.resolve, callsign registries or resolvers
HOLDS: yes

CLAIM: no test reads fault_report.py as text or matches the old warning
RUN:   Grep "until the next start|could not dismiss|fault_report\.py|read_text\(\).*fault_report|getsource\(.*fault" tests/
FOUND: fixtures/ad1346_store_census.py:130 (a path label), test_bf776_rationale_boundaries.py:519 (a docstring)
HOLDS: yes

CLAIM: the start pass writes no audit entry
RUN:   Grep -c "_audit_resolution|audit" src/probos/fault_report.py
FOUND: 0
HOLDS: yes

CLAIM: no test reads docs/development/fault-visibility.md
RUN:   Grep "fault-visibility" tests/
FOUND: nothing
HOLDS: yes

CLAIM: no other src docstring says the start pass stays on the default path
RUN:   Grep "start pass|default path|durable=True|durable=" src/
FOUND: routers/faults.py:338,353 (the route, durable); the rest are other subsystems
HOLDS: yes

CLAIM: BF-1067 is unused
RUN:   Glob prompts/bf-106[5-9]*;  git log --all --oneline -i --grep=BF-1067
FOUND: nothing; nothing
HOLDS: yes
```

**Not verified:** no test was run (by instruction). The red-first count and every killer of section 7 are predictions from the code read. The C `_asyncio` implementation was not read; D4.2 relies only on `Task.cancel(msg)` cancelling the waiter with `msg`, read in the Python implementation (`tasks.py:242`, `futures.py:137-140`).

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: 3.12 and the worktree's own `src`.
2. Red-first: section 6's test edits on the base `src`, `pytest tests/test_bf1058_fault_resolution_durable.py -q -n 0`: 1 failed (NEW-D1 at `_state(fault) == OPEN`), 47 passed.
3. M4 on the head: T13's 3 cells fail with `[('second',)] == [('first',)]`, not at a `held.cancel` premise. A premise failure there means a cancellation was merged, and the test does not prove D4: report it.

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: this is ProbOS plumbing on its own store and its own durable path (BF-1058, which took the hold-the-cancellation shape from AD-1343's `agent_stop.py`). Internal prior work applied: BF-1058's contract (D2-D4, G1, G2, follow-ups 1 and 3) and BF-1010's start-pass design (DECISIONS.md:330).

**Blind spots:**
- A start cancelled during the pass leaves its connection open: the pass runs after `start()`'s guarded block (`fault_report.py:751-752`). The same at the base. Follow-up F1.
- The store's ERROR line says "the order is refused" (`:1056-1059`), which reads oddly when the start pass is the caller. Follow-up F2.
- A refused write now logs twice for one record (the store's ERROR with its traceback, the pass's WARNING with the chained traceback). Accepted: once per record per start, and the WARNING is the pass's own outcome line.
- A store whose writes are refused at every start keeps the fault open for good, and logs at each start. That is the honest state: the row is open.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 1 slice 3: the fault start pass writes before it moves a record (Refs #2143)` (this file).
2. `#2143: the fault store's start pass moves a caller-input fault only once its write is accepted, and the cancellation test pins the first of two (Refs #2143)` (`src/probos/fault_report.py`, the test file, the doc).
3. `#2143: the tracker entries of wave 1 slice 3 (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1067 (2026-12-14), #2143 D1 and D4 -- the fault store's start pass moves a caller-input fault only after its write is accepted.**
- **Cause.** `dismiss_caller_input_faults` moved each record on the default path, so a refused write left the fault dismissed in the store's memory until the next start while its row stayed `open`, and its warning described only a raised error. Separately, the cancellation test of BF-1058 did not pin that the first of two cancellations is the one raised.
- **Change.** The pass passes `durable=True`, so a refused write raises `FaultResolutionNotWritten`, which the pass already catches per record; its warning now names a refused write. The cancellation test delivers two cancellations, each taken by the write hold on its own, and asserts that the first is raised. Contract `prompts/bf-1067-fault-start-pass-durable.md`.
- **The Captain sees.** Nothing while writes succeed. A start whose write is refused keeps the fault in the Bridge list and logs one warning for it, and the next start moves it.
- **Recorded, not done.** D2, D3 and D5 of #2143; a start cancelled during the pass leaves its connection open (as before); the store's error line names an order when the start pass is the caller.
- Tests `tests/test_bf1058_fault_resolution_durable.py` (14; 48 collected): one new, one extended.
```

DECISIONS.md entry:
```
### BF-1067 -- the fault store's start pass writes before it moves a record (2026-12-14, #2143 D1)
- **The rule.** `dismiss_caller_input_faults` moves each caller-input fault with `durable=True`: a write that is refused or fails leaves the record, the observer's candidate and the events as they were, the pass logs one warning and goes on, and the next start tries again from the row. Nothing but a cancellation leaves the pass, so the start stands.
- **Why.** The row is what the next start reads; a record moved in memory over an `open` row showed the Bridge list one state and the disk another until the next start.
- **Rejected.** A retry within the same start (the next start retries already, and a refusal is rarely transient); a separate warning branch for `FaultResolutionNotWritten` (the store already logs the cause at ERROR; one message covers both cases).
```

Public text check: the two entries, the doc sentences and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 1 slice 3: the fault start pass writes before it moves a record` (no `BF-` token). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** A start cancelled during the pass leaves the aiosqlite connection open: the pass runs after `start()`'s guarded block (`fault_report.py:725-752`). As at the base. Candidate for #2143.
- **F2 (P4).** `resolve`'s ERROR line ("... and the order is refused", `:1056-1059`) names an order when the start pass is the caller; BF-1058's T1 matches it by `BF-1058` and the id only, so a neutral wording would not break a test.
- **D2, D3, D5 of #2143** stay as recorded: the audit entry of a cancelled order (G5), the four cancellation-hold helpers, and the two untested gaps G1 and G2.

## Revision (2026-12-15, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-15 on scratch checkouts of main `f2c01b63c5fe` (the red base) and of main plus the emits of this wave's three slices (the green lab; the oracle applied to each prompt alone and to the three together gives identical files), one process at a time per checkout at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked. The three slices were measured in parallel, each in its own pair of checkouts, after another lane's gate had ended.

1. **The oracle, as laid:** 7 edits in 3 files (the oracle prints "7 edits (0 new files)"): `src/probos/fault_report.py` +12 -5; `tests/test_bf1058_fault_resolution_durable.py` +104 -4; `docs/development/fault-visibility.md` +3 -1.
2. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head: `fault_report.py` 9 and 2, the edited test file 0 and 0. `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules); the three config checks pass.
3. **Red-first, run.** Section 6's test edits on the base `src`: **1 failed and 47 passed** of 48. The red is NEW-D1, at `assert fault is not None and _state(fault) == OPEN`, as section 5 says; T13's three cells pass at the base (the base keeps the first cancellation).
4. **Probes.** P1: `probos.__file__` is the checkout's own `src`. P2: as item 3. P3: M4 at the head fails T13 in all three cells with `assert [('second',)] == [('first',)]`, not at a `held.cancel` premise.
5. **The mutation campaign, run** with `tests/test_bf1058_fault_resolution_durable.py` and `tests/test_bf1010_fault_resolution.py` (control: 79 passed). All nine mutants (M1 to M5 and the rerun of M22 to M25) are killed and every named kill test failed: M1, M2 and M5 each by one test, M3 by the BF-1010 per-record test, M4 by the three cells of T13, M22 by three cases, M23 by two (the two written cells), M24 by one (the refused cell) and M25 by three.
6. **The focused command (section 9)**, at `-n 0`: **268 passed in 18 s** (its five test files).

**Unchanged:** every decision, every `src` block, every test function, and the acceptance criteria apart from the numbers above.
