# BF-1030 S3b (#1869, #1967): the stall-watchdog tests end their stalls away from every faulthandler dump

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 (read-only consult; the orchestrator saves this as `prompts/bf-1030-s3b-stall-test-dump-phase.md`)
**Status:** ready to build after BF-1036 slice 1 merges. That slice changes `self_mod_manager.py` and `substrate/skill_agent.py`, none of the files here. Re-check every SEARCH against the moved main (section 12).
**Base:** main `8b706d7685b04fb6b61a658bb1c015520b99eec0`, read at worktree head `af230b48`. The four files below have identical content at both (`git diff --stat 8b706d76 HEAD` over them is empty). Blobs at the base:
- `tests/test_ci_shard_pytest_plugin.py` `c75e22166b246ae47786eaec4fdf6cb3bcad7e7c`
- `tests/test_bf1030_flake_record.py` `9e1e02b9a5a57608e2d34b6e9defeff3759bec1d`
- `docs/development/gate-flake-record.json` `48dcfaa61fe97457a58c168db1a3cbaa0013f961`
- `scripts/_ci_shard_pytest_plugin.py`: read only; changed only in the mutation campaign, and not at all by this slice.

**Number:** a slice of BF-1030. No new number. The slice name was recorded as parked on #1967 (comments around 7348975485 and 7350627820) and appears in no commit subject (Absence A4). Highest BF today: BF-1047 (#2106).
**Owning items:** #1869 item K-GATE-FLAKE (open) and #1967 (closed; its watch rule covers listed tests). Commits and the PR say `Refs #1869` and `Refs #1967`, with no `Closes` or `Fixes`.
**Estimated tests:** 1 new test (T3). 2 tests changed under unchanged node ids (T1, T2). 1 count assertion updated (T4).
**Scope:** tests, the flake record and trackers only. Nothing under `scripts/` or `src/probos/` changes, so no vessel restart and no change to the always-full selector paths.

## 1. Problem

`tests/test_ci_shard_pytest_plugin.py::test_a_worker_that_stalls_inside_a_test_is_dumped_by_name_and_the_controller_shows_its_wait` (`:551`) runs a nested `pytest -n 2 --dist=loadfile` with `--probos-shard-stall-seconds=1` (`:564`) and a 5 s stall (`:555`). A nested worker ended with `Windows fatal exception: access violation` three times:

| When | Gate | Workers | Tree | Where the dump puts the stalled worker's main thread | Pair |
|---|---|---|---|---|---|
| 2026-11-28 | speech-batch-738-930-r4, head 55ae03eb | 3 (host loaded: six other pytest processes; the test took 26.4 s against 7.6/7.8 s) | 04e94e65 | not recorded ("crashed while running …test_stalls_then_returns") | #1869 K-GATE-FLAKE |
| 2026-12-02 | bf-1008-c2 run 1, head dd9acf0f | 8 | 49618a48 | pluggy `_callers.py:152` from `_pytest/runner.py:251`: the call phase's `pytest_runtest_logreport`, after the plugin's re-arm; no thread headed "Current thread" | none (both runs of the tree red); #1967 comment 7348975485 |
| 2026-12-08 20:27Z | ward-room-batch, head def67afe | 12 | 0c334193 | `scripts/_ci_shard_pytest_plugin.py:274` `_rearm_on_event`, from `pytest_runtest_logreport` | passed in ward-room-batch-b |

### 1.1 Mechanism (inferred from the BF-1030 S3 measurements, not reproduced on this test)

- **Why a dump can crash.** faulthandler's `dump_traceback_later` watchdog reads every thread's frames without the GIL. On CPython 3.12 a thread's `_PyCFrame` lives on its C stack. BF-1030 S3 measured a repeating dump against a thread that runs Python crashing 6 of 6 runs, and against a C-only thread 0 of 30 (docstring `tests/test_ci_shard_pytest_plugin.py:629-642`).
- **When the timer is armed.** The plugin arms at `pytest_runtest_logstart` (t0) and repeats every bound (`scripts/_ci_shard_pytest_plugin.py:267-284`).
- **The phase lock.** The stall's deadline is the call start plus 5 s, polled in 50 ms steps (`:538-543`). With a 1 s bound, dump 5 starts at t0+5, and the stall returns milliseconds after it, plus up to 50 ms of overshoot. pytest's report hooks then run Python, including the plugin's re-arm, while that dump reads the thread. Both located dumps sit exactly there.
- **The teardown test** (`:581-601`) has the same shape: a 4 s stall against a 1 s bound ends on dump 4. Its re-arm is in `pytest_exception_interact` (`:286-289`).
- **The other exposure.** During each stall, the 50 ms loop runs Python about 90 times under the repeating dumps.

### 1.2 Why the plugin stays as it is

In CI the bound is the 600 s default (`DEFAULT_STALL_SECONDS`, `:66`). `ci.yml:91-94` passes no stall option, so a dump fires only after 600 s of silence. The phase lock is something the tests build, not something the plugin does to production.

## 2. Solution

Tests only.

1. **`BLOCKER` blocks in one C call:** `time.sleep(seconds)`. The stalled thread runs no Python during the stall. The dump still names `_bf985_blocks_here`, because its frame is on the stack.
2. **Named constants with the rule written once:**
   - bound `STALL_BOUND_SECONDS = 3`;
   - stall `STALL_BLOCK_SECONDS = 4.5`;
   - xdist's controller poll `XDIST_POLL_SECONDS = 2.0` (`xdist/dsession.py:154`);
   - margin `WAKE_MARGIN_SECONDS = 0.5`.

   Rule: no planned Python wake in a dumped process (the end of a stall, or the controller's poll) falls within 0.5 s of a whole multiple of the bound after the last arm, and each stall spans exactly one dump. With these values each process dumps once, at +3. The stall ends at +4.5 and the controller's nominal polls come at +2 and +4, all at least 1 s from +3 and +6.
3. **Both stall tests use the constants.** T1 asserts `Timeout (0:00:03`. T2 gains the same assertion.
4. **The new test T3** checks the rule's arithmetic on the constants, and that `BLOCKER` is one `time.sleep` call.
5. **The flake record** lists the node as class A, fixed, `repaired_by` BF-1030 S3b.
6. **Unchanged:** the shutdown test (`:604-678`) keeps its 1 s bound. It satisfies the rule by construction (BF-1030 S3).

**Residual (stated, not removed):**
- a wake that drifts more than 0.5 s from its planned time can still meet a dump, through scheduling delay under load;
- the controller's poll is timed from its last event, which follows the quick worker's shutdown; if those events arrive more than 0.5 s after the controller's last arm, a poll can land near +3.

**Rejected heavier designs:**
- **Change the plugin** (cancel around report hooks, or dump from a thread that holds the GIL). That changes production CI to repair a test, and a GIL-holding dumper cannot dump a hang that holds the GIL.
- **Quarantine now.** #1869's premise ("a plain sleep loop, so the crash is in the interpreter under load") is contradicted by the two located dumps, and quarantine drops the only nested-xdist proof of BF-985. Quarantine is the decided step if it recurs after this merge (D-1).
- **`process_timing`.** The hazard is a phase lock, so a serial run carries it too.
- **End the stall on a signal read from the dump file.** Polling the file runs Python during the dump; that was S1's failed shape.
- **A dump-count assertion.** It adds a new timing-dependent failure under load.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 0 | Orchestrator, in the repair worktree, on the moved base | `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --write <ward-room-batch failed manifest> <ward-room-batch-b manifest>`, passing those two banked manifests only, each with its `<stem>.passed.jsonl` and `<stem>.failures.jsonl` beside it. Expected output: `1 new pair(s)`, one `NEW tests/test_ci_shard_pytest_plugin.py::test_a_worker_that_stalls_inside_a_test_is_dumped_by_name_and_the_controller_shows_its_wait tree=0c334193…` line, and `wrote 1 pair(s)`. Any other result is a hard stop for the Architect. |
| 1 | Builder | Apply section 6 in order (R-1 to R-6, F-1, F-2, C-1, P-1, D-1), then regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py`. |
| 2 | Builder | Run the focused command (section 7). |
| 3 | Builder | The mutation campaign (section 8). Record the sha256 of `tests/test_ci_shard_pytest_plugin.py` and `tests/test_bf1030_flake_record.py` first; this is the campaign of record. |
| 4 | Builder | Commit with explicit paths: `BF-1030 S3b: the stall-watchdog tests end their stalls away from every faulthandler dump (Refs #1869, Refs #1967)`. |
| 5 | Orchestrator | The consolidated focused check, the Diff Reviewer (section 10), then the batch's broad gate with `--receipt`, after merging main. |

## 4. Builder: may and may not

- **May:** apply the blocks; re-anchor a SEARCH whose context moved without changing its meaning (report it).
- **May not:** touch `scripts/` or `src/`; add a skip or mark; change the shutdown test; change any timing value other than those given.

## 5. Tests (named)

| # | Node | Kind | Proves |
|---|---|---|---|
| T1 | `tests/test_ci_shard_pytest_plugin.py::test_a_worker_that_stalls_inside_a_test_is_dumped_by_name_and_the_controller_shows_its_wait` | changed | The stalled worker is dumped by name at the 3 s bound; the controller's dump shows `dsession.py`; `verify` passes. |
| T2 | `tests/test_ci_shard_pytest_plugin.py::test_a_failing_test_leaves_the_watchdog_armed_for_the_silence_after_it` | changed | The re-arm after pytest's cancel; the teardown stall is dumped at the 3 s bound. |
| T3 | `tests/test_ci_shard_pytest_plugin.py::test_the_stall_doubles_wake_away_from_every_dump` | new | The rule on the constants (one dump per stall; the stall's end and the polls are at least 0.5 s from every dump); `BLOCKER` is one `time.sleep` call. |
| T4 | `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed` | count updated | The record is valid and canonical, with 29 entries and 37 pairs. |

## 6. Implementation

### Section 1: `tests/test_ci_shard_pytest_plugin.py`

**R-1** (import `ast`)

SEARCH:
```python
from __future__ import annotations

import importlib.util
import json
```
REPLACE:
```python
from __future__ import annotations

import ast
import importlib.util
import json
```

**R-2** (the blocker, the constants and the rule)

SEARCH:
```python
# A distinctively named function that blocks for a few seconds and then returns, so every run ends
# by itself and nothing is killed on the host.
BLOCKER = (
    "def _bf985_blocks_here(seconds):\n"
    "    deadline = time.monotonic() + seconds\n"
    "    while time.monotonic() < deadline:\n"
    "        time.sleep(0.05)\n\n\n"
)
NO_DURATIONS = {"schema_version": 1, "files": {}}
```
REPLACE:
```python
# A distinctively named function that blocks for a few seconds and then returns, so every run ends
# by itself and nothing is killed on the host. It blocks in one C call, so its thread runs no Python
# while a dump reads it.
BLOCKER = "def _bf985_blocks_here(seconds):\n    time.sleep(seconds)\n\n\n"
# BF-1030 S3b (#1869, #1967): faulthandler's watchdog reads every thread's frames without the GIL, and a dump that
# meets a thread running Python can crash the process (BF-1030 S3). The rule for the stall doubles: no Python wake in
# a dumped process, whether the end of a stall or the controller's poll in xdist's loop, may fall within
# WAKE_MARGIN_SECONDS of a whole multiple of the bound after the plugin's last arm, and each stall spans one dump.
# A 1 s bound with a 5 s stall ended the stall on the fifth dump.
STALL_BOUND_SECONDS = 3
STALL_BLOCK_SECONDS = 4.5
XDIST_POLL_SECONDS = 2.0  # xdist DSession.loop_once: self.queue.get(timeout=2.0), timed from the last event
WAKE_MARGIN_SECONDS = 0.5
NO_DURATIONS = {"schema_version": 1, "files": {}}
```

**R-3** (T1: the stall)

SEARCH:
```python
        "suite/test_stalls.py": "import time\n\n\n" + BLOCKER + "def test_stalls_then_returns():\n    _bf985_blocks_here(5)\n",
        "suite/test_quick.py": "def test_quick():\n    pass\n",
    }
```
REPLACE:
```python
        "suite/test_stalls.py": (
            "import time\n\n\n" + BLOCKER
            + f"def test_stalls_then_returns():\n    _bf985_blocks_here({STALL_BLOCK_SECONDS})\n"
        ),
        "suite/test_quick.py": "def test_quick():\n    pass\n",
    }
```

**R-4** (T1: the bound and the assertion)

SEARCH:
```python
        tree, "suite", "-q", "-n", "2", "--dist=loadfile", *shard_options(1, 1, evidence),
        f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
    )  # fmt: skip
```
REPLACE:
```python
        tree, "suite", "-q", "-n", "2", "--dist=loadfile", *shard_options(1, 1, evidence),
        f"--probos-shard-stack-dir={stacks}", f"--probos-shard-stall-seconds={STALL_BOUND_SECONDS}",
    )  # fmt: skip
```

SEARCH:
```python
    assert "Timeout (0:00:01" in texts[stalled[0]] and "test_stalls_then_returns" in texts[stalled[0]]
```
REPLACE:
```python
    assert f"Timeout (0:00:{STALL_BOUND_SECONDS:02d}" in texts[stalled[0]], texts
    assert "test_stalls_then_returns" in texts[stalled[0]], texts
```

**R-5** (T2: the stall, the bound and the assertion)

SEARCH:
```python
            + "@pytest.fixture\ndef slow_teardown():\n    yield\n    _bf985_blocks_here(4)\n\n\n"
```
REPLACE:
```python
            + f"@pytest.fixture\ndef slow_teardown():\n    yield\n    _bf985_blocks_here({STALL_BLOCK_SECONDS})\n\n\n"
```

SEARCH:
```python
        tree, "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
        f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
    )  # fmt: skip
```
REPLACE:
```python
        tree, "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
        f"--probos-shard-stack-dir={stacks}", f"--probos-shard-stall-seconds={STALL_BOUND_SECONDS}",
    )  # fmt: skip
```

**R-6** (T2's new assertion, then T3)

SEARCH:
```python
    assert re.search(r"\b1 failed\b", result.stdout)
    assert "_bf985_blocks_here" in text and "slow_teardown" in text
```
REPLACE:
```python
    assert re.search(r"\b1 failed\b", result.stdout)
    assert "_bf985_blocks_here" in text and "slow_teardown" in text
    assert f"Timeout (0:00:{STALL_BOUND_SECONDS:02d}" in text, text


def test_the_stall_doubles_wake_away_from_every_dump() -> None:
    """BF-1030 S3b: the rule above BLOCKER, checked on the constants both stall tests use."""
    bound, stall, margin = STALL_BOUND_SECONDS, STALL_BLOCK_SECONDS, WAKE_MARGIN_SECONDS

    def distance_to_a_dump(seconds: float) -> float:
        offset = seconds % bound
        return min(offset, bound - offset)

    assert bound < stall < 2 * bound, "each stall spans exactly one dump"
    assert distance_to_a_dump(stall) >= margin, stall
    polls = [XDIST_POLL_SECONDS * step for step in range(1, int(stall // XDIST_POLL_SECONDS) + 1)]
    assert polls and all(distance_to_a_dump(poll) >= margin for poll in polls), polls
    function = ast.parse(BLOCKER).body[0]
    assert isinstance(function, ast.FunctionDef) and len(function.body) == 1, BLOCKER
    assert ast.unparse(function.body[0]) == "time.sleep(seconds)", "the stall blocks in one C call"
```

### Section 2: `docs/development/gate-flake-record.json` (after step 0's `--write`)

**F-1** (the entry `--write` created; its fields in the writer's format)

SEARCH:
```json
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_worker_that_stalls_inside_a_test_is_dumped_by_name_and_the_controller_shows_its_wait",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": null,
      "mechanism": "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it",
```
REPLACE:
```json
      "nodeid": "tests/test_ci_shard_pytest_plugin.py::test_a_worker_that_stalls_inside_a_test_is_dumped_by_name_and_the_controller_shows_its_wait",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "BF-1030 S3b"
      ],
      "issue": 1869,
      "mechanism": "A nested xdist worker of this test ended with Windows fatal exception: access violation three times: speech-batch-738-930-r4 (2026-11-28, 3 workers, host loaded by six other pytest processes; #1869 K-GATE-FLAKE), bf-1008-c2 run 1 (2026-12-02, 8 workers, tree 49618a48; both runs of that tree red, so no pair; #1967 comment 7348975485) and ward-room-batch (2026-12-08, 12 workers, tree 0c334193; the pair here). Both located dumps put the stalled worker's main thread in the call phase's pytest_runtest_logreport just after the stall returned (2026-12-02 in a pluggy wrapper teardown after the plugin's re-arm; 2026-12-08 in the re-arm, _rearm_on_event). The cause is inferred from the BF-1030 S3 measurements, not reproduced on this test: faulthandler's dump_traceback_later watchdog reads every thread's frames without the GIL, and a repeating dump against a thread running Python crashed 6 of 6 amplified runs, against a C-only thread 0 of 30. With a 1 s bound and a 5 s stall polled in 50 ms steps, the stall ended milliseconds after the fifth dump began, so pytest's report hooks ran Python while that dump read the thread. BF-1030 S3b: a 3 s bound and a 4.5 s stall in one time.sleep call, so each stall spans one dump, about 1.5 s from the stall's end and 1 s from the controller's nominal 2 s polls. Residual: a dump can still meet running Python if a wake drifts more than 0.5 s from its planned time (scheduling delay under load, or the other worker's shutdown events reaching the controller more than 0.5 s after its last arm). On recurrence the test is skipped naming BF-1030 S3b; there is no third timing repair.",
```

**F-2** (the review date; its value at the base is `2026-12-07`; replace whatever value the line holds with the build date)

SEARCH:
```json
  "last_reviewed": "2026-12-07",
```
REPLACE:
```json
  "last_reviewed": "2026-12-09",
```

### Section 3: `tests/test_bf1030_flake_record.py`

**C-1** (the committed record's counts: one entry and one pair added. If another flake-record change has landed first, add one entry and one pair to whatever the line holds.)

SEARCH:
```python
    assert len(entries) == 28 and sum(len(entry["evidence"]) for entry in entries) == 36
```
REPLACE:
```python
    assert len(entries) == 29 and sum(len(entry["evidence"]) for entry in entries) == 37
```

### Section 4: `PROGRESS.md`

**P-1** (directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1030 S3b (2026-12-09), #1869 K-GATE-FLAKE, #1967 -- the stall-watchdog tests end their stalls away from every faulthandler dump.**
- **Cause (inferred from the BF-1030 S3 measurements, not reproduced on this test).** The nested-xdist stall test lost a worker to an access violation three times (2026-11-28 at 3 workers under load; 2026-12-02 at 8; 2026-12-08 at 12). Both located dumps put the worker's main thread in the call phase's report hook just after its 5 s stall: with a 1 s bound the stall ended on the fifth no-GIL dump.
- **Change.** Tests only: both stall doubles use a 3 s bound and a 4.5 s stall in one `time.sleep`, so each stall spans one dump about 1.5 s from its end; a new test pins the rule's arithmetic; the flake record lists the test as class A, fixed. The plugin is unchanged.
- **Residual.** A wake that drifts more than 0.5 s can still meet a dump; on recurrence the test is skipped, with no third timing repair. Tests `tests/test_ci_shard_pytest_plugin.py`. Contract `prompts/bf-1030-s3b-stall-test-dump-phase.md`.
```

### Section 5: `DECISIONS.md`

**D-1** (directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1030 S3b -- short-bound stall-watchdog tests end their stalls away from every dump; the plugin keeps its re-arm policy (2026-12-09, #1869, #1967)

- **Rule.** A test that arms the stall watchdog with a short bound keeps every planned Python wake in a dumped process (the end of a stall, the controller's 2 s poll in xdist's loop) at least 0.5 s from a whole multiple of the bound after the last arm, and a stall spans one dump and blocks in one C call. Pinned by `test_the_stall_doubles_wake_away_from_every_dump`.
- **Plugin unchanged.** The crash needs a no-GIL dump that meets running Python; the tests built that by ending a stall on a dump. In CI the bound is the 600 s default (`ci.yml` passes no stall option). Rejected: no re-arm or a cancel around report hooks (a production change for a test defect); a GIL-holding dumper (it cannot dump a hang that holds the GIL); quarantine now (#1869's "interpreter under load" premise is contradicted by the located dumps, and it would drop the only nested-xdist proof of BF-985); `process_timing` (a phase lock, not load).
- **On recurrence** after this merges: skip the test naming BF-1030 S3b; no third timing repair.
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Focused command

`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ci_shard_pytest_plugin.py tests/test_bf1030_flake_record.py -q -n 0`

Then `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check <the same two manifests>` must exit 0 (no new pairs).

## 8. Mutation table (one campaign of record)

Apply each mutant alone to the built files and run the focused command.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `STALL_BLOCK_SECONDS = 6` | T3 (distance 0) |
| M2 | `STALL_BLOCK_SECONDS = 6.5` | T3 (two dumps) |
| M3 | `STALL_BLOCK_SECONDS = 2.5` | T3 (no dump); T1 (`len(stalled) == 1`) |
| M4 | `STALL_BLOCK_SECONDS = 3.25` | T3 (0.25 s from a dump) |
| M5 | `STALL_BOUND_SECONDS = 1` | T3 |
| M6 | `STALL_BOUND_SECONDS = 2` | T3 |
| M7 | `XDIST_POLL_SECONDS = 1.5` | T3 (poll at 3.0) |
| M8 | `BLOCKER` restored to the 50 ms monotonic loop | T3 (AST) |
| M9 | T1's option back to the literal `--probos-shard-stall-seconds=1` | T1 (`Timeout (0:00:03` absent) |
| M10 | T2's option back to the literal `--probos-shard-stall-seconds=1` | T2 (new assertion) |
| M11 | T1's stall literal `_bf985_blocks_here(1)` | T1 (no blocker frame in a worker file) |
| M12 | F-1: `"status": "open"` with class A | T4 (`validate_record`) |
| M13 | F-1: `"repaired_by": []` | T4 |
| M14 | C-1 reverted to 28/36 | T4 |

Not killed by a test (review property 2): T2's stall literal set to another value that satisfies the rule, such as 5.

**Campaign of record:** note the base tree and each file's sha256. A Builder whose two test files match does not repeat it; if a file differs, rerun the rows that mutate that file.

## 9. What this does NOT change

- `scripts/_ci_shard_pytest_plugin.py`: the re-arm policy, the 600 s default, `_REARM_FRACTION`.
- The shutdown test `test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown` (1 s bound, BF-1030 S3).
- `ci.yml`, the gate wrapper, the flake record's watch block and its rule.
- Any other entry in the record.

## 10. Acceptance criteria and Diff Reviewer properties

1. Section 6 applies with each SEARCH matching once at the build base, after step 0; every `.py` file parses.
2. The focused command passes at `-n 0` (T1 to T4), and the `--check` run exits 0.
3. M1 to M14 are each killed as listed.
4. One broad gate with a receipt (the orchestrator's).
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**What this slice proves:** the new constants, the rule's comment and the single-call blocker are present and pinned (T3, M1 to M8); both stall tests pass at `-n 0` with the 3 s bound; the record is valid and canonical with the new class A entry.

**What it cannot prove:** that the crash is gone. The crash is a native race that happened about three times in roughly 70 gates, and no focused run can show its absence. Evidence accrues only from later gates. The entry's residual and D-1's recurrence rule decide what happens next.

**Properties for the Diff Reviewer:**
1. Nothing outside the listed files changed. No skip, mark or `process_timing`.
2. Both stall doubles call `_bf985_blocks_here(STALL_BLOCK_SECONDS)`, and both stall tests pass `STALL_BOUND_SECONDS`. The shutdown test still passes `--probos-shard-stall-seconds=1` and is otherwise unchanged.
3. `WAKE_MARGIN_SECONDS` is 0.5, and the comment states the rule and cites BF-1030 S3.
4. The record is in the writer's format (T4). The entry's mechanism says "inferred from the BF-1030 S3 measurements, not reproduced on this test" and states the residual. Its one evidence pair is the 2026-12-08 tree 0c334193 pair.
5. The commit says `Refs #1869` and `Refs #1967`, with no `Closes` or `Fixes`.

## 11. Verified Against Codebase (2026-12-09; base `8b706d76`, read at `af230b48`; identical content)

- `tests/test_ci_shard_pytest_plugin.py`:
  - imports 8-22 (`import importlib.util` :10, `import time` :17); no `import ast`;
  - BF-985 section header :534; `BLOCKER` 538-543 (the 50 ms loop at :541-542); `NO_DURATIONS` :544;
  - T1 551-578 (suite text :555, options 562-565, `"Timeout (0:00:01"` :573, controller assertions 575-576);
  - T2 581-601 (stall `(4)` :586, options 593-596, assertions 598-601);
  - shutdown test 604-678 (bound 1 s at :662).
- `scripts/_ci_shard_pytest_plugin.py`: `DEFAULT_STALL_SECONDS = 600` :66; `_REARM_FRACTION = 20` :69; stall option `type=int` 131-133; `>= 1` check :316; `StallWatchdog` :234; `arm` 267-270; `_rearm_on_event` 272-274; logstart/logreport 280-284; `pytest_exception_interact` 286-289; `pytest_sessionfinish` 291-295.
- venv xdist: `dsession.py:154` `self.queue.get(timeout=2.0)`; `scheduler/loadscope.py:313-326` `_reschedule` calls `node.shutdown()` when the work queue is empty.
- `.github/workflows/ci.yml:91-94`: shard options with a stack dir and no `--probos-shard-stall-seconds`.
- `scripts/gate_flake_record.py`: `NEW_ENTRY_MECHANISM` :44; `expected_status` 87-91; class A/C needs `repaired_by` 158-159; `add_pairs` 375-394 (fields `open`/`R`/`[]`/`None`; sorted by nodeid); positional manifests :429; writer format 448-450.
- `docs/development/gate-flake-record.json`: `last_reviewed` "2026-12-07" :3; the class A entry form at 739-747 (`"repaired_by": [` then `"BF-1030 S3"`).
- `tests/test_bf1030_flake_record.py`: canonical-format assertion :342; counts 28/36 :343; open entries need an issue :345.
- `PROGRESS.md:1` `# ProbOS Progress`; `DECISIONS.md:11` `## Era V — Civilization (Phases 31-36)`.
- #1967 comments (`gh issue view 1967 --comments`, lines 743-773 and 1203); #1869 K-GATE-FLAKE (body/comment line 34).

## 12. Absence Verified (2026-12-09)

- **A1. CLAIM:** none of the new names exists in the tests.
  - RUN: Grep `STALL_BOUND_SECONDS|STALL_SECONDS|XDIST_POLL_SECONDS|WAKE_MARGIN_SECONDS|stall_doubles_wake|BF-1030 S3b` over tests, scripts, prompts, docs and `*.md`.
  - FOUND: only `DEFAULT_STALL_SECONDS` in `scripts/_ci_shard_pytest_plugin.py:66,136,391` and in `prompts/bf-985-*.md`.
  - HOLDS: yes (`STALL_BLOCK_SECONDS` is distinct).
- **A2. CLAIM:** the record has no entry for the stall node.
  - RUN: Grep `ci_shard_pytest_plugin` in the record.
  - FOUND: :739 (the shutdown test) only.
  - HOLDS: yes.
- **A3. CLAIM:** no other test reads `BLOCKER`, `_bf985_blocks_here` or this file's text.
  - RUN: Grep `_bf985_blocks_here|test_ci_shard_pytest_plugin\.py|BLOCKER` over `tests/`.
  - FOUND: this file only, plus `tests/fixtures/file_durations.json:1235` (a duration key).
  - HOLDS: yes.
- **A4. CLAIM:** `BF-1030 S3b` is not in any commit subject.
  - RUN: `git log --all --format=%s | grep -c "BF-1030 S3b"`.
  - FOUND: 0.
  - HOLDS: yes.
- **A5. CLAIM:** no BF number above BF-1047.
  - RUN: `git log --all --format=%s | grep -E "BF-10(4[7-9]|[5-9][0-9])"`; `gh issue list --state all --search "BF-1048 OR BF-1049 OR BF-1050 OR BF-1047"`; Glob `prompts/bf-10[34]*.md`; Grep `BF-10(4[6-9]|5\d)` in `roadmap.md`.
  - FOUND: nothing in subjects; #2106 (BF-1047); `bf-1047-shutdown-freeze.md`; nothing in the roadmap.
  - HOLDS: yes.

**Check again at build time:**
- each SEARCH in section 6 matches once on the moved main;
- C-1's counts (+1 entry, +1 pair against whatever the line holds);
- F-2's date line;
- step 0's output is exactly one pair.

## 13. Prior Art and Blind Spots

- **Internal, absorbed:**
  - BF-1030 S3 (`prompts/bf-1030-s3-shutdown-dump-crash.md`, sections 1.1-1.2: the no-GIL dump and the 6/6 versus 0/30 measurements);
  - #1967's parked S3b plan (one C wait, stalls half a period from a dump), adopted;
  - #1869 K-GATE-FLAKE's "quarantine on recurrence", rejected on its premise and kept for a recurrence after this merge.
- **External:** CPython gh-128400 (already cited in S3: "not exactly thread-safe in the default build either, but it mostly works"). No new search: this is ProbOS test plumbing with no outside analogue, and `docs/research/reference-projects.md` lists nothing relevant (considered on 2026-12-09, deferred).
- **Blind spots, named:**
  1. The controller's poll is timed from its last event; that is the residual.
  2. The worker's execnet receiver thread runs Python only when a message arrives, and none arrives during the stall under `loadfile`.
  3. An xdist upgrade that changes the 2.0 s poll would silently stale `XDIST_POLL_SECONDS`. Deferred: pinning a third-party source line would be a raw scan.
