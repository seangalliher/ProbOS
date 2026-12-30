# BF-1166: tool lock events carry their type, and the chain's completion event is wrapped once

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate; revised after the round 2 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issues:** #1419, item F-2 of its section "From #1132 / AD-1195", and #2165, item L14 (two registers: both stay open).
**Dependencies:** none. **Base:** main, tree `5389a67764a98f468aca4dadc0def761a1572db3`, read at `G:\tmp\gatewt-batch1`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1166, given by the orchestrator, who claims it on #2173 when the build starts.
**Kind:** two source files, one new test file, four existing test files. **Size:** 3 edit blocks in the two source files, 5 in the four test files, 2 tracker blocks, 1 new file of 2 test functions (3 cases).

Design: holds: each producer hands the runtime's emitter what the emitter documents, an `EventType` member and the event's fields. Three events change at their three call sites; the emitter stays as it is. Nobody reads any of the three today, so the shape can change now without breaking a reader.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

`runtime.emit_event(type, data)` makes the envelope `{"type", "data", "timestamp"}` (`runtime.py:1988-1993`). Two producers hand it the wrong thing.

- **F-2.** `ToolRegistry` sends its lock events as the strings `"TOOL_LOCKED"` and `"TOOL_UNLOCKED"` (`tools/registry.py:543`, `:590`). Those are the members' names; the values are `tool_locked` and `tool_unlocked` (`event_registry/perception_security.py:40-41`). A listener filters on values, so one that asks for either type hears nothing.
- **L14.** `SubTaskExecutor._emit_chain_event` hands over `event.to_dict()` (`cognitive/sub_task.py:822`), which is already an envelope (`events.py:101-109`). A listener finds `agent_id` at `data.data.agent_id`.

## 2. Decisions

### 2.1 Is each a defect, and how far does it reach

Both, on reading; run R1 of section 4 is the probe.

| Question | F-2 (tool locks) | L14 (chain completion) |
|---|---|---|
| Is the producer wired | yes: `startup/communication.py:890` | yes: `startup/finalize.py:6440-6442` |
| Is it reached | hardly. Nothing in `src/` calls `ToolRegistry.acquire_lock`, so no lock is ever taken and none can be released | yes, by each chain an agent runs, on success and on failure (`sub_task.py:436`) |
| Who asks for the type | nobody | nobody |
| Who receives it anyway | listeners that take every type: the HXI's hub (`api.py:182`), which passes on what it is given; the HXI has no case for either type | the same |
| Is a row stored | no: neither type has a declared persistence class (`event_persistence.py:410`, `:431-432`) | the same |
| Severity | **Low (P4)**: the register says Low; without a caller it is latent | **Low (P4)**: the register says P3, latent |

**"Nothing to do until a consumer or caller exists" (#2165, line 29).** The premise holds: no consumer exists. The conclusion does not have to. Waiting makes it dearer: the first consumer would either read `data.data` and pin the wrong shape, or have to repair it in its own change. Today the cost is one line and the tests that hold the old shape. So it is taken here.

### 2.2 The repair

| # | Option | What it does to today's behaviour |
|---|---|---|
| 1 | **Chosen.** Each call site hands over the member, and the event's fields | the lock events reach a listener of their type; the chain event has its fields under `data`. Four existing test files change |
| 2 | L14 only: hand the typed event itself (`emit_event(event)`) | the same for a listener, and the callback takes one argument instead of two. Every test double of the executor's callback that takes two would raise, and the `except` around the call would hide it |
| 3 | The runtime's emitter turns a member's name into its value, and unwraps an envelope | covers producers not named here, but accepts two wrong shapes for good and hides the next one |

**What wakes up:** no listener. No new setting.

### 2.3 Out of scope, recorded

**Other producers send names too.** Grep `emit\w*\(\s*"[A-Z][A-Z0-9_]+"` in `src/probos` finds the two lines of F-2 and, outside them:

| Producer | Names | State |
|---|---|---|
| `cognitive/self_improvement/` (`proposal.py`, `approval_gate.py`, `evolution_store.py`, `versioning.py`) | `CAPABILITY_PROPOSAL_CREATED`, `_APPROVED`, `_REJECTED`, `PIVOT_REFINE_DECIDED`, `EVOLUTION_LESSON_RECORDED`, `AGENT_VERSION_PROMOTED` | the same defect as F-2: six members exist with lower-case values, and the names go out unchanged. No listener asks for them |
| `visiting_officers.py`, `security/contagion.py`, `security/autonomy_boundaries.py` | `VISITING_OFFICER_*`, `CONTAGION_DETECTED`, `CAPTAIN_ALERT_PROBING` | not members of `EventType` at all, so they have no value to send |
| `fault_report.py`, `tools/browser/session.py` | `FAULT_*`, `BROWSER_RECORDING_*` | right: they look the member up by name (`fault_report.py:1138`, `session.py:437`) |

I leave the first two rows out: F-2 names the tool registry only, and `tests/test_ad482_self_improvement.py` alone pins eight of those names. They belong in F-2's line as its remainder (section 9), not in a new issue. Whether each of them is reached on a vessel: recorded, not verified.

**The other items of both registers:** none of their files is touched. #2165's L9 to L13 still wait for the first caller of a speculative chain; L10's note that the completion event would carry no intent is unchanged.

`dream_adapter.py:298` also hands over a `to_dict()`; that one returns plain fields (`cognitive/gap_predictor.py:24-31`), so it is right.

**SQLite handles that wait for the collector (round 2, F2; present on the base).** `with self._connect() as conn:` over a plain `sqlite3.connect` commits or rolls back and does not release the handle, which then waits for the cyclic collector (`threads/__init__.py:247-259`, BF-1085). The orchestrator's probe on this host (Python 3.12.13, collector off) agrees: the file could not be removed after such a constructor returned, and could after `gc.collect()`. The form stands at 38 sites in four modules: `artifacts/__init__.py` (12), `task_sessions/__init__.py` (10), `security/pairing/store.py` (12), `perception/wm_store.py` (4). BF-849 repaired `infrastructure/backup.py`, BF-1085 the thread and project stores.

**Decision: record it, repair only this contract's text.** The pattern predates this change and reaches every runtime built in the suite, not only T-1's; its effect is a delayed release; its repair is a production change over several modules with their own tests, and has nothing to do with the shape of three events. Rejected: repairing the two stores here (22 sites outside the slice); ending only their two constructor connections (partial: the other 20 sites would still leave a handle at each call).

### 2.4 Consumers and tests

| Who | What happens |
|---|---|
| `tests/test_ad423b_tool_permissions.py:361` | **changes**: it looks for `"TOOL_UNLOCKED"` |
| `tests/test_ad632a_sub_task_foundation.py:493-494`, `:511` | **changes**: it reads the fields one level down |
| `tests/test_ad633_predictive_branching.py:658-660` (BF-1071) | **changes**: the same |
| `tests/test_bf1016_one_decision_per_think.py:208-209` | **changes**: the same. The register does not name this one |
| `tests/test_ad632h_parallel_dispatch.py:813-827` | passes: it checks only that the callback was called |
| the other test files that build a `SubTaskExecutor` | none reads the event's fields by the pattern of section 14 |

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/tools/registry.py`, `src/probos/cognitive/sub_task.py`, the new test, the four existing tests. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #1419. Refs #2165.`

C1's subject: `events: tool locks by type, chain completion wrapped once (#1419 F-2, #2165 L14)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 to T-5 that needs a change to pass; a third file under `src/`.

### Q-1: `src/probos/tools/registry.py` (two blocks, base `:543`, `:590`)

SEARCH:
```python
            self._emit_event("TOOL_LOCKED", {
```
REPLACE:
```python
            self._emit_event(EventType.TOOL_LOCKED, {
```

SEARCH:
```python
                self._emit_event("TOOL_UNLOCKED", {
```
REPLACE:
```python
                self._emit_event(EventType.TOOL_UNLOCKED, {
```

### Q-2: `src/probos/cognitive/sub_task.py` (one block, base `:822`)

SEARCH:
```python
            self._emit_event_fn(EventType.SUB_TASK_CHAIN_COMPLETED, event.to_dict())
```
REPLACE:
```python
            # BF-1166 (#2165 L14): the emitter makes the envelope, so it gets the event's fields alone.
            self._emit_event_fn(EventType.SUB_TASK_CHAIN_COMPLETED, event.to_dict()["data"])
```

### T-1: new file `tests/test_bf1166_events_arrive_as_declared.py`

```python
"""BF-1166 (#1419 F-2, #2165 L14): a listener gets the tool lock events by their type, and the chain event's fields
under ``data``.

The contract is ``prompts/bf-1166-tool-lock-events-carry-their-type-and-the-chain-event-is-wrapped-once.md``. Real
objects: an unstarted ProbOSRuntime (its listeners and its emitter, wired as startup wires them), the tool registry and
the sub-task executor. The step's handler is AD-632a's stand-in. Each event is read at a listener, not at the callback.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.sub_task import SubTaskChain, SubTaskExecutor, SubTaskSpec, SubTaskStepError, SubTaskType
from probos.config import SystemConfig
from probos.events import EventType
from probos.runtime import ProbOSRuntime
from tests.test_ad423b_tool_permissions import _make_registry_with_tool
from tests.test_ad632a_sub_task_foundation import _sync_make_handler


@contextlib.contextmanager
def _listening(tmp_path: Path, *members: EventType) -> Iterator[tuple[ProbOSRuntime, list[dict[str, Any]]]]:
    """A runtime, and the list of events that a listener of these types hears while the block runs."""
    runtime, heard = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path), []
    try:
        runtime.add_event_listener(heard.append, event_types=members)
        yield runtime, heard
    finally:
        runtime.profile_store.close()  # opened in __init__; nothing else was started


async def test_a_tool_lock_and_its_release_reach_a_listener_of_their_types(tmp_path: Path) -> None:
    registry, _tool = _make_registry_with_tool(concurrency="exclusive")

    with _listening(tmp_path, EventType.TOOL_LOCKED, EventType.TOOL_UNLOCKED) as (runtime, heard):
        registry.set_event_callback(runtime.emit_event)
        assert registry.acquire_lock("test_tool", "agent_1", "work") is True
        assert registry.break_lock("test_tool", "Captain override") is True

    assert [(event["type"], event["data"]) for event in heard] == [
        ("tool_locked", {"tool_id": "test_tool", "holder": "agent_1", "reason": "work"}),
        ("tool_unlocked", {"tool_id": "test_tool", "holder": "agent_1"}),
    ]


@pytest.mark.parametrize("success", [True, False])
async def test_the_chain_event_has_its_fields_under_data(tmp_path: Path, success: bool) -> None:
    """A chain that ends well and one whose step fails: one event each, with the declared fields one level down."""
    handler = _sync_make_handler(success=success, error="" if success else "no")
    chain = SubTaskChain(steps=[SubTaskSpec(sub_task_type=SubTaskType.ANALYZE, name="a")], source="bf1166")

    with _listening(tmp_path, EventType.SUB_TASK_CHAIN_COMPLETED) as (runtime, heard):
        executor = SubTaskExecutor(emit_event_fn=runtime.emit_event)
        executor.register_handler(SubTaskType.ANALYZE, handler)
        with contextlib.nullcontext() if success else pytest.raises(SubTaskStepError):
            await executor.execute(chain, {}, agent_id="agent-1", agent_type="scout", intent="look")

    [event] = heard
    names = ("agent_id", "agent_type", "intent", "chain_steps", "success", "source")
    assert [event["data"].get(name) for name in names] == ["agent-1", "scout", "look", 1, success, "bf1166"]
```

### T-2: `tests/test_ad423b_tool_permissions.py` (one block)

SEARCH:
```python
        unlock_events = [e for e in events if e[0] == "TOOL_UNLOCKED"]
```
REPLACE:
```python
        unlock_events = [e for e in events if e[0] is EventType.TOOL_UNLOCKED]  # BF-1166: the member, not its name
```

### T-3: `tests/test_ad632a_sub_task_foundation.py` (two blocks)

SEARCH:
```python
        assert event_data["data"]["success"] is True
        assert event_data["data"]["source"] == "test-trigger"
```
REPLACE:
```python
        assert event_data["success"] is True  # BF-1166: the fields alone; the emitter makes the envelope
        assert event_data["source"] == "test-trigger"
```

SEARCH:
```python
        assert event_data["data"]["success"] is False
```
REPLACE:
```python
        assert event_data["success"] is False
```

### T-4: `tests/test_ad633_predictive_branching.py` (one block)

SEARCH:
```python
        assert completed[0]["data"]["agent_id"] == "a1"
        assert completed[0]["data"]["agent_type"] == "t1"
        assert completed[0]["data"]["success"] is True
```
REPLACE:
```python
        assert completed[0]["agent_id"] == "a1"  # BF-1166: the fields alone; the emitter makes the envelope
        assert completed[0]["agent_type"] == "t1"
        assert completed[0]["success"] is True
```

### T-5: `tests/test_bf1016_one_decision_per_think.py` (one block)

SEARCH:
```python
        assert emitted[0]["data"]["chain_steps"] == 3
        assert emitted[0]["data"]["total_tokens"] == 30
```
REPLACE:
```python
        assert emitted[0]["chain_steps"] == 3  # BF-1166: the fields alone; the emitter makes the envelope
        assert emitted[0]["total_tokens"] == 30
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

**BF-1166 (YYYY-MM-DD), #1419 F-2 and #2165 L14 -- tool lock events carry their type, and the chain's completion event is wrapped once.**
- **Why.** The tool registry sent its lock events by member name, so a listener of either type heard nothing. The sub-task executor handed over a finished envelope, so a listener found the fields one level too deep.
- **Change.** Both hand the emitter the member and the event's fields.
- **Reach.** No listener asks for the three types today.
- **Shown by.** `tests/test_bf1166_events_arrive_as_declared.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1166 -- a producer hands the emitter a member and plain fields (YYYY-MM-DD, #1419 F-2, #2165 L14)

**Decision.** The tool registry's lock events and the chain's completion event are corrected where they are sent, before any listener reads them.

**Rejected.** An emitter that accepts a member's name or a finished envelope: it would hide the next producer that sends one.

**Open.** Six self-improvement events are still sent by name (#1419 F-2's remainder).

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1166_events_arrive_as_declared.py -n 0 -q -rf` | 3 failed (section 5) |
| R2 | C1 | the same | 3 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 uses nothing that this change adds, so F0 needs no block of Q-1 or Q-2. In R1 the lock case must fail with an empty list, and the two chain cases must fail with a list of `None` values: the event arrived, and its fields are one level down. If a case passes on F0, that item is not a defect: stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_a_tool_lock_and_its_release_reach_a_listener_of_their_types` | **red** |
| `test_the_chain_event_has_its_fields_under_data` (2) | **red** |

Two functions, 3 cases: 3 red, 0 green.

**The clock.** Nothing waits and nothing polls. The listener is a plain callable, so the runtime calls it before `emit_event` returns (`runtime.py:2029-2041`). A loaded host changes nothing.

**The one handle that a test can release (round 1, F1).** The runtime's constructor opens a SQLite connection in `ProfileStore` (`runtime.py:803`, `crew_profile.py:625`), and `runtime.stop()` returns early for a runtime that never started. So `_listening` is a context manager whose `finally` releases it, also when the block raises; a plain one is enough, because the release is synchronous and runs on the thread that opened the handle. The last assertion of each case reads `heard` after the release. The line in the `finally` quotes base line `tests/test_bf883_runtime_data_dir_resolution.py:46` unchanged; it is the only line of this contract that holds one of the request's stems outside the `tests/fixtures/` path, because the method has no other name.

Nothing else that the constructor builds can be released by a test, or needs to be, by reading. **Two more handles stay open, and T-1 leaves them (round 2, F2):** the artifact and task-session stores (built at `runtime.py:854`, `:876`) each open a connection in their constructor (`artifacts/__init__.py:104`, `task_sessions/__init__.py:184`) and do not release it. It waits for the cyclic collector, as for every runtime built in the suite; a test has no handle on it, and neither store has a release method. Section 2.3 records the pattern and the decision. The thread and project stores end their connections in their own constructors (`threads/__init__.py:281`, `:1795`, since BF-1085). The event log, the Hebbian router, the trust network and the working-memory store connect in `start()` (`substrate/event_log.py:543`, `mesh/routing.py:157`, `consensus/trust.py:322`, `cognitive/working_memory_store.py:47`). The two services with an executor make it on first use (`execution/long_runs.py:226`, `audio/tts/resident.py:526`). The task sets are empty (`runtime.py:1481`, `:1485`, `:1566`, `:1579`, `:1587`).

**Traced by reading, each case against the code:** `add_event_listener` stores members as their values (`runtime.py:1772`, pinned by BF-921's tests); an unstarted runtime has no NATS bus (`:1745`), so dispatch is local; `acquire_lock` needs an exclusive tool, which AD-423b's helper registers as `test_tool`, and its payload has the three keys in the test (`tools/registry.py:543-545`), the release two (`:590-592`); `SubTaskSpec.required` is True by default (`sub_task.py:82`), so a failed step raises `SubTaskStepError`, as AD-632a's failure test expects, after the event is sent; `execute` takes `agent_type` and `intent` by keyword (`:316-323`); the event's fields are those of `SubTaskChainCompletedEvent` (`events.py:670-683`); the lock test's `EventType` import exists in AD-423b's file (`:16`); `EventType.TOOL_UNLOCKED` is handed to AD-423b's callback as the member itself.

NATS carries the same envelope (`runtime.py:2018-2020`); that half is not driven here.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/tools/registry.py` | `self._emit_event(EventType.TOOL_LOCKED, {` | `self._emit_event("TOOL_LOCKED", {` | `test_a_tool_lock_and_its_release_reach_a_listener_of_their_types` |
| M2 | `src/probos/tools/registry.py` | `self._emit_event(EventType.TOOL_UNLOCKED, {` | `self._emit_event(EventType.TOOL_LOCKED, {` | `test_a_tool_lock_and_its_release_reach_a_listener_of_their_types` |
| M3 | `src/probos/cognitive/sub_task.py` | `event.to_dict()["data"])` | `event.to_dict())` | `test_the_chain_event_has_its_fields_under_data` |
| control | `src/probos/tools/registry.py` | `Internal: release a lock and emit event.` | `Internal: release a lock and emit the event.` | none |

Three mutants and the control; none is slow.

**Campaign of record:** one run, with C1's tree id and the sha256 of the two source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 producers and their readers | `test_bf1166_events_arrive_as_declared`, `test_ad423b_tool_permissions`, `test_ad423a_tool_foundation`, `test_ad632a_sub_task_foundation`, `test_ad632h_parallel_dispatch`, `test_ad632c_analyze_handler`, `test_ad632e_evaluate_reflect`, `test_ad633_predictive_branching`, `test_bf1016_one_decision_per_think`, `test_bf1158_chain_step_journal_rows`, `test_ad641g_chain_nats_bridge`, `test_bf921_counselor_event_delivery` |
| G2 censuses | `test_ad1195_durable_producers`, `test_ad1195_event_persistence_contract`, `test_ad1270_night_orders_recall`, `test_ad1302_s1_claim_currency`, `test_ad1337_render_seam`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1346_admission_service`, `test_ad1346_admission_ticket_sinks`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what names the two source files, and could flag the change.** None should move; if one wants a change, stop.

| Check | Why it stays |
|---|---|
| `tests/fixtures/ad1343_seam_registry.py:24`, `:47`, `:93`, `:204`; `test_ad1343_stop_seam_inventory.py:119`; `test_ad1302_s1_claim_currency.py:869`; `test_ad1337_render_seam.py:661`; `test_ad1346_admission_ticket_sinks.py:109` | all name `ToolRegistry.check_and_invoke`, which does not change |
| `tests/test_ad1346_admission_service.py:662` | a list of files that take the admission service |
| `tests/test_ad1195_durable_producers.py:39` | `TOOL_PERMISSION_DENIED` is still sent from `tools/registry.py` |
| `tests/test_ad1270_night_orders_recall.py:90-103` | looks for four old event names in emit calls; none is among these |
| `docs/development/architecture-baseline.yaml:658`, `:994` | both classes are already listed; no method is added |

Tests that read every file under `src/probos` were not opened one by one: recorded, not verified. The broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes.

**Reviewer's checklist (properties to verify).** (a) The executor's callback still takes two arguments. (b) A listener finds each declared field directly under `data`. (c) The edited tests lost no assertion; each only moved to the new shape. (d) `runtime.py` is not touched by this contract.

## 8. Pull request paragraph

> **BF-1166 (#1419 F-2, #2165 L14): tool lock events carry their type, and the chain's completion event is wrapped once.** The tool registry sent its lock events by member name instead of value, so a listener of either type heard nothing. The sub-task executor handed the runtime's emitter a finished envelope, which the emitter wrapped again, so a listener found the fields one level too deep. Both now hand over the member and the event's fields. No listener asks for these types today, which is why the shape can be put right now without breaking a reader. Refs #1419. Refs #2165.

## 9. Comments (after the merge; fill the brackets from the runs)

**For #1419:**

> F-2 of the section "From #1132 / AD-1195" is done by BF-1166 (pull request [number], merge commit [commit]). **Changed:** the tool registry sends `TOOL_LOCKED` and `TOOL_UNLOCKED` as members, so a listener of either type hears it. **Reach:** latent: nothing in `src/` takes a tool lock yet. **Remainder, recorded in F-2's line:** six self-improvement events are still sent by name (`cognitive/self_improvement/`), and no listener asks for them. This register stays open for its other items.

**The edit of F-2's line in #1419** (this line only; more than one item of this issue is numbered F-2):

- `` - [ ] **F-2 (Low, pre-existing): `TOOL_LOCKED` / `TOOL_UNLOCKED` `` becomes `` - [x] **F-2 (Low, pre-existing): `TOOL_LOCKED` / `TOOL_UNLOCKED` ``.
- After its last sentence (the one that ends ``the same defect for `TOOL_PERMISSION_DENIED` only.``) append: `` **Repaired YYYY-MM-DD by BF-1166, a slice of this issue (pull request #[number], merge commit [commit]).** Remainder, latent, no listener: `cognitive/self_improvement/` sends six members by name (`CAPABILITY_PROPOSAL_CREATED`, `_APPROVED`, `_REJECTED`, `PIVOT_REFINE_DECIDED`, `EVOLUTION_LESSON_RECORDED`, `AGENT_VERSION_PROMOTED`); take it when a listener for one of them is built.``

**For #2165:**

> L14 (A10) is done by BF-1166 (pull request [number], merge commit [commit]). **Changed:** the sub-task executor hands the emitter the event's fields, so a listener reads `data.agent_id`. **Proven** at a real listener of the runtime, for a chain that ends well and for one whose step fails. No consumer existed, as this register says; the shape was put right before the first one reads it. L9 to L13 (A11) still wait for their trigger. This register stays open for its other items.

**The edits in #2165** (these two lines only):

- `10. L14 (A10), then L9 to L13 (A11): nothing to do until a consumer or caller exists.` becomes `10. L9 to L13 (A11): nothing to do until a caller exists. (L14, A10: done by BF-1166.)`
- `- [ ] **L14 (P3,` becomes `- [x] **L14 (P3,`, and after the line's last sentence append: ` **Repaired YYYY-MM-DD by BF-1166, a slice of this issue (pull request #[number], merge commit [commit]).**`

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eight paths, and two under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] F-2's and L14's lines are ticked with the edits of section 9; #1419 and #2165 are still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 10 SEARCH/REPLACE blocks (Q-1 two, Q-2 one, T-2 one, T-3 two, T-4 one, T-5 one, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks (and 2 in section 9's edits); T-1 2 functions, 3 cases (3 red, 0 green); mutants 3 (M1 to M3), control 1, slow 0.

## 11. What this does not change

The runtime's emitter, the event types and their values, their persistence class, tool locking itself, the executor's callback signature, the order of a chain's steps, the producers and the stores of section 2.3, and every other item of the two registers.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, `G:\tmp\gatewt-batch1`)

| Claim | Evidence |
|---|---|
| The emitter's envelope, and the filter on values | `runtime.py:1988-1994`, `:2029-2031` |
| The lock events go out by name; `EventType` is imported in that file | `tools/registry.py:543`, `:590`, `:18` |
| The registry's callback is the runtime's emitter | `startup/communication.py:890` |
| The chain event is handed over as an envelope | `cognitive/sub_task.py:811-822`; `events.py:101-109` |
| The executor's callback is the runtime's emitter | `startup/finalize.py:6440-6442` |
| Neither type is stored | `event_persistence.py:410`, `:431-432` (the list of undeclared members) |
| The four tests that hold the old shape | section 2.4's lines |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing in `src/` takes a tool lock | Grep `acquire_lock\(\|release_lock\(\|break_lock\(` in `src` | the definitions; `break_lock` from the `/tool-access` command; the other `acquire_lock` is the desktop's (`experience/desktop/lifecycle.py:31`) | yes |
| No listener and no reader of the lock types | Grep `TOOL_LOCKED\|TOOL_UNLOCKED\|tool_locked\|tool_unlocked` in `*.py`, `*.ts`, `*.tsx`, `*.yaml`, `*.json` | the two emits, the type, the persistence list, and tests | yes |
| No listener and no reader of the chain type | Grep `SUB_TASK_CHAIN_COMPLETED\|sub_task_chain_completed\|SubTaskChainCompleted` in the same | the emit, the type, its class, the persistence list, and tests | yes |
| No other test reads the chain event's fields one level down | Grep `\["data"\]\["(chain_steps\|total_tokens\|fallback_used\|total_duration_ms\|success\|source\|intent\|agent_type)"\]` in `tests/` | the lines of section 2.4; the rest (`test_ad554`, `test_ad583`, `test_bf906`, `test_events`) read other events | yes, for that form |
| No other producer hands over an event's envelope as data | Grep `emit\w*\([^()]{0,80},\s*\w+\.to_dict\(\)` in `src/probos` | `sub_task.py:822` and `dream_adapter.py:298` (plain fields) | yes, for calls of that form |

## 15. Prior Art and Blind Spots

No outside search: the question is the shape of three calls inside this repository. AD-1195 put `TOOL_PERMISSION_DENIED` right in the same file and left these two; BF-1071's review found L14; BF-921 made listeners filter on values.

- **Why the double wrapping stayed unseen.** The tests read the callback's argument, where an envelope looks right. T-1 reads at a listener.
- **A census of emit calls by name** would catch the next one. Considered, deferred: it would be red on the producers of section 2.3 until those are decided.
