# BF-1145: only one full dream runs at a time, and whoever asks for a second one is told so

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1, after review round 1; section 15)
**Status:** v1.1, ready for the rebuild and review round 2. I executed nothing: every line, count and red or green below comes from reading, except the results of v1 that section 15 names. **Owning issue:** #1820 (its P2 record of 2026-12-24, 22:41Z), which stays with the backlog for its other items. The authored part of the commit body ends with `Refs #1820.`
**Dependencies:** none. Gates in one batch with slice 2 of AD-1379 (`prompts/ad-1379-s2-idleness-is-reported-in-shadow-and-lowers-no-level.md`), which changes the same file.
**Base:** the tree at `G:\tmp\bld-ad1379s1-m2` (main, the batch that gates now, slice 1 of AD-1379). Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** BF-1145. Highest in use: BF-1144 (`git log --all` subjects, which I re-ran for BF-1130 and up, and the orchestrator's four sources of 02:09Z). To be re-run before the tracker commit.
**Kind:** a defect repair. **Size:** three product files, 5 blocks. One new test file, 11 nodes. One existing test file, 4 blocks. No setting, no generated configuration file.
**Text:** new text is ASCII and holds none of the three word stems the request names; tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

`DreamScheduler.force_dream` (`dreaming.py:3385`) sets `_is_dreaming = True` without looking at it first. Two full dreams can then run at once: both consolidate trust and prune memory over the same episodes, and the first to end sets the flag back to False while the other still runs, so the monitor may start a third.

The Surgeon is worse off: `surgeon.py:82` calls `engine.dream_cycle()` past the scheduler. No flag is set, so nothing else can see that dream.

**Every entry and every writer of the flag** (Grep `_is_dreaming|is_dreaming|force_dream\(|dream_cycle\(` over `src`, 2026-12-26):

| Place | What it does today | After |
|---|---|---|
| `dreaming.py:3474`, `:3481` (monitor loop) | reads the flag, then sets it, with no `await` between | the same admission; what it does before the dream moves inside its `try` (2.4) |
| `dreaming.py:3387` (`force_dream`) | sets the flag, never reads it | reads it first; refuses |
| `commands_memory.py:93` (`/dream now`) | calls `force_dream` | says that a dream is running and starts nothing |
| `surgeon.py:82` | calls `engine.dream_cycle()`, sets no flag | calls `force_dream` |
| `counselor.py:2756-2757` | reads `is_dreaming`, then calls `force_dream`, no `await` between | unchanged |
| `dreaming_organ.py:120` | calls the engine it was given; none is given (its docstring, `:21-25`) | unchanged; pinned by the census of G7 |
| Writers of `_is_dreaming` | `dreaming.py:3283`, `:3387`, `:3413`, `:3481`, `:3512`, all in `DreamScheduler` | the same five |

Shutdown is not an entry: `startup/shutdown.py:1386` calls `consolidate_for_shutdown()`, not a full dream.

## 2. Decisions

### 2.1 What a second request does

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **Refuse at once, with a reason** | Correct (one dream), no unbounded wait, nothing to undo. The Counselor does this already |
| 2 | Wait for the running dream and return its report | A dream can take minutes and holds a console or the Surgeon's turn; the report says nothing about what happened after it began |
| 3 | Queue a second dream | Two full passes back to back over the same episodes: twice the pruning and trust movement for one wish |
| 4 | Cancel the running dream and start again | Leaves a half-done consolidation |

### 2.2 Where the guard sits

| Rank | Option | Why |
|---|---|---|
| **1, chosen** | **The existing flag is the admission.** Read and set in one step without an `await`, in the two places that start a full dream | Two lines. asyncio runs one task at a time, so a read and a set with no `await` between cannot be split |
| 2 | One context manager used by both places | Tidier, but it moves about 25 lines of the monitor loop; its admission is already right, and 2.4 needs far fewer |
| 3 | An `asyncio.Lock` | A second truth beside the flag that the console, the vitals monitor and the Counselor read; its natural form waits |
| 4 | The guard inside `engine.dream_cycle` | The engine has no callbacks, no flag and many tests that call it directly |

**The Surgeon joins** by calling `force_dream`. Its handler already turns an exception into `success: False` with the text, and logs the remediation as not done. **What else changes for it, on purpose:** its dream now does what every other forced dream does. It sets the flag, holds back trust anomalies while it runs, runs the callbacks before and after, emits `dream_complete`, and becomes the last report. Keeping it silent would leave a dream that shows as running and never as finished.

**Release.** The flag is set back in `finally`, and `try` is the statement right after the one that sets it, in both places (2.4). A refusal is raised before the flag is set, so it does not touch the flag, the callbacks or the emergent detector.

### 2.3 The Captain, and the standing decisions

`/dream now` during a dream used to start a second one without a word. It now says so and starts none. That is a plain answer (SD-12, SD-13). No control gets weaker, no authority moves and one revert undoes it. **Nothing here needs the Captain's decision.** SD-5 is served: one pruning pass at a time. SD-15 does not apply: no unit of crew work is admitted here.

### 2.4 A dream that fails before it starts also releases the admission (GF1)

On the base, both places set the flag, call the detector and the pre-dream callback, and only then enter the `try` whose `finally` sets the flag back. A failure in between leaves the flag True. On the base a forced dream ignored that; with the guard it would be refused for good.

| Rank | Option | Correctness and safety | Compatibility and fit | Reversal and cost |
|---|---|---|---|---|
| **1, chosen** | **(A) All setup inside the existing `try`, in both places** | Nothing stands between the flag and the `try`, so nothing can leak; the detector is told False too | Same calls in the same order; no new name | One revert; 3 nodes, 2 mutants |
| 2 | (D) Set the flag after the setup, right before the `try` | The flag cannot leak, because the setup has no `await`. But a cancelled callback leaves the detector holding back trust anomalies, and the callback would see `is_dreaming` False | Changes what the callback sees in every dream | As A |
| 3 | (C) A context manager for both places | As A | Moves the whole body of both dreams, about 25 lines each, for the same effect | A larger review |
| 4 | (B) An `except` around the setup of the forced dream only | Leaves the idle dream's stuck flag, which then refuses every forced dream | Two ways of release | Cheapest, and half a repair |

**Unchanged when nothing fails:** flag, detector True, pre-dream callback, engine, last report, dream time, `dream_complete`, post-dream callback, flag False, detector False, in this order and with the same log lines.

**What a failure does now,** for every step between the admission and the return:

| Step that fails | Forced dream | Idle dream |
|---|---|---|
| Detector told True | the exception reaches the caller, as before, and nothing is logged here; new: flag False, detector told False | one WARNING, now `Dream cycle failed: ...` and before `Dream monitor error: ...`; new: flag False, and the monitor tries again at its next tick |
| Pre-dream callback raises an `Exception` | DEBUG line, the dream runs, as before | the same |
| Pre-dream callback raises `CancelledError` | it reaches the caller, as before; new: flag False, detector told False | the monitor ends, as before; new: flag False, detector told False |
| Engine | as before: released | as before: released |
| `dream_complete`, post-dream callback | logged, the dream counts, as before | the same |
| Clock | read inside the `try` | the first read stands before the flag is set, the second inside the `try` |
| Detector told False | the flag is already False; the exception reaches the caller, as before | the flag is already False; WARNING `Dream monitor error`, as before |

A detector that fails every time gives one WARNING a second from the monitor. A dream that fails every time does the same on the base, because neither moves the time of the last dream.

## 3. Operation order and commits (the batch)

| Step | What |
|---|---|
| C0 | both contracts, and blocks R-1 to R-4 of the other one. Subject: `docs(dreams,skills): contracts for one full dream at a time and for idle decay in shadow (#1820, #1945)`. Body ends `Refs #1820.` then `Refs #1945.` |
| F0-G | write Q-G4's file only, on the unchanged product: 9 failed, 2 passed |
| C1 | **this repair**: Q-G1 to Q-G5. Subject: `dreams: only one full dream runs at a time, and a second request is told so`. Body ends `Refs #1820.` |
| C2 | slice 2 of AD-1379, per its own contract |
| C3 | the trackers of both, one ledger run. Subject: `docs(trackers): record one full dream at a time and idle decay in shadow (#1820, #1945)` |
| Gate | merge main first; one full broad gate; one PR |

The repair goes first because slice 2 counts full dreams, and that count is only right when they do not overlap. The two could be built in either order: no block touches a line of the other.

**Lines of `dreaming.py`:** this repair: `:3262` (before the class), `:3386-3396` (`force_dream`) and `:3480-3490` (the monitor loop). Slice 2: `:112`, `:252`, `:510`. Slice 1's own lines (`:2713`, `:2740` and around) are in no SEARCH.

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`.

**May not:** change the monitor loop beyond the one move of 2.4 (its conditions, its micro-dream, its scan and its log lines stay), the engine, the organ, the Counselor or shutdown.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0-G other than 9 failed and 2 passed; an existing test outside `tests/test_medical_team.py` that needs a change.

## 4. Tests

New file `tests/test_bf1145_only_one_full_dream_runs_at_a_time.py`: 9 functions, 11 nodes.

| Node | Proves | On the base |
|---|---|---|
| G1 | a second forced dream is refused; the first keeps its flag, callbacks and detector state, ends normally, and a later one runs | red |
| G2 | the same while the monitor's idle dream runs | red |
| G3 (2) | a dream that raises, or is cancelled, releases the admission | green (guards) |
| G4 | `/dream now` says that a dream is running and starts none; afterwards it runs one | red |
| G5 | the Surgeon is refused, reports failure with the reason, and logs it as not done | red |
| G6 | the Surgeon's own dream holds the admission and becomes the last report | red |
| G7 | census: two calls of `dream_cycle()` in `dreaming.py`, one in the organ, none elsewhere. Structural, not behaviour: it pins where a dream can start, not what happens there | red |
| G8 (2) | a forced dream whose detector raises, or whose pre-dream callback is cancelled, starts nothing, passes the exception on, releases the admission and the detector; the next one runs | red, at `is_dreaming is False` |
| G9 | the same through the real monitor loop, with the detector; a forced dream then runs | red, at `is_dreaming is False` |

**Red on the base: 9 (G1, G2, G4, G5, G6, G7, G8 both, G9). Green: 2 (G3).** On v1's C1: 3 red (G8 both, G9, at the same assertion), 8 green.

**The organ's wiring.** G7 does not prove it, and I add no node: the organ is built once in `src`, as `DreamingOrgan()` without an engine (`cognitive_agent.py:1795`), and `test_ad1035_dreaming_organ.py:158` already shows that such an organ runs nothing (it is in F1-G).

**Existing tests that move:** `tests/test_medical_team.py`, two tests whose stand-in gave the Surgeon only `engine.dream_cycle` (`:246-267`, `:309-328`). Each now pins the scheduler's entry with `assert_awaited_once()` (GF2: the second only asked whether something was logged, which the old call also satisfied). Their other assertions (`success`, the category of the log line) are weak alone and are not alone now; G5 and G6 check the outcome and the logged detail.

## 5. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_bf1145_only_one_full_dream_runs_at_a_time.py -q -n 0`

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| B1 | `cognitive/dreaming.py` | `        if self._is_dreaming:\n            raise DreamInProgressError()` | `        if False:\n            raise DreamInProgressError()` | 4 | G1, G2, G5, G6 |
| B2 | `experience/commands/commands_memory.py` | `if scheduler.is_dreaming:` | `if False:` | 1 | G4 |
| B3 | `agents/medical/surgeon.py` | `rt.dream_scheduler.force_dream()` | `rt.dream_scheduler.engine.dream_cycle()` | 3 | G5, G6, G7 |
| B4 | `cognitive/dreaming.py` | `finally:\n            self._is_dreaming = False` | `finally:\n            self._is_dreaming = True` | 7 | G1, G3 both, G4, G6, G8 both |
| B5 | `cognitive/dreaming.py` | `            raise DreamInProgressError()` | `            self._is_dreaming = False\n            raise DreamInProgressError()` | 2 | G1, G2 |
| B6 | `cognitive/dreaming.py` | `        self._is_dreaming = True\n        try:\n            if self._emergent_detector:\n                self._emergent_detector.set_dreaming(True)` | `        self._is_dreaming = True\n        if self._emergent_detector:\n            self._emergent_detector.set_dreaming(True)\n        try:` | 1 | G8 detector |
| B7 | `cognitive/dreaming.py` | `                    self._is_dreaming = True\n                    try:\n                        if self._emergent_detector:\n                            self._emergent_detector.set_dreaming(True)` | `                    self._is_dreaming = True\n                    if self._emergent_detector:\n                        self._emergent_detector.set_dreaming(True)\n                    try:` | 1 | G9 |
| N1 | `experience/commands/commands_memory.py` | `if scheduler.is_dreaming:` | `if scheduler.is_dreaming is True:` | 0 | control |

`\n` is a line break. B4's text stands once: in the monitor loop the line after `finally:` has 24 spaces. B6's text stands once: its `try:` has 8 spaces after the line break, the monitor's has 20.

**Campaign of record:** one run on C1 with its tree id and the sha256 of the three product files and the test file. `dreaming.py` changes again in C2, outside `DreamScheduler`; the rows of that file (B1, B4 to B7) need no second run for that.

## 6. Focused commands

- **F0-G:** the command of section 5 on the unchanged product.
- **F1-G (14 files; run it on the base first and compare; the last two are new in v1.1, because they use the scheduler with its monitor or its stop):** `PY -m pytest tests/test_bf1145_only_one_full_dream_runs_at_a_time.py tests/test_medical_team.py tests/test_dreaming.py tests/test_bf1002_full_dream_complete_event.py tests/test_bf930_speech_defers_idle_dream.py tests/test_ad1390_episode_scans_off_loop.py tests/test_counselor_therapeutic.py tests/test_ad561_intervention_classification.py tests/test_bf921_counselor_event_delivery.py tests/test_hxi_events.py tests/test_public_apis.py tests/test_ad1035_dreaming_organ.py tests/test_bf296_shutdown_phase_ordering.py tests/test_reactive_proactive_triggers.py -q -n 0`
- The tests that scan the source tree: once, on C2, per the other contract (its F1-C).

**Generated files:** the ledger pair only.

## 7. Review brief for round 1 (GPT Diff Reviewer)

As it was run on v1. Round 2 reviews the delta of section 15; its brief is in the Architect's answer `r1s2g`.

"Round 1 on BF-1145 (#1820), contract `prompts/bf-1145-only-one-full-dream-runs-at-a-time.md`, commit C1 only. The change makes the existing flag `_is_dreaming` the one admission for a full dream: `force_dream` reads it before setting it and raises `DreamInProgressError`, `/dream now` answers that a dream is running, and the Surgeon calls `force_dream` instead of the engine. The consumers that must accept it are `cmd_dream`, `SurgeonAgent.act` and the Counselor's intervention. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) On every path in `src` that starts a full dream, the flag is read and set with no `await` between, so two full dreams never run at once in one scheduler. (b) A refused request starts nothing and changes nothing: not the flag, the callbacks, the detector, the last report or the events. (c) The flag is released when a dream returns, raises or is cancelled. (d) The Captain's command answers in plain words and never raises for this reason; the Surgeon reports failure with the reason and logs it as not done. (e) The Counselor and the monitor loop behave as before. (f) The changed tests in `test_medical_team.py` pin the scheduler's entry and nothing weaker. Declared, not findings: the Surgeon's dream now runs the callbacks, emits `dream_complete` and becomes the last report, as every other forced dream does; a forced dream may still begin while the monitor is inside a micro-dream or a procedure scan, which are not full dreams; shutdown waits for the monitor's dream and not for a forced one, as on the base; the per-agent dreaming organ calls an engine only when one is given, and none is. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 8. Premises to run first (plain scripts, scratch folder)

| Id | Check | Expected |
|---|---|---|
| PG1 | On the BASE: a real `DreamScheduler` with a stub engine whose first dream waits; two `force_dream()` tasks | both enter (the defect) |
| PG2 | The same on C1 | the second raises, `is_dreaming` stays True until the first ends |
| PG3 | On C1: count by AST the calls of `.dream_cycle()` in `src/probos` | `cognitive/dreaming.py` 2, `cognitive/dreaming_organ.py` 1 |
| PG4 | The reviewer's two probes (`p03-setup-release`, `p04-monitor-setup-release`) on the rebuilt C1 | both now stop at an assertion that expects the defect: the flag is False after the failed setup, and the retry completes |

**Claims that rest on behaviour I only read:** that `CognitiveAgent.__init__` accepts a Surgeon without a runtime (G5 and G6 set `_runtime` afterwards); that rich prints the `/dream now` text on one line at width 200.

## 9. Implementation

Blocks apply in document order. Every file is under `src/probos/` unless its path says otherwise.

### Q-G1: `src/probos/cognitive/dreaming.py` (three blocks, base `:3262`, `:3386-3396`, `:3480-3490`)

SEARCH:
```python
class DreamScheduler:
```
REPLACE:
```python
class DreamInProgressError(RuntimeError):
    """BF-1145 (#1820): a full dream was asked for while one is running. Nothing was started."""

    def __init__(self) -> None:
        super().__init__("a full dream is already running, so no second one was started")


class DreamScheduler:
```

SEARCH:
```python
        """Force an immediate dream cycle (for /dream now command)."""
        self._is_dreaming = True
        if self._emergent_detector:
            self._emergent_detector.set_dreaming(True)
        if self._pre_dream_fn:
            try:
                self._pre_dream_fn()
            except Exception as e:
                logger.debug("Pre-dream callback failed: %s", e)
        try:
            report = await self.engine.dream_cycle()
```
REPLACE:
```python
        """Run one full dream now: ``/dream now``, the Surgeon and the Counselor.

        BF-1145 (#1820): here and in the monitor loop the flag is read and set with no await between, so one full
        dream runs at a time. A second request raises ``DreamInProgressError`` and starts nothing. In both places the
        ``try`` that releases the flag starts right after it is set, so a dream that fails to start releases it too.
        """
        if self._is_dreaming:
            raise DreamInProgressError()
        self._is_dreaming = True
        try:
            if self._emergent_detector:
                self._emergent_detector.set_dreaming(True)
            if self._pre_dream_fn:
                try:
                    self._pre_dream_fn()
                except Exception as e:
                    logger.debug("Pre-dream callback failed: %s", e)
            report = await self.engine.dream_cycle()
```

SEARCH:
```python
                    idle_dream_started_at = time.monotonic()
                    self._is_dreaming = True
                    if self._emergent_detector:
                        self._emergent_detector.set_dreaming(True)
                    if self._pre_dream_fn:
                        try:
                            self._pre_dream_fn()
                        except Exception as e:
                            logger.debug("Pre-dream callback failed: %s", e)
                    try:
                        report = await self.engine.dream_cycle()
```
REPLACE:
```python
                    idle_dream_started_at = time.monotonic()
                    self._is_dreaming = True
                    try:
                        if self._emergent_detector:
                            self._emergent_detector.set_dreaming(True)
                        if self._pre_dream_fn:
                            try:
                                self._pre_dream_fn()
                            except Exception as e:
                                logger.debug("Pre-dream callback failed: %s", e)
                        report = await self.engine.dream_cycle()
```

### Q-G2: `src/probos/experience/commands/commands_memory.py` (one block, base `:91-92`)

SEARCH:
```python
        console.print("[dim]Triggering dream cycle...[/dim]")
```
REPLACE:
```python
        if scheduler.is_dreaming:  # BF-1145 (#1820)
            console.print(
                "[yellow]A full dream is already running, so no second one was started. "
                "When it ends, /dream shows the last report.[/yellow]"
            )
            return
        console.print("[dim]Triggering dream cycle...[/dim]")
```

### Q-G3: `src/probos/agents/medical/surgeon.py` (one block, base `:82`)

SEARCH:
```python
                    report = await rt.dream_scheduler.engine.dream_cycle()
```
REPLACE:
```python
                    # BF-1145 (#1820): through the scheduler, which admits one full dream at a time; its refusal is
                    # reported below like any other failed action.
                    report = await rt.dream_scheduler.force_dream()
```

### Q-G4: `tests/test_bf1145_only_one_full_dream_runs_at_a_time.py` (new file)

```python
"""BF-1145 (#1820): only one full dream runs at a time, and whoever asks for a second one is told so.

The refusal is matched as a ``RuntimeError`` by its text, so the file also collects on a tree from before the change.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import io
import json
import time
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.agents.medical.surgeon import SurgeonAgent
from probos.cognitive.dreaming import DreamScheduler
from probos.experience.commands.commands_memory import cmd_dream
from probos.types import DreamReport

SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
REFUSAL = "a full dream is already running, so no second one was started"
ORDER = {"llm_output": json.dumps({"action": "force_dream", "target": "system", "reason": "test"})}


class _Engine:
    """Its first full dream runs until ``finish`` is set; every later one ends at once."""

    def __init__(self, failure: Exception | None = None) -> None:
        self.runs = 0
        self.failure = failure
        self.started = asyncio.Event()
        self.finish = asyncio.Event()

    async def micro_dream(self) -> dict[str, Any]:
        return {"episodes_replayed": 0}

    async def proactive_procedure_scan(self) -> dict[str, Any]:
        return {}

    async def dream_cycle(self) -> DreamReport:
        self.runs += 1
        run = self.runs
        self.started.set()
        if run == 1:
            await self.finish.wait()
            if self.failure is not None:
                raise self.failure
        return DreamReport(episodes_replayed=run)


@contextlib.asynccontextmanager
async def _dreaming(scheduler: DreamScheduler, engine: _Engine) -> AsyncIterator[asyncio.Task[DreamReport]]:
    """A forced dream that is running inside the block and has ended after it."""
    first = asyncio.create_task(scheduler.force_dream())
    await asyncio.wait_for(engine.started.wait(), 30)
    try:
        yield first
    finally:
        engine.finish.set()
        await asyncio.gather(first, return_exceptions=True)


def _surgeon(scheduler: DreamScheduler) -> tuple[SurgeonAgent, AsyncMock]:
    log = AsyncMock()
    agent = SurgeonAgent(llm_client=MagicMock())
    agent._runtime = SimpleNamespace(dream_scheduler=scheduler, event_log=SimpleNamespace(log=log))
    return agent, log


# G1
async def test_a_second_forced_dream_is_refused_and_leaves_the_first_alone() -> None:
    engine, detector, calls = _Engine(), MagicMock(), []
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    scheduler.set_callbacks(pre_dream=lambda: calls.append("pre"), post_dream=lambda report: calls.append("post"))
    scheduler.set_emergent_detector(detector)
    async with _dreaming(scheduler, engine) as first:
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
        assert scheduler.is_dreaming is True
        assert (engine.runs, calls) == (1, ["pre"])
        assert [call.args for call in detector.set_dreaming.call_args_list] == [(True,)]
    assert (await first).episodes_replayed == 1
    assert scheduler.is_dreaming is False and calls == ["pre", "post"]
    assert (await scheduler.force_dream()).episodes_replayed == 2  # the admission is free again


# G2
async def test_a_forced_dream_is_refused_while_the_idle_dream_runs() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(
        engine, idle_threshold_seconds=0.0, dream_interval_seconds=3600.0,  # type: ignore[arg-type]
    )
    scheduler._last_dream_time = time.monotonic() - 7200.0  # one idle dream is due, and no second one in this test
    scheduler.start()
    try:
        await asyncio.wait_for(engine.started.wait(), 30)
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
        assert scheduler.is_dreaming is True and engine.runs == 1
        engine.finish.set()
        for _ in range(1000):
            if not scheduler.is_dreaming:
                break
            await asyncio.sleep(0.01)
        assert scheduler.is_dreaming is False
        assert scheduler.last_dream_report is not None and scheduler.last_dream_report.episodes_replayed == 1
    finally:
        engine.finish.set()
        await scheduler.stop()


# G3
@pytest.mark.parametrize("ending", ["raises", "cancelled"])
async def test_a_dream_that_fails_releases_the_admission(ending: str) -> None:
    engine = _Engine(failure=ValueError("the model is down") if ending == "raises" else None)
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    async with _dreaming(scheduler, engine) as first:
        if ending == "cancelled":
            first.cancel()
    with pytest.raises(ValueError if ending == "raises" else asyncio.CancelledError):
        await first
    assert scheduler.is_dreaming is False
    assert (await scheduler.force_dream()).episodes_replayed == 2


# G4
async def test_the_captains_command_says_that_a_dream_is_running() -> None:
    engine, out = _Engine(), io.StringIO()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    runtime: Any = SimpleNamespace(dream_scheduler=scheduler)
    console = Console(file=out, width=200)
    async with _dreaming(scheduler, engine):
        await cmd_dream(runtime, console, "now")
        assert "full dream is already running, so no second one was started" in out.getvalue()
        assert "Dream Report" not in out.getvalue() and engine.runs == 1
    await cmd_dream(runtime, console, "now")
    assert "Dream Report" in out.getvalue() and engine.runs == 2


# G5
async def test_the_surgeon_is_refused_and_says_so() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    agent, log = _surgeon(scheduler)
    async with _dreaming(scheduler, engine):
        result = await agent.act(ORDER)
        assert engine.runs == 1
    assert result["success"] is False and REFUSAL in result["error"]
    assert log.await_args is not None and log.await_args.kwargs["detail"].endswith("success=False")


# G6
async def test_the_surgeons_own_dream_holds_the_admission() -> None:
    engine = _Engine()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    agent, _log = _surgeon(scheduler)
    order = asyncio.create_task(agent.act(ORDER))
    try:
        await asyncio.wait_for(engine.started.wait(), 30)
        assert scheduler.is_dreaming is True
        with pytest.raises(RuntimeError, match=REFUSAL):
            await scheduler.force_dream()
    finally:
        engine.finish.set()
        result = await order
    assert result["success"] is True and scheduler.is_dreaming is False
    assert scheduler.last_dream_report is not None and scheduler.last_dream_report.episodes_replayed == 1


# G7
def test_only_the_scheduler_and_the_organ_start_a_full_dream() -> None:
    """The organ (AD-1035) calls the engine it was given, and none is given: wiring one means joining the admission."""
    calls: Counter[str] = Counter()
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8-sig")
        if "dream_cycle" not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "dream_cycle":
                calls[path.relative_to(SRC).as_posix()] += 1
    assert calls == {"cognitive/dreaming.py": 2, "cognitive/dreaming_organ.py": 1}


# G8
@pytest.mark.parametrize("failing", ["detector", "callback"])
async def test_a_forced_dream_that_cannot_start_releases_the_admission(failing: str) -> None:
    engine, detector = _Engine(), MagicMock()
    engine.finish.set()
    scheduler = DreamScheduler(engine)  # type: ignore[arg-type]
    scheduler.set_emergent_detector(detector)
    failure = ValueError("no detector") if failing == "detector" else asyncio.CancelledError()
    if failing == "detector":
        detector.set_dreaming.side_effect = [failure, None, None, None]
    else:
        scheduler.set_callbacks(pre_dream=MagicMock(side_effect=[failure, None]))
    with pytest.raises(type(failure)):
        await scheduler.force_dream()
    assert scheduler.is_dreaming is False and engine.runs == 0
    assert detector.set_dreaming.call_args.args == (False,)
    assert (await scheduler.force_dream()).episodes_replayed == 1


# G9
async def test_an_idle_dream_that_cannot_start_releases_the_admission() -> None:
    engine, detector = _Engine(), MagicMock()
    engine.finish.set()
    detector.set_dreaming.side_effect = [ValueError("no detector"), None, None, None]
    scheduler = DreamScheduler(
        engine, idle_threshold_seconds=0.0, dream_interval_seconds=3600.0,  # type: ignore[arg-type]
    )
    scheduler.set_emergent_detector(detector)
    scheduler._last_dream_time = time.monotonic() - 7200.0  # one idle dream is due
    scheduler.start()
    try:
        async with asyncio.timeout(30):
            while not detector.set_dreaming.called:
                await asyncio.sleep(0.01)
        assert scheduler.is_dreaming is False and engine.runs == 0
        assert (await scheduler.force_dream()).episodes_replayed == 1  # before the monitor's next tick, a second later
    finally:
        await scheduler.stop()
    assert [call.args for call in detector.set_dreaming.call_args_list] == [(True,), (False,), (True,), (False,)]
```

### Q-G5: `tests/test_medical_team.py` (four blocks, base `:247-250`, `:267`, `:311-314`, `:326`)

SEARCH:
```python
        """Surgeon calls force_dream via dream_cycle."""
        mock_engine = MagicMock()
        mock_engine.dream_cycle = AsyncMock(return_value={"replayed": 5})
        mock_scheduler = MagicMock(engine=mock_engine)
```
REPLACE:
```python
        """The Surgeon asks the scheduler, which admits one full dream at a time (BF-1145)."""
        mock_scheduler = MagicMock()
        mock_scheduler.force_dream = AsyncMock(return_value={"replayed": 5})
```

SEARCH:
```python
        mock_engine.dream_cycle.assert_awaited_once()
```
REPLACE:
```python
        mock_scheduler.force_dream.assert_awaited_once()
```

SEARCH:
```python
        mock_engine = MagicMock()
        mock_engine.dream_cycle = AsyncMock(return_value={"replayed": 3})
        rt = _MockRuntime()
        rt.dream_scheduler = MagicMock(engine=mock_engine)
```
REPLACE:
```python
        rt = _MockRuntime()
        rt.dream_scheduler = MagicMock(force_dream=AsyncMock(return_value={"replayed": 3}))
```

SEARCH:
```python
        rt.event_log.log.assert_awaited()
```
REPLACE:
```python
        rt.dream_scheduler.force_dream.assert_awaited_once()
        rt.event_log.log.assert_awaited()
```

### Q-GK1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1145 (YYYY-MM-DD), #1820 -- only one full dream runs at a time, and whoever asks for a second one is told so.**
- **Cause.** A forced dream set the scheduler's flag without reading it, and the Surgeon called the dream engine past the scheduler. Two full dreams could consolidate trust and prune memory over the same episodes at once.
- **Change.** The flag is now the one admission: it is read and set in one step wherever a full dream starts, and a dream that fails, also before it has begun, releases it. `/dream now` during a dream says that one is running and starts none. The Surgeon asks the scheduler, reports a refusal as a failed action, and its own dream now counts like any other forced dream. A restart brings it in; no new setting.
- **Unchanged.** When an idle dream runs, the Counselor's check, and what a dream does. Micro-dreams take no part in this.
- **Contract.** `prompts/bf-1145-only-one-full-dream-runs-at-a-time.md`. Tests: `tests/test_bf1145_only_one_full_dream_runs_at_a_time.py`.

```

### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1145 -- a second request for a full dream is refused with a reason, not queued (YYYY-MM-DD, #1820)
- **The rule.** Every full dream starts through `DreamScheduler`, and its flag admits one at a time. Code that wants a dream calls `force_dream` and is ready for `DreamInProgressError`; it does not call the engine. Whatever is done after the flag is set stands inside the `try` that sets it back.
- **Refused, not queued.** A second pass over the same episodes prunes and moves trust twice for one wish. Waiting would hold the Captain's console for minutes.
- **The Surgeon's dream is an ordinary forced dream.** It emits its completion and becomes the last report.
- **Rejected.** A lock beside the flag, a guard inside the engine, and a wait for the running dream.

```

## 10. Acceptance criteria

- [ ] F0-G gave 9 failed and 2 passed; every Q-G block applied, each SEARCH matched once.
- [ ] A second full dream never starts, from `/dream now`, the Surgeon or beside the idle dream (G1, G2, G4, G5).
- [ ] The admission is released after an exception and after a cancel, during the dream (G3) and before it begins (G8, G9).
- [ ] The new file passes 11 of 11; F1-G matches the base plus the 11; only `tests/test_medical_team.py` changed among the existing tests.
- [ ] The mutants give section 5's counts; the campaign recorded.
- [ ] The BF number re-checked before C3; the ledger's `--check` passes.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 7 `Q-` headings in document order (Q-G1 to Q-G5, Q-GK1, Q-GK2): 11 SEARCH/REPLACE blocks and 1 new file (Q-G4). `dreaming.py` 3, `commands_memory.py` 1, `surgeon.py` 1 (5 product); `test_medical_team.py` 4; `PROGRESS.md` 1, `DECISIONS.md` 1. Paths in C1: 5. Placeholders: the date, twice. Test functions 9, nodes 11. Mutants 7 (4, 1, 3, 7, 2, 1, 1), controls 1.

## 11. PR paragraph, tracking, what this does not change

> **BF-1145 (#1820): only one full dream runs at a time.** A forced dream did not check whether one was already running, and the Surgeon called the dream engine past the scheduler, so two full dreams could consolidate trust and prune memory over the same episodes at once. The scheduler's flag is now the one admission for every full dream, and a dream that fails, also before it has begun, releases it. `/dream now` during a dream says that one is running and starts none; the Surgeon reports the refusal as a failed action. The Surgeon's own dream now counts like any other forced dream: it emits its completion and becomes the last report. No setting changes. Refs #1820.

**Tracking.** Q-GK1, Q-GK2 and the ledger pair. After the merge: record it on #1820 and tick the `force_dream` item there.

**Not changed:** when the monitor starts a dream, the engine, micro-dreams, the procedure scan, the Counselor, the organ, shutdown, what a dream does or how often it runs.

## 12. Verified Against Codebase (2026-12-26, `G:\tmp\bld-ad1379s1-m2`)

| Claim | Evidence |
|---|---|
| `force_dream` sets the flag and never reads it | `dreaming.py:3385-3415` |
| The monitor reads and sets with no `await` between | `dreaming.py:3473-3481` |
| Release in `finally`, both places | `dreaming.py:3412-3415`, `:3511-3514` |
| On the base the setup stands between the flag and the `try` | `dreaming.py:3387-3395`, `:3481-3489` |
| The monitor's outer handlers: a cancel ends the loop, any other exception is one WARNING | `dreaming.py:3515-3518` |
| The live callback emits one event and reads no flag | `dream_adapter.py:128-130`, set at `startup/dreaming.py:292` and `finalize.py:6662` |
| The Surgeon goes past the scheduler; its handler turns an exception into a failure and logs it | `surgeon.py:80-85`, `:122-125`, `:127-137` |
| The Counselor checks first | `counselor.py:2754-2769` |
| `/dream now` | `commands_memory.py:83-96`, reached from `shell.py:313` |
| The detector's setter is a plain assignment behind `set_dreaming` | `emergent_detector.py:330` |
| The class stays under the review triggers (500 lines, 15 methods) | `check_architecture_principles.py:187-188`; the class runs `dreaming.py:3262-3541` with 12 methods |
| The medical stand-ins | `test_medical_team.py:246-267`, `:309-328` |
| The one existing test with a forced dream beside the monitor holds a micro-dream, not a full one, so it is still admitted | `test_ad1390_episode_scans_off_loop.py:374-405` |

## 13. Absence Verified (2026-12-26, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other caller of a full dream in `src` | Grep `dream_cycle\b\|force_dream\|dream_scheduler\.engine` in `src/**/*.py` | calls: `surgeon.py:82`, `counselor.py:2757`, `dreaming.py:3396`, `:3490`, `dreaming_organ.py:120`, `commands_memory.py:93`; the rest are texts, a risk tier (`risk_tiers.py:82`), `pre_warm_intents` reads and `consolidate_for_shutdown` | yes; G7 pins it |
| No writer of the flag outside the scheduler | Grep `_is_dreaming` in `src` | writes: the five in section 1; `vitals_monitor.py:147`, `:268` read it | yes |
| Nothing calls the organ's dream | Grep `run_dream_cycle` in `src` | `dreaming_organ.py` only | yes |
| No test drives `/dream now` during a dream | Grep `"/dream` in `tests` | `test_dreaming.py:683-732`, one dream at a time | yes |
| No test pins the setup's place or the two WARNING texts | Grep `Dream monitor error\|Dream cycle failed\|Pre-dream callback failed\|getsource\((Dream\|dreaming)` in `tests/*.py` | `test_ad551:489` (`DreamingEngine.dream_cycle`), `test_bf165:89` and `test_bf941:239` (they read the startup module); no text match | yes |
| The organ is built without an engine | Grep `DreamingOrgan\(` in `src` | `cognitive_agent.py:1795` (`DreamingOrgan()`), and the class itself | yes |
| The number is free | Grep `BF-1145\|bf1145` in the tree | none | yes, for the tree |

## 14. Prior Art and Blind Spots

No outside search: one flag in one scheduler, and the pattern (refuse, do not queue) is the Counselor's own.

- **Two dreams through two schedulers:** the vessel builds one (`startup/dreaming.py:214`).
- **A dream that never ends** would refuse every later one. On the base it also stopped the idle dreams, but `/dream now` still got through. The answer now says why. Considered, deferred: a time limit for a full dream.
- **A forced dream at shutdown:** `stop_gracefully` waits for the monitor's task only (`dreaming.py:3366`), so the light consolidation can still overlap a forced dream. As on the base; considered, deferred, for #1820's list.

## 15. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 on v1 (sha16 `a505d38d378bb487`): NOT READY, one P2 and one P3. The orchestrator reproduced the P2 and had measured v1's red-before as 6 failed, 2 passed.

| Finding | Decision | What changed |
|---|---|---|
| GF1 (P2, injected-only, a regression) | Option A of 2.4: all setup inside the existing `try`, in both places | Q-G1: block 2 longer, block 3 new. Q-G4: G8 (2 nodes), G9. Section 5: B6, B7 new, B4 5 to 7. "May not" relaxed for this one move |
| GF2 (P3, ordinary) | The logging test pins the scheduler's entry | Q-G5: block 4 new |
| G7 is structural | Kept and declared; no node for the organ, because one exists | section 4 |

**Why v1 missed it.** Its release claim was about the body of the `try`, not about the statements between the flag and the `try`. Section 2.4 now lists every step from the admission to the return.

**Counts, v1 to v1.1:** SEARCH/REPLACE blocks 9 to 11 (product 4 to 5, tests 3 to 4, trackers 2); functions 7 to 9; nodes 8 to 11; F0-G 6 red and 2 green to 9 and 2; mutants 5 to 7; F1-G 12 files to 14. Text only: Q-GK1, Q-GK2, the PR paragraph. Unchanged: Q-G2, Q-G3, paths in C1 (5), the generated files.
