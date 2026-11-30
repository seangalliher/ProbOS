# BF-1030 S3 (#1967): the shutdown-dump test holds its process open and ends it after the dump, so no dump meets running Python

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30 (16:00Z: batched with F5; gh-128400 wording; R-3 a precondition check, R-4 unconditional; AD ledger regeneration added)

**Status:** ready to build as the second item of the batch **F5 + BF-1030 S3** (`prompts/bf-1008-f5-recall-text-and-record.md`), on F5's Part B commit C2, ahead of the AD-1391 S4a/S3a1 batch (section 3). **Owning issue:** #1967, reopened 2026-11-30 (comment 7283117746). Commit and PR text say `Refs #1967`, with no `Closes` or `Fixes`. #1967 stays open until its new 20-run window is clean.
**Contract this continues:** `prompts/bf-1030-flaky-tests-and-flake-record.md`, section 1 (S1, the shutdown-dump test) and blind spots 1 and 8. S1's repair recurred with the same failure on an unchanged tree. This slice replaces S1's design for that one test.
**Base:** main `83d6261d9530a46d5e2b16252842e67fa404f56f` as drafted, read at worktree head `3cd50956` (the blobs below are identical at both). The Builder builds on F5's C2 in the batch worktree (section 3); the orchestrator re-checks every SEARCH at the real base when main moves (for example after #1988 merges). Blobs at the base:
- `tests/test_ci_shard_pytest_plugin.py` `9a17591007ec21ed9a29dd09a61d6aadc050190c` (R-0, R-1, R-2)
- `scripts/_ci_shard_pytest_plugin.py` `66ad715b3b0429195f63b0e4527b57a89e99b4b6` (read only; mutated only in the campaign)
- `docs/development/gate-flake-record.json` `c01597bdef448904c4fec931870016a59e951d03` at `3cd50956`; S3 builds on it as C2 leaves it (R-3 a precondition check on F5's F-5 text, R-4 a SEARCH/REPLACE on F5's B-3 text: section 5)
- `PROGRESS.md` `010daff1ba0cc4988491efa7c2086b03f2e5cddf` at `3cd50956` (P-1), then the AD ledger pair

If a blob has moved at build time, each SEARCH must still match exactly once. Otherwise it is a hard stop for the Architect.

**Number:** a slice of #1967 under BF-1030. No new number is allocated, and `BF-1030 S3` is unused (Absence A5).
**Dependencies:** none in code. For the record: F5's commits C1 (the watch block) and C2 (the shutdown-dump test's entry), in the same batch (section 9).
**Estimated tests:** no new test. One test is rewritten under its **unchanged node id**: `tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown`. `run_pytest` is refactored with no change in behaviour.
**Scope:** one test file, one flake-record entry (the watch block only checked), one PROGRESS bullet and the AD ledger pair it moves. Nothing under `scripts/` or `src/probos/` changes, so the selector's always-full paths (`scripts/_ci_*`, `scripts/_gate_*`) are not touched and the vessel needs no restart.

## 1. Problem

The nested pytest of the shutdown-dump test ended with `0xC0000005` (access violation) after printing `1 passed`, with empty stderr, twice:

| When | Gate | Tree | Test shape | Text |
|---|---|---|---|---|
| 2026-11-29 | bf-1008-b | (pre-S1) | the leftover thread slept out 4 s in `time.sleep(0.05)` steps | `assert 3221225477 == 0` after `1 passed` (#1967 table) |
| 2026-11-30 13:00Z | ad-1378-s0 run 1 (`20261130T130036…-dea2608c`) | `88eed8f3` | S1: the thread polls the dump file, then cancels the timer | `assert 3221225477 == 0`, `stdout='.  [100%]\n1 passed in 0.01s\n'`, `stderr=''` |

Run 2 on the same tree (`20261130T134808…-fbe18c03`) did not fail this test; it is red (`wrapper_exit_code: 1`) on another node. Run 3 on the same tree (`20261130T150112…-ebada86e`, 15:01-15:43Z) is **green** (`wrapper_exit_code: 0`) and its `passed.jsonl` lists this node, so it is the green witness: `gate_flake_record.py --check` over the three runs reports this node `NEW` (failed run 1, passed run 3), and F5's Part B adds its entry. Measured rate: 1 failure of this node in the 29 canonical full-suite manifests that survive since 2026-11-18 (all worktrees' `logs/gates`), and about 2 in at least 30 counting bf-1008-b, whose manifest was swept: about 7% per gate, wide interval. `git diff 53fb5cfd baecff47 -- <test> <plugin>` is empty: the S1 repair was in the tree byte for byte.

**No crash evidence was recorded.** The orchestrator read it first-hand: the Application, WerKernel/Operational and WER-Diag/Operational logs hold no event for the nested process in run 1's window, and `%LOCALAPPDATA%\CrashDumps` holds no dump from that day. Enabling a dump means a registry change (WER LocalDumps), which is not allowed. Nothing in this repository sets the process error mode (Absence A4), so why WER stayed silent is not established. This prompt does not depend on WER.

### 1.1 The mechanism, read again from the code

**The plugin** (`scripts/_ci_shard_pytest_plugin.py`):
- `StallWatchdog.arm()` (`:267-270`) calls `faulthandler.dump_traceback_later(S, repeat=True, file=stream)`.
- It arms at `pytest_sessionstart` (tryfirst, `:276-278`) and on test events at most once per S/20 (`:272-284`). It re-arms after pytest's faulthandler plugin cancels in `pytest_exception_interact` (`:286-289`), at `pytest_sessionfinish` (tryfirst, `:291-295`) and at `pytest_unconfigure` (trylast, `:297-302`). It never cancels.
- The stream is opened once and never closed (`:335-340`), and is registered in `pytest_configure` (`:378-393`).
- The docstring (`:38-43`) relies on `Py_Finalize` to cancel the timer at a normal exit.

**pytest's own faulthandler plugin** (`_pytest/faulthandler.py`, in the venv):
- At configure it enables the fatal handler on a dup of stderr (`:33-45`).
- At unconfigure it disables the handler and closes the dup (`:48-55`). It re-enables the handler on stderr only if it was enabled before pytest started (`:56-59`).
- So under the gate (no `-X faulthandler`) a fatal exception after pytest's unconfigure prints nothing. An access violation before that point would have printed `Windows fatal exception: access violation` into the captured stderr.
- **`stderr=''` therefore places the crash after pytest's faulthandler unconfigure:** in the last unconfigure hooks, in `threading._shutdown`, or in interpreter finalization.

**CPython 3.12.13**, the venv's interpreter (`d:/ProbOS/.venv/pyvenv.cfg:4`), read from the 3.12 branch:
- `Modules/faulthandler.c`, `faulthandler_thread`: the watchdog is a raw OS thread with no thread state that never takes the GIL. On each timeout it calls `_Py_DumpTracebackThreads(thread.fd, thread.interp, NULL)` and loops `while (ok && thread.repeat)`.
  - `cancel_dump_traceback_later` releases `cancel_event` and waits on `running` until the watchdog finishes its current dump, then calls `Py_CLEAR(thread.file)`.
  - `_PyFaulthandler_Fini` cancels the timer.
  - On Windows, `faulthandler_exc_handler` is a vectored handler. It writes `Windows fatal exception: …` and the stacks, then returns `EXCEPTION_CONTINUE_SEARCH`.
- `Python/traceback.c`, `dump_traceback`: `_PyInterpreterFrame *frame = tstate->cframe->current_frame;`. It then walks `frame->previous`, reading each frame's code object and line table, for every thread in the interpreter's list. It takes no GIL and no HEAD lock.
- `Python/ceval.c`, `_PyEval_EvalFrameDefault`: declares `_PyCFrame cframe;` and `_PyInterpreterFrame entry_frame;` as C locals, with the comment `WARNING: Because the _PyCFrame lives on the C stack,`. It then sets `tstate->cframe = &cframe;` and `entry_frame.owner = FRAME_OWNED_BY_CSTACK;`.
  - **On 3.12, each time a thread enters Python from C** (a class call that runs a Python `__init__`, or `io.open` calling `PurePath.__fspath__`), `tstate->cframe` points into that thread's C stack. When the call returns, the slot is reused.
  - A dumper that read the pointer a moment earlier then follows stale memory.
- `Python/pylifecycle.c`, `Py_FinalizeEx`, in this order:
  1. `wait_for_thread_shutdown` (that is `threading._shutdown`);
  2. `_PyAtExit_Call`;
  3. `_PyThreadState_DeleteExcept`;
  4. `flush_std_files`;
  5. `_PyImport_FiniExternal`;
  6. `finalize_modules`;
  7. … `_PyImport_Fini`;
  8. `_PyFaulthandler_Fini`.

  So a timer that is never cancelled keeps dumping through atexit, the deletion of other thread states and module teardown.
- Upstream, on the same hazard: gh-128400 (a crash in `_Py_DumpTracebackThreads` reading another thread's frames) was found on the **free-threaded** build. There a maintainer wrote that "accessing other thread's stacks while they're running is likely to crash", and added: "It's not exactly thread-safe in the default build either, but it mostly works whereas in the free threading build it frequently crashes." Ours is the default (GIL) build, 3.12.13 MSC v.1944 AMD64. So upstream says the default build is not thread-safe here but rarely crashes, which fits a low rate; it does not say the default build crashes. Since 3.14 the docs say that with the GIL disabled "only the current thread is dumped … to prevent the risk of data races". The evidence for this mechanism is the C source above, not that issue: a `dump_traceback_later` watchdog never holds the GIL, so on the default build too every thread that runs Python during a dump is read without synchronisation.

**BF-1030 S1's inference** (`tests/test_ci_shard_pytest_plugin.py:615-622`, contract blind spot 8) was "a repeating no-GIL dump racing thread exit and finalization". S1 made the thread cancel the timer before it exits, so no dump overlaps its exit or finalization. To decide when to cancel, the thread polls the dump file every 50 ms with `Path(path).read_text(...)` (`:597-609`). Each poll enters Python from C several times: `Path(...)` runs a Python `__init__` through `type_call`, and `io.open` calls `__fspath__`. **It does so while the very dump it waits for is reading its stack.** The recurrence refutes S1's fix. It does not refute the wider class (a no-GIL dump of a thread that is running Python), and it is consistent with it.

### 1.2 Ranked causes

| Rank | Cause | For | Against |
|---|---|---|---|
| **H1** | The 1 s dump reads a thread that is entering or leaving Python. On 3.12 its `tstate->cframe` and its entry frame live on its C stack, and the dumper follows a stale pointer. | traceback.c reads `tstate->cframe->current_frame` without the GIL; ceval.c's WARNING; gh-128400's maintainer on the default build ("not exactly thread-safe … but it mostly works"). Both failing shapes had a thread running Python under dumps (S1: the polling thread, every poll; before S1: the main thread's atexit and teardown, and the thread's return). It is the only nested test in the file whose child runs Python while 1 s dumps fire. `stderr=''` fits. The rate is low because the window is microseconds in each 50 ms poll. | Not reproduced. |
| **H2** | The dump reads a thread state, or its data-stack chunk, while it is freed: at thread exit (`PyThreadState_Clear`, then `free_threadstate`) or in `_PyThreadState_DeleteExcept` during finalization. | It fits the pre-S1 shape, where the timer ran through the exit and all of finalization. | S1 cancels before the thread's exit on both paths (`:608`, after the break and after the deadline), and nothing re-arms after `pytest_unconfigure`. So H2 cannot explain the 2026-11-30 recurrence. |
| **H6** | A native extension loaded in the child crashes at finalization, with no dump involved. | It would also give empty stderr. | Only this node has a recorded `3221225477` among the nested-pytest tests. The census line for the other nested runs could not be re-read here (`flake-census.txt` is not in this worktree). |
| **H3** | `cancel_dump_traceback_later` is called from a non-main thread. | The comment says "The main thread should always hold the cancel_event lock". | PyThread locks have no owner on Windows, and `_PyFaulthandler_Fini` cancels again on every normal exit. Weak. |
| **H5** | The dump's file descriptor, or `sys.stderr` closed under the dump. | none | Excluded by reading. The watchdog writes with `_Py_write_noraise` to the stack file's own descriptor, and faulthandler holds a reference to that file until cancel. pytest's dup'd descriptor belongs only to `faulthandler.enable`, which pytest disables before it closes the descriptor (`_pytest/faulthandler.py:51-55`). |

## 2. Solution

**Build the repair now, from reading alone.** The test keeps its property: a process held open at exit by a leftover non-daemon thread is dumped while its main thread is in `threading._shutdown`. Its design changes so that, once the leftover thread is in its lock wait and the main thread is in `threading._shutdown`, no thread in the child runs Python while a dump can fire, and the child never finalizes with the 1 s timer armed. The milliseconds of pytest shutdown before that state stay exposed (residual exposure, below):

1. **The leftover thread blocks in one C call for the life of the process:** `threading.Event().wait()` with no timeout, which ends in one `lock.acquire()`. Its frames never change.
2. **The main thread blocks in `threading._shutdown`,** joining that thread, which is the #1419 shape. Its frames never change either.
3. **The parent (the outer test) polls the controller's stack file** until a dump holds both `_bf1030_held_open` and `_shutdown`. It checks that the child is still alive, which proves it is held open, then kills the child. The child never reaches `Py_FinalizeEx`, so H2 and H6 cannot occur in this test, and H1 has no running thread to meet once both threads are blocked.
4. **`PYTHONUNBUFFERED=1`** in the child guarantees that `1 passed` is in the stdout file before the kill, because pytest prints it before it returns.
5. **`run_pytest`'s environment and command move into `nested_env()` and `nested_command()`,** so the new launcher shares them (DRY), with no change in behaviour.

Once both threads are blocked, this removes every ranked cause for this test by construction, whichever one it was; the shutdown tail before that is the residual exposure below. The harness (section 3.1) can change the mechanism text and the follow-ups, not the repair.

**Residual exposure:** if the child's main thread takes more than 1 s after the `pytest_unconfigure` arm to reach `threading._shutdown`, a dump meets it running Python. That tail is milliseconds of pytest and `SystemExit` handling. Every other nested test in this file that arms the 1 s timer has the same exposure for its whole finalization (blind spot 1).

**Rejected heavier designs:**
- **Change the plugin** (cancel at sessionfinish, cancel in an `atexit` hook, or dump from a Python thread through `sys._current_frames()`). It would change production CI on an always-full path. In CI the timer only fires after 600 s of silence (`ci.yml:78-87`, no stall option), when the process is already hung, and a GIL-holding dumper cannot dump a hang that holds the GIL. The issue does not need it.
- **Mark the test `process_timing`.** The failure is a native data race, not a wall-clock bound. A serial pass lowers the load but leaves the race.
- **Dump only while the test body runs.** That deletes the property: the dump during shutdown.
- **Keep S1's self-cancelling thread.** It recurred.
- **Rerun on `0xC0000005`.** No blanket rerun (#1967 Fix item 6).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
**The batch F5 + S3, in this order, one worktree, sequential** (`orchestrator.agent.md`, Batched execution: "Process them sequentially"; no second Builder in a scratch worktree):

| Commit | Who | Record hunks it carries | Record after it |
|---|---|---|---|
| C1 F5 Part A | Builder | F-3, F-4 (nl_memory entries to A/fixed), F-5 (the whole watch block, final text) | valid; 21 entries, 25 pairs |
| C2 F5 Part B | Orchestrator | `--write` over five manifests; B-1, B-2 (counts), B-3 (shutdown entry: `issue` 1967, class R mechanism), B-4 (issue1419 `[after]`: `issue` 1820) | valid; 23 entries, 29 or 27 pairs; no open entry without an issue |
| C3 S3 | Builder | R-3 (check only, no edit), R-4 (shutdown entry to A/fixed, S3's mechanism) | valid; counts unchanged from C2 |

Each commit's Diff Reviewer pass sees a valid, canonical record. If r2 has not ended when C1 is committed, the S3 Builder may start R-0, R-1, R-2, P-1 and the campaign on C1, leaves the record untouched, and applies R-3 and R-4 after the orchestrator commits C2 with explicit paths (the record and `tests/test_bf1030_flake_record.py` only).

| Step | Who | What |
|---|---|---|
| 0 | Orchestrator, any time before step 6, with no gate wrapper alive | The harness (section 3.1), outside the repository, against a scratch worktree of main. Run the arms in order: `amplify`, `control`, `test`, `held`. Post the summary JSON on #1967. It can run while the Builders work. |
| 1 | Builder | On C2: apply R-0, R-1 and R-2. Check R-3's precondition (skip expected) and apply R-4 (section 5). Apply P-1 and regenerate the AD ledger pair. Run the focused command (section 6). |
| 2 | Builder | The mutation campaign (section 7). Record the sha256 of `tests/test_ci_shard_pytest_plugin.py` and `scripts/_ci_shard_pytest_plugin.py` first. This is the campaign of record. |
| 3 | Builder | Commit C3 with explicit paths: `BF-1030 S3: the shutdown-dump test holds its process open and ends it after the dump (Refs #1967)`. |
| 4 | Orchestrator | The consolidated focused check (section 6), then the Diff Reviewer (section 10) on C3. |
| 5 | Orchestrator | The batch's broad gate, once, after main is merged in: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1008-f5-bf-1030-s3 --receipt logs/gates/bf-1008-f5-bf-1030-s3.receipt.json`. Then push one PR for the batch, `Refs #1905` and `Refs #1967`. |
| 6 | Orchestrator | **Merge condition: the `held` arm's result.** Any non-`ok` held run is a hard stop for the Architect before the PR merges. If no quiet window comes within 24 h of step 4, merge without it and run it after the merge; a non-`ok` result then reopens #1967 under the watch. After the merge, note the merge commit M on #1967 as the new window's start (section 9). |

### 3.1 The evidence harness (the orchestrator runs it; it is not committed)

Create `files\bf1030_s3_harness.py` with the text below, using the editor and not PowerShell. Make a scratch worktree of main, for example `git worktree add D:/ProbOS-worktrees/r1967-scratch main`. Run:

```
d:/ProbOS/.venv/Scripts/python.exe -I files/bf1030_s3_harness.py --repo D:/ProbOS-worktrees/r1967-scratch --out D:/ProbOS-worktrees/r1967-out
```

`--out` must not exist yet. **Priority:** start the harness at BelowNormal so it cannot starve another lane's gate, and set the class at creation, not after (for example `cmd /c start "" /belownormal /b /wait <the command above>`): on Windows a process created without a priority flag by a BelowNormal or Idle parent takes the parent's class, so the load and every child are BelowNormal; a class set on the harness after it has spawned leaves the spawned ones at Normal. The race needs only that the harness's own processes oversubscribe the CPU among themselves, which one shared class preserves. Normal-priority work on the host preempts the whole tree, so an arm runs fewer iterations per minute and may meet its 60-minute cap: report the counts actually run, and compute every bound from them. Stop the harness if a gate wrapper appears. **Load:** one pure-spin Python process per logical CPU, at the harness's own priority, for the whole run, plus 4 concurrent children. That oversubscribes the CPU, as the gate's 16 workers do. **Defaults:** amplify and control 30 processes of 20 s each; test 600 runs; held 300 runs; stop an arm after 3 access violations or 60 minutes. **Expected wall time** is about 30 to 45 minutes: amplify and control about 3 min each, test 15 to 25 min, held 5 to 10 min. It leaves no process behind: the load and every child are held `Popen` handles, killed in `finally`, and the spin processes also end at their own deadline.

```python
"""BF-1030 S3 (#1967) evidence harness for the CI-shard shutdown-dump access violation.

Run outside the repository, against a scratch worktree of the tree under test, with no gate running:
    d:/ProbOS/.venv/Scripts/python.exe -I files/bf1030_s3_harness.py --repo <scratch worktree> --out <new dir>

Arms (in this order by default):
  amplify  H1 probe: a 1 ms repeating dump against a thread that re-reads a file through pathlib (C -> Python).
  control  the same dump against a thread that calls only C functions (time.sleep(0)); H1 predicts no crash.
  test     the base test's nested command, unchanged (tests/test_ci_shard_pytest_plugin.py:597-643), with
           -X faulthandler: pytest re-enables the fatal handler on stderr at unconfigure, so a crash after it
           prints "Windows fatal exception" and the stacks ("Current thread" marks a Python thread that faulted).
  held     the S3 repair's shape: the thread blocks forever; the harness ends the child once a dump shows it held.
Writes <out>/<arm>.jsonl (one line per run), <out>/<arm>-<run>.txt for every run that is not ok, <out>/summary.json.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any, Callable

ACCESS_VIOLATION_CODES = {0xC0000005, 0xC0000005 - 2**32}
NO_DURATIONS = {"schema_version": 1, "files": {}}
SCHEDULER_CONFTEST = (  # tests/test_ci_shard_pytest_plugin.py:81-87
    "import pytest\n\n\n"
    "@pytest.hookimpl(optionalhook=True)\n"
    "def pytest_xdist_make_scheduler(config, log):\n"
    "    from tests.fixtures.duration_scheduler import make_duration_scheduler\n\n"
    "    return make_duration_scheduler(config, log)\n"
)
LEFTOVER_THREAD = (  # tests/test_ci_shard_pytest_plugin.py:597-609 at blob 9a175910
    "def _bf1030_waits_for_its_dump(path, cap):\n"
    "    deadline = time.monotonic() + cap\n"
    "    while time.monotonic() < deadline:\n"
    "        try:\n"
    "            text = Path(path).read_text(encoding='utf-8', errors='replace')\n"
    "        except OSError:\n"
    "            text = ''\n"
    "        if '_shutdown' in text and '_bf1030_waits_for_its_dump' in text:\n"
    "            break\n"
    "        time.sleep(0.05)\n"
    "    faulthandler.cancel_dump_traceback_later()\n\n\n"
)
HELD_THREAD = "def _bf1030_held_open():\n    threading.Event().wait()\n\n\n"
AMPLIFY = r'''
import faulthandler, os, sys, threading, time
from pathlib import Path

target, seconds, mode = Path(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
target.write_text("_shutdown _bf1030_waits_for_its_dump\n" * 40, encoding="utf-8")
sink = open(os.devnull, "w", encoding="utf-8")
stop = time.monotonic() + seconds


def poll():
    while time.monotonic() < stop:
        if mode == "files":
            text = Path(str(target)).read_text(encoding="utf-8", errors="replace")
            _ = "_shutdown" in text
        else:
            time.sleep(0)


worker = threading.Thread(target=poll)
worker.start()
faulthandler.dump_traceback_later(0.001, repeat=True, file=sink)
worker.join()
faulthandler.cancel_dump_traceback_later()
print("survived")
'''
BUSY = "import time\nend = time.monotonic() + {seconds}\nwhile time.monotonic() < end:\n    pass\n"


def child_env(repo: Path) -> dict[str, str]:
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_CURRENT_TEST", "PROBOS_GATE_COLLECTION_DIR"}
        and not name.startswith("PYTEST_XDIST")
    }
    env["PYTHONPATH"] = str(repo)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    return env


def make_tree(root: Path, suite_source: str) -> Path:
    root.mkdir(parents=True)
    (root / "pytest.ini").write_text("[pytest]\naddopts =\n", encoding="utf-8")
    (root / "conftest.py").write_text(SCHEDULER_CONFTEST, encoding="utf-8")
    (root / "durations.json").write_text(json.dumps(NO_DURATIONS), encoding="utf-8")
    (root / "suite").mkdir()
    (root / "suite" / "test_leaves_a_thread.py").write_text(suite_source, encoding="utf-8")
    return root


def pytest_command(python: str, run_root: Path) -> list[str]:
    return [
        python, "-X", "faulthandler", "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:randomly",
        "suite", "-q", "-n", "0", "-p", "scripts._ci_shard_pytest_plugin",
        "--probos-shard-index=1", "--probos-shard-count=1",
        f"--probos-shard-evidence-dir={run_root / 'evidence'}", "--probos-shard-durations=durations.json",
        f"--probos-shard-stack-dir={run_root / 'stacks'}", "--probos-shard-stall-seconds=1",
    ]


def as_text(data: Any) -> str:
    if data is None:
        return ""
    return data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def fault_reading(stderr: str) -> str:
    if "Windows fatal exception" not in stderr and "Fatal Python error" not in stderr:
        return "no-fault-text"
    return "python-thread-faulted" if "Current thread" in stderr else "non-python-thread-faulted"


def outcome_of(code: int | None, ok: bool) -> str:
    if code is None:
        return "timeout"
    if code in ACCESS_VIOLATION_CODES:
        return "access-violation"
    return "ok" if ok else "other"


def finished_run(run_root: Path, record: dict[str, Any]) -> dict[str, Any]:
    if record["outcome"] == "ok":
        shutil.rmtree(run_root, ignore_errors=True)
    return record


def amplify_runner(python: str, work: Path, seconds: float, mode: str) -> Callable[[int], dict[str, Any]]:
    script = work / "amplify.py"

    def run(index: int) -> dict[str, Any]:
        run_root = work / f"{mode}-{index}"
        run_root.mkdir()
        started = time.monotonic()
        try:
            done = subprocess.run(
                [python, "-I", "-X", "faulthandler", str(script), str(run_root / "target.txt"), str(seconds), mode],
                capture_output=True, timeout=seconds + 120,
            )
            code, out, err = done.returncode, as_text(done.stdout), as_text(done.stderr)
        except subprocess.TimeoutExpired as exc:
            code, out, err = None, as_text(exc.stdout), as_text(exc.stderr)
        record = {
            "code": code, "outcome": outcome_of(code, code == 0 and "survived" in out), "fault": fault_reading(err),
            "seconds": round(time.monotonic() - started, 2), "stdout": out, "stderr": err,
        }
        return finished_run(run_root, record)

    return run


def test_runner(python: str, repo: Path, work: Path) -> Callable[[int], dict[str, Any]]:
    env = child_env(repo)

    def run(index: int) -> dict[str, Any]:
        run_root = work / f"test-{index}"
        stack_file = run_root / "stacks" / "faulthandler-controller.txt"
        suite = (
            "import faulthandler\nimport threading\nimport time\nfrom pathlib import Path\n\n\n" + LEFTOVER_THREAD
            + "def test_leaves_a_non_daemon_thread_behind():\n"
            f"    threading.Thread(target=_bf1030_waits_for_its_dump, args=({str(stack_file)!r}, 30), daemon=False).start()\n"
        )
        tree = make_tree(run_root / "tree", suite)
        started = time.monotonic()
        try:
            done = subprocess.run(pytest_command(python, run_root), cwd=tree, env=env, capture_output=True, timeout=180)
            code, out, err = done.returncode, as_text(done.stdout), as_text(done.stderr)
        except subprocess.TimeoutExpired as exc:
            code, out, err = None, as_text(exc.stdout), as_text(exc.stderr)
        record = {
            "code": code, "outcome": outcome_of(code, code == 0 and "1 passed" in out), "fault": fault_reading(err),
            "seconds": round(time.monotonic() - started, 2), "stdout": out, "stderr": err,
            "stack": read(stack_file)[-20000:],
        }
        return finished_run(run_root, record)

    return run


def held_runner(python: str, repo: Path, work: Path) -> Callable[[int], dict[str, Any]]:
    env = child_env(repo)
    env["PYTHONUNBUFFERED"] = "1"

    def run(index: int) -> dict[str, Any]:
        run_root = work / f"held-{index}"
        stack_file = run_root / "stacks" / "faulthandler-controller.txt"
        suite = (
            "import threading\n\n\n" + HELD_THREAD + "def test_leaves_a_non_daemon_thread_behind():\n"
            "    threading.Thread(target=_bf1030_held_open, daemon=False).start()\n"
        )
        tree = make_tree(run_root / "tree", suite)
        started = time.monotonic()
        text = ""
        with (run_root / "stdout.txt").open("wb") as out_file, (run_root / "stderr.txt").open("wb") as err_file:
            proc = subprocess.Popen(pytest_command(python, run_root), cwd=tree, env=env, stdout=out_file, stderr=err_file)
            try:
                deadline = time.monotonic() + 60
                while time.monotonic() < deadline:
                    text = read(stack_file)
                    if ("_bf1030_held_open" in text and "_shutdown" in text) or proc.poll() is not None:
                        break
                    time.sleep(0.05)
                ended = proc.poll()
            finally:
                proc.kill()
                proc.wait(timeout=60)
        out, err = read(run_root / "stdout.txt"), read(run_root / "stderr.txt")
        seen = "_bf1030_held_open" in text and "_shutdown" in text
        if ended is not None:
            outcome = "access-violation" if ended in ACCESS_VIOLATION_CODES else "ended"
        elif not seen:
            outcome = "no-dump"
        else:
            outcome = "ok" if "1 passed" in out else "other"
        record = {
            "code": ended, "outcome": outcome, "fault": fault_reading(err),
            "seconds": round(time.monotonic() - started, 2), "stdout": out, "stderr": err, "stack": text[-20000:],
        }
        return finished_run(run_root, record)

    return run


def run_arm(
    arm: str, runner: Callable[[int], dict[str, Any]], count: int, parallel: int, stop_after: int, seconds: float,
    out: Path,
) -> dict[str, Any]:
    counts: dict[str, int] = {}
    faults: dict[str, int] = {}
    crashes = submitted = finished = 0
    deadline = time.monotonic() + seconds
    with (out / f"{arm}.jsonl").open("w", encoding="utf-8") as lines, ThreadPoolExecutor(max_workers=parallel) as pool:
        pending: dict[Any, int] = {}
        while True:
            while submitted < count and len(pending) < parallel and crashes < stop_after and time.monotonic() < deadline:
                pending[pool.submit(runner, submitted)] = submitted
                submitted += 1
            if not pending:
                break
            done, _ = wait(list(pending), return_when=FIRST_COMPLETED)
            for future in done:
                index = pending.pop(future)
                try:
                    record = future.result()
                except Exception as exc:  # a harness fault is reported, never counted as a crash
                    record = {"code": None, "outcome": "harness-error", "fault": "", "stderr": repr(exc)}
                finished += 1
                outcome = record["outcome"]
                counts[outcome] = counts.get(outcome, 0) + 1
                if record.get("fault"):
                    faults[record["fault"]] = faults.get(record["fault"], 0) + 1
                if outcome == "access-violation":
                    crashes += 1
                brief = {key: value for key, value in record.items() if key not in {"stdout", "stderr", "stack"}}
                lines.write(json.dumps({"arm": arm, "run": index, **brief}) + "\n")
                lines.flush()
                if outcome != "ok":
                    (out / f"{arm}-{index}.txt").write_text(
                        f"outcome {outcome} code {record.get('code')}\n--- stdout\n{record.get('stdout', '')}\n"
                        f"--- stderr\n{record.get('stderr', '')}\n--- stack file (tail)\n{record.get('stack', '')}\n",
                        encoding="utf-8",
                    )
                    print(f"{arm} run {index}: {outcome} code {record.get('code')}", flush=True)
                elif finished % 50 == 0:
                    print(f"{arm}: {finished} runs, {counts}", flush=True)
    violations = counts.get("access-violation", 0)
    return {
        "runs": finished,
        "outcomes": counts,
        "faults": faults,
        "stopped_early": finished < count,
        "bound": f"rate < {3 / finished:.4f} per run (rule of three)" if finished and not violations else "",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--arms", default="amplify,control,test,held")
    parser.add_argument("--amplify-runs", type=int, default=30)
    parser.add_argument("--amplify-seconds", type=float, default=20.0)
    parser.add_argument("--test-runs", type=int, default=600)
    parser.add_argument("--held-runs", type=int, default=300)
    parser.add_argument("--parallel", type=int, default=4)
    parser.add_argument("--load", type=int, default=os.cpu_count() or 4)
    parser.add_argument("--stop-after", type=int, default=3)
    parser.add_argument("--arm-minutes", type=float, default=60.0)
    args = parser.parse_args(argv)
    repo = args.repo.resolve()
    if not (repo / "scripts" / "_ci_shard_pytest_plugin.py").is_file():
        parser.error(f"{repo} has no scripts/_ci_shard_pytest_plugin.py")
    args.out.mkdir(parents=True, exist_ok=False)
    work = args.out / "work"
    work.mkdir()
    (work / "amplify.py").write_text(AMPLIFY, encoding="utf-8")
    version = subprocess.run([args.python, "-c", "import sys; print(sys.version)"], capture_output=True, text=True).stdout.strip()
    runners = {
        "amplify": (amplify_runner(args.python, work, args.amplify_seconds, "files"), args.amplify_runs),
        "control": (amplify_runner(args.python, work, args.amplify_seconds, "sleep"), args.amplify_runs),
        "test": (test_runner(args.python, repo, work), args.test_runs),
        "held": (held_runner(args.python, repo, work), args.held_runs),
    }
    arms = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
    unknown = [arm for arm in arms if arm not in runners]
    if unknown:
        parser.error(f"unknown arms: {unknown}")
    print(f"python {version}; load {args.load}; parallel {args.parallel}; arms {arms}", flush=True)
    busy = BUSY.format(seconds=args.arm_minutes * 60 * len(arms) + 600)
    load = [
        subprocess.Popen([args.python, "-I", "-c", busy], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(args.load)
    ]
    summary: dict[str, Any] = {"python": version, "load": args.load, "parallel": args.parallel, "arms": {}}
    try:
        for arm in arms:
            runner, count = runners[arm]
            summary["arms"][arm] = run_arm(arm, runner, count, args.parallel, args.stop_after, args.arm_minutes * 60, args.out)
    finally:
        for proc in load:
            proc.kill()
        for proc in load:
            proc.wait()
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**The observed rate:**
- The base test shape (S1) and its predecessor failed 2 times: bf-1008-b (2026-11-29) and ad-1378-s0 run 1 (2026-11-30).
- The test has existed since `8823e15e` (2026-11-18). **Measured by the orchestrator** (`logs/architect/inputs/scan-rate.txt`, every canonical full-suite manifest in all worktrees' `logs/gates` since 2026-11-18): 29 runs survive (14 on 11-28, 9 on 11-29, 6 on 11-30; 19 green, 10 red), 1 of them failing this node (ad-1378-s0, 13:00:36Z). The bf-1008-b failure's manifest was swept, so about 2 failures in at least 30 runs: about 7% per gate (wide interval, roughly 1 to 22%).
- HXI run 3 (green, 2026-11-30 15:01Z) passed the node on tree 88eed8f3, so F5's Part B creates its entry (section 9).

**What N = 600 means:**
- If the harness met even a tenth of the gate's rate (0.7% per run), the chance of no crash in 600 runs is about 1.5%.
- So 0 in 600 bounds the harness's per-run rate below 0.5% (rule of three). That says the harness does not reproduce the gate's conditions, not that the cause is absent.
- 300 clean `held` runs bound the repair shape's rate under this load below 1%.

**What each outcome changes:**

| Outcome | Reading | Change to this prompt |
|---|---|---|
| `amplify` has access violations, `control` has none | H1 is demonstrated on 3.12.13: a no-GIL dump against a thread entering or leaving Python crashes it | The mechanism text (R-4, the test docstring and the #1967 comment) says "reproduced in amplification", not "inferred". The repair is unchanged. |
| `amplify` none in 30 x 20 s (about 600,000 dumps) | H1 is not reachable at this scale on this host | Keep "inferred". The Architect re-ranks H2/H6 on #1967. The repair is unchanged: it removes those too. |
| `control` has access violations | Any dump against any running thread can crash, even with a stable depth | The `held` arm decides. Its threads run no Python at all. |
| `test` access violation, `non-python-thread-faulted` | The watchdog faulted (H1/H2) | Confirms. The repair is unchanged. |
| `test` access violation, `python-thread-faulted` | A Python thread faulted. Read its frames: finalization (H6), or the polling thread itself | The Architect reads the stack. The repair is unchanged (no finalization, no polling). File a finding on #1967 if it names an extension or the plugin. |
| `test` access violation, `no-fault-text` | The crash bypassed the vectored handler or came after `_PyFaulthandler_Fini`, when the timer is already cancelled: not the dump race | The repair is unchanged (no finalization in this test). Finding on #1967: every other nested test still finalizes. |
| `test` 0 in 600 | Not reproduced | Nothing changes. Mechanism stays "inferred". |
| `held` any run not `ok` | The repair's shape is not clean | **Hard stop for the Architect before merge.** |

## 4. Builder: may and may not

**May:**
- wrap lines, and reword comments and the docstring, keeping every fact they state and every asserted string;
- reorder the helpers within the R-2 block;
- regenerate the AD ledger pair with `scripts/gen_ad_ledger.py` after P-1.

**May not:**
- edit `scripts/_ci_shard_pytest_plugin.py` or any file under `scripts/` (the campaign's mutants are reverted and never committed);
- change the node id of the rewritten test, its stall option (`--probos-shard-stall-seconds=1`), or `PYTHONUNBUFFERED`;
- add a rerun, a `process_timing` mark, a `skip` or an `xfail`;
- hand-add a flake-record entry, or an evidence pair whose passed side is a red run (section 9);
- touch the record's `entries` counts, its `watch` block, any entry but the shutdown-dump test's, or `tests/test_bf1030_flake_record.py`;
- stage with `git add -A`.

A SEARCH that does not match exactly once is a hard stop: report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: the test (`tests/test_ci_shard_pytest_plugin.py`)

**R-0** (`tests/test_ci_shard_pytest_plugin.py`): `time` for the parent's poll (Absence A1).

SEARCH:
```python
import shutil
import subprocess
import sys
from pathlib import Path
```
REPLACE:
```python
import shutil
import subprocess
import sys
import time
from pathlib import Path
```

**R-1** (`tests/test_ci_shard_pytest_plugin.py`): the nested environment and command, shared (`:115-136`).

SEARCH:
```python
def run_pytest(
    tree: Path, *args: str, cwd: Path | None = None, timeout: float = 180
) -> subprocess.CompletedProcess[str]:
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_CURRENT_TEST", "PROBOS_GATE_COLLECTION_DIR"}
        and not name.startswith("PYTEST_XDIST")
    }
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO_ROOT), os.environ.get("PYTHONPATH")]))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:randomly", *args],
        cwd=cwd or tree,
        env=env,
```
REPLACE:
```python
def nested_env() -> dict[str, str]:
    """A nested pytest's environment: this process's, without the outer run's pytest and gate variables."""
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_CURRENT_TEST", "PROBOS_GATE_COLLECTION_DIR"}
        and not name.startswith("PYTEST_XDIST")
    }
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO_ROOT), os.environ.get("PYTHONPATH")]))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUTF8"] = "1"
    return env


def nested_command(*args: str) -> list[str]:
    return [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:randomly", *args]


def run_pytest(
    tree: Path, *args: str, cwd: Path | None = None, timeout: float = 180
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        nested_command(*args),
        cwd=cwd or tree,
        env=nested_env(),
```

**R-2** (`tests/test_ci_shard_pytest_plugin.py`): the held-open thread and the rewritten test (`:594-644`).

SEARCH:
```python
# BF-1030 (#1967): the shutdown test's leftover thread. It waits until the controller's stack file holds a dump of
# this function taken while the main thread is in threading._shutdown (at most ``cap`` seconds), then cancels the
# process's dump timer before it returns, so no dump runs while it exits or while the interpreter finalizes.
LEFTOVER_THREAD = (
    "def _bf1030_waits_for_its_dump(path, cap):\n"
    "    deadline = time.monotonic() + cap\n"
    "    while time.monotonic() < deadline:\n"
    "        try:\n"
    "            text = Path(path).read_text(encoding='utf-8', errors='replace')\n"
    "        except OSError:\n"
    "            text = ''\n"
    "        if '_shutdown' in text and '_bf1030_waits_for_its_dump' in text:\n"
    "            break\n"
    "        time.sleep(0.05)\n"
    "    faulthandler.cancel_dump_traceback_later()\n\n\n"
)


def test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown(tmp_path: Path) -> None:
    """The #1419 shape: interpreter shutdown joins a non-daemon thread after every pytest hook ran.

    BF-1030 (#1967): the leftover thread no longer blocks for a fixed 4 s. Observed: bf-1008-b's gate (2026-11-29) saw
    the nested process end 0xC0000005 after "1 passed". Inferred, not reproduced: the plugin's 1 s repeating dump timer
    kept running while the thread exited and the interpreter finalized, and faulthandler's watchdog reads every
    thread's frames without the GIL. The thread now waits for the dump it exists to be seen in, then cancels the timer
    itself; ``cancel_dump_traceback_later`` joins the watchdog after its current dump, so no dump is left running. A
    plugin that stopped dumping before shutdown still fails here: the thread waits out its 30 s and no dump shows
    ``threading._shutdown``. When an earlier dump holds the waiting thread's frame, the ``_shutdown`` assertion fails;
    otherwise (an empty dump file, or a dump taken before that thread started) the thread-frame assertion fails first.
    """
    stacks = tmp_path / "stacks"
    stack_file = stacks / "faulthandler-controller.txt"
    files = {
        "suite/test_leaves_a_thread.py": (
            "import faulthandler\nimport threading\nimport time\nfrom pathlib import Path\n\n\n" + LEFTOVER_THREAD
            + "def test_leaves_a_non_daemon_thread_behind():\n"
            f"    threading.Thread(target=_bf1030_waits_for_its_dump, args=({str(stack_file)!r}, 30), daemon=False).start()\n"
        ),
    }
    tree = make_tree(tmp_path / "tree", files, durations=NO_DURATIONS)

    result = run_pytest(
        tree, "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
        f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
    )  # fmt: skip

    text = stack_texts(stacks)["faulthandler-controller.txt"]
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"\b1 passed\b", result.stdout)
    assert "_bf1030_waits_for_its_dump" in text
    assert "_shutdown" in text  # the main thread is in threading._shutdown, after pytest returned
```
REPLACE:
```python
# BF-1030 S3 (#1967): the shutdown test's leftover thread blocks in one lock acquire for the life of the process, so
# its frames never change while faulthandler's watchdog reads them without the GIL; the test ends the process once a
# dump shows it held, so the process never finalizes with the 1 s timer armed.
HELD_OPEN_THREAD = "def _bf1030_held_open():\n    threading.Event().wait()\n\n\n"
HELD_OPEN_CAP_SECONDS = 60.0


def _wait_for_text(path: Path, needles: tuple[str, ...], cap: float, proc: subprocess.Popen[bytes]) -> str:
    """Read ``path`` until it holds every needle, ``proc`` ends or ``cap`` seconds pass; return the last text read."""
    deadline = time.monotonic() + cap
    text = ""
    while time.monotonic() < deadline:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        if all(needle in text for needle in needles) or proc.poll() is not None:
            break
        time.sleep(0.05)
    return text


def test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown(tmp_path: Path) -> None:
    """The #1419 shape: interpreter shutdown joins a non-daemon thread after every pytest hook ran.

    BF-1030 S3 (#1967): the nested process ended 0xC0000005 after "1 passed", with empty stderr, twice: bf-1008-b
    (2026-11-29, a thread that slept out 4 s) and ad-1378-s0 (2026-11-30, BF-1030 S1's thread that polled the dump
    file and then cancelled the timer). Reproduced in amplification, not in this test: on CPython 3.12.13 (MSC v.1944,
    64 bit; 2026-11-30) a 1 ms repeating dump against a thread that re-reads a file through pathlib crashed 6 of 6 runs
    with an access violation in a non-Python thread, the same dump against a thread that calls only C functions crashed
    0 of 30, and this test's own command crashed 0 of 600. Faulthandler's watchdog reads every thread's frames
    without the GIL (Python/traceback.c), and on CPython 3.12 a thread's _PyCFrame lives on its C stack
    (Python/ceval.c), so a dump that meets a thread entering or leaving Python, or a finalizing interpreter, can follow
    a stale pointer. Both shapes had a thread running Python under the 1 s dumps. Here, once the leftover thread waits
    in one lock acquire and the main thread in threading._shutdown, no thread runs Python, and the test ends the
    process once a dump shows it held, so it never finalizes with the timer armed. Before that, the main thread runs
    milliseconds of pytest's shutdown under the armed timer; a dump meets it only if it runs more than 1 s past the
    plugin's last arm. A plugin that stopped dumping before shutdown still fails: no dump shows the held thread within
    the cap.
    """
    stacks = tmp_path / "stacks"
    stack_file = stacks / "faulthandler-controller.txt"
    files = {
        "suite/test_leaves_a_thread.py": (
            "import threading\n\n\n" + HELD_OPEN_THREAD
            + "def test_leaves_a_non_daemon_thread_behind():\n"
            "    threading.Thread(target=_bf1030_held_open, daemon=False).start()\n"
        ),
    }
    tree = make_tree(tmp_path / "tree", files, durations=NO_DURATIONS)
    env = nested_env()
    env["PYTHONUNBUFFERED"] = "1"  # "1 passed" is in the file before the process is ended
    stdout_path, stderr_path = tmp_path / "stdout.txt", tmp_path / "stderr.txt"

    with stdout_path.open("wb") as stdout_file, stderr_path.open("wb") as stderr_file:
        proc = subprocess.Popen(
            nested_command(
                "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
                f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
            ),
            cwd=tree, env=env, stdout=stdout_file, stderr=stderr_file,
        )  # fmt: skip
        try:
            text = _wait_for_text(stack_file, ("_bf1030_held_open", "_shutdown"), HELD_OPEN_CAP_SECONDS, proc)
            ended = proc.poll()
        finally:
            proc.kill()  # the process is held open by design; a process that already ended is left as it is
            proc.wait(timeout=60)
    output = stdout_path.read_text(encoding="utf-8", errors="replace")
    errors = stderr_path.read_text(encoding="utf-8", errors="replace")

    assert ended is None, f"the process ended ({ended}) before a dump showed it held open\n{output}{errors}"
    assert re.search(r"\b1 passed\b", output), output + errors
    assert "_bf1030_held_open" in text, text
    assert "_shutdown" in text, text  # the main thread is in threading._shutdown, after pytest returned
```

Notes for the Builder:
- `Popen.kill` on Windows returns without error if the process has already ended. CPython's `terminate` catches the `PermissionError` from `TerminateProcess` and reads the exit code.
- On Linux (CI) `kill` sends SIGKILL.
- The assertion order is deliberate: S3-M2 and S3-M3 fail at the first assertion, S3-M1 at the third.

### Section 2: the flake record (`docs/development/gate-flake-record.json`)

Both hunks apply to the record as F5's C2 leaves it. Keep the writer's format: `json.dumps(record, indent=2, ensure_ascii=False) + "\n"` (`tests/test_bf1030_flake_record.py:342`).

**R-3** (`docs/development/gate-flake-record.json`): **a precondition check, no edit.** The watch block's final text after the reopen is landed by F5's F-5 in C1 (decision B, 2026-11-30); the text is written out once, there. Check that the record's `watch` block is byte-identical to F-5's REPLACE in `prompts/bf-1008-f5-recall-text-and-record.md` (`"after_commit": null` and the rule that ends `... (#1967 comment 7283117746)."`). If it is, skip R-3 and say so in the build report. Any other text (including the pre-reopen block with `53fb5cfd...`) is a hard stop for the Architect.

**R-4** (`docs/development/gate-flake-record.json`): the CI-shard entry, **unconditional**. F5's Part B created it with `--write` (class R, open, `issue: null`, the placeholder mechanism) and hand-set `issue` 1967 and its class R mechanism (F5's B-3) in C2. S3 flips it to class A, fixed, and rewrites the mechanism. Leave `nodeid` and `evidence` unchanged. If the SEARCH does not occur exactly once, hard stop.

SEARCH (F5's B-3 REPLACE, byte for byte):
```json
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1967,
      "mechanism": "The nested pytest ended 0xC0000005 (assert 3221225477 == 0) after \"1 passed\" with empty stderr: bf-1008-b (2026-11-29, before BF-1030 S1) and ad-1378-s0 run 1 (2026-11-30, 12 workers, on S1's shape, unchanged since 53fb5cfd), which reopened #1967. Suspected, not reproduced: faulthandler's dump_traceback_later watchdog reads every thread's frames without the GIL, so a 1 s dump that meets a thread running Python can follow a stale frame pointer. BF-1030 S3 owns the repair.",
```
REPLACE:
```json
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "BF-1030 S3"
      ],
      "issue": 1967,
      "mechanism": "The nested pytest ended 0xC0000005 after \"1 passed\" with empty stderr (bf-1008-b 2026-11-29; ad-1378-s0 2026-11-30, on BF-1030 S1's shape). Reproduced in amplification, not in this test (CPython 3.12.13 (main, Mar 3 2026, 15:01:35) [MSC v.1944 64 bit (AMD64)], 2026-11-30): a 1 ms repeating faulthandler dump against a thread that re-reads a file through pathlib crashed 6 of 6 runs with an access violation in a non-Python thread, the same dump against a thread that calls only C functions crashed 0 of 30, and this test's own nested command crashed 0 of 600. Faulthandler's dump_traceback_later watchdog reads every thread's frames without the GIL, and on CPython 3.12 a thread's _PyCFrame lives on its C stack, so a 1 s dump that met a thread running Python (S1's polling thread; before S1, the thread's exit and finalization) could follow a stale pointer. BF-1030 S3 holds the process open with a thread blocked in one lock wait and ends it once a dump shows threading._shutdown: once that thread is in its lock wait and the main thread in threading._shutdown, no thread runs Python during a dump, and the process never finalizes with the timer armed. Before that, the main thread runs milliseconds of pytest shutdown under the armed 1 s timer; a dump meets it only if it runs more than 1 s past the plugin's last arm.",
```

Amended 2026-11-30 about 21:40Z by the orchestrator after the harness run of 20:33-20:44Z (amplify 6 of 6 access violations, control 0 of 30, test 0 of 600, held 300 of 300; CPython 3.12.13 (main, Mar 3 2026, 15:01:35) [MSC v.1944 64 bit (AMD64)]; posted on #1967, comment 7291451795): per the outcome table of section 3.1 (first row), R-2's docstring, R-4's REPLACE and P-1 now carry the harness line instead of "Inferred, not reproduced". The test's own crash is still not reproduced (row `test` 0 in 600), and the repair is unchanged.

### Section 3: tracking (`PROGRESS.md`)

**P-1** (`PROGRESS.md`):

SEARCH:
```markdown
  - The shutdown-dump test's leftover thread waits for its dump, then cancels the dump timer itself, so no dump runs through interpreter shutdown: the 2026-11-29 failure was an access violation.
```
REPLACE:
```markdown
  - The shutdown-dump test's leftover thread waits for its dump, then cancels the dump timer itself, so no dump runs through interpreter shutdown: the 2026-11-29 failure was an access violation.
  - S3 (#1967 reopened 2026-11-30: the same access violation recurred on S1's shape). The thread now blocks in one lock wait for the life of the process, and the test ends the process once a dump shows it held in `threading._shutdown`. So once both threads are blocked, no thread runs Python while faulthandler's no-GIL watchdog reads stacks, and the process never finalizes with the 1 s timer armed; the milliseconds of pytest shutdown before that still run under the armed timer. The mechanism is reproduced in amplification (CPython 3.12.13: a 1 ms dump against a thread that re-reads a file crashed 6 of 6 runs, against a thread that calls only C functions 0 of 30), not in the test itself (0 of 600). The record's entry for the test is class A, fixed. The watch window restarts at S3's merge commit.
```

P-1's SEARCH is in the BF-1030 block (`PROGRESS.md:14` at `3cd50956`); F5's P-1 inserts its own block after the S1b2 bullet (`:6`), above it. Neither REPLACE contains the other's SEARCH text, so after F5's C1 this SEARCH still occurs once, a few lines lower. Tracker order: F5 (C1), then S3 (C3).

**AD ledger pair** (P-1 shifts every later `PROGRESS.md` line, and `docs/development/open-ads-report.md` cites `PROGRESS.md:1912` and `:1918`): `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `... gen_ad_ledger.py --check` (exit 0), then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: `PROGRESS.md:<line>` references and the snapshot's `captured_at`, `head`, `subject_count`. Anything else is a hard stop.

## 6. Tests (named) and the focused command

- `tests/test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown`, rewritten.
- Every other test in that file covers `run_pytest` unchanged after R-1.
- `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed` covers R-4: valid, canonical, counts unchanged from C2 (23 entries; 29 or 27 pairs).
- `tests/test_ad1184_ad_ledger.py` covers the regenerated ledger pair.

Focused command (Builder, step 1; orchestrator, step 4):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ci_shard_pytest_plugin.py tests/test_bf1030_flake_record.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```
Expected: all pass. The rewritten test takes about 2 to 4 s.

## 7. Mutation rows (one campaign of record, step 2)

| Row | Mutant | Expected |
|---|---|---|
| S3-M1 | `scripts/_ci_shard_pytest_plugin.py:302`, `StallWatchdog.pytest_unconfigure`: `self.arm()` becomes `faulthandler.cancel_dump_traceback_later()`. | **Killed** in about 61 s. The sessionfinish arm is cancelled less than 1 s later, so the file stays empty while the process is held. `ended is None` and `1 passed` hold; `"_bf1030_held_open" in text` fails. |
| S3-M2 | Test, R-2: `daemon=False` becomes `daemon=True` in the suite source. | **Killed**. `threading._shutdown` does not wait, and the process ends before the first 1 s dump, so the first assertion fails with its exit code. |
| S3-M3 | Test, R-2: `threading.Event().wait()` becomes `threading.Event().wait(0.2)` in `HELD_OPEN_THREAD`. | **Killed**. The thread ends 0.2 s after the test body, so the process exits before the first dump and the first assertion fails. |

These are not rows:
- `repeat=True` becomes `False` survives, and that is correct: one dump in shutdown is this test's property. `repeat=True` is pinned in process at `tests/test_ci_shard_pytest_plugin.py:1088` and `:1156`.
- Removing the sessionfinish arm survives, because the unconfigure arm still dumps (lesson from BF-1030's review).

Record the two files' sha256 with the campaign, and list the rows to rerun if either file differs: S3-M1 if the plugin differs, all rows if the test differs.

## 8. Gate and completion

- Broad gate once, for the batch F5 + S3 (step 5): label `bf-1008-f5-bf-1030-s3`. The two are coupled through the record (S3's R-4 edits the entry F5's Part B creates) and its pinned counts, so they qualify under Batched execution; the S4a/S3a1 batch follows and is not coupled.
- If F5 cannot complete, S3 does not go alone on the base record: R-4's SEARCH needs C2. The Architect re-plans.
- Completion comment on #1967 (orchestrator) carries:
  - the harness summary JSON, the priority it ran at, and the measured rate (section 3.1);
  - the classification ("inferred", or what the harness showed);
  - the merge commit M as the new window's start;
  - **no close.**

## 9. Tracking and the record plan

- **PROGRESS.md:** P-1, then the AD ledger pair. Neither DECISIONS.md nor the roadmap changes in this slice (F5's P-2 records the watch-block decision in BF-1030's DECISIONS entry; no new BF).
- **The watch block** takes its final text in F5's F-5 (C1): this slice's reworded rule (a red run's `passed.jsonl` counts as a pass for the watch), `after_commit: null`, and the `watch-r1` input-determined clause. R-3 only checks it. The record's green-witness rule for evidence pairs is unchanged (`gate-flake-record.json:8`), and so is `gate_flake_record.py`.
- **The entry comes from a green witness, by script.** HXI run 3 (`...ebada86e`, `wrapper_exit_code: 0`) passed the node on tree 88eed8f3 after run 1 failed it. F5's Part B `--write` creates the entry from that pair (class R, open, `issue: null`; `gate_flake_record.py:373-392`), and in the same commit C2 sets `issue: 1967` (required by `tests/test_bf1030_flake_record.py:345`) and its class R mechanism (F5's B-3). R-4 then flips it to class A, fixed, `repaired_by ["BF-1030 S3"]`. No hand-written pair, and no pair with a red passed side.
- **`after_commit`:** a PR cannot name its own merge commit.
  1. F5's C1, the first record-landing commit after the reopen, sets `after_commit: null`. The validator admits null (`gate_flake_record.py:183-185`), and nothing reads the value (Absence A3).
  2. The batch PR merges at M. The orchestrator counts the 20 runs from M: manifests whose tested head has M as an ancestor (`git merge-base --is-ancestor M <head>`).
  3. The next PR that lands the record writes `"after_commit": "<M>"`.
  4. The window starts at M whatever the field shows meanwhile.
- **Order in the batch:** F5 C1, F5 C2, then this slice C3 (section 3).
- **What the batch's prompts must know:**
  - S4a and S3a1 must not edit `tests/test_ci_shard_pytest_plugin.py` (`:14-17`, `:115-136`, `:594-644`) or the record's `watch` block.
  - `scripts/_ci_shard_pytest_plugin.py` is unchanged by this slice.
  - This node is not `process_timing` and must not be put in S3a1's serial pass.
  - The S3a1 and S4a prompts are not in this worktree, so their file lists were not checked (section 14).

## 10. Diff Reviewer: properties to verify

1. Once the leftover thread is in its no-timeout `Event.wait()` and the main thread is in `threading._shutdown`, no thread in the child runs Python while a dump can fire. Before that state the main thread runs milliseconds of pytest shutdown under the armed 1 s timer (section 2, residual exposure); a dump meets it only if it runs more than 1 s past the plugin's last arm. The test does not claim that no dump fires in that tail.
2. The child is killed on every path (the assertion path, the cap and exceptions) by the `finally`, and it is the test's own `Popen`. No orphan; no kill of anything the test did not start.
3. The test fails if the plugin stops dumping during shutdown (S3-M1), and if the thread does not hold the process (S3-M2, S3-M3).
4. `run_pytest` passes the same command and environment as before R-1, byte for byte.
5. The record stays valid and canonical. The `watch` block is unchanged from C2 (R-3 is a check); only the shutdown-dump test's entry changes, in `status`, `class`, `repaired_by` and `mechanism`, exactly as R-4's REPLACE; its `evidence` and every count are unchanged from C2.
6. Nothing under `scripts/` or `src/` changes.
7. The AD ledger pair is regenerated and `--check` exits 0.

## 11. What this does NOT change

- The plugin `scripts/_ci_shard_pytest_plugin.py`: its timer, arms, stream, docstring and CI behaviour.
- `scripts/gate_flake_record.py`, the gate wrapper, receipts and manifests.
- The other nested tests in the file and their stall bounds (blind spot 1).
- Python, the venv and machine settings (no WER key).

## 12. Acceptance criteria

- The focused command passes. S3-M1, S3-M2 and S3-M3 are killed, with the sha256 recorded.
- The rewritten test keeps its node id, kills its child on every path, and asserts held, `1 passed`, the thread frame and `_shutdown`.
- R-3's precondition holds and is reported as skipped; R-4 is applied; the AD ledger `--check` exits 0.
- The harness summary is posted on #1967, and `held` is clean before merge (or after it, per step 6).
- One gate `bf-1008-f5-bf-1030-s3` for the batch with a receipt; one PR `Refs #1905`, `Refs #1967`; #1967 stays open.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, worktree at `3cd50956`, main `83d6261d`)

| Claim | Evidence | Result |
|---|---|---|
| S1's thread and test | read `tests/test_ci_shard_pytest_plugin.py:594-644` | quoted in R-2's SEARCH |
| `run_pytest` env and command | read `:115-136` | quoted in R-1's SEARCH |
| imports, no `time` | read `:8-21` | `from __future__ import annotations` at `:8`; `import sys` at `:16`, then `from pathlib import Path` |
| `make_tree`, `shard_options`, `NO_DURATIONS`, `BLOCKER` | read `:104-112`, `:139-146`, `:528-534` | as used |
| `repeat=True` pinned in process | grep `repeat` | `:1088`, `:1156` |
| plugin arms and never cancels | read `scripts/_ci_shard_pytest_plugin.py:267-302` | `arm()` `repeat=True`; arms at sessionstart, events, exception_interact, sessionfinish, unconfigure |
| stream kept open | read `:335-340`, `:378-393` | opened once, never closed |
| docstring relies on Py_Finalize | read `:38-43` | "`Py_Finalize` cancels it on a normal exit" |
| interpreter | read `d:/ProbOS/.venv/pyvenv.cfg:4` | `version_info = 3.12.13` |
| pytest faulthandler enable/disable | read `d:/ProbOS/.venv/Lib/site-packages/_pytest/faulthandler.py:33-59`, `:113-119` | enable on dup at configure; disable, close and re-enable only if originally enabled at unconfigure; cancel in `pytest_exception_interact` |
| CPython 3.12 watchdog and cancel | WebFetch `raw.githubusercontent.com/python/cpython/3.12/Modules/faulthandler.c` | `_Py_DumpTracebackThreads(thread.fd, thread.interp, NULL)`; `} while (ok && thread.repeat);`; `PyThread_acquire_lock(thread.running, 1)`; `Py_CLEAR(thread.file)`; `return EXCEPTION_CONTINUE_SEARCH;` |
| frame walk without the GIL | WebFetch `…/3.12/Python/traceback.c` | `_PyInterpreterFrame *frame = tstate->cframe->current_frame;` |
| C-stack `_PyCFrame` | WebFetch `…/3.12/Python/ceval.c` | `_PyCFrame cframe;`, `WARNING: Because the _PyCFrame lives on the C stack,`, `tstate->cframe = &cframe;`, `entry_frame.owner = FRAME_OWNED_BY_CSTACK;` |
| finalization order | WebFetch `…/3.12/Python/pylifecycle.c` | `wait_for_thread_shutdown` … `_PyThreadState_DeleteExcept` … `finalize_modules` … `_PyImport_Fini` then `_PyFaulthandler_Fini` |
| failure text | `cut -c1-1500 logs/architect/inputs/gates-hxi/20261130T130036…dea2608c.failures.jsonl` | `1 passed in 0.01s`, `assert 3221225477 == 0`, `stderr=''` |
| run 2 did not fail it | `grep -c ci_shard …134808…fbe18c03.failures.jsonl` | `0` |
| both runs red, same tree | grep both manifests | `wrapper_exit_code: 1`, `tested_tree: 88eed8f3a7a42a434dc54230c4074e2861cd98ea` |
| S1 unchanged at the HXI head | `git diff --stat 53fb5cfd baecff47 -- <test> <plugin>` | empty |
| blobs | `git rev-parse HEAD:<file> 83d6261d:<file>` | test `9a175910…`, plugin `66ad715b…`, record `c01597bd…` at both |
| test first added | `git log -S "test_a_process_held_open_at_exit_by_a_leftover_thread"` | `8823e15e 2026-11-18` |
| watch block | read `docs/development/gate-flake-record.json:12-17` | quoted in R-3's SEARCH |
| green-witness rule | read `gate-flake-record.json:8` | "Its passed side is the earliest green full gate of the tree" |
| `after_commit` null admitted | read `scripts/gate_flake_record.py:183-185` | `after is not None and …` |
| `--write` default entry | read `:373-392` | `status open`, `class R`, `issue None` |
| record test pins | read `tests/test_bf1030_flake_record.py:336-346` | canonical format; 21 entries and 25 pairs; open entries have an issue; watch issue and run count |
| CI runs the plugin with the 600 s default | grep `.github/workflows/ci.yml` | `:17` ubuntu, `:47` 3.12, `:78-87` no stall option |
| PROGRESS anchor | read `PROGRESS.md:14` | quoted in P-1's SEARCH |
| #1967 names the node | `gh issue view 1967` | table row `bf-1008-b (11-29)` … `test_ci_shard_pytest_plugin.py::test_a_process_held_open_at_exit_by_a_leftover_thr…` |

**Re-verified 2026-11-30 ~16:00Z, at `3cd50956`** (`git show 3cd50956:<path> | grep -n -F`, `git rev-parse`):

| Claim | Run | Result |
|---|---|---|
| blobs at the base | `git rev-parse 3cd50956:<file>` | test `9a175910…`, plugin `66ad715b…`, record `c01597bd…`, PROGRESS `010daff1…` |
| R-0 anchor | `grep -n -F "import shutil"` on the test | `:14`, once |
| R-1 anchor | `grep -n -F -e "def run_pytest(" -e "    tree: Path, *args: str, cwd: Path \| None = None, timeout: float = 180"` | `:115`, `:116`, once each |
| R-2 anchor | `grep -n -F "# BF-1030 (#1967): the shutdown test's leftover thread. It waits until"` | `:594`, once |
| R-3 check target | F5's F-5 SEARCH on the base record: `"after_commit": "53fb5cfd…",` and the rule's first sentence | 1 and 1 (`:14`, `:16`); F-5's REPLACE is the text R-3 checks |
| R-4 SEARCH | not at the base by design: F5's B-3 REPLACE, after C2. The mechanism line is identical in both prompts (Grep, count mode, over `prompts/`) | 1 in each prompt |
| `--write` new-entry shape | read `scripts/gate_flake_record.py:44`, `:379-388` | placeholder mechanism; key order `nodeid, status, class, marked, repaired_by, issue, mechanism, evidence` |
| P-1 anchor | `grep -n -F` the bullet on `PROGRESS.md` | `:14`, once; F5's anchor is `:6` (AD-1391 block); neither REPLACE contains the other's SEARCH |
| ledger cites PROGRESS lines | `git show 3cd50956:docs/development/open-ads-report.md \| grep -n -o -E "PROGRESS\.md:[0-9]+"` | `:312` `PROGRESS.md:1912`, `:313` `PROGRESS.md:1918`: P-1 moves them, so the pair is regenerated |
| green witness | `gates-hxi/…ebada86e.json` | `wrapper_exit_code: 0`, `tested_tree 88eed8f3…`, `"-n", "12"`; `check-hxi-pairs.txt` line 2 `NEW … failed=…dea2608c.json passed=…ebada86e.json` |
| measured rate | `logs/architect/inputs/scan-rate.txt` | 29 runs since 2026-11-18, 1 failing this node; 19 green, 10 red |
| gh-128400 wording | `logs/architect/inputs/gh128400-comment.txt` (orchestrator's first-hand copy) | labels `topic-free-threading`; "It's not exactly thread-safe in the default build either, but it mostly works whereas in the free threading build it frequently crashes." |
| C source on v3.12.13 | `logs/architect/inputs/c-source-checks.txt` (orchestrator, first-hand) | `traceback.c:1322`, `ceval.c:677-687`, `:1007`, `pylifecycle.c:1812-1958` as section 1.1 states |
| Windows priority inheritance | WebFetch `learn.microsoft.com/…/nf-processthreadsapi-createprocessa`, `dwCreationFlags` | "If none of the priority class flags is specified, the priority class defaults to NORMAL_PRIORITY_CLASS unless the priority class of the creating process is IDLE_PRIORITY_CLASS or BELOW_NORMAL_PRIORITY_CLASS. In this case, the child process receives the default priority class of the calling process." No `subprocess.run`/`Popen` call in section 3.1's harness passes `creationflags` (Grep `creationflags` over this prompt: only this row). Spot-check one spin child's `PriorityClass` at start. |

## 14. Absence Verified (2026-11-30)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | `time` is not imported by the test file | Grep `^import time` in `tests/test_ci_shard_pytest_plugin.py` | none | yes (R-0 adds it) |
| A2 | the new names are free | Grep `nested_env\|nested_command\|HELD_OPEN\|_wait_for_text`, and `\btime\b\s*=` | none | yes |
| A3 | nothing reads `watch.after_commit`'s value | Grep `after_commit` in `scripts/gate_flake_record.py`; in `tests/` | `:183-185` (validation only); the test hits are unrelated (`ad1125`, `ad1126` …), and `test_bf1030_flake_record.py` has none | yes |
| A4 | nothing in the repository sets the Windows error mode | Grep `SetErrorMode\|SEM_NOGPFAULTERRORBOX\|NOGPFAULT\|CREATE_DEFAULT_ERROR_MODE` in `*.py` | none | yes. Site-packages were not searched. |
| A5 | `BF-1030 S3` is unused | Grep the label in `prompts/*.md`, `PROGRESS.md`, `DECISIONS.md`, the record; `git log --all --grep="BF-1030 S3"` | none | yes |
| A6 | the node has no record entry at `3cd50956` | Read the record's 21 entries | no `test_ci_shard_pytest_plugin` node | yes at the base; **superseded 2026-11-30 16:00Z**: F5's C2 creates it (R-4 edits it) |
| A7 | no green witness among the HXI runs | grep the manifests | runs 1, 2 `wrapper_exit_code: 1`; **run 3 `...ebada86e` `wrapper_exit_code: 0`** | **no longer holds** (16:00Z revision): run 3 is the green witness; `check-hxi-pairs.txt` lists the pair |
| A8 | the S3a1 and S4a prompts' file lists | Glob `prompts/ad-1391-s*` | only s1, s1b and s1b2 here | **not verified**: section 9 states the constraint for them to honour |

Not gatherable here: the census line file `logs/architect/inputs/flake-census.txt` (absent from this worktree), `D:/ProbOS/logs/gates/` (outside the worktree; Bash denied), so the rate's denominator. The 2026-11-30 failure's `passed.jsonl` was not in the inputs either.

## 15. Prior Art and Blind Spots

**Prior art** (date used 2026-11-30):
- **CPython gh-128400** ([issue](https://github.com/python/cpython/issues/128400); fixes GH-128422, GH-128425). A crash in `_Py_DumpTracebackThreads` reading another thread's frames, on the free-threaded build. A maintainer: "accessing other thread's stacks while they're running is likely to crash" in the free-threaded build, and "It's not exactly thread-safe in the default build either, but it mostly works whereas in the free threading build it frequently crashes." The fix makes manual dumps stop the world, and dumps only the current thread when the GIL is disabled. It is context, not evidence, for our default-build crash; the evidence is the 3.12 C source (section 1.1). **Adopt the lesson:** never let a test's dump meet a running thread. A timed watchdog cannot stop the world, so the test makes the world still.
- **Python docs, `faulthandler`** ([3.14](https://docs.python.org/3.14/library/faulthandler.html)): "This function is implemented using a watchdog thread"; the file must be kept open until the dump or the cancel. These are already met (`:335-340`).
- **pyjnius #561** ([issue](https://www.github.com/kivy/pyjnius/issues/561)) and an Orekit forum thread: Windows access violations under pytest's faulthandler. Different causes (JNI). **Reject** their `-p no:faulthandler` workaround: it hides crash text and does not touch `dump_traceback_later`.
- **`docs/research/reference-projects.md`:** no row concerns pytest, CPython or faulthandler (grep), so no row was examined. Overdue rows were considered and deferred: none bear on this.

**Blind spots:**
1. **The other nested tests in this file that arm the 1 s timer exit with it armed through their finalization.** The plugin arms at unconfigure, and `_PyFaulthandler_Fini` cancels only near the end of `Py_FinalizeEx`. A finalization longer than 1 s under load exposes them to H1/H2. No failure is recorded. Considered, deferred: the record and the watch catch a recurrence, and the fix is the same held-and-kill shape, or a test-only bound.
2. **Real CI shards.** A dump fires only after 600 s of silence, when the process is already hung. A dump that meets a spinning thread could turn the hang into an access violation with a partial dump. That is not a regression against a hang. Considered, deferred: the orchestrator notes it on #1967 with the completion.
3. **The main thread's tail** between the unconfigure arm and `threading._shutdown` is the only remaining exposure in this test (more than 1 s under extreme load). It is unquantified; the `held` arm measures it.
4. **WER silence** is not explained (A4 covers only this repository). The harness depends on faulthandler's vectored handler, not WER.
5. **3.13 and later** drop the C-stack `_PyCFrame`, but the entry frame still lives on the C stack (`FRAME_OWNED_BY_CSTACK`), so the hazard class remains. The held shape does not depend on the version.
6. **`Popen.kill` exit codes** differ by platform (1 on Windows, -9 on Linux). The test asserts liveness before the kill, never the code after.

## 16. Review history (append-only)

- 2026-11-30: drafted after the `watch-r2` consult (session 6454046e) reopened #1967. The faulting-module evidence the consult assumed does not exist (no WER event, no dump), so the repair is designed to remove every ranked cause by construction, and the harness only refines the mechanism text and follow-ups.
- 2026-11-30 ~16:00Z (revision, orchestrator's request after HXI run 3 went green): batched with F5 (decision A: one gate `bf-1008-f5-bf-1030-s3`, commits C1/C2 F5, C3 S3, sequential in one worktree). gh-128400 reworded in sections 1.1, 1.2 and 15: the quoted sentence is about the free-threaded build; the maintainer says the default build "mostly works"; the C source is the evidence. R-3 became a precondition check on F5's F-5 (decision B: F5 lands the one final watch text); R-4 became unconditional, a SEARCH/REPLACE on F5's B-3 text. Section 1 and 3.1 take the green witness and the measured rate (1 in 29 surviving runs); section 9's "no hand entry with a red witness" rewritten (the entry now comes by script from a green pair). Added the AD ledger regeneration P-1 needs (`open-ads-report.md` cites `PROGRESS.md:1912`, `:1918`), missing from the first draft. Harness: BelowNormal set at creation; counts as run. Every SEARCH re-verified (section 13).
- 2026-11-30 about 21:40Z (orchestrator, mandated by section 3.1's outcome table and the note under R-4): the harness ran 20:33-20:44Z with no gate wrapper alive (amplify 6 of 6 access violations, each in a non-Python thread, 2.6 to 4.6 s in; control 0 of 30; test 0 of 600; held 300 of 300; load 32, 4 in parallel; CPython 3.12.13 (main, Mar 3 2026, 15:01:35) [MSC v.1944 64 bit (AMD64)]). R-2's docstring, R-4's REPLACE and P-1 were reworded from "inferred" to "reproduced in amplification, not in this test"; nothing else changed. The `held` arm is clean, so step 6's merge condition is met for this candidate. Every SEARCH of the batch re-verified at C2 `f3d150cf` by the independent oracle (blobs recomputed; section 13's older ids stand for the SEARCH text, which is unchanged).
- 2026-11-30 about 22:14Z (orchestrator, applying the Architect's wording of 22:12Z, bridge session `3dd34113`, after the Diff Reviewer's round 1 of C3 returned BLOCKED on one P2, ordinary reach: the texts overclaimed): R-2's docstring, R-4's mechanism and P-1, and in the contract section 2's lead sentence, item 3's last sentence, the first sentence after the list and section 10 property 1, no longer say that no thread runs Python after the test body. They say it once the leftover thread is in its lock wait and the main thread in `threading._shutdown`, and they state the milliseconds of pytest shutdown before that state, under the armed timer (the residual exposure of section 2, line 94). The reviewer's probe showed `since_arm_seconds: 0.0` at the first post-body hook; it did not reproduce a crash. The repair, the harness table, the record's class A and `fixed`, and line 94 are unchanged.
- 2026-11-30 about 22:38Z (orchestrator, after the Diff Reviewer's round 2 of C3 returned BLOCKED on one P3, ordinary reach, a regression of the 22:14Z repair): the comparison "as every nested test in this file does" (R-2's docstring, R-4's mechanism and property 1; "as in every nested test of the file" in P-1) was false. `test_a_run_without_shard_options_executes_every_test_and_writes_no_evidence` gives no shard or stack option, so the plugin registers no watchdog there (`pytest_configure` returns when none of the three shard options is given). The comparison is deleted from those four places. The three sentences that spoke of all the other nested tests (the residual exposure paragraph, blind spot 1 and section 11) now speak of the nested tests that arm the 1 s timer (section 11: of their stall bounds). Nothing else changed: the repair, the harness table, the record's class A and `fixed` stand.
- 2026-11-30 about 23:05Z (orchestrator, after the Diff Reviewer's round 3 of C3 returned BLOCKED on one P3, ordinary reach, a regression of the 22:38Z note; the round-three brake decision is continue, Architect, bridge session `55963b62`, 23:03Z): the 22:38Z bullet's clause on the nested runs that give a stack directory and no stall option was false, because one such case (`faulthandler_timeout=5`) is rejected before any watchdog exists, and it is deleted from that bullet. The bullet now makes one configuration claim, which round 3's enumeration confirms. Nothing else changed: the repair, the harness table, the record's class A and `fixed` stand.
