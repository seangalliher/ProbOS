# BF-1047 (#2106), slice 1: a second shutdown request does not end a running stop, and a bounded stop writes how it ended, with the step it reached

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (bf1047), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08 -- the probos.stop logger carries its own WARNING level so no root level hides its line; the console path again lets an interruption of its stop propagate; T2 parks both route tasks in the delay; T9 leaves no logging state behind; the helper's docstring names the 10 s bound without the call text that `tests/test_bf781_isolation_claims.py` counts (D3, P-MN-3, T2, T5, T9, T10, M3, M17, M18, sections 4, 5, 9, 10, 11)
**Status:** Ready to build from main `0617f8b4`. Re-verify the anchors in "Check again at build time".
**Number:** BF-1047 (#2106), already allocated. This item allocates none. #2106 stays OPEN after this slice (section 14).
**Dependencies:** BF-598 (the re-entry guard), BF-1041 (#2068, the unclean-stop record), both merged.
**Estimated tests:** 10 new test functions (16 cases) in `tests/test_bf1047_shutdown_freeze.py`; no existing test changes.

---

## 1. Problem

The live log (`%LOCALAPPDATA%\ProbOS\data\logs\probos.log.3` to `probos.log`, 2026-09-21 to 2026-12-01) holds 22 stop records and 12 `AD-573: Froze working memory` lines. Ten stops saved no working memory.

- **(a) A second Bridge request ends the first stop.** `_do_shutdown` (`src/probos/routers/system.py:396-412`) sleeps 1 s, awaits `runtime.stop()` and calls `os._exit(0)` whatever happened. A second request's `runtime.stop()` returns at once through the BF-598 guard (`startup/shutdown.py:1000-1006`), so its `os._exit(0)` ends the process while the first stop runs. Example `probos.log.3:8243-8251`: two requests from the same Edge client 4 s apart; the second's exit comes right after `BF-602`, in Phase 1, before consolidation.
- **(b) Stops that stall in Phase 2 leave no record of how they ended.** Seven stops have `AD-1286: ElasticTeamStore stopped` as their last shutdown line, with no request in the log. Example `probos.log.1:18686-18705`: stop line 15:04:44, the elastic team store 15:04:48 (the 7th of the 10 runtime SQLite sidecars, `shutdown.py:429-440`), other loggers write until 15:04:51, next boot 15:05:17; the loop was running, so a teardown await did not return. The console and server paths bound `runtime.stop()` at 10 s (`src/probos/__main__.py:777`, `:1063`) and print the outcome only to the console (`:778-782`, `:1065-1071`) before `os._exit(0)` (`:785`, `:1083`); a step that raises is also printed only to the console. The file log cannot tell the bound, a raised step and an outside kill apart, nor which step the stop had reached.

**Where the freeze stands** (normal stop, `shutdown.py`; times from `probos.log.1:18686-18704`):

| Part | Steps, in order | Observed |
|---|---|---|
| Before the stop line (inside the 10 s bound) | crew scheduling close, confab probe scheduling close, run_python long-run close, session record, crew orchestrator stop, run_python long-run settle (up to 2 s, `long_runs.py:74`) (`:1028-1094`) | not logged |
| Stop line to Phase 1 | `ProbOS shutting down...` `:1106`, event-log row, Entering Stasis post, write grace 1 s (`:1145`), periodic flush cancel | 15:04:44 to :45 |
| Phase 1 (`:1162-1414`) | BF-296 bus close and 2 s grace, BF-602 quiesce, AD-825 DreamScheduler quiesce (up to 30 s), lean consolidation (up to 30 s), evolution store stop, episodic memory stop, red team lead stop, eviction audit log stop | :45 to :48, "completed in 3.3s" (consolidation 0.5 s) |
| After Phase 1 | AD-825 drain (up to 30 s), AD-824 sweep (up to 5 s), AD-820 marker (`:1487-1539`) | :48 |
| Phase 2 to the freeze (`:1541-2119`) | runtime SQLite sidecars (capability request, fault report, approval authority, decision pre-clearance, continue extension permit, standing interest, elastic team, knowledge edge, personal ontology prober, relationship rejection cache), ACM, agent stop record, visiting officer registry, workflow cron, admission shadow recorder and store, identity registry, SIF, initiative engine, recreation turns, cognitive queues, pacing scheduler, proactive loop, watch manager, perception controllers, the reapers, records history watch, board reconciler, drill due checker, persistent task store, agent work runner, workforce store, build dispatcher, directive store, ward room, cognitive journal, the grant, approval and permission stores, AD-1278 early audit flush, MCP stores, counselor profile, procedure store, drift scheduler, drill calendar, qualification store, retrieval practice, activation tracker, skill catalog, service and registry, assignment service, red team agents, pool scaler, federation relay, exchange, bridge and transport | elastic team store at :48; no later shutdown line |
| Freeze | AD-573 (`:2121-2140`, `save_all` `:2137`, line `:2138`), then the vessel clock (BF-1041, `:2142-2151`) | not reached |

About 5 s of the 10 s bound are constant waits (the settle, 1 s, 2 s) before teardown work starts.

## 2. Solution

1. **The first stop owns the exit.** `_do_shutdown` waits `SHUTDOWN_START_DELAY_S` (1.0 s, as before), then checks `shutdown_has_started(runtime)`. True: it logs `BF-1047: /api/system/shutdown found a stop already running: ...` and returns, calling neither `runtime.stop()` nor the exit. False: it awaits `runtime.stop()` and ends the process through `_exit_process(0)` (`os._exit`). No await separates the check from `runtime.stop()`, and `shutdown()` sets `_shutdown_started` before its first await (`shutdown.py:1000-1007`), so exactly one route task passes the check, and none passes it while a console or server stop runs. Every request still answers `{"status": "shutting_down", "reason": ...}`.
2. **The step reached.** `_RollbackSteps` takes the runtime and records each named step's label on it (`_record_step_reached`) in a normal stop and in a rollback; the sidecar loop records `"<label> stop"` for each sidecar it stops. `shutdown_step_reached(runtime)` returns the last name, or "" when the attribute is absent or is not a str.
3. **The line.** Both `__main__` paths keep `asyncio.wait_for(runtime.stop(...), timeout=10)` at the call site and await it through `_await_runtime_stop`, which prints the console message each path printed before and, in a `finally`, writes one WARNING line to the `probos.stop` logger: `BF-1047: <outcome>; the <path> path ends the process next (os._exit), <s> s after the bounded stop began; last named shutdown step entered: '<step>'`. The outcomes are `runtime.stop() returned`, `the 10 s bound ended runtime.stop() (wait_for raised TimeoutError)`, `runtime.stop() raised` (with the traceback), `runtime.stop() was interrupted (KeyboardInterrupt or SystemExit)` and `runtime.stop() did not finish (the task awaiting it was cancelled)`. The `probos.stop` logger has its own WARNING level, so a root level above WARNING (the configuration accepts ERROR and CRITICAL) does not hide the line from the INFO file handler. The console path lets an interruption of its stop propagate to its `finally` as it did before (after the line, with no console message); the server path prints `interrupted`, as before.

After a stop record, the route's `calling os._exit(0)` line or one `BF-1047: ...` stop line marks every end the process makes itself; a stop record with neither was ended from outside the process, unless the write of the line failed or a root level above WARNING hid the route's lines (they use the module logger, which has no level of its own).

Heavier designs rejected:
- a second request that waits and exits through the same step: the first request's `os._exit` ends both, so it adds code and no effect;
- a new HTTP status for a refused request: no caller reads the body;
- a lock or task handle in app state: it misses a stop the console or server path began;
- an INFO line per teardown step: about 70 lines a stop for what one line carries;
- a `CancelledError` handler around the `shutdown()` body or a phase enum: a reindent of about 1,400 lines whose AST tests pin, or a second state machine.

## 3. Decisions

- **D1. The exit belongs to the path whose `runtime.stop()` entered `shutdown()` first.** A Bridge request that finds a stop running neither stops nor exits. A hung route stop has no bound and is ended from outside the process.
- **D2. The step reached is the last named step entered,** finished or not: every `steps(...)` label and each sidecar. Work outside those guards (the Phase 1 waits and consolidation, the drain, the sweep, the marker, the freeze) has no name here; its INFO lines in `probos.log` place it.
- **D3. One WARNING line for every outcome of the bounded stop,** written in a `finally`, so a cancelled stop is recorded too. Writing it never raises; the `os._exit(0)` after it always runs. The logger has its own WARNING level so no root level above WARNING hides the line. The console path's interruption propagates after the line, as before; the server path prints it.
- **D4. Unchanged:** the teardown order, the 10 s bound, the 1 s start delay, the route's answer, the BF-598 guard, the console messages (including that the console path printed nothing for an interruption of its stop).

## 4. Consumers

| Consumer | file:line at base | After |
|---|---|---|
| Bridge SHUTDOWN button | `ui/src/components/bridge/BridgeSystem.tsx:107-113`, `FullSystem.tsx:225-231` | unchanged: posts once, ignores the body |
| UI tests | `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx:144-174`, `ui/e2e/ad1202-bridge-stations.spec.ts:83` | unchanged |
| Route tests | `tests/test_api_system.py:93-113` | unchanged answer; the task is still dropped at the end of each TestClient request |
| `__main__` source pins | `tests/test_bf207_shutdown_episodic_integrity.py:298-314` | still match `runtime.stop(reason=`, `timeout=10`, `runtime.stop(), timeout=10`, `adapter.stop(), timeout=5` |
| `__main__` source count | `tests/test_bf781_isolation_claims.py:373-383` | counts the stop call sites with the regex `asyncio\.wait_for\(runtime\.stop\(.{0,80}?\), timeout=(\d+)` over the whole file and expects exactly `["10", "10"]`, the two call sites: the helper's docstring names the bound without that call text, so the count stays two |
| Step-guard AST tests | `tests/test_issue1419_failed_start_rollback.py:1416-1499` | unchanged: no keyword on a `steps(...)` call; the sidecar call keeps `on_failure=` |
| `_RollbackSteps` built alone | `test_issue1419:1620`, `:2208`; `test_ad1326_procedure_ledger.py:945` | unchanged (`runtime` defaults to None) |
| Sidecar helper callers | `test_ad1286_wiring.py:177-276`, `test_ad1213`, `test_ad1214`, `test_ad1228`, `test_bf296` | unchanged signature; the runtime double gets one more attribute |
| Server path pidfile | `__main__.py:1074-1082` | `runtime_closed` is True only when `runtime.stop()` returned, as before |

## 5. Tests

| # | Test | Crosses |
|---|---|---|
| T1 | `test_a_second_request_during_a_held_stop_does_not_end_the_process_before_the_first_stop_returns` | real app, route, held `stop()`, exit replaced |
| T2 | `test_two_requests_answered_inside_the_start_delay_run_one_stop_and_end_the_process_once` | the same, both tasks parked in the delay by a gated `asyncio.sleep` |
| T3 | `test_a_request_during_a_stop_another_path_began_neither_stops_nor_ends_the_process` | route with the flag already set |
| T4 | `test_the_bound_ending_a_stop_that_hangs_in_a_step_writes_that_step_to_the_stop_log` (2 cases: `sidecar`, `named-step`) | real `shutdown()` on a bare runtime -> step record -> `wait_for` bound -> `_await_runtime_stop` -> log |
| T5 | `test_each_end_of_the_bounded_stop_keeps_its_console_message_and_writes_one_stop_line` (3 cases: `returned` and `raised` on the console path, `interrupted` on the server path) | `_await_runtime_stop` |
| T6 | `test_a_cancelled_bounded_stop_still_writes_its_line_and_the_cancellation_goes_on` | `_await_runtime_stop` cancelled |
| T7 | `test_the_readers_report_nothing_for_a_runtime_whose_shutdown_never_began` | both readers on three doubles |
| T8 | `test_the_route_ends_the_process_with_os_exit_after_a_one_second_delay_by_default` | route defaults |
| T9 | `test_the_stop_line_reaches_probos_log_at_every_accepted_root_level` (4 cases: `INFO`, `WARNING`, `ERROR`, `CRITICAL`) | the real `_setup_logging` handlers over a temporary data directory -> `_log_runtime_stop_end` -> the log file |
| T10 | `test_an_interruption_of_the_console_paths_stop_propagates_after_its_line_and_prints_nothing` | `_await_runtime_stop` on the console path |

Total: 10 functions, 16 cases.

**Determinism.** A held stop waits on an `asyncio.Event`; every wait in a test has a 10 s ceiling and returns as soon as its event is set. T4 bounds a stop that never returns with `wait_for(..., 0.01)`, so the bound always fires after the step is reached. T2 replaces the route module's `asyncio` with a proxy whose `sleep` records its delay and waits for an event: it releases the two route tasks only after both are parked in the delay, so the mutant M3 is killed whatever the scheduling. The route's exit is replaced through `probos.routers.system._exit_process`; `os` is not patched. T9 takes the root logger's handlers off for the test, as `tests/test_bf748_file_log_carries_the_date.py` does, so the redacting formatter that `_setup_logging` installs touches only the handlers it adds; afterwards it puts back the root handlers, the root level and every named logger's level (`tests/fixtures/logger_levels.py`, BF-993: `_setup_logging` pins eleven loggers at WARNING) and closes the file handler it opened.

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1047_shutdown_freeze.py tests/test_api_system.py tests/test_bf207_shutdown_episodic_integrity.py tests/test_bf598_shutdown_idempotency.py tests/test_issue1419_failed_start_rollback.py tests/test_ad1326_procedure_ledger.py tests/test_ad1286_wiring.py tests/test_ad1214_decision_pre_clearance.py tests/test_ad1213_delegated_approvals.py tests/test_ad1228_standing_interests.py tests/test_bf296_shutdown_phase_ordering.py tests/test_ad1270_working_memory_cognition.py tests/test_bf1041_unclean_stop.py tests/test_ad654d_internal_emitters.py tests/test_ad654a_async_dispatch.py tests/test_ad1278_audit_durability.py tests/test_ad722b_5a_federation_telemetry_relay.py tests/test_ad738g_s2_kokoro_prewarm.py tests/test_ad959_shutdown_light_consolidation.py tests/test_bf602_ward_room_shutdown_quiesce.py tests/test_bf918_attachment_io.py tests/test_bf918_tts_latency.py tests/test_ad1135_setup_cli.py tests/test_bf925_guard_names.py tests/test_bf781_isolation_claims.py -q -n 0
```
How the set was built: ripgrep over `tests/` for `_RollbackSteps`, `_stop_runtime_sqlite_sidecars`, `getsource(shutdown` and `getsource(shutdown_mod`, `system/shutdown`, `_boot_and_run` and `getsource(main_mod` (22 files), plus `test_ad1270_working_memory_cognition.py` (the real `shutdown()` on `BareRuntime`), `test_bf925_guard_names.py` (the two new `getattr` guards), `test_bf781_isolation_claims.py` (a regex count of the stop call sites over `__main__.py`; a regex written with escaped parentheses is not found by a search for the call text, so it was found with the second search below) and the new file. The second search is over the paths of the three changed files: `git grep -l -E "__main__\.py|startup/shutdown\.py|routers/system\.py" -- tests` (39 files, the AD-1346 censuses, the BF-207, BF-598 and BF-781 pins among them). Limit: the files of that search that the focused command does not name, and the about 20 other files that import `probos.routers.system`, are left to the broad gate.

## 6. Implementation

### Section 1: `src/probos/routers/system.py`

**P-RS-1** (the exit's type)

SEARCH:
```python
import time
from pathlib import Path
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Request, Response
```
REPLACE:
```python
import time
from pathlib import Path
from typing import Any, Callable, NoReturn

from fastapi import APIRouter, Depends, HTTPException, Request, Response
```

**P-RS-2** (the reader of the shutdown flag)

SEARCH:
```python
from probos.routers.deps import get_runtime, get_task_tracker
from probos.routers.readiness import Feature, integration_availability
from probos.types import IntentMessage
```
REPLACE:
```python
from probos.routers.deps import get_runtime, get_task_tracker
from probos.routers.readiness import Feature, integration_availability
from probos.startup.shutdown import shutdown_has_started
from probos.types import IntentMessage
```

**P-RS-3** (the start delay and the exit as module names)

SEARCH:
```python
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["system"])
```
REPLACE:
```python
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["system"])

# BF-1047 (#2106): the wait between the shutdown request's HTTP answer and the start of its stop, so
# that the answer reaches the caller first. Read at each request, so a test can set it to 0.
SHUTDOWN_START_DELAY_S: float = 1.0

# BF-1047 (#2106): how the shutdown route ends the process once runtime.stop() has returned. Read at the
# call, so a test replaces it instead of os._exit.
_exit_process: Callable[[int], NoReturn] = os._exit
```

**P-RS-4** (one stop owns the exit)

SEARCH:
```python
    async def _do_shutdown():
        await asyncio.sleep(1)
        try:
            await runtime.stop(reason=req.reason)
        except Exception:
            logger.exception("runtime.stop() raised during /system/shutdown")
        logger.warning(
            "/api/system/shutdown calling os._exit(0): client=%s reason=%r pid=%d",
            client_host, reason, os.getpid(),
        )
        # Flush stdlib logging so the warning above isn't lost across os._exit.
        for h in logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
        os._exit(0)
```
REPLACE:
```python
    async def _do_shutdown() -> None:
        await asyncio.sleep(SHUTDOWN_START_DELAY_S)
        # BF-1047 (#2106): the process exit belongs to the path whose runtime.stop() entered shutdown()
        # first. A request that finds a stop already running (a second press of the Bridge button, or a
        # stop the console or server path began) calls neither runtime.stop() nor the exit: its stop()
        # would return at once through the BF-598 guard, and its exit would end the running stop before
        # the working-memory freeze. No await separates this check from runtime.stop(), and shutdown()
        # sets its flag before its first await, so one task passes it.
        if shutdown_has_started(runtime):
            logger.warning(
                "BF-1047: /api/system/shutdown found a stop already running: client=%s reason=%r "
                "pid=%d; this request neither stops the runtime nor ends the process, which the stop "
                "already running ends when runtime.stop() returns",
                client_host, reason, os.getpid(),
            )
            return
        try:
            await runtime.stop(reason=req.reason)
        except Exception:
            logger.exception("runtime.stop() raised during /system/shutdown")
        logger.warning(
            "/api/system/shutdown calling os._exit(0): client=%s reason=%r pid=%d",
            client_host, reason, os.getpid(),
        )
        # Flush stdlib logging so the warning above isn't lost across os._exit.
        for h in logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
        _exit_process(0)
```

### Section 2: `src/probos/startup/shutdown.py`

**P-SD-1** (each sidecar's name is recorded before its stop)

SEARCH:
```python
    for attribute, label in services:
        service = getattr(runtime, attribute, None)
        if service is None:
            continue
        try:
            await service.stop()
```
REPLACE:
```python
    for attribute, label in services:
        service = getattr(runtime, attribute, None)
        if service is None:
            continue
        # BF-1047: a stop that hangs here names the sidecar it was stopping (shutdown_step_reached).
        _record_step_reached(runtime, f"{label} stop")
        try:
            await service.stop()
```

**P-SD-2** (the record and its two readers)

SEARCH:
```python
        "goes on without it.",
        what, reason,
    )


class _RollbackSteps:
```
REPLACE:
```python
        "goes on without it.",
        what, reason,
    )


def _record_step_reached(runtime: Any, step: str) -> None:
    """BF-1047 (#2106): keep on the runtime the name of the teardown step shutdown() is entering.

    ``_RollbackSteps`` calls it for every named step it guards and ``_stop_runtime_sqlite_sidecars``
    for each sidecar it stops, so the name is that of the last step entered, finished or not.
    """
    runtime._shutdown_step_reached = step


def shutdown_step_reached(runtime: Any) -> str:
    """BF-1047 (#2106): the last named teardown step ``shutdown()`` entered on ``runtime``.

    The names are the labels of the ``steps(...)`` guards in ``shutdown()`` and ``"<label> stop"`` for
    each runtime SQLite sidecar. Work outside those guards (the Phase 1 waits and consolidation, the
    AD-825 drain, the AD-824 sweep, the AD-820 marker, the AD-573 freeze) has no name here; its INFO
    lines in probos.log place it. Returns "" when the attribute is absent or is not a str: a runtime
    whose shutdown() has entered no named step, or a test double that answers every name.
    """
    step = getattr(runtime, "_shutdown_step_reached", "")
    return step if isinstance(step, str) else ""


def shutdown_has_started(runtime: Any) -> bool:
    """BF-1047 (#2106): True once a ``shutdown()`` of ``runtime`` has passed its BF-598 guard.

    ``shutdown()`` sets ``_shutdown_started`` before its first await, so of the callers that read False
    and then call ``runtime.stop()`` with no await in between, exactly one runs the teardown. Only the
    bool True counts: a runtime built before the field existed, or a test double that answers every
    name, reads False.
    """
    return getattr(runtime, "_shutdown_started", False) is True


class _RollbackSteps:
```

**P-SD-3** (the class docstring states the record)

SEARCH:
```python
    ``with steps("name", component):`` around one teardown step does nothing at all when
    ``rollback`` is False, so a normal stop is the function it was: a failing step
    propagates, with the same traceback and the same log lines. In a rollback a step that
```
REPLACE:
```python
    ``with steps("name", component):`` around one teardown step records the step's name on the
    runtime given to the guard (``shutdown_step_reached``, BF-1047) and does nothing else when
    ``rollback`` is False, so a normal stop is the function it was: a failing step
    propagates, with the same traceback and the same log lines. In a rollback a step that
```

**P-SD-4** (the guard takes the runtime)

SEARCH:
```python
    def __init__(self, rollback: bool) -> None:
        self._rollback = rollback
        # Only a rollback reads the running task: a normal stop must not depend on it.
```
REPLACE:
```python
    def __init__(self, rollback: bool, runtime: Any = None) -> None:
        self._rollback = rollback
        # BF-1047: the runtime whose step record each named step updates, in a normal stop and in a
        # rollback alike. None (a guard built on its own, as some tests do) records nothing.
        self._runtime = runtime
        # Only a rollback reads the running task: a normal stop must not depend on it.
```

**P-SD-5** (each named step is recorded)

SEARCH:
```python
    def __call__(
        self, step: str, component: Any = None,
    ) -> contextlib.AbstractContextManager[None]:
        if not self._rollback:
            return contextlib.nullcontext()
        return self._best_effort(step, component)
```
REPLACE:
```python
    def __call__(
        self, step: str, component: Any = None,
    ) -> contextlib.AbstractContextManager[None]:
        if self._runtime is not None:
            _record_step_reached(self._runtime, step)
        if not self._rollback:
            return contextlib.nullcontext()
        return self._best_effort(step, component)
```

**P-SD-6** (shutdown() hands its runtime to the guard)

SEARCH:
```python
    runtime._shutdown_started = True
    deferred_shutdown_cancellation: asyncio.CancelledError | None = None
    steps = _RollbackSteps(rollback)
```
REPLACE:
```python
    runtime._shutdown_started = True
    deferred_shutdown_cancellation: asyncio.CancelledError | None = None
    steps = _RollbackSteps(rollback, runtime=runtime)
```

### Section 3: `src/probos/__main__.py`

**P-MN-1** (time)

SEARCH:
```python
import subprocess
import sys
from pathlib import Path
```
REPLACE:
```python
import subprocess
import sys
import time
from pathlib import Path
```

**P-MN-2** (the awaitable type)

SEARCH:
```python
if TYPE_CHECKING:
    import httpx

    from probos.config import SystemConfig
```
REPLACE:
```python
if TYPE_CHECKING:
    from collections.abc import Awaitable

    import httpx

    from probos.config import SystemConfig
```

**P-MN-3** (the bounded stop's outcome and its line)

SEARCH:
```python
async def _boot_and_run(config_path: Path | None = None, fresh: bool = False, data_dir: Path | None = None, verbose: bool = False) -> None:
    """Boot runtime and launch interactive shell."""
    runtime, config, console = await _boot_runtime(config_path, fresh, data_dir, verbose=verbose)
```
REPLACE:
```python
# BF-1047 (#2106): the probos.log record of how the console or server path's bounded runtime.stop()
# ended, written just before that path ends the process with os._exit(0). The console messages stay as
# they were. With the route's "/api/system/shutdown calling os._exit(0)" line, a stop the process ends
# itself leaves one such line after "ProbOS shutting down..."; a stop record with neither was ended from
# outside the process, unless the write failed or a root level above WARNING hid the route's lines.
_STOP_LOG = logging.getLogger("probos.stop")
# Its own level: the configuration accepts a root level of ERROR or CRITICAL, which would hide the line
# from the INFO file handler.
_STOP_LOG.setLevel(logging.WARNING)
_STOP_RETURNED = "runtime.stop() returned"
_STOP_BOUND = "the 10 s bound ended runtime.stop() (wait_for raised TimeoutError)"
_STOP_RAISED = "runtime.stop() raised"
_STOP_INTERRUPTED = "runtime.stop() was interrupted (KeyboardInterrupt or SystemExit)"
_STOP_UNFINISHED = "runtime.stop() did not finish (the task awaiting it was cancelled)"


def _log_runtime_stop_end(
    path: str,
    outcome: str,
    started: float,
    runtime: ProbOSRuntime,
    error: BaseException | None,
) -> None:
    """BF-1047: write the probos.stop line of ``_await_runtime_stop``.

    It never raises: the caller's os._exit(0) follows it.
    """
    try:
        # Imported at the call, as ProbOSRuntime.stop() imports shutdown().
        from probos.startup.shutdown import shutdown_step_reached

        _STOP_LOG.warning(
            "BF-1047: %s; the %s path ends the process next (os._exit), %.1f s after the bounded "
            "stop began; last named shutdown step entered: %r",
            outcome,
            path,
            time.monotonic() - started,
            shutdown_step_reached(runtime),
            exc_info=error,
        )
    except Exception:  # a line that cannot be written must not keep the process from ending
        pass


async def _await_runtime_stop(
    runtime: ProbOSRuntime,
    console: Console,
    path: str,
    bounded_stop: Awaitable[None],
) -> bool:
    """BF-1047: await the caller's bounded runtime.stop(), print its outcome and log it.

    ``bounded_stop`` is the caller's ``runtime.stop()`` bounded to 10 s by ``asyncio.wait_for``, and ``path``
    is ``"console"`` or ``"server"``. The console messages are the ones both paths printed before: the
    console path printed nothing for an interruption of its stop and lets it propagate. In a ``finally``
    it writes one WARNING line to the ``probos.stop`` logger (``_log_runtime_stop_end``): the outcome,
    the path, the seconds since the bounded stop began and the last named teardown step ``shutdown()``
    had entered. A cancellation of the awaiting task, and an interruption on the console path,
    propagate after the line. Returns True only when runtime.stop() returned.
    """
    started = time.monotonic()
    outcome = _STOP_UNFINISHED
    error: BaseException | None = None
    try:
        await bounded_stop
        outcome = _STOP_RETURNED
        console.print(" [green]done[/green]")
    except asyncio.TimeoutError:
        outcome = _STOP_BOUND
        console.print(" [yellow]timed out (10s)[/yellow]")
    except (KeyboardInterrupt, SystemExit):
        outcome = _STOP_INTERRUPTED
        if path != "server":
            raise
        console.print(" [yellow]interrupted[/yellow]")
    except Exception as e:
        outcome = _STOP_RAISED
        error = e
        console.print(f" [yellow]warn: {e}[/yellow]")
    finally:
        _log_runtime_stop_end(path, outcome, started, runtime, error)
    return outcome == _STOP_RETURNED


async def _boot_and_run(config_path: Path | None = None, fresh: bool = False, data_dir: Path | None = None, verbose: bool = False) -> None:
    """Boot runtime and launch interactive shell."""
    runtime, config, console = await _boot_runtime(config_path, fresh, data_dir, verbose=verbose)
```

**P-MN-4** (the console path)

SEARCH:
```python
        console.print("  [dim]Stopping runtime...[/dim]", end="")
        try:
            await asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=10)
            console.print(" [green]done[/green]")
        except asyncio.TimeoutError:
            console.print(" [yellow]timed out (10s)[/yellow]")
        except Exception as e:
            console.print(f" [yellow]warn: {e}[/yellow]")
        finally:
            console.print("[dim]ProbOS stopped.[/dim]")
            os._exit(0)
```
REPLACE:
```python
        console.print("  [dim]Stopping runtime...[/dim]", end="")
        try:
            await _await_runtime_stop(
                runtime,
                console,
                "console",
                asyncio.wait_for(runtime.stop(reason=getattr(shell, '_quit_reason', '')), timeout=10),
            )
        finally:
            console.print("[dim]ProbOS stopped.[/dim]")
            os._exit(0)
```

**P-MN-5** (the server path)

SEARCH:
```python
        console.print("  [dim]Stopping runtime...[/dim]", end="")
        runtime_closed = False
        try:
            await asyncio.wait_for(runtime.stop(), timeout=10)
            runtime_closed = True
            console.print(" [green]done[/green]")
        except asyncio.TimeoutError:
            console.print(" [yellow]timed out (10s)[/yellow]")
        except (KeyboardInterrupt, SystemExit):
            console.print(" [yellow]interrupted[/yellow]")
        except Exception as e:
            console.print(f" [yellow]warn: {e}[/yellow]")
        finally:
            console.print("[dim]ProbOS stopped.[/dim]")
```
REPLACE:
```python
        console.print("  [dim]Stopping runtime...[/dim]", end="")
        runtime_closed = False
        try:
            runtime_closed = await _await_runtime_stop(
                runtime, console, "server", asyncio.wait_for(runtime.stop(), timeout=10),
            )
        finally:
            console.print("[dim]ProbOS stopped.[/dim]")
```

### Section 4: `tests/test_bf1047_shutdown_freeze.py`

**P-T-1** (`tests/test_bf1047_shutdown_freeze.py`), CREATE:
```python
"""BF-1047 (#2106), slice 1: a second shutdown request does not end a running stop, and a bounded stop
writes how it ended, with the step it reached, to probos.log.

The route's process exit belongs to the path whose runtime.stop() entered shutdown() first: a request
that finds shutdown_has_started(runtime) True after its start delay calls neither runtime.stop() nor the
exit. The console and server paths of __main__ await their bounded stop through _await_runtime_stop,
which keeps their console messages and writes one WARNING line to the probos.stop logger naming the
outcome, the seconds since the bounded stop began and shutdown_step_reached(runtime). No test waits out a
stop: a held stop waits on an asyncio.Event, the bound case times out a stop that never returns, and the
route's exit is replaced through the module name _exit_process.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient
from rich.console import Console

import probos.__main__ as main_module
import probos.runtime as runtime_module
from probos.api import create_app
from probos.config import MemoryConfig, SystemConfig
from probos.routers import system as system_routes
from probos.runtime import ProbOSRuntime
from probos.startup.shutdown import shutdown, shutdown_has_started, shutdown_step_reached
from tests.fixtures.logger_levels import restored_logger_levels
from tests.fixtures.runtime_lifecycle import BareRuntime

_ROUTE_LOGGER = "probos.routers.system"
_STOP_LOGGER = "probos.stop"
_SHUTDOWN = "/api/system/shutdown"


def _no_waits() -> SystemConfig:
    return SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))


class _HeldStop:
    """runtime.stop() as the route sees it.

    The first call marks the stop started, as shutdown() does before its first await, sets ``entered``
    and waits for ``release``. A later call returns at once, as the BF-598 guard makes shutdown() do.
    """

    def __init__(self, runtime: Any) -> None:
        self._runtime = runtime
        self.calls: list[str] = []
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, reason: str = "") -> None:
        self.calls.append(reason)
        if self.entered.is_set():
            return
        self._runtime._shutdown_started = True
        self.entered.set()
        await self.release.wait()


class _HangingStop:
    """A component whose stop() never returns: it sets ``entered`` and waits on an event nobody sets."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def stop(self) -> None:
        self.entered.set()
        await asyncio.Event().wait()


class _GatedAsyncio:
    """The route module's ``asyncio`` with ``sleep`` parked: each call records its delay and waits for
    ``release``; ``both_parked`` is set when two tasks are inside it. Every other name is asyncio's own."""

    def __init__(self) -> None:
        self.delays: list[float] = []
        self.both_parked = asyncio.Event()
        self.release = asyncio.Event()

    async def sleep(self, delay: float) -> None:
        self.delays.append(delay)
        if len(self.delays) == 2:
            self.both_parked.set()
        await self.release.wait()

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)


def _route_runtime() -> Any:
    runtime = MagicMock(spec=ProbOSRuntime)
    runtime._started = True
    return runtime


def _route_app(runtime: Any) -> tuple[Any, list[asyncio.Task[Any]]]:
    """The real app with its task tracker wrapped, so the test holds every task the route schedules."""
    app = create_app(runtime)
    scheduled: list[asyncio.Task[Any]] = []
    real_track_task = app.state.track_task

    def spy_track_task(coro: Any, *, name: str | None = None) -> asyncio.Task[Any]:
        task = real_track_task(coro, name=name)
        scheduled.append(task)
        return task

    app.state.track_task = spy_track_task
    return app, scheduled


def _route_refusals(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == _ROUTE_LOGGER and record.getMessage().startswith("BF-1047: ")
    ]


def _stop_lines(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == _STOP_LOGGER]


@pytest.fixture
def exits(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The route's process exit, replaced: each call appends its status instead of ending the process."""
    statuses: list[int] = []
    monkeypatch.setattr(system_routes, "_exit_process", statuses.append)
    return statuses


async def test_a_second_request_during_a_held_stop_does_not_end_the_process_before_the_first_stop_returns(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """The acceptance case: the first request's stop is held open and the second request arrives while
    it runs. Until ``release`` the process has not been ended and stop() ran once; after it, the first
    request ends the process once. Both answers are the route's usual answer."""
    monkeypatch.setattr(system_routes, "SHUTDOWN_START_DELAY_S", 0.0)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    held = _HeldStop(runtime)
    runtime.stop = held
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post(_SHUTDOWN, json={"reason": "first"})
        await asyncio.wait_for(held.entered.wait(), timeout=10)
        second = await client.post(_SHUTDOWN, json={"reason": "second"})
        assert len(scheduled) == 2
        await asyncio.wait_for(scheduled[1], timeout=10)

        assert exits == []
        assert held.calls == ["first"]
        assert not scheduled[0].done()

        held.release.set()
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert exits == [0]
    assert held.calls == ["first"]
    assert first.status_code == 200 and second.status_code == 200
    assert first.json() == {"status": "shutting_down", "reason": "first"}
    assert second.json() == {"status": "shutting_down", "reason": "second"}
    [refusal] = _route_refusals(caplog)
    assert "found a stop already running" in refusal and "reason='second'" in refusal


async def test_two_requests_answered_inside_the_start_delay_run_one_stop_and_end_the_process_once(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """Two presses inside the start delay. A gated asyncio.sleep parks both route tasks in the delay and
    releases them only when both are parked. The first to wake runs the stop; the second wakes after it
    and finds the stop running. A check made before the delay would let both call runtime.stop()."""
    gate = _GatedAsyncio()
    monkeypatch.setattr(system_routes, "asyncio", gate)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    held = _HeldStop(runtime)
    runtime.stop = held
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        await client.post(_SHUTDOWN, json={"reason": "first"})
        await client.post(_SHUTDOWN, json={"reason": "second"})
        assert len(scheduled) == 2
        await asyncio.wait_for(gate.both_parked.wait(), timeout=10)
        assert gate.delays == [system_routes.SHUTDOWN_START_DELAY_S] * 2
        assert held.calls == []

        gate.release.set()
        await asyncio.wait_for(held.entered.wait(), timeout=10)
        await asyncio.wait_for(scheduled[1], timeout=10)

        assert exits == []
        assert held.calls == ["first"]

        held.release.set()
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert exits == [0]
    assert held.calls == ["first"]
    assert len(_route_refusals(caplog)) == 1


async def test_a_request_during_a_stop_another_path_began_neither_stops_nor_ends_the_process(
    monkeypatch: pytest.MonkeyPatch, exits: list[int], caplog: pytest.LogCaptureFixture,
) -> None:
    """The console or server path's shutdown() has begun (its flag is set) when the Bridge request
    arrives: that path owns the exit, and the request's answer is the usual one."""
    monkeypatch.setattr(system_routes, "SHUTDOWN_START_DELAY_S", 0.0)
    caplog.set_level(logging.WARNING, logger=_ROUTE_LOGGER)
    runtime = _route_runtime()
    runtime._shutdown_started = True
    runtime.stop = AsyncMock()
    app, scheduled = _route_app(runtime)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(_SHUTDOWN, json={"reason": "late"})
        assert len(scheduled) == 1
        await asyncio.wait_for(scheduled[0], timeout=10)

    assert response.status_code == 200
    assert response.json() == {"status": "shutting_down", "reason": "late"}
    runtime.stop.assert_not_awaited()
    assert exits == []
    [refusal] = _route_refusals(caplog)
    assert "found a stop already running" in refusal and "reason='late'" in refusal


@pytest.mark.parametrize(
    ("attribute", "step"),
    [("knowledge_edges", "knowledge edge store stop"), ("acm", "ACM stop")],
    ids=["sidecar", "named-step"],
)
async def test_the_bound_ending_a_stop_that_hangs_in_a_step_writes_that_step_to_the_stop_log(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, attribute: str, step: str,
) -> None:
    """The real shutdown() on a bare runtime hangs in one step; the server path's helper awaits it
    through asyncio.wait_for, whose bound fires on a stop that never returns. The line names the 10 s
    bound and the step the stop had entered. "sidecar" hangs in the runtime SQLite sidecar step, after
    the elastic team store; "named-step" hangs in a step the shutdown step guard names."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    runtime = BareRuntime(tmp_path / "data", config=_no_waits(), started=True)
    hanging = _HangingStop()
    setattr(runtime, attribute, hanging)
    assert shutdown_has_started(runtime) is False
    assert shutdown_step_reached(runtime) == ""

    stop_task = asyncio.create_task(shutdown(runtime, "bf1047"))
    await asyncio.wait_for(hanging.entered.wait(), timeout=10)
    out = io.StringIO()
    returned = await main_module._await_runtime_stop(
        runtime, Console(file=out, width=200), "server", asyncio.wait_for(stop_task, timeout=0.01),
    )

    assert returned is False
    assert stop_task.cancelled()
    assert shutdown_has_started(runtime) is True
    assert shutdown_step_reached(runtime) == step
    assert "timed out (10s)" in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(
        "BF-1047: the 10 s bound ended runtime.stop() (wait_for raised TimeoutError); "
        "the server path ends the process next (os._exit), "
    )
    assert message.endswith(f"s after the bounded stop began; last named shutdown step entered: {step!r}")


async def _stop_returns() -> None:
    return None


async def _stop_raises() -> None:
    raise RuntimeError("boom")


async def _stop_interrupted() -> None:
    raise SystemExit(3)


@pytest.mark.parametrize(
    ("make_stop", "path", "returned", "printed", "outcome", "with_traceback"),
    [
        (_stop_returns, "console", True, " done", "runtime.stop() returned", False),
        (_stop_raises, "console", False, " warn: boom", "runtime.stop() raised", True),
        (
            _stop_interrupted,
            "server",
            False,
            " interrupted",
            "runtime.stop() was interrupted (KeyboardInterrupt or SystemExit)",
            False,
        ),
    ],
    ids=["returned", "raised", "interrupted"],
)
async def test_each_end_of_the_bounded_stop_keeps_its_console_message_and_writes_one_stop_line(
    caplog: pytest.LogCaptureFixture,
    make_stop: Any,
    path: str,
    returned: bool,
    printed: str,
    outcome: str,
    with_traceback: bool,
) -> None:
    """Each outcome prints the console message the path printed before (an interruption is the server
    path's) and writes one line naming the outcome, the path and the step reached; only a stop that
    raised carries its traceback."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    out = io.StringIO()
    runtime = SimpleNamespace(_shutdown_step_reached="ACM stop")

    result = await main_module._await_runtime_stop(
        runtime, Console(file=out, width=200), path, make_stop(),
    )

    assert result is returned
    assert printed in out.getvalue()
    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert record.levelno == logging.WARNING
    assert message.startswith(f"BF-1047: {outcome}; the {path} path ends the process next (os._exit), ")
    assert message.endswith("s after the bounded stop began; last named shutdown step entered: 'ACM stop'")
    assert (record.exc_info is not None) is with_traceback


async def test_an_interruption_of_the_console_paths_stop_propagates_after_its_line_and_prints_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The console path never caught an interruption of its stop: it went on to its finally, which ends
    the process. It still does, after the line."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    out = io.StringIO()

    with pytest.raises(SystemExit):
        await main_module._await_runtime_stop(
            SimpleNamespace(), Console(file=out, width=200), "console", _stop_interrupted(),
        )

    assert out.getvalue() == ""
    [record] = _stop_lines(caplog)
    assert record.getMessage().startswith(
        "BF-1047: runtime.stop() was interrupted (KeyboardInterrupt or SystemExit); "
        "the console path ends the process next (os._exit), "
    )


async def test_a_cancelled_bounded_stop_still_writes_its_line_and_the_cancellation_goes_on(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A cancellation of the task awaiting the stop: the line is written in the helper's finally and
    the cancellation reaches the caller, whose own finally ends the process."""
    caplog.set_level(logging.WARNING, logger=_STOP_LOGGER)
    entered = asyncio.Event()

    async def held() -> None:
        entered.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(
        main_module._await_runtime_stop(
            SimpleNamespace(), Console(file=io.StringIO(), width=200), "console", held(),
        )
    )
    await asyncio.wait_for(entered.wait(), timeout=10)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=10)

    [record] = _stop_lines(caplog)
    message = record.getMessage()
    assert message.startswith(
        "BF-1047: runtime.stop() did not finish (the task awaiting it was cancelled); "
        "the console path ends the process next (os._exit), "
    )
    assert message.endswith("last named shutdown step entered: ''")


def test_the_readers_report_nothing_for_a_runtime_whose_shutdown_never_began(tmp_path: Path) -> None:
    """BareRuntime answers every unknown name with None and a bare MagicMock with a MagicMock; neither
    is a step name or the bool True. A SimpleNamespace has neither attribute."""
    for runtime in (BareRuntime(tmp_path / "data"), MagicMock(), SimpleNamespace()):
        assert shutdown_step_reached(runtime) == ""
        assert shutdown_has_started(runtime) is False


def test_the_route_ends_the_process_with_os_exit_after_a_one_second_delay_by_default() -> None:
    assert system_routes._exit_process is os._exit
    assert system_routes.SHUTDOWN_START_DELAY_S == 1.0


@contextmanager
def _real_logging(level: str, data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Run the real _setup_logging(level) over ``data_dir`` and yield the probos.log it writes.

    The root logger's handlers are taken off first, as tests/test_bf748_file_log_carries_the_date.py
    does, so the redacting formatter that _setup_logging installs touches only the handlers it adds.
    Afterwards the file handler is closed and the root handlers, the root level and every named
    logger's level are put back (BF-993: _setup_logging pins eleven loggers at WARNING).
    """
    root = logging.getLogger()
    handlers, root_level = root.handlers[:], root.level
    monkeypatch.setattr(runtime_module, "_platform_data_dir", lambda: data_dir)
    root.handlers[:] = []
    try:
        with restored_logger_levels():
            main_module._setup_logging(level)
            yield data_dir / "logs" / "probos.log"
    finally:
        for handler in root.handlers[:]:
            if isinstance(handler, logging.FileHandler):
                handler.close()
        root.handlers[:] = handlers
        root.setLevel(root_level)


@pytest.mark.parametrize("level", ["INFO", "WARNING", "ERROR", "CRITICAL"])
def test_the_stop_line_reaches_probos_log_at_every_accepted_root_level(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, level: str,
) -> None:
    """The real handlers of _setup_logging: the root logger takes the configured level and the file
    handler takes INFO and above. The line is written on the probos.stop logger, which has its own
    WARNING level, so it reaches the file at each root level the configuration accepts."""
    with _real_logging(level, tmp_path, monkeypatch) as log_file:
        root = logging.getLogger()
        assert root.level == getattr(logging, level)

        main_module._log_runtime_stop_end(
            "console", "runtime.stop() returned", time.monotonic(), SimpleNamespace(), None,
        )
        for handler in root.handlers:
            handler.flush()
        lines = [
            line for line in log_file.read_text(encoding="utf-8").splitlines() if "BF-1047:" in line
        ]

    assert len(lines) == 1
    assert "WARNING" in lines[0] and "probos.stop" in lines[0]
```

### Section 5: `PROGRESS.md`

**P-1** (the entry directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1047 (2026-12-08), #2106, slice 1 -- a second shutdown request does not end a running stop, and the console and server paths log how their bounded stop ended, with the step it reached.**
- **Cause.** The live log (2026-09-21 to 2026-12-01) holds 22 stop records and 12 working-memory freeze lines. Three stops were ended by a second `/api/system/shutdown` request: its `runtime.stop()` returned at once through the BF-598 guard and its `os._exit(0)` ended the first stop before the freeze. Seven stalled in Phase 2 after `AD-1286: ElasticTeamStore stopped` with no request in the log; the 10 s bound of the console and server paths printed its outcome only to the console, so the file log could not tell the bound, a raised step and an outside kill apart.
- **Change.** After its 1 s start delay, a `/api/system/shutdown` request that finds `shutdown_has_started(runtime)` True calls neither `runtime.stop()` nor the exit and logs `BF-1047: /api/system/shutdown found a stop already running`; the answer is unchanged. The process exit belongs to the path whose `runtime.stop()` entered `shutdown()` first. `shutdown()` records the last named teardown step it entered (every `steps(...)` label and each runtime SQLite sidecar), read by `shutdown_step_reached(runtime)`. Both `__main__` paths keep `asyncio.wait_for(runtime.stop(...), timeout=10)` and their console messages, and write one `probos.stop` WARNING line before `os._exit(0)`: the outcome (returned, the 10 s bound, raised, interrupted, cancelled), the seconds since the bounded stop began and the step reached.
- **Unchanged.** The teardown order, the 10 s bound, the start delay, the route's answer, the BF-598 guard.
- **Open.** Slice 2 (where the working-memory freeze stands, or the bound) waits on the new lines from a few live stops; #2106 stays open. Tests `tests/test_bf1047_shutdown_freeze.py` (16 cases). Contract `prompts/bf-1047-shutdown-freeze.md`.
```

### Section 6: `DECISIONS.md`

**D-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1047 -- one stop owns the process exit, and a bounded stop says how it ended (2026-12-08, #2106, slice 1)

- **Who ends the process.** The path whose `runtime.stop()` entered `shutdown()` first. A Bridge request that finds a stop running (`shutdown_has_started`, checked after its start delay with no await before `runtime.stop()`) neither stops nor exits, and answers as before. A hung Bridge stop has no bound and is ended from outside the process. Rejected: a second request that waits and exits through the same step (the first request's exit ends both); a new HTTP status (no caller reads the body); a lock or task handle in app state (it misses a stop the console or server path began).
- **Step reached.** `shutdown()`'s step guard (`_RollbackSteps`) records each named step's label on the runtime, and the sidecar loop records each sidecar; `shutdown_step_reached` reads it. Work outside the guards is placed by its own INFO lines. Rejected: an INFO line per step (about 70 a stop); a phase enum (a second state machine); a `CancelledError` handler around the whole `shutdown()` body (a reindent of a function whose AST tests pin).
- **The line.** One WARNING line on the `probos.stop` logger in both `__main__` paths, written in a `finally` before `os._exit(0)`, for every outcome; the logger has its own WARNING level, so a root level of ERROR or CRITICAL does not hide it. The console path lets an interruption of its stop propagate after the line, as before. After a stop record, neither it nor the route's `calling os._exit(0)` line means an outside kill, unless the write failed or a root level above WARNING hid the route's lines.
- **Not decided here.** Whether the AD-573 freeze moves into Phase 1 or the bound changes: slice 2, on the lines of a few live stops.
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, and `tests/test_bf1047_shutdown_freeze.py` is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-RS-4: the `if shutdown_has_started(runtime):` block deleted | T1, T2, T3 |
| M2 | P-RS-4: the check moved after `await runtime.stop(...)` | T1 (`calls`), T3 (stop awaited) |
| M3 | P-RS-4: the check moved before `await asyncio.sleep(SHUTDOWN_START_DELAY_S)` | T2 (both tasks have checked before they are released from the delay) |
| M4 | P-RS-4: `_exit_process(0)` deleted | T1 (`exits == [0]`) |
| M5 | P-RS-3: `_exit_process` bound to `lambda status: None` | T8 |
| M6 | P-SD-2: `is True` replaced by `bool(...)` in `shutdown_has_started` | T7 |
| M7 | P-SD-2: `shutdown_step_reached` returns the `getattr` value unchecked | T7, T4 (the "" before the stop) |
| M8 | P-SD-5: the record in `__call__` deleted | T4 `named-step` |
| M9 | P-SD-6: `_RollbackSteps(rollback)` without the runtime | T4 `named-step` |
| M10 | P-SD-1: the sidecar record deleted | T4 `sidecar` |
| M11 | P-MN-3: the `TimeoutError` branch sets `_STOP_RETURNED` | T4 |
| M12 | P-MN-3: `return outcome == _STOP_RETURNED` replaced by `return True` | T4, T5 `raised`, `interrupted` |
| M13 | P-MN-3: the `_log_runtime_stop_end` call deleted | T4, T5, T6 |
| M14 | P-MN-3: the call moved from the `finally` to after the try statement | T6 |
| M15 | P-MN-3: `exc_info=error` removed | T5 `raised` |
| M16 | P-MN-3: the `(KeyboardInterrupt, SystemExit)` branch deleted | T5 `interrupted` (the SystemExit escapes: fails or errors), T10 (the line names an unfinished stop) |
| M17 | P-MN-3: `_STOP_LOG.setLevel(logging.WARNING)` deleted | T9 `ERROR`, `CRITICAL` |
| M18 | P-MN-3: `if path != "server":` and its `raise` deleted (the console path prints and swallows an interruption) | T10 |

Not killed by a test: P-MN-4 or P-MN-5 passing the other path's name, or the server path ignoring the helper's return; these are review properties 3 and 4.

## 8. What This Does NOT Change

- The order of the teardown in `shutdown()`, every wait in it, and where the AD-573 freeze stands (slice 2).
- The 10 s bound on `runtime.stop()` at both `__main__` call sites, the 5 s bound on each adapter, and `os._exit(0)` after them.
- The route's 1 s start delay, its answer, its entry and exit lines and its handler flush.
- The BF-598 guard and the AD-820 marker; BF-1041's `vessel_run` record and its boot line.
- The pidfile rule of AD-1341 S1 A6 (removed only when `runtime.stop()` returned).
- A rollback (BF-882): its steps also record their names; nothing else changes.
- The UI and its tests.
- A Ctrl+C during a Bridge stop: the app's lifespan cancels the route's stop task (`api.py:194-202`) and the server path's stop returns through BF-598 and exits. Slice 2 (section 14).
- Registry counts at the base: `declarations=29, store modules=75, undeclared=46, baselined=46`, delta 0 each; no store module is added.
- Architecture counts: `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`, delta 0 each. `_RollbackSteps` keeps its 11 direct methods and grows by 6 lines (well under 500). The new functions are module functions. `routers/system.py -> probos.startup.shutdown` joins two unranked packages (`architecture-baseline.yaml` ranks only substrate, mesh, consensus, cognitive, experience). No connection or `create_task` is added in `src`.

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `0617f8b4`; every `.py` parses.
2. The focused check (section 5) passes; T1 to T10 (16 cases) pass.
3. M1 to M18 are each killed by the test named in section 7.
4. One broad gate with a receipt (the orchestrator's).
5. After the merge, the live check in section 12 holds.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. In `_do_shutdown` the `shutdown_has_started(runtime)` check comes after the start delay and immediately before `await runtime.stop(...)`, with no await between them; a task that reads True calls neither `runtime.stop()` nor `_exit_process`, and every request's answer is unchanged.
2. `shutdown()` still sets `_shutdown_started` before its first await, and `_RollbackSteps.__call__` still returns `nullcontext()` in a normal stop: the only new effect of a step guard is the name it records.
3. Each `__main__` path keeps `asyncio.wait_for(runtime.stop(...), timeout=10)` at its call site, prints the same console messages (the console path prints nothing for an interruption of its stop and lets it propagate to its `finally`, as before; the server path prints `interrupted`), and passes its own path name (`"console"` in `_boot_and_run`, `"server"` in `_serve`).
4. The server path's `runtime_closed` is True only when `_await_runtime_stop` saw `runtime.stop()` return, so the pidfile is removed only then.
5. Exactly one `probos.stop` line is written per bounded stop, in a `finally`, for every outcome including a cancellation; writing it cannot raise, so `os._exit(0)` always follows. The logger has its own WARNING level, so the line reaches the INFO file handler at every root level the configuration accepts.
6. The recorded step name is the last `steps(...)` label or `"<label> stop"` sidecar entered; `shutdown_step_reached` returns "" for an absent or non-str value; `shutdown_has_started` is True only for the bool True.
7. No new task, connection, class method, or import from a ranked layer into a lower one.
8. No text of `__main__.py` other than the two `asyncio.wait_for(runtime.stop(...), timeout=10)` call sites matches the regex that `tests/test_bf781_isolation_claims.py` counts (`asyncio\.wait_for\(runtime\.stop\(.{0,80}?\), timeout=(\d+)`): the helper's docstring names the bound in other words.

PR body (the orchestrator keeps #2106 open after this slice):
```
BF-1047 slice 1: a /api/system/shutdown request that finds a stop already running (shutdown_has_started) neither stops the runtime nor ends the process, so a second press of the Bridge button no longer ends the first stop before the working-memory freeze. shutdown() records the last named teardown step it entered, and the console and server paths write one probos.stop line before os._exit(0) naming how their bounded stop ended (returned, the 10 s bound, raised, interrupted, cancelled), the seconds it took and the step reached. The teardown order and the 10 s bound are unchanged; slice 2 decides where the freeze stands from these lines.

Refs #2106
```

Tracking: `PROGRESS.md` (P-1), `DECISIONS.md` (D-1), the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-08, base `0617f8b4`)

- `src/probos/routers/system.py`: `from typing import Any, Callable` `:10`; readiness import `:27`, types `:28`; `logger` `:30`; `router` `:32`; the route 375-415 (`_do_shutdown` 396-412, `asyncio.sleep(1)` `:397`, `os._exit(0)` `:412`, `track_task` `:414`, answer `:415`).
- `src/probos/routers/deps.py:34-36`: `get_task_tracker` reads `app.state.track_task`.
- `src/probos/api.py`: `create_app(runtime, *, ui_dist=None)` `:167`; `_track_task` returns the task 273-282; `app.state.track_task` `:286`; the lifespan cancels background tasks 194-202.
- `src/probos/startup/shutdown.py`:
  - `Callable` imported `:18`; constant waits `:41-42`.
  - `_stop_runtime_sqlite_sidecars` 418-457 (services 429-440, elastic team store `:436`, loop 441-446).
  - `_abandon_last_resort` ends `:642`; `_RollbackSteps` `:645` (docstring 648-650, `__init__` 687-690, `__call__` 697-702); 11 direct methods 687-824.
  - `shutdown` `:954`; BF-598 guard 1000-1006, flag `:1007`, steps `:1009`.
  - Steps before the stop line 1028-1094; `_started` return 1096-1097; stop line `:1106`; Entering Stasis 1113-1137; write grace 1139-1146; flush cancel 1148-1160.
  - Phase 1 1162-1414; drain 1416-1451; sweep 1453-1485; AD-820 1487-1539; Phase 2 `:1541`; sidecars step 1546-1547; ACM 1549-1553; federation transport 2115-2118.
  - Freeze 2121-2140 (`save_all` `:2137`, line `:2138`); vessel clock 2142-2151; pools `:2156`.
- `src/probos/runtime.py`: `_shutdown_started` `:1602`; `stop()` 4444-4447 imports `shutdown` at the call.
- `src/probos/__main__.py`:
  - imports 15-28 (`import sys` `:25`); `Console` `:49`; `ProbOSRuntime` `:61`; `TYPE_CHECKING` 65-77.
  - `_setup_logging` 134-183 (root level `:155`, file handler 173-183 at INFO `:182`); default `log_level` "INFO" (`config_models/core.py:158`).
  - `_boot_and_run` `:741`; console path 774-785; server path 1047-1083 (adapters 1048-1059 at `timeout=5`, runtime 1060-1073, pidfile 1074-1082).
- `src/probos/cognitive/elastic_team_store.py:497` (the stopped line); `src/probos/shutdown_integrity.py:149` (AD-820 line); `src/probos/execution/long_runs.py:74` (2.0 s).
- `src/probos/startup/finalize.py:6746` (`working_memory_store.load_all()` at warm boot); `config_models/cognition.py:287` (`stale_threshold_hours` 24.0).
- UI: `BridgeSystem.tsx:100-115`, `FullSystem.tsx:222-232` (await fetch, body unread).
- Tests read:
  - `tests/test_api_system.py:16-55`, 93-113.
  - `tests/test_bf207_shutdown_episodic_integrity.py:295-314`.
  - `tests/test_bf781_isolation_claims.py:357-383` (`TestShutdownReportsTheRealOuterTimeout`: the regex count of the two stop call sites of `__main__.py`).
  - `tests/test_bf598_shutdown_idempotency.py:226-237`.
  - `tests/test_issue1419_failed_start_rollback.py`: 96-115, 405-406, 1276-1290, 1416-1499, 1618-1629.
  - `tests/fixtures/runtime_lifecycle.py:494-574` (`BareRuntime`; `__getattr__` returns None).
  - `tests/test_ad1270_working_memory_cognition.py:786-820` (the real `shutdown()` on `BareRuntime` runs to the end).
  - `tests/test_builder_api.py:157-169` (tracker spy with `ASGITransport`).
  - `tests/test_ad654d_internal_emitters.py:349-363` (the AST slice is the recreation block only).
  - `tests/fixtures/logger_levels.py` (`restored_logger_levels`, BF-993: `_setup_logging` pins eleven named loggers at WARNING, `__main__.py:187-197`) and `tests/test_bf748_file_log_carries_the_date.py:27-44` (the root handlers taken off around a real `_setup_logging`; T9 follows it).
  - `src/probos/security/pii_redaction.py:84-104` (`apply_redaction_to_handlers` replaces the formatter of every handler on the root logger).
- `pyproject.toml`: `requires-python = ">=3.12"` `:9`; `asyncio_mode = "auto"` `:181`; `addopts` `:196`.
- `docs/development/architecture-baseline.yaml:12-17` (ranked layers).
- Live log: `probos.log.3:8243-8251`; `probos.log.1:18680-18707`.

## 11. Absence Verified (2026-12-08)

- **A1. CLAIM:** none of the new names exists.
  - RUN: ripgrep `shutdown_step_reached|shutdown_has_started|_record_step_reached|_exit_process|SHUTDOWN_START_DELAY_S|probos\.stop\b` over `src`, `tests`, `scripts`, `ui/src`, `docs`; and `_await_runtime_stop|_STOP_|_log_runtime_stop_end` over `__main__.py`.
  - FOUND: none.
  - HOLDS: yes.
- **A2. CLAIM:** no caller reads the route's response body.
  - RUN: ripgrep `system/shutdown` over the repository except logs, node_modules and the venv.
  - FOUND: `BridgeSystem.tsx:107`, `FullSystem.tsx:225` (await fetch, body unread); `BridgeSystemComms.ad1202.test.tsx` (request count and shape); `ad1202-bridge-stations.spec.ts:83`; `test_api_system.py:99`, `:109`; `system.py`; comments at `__main__.py:976`, `:2378`; prompts and historical docs. Nothing in `scripts/` or `.github/`.
  - HOLDS: yes.
- **A3. CLAIM:** no test builds `_RollbackSteps` with a second argument.
  - RUN: ripgrep `_RollbackSteps` over `tests`.
  - FOUND: `test_ad1326_procedure_ledger.py:945` (`rollback=True`), `test_issue1419:1620` (`False`), `:2208` (`True`).
  - HOLDS: yes.
- **A4. CLAIM:** no router imports from `probos.startup` today.
  - RUN: ripgrep `from probos\.startup` over `src/probos/routers`.
  - FOUND: none.
  - HOLDS: yes. P-RS-2 is the first; both packages are unranked.
- **A5. CLAIM:** `_shutdown_started` is written only by `shutdown()` and the runtime's constructor.
  - RUN: ripgrep `_shutdown_started` over `src/probos`.
  - FOUND: `runtime.py:1602` (set), `:3929` (read), `shutdown.py:1000` (read), `:1007` (set).
  - HOLDS: yes.
- **A6. CLAIM:** two tests read the stop call text of `__main__.py`: `test_bf207` (substring pins) and `test_bf781_isolation_claims.py` (a regex count of the call sites); no other test counts or matches it.
  - RUN: ripgrep `wait_for\(runtime\.stop|timed out \(10s\)|runtime_closed|Stopping runtime|_boot_and_run|ProbOS stopped` over `tests` (this search misses a regex written with escaped parentheses, as BF-781's is); then `git grep -l -E "__main__\.py|startup/shutdown\.py|routers/system\.py" -- tests` (39 files), all of which the broad gate ran against the head of section 6 before the docstring was reworded: 61153 passed and one failure, `test_bf781_isolation_claims.py::TestShutdownReportsTheRealOuterTimeout::test_the_number_the_correction_depends_on` (it found the docstring's call text as a third site).
  - FOUND: `test_bf207:298-314` (kept by P-MN-4 and P-MN-5); `test_bf781_isolation_claims.py:373-383` (kept by the docstring wording of P-MN-3); `test_ad1135_setup_cli.py:1561` (replaces `_boot_and_run`); `wait_for(runtime.stop(), timeout=600)` in four AD-1346 tests (their own runtimes).
  - HOLDS: yes.
- **A7. CLAIM:** the route's exit line is not pinned by a test.
  - RUN: ripgrep `calling os._exit` over `tests`.
  - FOUND: none.
  - HOLDS: yes.

## 12. Check again at build time

- **Anchors.** Each SEARCH occurs once in its file at the build base:
  - `system.py` 8-12, 26-28, 30-32, 396-412;
  - `shutdown.py` 441-446, 640-645, 648-650, 687-689, 697-702, 1007-1009;
  - `__main__.py` 24-26, 65-68, 741-743, 775-785, 1060-1073.
  The slices that land before this one (the gate scripts, the self-modification code) touch none of these files; if one does, re-anchor.
- **Tracker anchors.** P-1 anchors on the title line of `PROGRESS.md` and D-1 on the ASCII part of the Era V heading of `DECISIONS.md`; each occurs once, and each new entry goes directly under it. The trackers may use CRLF line endings; keep the file's own.
- **Import.** `python -c "import probos.routers.system"` succeeds (the new `probos.startup.shutdown` import).
- **Live check (the Captain, after the merge; data under `%LOCALAPPDATA%\ProbOS\data`, never `d:\ProbOS\data`):**
  1. Deploy and restart.
  2. Stop through the Bridge (SHUTDOWN, CONFIRM), then press it again within a few seconds. In `logs\probos.log`, after `ProbOS shutting down...`: two `/api/system/shutdown invoked` lines, one `BF-1047: /api/system/shutdown found a stop already running`, then `AD-573: Froze working memory for N agents` before the single `/api/system/shutdown calling os._exit(0)`.
  3. Restart. `probos.log` shows `BF-1041: the previous stop was clean`, and a crew member's STASIS RECORD has no `Stop:` line.
  4. Over the following days, stop two or three times through Ctrl+C in the serve console (or `/quit` in the shell). After each `ProbOS shutting down...` there is one `BF-1047: <outcome>; the server path (or console path) ends the process next (os._exit), N s after the bounded stop began; last named shutdown step entered: '<step>'` line. Note whether `AD-573: Froze working memory` came before it, and the next boot's `BF-1041: the previous stop was ...` line.
  5. Repaired for slice 1: no stop is ended by a second Bridge request, and every stop record is followed by one end line: the route's exit line or one BF-1047 stop line. A stop record with neither was ended from outside, unless the write failed or a root level above WARNING hid the route's lines (the stop line itself is not hidden). The orchestrator records on #2106 each bounded stop's outcome, seconds and step: that is slice 2's input.

## 13. Prior Art and Blind Spots

- **Internal prior work, absorbed.**
  - BF-598 (`shutdown.py:993-1007`): the idempotency flag is the signal the route reads.
  - The 2026-05-12 route logging (`system.py:384-386`) and the heartbeat (`__main__.py:974-977`): the same aim of telling an exit the process makes from an outside kill; the new line completes it for the console and server paths.
  - BF-1041 (#2068, `prompts/bf-1041-unclean-stop-record.md`): reports an unclean stop at the next boot; this slice removes one cause and records the other.
  - AD-1341 S1 A6: the pidfile stays after a stop that did not return; kept through the helper's return value.
- **External prior art, absorbed.** systemd merges a second stop request for a unit into the stop job already installed ("Merged into installed job", `src/core/job.c`) instead of running a second stop. The route does the same: one stop runs, and later requests join it without acting. Source: https://sources.debian.org/data/main/s/systemd/260.1-1/src/core/job.c. `docs/research/reference-projects.md` checked on 2026-12-08: no listed project covers process shutdown; none examined, no rows to update.
- **Blind spot: the bound starts before the stop line.** Crew orchestrator stop and the long-run settle (up to 2 s) run inside the bound before `ProbOS shutting down...`, and Phase 1 adds 3 s of constant waits; the line's seconds show the whole bounded time.
- **Blind spot: a stalled stop with a live loop.** At `probos.log.1:18701-18704` other loggers write for 3 s after the last shutdown line: a teardown await did not return. The step line names it.
- **Blind spot: a step that raises.** Before this slice a step that raised in a normal stop ended it with only a console message; the `raised` line carries its traceback.
- **Residual: a `TimeoutError` raised by a step inside `runtime.stop()`** reads as the bound; the line's seconds (well under 10) tell them apart.
- **Residual: a hung Bridge stop** has no bound; a second press no longer ends it, and an outside kill leaves no end line.
- **Residual: unnamed work.** A stop that ends in Phase 1, the drain, the sweep or the marker names the last guarded step before it; the INFO lines place it.
- **Considered, deferred.** A Ctrl+C during a Bridge stop (section 14); naming the Phase 1 work as steps (only if slice 2's evidence points there).

## 14. Slice 2 (not built under this contract)

Slice 2 decides where the AD-573 freeze stands, or the bound, on live evidence. It waits for the slice 1 lines of at least three console or server stops of the live vessel, recorded on #2106 by the orchestrator: each line's outcome, seconds and step reached, and whether `AD-573: Froze working memory` came before it.
- If the bound fires at the same step each time (for example a sidecar after the elastic team store), slice 2 bounds or repairs that component's stop and moves the freeze ahead of Phase 2, so a stop cut after Phase 1 still saves the working memory.
- If the stops return within the bound, the remaining missing freezes come from outside kills, and the bound stays.
- Slice 2 also takes the cross-path case: a Ctrl+C during a Bridge stop. It shows as `BF-598: shutdown() re-entered` followed by a `runtime.stop() returned` line with about 0 s.

The issue's last two acceptance lines (freeze lines equal stop records or a logged cause; the next boot's `Stop:` line reads clean) are checked after slice 2.
