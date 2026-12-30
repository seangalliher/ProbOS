# BF-1165: a member that leaves the registry is announced, and the reactive reclaim runs when it is switched on

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate; revised after the round 2 review of the candidate; revised after the round 2 repair for a test-hygiene item
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1419, item F-1 of its section "From #1132 / AD-1195" (a register: it stays open).
**Dependencies:** none. **Base:** main, tree `5389a67764a98f468aca4dadc0def761a1572db3`, read at `G:\tmp\gatewt-batch1`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1165, given by the orchestrator, who claims it on #2173 when the build starts.
**Kind:** five source files, one new test file. **Size:** 13 edit blocks in the five source files, 2 tracker blocks, 1 new file of 9 test functions (9 cases).

Design: holds: the runtime hands its emitter to the registry's constructor, and the subscriber that wakes gets the three guards it never needed while it slept: it leaves a recycled member alone, passes over the board run one after another, and shutdown ends them before their store is stopped. The subscriber stays off by default (`config.py:3553`), so a default vessel gains an event that nothing acts on. Round 2 read the shutdown boundary and found no defect in it. The one choice that went past the slice, a shutdown latch that `start()` resets, is withdrawn (section 2.4.1).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

AD-880 lets the Quartermaster re-route a member's work items as soon as that member leaves, instead of at the next sweep of the board (300 s). `AgentRegistry.unregister` sends `AGENT_REMOVED` through `self._emit_event_fn` if it has one (`substrate/registry.py:51-55`). Its constructor takes no emitter, the runtime builds it as `AgentRegistry()` (`runtime.py:702`), and no code in `src/` sets the attribute later. The event is never sent.

An operator who sets `work_board_reconciler.reactive_reclaim: true` gets the log line "AD-880: reactive reclaim subscribed to AGENT_REMOVED" and no reclaim. AD-880's tests set the attribute by hand and call the subscriber by hand, so both halves pass and the seam between them was never crossed.

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, on reading; run R1 of section 4 is the probe. One premise of the register is wider than the code.

| Question | Answer |
|---|---|
| Who should send it | `AgentRegistry.unregister`, the one place where a member leaves (six call sites, section 13) |
| Who subscribes | One listener in `src/`: `_on_agent_removed` (`startup/finalize.py:3351-3366`) |
| Is that listener there today | **No, on a default vessel.** It is registered only when `reactive_reclaim` is true. The default is False and `config/system.yaml:2204-2210` does not set it. The register calls the subscriber inert for want of the event; it is also switched off |
| What is lost today | On a default vessel nothing: the sweep re-routes within 300 s. With the setting on, the whole feature |
| Severity | The register says Medium. I read it as **Low (P3)**: a setting that does nothing, with a safety net behind it |

### 2.2 What starts to run once the event is sent

**On a default vessel:** the event reaches the listeners that take every type. In `src/` that is the HXI's live hub (`api.py:182`). The HXI has no case for `agent_removed` and ignores it (`ui/src/store/useStore.ts:4367`). With NATS connected the event is also one JetStream message on a stream that is made anew at each boot (`startup/nats.py:58`). Its persistence class is not declared (`event_persistence.py:123`), so no row is written.

**With `reactive_reclaim` on,** `QuartermasterAgent.reconcile_for_agent` runs for the first time in production. Read as it stands, with what each finding asks for:

| Situation | What the base would do once the event is sent | This contract |
|---|---|---|
| A member is scaled away or removed | re-routes that member's items at once, with the guards the sweep has: age, backoff, attempts, remote owner | keeps it; T-1's first case drives it whole |
| **A member is recycled** (`spawner.py:120-127`: taken out and put back under the same id) | the event fires although the member stays. The pass finds a live assignee and an open item, and sends the item out a second time (`work_reconciler.py:144-147`) | the listener returns when the registry has the id again |
| **A recycle whose replacement does not start** | two events for one member. Both passes read the board, then both re-route the same item | passes run one after another; the second finds nothing assigned |
| **A sweep and a reclaim at the same time** | the same double send | the same lock |
| **Shutdown, the members** | every member leaves: one event and one pass for each, after the store has stopped (`shutdown.py:2005`, then `:2202`, `:2270`) | the runtime sends no event once shutdown has begun |
| **Shutdown, a reclaim already under way** (running, waiting for its turn, or still to come from an earlier NATS message) | it goes on while its store is stopped: nothing cancels or awaits `_event_listener_tasks`, and a NATS callback is in no set of the runtime | `shutdown()` ends the Quartermaster's passes before the store (section 2.3.1) |
| **A runtime stopped and started again** | the event would be sent, and with NATS each removal would wake the reclaim twice | the registry stays silent in the second run, as it is today in every run; the sweep re-routes. Recorded in section 2.4.1 |
| The emitter raises | the pool would take a finished removal for a failed one and keep the member's id (`pool.py:177-185`) | the registry logs it and returns the member |

**Why the recycle guard sees the replacement.** Between the event and the new registration nothing gives way to the loop: `unregister` returns, the replacement is built, and `register` takes a lock that nobody holds, because no holder awaits inside it (`registry.py:29-51`). The listener is a task, so its first step comes later. If the replacement then fails to start, `spawn` takes it out again and a second event follows (`spawner.py:50-65`).

**The guard is a look at admission, not a reservation.** A member may take the same id while the pass waits for its turn. The pass then finds a live assignee: an item in progress is skipped, and an open one is sent once more (`work_reconciler.py:132-147`). The periodic sweep does the same to every open item of a live member at each round, so this is acceptable.

### 2.3 The repair

| # | Option | What it does to today's behaviour |
|---|---|---|
| 1 | **Chosen.** The emitter is a constructor argument; the runtime passes one that is silent during shutdown; the listener skips a member who is back; one pass at a time; shutdown ends the passes before their store | default vessel: one more event for each removal. Setting on: the feature works |
| 2 | The runtime sets `registry._emit_event_fn` | the same event through a private attribute of another module, and none of the hazards above is covered |
| 3 | Only the emitter, with the hazards recorded | a setting that would send work out twice after a recycle |
| 4 | Retire AD-880: the event, the listener, the setting | less code, but it takes away an option an operator may set, and the sweep's 300 s becomes the only answer |
| 5 | Tick the item: the sweep covers it | the setting goes on saying "subscribed" and doing nothing |

**Which guard stands where.** Silence at shutdown is in the runtime, so it covers every listener present and future. The recycle check is in the listener, because the event itself is true: the instance did leave, and another consumer may want to know. The lock, and the refusal of passes after a stop, are on the Quartermaster, because the ticker, the intent and the listener all call the same instance.

**No new setting, and none is switched on.** Turning `reactive_reclaim` on for a vessel is the operator's choice.

#### 2.3.1 The shutdown boundary (review F1)

`QuartermasterAgent.stop_passes()` sets a flag and then waits for the lock, at most 5 s. `shutdown()` calls it right after the ticker's stop and before the work item store's. Nothing gives way to the loop between the ticker's stop and the flag.

| At that moment | What happens |
|---|---|
| A pass in the middle of an item | it finishes that item (its removal of the assignee, its attempt count, its dispatch), then leaves the rest. The next boot's sweep finds them |
| A pass that waits for its turn | it was in the queue first, gets the lock, sees the flag and returns without reading the board |
| A NATS callback, now or later (NATS stops at `shutdown.py:2347`) | the same: it asks the same instance, is refused and returns |
| The ticker's own pass | cancelled by the ticker's stop, as today; the lock is released with it. An item left without an assignee is sent by the next boot's sweep (`work_reconciler.py:128-131`) |
| A pass that does not end in 5 s | one warning, and shutdown goes on. That pass is not cancelled: it touches the store for its current item at most (a stopped store answers `None`, `False` or an empty list), takes no other item, and then writes its summary |

**What is atomic.** Each store call is one transaction. An item's steps together are not one: removal, attempt count and dispatch are separate calls. So the wait ends on an item's border instead of cancelling inside it.

Between the start of shutdown and that step, reclaims go on as the ticker's sweeps do: the store is still up.

| Rejected | Why |
|---|---|
| Cancel or gather `_event_listener_tasks` in `shutdown()` | does not hold a NATS callback, cuts an item in the middle, and also cancels other listeners' work (a Night Orders page, `runtime.py:2230-2236`) |
| A check of the latch in the listener | refuses new calls only; a pass that runs or waits goes on |
| Admission only: the flag with no wait, and the pass under way recorded | the pass in the middle of an item then meets a stopped store: the assignee is gone, and the attempt count and the dispatch are lost. That is round 1's F1 for one item. The wait is eight lines, and round 2 found nothing wrong in it |
| The call inside `BoardReconcilerTicker.stop()` (no edit of `shutdown.py`) | `tests/test_ad876_reconciler_wiring.py:265-275` stops one ticker and gives the same Quartermaster to another |

The limit of four source files was mine, and `startup/shutdown.py` is the fifth: it owns the order of the stops. The new step uses `try/except` like the ticker's step above it, not the `steps(...)` guard, whose labels `tests/test_issue1419_failed_start_rollback.py:1438-1442` lists one by one.

### 2.4 Out of scope, recorded

| Item | Effect of this change (by reading) |
|---|---|
| F-6 (`BACKUP_*` sent from a worker thread) | none. `unregister` is a coroutine, so this event is always sent on the loop |
| F-7 (`CredentialStore` receives its emitter late) | none. It is the same defect in a milder form; this contract's constructor argument is the pattern for it |
| F-3, F-4, F-5, F-8 | none: other files, other events |
| A new pass still starts with a read of up to `scan_limit` items of each status | as the sweep; for a pool that is scaled down often this is one read for each member that leaves. Recorded, not measured |
| A removed member's item younger than 30 s waits for the sweep | AD-878's age guard, as today |
| **Review F3:** an episode write that never returns holds the lock, so no later pass runs (`quartermaster.py:202`, `:475`, base) | injected only, and recorded, not repaired. A sweep whose write hangs already stops every later sweep today, because the ticker awaits it; new is only that a reclaim or an intent whose write hangs does so too. A time limit would cut an episode's write in the middle, which needs its own look at the episode store. Shutdown is not held by it: it waits 5 s at most |
| **Reviews F2 and R2-1:** one runtime object that is stopped and started again | not repaired, and not made worse (section 2.4.1) |

#### 2.4.1 A runtime that is started again (reviews F2 and R2-1)

`start()` does not refuse a stopped runtime, but its second run does not work today, and this slice does not change that. In `src/` one place builds a runtime and starts it (`__main__.py:700`, `:717`): one process, one run.

| What stays from the first run (base) | What it does in the second |
|---|---|
| `_shutdown_started`: set at `shutdown.py:1109`, never set back | the second stop returns at BF-598's guard (`:1102`) and leaves every store and agent up. This is AD-1382's round 2 finding R2-2 |
| `_nats_events_wired`: False only in the constructor (`runtime.py:1594`), True at `:1978` | with NATS, a listener of the second run is subscribed when it registers (`:1779-1780`) and again by the bulk wiring (`:1976-1977`, called at `finalize.py:7303-7304`); `js_subscribe` does not see that they are the same (`mesh/nats_bus.py:1047-1087`) |
| `_event_listeners`: never emptied | the bulk wiring subscribes the first run's listeners to the new bus too |

The durable event router is not on this list: `start()` arms it again (`runtime.py:2949`; `substrate/durable_events.py:197-208`). Whether the rest of a runtime works in a second run is not verified.

Round 1's repair reset the latch in `start()`. That sent removals through the second row: one removal, two wakes of the new Quartermaster (the lock keeps them apart, but the second still reads the board and writes a summary). **The reset is withdrawn.**

**What a second run's registry does meanwhile:** it stays silent, because its emitter reads the same latch as the other readers. That is the conservative side: it is what every run does today, and the periodic sweep re-routes a leaver's items within 300 s.

**What a repair needs, all of it together:** a latch per run; a wiring flag per run, reset before the new run's first listener registers; and an owner for the listeners, who takes the first run's out and keeps those registered before any start. The bus itself needs nothing when its stop succeeds: it empties its own lists there (`nats_bus.py:731-758`), and each start makes a new one (`runtime.py:2954`). This is the lifecycle of the runtime, not of one event, so it is its own item. The cheaper honest answer may be that `start()` refuses a stopped runtime.

| Finding | State after this slice |
|---|---|
| AD-1382's R2-2 | untouched by this slice |
| F2 of this contract | recorded, not repaired |
| R2-1 | not introduced: nothing sends a removal in a second run. Its cause in the base is recorded with F2 |

### 2.5 Consumers and tests

| Who | What happens |
|---|---|
| `AgentRegistry()` with no argument | works as before: no emitter, no event. One caller in `src/`; the tests' callers stay as they are |
| Tests that set `registry._emit_event_fn` (`tests/test_ad880_reactive_reclaim.py:92`, `:105`, `:128`) | pass: the attribute keeps its name |
| `test_ad880_reactive_reclaim.py:250-268` (calls the listener with a member who is not registered) | passes: the guard lets it through |
| Callers of `reconcile` and `reconcile_for_agent` (`mesh/board_reconciler_ticker.py:83`, `quartermaster.py:149`, `finalize.py:3355`) | no change; a second call waits for the first, and a call after `stop_passes()` gets the "degraded" counts a Quartermaster without collaborators returns |
| Doubles that `shutdown()` runs on | one without the attribute, or with None (`BareRuntime`), skips the new step; AD-1278's `_SeamRuntime` answers with an object that may be called and awaited, so the step does nothing; a `MagicMock` raises a `TypeError` that the step logs, as the ticker's step does |
| `tests/test_ad1360_s2b_direct_producer_guard.py:35-36` (names both methods) | passes: it reads function names from the syntax tree, and the methods keep theirs |
| Tests that boot a runtime and listen to every event | could see `agent_removed` after a removal. By search (section 14) none counts or pins events across one: the files that replace a started runtime's emitter remove no member, the started runtimes that recycle one (`test_runtime.py:70`, `test_persistent_identity.py:380`) replace no emitter, and `test_hxi_events.py` filters by type. The broad gate is the proof |

No existing test pins that the event is absent.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/substrate/registry.py`, `src/probos/runtime.py`, `src/probos/startup/finalize.py`, `src/probos/startup/shutdown.py`, `src/probos/agents/quartermaster.py`, the new test. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #1419.`

C1's subject: `agent registry: send AGENT_REMOVED, and guard the reclaim it wakes (#1419 F-1)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test that needs a change to pass; a sixth file under `src/`.

### Q-1: `src/probos/substrate/registry.py` (three blocks, base `:5-7`, `:24-25`, `:52-56`)

SEARCH:
```python
import asyncio
import logging
from typing import TYPE_CHECKING
```
REPLACE:
```python
import asyncio
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any
```

SEARCH:
```python
    def __init__(self) -> None:
        self._agents: dict[AgentID, BaseAgent] = {}
```
REPLACE:
```python
    def __init__(self, emit_event: Callable[[EventType, dict[str, Any]], None] | None = None) -> None:
        self._emit_event_fn = emit_event  # BF-1165 (#1419 F-1)
        self._agents: dict[AgentID, BaseAgent] = {}
```

SEARCH:
```python
        if agent is not None:
            emit = getattr(self, "_emit_event_fn", None)
            if emit is not None:
                emit(EventType.AGENT_REMOVED, {"agent_id": agent_id, "agent_type": agent_type})
        return agent
```
REPLACE:
```python
        if agent is not None and self._emit_event_fn is not None:
            try:
                self._emit_event_fn(EventType.AGENT_REMOVED, {"agent_id": agent_id, "agent_type": agent_type})
            except Exception:  # BF-1165: the member has left; the pool must not read this as a failed removal
                logger.warning(
                    "BF-1165: AGENT_REMOVED for %s: the notification failed; the removal stands",
                    agent_id,
                    exc_info=True,
                )
        return agent
```

### Q-2: `src/probos/runtime.py` (one block, base `:702`)

SEARCH:
```python
        self.registry = AgentRegistry()
```
REPLACE:
```python
        # BF-1165 (#1419 F-1): a removal reaches the listeners. At shutdown every member leaves, and that is not news.
        self.registry = AgentRegistry(
            emit_event=lambda event_type, data: None if self._shutdown_started else self.emit_event(event_type, data),
        )
```

### Q-3: `src/probos/startup/finalize.py` (two blocks, base `:3343`, `:3353-3355`)

SEARCH:
```python
    runtime.board_reconciler_ticker = ticker  # public attr (Wave 5 conv #1)
```
REPLACE:
```python
    runtime.board_reconciler_ticker = ticker  # public attr (Wave 5 conv #1)
    runtime.board_quartermaster = agent  # BF-1165: shutdown() ends its passes before their store is stopped
```

SEARCH:
```python
                agent_id = (event.get("data") or {}).get("agent_id")
                if agent_id:
                    await agent.reconcile_for_agent(agent_id)
```
REPLACE:
```python
                agent_id = (event.get("data") or {}).get("agent_id")
                # BF-1165: a recycle takes a member out and puts it back under the same id; its items stay its own.
                if agent_id and registry.get(agent_id) is None:
                    await agent.reconcile_for_agent(agent_id)
```

### Q-4: `src/probos/agents/quartermaster.py` (six blocks, base `:11-13`, `:25`, `:95`, `:159`, `:269-270`, `:432`)

SEARCH:
```python
import logging
import time
from typing import Any
```
REPLACE:
```python
import asyncio
import functools
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any
```

SEARCH:
```python
logger = logging.getLogger(__name__)
```
REPLACE:
```python
logger = logging.getLogger(__name__)

_STOP_WAIT_SECONDS = 5.0  # BF-1165: how long stop_passes() waits, as the AD-824 sweep of shutdown() does
_BoardPass = Callable[..., Awaitable[dict[str, Any]]]


def _one_pass_at_a_time(method: _BoardPass) -> _BoardPass:
    """BF-1165 (#1419 F-1): the passes of one Quartermaster run one after another, and none after ``stop_passes()``.

    A pass reads the board first and then acts on what it read, so two at once would both re-route the same item.
    """

    @functools.wraps(method)
    async def _in_turn(self: QuartermasterAgent, *args: Any, **kwargs: Any) -> dict[str, Any]:
        async with self._pass_lock:
            if self._passes_stopped:  # no pass begins any more
                logger.info("BF-1165: a board pass was refused; the passes of this Quartermaster were stopped")
                return {**self._new_counts(), "degraded": True}
            return await method(self, *args, **kwargs)

    return _in_turn
```

SEARCH:
```python
        self._last_sweep: dict[str, Any] | None = None
```
REPLACE:
```python
        self._last_sweep: dict[str, Any] | None = None
        self._pass_lock = asyncio.Lock()  # BF-1165
        self._passes_stopped = False  # BF-1165: set for good by stop_passes()
```

SEARCH:
```python
    async def reconcile(self) -> dict[str, Any]:
```
REPLACE:
```python
    async def stop_passes(self) -> None:
        """BF-1165: refuse every new board pass for good, and wait up to ``_STOP_WAIT_SECONDS`` for a running one."""
        self._passes_stopped = True
        try:
            async with asyncio.timeout(_STOP_WAIT_SECONDS), self._pass_lock:
                pass
        except TimeoutError:
            logger.warning(
                "BF-1165: a board pass is still running after %.2fs; the stop goes on; the pass takes no other item",
                _STOP_WAIT_SECONDS,
            )

    @_one_pass_at_a_time
    async def reconcile(self) -> dict[str, Any]:
```

SEARCH:
```python
        try:
            counts["scanned"] += 1
```
REPLACE:
```python
        if self._passes_stopped:  # the pass ends here; the next boot's sweep finds the items that are left
            counts["degraded"] = True
            return
        try:
            counts["scanned"] += 1
```

SEARCH:
```python
    async def reconcile_for_agent(self, agent_id: str) -> dict[str, Any]:
```
REPLACE:
```python
    @_one_pass_at_a_time
    async def reconcile_for_agent(self, agent_id: str) -> dict[str, Any]:
```

### Q-5: `src/probos/startup/shutdown.py` (one block, base `:1944-1946`)

SEARCH:
```python
        runtime.board_reconciler_ticker = None

    # AD-1230: stop holding degraded turns. ``stop()`` posts into every thread
```
REPLACE:
```python
        runtime.board_reconciler_ticker = None

    # BF-1165 (#1419 F-1): end the board passes that others began (a removal's event, local or over NATS; an intent)
    # before the store they write is stopped below. NATS stops later than the store, so the Quartermaster itself
    # refuses what still arrives.
    quartermaster = getattr(runtime, "board_quartermaster", None)
    if quartermaster is not None:
        try:
            await quartermaster.stop_passes()
        except Exception:
            logger.warning(
                "BF-1165: board_quartermaster.stop_passes() failed; a board pass may outlive its store", exc_info=True
            )
        runtime.board_quartermaster = None

    # AD-1230: stop holding degraded turns. ``stop()`` posts into every thread
```

### T-1: new file `tests/test_bf1165_a_leaving_member_is_announced.py`

```python
"""BF-1165 (#1419 F-1): a member that leaves the registry is announced, and AD-880's reclaim runs on it.

The contract is ``prompts/bf-1165-a-member-that-leaves-the-registry-is-announced-and-the-reactive-reclaim-runs.md``.
Real objects: an unstarted ProbOSRuntime with its registry, spawner and event dispatch; a pool of two; the work item
store on tmp_path; the Quartermaster; and the subscription that startup makes (``_wire_board_reconciler``). A stand-in:
AD-880's router, which records what it is given. NATS is not connected, so events go to the local listeners. One case
runs the real ``shutdown()`` as the rollback of a start: on a runtime that never booted, that is the way to the steps
that stop the ticker, the passes and the store, in the order a stop has them.

Time: ``_settle``, ``_until`` and the join of the shutdown poll or wait for at most 30 s each, so a host that stalls for
longer ends a case with a TimeoutError. The 5 s that ``stop_passes()`` waits in production decide no case: the one about
the order of the stop raises them past its own guards, and the one whose pass does not end sets them to 0.05 s, waits
that long for real, and is marked ``process_timing``.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agents.quartermaster import QuartermasterAgent
from probos.config import MemoryConfig, PoolConfig, SystemConfig
from probos.events import EventType
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_board_reconciler
from probos.startup.shutdown import shutdown
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState
from probos.workforce import WorkItemStore
from tests.test_ad880_reactive_reclaim import _FakeRouter, _LiveAgent, _wiring_config


class _Worker(_LiveAgent):
    """A member whose next starts can be made to fail."""

    failing_starts = 0

    async def start(self) -> None:
        if type(self).failing_starts:
            type(self).failing_starts -= 1
            raise RuntimeError("no start")
        await super().start()


def _pool(spawner: AgentSpawner, registry: AgentRegistry) -> ResourcePool:
    """Two members, ``w-1`` and ``w-2``; the pool's own health loop stays out of the way."""
    spawner.register_template("worker", _Worker)
    config = PoolConfig(health_check_interval_seconds=3600.0)
    return ResourcePool("workers", "worker", spawner, registry, config, target_size=2, agent_ids=["w-1", "w-2"])


@contextlib.contextmanager
def _runtime(tmp_path: Path) -> Iterator[ProbOSRuntime]:
    """An unstarted runtime. Its profile store, opened in __init__, is released even if the rig's tidying raises."""
    no_waits = MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0)  # shutdown()'s two grace waits
    runtime = ProbOSRuntime(config=SystemConfig(memory=no_waits), data_dir=tmp_path)
    try:
        yield runtime
    finally:
        runtime.profile_store.close()


@contextlib.asynccontextmanager
async def _rig(tmp_path: Path, *, reactive_reclaim: bool = True) -> AsyncIterator[SimpleNamespace]:
    with _runtime(tmp_path) as rt:
        store, board = WorkItemStore(db_path=str(tmp_path / "bf1165.db")), _FakeRouter()
        rt.work_item_store, rt.work_item_router = store, board
        quartermaster = QuartermasterAgent(pool="quartermaster", agent_id="qm-1")
        pool = _pool(rt.spawner, rt.registry)
        heard: list[dict[str, Any]] = []
        await store.start()
        try:
            await rt.registry.register(quartermaster)
            await pool.start()
            assert _wire_board_reconciler(runtime=rt, config=_wiring_config(reactive_reclaim=reactive_reclaim)) is True
            rt.add_event_listener(heard.append, event_types=[EventType.AGENT_REMOVED])
            yield SimpleNamespace(
                rt=rt, store=store, board=board, pool=pool, quartermaster=quartermaster, heard=heard,
            )
        finally:
            rt._shutdown_started = True  # as the real shutdown sets it before its pools stop
            # Tidying only, for the tasks that the runtime holds; a case that makes tasks itself settles them itself.
            # shutdown() does not do this: what it does for a reclaim under way is shown by the case that runs it.
            await asyncio.gather(*rt._event_listener_tasks, return_exceptions=True)
            ticker = getattr(rt, "board_reconciler_ticker", None)
            if ticker is not None:
                await ticker.stop()
            await pool.stop()
            await store.stop()


async def _settle(rig: SimpleNamespace) -> None:
    async with asyncio.timeout(30.0):
        while rig.rt._event_listener_tasks:
            await asyncio.sleep(0.01)


async def _item(rig: SimpleNamespace, assignee: str) -> str:
    """The id of a new open item of this member that the router may send out."""
    item = await rig.store.create_work_item(
        title=f"work of {assignee}", status="open", assigned_to=assignee, metadata={"dispatchable": True},
    )
    return str(item.id)


async def _assignee(rig: SimpleNamespace, item_id: str) -> str | None:
    return (await rig.store.get_work_item(item_id)).assigned_to


def _left(rig: SimpleNamespace) -> list[str]:
    """The members announced as gone, in order."""
    return [event["data"]["agent_id"] for event in rig.heard]


async def _until(reached: Callable[[], bool]) -> None:
    async with asyncio.timeout(30.0):
        while not reached():
            await asyncio.sleep(0.01)


def _hold_dispatches(rig: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> asyncio.Event:
    """The router takes an item and then keeps the pass waiting until the returned event is set."""
    let_go, send = asyncio.Event(), rig.board.dispatch_work_item

    async def _held(work_item: dict[str, Any]) -> bool:
        taken = await send(work_item)
        await let_go.wait()
        return taken

    monkeypatch.setattr(rig.board, "dispatch_work_item", _held)
    return let_go


async def test_a_member_that_leaves_has_its_items_rerouted_at_once(tmp_path: Path) -> None:
    """The whole seam: the pool removes the member, the registry announces it, the subscriber re-routes its item."""
    async with _rig(tmp_path) as rig:
        mine, other = await _item(rig, "w-1"), await _item(rig, "w-2")

        assert await rig.pool.remove_specific_agent("w-1") is True
        await _settle(rig)

        assert [event["data"] for event in rig.heard] == [{"agent_id": "w-1", "agent_type": "worker"}]
        assert rig.board.dispatched == [mine]
        assert (await _assignee(rig, mine), await _assignee(rig, other)) == (None, "w-2")


async def test_a_recycled_member_keeps_its_items(tmp_path: Path) -> None:
    """The pool replaces a degraded member under the same id. The event is sent; the item is not sent out again."""
    async with _rig(tmp_path) as rig:
        mine, old = await _item(rig, "w-1"), rig.rt.registry.get("w-1")
        old.state = AgentState.DEGRADED

        await rig.pool.check_health()
        await _settle(rig)

        assert _left(rig) == ["w-1"]
        assert rig.rt.registry.get("w-1") not in (None, old)
        assert rig.board.dispatched == []
        assert await _assignee(rig, mine) == "w-1"


async def test_a_recycle_whose_replacement_does_not_start_reroutes_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The member leaves twice, before and after the failed start, so there are two events and one item to re-route."""
    async with _rig(tmp_path) as rig:
        mine = await _item(rig, "w-1")
        rig.rt.registry.get("w-1").state = AgentState.DEGRADED
        monkeypatch.setattr(_Worker, "failing_starts", 1)

        await rig.pool.check_health()
        await _settle(rig)

        assert _left(rig) == ["w-1", "w-1"]
        assert rig.board.dispatched == [mine]
        assert await _assignee(rig, mine) is None


async def test_a_sweep_and_a_reclaim_at_once_reroute_an_item_once(tmp_path: Path) -> None:
    async with _rig(tmp_path) as rig:
        orphan = await _item(rig, "gone")

        await asyncio.gather(rig.quartermaster.reconcile(), rig.quartermaster.reconcile_for_agent("gone"))

        assert rig.board.dispatched == [orphan]


async def test_a_shutdown_announces_nobody(tmp_path: Path) -> None:
    """The first removal shows that the event is sent; the second comes after shutdown has begun."""
    async with _rig(tmp_path) as rig:
        await rig.pool.remove_specific_agent("w-1")
        rig.rt._shutdown_started = True
        await rig.pool.remove_specific_agent("w-2")

        assert _left(rig) == ["w-1"]


async def test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real shutdown() finds one reclaim in the middle of its first item, and one that waits for its turn.

    The listener is called by tasks that the runtime does not know, as a NATS subscription calls it.
    """
    async with _rig(tmp_path) as rig:
        await _item(rig, "gone")
        await _item(rig, "gone")
        let_go = _hold_dispatches(rig, monkeypatch)
        # Longer than the two 30 s guards that follow it together: a late observer must not let production's own limit
        # run out. ``raising=False`` lets this case show the order on a tree without the limit; the next one pins it.
        monkeypatch.setattr("probos.agents.quartermaster._STOP_WAIT_SECONDS", 120.0, raising=False)
        event = {"type": EventType.AGENT_REMOVED.value, "data": {"agent_id": "gone"}}
        ended: list[list[bool]] = []
        stop_store = rig.store.stop

        async def _stop() -> None:
            ended.append([task.done() for task in passes])
            await stop_store()

        monkeypatch.setattr(rig.store, "stop", _stop)
        passes = [asyncio.create_task(rig.rt.board_reactive_reclaim_handler(event)) for _ in range(2)]
        tasks = [*passes]
        try:
            await _until(lambda: bool(rig.board.dispatched))

            tasks.append(asyncio.create_task(shutdown(rig.rt, reason="test", rollback=True)))
            await _until(lambda: rig.rt.board_reconciler_ticker is None)  # the step before the passes are ended
            let_go.set()
            async with asyncio.timeout(30.0):
                await asyncio.gather(*tasks)

            assert ended == [[True, True]]
            assert len(rig.board.dispatched) == 1  # the pass ended with its item; the other one is left on the board
            assert (await rig.quartermaster.reconcile())["degraded"] is True  # and no pass begins after that
        finally:
            let_go.set()
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.process_timing(
    reason="BF-1165: stop_passes() must return inside 10 s when its own limit is 0.05 s and the pass does not end",
)
async def test_a_pass_that_does_not_end_does_not_hold_the_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _rig(tmp_path) as rig:
        await _item(rig, "gone")
        let_go = _hold_dispatches(rig, monkeypatch)
        monkeypatch.setattr("probos.agents.quartermaster._STOP_WAIT_SECONDS", 0.05)
        running = asyncio.create_task(rig.quartermaster.reconcile_for_agent("gone"))
        try:
            await _until(lambda: bool(rig.board.dispatched))
            with caplog.at_level(logging.WARNING, logger="probos.agents.quartermaster"):
                async with asyncio.timeout(10.0):
                    await rig.quartermaster.stop_passes()

            assert running.done() is False
            assert len([r for r in caplog.records if r.getMessage().startswith("BF-1165: a board pass is still")]) == 1
        finally:
            let_go.set()
            await running


async def test_with_the_setting_off_the_event_is_sent_and_the_item_waits_for_the_sweep(tmp_path: Path) -> None:
    """The default vessel: a listener hears of the removal, and nothing touches the board."""
    async with _rig(tmp_path, reactive_reclaim=False) as rig:
        mine = await _item(rig, "w-1")

        await rig.pool.remove_specific_agent("w-1")
        await _settle(rig)

        assert _left(rig) == ["w-1"]
        assert rig.board.dispatched == []
        assert await _assignee(rig, mine) == "w-1"


async def test_an_emitter_that_raises_does_not_undo_a_removal(caplog: pytest.LogCaptureFixture) -> None:
    """The pool sees a finished removal and lets the member go."""
    def _broken(event_type: EventType, data: dict[str, Any]) -> None:
        raise RuntimeError("bus down")

    registry = AgentRegistry(emit_event=_broken)
    pool = _pool(AgentSpawner(registry), registry)
    await pool.start()
    try:
        with caplog.at_level(logging.WARNING, logger="probos.substrate.registry"):
            assert await pool.remove_specific_agent("w-1") is True
        assert (pool.get_agent_ids(), registry.get("w-1")) == (["w-2"], None)
        assert len([r for r in caplog.records if r.getMessage().startswith("BF-1165: AGENT_REMOVED for w-1")]) == 1
    finally:
        await pool.stop()
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1165 (YYYY-MM-DD), #1419 F-1 -- a member that leaves the registry is announced, and the reactive reclaim runs when it is switched on.**
- **Why.** The registry was built with no emitter, so `AGENT_REMOVED` was never sent and `work_board_reconciler.reactive_reclaim` did nothing.
- **Change.** The runtime hands the registry its emitter. No event is sent once shutdown has begun. The reclaim leaves a recycled member's items alone, passes over the board run one after another, and shutdown ends them before their store is stopped.
- **Default.** `reactive_reclaim` stays off: the event is sent and nothing acts on it.
- **Shown by.** `tests/test_bf1165_a_leaving_member_is_announced.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1165 -- AGENT_REMOVED is sent, and the reclaim it wakes is guarded (YYYY-MM-DD, #1419 F-1)

**Decision.** The registry takes its emitter in the constructor. The runtime's emitter is silent once shutdown has begun. AD-880's listener returns when the registry has the id again (a recycle), and the Quartermaster's passes run one after another. `shutdown()` asks the Quartermaster to end its passes before the work item store is stopped, so a reclaim that NATS delivers is held too. `reactive_reclaim` stays off by default.

**Rejected.** Cancelling the runtime's listener tasks at shutdown: it misses NATS callbacks and cuts an item in the middle. The emitter alone: a recycle would send the member's open items out twice, and two passes at once would both re-route one item. Resetting BF-598's shutdown latch in `start()`, so that a runtime started again announces: its listeners would be subscribed to NATS twice, so that lifecycle needs its own repair. Retiring AD-880: it takes away a setting an operator may use.

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1165_a_leaving_member_is_announced.py -n 0 -q -rf` | 9 failed (section 5) |
| R2 | C1 | the same | 9 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1, G2 and G4 of section 7 | all pass |

T-1's module imports nothing that this change adds, so F0 needs no block. What each case should show in R1:

| Case | On F0 |
|---|---|
| the five that listen for the event (the first three, `test_a_shutdown_announces_nobody`, the setting off) | fail on the assertion that names who left: the list is empty |
| `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` | fails with `[[False, False]]`: both reclaims were under way when the store was stopped (`raising=False` lets it set a limit that F0 does not have) |
| `test_a_pass_that_does_not_end_does_not_hold_the_stop` | fails with an `AttributeError`: the module has no `_STOP_WAIT_SECONDS` |
| `test_a_sweep_and_a_reclaim_at_once_reroute_an_item_once` | fails with the item sent out twice. This is the reading that shows the lock is needed |
| `test_an_emitter_that_raises_does_not_undo_a_removal` | fails with a `TypeError`: the constructor takes no argument |

If the first case passes on F0, F-1 is not a defect. If the sweep case passes on F0, the lock is not needed as argued. In either case stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_a_member_that_leaves_has_its_items_rerouted_at_once` | **red** |
| `test_a_recycled_member_keeps_its_items` | **red** |
| `test_a_recycle_whose_replacement_does_not_start_reroutes_once` | **red** |
| `test_a_sweep_and_a_reclaim_at_once_reroute_an_item_once` | **red** |
| `test_a_shutdown_announces_nobody` | **red** |
| `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` | **red** |
| `test_a_pass_that_does_not_end_does_not_hold_the_stop` | **red** |
| `test_with_the_setting_off_the_event_is_sent_and_the_item_waits_for_the_sweep` | **red** |
| `test_an_emitter_that_raises_does_not_undo_a_removal` | **red** |

Nine functions, 9 cases: 9 red, 0 green. The seven of round 1 keep their bodies; the rig they share sets shutdown's two grace waits to 0, and says that its own gathering of tasks is not what production does. Round 2 changes the shutdown case, puts a mark on the case whose pass does not end, and takes out the case that started a runtime again.

**Time in the two cases about a stop (review R2-2).** The shutdown case sets `stop_passes()`'s limit to 120 s. From the moment that wait begins, the case itself ends after 60 s at most (30 s for the observer, 30 s for the join), so production's limit cannot run out first and a late observer cannot turn correct code red. It carries no mark: like every case that polls, it depends on the host only through 30 s guards, far from what it shows. The case whose pass does not end shows a limit in time, so its verdict does depend on the scheduler: it carries `process_timing`, whose reason names the bound, as `tests/test_bf1030_process_timing_marker.py` asks. The per-change gate runs marked cases with the others.

**Tasks on a failure (review R2-3).** The shutdown case makes its two reclaims right before its `try`, and the shutdown task inside it. Its `finally` releases the dispatch first and then settles all the tasks there are, two or three.

**The runtime's profile store.** The runtime's constructor opens a SQLite connection in `ProfileStore` (`runtime.py:803`, `crew_profile.py:625`), and a runtime that never started does not release it by a plain `stop()` (`shutdown.py:1198-1199`). So `_rig` runs inside `_runtime`, a context manager whose `finally` releases it, also when the set-up, the case or a step of the rig's own tidying raises. In the shutdown case the rollback has released it already (`shutdown.py:2383-2386`, which keeps the attribute); the second call finds no connection and does nothing (`crew_profile.py:700-703`). The line in the `finally` quotes base line `tests/test_bf883_runtime_data_dir_resolution.py:62` unchanged; it is the only line of this contract that holds one of the request's stems outside the `tests/fixtures/` path and pytest's `LogCaptureFixture`, because the method has no other name.

**The order that two of the cases rest on.** Both passes ask the store for the open items before either can re-route: the second pass's first query is in the connection's queue before the first pass's second one, and a re-route comes only after two complete queries. So without the lock both hold the item, on any host. With the lock the second pass reads the board after the first has ended and finds no item of that member.

**Traced by reading, each case against the code:**

- An unstarted `ProbOSRuntime(config=..., data_dir=...)` is what BF-921's tests use; its `nats_bus` is None (`runtime.py:1745`), so `_emit_event` dispatches locally, and a coroutine listener's task is in `_event_listener_tasks` before `emit_event` returns (`:2027-2041`).
- `heard.append` is a plain callable and is called at once.
- `_wire_board_reconciler` finds the Quartermaster by pool, sets its collaborators and starts the ticker with `warm_boot` off and an interval of 300 s, so no sweep runs by itself (`finalize.py:3309-3344`; `_wiring_config` in AD-880's file also sets the age guard to 0).
- `remove_specific_agent` has no minimum size (`pool.py:666-670`). `check_health` recycles a DEGRADED member (`:476-497`), contains the failed start, and refills to two with a new id (`:503-536`); the class flag is 0 again by then.
- `start` raises before the first suspension and `stop` has no task to wait for, so both events of that case are sent before either listener runs.
- `create_work_item` with `status`, `assigned_to` and `metadata` is AD-880's own call; `unassign_work_item` returns False when the item has no assignee (`workforce.py:11612-11613`), so a second pass without the lock goes on to dispatch.
- The Quartermaster has no episodic memory here (`runtime.py:1111`), so a pass writes no episode.
- `_rig` sets the shutdown flag before the pool stops, so its own tidying sends no event.
- **The shutdown case.** The runtime never booted, so a plain `stop()` returns at `shutdown.py:1198`; `rollback=True` passes that check and reaches the ticker's step, the new one and the store's in the order a stop has them (`tests/fixtures/runtime_lifecycle.py:368` drives a real unstarted runtime through it). It is not a stop in every way: a rollback saves nothing. The case shows the order around the board, not the end of a booted vessel. On this runtime the parts between the ticker's step and the store's are None or absent, so without the wait nothing gives way to the loop there: the store is stopped before the test can let the dispatch go. With the wait, the first pass ends its item, the second is refused, and each task is done before the lock passes to `stop_passes()`. The rollback also stops the members; `pool.stop()` and `store.stop()` run a second time in the rig's tidying, which both allow.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/runtime.py` | `emit_event=lambda event_type, data: None if self._shutdown_started else self.emit_event(event_type, data),` | `emit_event=None,` | `test_a_member_that_leaves_has_its_items_rerouted_at_once`, `test_a_recycled_member_keeps_its_items`, `test_a_recycle_whose_replacement_does_not_start_reroutes_once`, `test_a_shutdown_announces_nobody`, `test_with_the_setting_off_the_event_is_sent_and_the_item_waits_for_the_sweep` |
| M2 | `src/probos/runtime.py` | `None if self._shutdown_started else self.emit_event(event_type, data)` | `self.emit_event(event_type, data)` | `test_a_shutdown_announces_nobody` |
| M3 | `src/probos/startup/finalize.py` | `if agent_id and registry.get(agent_id) is None:` | `if agent_id:` | `test_a_recycled_member_keeps_its_items` |
| M4 | `src/probos/agents/quartermaster.py` | `async with self._pass_lock:` | `async with asyncio.Lock():` | `test_a_recycle_whose_replacement_does_not_start_reroutes_once`, `test_a_sweep_and_a_reclaim_at_once_reroute_an_item_once`, `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops`, `test_a_pass_that_does_not_end_does_not_hold_the_stop` |
| M5 | `src/probos/substrate/registry.py` | `except Exception:  # BF-1165: the member has left; the pool must not read this as a failed removal` | `except ImportError:  # BF-1165: the member has left; the pool must not read this as a failed removal` | `test_an_emitter_that_raises_does_not_undo_a_removal` |
| M6 | `src/probos/substrate/registry.py` | `"agent_type": agent_type})` | `"agent_type": ""})` | `test_a_member_that_leaves_has_its_items_rerouted_at_once` |
| M7 | `src/probos/startup/shutdown.py` | `await quartermaster.stop_passes()` | `pass` | `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` |
| M8 | `src/probos/agents/quartermaster.py` | `if self._passes_stopped:  # no pass begins any more` | `if False:  # no pass begins any more` | `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` |
| M9 | `src/probos/agents/quartermaster.py` | `if self._passes_stopped:  # the pass ends here;` | `if False:  # the pass ends here;` | `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` |
| M10 | `src/probos/agents/quartermaster.py` | `asyncio.timeout(_STOP_WAIT_SECONDS)` | `asyncio.timeout(None)` | `test_a_pass_that_does_not_end_does_not_hold_the_stop` |
| M12 | `src/probos/startup/finalize.py` | `runtime.board_quartermaster = agent` | `runtime.board_quartermaster = None` | `test_a_shutdown_ends_the_reclaims_under_way_before_their_store_stops` |
| control | `src/probos/substrate/registry.py` | `Provides lookup by ID, pool name, or capability.` | `Looks agents up by ID, pool name, or capability.` | none |

Eleven mutants (M1 to M10 and M12) and the control. M11 went with the line it changed; its number stays free. M10 is slow: its case ends at its own limit of 10 s.

**Campaign of record:** one run, with C1's tree id and the sha256 of the five source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 registry, pool, reclaim | `test_bf1165_a_leaving_member_is_announced`, `test_ad880_reactive_reclaim`, `test_ad875_quartermaster`, `test_ad876_reconciler_wiring`, `test_ad877_reconcile_thrash_guard`, `test_ad878_boot_grace_period`, `test_ad879_scan_ordering`, `test_ad881_stall_detection`, `test_ad882_federation_node_guard`, `test_ad883_reconcile_observability`, `test_ad884_authority_scope`, `test_bf730_strand_terminal`, `test_bf752_stalled_promoted_turn_ends`, `test_bf825_a_run_someone_is_waiting_on`, `test_ad1360_s2b_entry_chains`, `test_registry`, `test_spawner`, `test_pool`, `test_scaling`, `test_bf808_recycle_keeps_dependencies`, `test_bf824_pool_health_loop_survives`, `test_bf846_pool_health_containment`, `test_bf944_pool_agents_read_policy`, `test_bf1053_recycled_agent_orientation`, `test_ad1273_agent_rehydration` |
| G2 events, shutdown, censuses | `test_hxi_events`, `test_ad637d_system_events_nats`, `test_bf921_counselor_event_delivery`, `test_issue1419_failed_start_rollback`, `test_ad825_drain_shutdown`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1195_durable_producers`, `test_ad1195_event_persistence_contract`, `test_ad1228_standing_interests`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1270a_startup_receipts`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_layer_boundaries`, `test_bf1030_process_timing_marker` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |
| G4 what runs or reads `shutdown()`, and the latch | `test_bf598_shutdown_idempotency`, `test_bf602_ward_room_shutdown_quiesce`, `test_bf987_drain_prunes_finished_tasks`, `test_bf207_shutdown_episodic_integrity`, `test_bf291_shutdown_field_absence`, `test_bf296_shutdown_phase_ordering`, `test_bf663_confab_probe_shutdown`, `test_bf781_isolation_claims`, `test_bf918_attachment_io`, `test_bf918_tts_latency`, `test_bf932_d2_loop_stall_sampler`, `test_bf1017_alert_persistence`, `test_bf1041_unclean_stop`, `test_bf1047_shutdown_freeze`, `test_bf1047_s2a_working_memory_saved_twice`, `test_bf1047_s2b_the_stop_has_time_to_end`, `test_ad654a_async_dispatch`, `test_ad654d_internal_emitters`, `test_ad722b_5a_federation_telemetry_relay`, `test_ad738g_s2_kokoro_prewarm`, `test_ad824_shutdown_hygiene`, `test_ad959_shutdown_light_consolidation`, `test_ad1127_crew_session_lifecycle_recovery`, `test_ad1195_eventlog_pair_freeze`, `test_ad1240_workspace_result_lifecycle`, `test_ad1246_long_run_promotion`, `test_ad1270_working_memory_cognition`, `test_ad1270f_shutdown_grace`, `test_ad1278_audit_durability`, `test_ad1382_order_reviews`, `test_issue1417_run_python_child_ownership`, `test_issue1452_stop_leftovers` |

**Census: what reads the changed files, and could flag the change.** None should move; if one wants a change, stop.

| Check | Why it stays |
|---|---|
| `tests/test_ad1360_s2b_direct_producer_guard.py:35-36` | keyed by file and function name; both methods keep theirs, and the wrapper makes no episode |
| `tests/test_ad1195_durable_producers.py:64` | `WORK_ITEM_QUARANTINED` is still sent from `quartermaster.py` |
| `tests/test_ad1228_standing_interests.py:1694-1697` | looks for `"stalled_not_dispatchable"` in the Quartermaster's text, which stays |
| `tests/test_layer_boundaries.py:46` | `substrate/registry.py` gets no new `probos` import |
| `docs/development/architecture-baseline.yaml:871` | `ProbOSRuntime` is already listed for lines and methods, and gets no method. The checker lists a class of more than 500 lines or 15 methods (`scripts/check_architecture_principles.py:566-569`). `QuartermasterAgent` goes from 474 lines and 11 methods to 493 and 12 (497 in round 2's candidate). The next change to it has seven lines left |
| `tests/test_bf1030_process_timing_marker.py` | wants a literal reason for each mark, and its list of placed marks may be a part of those found |
| `tests/test_issue1419_failed_start_rollback.py:1438-1499` | lists every `steps(...)` label, `keep_failed` label and synchronous store helper in `shutdown()`; the new step uses none of them |
| `tests/test_ad1270_working_memory_cognition.py:852-867`, `tests/test_ad722b_5a_federation_telemetry_relay.py:2061-2069` | the order of calls by name; the new step has none of those names |
| `tests/test_bf602_ward_room_shutdown_quiesce.py:182-187`, `tests/test_bf598_shutdown_idempotency.py:216-233` | text of `shutdown()` that stays, and the constructor's False, which stays |
| `tests/test_bf987_drain_prunes_finished_tasks.py:250` | flags a `while <tasks>:` loop that awaits only a `gather`; the loops of T-1 await a sleep |
| `tests/test_ad1343_stop_seam_inventory.py` | about the Captain's stop of an agent; it names neither `shutdown()` nor the Quartermaster |
| other tests that name `runtime.py`, `finalize.py` or `shutdown.py` (listed by search, more than 160 files, not opened one by one) | recorded, not verified; the broad gate runs them |

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `scripts/check_store_registry.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) `AgentRegistry()` still works with no argument. (b) The event is sent outside the registry's lock. (c) An emitter that raises never changes what `unregister` returns. (d) Nothing is sent once `_shutdown_started` is True, which the rollback of a failed start also sets (`shutdown.py:1109`); nothing sets it back. (e) The listener acts only when the registry has no member of that id. (f) No pass calls another pass, so the lock cannot wait on itself. (g) `reactive_reclaim` keeps its default, and no configuration file changed. (h) When the work item store is stopped, no pass of the wired Quartermaster runs or waits, whoever called it, unless the 5 s ran out, which is logged. (i) A second stop still returns at BF-598's guard. (j) No log text says who received the event.

Declared, not findings: a default vessel sends one more event for each removal; a pass waits for the one before it, and for an episode write that hangs (section 2.4); an item younger than 30 s waits for the sweep; a runtime object that is started again announces nobody, and its second stop returns at once, as today (section 2.4.1).

## 8. Pull request paragraph

> **BF-1165 (#1419 F-1): a member that leaves the registry is announced, and the reactive reclaim runs when it is switched on.** AD-880 re-routes the work of a member as soon as that member leaves, on the event `AGENT_REMOVED`. The registry was built with no emitter, so the event was never sent and the setting `reactive_reclaim` did nothing. The runtime now hands the registry its emitter. Because the subscriber had never run in production, it gets the guards it needs: a recycled member, who is back under the same id, keeps its items; passes over the board run one after another, so two at once cannot send one item out twice; and shutdown announces nobody, and ends the passes under way before their store is stopped. An emitter that raises no longer makes a finished removal look failed. The setting stays off by default, where the periodic sweep re-routes as before. Refs #1419.

## 9. Comment for #1419 (after the merge; fill the brackets from the runs)

> F-1 of the section "From #1132 / AD-1195" is done by BF-1165 (pull request [number], merge commit [commit]). **Changed:** the runtime hands the agent registry its emitter, so `AGENT_REMOVED` is sent when a member leaves, except once shutdown has begun. **What it wakes:** nothing on a default vessel, because `reactive_reclaim` is off and the HXI ignores the type. With the setting on, AD-880's subscriber re-routes the member's items at once. **Guards added:** a recycled member keeps its items; passes over the board run one after another; shutdown ends them before the work item store is stopped. **Recorded, not repaired:** an episode write that never returns holds the later passes; and one runtime object that is stopped and started again does not work in its second run (its stop returns at once, its listeners would be subscribed to NATS twice, and its registry announces nobody). No code in `src/` does that. **Proven** with the real runtime, pool, store, subscription and `shutdown()`. [9] of [9] cases failed before the change, and each of [11] mutants turned the named tests red. **Severity as read:** Low, not Medium: the periodic sweep covered it. Switching the setting on is the operator's choice. This register stays open for its other items.

**The edit of F-1's line in the issue body** (this line only; three items of this issue are numbered F-1):

- `` - [ ] **F-1 (Medium, pre-existing): `AgentRegistry` never receives an emitter`` becomes `` - [x] **F-1 (Medium, pre-existing): `AgentRegistry` never receives an emitter``.
- After its last sentence (`and only the periodic sweep reclaims.`) append: ` **Repaired YYYY-MM-DD by BF-1165, a slice of this issue (pull request #[number], merge commit [commit]).** The event is sent; the subscriber is guarded for recycles and for passes at the same time, and stays off by default.`

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows seven paths, and five under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] F-1's line is ticked with the edit of section 9; #1419 is still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 15 SEARCH/REPLACE blocks (Q-1 three, Q-2 one, Q-3 two, Q-4 six, Q-5 one, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks (and 1 in section 9's edit); T-1 9 functions, 9 cases (9 red, 0 green), one of them marked `process_timing`; mutants 11 (M1 to M10, M12), control 1, slow 1 (M10, about 10 s).

## 11. What this does not change

Every setting and its default, the periodic sweep's cadence and its guards, the classifier, the router, the pool and the spawner, the event's name and fields, its persistence class, and every other item of #1419.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, `G:\tmp\gatewt-batch1`)

| Claim | Evidence |
|---|---|
| The event is sent only if the attribute exists; the constructor sets none | `substrate/registry.py:24-27`, `:51-55` |
| The runtime builds the registry with no argument | `runtime.py:702` |
| The six callers of `unregister` | `substrate/pool.py:144`, `:178`, `:254`; `substrate/spawner.py:65`, `:121`; `startup/shutdown.py:2202` |
| The subscription and its setting | `startup/finalize.py:3346-3378`; `config.py:3551-3553`; `config/system.yaml:2204-2210` |
| A pass reads the board, then acts | `agents/quartermaster.py:165-187`, `:446-457` |
| An open item of a live assignee is sent out again | `cognitive/work_reconciler.py:144-147`; `quartermaster.py:319-322` |
| A recycle keeps the id | `substrate/spawner.py:85-86`, `:120-127` |
| The registry's lock is held over no `await` | `substrate/registry.py:29-51` |
| A failed `unregister` leaves the pool's record of the member | `substrate/pool.py:177-186` |
| The shutdown flag, and the order of store, red team and pools | `startup/shutdown.py:1109`, `:2005`, `:2202`, `:2270` |
| The HXI's hub takes every type; the store ignores unknown ones | `api.py:182-184`; `ui/src/store/useStore.ts:4367-4368` |
| The event stream is made anew at boot | `startup/nats.py:55-63` |
| The ticker's stop, the work item store's and NATS's, in that order | `startup/shutdown.py:1937-1944`, `:2005`, `:2347` |
| A NATS callback awaits the listener in no task that the runtime keeps | `runtime.py:1920-1929` |
| The latch: made, set, read | `runtime.py:1613`, `:4077`; `startup/shutdown.py:738`, `:1102`, `:1109`; `routers/system.py:413` |
| The wiring flag: made, read, set; the two ways to a subscription | `runtime.py:1594`, `:1779-1780`, `:1976-1978`; `startup/finalize.py:3366`, `:7303-7304`; `mesh/nats_bus.py:1047-1087` |
| A new bus at each start; a bus that stops empties its lists | `runtime.py:2954`; `mesh/nats_bus.py:731-758` |
| One runtime is built and started in `src/` | `__main__.py:700`, `:717` |
| A stopped store answers without raising | `workforce.py:7794`, `:7839`, `:8779`, `:11602` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src/` sets the registry's emitter | Grep `registry\._emit_event_fn\|_emit_event_fn = ` in `src/probos` | one hit on a `registry` name, `finalize.py:236`, inside AD-525's creative-expression wiring; none on `runtime.registry` | yes |
| One construction in `src/` | Grep `AgentRegistry\(` in `src/probos` | `runtime.py:702` | yes |
| One listener that names the type | Grep `AGENT_REMOVED\|agent_removed` in `src` | the registry, the wiring, the type, its persistence entry, two comments, and `runtime.py:7364`, an event log row of another name space | yes |
| The setting is on nowhere | Grep `reactive_reclaim` in `config`, `docs`, `tests` | the default, the generated references and AD-880's tests | yes |
| The HXI does not name the type | the same grep over `ui/src/**/*.ts*` | none | yes |
| No test builds a registry past its constructor | Grep `AgentRegistry\.__new__` in `tests/` | none | yes |
| Nothing cancels or awaits the listener tasks at shutdown | Grep `_event_listener_tasks` in `src/probos` | `runtime.py` only: the set, two add and discard sites, the Night Orders page | yes |
| Nothing sets the latch back | Grep `_shutdown_started` in `src/probos` | two writers: True (`shutdown.py:1109`), False (the constructor). Three readers in the base (`shutdown.py:738`, `:1102`; `runtime.py:4077`); Q-2's emitter is the fourth | yes |
| Nothing sets the NATS wiring flag back | Grep `_nats_events_wired` in `src/probos` | `runtime.py` only: False in the constructor, one read, True in the bulk wiring, one comment | yes |
| No test stops a runtime and starts the same one | Grep, over lines, `await (rt\|runtime\|self.runtime).stop(...)` followed within 14 lines by `.start(` on one of these names, in `tests/` | none | for these names and that distance |
| No test counts events of a started runtime across a removal | Grep in `tests/` of the emitters replaced on a runtime, of `add_event_listener` on one, and of the calls that remove a member (34 files) | both in `test_ad1187_agent_work_pull.py` and `test_ad1240_tool_result_delivery.py` only: the first builds no `ProbOSRuntime`, the second removes tools, not members | by search; runtimes under other names are not covered |
| The new names are free | Grep `board_quartermaster\|stop_passes\|_passes_stopped` in the tree | one test name that holds `stop_passes` as part of a longer word | yes |

## 15. Prior Art and Blind Spots

No outside search: the question is one wire inside this repository. AD-880 (#847) designed the event and the opt-in; AD-877 to AD-882 gave the pass its guards; BF-810 made a dispatch report whether it was taken.

- **A half-chain.** AD-880's tests proved the sender and the subscriber apart. T-1's first case crosses the seam, from the pool to the board.
- **A rig that is kinder than production.** Round 1's rig gathered the listener's tasks before it stopped the store, which `shutdown()` does not do, so it hid F1. The new case runs `shutdown()` itself.
- **A repair that reaches past its slice.** Round 1's one-line reset of the latch woke a second run whose NATS wiring does not work. A second run is one lifecycle with several leftovers, and is repaired whole or not at all (section 2.4.1).
- **A recycled Quartermaster.** The ticker, the listener and `runtime.board_quartermaster` hold the instance that startup found. After a recycle all go on using it, as the ticker does today; they then share its lock, and shutdown stops the passes of that instance. A pass asked for by intent would go to the replacement, which has no collaborators and skips (`quartermaster.py:161-163`). Recorded, not verified.
- **Removals before the subscription exists** (during boot) are left to the sweep at warm boot, as today.
