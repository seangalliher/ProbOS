# BF-1094 (#2211): three tests that need a child process to start inside 4 to 5 s stop depending on an unloaded host, and the weekly flake-record update lists them

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21: review round 1 (staged tree bad6c00a) found two documentation claims wrong (Q-7's "each probe is red on the old text and green on the new", which P1L is not; Q-3's and D4's "every test drives a real child"); this revision corrects them. No code, count or mutant changes.
**Status:** ready to build after batches A (#1968) and B (#2076) merge. Nothing in this contract was executed while drafting it: no pytest, no python, no probe. **Owning issue:** #2211 (BF-1094). Commit bodies end with `Refs #2211.`; the lost-worker entries cite #1523.
**Base:** main `56a086f07c926b209b76a911ed716eeb11dfa44e`, read in `D:\ProbOS-worktrees\s2`. Batches A and B touch none of this item's files except the four trackers, which the orchestrator re-merges by script (Q-6 and Q-7 anchor on the file headings, above whatever entry comes first).
**Number:** BF-1094, from #2211's enumeration (2026-12-21 04:18Z). No new AD.
**Kind:** two coupled slices in one batch: one review, one gate, one PR (the BF-1087 precedent). Slice 1 is the weekly flake-record step; slice 2 makes the three tests deterministic.
**Estimated size:** 5 blocks in 3 test files (Q-2, Q-2b, Q-3, Q-4, Q-5; about 45 lines changed), 1 count pin (Q-1), 5 record entries added and 3 of them reclassified, 2 tracker blocks.
**Estimated tests:** none new, none removed. Changed: T1 (1 node), T2 (1 node), and the echo dispatch environment that T3 and two other tests in its file share (`:1648`, `:2678`, `:2812`). The record's count pin moves from 45 entries and 54 pairs to 50 and 60.
**Text:** all new text is ASCII. No added prose line (comment, docstring, mechanism string, tracker, commit or PR text, this contract) holds the three banned stems. Existing code names and the record schema's status literals are values, not prose.

## 1. Problem

| Node | Failed | Cause (read on main) |
|---|---|---|
| T1 `tests/test_bf893_process_tree.py::test_in_time_results_are_unchanged` | runs 1 and 2 of #2211 (4 and 8 workers): `the red team's re-run did not answer in time` | step 3 (`:719-721`) passes no deadline, so `_run_verify_sync` takes production's `_RERUN_TIMEOUT_S = 5.0` (`red_team.py:34`, `:487-488`); steps 1 and 2 have 30 s (`:704`; `shell_command.py:68`, `:199`). A start error swallowed at `red_team.py:519-521` cannot be told apart from a timeout: the assertion at `:722` carries no log. |
| T2 `tests/test_issue1417_run_python_child_ownership.py::test_mesh_run_python_cancelled_by_ttl_kills_the_child` | run 2 (8 workers): `assert 0 >= 1` | the premise at `:409-410` needs the child's first beat inside the 4.0 s TTL (`:404`, `:407`); a late child start fails it. The file has no `process_timing` mark. |
| T3 `tests/test_ad1241_mcp_offer_budget.py::test_correction_alias_keeps_current_source_authority_and_loto[registration-missing]` | run 2 (8 workers): alias not offered at `:2869` | the stdio test server did not answer its first request in 5.0 s (`stdio timeout after 5.0s`; `mcp_workbench.py:591` degrade). **Found in this call:** the bound is `register_stdio_server(..., timeout=5.0)` at `:1196`, not `request_timeout=5.0` at `:1190`: `effective_timeout = timeout or self._request_timeout` (`mcp_bridge/bridge.py:133`) feeds `StdioTransport` (`:172`) and `MCPClient` (`:179`), and the transport applies it to every request (`transport.py:333-338`). `start()` only spawns (`transport.py:270-291`), so the server's Python start is charged to its first request. The issue's named repair alone (`request_timeout` to 30) would change nothing. |
| Lost workers `tests/test_ad1391_s6_bf_corpus.py::test_live_manifest_holds_at_its_declared_base`, `tests/test_run_test_gate.py::test_wave_orchestrator_push_requires_matching_receipt_and_remote_commit` | run 2: worker crash after a passed call phase | no cause on record (#2211, last section; #1523). Record only. |

`scripts/gate_flake_record.py --check` (04:23Z, the orchestrator's run) lists six new same-tree pairs on tested tree `4e0d6d2accd62d457cae8856dde2db97ed13ae8a`: these five nodes, T1 twice. The scratch `--write` output (`G:\tmp\flake-oracle-0430`) holds 50 entries and 60 pairs, against 45 and 54 on main.

## 2. Decisions

| # | Question | Options | Chosen, and why |
|---|---|---|---|
| D1 | Record order | (a) C1 writes T1 to T3 as class R, status `open`, issue 2211; C2 moves them to A with the repair. (b) C1 writes them once as A. | **(a)**, the BF-1087 order (its contract, Revision 1: record-only commit first, `R`/`open`/`issue 2173`, then the repair commit moves them). Under (b) C1's record would name a repair its own tree does not hold. |
| D2 | Classes | per the HXI lane's Architect (2026-12-20, recorded on #2211 and #1523) | T1, T2, T3: class A (a test premise that assumed an unloaded host), `repaired_by ["BF-1094"]` (a slice name, as BF-1087 did, because a rebase would change any commit id), issue 2211. Lost workers: class R, record only, issue 1523. |
| D3 | T1 and T2 status | the validator, not the issue's wording | `expected_status` (`gate_flake_record.py:87-91`, checked at `:146-151`): class A is `watch` when marked and `fixed` when not. T1's module carries `pytestmark` (`test_bf893_process_tree.py:68`) and T2's file gains one in C2, so both are `watch` with `marked: true`; T3 is unmarked and `fixed`. #2211's acceptance line ("A, fixed") is read as "class A, repaired"; the precedent is the record's own entry for the test above T1 (`gate-flake-record.json:966-974`: A, watch, marked). |
| D4 | Mark T2's file `process_timing` | (a) module `pytestmark`; (b) the one test; (c) none | **(a)**, as the Architect's consult of 04:25Z asked and as `test_bf893_process_tree.py:66-73` does: the file's child-ownership tests drive real `SubprocessSandbox` children against wall-clock windows (a TTL, a watchdog, 0.5 s and 1 s counting windows). The whole-module mark is intentional grouping, not a claim about every test: of the file's 18 test functions (counted by reading staged tree bad6c00a, 2026-12-21), 8 start a real child (T1 to T5, T7, T8, and T9's `completed` case) and 10 start none (T6, refused before launch, and the nine `LongRunService` unit tests U1 to U9); those 10 run in the serial pass with the others. Consumers checked in section 9 (A5); the effect is scheduling only, and only when the gate runs with `--serial-process-timing`. |
| D5 | T2's cancel | (a) `asyncio.wait_for` on the started handler task, timed at the TTL measured from the handler's start, or 0.1 s after the first beat when that comes later; (b) `task.cancel()`; (c) a constant short window after the beat | **(a)**: the IntentBus TTL is `asyncio.wait_for(handler(intent), timeout=intent.ttl_seconds)` (`mesh/intent.py:1229`), so the test keeps the TTL's own mechanism and its `TimeoutError`; on an unloaded host the cancel lands at 4 s as before. (b) drops the TTL's mechanism; (c) changes the timing on every host. |
| D6 | T3's knob | (a) `request_timeout=30.0` and no per-server `timeout`; (b) `timeout=30.0` at `:1196` only; (c) `request_timeout=30.0` only, as the issue says | **(a)**: one home for the bound, and the issue's named knob becomes the live one. (c) is inert (`bridge.py:133`); (b) leaves two different numbers side by side. The echo environment's three tests never wait on a timeout (A2), so 30 s changes no assertion. |
| D7 | How a check shows each repair without a loaded host | (a) four probes, small pytest plugins written outside the repository and loaded with `-p`, run at C1 (main's test text) and at C2; (b) shipped regression tests | **(a)**. A shipped guard would need a seam in test code or a `?raw` scan that pins the text as shipped. The probes reproduce each failure on demand: a zero production budget (T1), a refused spawn (T1's log), a child that starts 12 s late (T2) and a stdio server whose first answer is 6 s late (T3). |

Heavier designs rejected (one line each): raising `_RERUN_TIMEOUT_S` in production (out of scope by #2211; production behaved as designed); a shared loaded-host helper for all child-start tests (widens past #2211's three nodes); adding T2's mark to `PLACED` in `test_bf1030_process_timing_marker.py:24-31` (that set records BF-1030's marks; the mark's survivor is accepted, section 6).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2211.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

0. **C0, the contract.** Subject: `Build prompt for the loaded-host child start tests and the weekly flake record (#2211)`. Path: `prompts/bf-1094-loaded-host-child-start-tests.md`.
1. **C1, the record** (the profile's weekly Flake record step), on the merged base:
   1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check --gates-dir D:\ProbOS\logs\gates`. It must list exactly the six pairs of section 1 (tree `4e0d6d2a`, the five nodes, T1 twice). Anything more is a hard stop: bring the list to the Architect (the counts below then change).
   2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --write --gates-dir D:\ProbOS\logs\gates`. Expect 50 entries and 60 pairs, the five new ones in the script's unclassified form.
   3. The orchestrator's audit script (outside the repository) loads the record, sets the fields of table R1 (section 4) on the five entries, sets `last_reviewed` to `2026-12-21`, leaves `watch`, `evidence`, `nodeid` and the order unchanged, and writes `json.dumps(record, indent=2, ensure_ascii=False) + "\n"` as UTF-8.
   4. Apply Q-1. Run F1 (section 7). Run probes P1, P1L, P2 and P3 here: this tree holds main's test text (section 5).
   5. Commit. Subject: `The flake record's weekly update: six same-tree pairs on tree 4e0d6d2a (#2211)`. Body: the five nodes; T1 to T3 recorded for #2211, the two lost-worker nodes record only with their evidence on #1523; the count pin moved to 50 entries and 60 pairs. Paths: `docs/development/gate-flake-record.json`, `tests/test_bf1030_flake_record.py`.
2. **C2, the repairs.** Apply Q-2 to Q-5; the audit script sets table R2 on three entries (same writer's format). Run F2 and the probes again (all green except P1L, which must fail with the log in its message); run the mutation campaign (section 6). Subject: `Three child-start tests no longer assume an unloaded host (#2211)`. Paths: `tests/test_bf893_process_tree.py`, `tests/test_issue1417_run_python_child_ownership.py`, `tests/test_ad1241_mcp_offer_budget.py`, `docs/development/gate-flake-record.json`.
3. **C3, the trackers.** Apply Q-6 and Q-7 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: the loaded-host child start tests and the weekly flake record (#2211)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. **One Diff Reviewer round** over C1 to C3 (section 8), then the gate (section 7), then the PR (section 10).

**May not:** edit `src/` (production's `_RERUN_TIMEOUT_S` stays 5.0), `tests/fixtures/echo_mcp_server.py`, any other test of the three files, the record's `watch` object or `schema_notes`, or any entry other than the five.

**Hard stops (to the Architect):** `--check` lists anything beyond the six pairs; a SEARCH that does not match exactly once after normalising line endings (Q-6 and Q-7 anchor on headings and should survive the A and B merges); a probe whose result differs from section 5; a mutant marked killed in section 6 that survives; a focused test red outside the changed nodes.

## 4. The record tables (applied by the orchestrator's script)

**Table R1 (C1).** Five entries. `repaired_by` is `[]` for all five; `evidence` is what `--write` wrote.

| nodeid | class | status | marked | issue |
|---|---|---|---|---|
| `tests/test_ad1241_mcp_offer_budget.py::test_correction_alias_keeps_current_source_authority_and_loto[registration-missing]` | R | open | false | 2211 |
| `tests/test_ad1391_s6_bf_corpus.py::test_live_manifest_holds_at_its_declared_base` | R | open | false | 1523 |
| `tests/test_bf893_process_tree.py::test_in_time_results_are_unchanged` | R | open | true | 2211 |
| `tests/test_issue1417_run_python_child_ownership.py::test_mesh_run_python_cancelled_by_ttl_kills_the_child` | R | open | false | 2211 |
| `tests/test_run_test_gate.py::test_wave_orchestrator_push_requires_matching_receipt_and_remote_commit` | R | open | false | 1523 |

**Table R2 (C2).** Three entries change; the two lost-worker entries stay as R1 wrote them.

| nodeid (short) | class | status | marked | repaired_by | issue |
|---|---|---|---|---|---|
| T3 `...[registration-missing]` | A | fixed | false | `["BF-1094"]` | 2211 |
| T1 `...::test_in_time_results_are_unchanged` | A | watch | true | `["BF-1094"]` | 2211 |
| T2 `...::test_mesh_run_python_cancelled_by_ttl_kills_the_child` | A | watch | true | `["BF-1094"]` | 2211 |

**Mechanism strings** (exact; each is one JSON string; R2's strings replace R1's for T1 to T3).

- **T1, R1:** `Step 3, the red team's re-run of a one-line printer under PowerShell, returned None in both red runs of tree 4e0d6d2a (4 and 8 workers, on a host whose kernel paged pool had reached 31.7 GB) and passed after the host's restart. It ran under production's 5 s budget (_RERUN_TIMEOUT_S) while steps 1 and 2 have 30 s, and a swallowed start error was not told apart from the deadline passing, because the assertion carried no log. To be made deterministic by #2211.`
- **T1, R2:** `Step 3, the red team's re-run of a one-line printer under PowerShell, returned None in both red runs of tree 4e0d6d2a (4 and 8 workers, on a host whose kernel paged pool had reached 31.7 GB) and passed after the host's restart. It ran under production's 5 s budget (_RERUN_TIMEOUT_S) while steps 1 and 2 have 30 s, and a swallowed start error was not told apart from the deadline passing, because the assertion carried no log. BF-1094 (#2211) gives step 3 its own 30 s deadline and puts the debug log of probos.agents.red_team in its failure message, as b699097a did for the control of the test above it; production's budget is unchanged and the test stays marked (the module's process_timing pytestmark).`
- **T2, R1:** `The run_python child wrote no beat inside the message's 4.0 s TTL at 8 workers on the loaded host of tree 4e0d6d2a (assert 0 >= 1, after 5.914 s) and passed at 4 workers and after the host's restart. BF-951 (#1523) had widened that start window once. Whether the child started late or never launched is not established: the assertions after the premise never ran. To be made deterministic by #2211.`
- **T2, R2:** `The run_python child wrote no beat inside the message's 4.0 s TTL at 8 workers on the loaded host of tree 4e0d6d2a (assert 0 >= 1, after 5.914 s) and passed at 4 workers and after the host's restart. BF-951 (#1523) had widened that start window once. Whether the child started late or never launched is not established: the assertions after the premise never ran. BF-1094 (#2211) applies the TTL's cancel (asyncio.wait_for, as the IntentBus does) only after the child's first beat, at the TTL measured from the handler's start or 0.1 s after that beat, so a late start cannot fail the premise, and marks the file process_timing.`
- **T3, R1:** `The stdio test server did not answer its first request inside 5.0 s at 8 workers on the loaded host of tree 4e0d6d2a (MCPProtocolError: stdio timeout after 5.0s, then the AD-1019c list_tools degrade warning), so find_mcp_tool offered nothing and the alias assertion of step 1 failed; it passed at 4 workers and after the host's restart. The product behaved as designed. To be made deterministic by #2211.`
- **T3, R2:** `The stdio test server did not answer its first request inside 5.0 s at 8 workers on the loaded host of tree 4e0d6d2a (MCPProtocolError: stdio timeout after 5.0s, then the AD-1019c list_tools degrade warning), so find_mcp_tool offered nothing and the alias assertion of step 1 failed; it passed at 4 workers and after the host's restart. The product behaved as designed. BF-1094 (#2211) gives the echo dispatch environment's bridge request_timeout=30.0 and passes no per-server timeout, because register_stdio_server's own timeout (5.0 here) overrode request_timeout for every stdio request (mcp_bridge/bridge.py:133).`
- **Lost worker, s6 corpus (R1 = R2):** `Lost worker at 8 workers on the loaded host of tree 4e0d6d2a (run 2 of #2211): the JUnit report holds the node twice, as the crash item (0.003 s) and as a passed test case (43.555 s), so the call phase passed and worker gw5 died after it. The gate log has no Fatal Python, Windows fatal exception, pytest-timeout banner or MemoryError, and the host's Application and System logs for 21:09 to 23:00Z hold no crash or resource-exhaustion record. It passed at 8 workers after the host's restart (13.3 s). Not repaired: record only; evidence on #1523.`
- **Lost worker, wrapper push test (R1 = R2):** `Lost worker at 8 workers on the loaded host of tree 4e0d6d2a (run 2 of #2211): the JUnit report holds the node twice, as the crash item (0.002 s) and as a passed test case (36.406 s), so the call phase passed and worker gw1 died after it. The gate log has no Fatal Python, Windows fatal exception, pytest-timeout banner or MemoryError, and the host's Application and System logs for 21:09 to 23:00Z hold no crash or resource-exhaustion record. It passed at 8 workers after the host's restart (10.1 s). Not repaired: record only; evidence on #1523.`

**Expected record counts:** after C1, 50 entries and 60 pairs (5 entries and 6 pairs added); after C2, the same counts. `validate_record` returns `[]` at both commits; nodeids stay sorted (`tests/test_bf1030_flake_record.py:344`); every entry whose status is `open` names an issue (`:345`: the two R entries name 1523; at C1 T1 to T3 name 2211).

## 5. Checks: probes (outside the repository, not committed)

The orchestrator writes four plugin files into its audit directory (outside the repository), puts that directory on `PYTHONPATH` for the probe commands only, and runs each probe at C1 (main's test text) and at C2. The probes change the program under test in-process; none edits a repository file, and none is staged.

Probe P1, file `bf1094_probe_rerun_budget.py` (production's re-run budget is zero, so any call without its own deadline gets None at once, `red_team.py:487-490`):

```python
"""BF-1094 probe P1: the red team's production re-run budget is zero."""

import pytest


@pytest.fixture(autouse=True)
def _bf1094_rerun_budget_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("probos.agents.red_team._RERUN_TIMEOUT_S", 0.0)
```

Probe P1L, file `bf1094_probe_rerun_spawn_refused.py` (the re-run's spawn raises, so `_run_verify_sync` logs `Subprocess failed` at DEBUG and returns None, `red_team.py:519-521`; no process is started, so nothing is left suspended):

```python
"""BF-1094 probe P1L: the red team's re-run cannot start its shell."""

import subprocess
from types import SimpleNamespace
from typing import Any

import pytest


def _refuse(*args: Any, **kwargs: Any) -> Any:
    raise OSError("bf1094 probe: spawn refused")


@pytest.fixture(autouse=True)
def _bf1094_rerun_spawn_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "probos.agents.red_team.subprocess",
        SimpleNamespace(Popen=_refuse, PIPE=subprocess.PIPE, TimeoutExpired=subprocess.TimeoutExpired),
    )
```

Probe P2, file `bf1094_probe_late_child.py` (the run_python child sleeps 12 s before its first beat: later than the 4 s TTL and than `wait_for_beats`' default 10 s, earlier than the repaired 30 s):

```python
"""BF-1094 probe P2: the run_python child starts its beats 12 s late."""

import sys
from pathlib import Path

import pytest

_MODULE = "tests.test_issue1417_run_python_child_ownership"


@pytest.fixture(autouse=True)
def _bf1094_late_child(monkeypatch: pytest.MonkeyPatch) -> None:
    module = sys.modules.get(_MODULE)
    if module is None:
        return
    original = module._Child.__init__

    def late(self: object, root: Path, beats: int) -> None:
        original(self, root, beats)
        self.code = "import time\ntime.sleep(12.0)\n" + self.code

    monkeypatch.setattr(module._Child, "__init__", late)
```

Probe P3, file `bf1094_probe_slow_first_answer.py` (each stdio transport's first answer arrives 6 s late, inside the `wait_for` that applies the transport's timeout, `transport.py:333-335`: the stand-in for a server's slow Python start):

```python
"""BF-1094 probe P3: each stdio MCP transport's first answer arrives 6 s late."""

import asyncio
from typing import Any

import pytest


@pytest.fixture(autouse=True)
def _bf1094_slow_first_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.integrations.mcp_bridge.transport import StdioTransport

    original = StdioTransport._read_matching
    answered: set[int] = set()

    async def first_late(self: StdioTransport, want_id: Any) -> dict:
        if id(self) not in answered:
            answered.add(id(self))
            await asyncio.sleep(6.0)
        return await original(self, want_id)

    monkeypatch.setattr(StdioTransport, "_read_matching", first_late)
```

Commands (PowerShell; `<audit>` is the orchestrator's audit directory):

```text
$env:PYTHONPATH = "<audit>"
d:/ProbOS/.venv/Scripts/pytest.exe -p bf1094_probe_rerun_budget "tests/test_bf893_process_tree.py::test_in_time_results_are_unchanged" -q -n 0
d:/ProbOS/.venv/Scripts/pytest.exe -p bf1094_probe_rerun_spawn_refused "tests/test_bf893_process_tree.py::test_in_time_results_are_unchanged" -q -n 0
d:/ProbOS/.venv/Scripts/pytest.exe -p bf1094_probe_late_child "tests/test_issue1417_run_python_child_ownership.py::test_mesh_run_python_cancelled_by_ttl_kills_the_child" -q -n 0
d:/ProbOS/.venv/Scripts/pytest.exe -p bf1094_probe_slow_first_answer "tests/test_ad1241_mcp_offer_budget.py::test_correction_alias_keeps_current_source_authority_and_loto[registration-missing]" -q -n 0
Remove-Item Env:PYTHONPATH
```

| Probe | At C1 (main's test text) | At C2 (repaired text) |
|---|---|---|
| P1 | **red**: `the red team's re-run did not answer in time` (run 1 and 2's failure) | **green**: step 3 carries its own deadline |
| P1L | red; the message holds neither `Subprocess failed` nor `bf1094 probe: spawn refused` | red (expected: the probe breaks the spawn); the message holds **both** strings |
| P2 | **red**: `assert 0 >= 1` at the premise (run 2's failure) | **green**: the cancel waits for the first beat; the cancellation assertions still run and pass |
| P3 | **red**: the alias is not offered at `:2869`, `stdio timeout after 5.0s` in the log (run 2's failure) | **green**: the first answer arrives inside 30 s |

The unprobed runs (F2) show the repairs change no verdict on an unloaded host. **Campaign of record:** record the C2 tree id and the sha256 of the three test files with the probe results; a later Builder whose files match does not repeat P1 to P3 or section 6.

## 6. Mutation table (run on the C2 tree; each mutant alone, then reverted)

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M1 | Q-2 | step 3's `time.monotonic() + 30.0` argument removed | P1 (red at the re-run assertion) |
| M2 | Q-2 | `{caplog.text!r}` removed from the message | P1L (message lacks `Subprocess failed`) |
| M3 | Q-2 | `caplog.set_level(...)` removed | P1L (the DEBUG record is not captured: no `log_level` is set in `pyproject.toml`) |
| M4 | Q-4 | `await child.wait_for_beats(1, timeout=30.0)` removed | P2 (`assert 0 >= 1`) |
| M5 | Q-4 | `timeout=30.0` dropped (the default 10 s) | P2 (`premise: the child never reached 1 beats`) |
| M6 | Q-4 | `asyncio.wait_for(handler, ...)` becomes `asyncio.wait_for(asyncio.shield(handler), ...)` | T2 itself, no probe (`handler.cancelled()` is false and the child keeps beating): the cancellation path is still asserted |
| M7 | Q-3 | the `pytestmark` removed | none: survives, accepted (the mark only schedules the file in a `--serial-process-timing` run; section 2, D4) |
| M8 | Q-5 | `request_timeout=30.0` back to `5.0` | P3 |
| M9 | Q-5 | `timeout=5.0` restored in `register_stdio_server(...)` | P3 |
| M10 | R2 | T3's entry gets `marked: true` (status kept) | `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed` (class A marked implies `watch`) |
| M11 | Q-1 | the pin left at 45 and 54 | the same test |

10 of 11 expected killed; M7 is the one accepted survivor.

## 7. Focused commands, gate

Single-process windows, from the worktree root:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py -q -n 0`
- **F2 (C2):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf893_process_tree.py tests/test_issue1417_run_python_child_ownership.py tests/test_ad1241_mcp_offer_budget.py tests/test_bf1030_flake_record.py tests/test_bf1030_process_timing_marker.py tests/test_ad1391_serial_pass.py -q -n 0`
- **F3 (C3):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`
- `git diff --check` before each commit.

Why these: the three changed files; the record's committed-record test; the mark's guard (`test_bf1030_process_timing_marker.py`: a literal `reason=`, `PLACED` a subset, `:100-112`); the serial pass's tests (the mark's main consumer, `run_test_gate.py:1478-1547`); the ledger and layout tests for the trackers. No production file changes, so no production neighbour is run.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1094 --receipt logs/gates/bf-1094.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. #2211's acceptance: each repaired test passes in that whole gate at the lane's worker count.

## 8. Review brief (one round over C1 to C3)

"Two slices of #2211. (1) The weekly flake-record step adds five entries (six pairs, tree 4e0d6d2a) and moves the count pin to 50 and 60. (2) Three tests stop depending on an unloaded host: T1's red team re-run gets its own 30 s deadline and its log in the failure message; T2 waits for the child's first beat before the TTL's cancel and its file is marked process_timing; T3's echo environment gives its stdio bridge 30 s through request_timeout and passes no per-server timeout. Verify: each test still asserts what it asserted before (T1 the in-time results of all three paths; T2 that cancelling the handler stops the child, records one cancelled, launched run and settles the service; T3 the alias's source authority), and only its start-up premise changed; T2's cancel is asyncio.wait_for on the handler, as mesh/intent.py:1229 applies the TTL, and on an unloaded host it lands at 4 s; T3's bound is the value that reaches StdioTransport (mcp_bridge/bridge.py:133, :172, :179); the record equals the writer's format, validates, stays sorted, changes no entry but the five and no watch or schema_notes text, and each entry's class, status and marked agree with gate_flake_record.py:87-151 and with the mark actually present in its file at that commit; no file under src/ or tests/fixtures/ changed; the trackers and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:**
- **The record's readers:** `scripts/gate_flake_record.py` (`validate_record`, `--check`, `--write`); the wrapper's `_flake_listed` (`run_test_gate.py:1986-1999`, membership by nodeid only, status ignored) and its manifest field `flake_listed`, read by `scripts/nightly_gate.py:557`, `scripts/nightly_status.py:86`, `:307`, `:728-735` (prints `(flake-listed)`) and `scripts/nightly_bisect.py:196-201` (a listed failure is never a bisect target; this applies to the five nodes from C1 on, as intended for a recorded flake); `tests/test_bf1030_flake_record.py:336-346`.
- **The gate wrapper and the mark's consumers:** `run_test_gate.py`'s serial pass (`_SERIAL_MARKER`, `:123`; deselection and partition proof `:1625-1650`, `:1733-1745`), `scripts/_gate_pytest_plugin.py:24`, `scripts/select_tests.py:434` (map capture's serial pass), and the guard `tests/test_bf1030_process_timing_marker.py`.
- **The three tests' other readers:** `tests/test_bf1030_process_timing_marker.py:25` (T1's module scope stays marked); `tests/fixtures/file_durations.json:1367` (a duration key for T2's file; unchanged); the two other tests of the echo environment (`test_ad1241_mcp_offer_budget.py:1648`, `:2678`).

## 9. Implementation

### Q-1: `tests/test_bf1030_flake_record.py` (base `:341-343`; commit C1)

SEARCH:
```python
    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 45 and sum(len(entry["evidence"]) for entry in entries) == 54
```
REPLACE:
```python
    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 50 and sum(len(entry["evidence"]) for entry in entries) == 60
```

### Q-2: `tests/test_bf893_process_tree.py` (base `:694-725`, the whole test; commit C2)

SEARCH:
```python
@pytest.mark.timeout(90)
async def test_in_time_results_are_unchanged(tmp_path: Path) -> None:
    """A command that finishes in time returns exactly what it returned before BF-893. Kills M19 (Windows).

    If the suspended child were never resumed (M19) each call would time out instead of answering.
    """
    printer = tmp_path / "printer.py"
```
REPLACE:
```python
@pytest.mark.timeout(90)
async def test_in_time_results_are_unchanged(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """A command that finishes in time returns exactly what it returned before BF-893. Kills M19 (Windows).

    If the suspended child were never resumed (M19) each call would time out instead of answering.
    """
    caplog.set_level(logging.DEBUG, logger="probos.agents.red_team")
    printer = tmp_path / "printer.py"
```

### Q-3: `tests/test_issue1417_run_python_child_ownership.py` (base `:44-48`; commit C2)

SEARCH:
```python
_LONG_RUNS_LOGGER = "probos.execution.long_runs"
_CONTEXT = {"agent_id": "issue1417-agent", "thread_id": ""}


@pytest.fixture(scope="module", autouse=True)
```
REPLACE:
```python
_LONG_RUNS_LOGGER = "probos.execution.long_runs"
_CONTEXT = {"agent_id": "issue1417-agent", "thread_id": ""}

# BF-1094 (#2211): the mark covers the whole module on purpose. Its child-ownership tests start real run_python
# children against wall-clock windows; its tests that start no child (the LongRunService unit tests, the refused
# launch) are scheduled with them, so the file is one unit for AD-1391's serial pass, as
# tests/test_bf893_process_tree.py is.
pytestmark = pytest.mark.process_timing(
    reason=(
        "#1417/BF-951: real run_python children must start and beat inside wall-clock windows (a 4 s TTL, a "
        "watchdog deadline, 0.5 s and 1 s counting windows) on the host's scheduler"
    )
)


@pytest.fixture(scope="module", autouse=True)
```

### Q-4: `tests/test_issue1417_run_python_child_ownership.py` (base `:397-421`, the whole test; commit C2)

SEARCH:
```python
async def test_mesh_run_python_cancelled_by_ttl_kills_the_child(tmp_path: Path) -> None:
    service = LongRunService()
    audit = _Audit()
    agent = _mesh_agent(tmp_path, service, audit, agent_id="cr-t3")
    # BF-951 (#1523): the child has 4 s to start before the TTL cancels its handler, and 150 beats
    # (about 15 s) keep it running well past the counts below.
    child = _Child(tmp_path, 150)
    msg = IntentMessage(intent="run_python", params={"code": child.code, "timeout": 60}, ttl_seconds=4.0)
    try:
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(agent.handle_intent(msg), msg.ttl_seconds)
        cancelled_at = time.monotonic()
        # Premise: the child was running when the TTL cancelled its handler.
        assert child.beats() >= 1
        first, second = await child.counts_after(cancelled_at)
        # Before #1417 the child outlived its handler (P-3: 10 -> 20).
        assert first == second < child.total
        records = audit.code_execution()
        assert len(records) == 1
        assert records[0]["error_type"] == "cancelled"
        assert records[0]["launch_state"] == "launched"
        assert await service.wait_settled(0.01) is True
    finally:
        service.close("cleanup")
        await child.stop()
```
REPLACE:
```python
async def test_mesh_run_python_cancelled_by_ttl_kills_the_child(tmp_path: Path) -> None:
    service = LongRunService()
    audit = _Audit()
    agent = _mesh_agent(tmp_path, service, audit, agent_id="cr-t3")
    # 150 beats (about 15 s) keep the child running well past the counts below.
    child = _Child(tmp_path, 150)
    msg = IntentMessage(intent="run_python", params={"code": child.code, "timeout": 60}, ttl_seconds=4.0)
    started = time.monotonic()
    handler = asyncio.create_task(agent.handle_intent(msg))
    try:
        # BF-1094 (#2211): the TTL's cancel waits for the child's first beat, so a child that starts late on a loaded
        # host cannot fail the premise (BF-951, #1523, had widened its 4 s start window once). The cancel is the
        # IntentBus TTL's own, asyncio.wait_for (mesh/intent.py), at the TTL measured from the handler's start, or
        # 0.1 s after the first beat when that comes later.
        await child.wait_for_beats(1, timeout=30.0)
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(handler, max(msg.ttl_seconds - (time.monotonic() - started), 0.1))
        cancelled_at = time.monotonic()
        assert handler.cancelled(), "the TTL's timeout cancelled the handler"
        # Premise: the child was running when the TTL cancelled its handler.
        assert child.beats() >= 1
        first, second = await child.counts_after(cancelled_at)
        # Before #1417 the child outlived its handler (P-3: 10 -> 20).
        assert first == second < child.total
        records = audit.code_execution()
        assert len(records) == 1
        assert records[0]["error_type"] == "cancelled"
        assert records[0]["launch_state"] == "launched"
        assert await service.wait_settled(0.01) is True
    finally:
        if not handler.done():
            handler.cancel()
        await _settle(handler)
        service.close("cleanup")
        await child.stop()
```

Note on Q-2: only the signature and the first body line change in this block; step 3 changes in Q-2b below. They are two blocks because the test's body between them is unchanged and long.

### Q-2b: `tests/test_bf893_process_tree.py` (base `:719-722`; commit C2)

SEARCH:
```python
    rerun = await asyncio.to_thread(
        RedTeamAgent._run_verify_sync, _printer_command(printer, powershell=_ON_WINDOWS), build_command_env(),
    )
    assert rerun is not None, "the red team's re-run did not answer in time"
```
REPLACE:
```python
    # BF-1094 (#2211): the re-run has its own 30 s deadline, as steps 1 and 2 and the control of the test above have.
    # Production's 5 s budget (_RERUN_TIMEOUT_S) is not what this test asserts, and a PowerShell start on a loaded
    # host outlasted it in two gates; a child never resumed (M19) still times out at any deadline.
    rerun = await asyncio.to_thread(
        RedTeamAgent._run_verify_sync, _printer_command(printer, powershell=_ON_WINDOWS), build_command_env(),
        time.monotonic() + 30.0,
    )
    # None is the deadline passing (the timeout path logs nothing: an empty log) or an exception _run_verify_sync
    # swallowed (its traceback is in the log, at DEBUG).
    assert rerun is not None, (
        f"the red team's re-run did not answer in time or failed; log of probos.agents.red_team: {caplog.text!r}"
    )
```

### Q-5: `tests/test_ad1241_mcp_offer_budget.py` (base `:1186-1197`; commit C2)

SEARCH:
```python
        if echo:
            fixture = Path(__file__).parent / "fixtures" / "echo_mcp_server.py"
            assert fixture.is_file()
            bridge = MCPBridge(
                request_timeout=5.0, stdio_enabled=True,
                command_allowlist=[sys.executable],
            )
            cleanup.push_async_callback(bridge.close_all)
            assert await bridge.register_stdio_server(
                name="offline", command=sys.executable, args=[str(fixture)],
                env={}, cwd="", timeout=5.0,
            ) is True
```
REPLACE:
```python
        if echo:
            fixture = Path(__file__).parent / "fixtures" / "echo_mcp_server.py"
            assert fixture.is_file()
            # BF-1094 (#2211): 30 s for each answer of the stdio server, the first included, which waits on a Python
            # start (a loaded host took more than 5 s). register_stdio_server's own timeout would override this for
            # every stdio request of the client (mcp_bridge/bridge.py), so the call below passes none. No test of
            # this environment waits on a timeout.
            bridge = MCPBridge(
                request_timeout=30.0, stdio_enabled=True,
                command_allowlist=[sys.executable],
            )
            cleanup.push_async_callback(bridge.close_all)
            assert await bridge.register_stdio_server(
                name="offline", command=sys.executable, args=[str(fixture)],
                env={}, cwd="",
            ) is True
```

### Q-6: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1094 (YYYY-MM-DD), #2211 -- three tests that needed a child process to start inside 4 to 5 s no longer assume an unloaded host, and the weekly flake-record update lists the six same-tree pairs of tree 4e0d6d2a.**
- **Cause.** On a host whose kernel paged pool had grown to 31.7 GB, the HXI wave's gate went red twice on an unchanged tree. Three tests each waited on a start window of 4 to 5 s: the red team re-run's production 5 s budget, a 4 s TTL before the run_python child's first beat, and a stdio server's first answer inside 5 s (set by `register_stdio_server`'s own timeout, which overrides the bridge's `request_timeout`).
- **Change.** The re-run gets its own 30 s deadline and its debug log in the failure message; the TTL's cancel, still `asyncio.wait_for`, waits for the first beat, and the file is marked `process_timing`; the echo environment's bridge has 30 s through `request_timeout` alone. The flake record holds 50 entries and 60 pairs: the three as class A repaired by this slice, and two lost-worker nodes as record only with their evidence on #1523. Production code is unchanged. Contract `prompts/bf-1094-loaded-host-child-start-tests.md`.
- **The Captain sees.** These three nodes no longer turn a gate red on a loaded host, and a nightly that fails one of the five shows it as flake-listed.

```

### Q-7: `DECISIONS.md` (base `:9-12`; the entry goes above whatever `### ` heading is first; commit C3)

SEARCH:
```markdown
---

## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
---

## Era V — Civilization (Phases 31-36)

### BF-1094 -- a test's start-up premise gets its own deadline, and checks without a loaded host reproduce each failure (YYYY-MM-DD, #2211)
- **The rule.** A test that needs a child process to start asserts its property, not the start time: it waits for the child's own sign of life, or gives the start a deadline of its own, and keeps production's timeouts out of its premise. A repair of such a test is shown by a probe that reproduces the failure on demand (a zero budget, a late child, a late first answer), not by waiting for a loaded host.
- **Why.** The host's leak is repaired by a Windows update, so the failures of #2211 cannot be reproduced by waiting; probes P1, P2 and P3 are red on the old test text and green on the new one. Probe P1L refuses the re-run's spawn, so it is red on both by design; it shows that the cause (`Subprocess failed` and the refusal) is in the failure message after the change and not before.
- **Limits.** Three nodes only; production's re-run budget stays 5 s; the probes live outside the repository and are run once, as the campaign of record.

```

## 10. PR body paragraph

> **BF-1094 (#2211): the loaded-host child start tests and the weekly flake record.** Two commits in order: the weekly flake-record update (five entries and six same-tree pairs from tree 4e0d6d2a; the count pin moves to 50 and 60), then the repairs. `test_in_time_results_are_unchanged` gives the red team's re-run its own 30 s deadline and its debug log in the failure message; `test_mesh_run_python_cancelled_by_ttl_kills_the_child` applies the TTL's cancel (`asyncio.wait_for`, as the IntentBus does) after the child's first beat, and its file is marked `process_timing`; the echo dispatch environment of `test_ad1241_mcp_offer_budget.py` gives its stdio bridge 30 s through `request_timeout`, because `register_stdio_server`'s own timeout had overridden it. Each repair is shown by a probe that is red on the old test text and green on the new; no production code changes. The two lost-worker nodes of the same run are record only (#1523). Refs #2211.

## 11. What this does not change

- Production: `src/` is untouched (`RedTeamAgent._RERUN_TIMEOUT_S` stays 5.0; the MCP bridge, transport and workbench, the IntentBus, `CodeRunnerAgent`).
- `tests/fixtures/echo_mcp_server.py`; the other tests of the three files (except that the echo environment's 30 s also serves `:1648` and `:2678`, and T2's file mark schedules its other tests in a serial pass run); the preload test's own bridge at `test_ad1241_mcp_offer_budget.py:860-876` (still 5.0 s; considered for the same treatment and left out, as #2211 scopes the item to its three nodes).
- The record's `watch` object, `schema_notes` and every other entry; `scripts/gate_flake_record.py`; the wrapper, the nightly scripts and the manifest schema.
- **Shared files:** the flake record is read by the gate wrapper and the nightly scripts (section 8): only five entries are added. `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-6) and `DECISIONS.md` (Q-7); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (the Bug Tracker holds no BF-108x or BF-109x rows on main). No new AD.

## 13. Acceptance criteria

- [ ] C1: `--check` listed exactly the six pairs; the record holds 50 entries and 60 pairs; F1 green.
- [ ] Probes as section 5 states, at C1 and at C2, results recorded with the C2 tree id and the three files' sha256.
- [ ] M1 to M11 as section 6 states (M7 the one survivor).
- [ ] F2 and F3 green; `gen_ad_ledger.py --check` current.
- [ ] Each repaired test passes in the batch's whole gate at the lane's worker count (#2211).
- [ ] No file under `src/` or `tests/fixtures/` changed; no record entry other than the five changed.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Test-only change; each test keeps its property and loses only a start-time premise; no shared mutable state (T2's task is awaited or cancelled and settled in `finally`, never left running); no private attribute across a module boundary beyond what the tests already read (`_run_verify_sync`, `_RERUN_TIMEOUT_S` in the probe only); DRY: `_settle`, `wait_for_beats` and the control's log pattern (`test_bf893_process_tree.py:665`, `:677-679`) are reused.

**Counts for the build script:** 8 `Q-` headings (Q-1, Q-2, Q-2b, Q-3, Q-4, Q-5, Q-6, Q-7) and 8 SEARCH/REPLACE blocks, no new file. Staged paths: code and tests 5 (`tests/test_bf1030_flake_record.py`, `docs/development/gate-flake-record.json`, `tests/test_bf893_process_tree.py`, `tests/test_issue1417_run_python_child_ownership.py`, `tests/test_ad1241_mcp_offer_budget.py`); trackers 4. Record: 50 entries and 60 pairs after C1 and after C2. Probe files: 4, outside the repository.

## 14. Verified Against Codebase (2026-12-21; main `56a086f` as read in `D:\ProbOS-worktrees\s2`)

```
tests/test_bf893_process_tree.py:44,50       import logging / import time
tests/test_bf893_process_tree.py:66-73       BF-1030 comment; pytestmark = pytest.mark.process_timing(reason=(...))
tests/test_bf893_process_tree.py:655-691     test_red_team_rerun_timeout_ends_the_grandchild: caplog param :657, set_level :665, control 30 s :670-674, log in message :677-679
tests/test_bf893_process_tree.py:694-725     test_in_time_results_are_unchanged: step 1 "timeout": 30 :704, step 2 :711-717, step 3 :719-721 (no deadline), assertion :722
src/probos/agents/red_team.py:7-9            import subprocess / import sys / import time
src/probos/agents/red_team.py:34             _RERUN_TIMEOUT_S = 5.0
src/probos/agents/red_team.py:475-521        _run_verify_sync(command, env, deadline=None, slot=None); :487-488 default deadline; :489-490 past deadline -> None; :494 subprocess.Popen; :519-521 logger.debug("Subprocess failed", exc_info=True); return None
src/probos/agents/shell_command.py:68,199    DEFAULT_TIMEOUT: float = 30.0 / deadline = time.monotonic() + self.DEFAULT_TIMEOUT
tests/test_issue1417_run_python_child_ownership.py:44-48    _LONG_RUNS_LOGGER, _CONTEXT, blank lines, @pytest.fixture(scope="module", autouse=True)
tests/test_issue1417_run_python_child_ownership.py:89-97    beats(); wait_for_beats(count=3, *, timeout=10.0) asserts "premise: the child never reached {count} beats"
tests/test_issue1417_run_python_child_ownership.py:99-104   counts_after(moment): +0.5 s, then 1 s
tests/test_issue1417_run_python_child_ownership.py:125-135  _settle(task): bounded wait, cancel, retrieve exception
tests/test_issue1417_run_python_child_ownership.py:397-421  test_mesh_run_python_cancelled_by_ttl_kills_the_child (ttl_seconds=4.0 :404; wait_for :407; premise :409-410; records :414-417)
src/probos/mesh/intent.py:1229                return await asyncio.wait_for(handler(intent), timeout=intent.ttl_seconds)
src/probos/agents/code_runner.py:155          async def handle_intent(...); no current_task use in code_runner.py or execution/
tests/test_ad1241_mcp_offer_budget.py:1171-1197  _dispatch_environment; echo branch :1186-1197 (request_timeout=5.0 :1190; timeout=5.0 :1196)
tests/test_ad1241_mcp_offer_budget.py:1251-1254  echo_dispatch_env definition; users :1648, :2678, :2812
tests/test_ad1241_mcp_offer_budget.py:2806-2869  the parametrized test; registration-missing mutate :2848-2849; alias assertion :2869
tests/test_ad1241_mcp_offer_budget.py:860-876    the preload test's own bridge (request_timeout=5.0, timeout=5.0), not the echo environment
src/probos/integrations/mcp_bridge/bridge.py:48,55  request_timeout: float = 30.0 / self._request_timeout
src/probos/integrations/mcp_bridge/bridge.py:133    effective_timeout = timeout or self._request_timeout
src/probos/integrations/mcp_bridge/bridge.py:167-182 StdioTransport(timeout=effective_timeout) / MCPClient(timeout=effective_timeout) / await transport.start()
src/probos/integrations/mcp_bridge/transport.py:270-291  start(): create_subprocess_exec and the stderr drain only
src/probos/integrations/mcp_bridge/transport.py:333-338  wait_for(self._read_matching(want_id), timeout=self._timeout) / "stdio timeout after {self._timeout}s"
src/probos/integrations/mcp_bridge/transport.py:347      async def _read_matching(self, want_id: Any) -> dict:
src/probos/cognitive/mcp_workbench.py:591     "AD-1019c: list_tools failed for MCP server %s; treating as no "
tests/fixtures/echo_mcp_server.py:12,86,95-99  "slow" never responds (tools/call only)
scripts/gate_flake_record.py:44              NEW_ENTRY_MECHANISM = "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it"
scripts/gate_flake_record.py:87-91           expected_status: R open; else watch when marked, else fixed
scripts/gate_flake_record.py:146-159         status agrees with class and marked; class B must be marked; A and C name repaired_by
docs/development/gate-flake-record.json:3    "last_reviewed": "2026-12-16"
docs/development/gate-flake-record.json:9    status and class rules (schema_notes)
docs/development/gate-flake-record.json:966-974  test_red_team_rerun_timeout_ends_the_grandchild: watch, A, marked true, repaired_by ["b699097a"], issue 1523
docs/development/gate-flake-record.json:411-419  a BF-1087 entry: fixed, C, repaired_by ["BF-1087"], issue 2173
tests/test_bf1030_flake_record.py:336-346    committed record: valid, writer's format :342, counts 45/54 :343, sorted :344, open entries name an issue :345
tests/test_bf1030_process_timing_marker.py:24-31,100-112  PLACED (T1's module listed); reason must be a literal; PLACED <= found
pyproject.toml:9,181,190,196,201             requires-python >=3.12; asyncio_mode auto; timeout = 180; addopts -n 16 --dist=loadfile; process_timing registered; no log_level
scripts/run_test_gate.py:123,1478-1547,1625-1650,1733-1745  _SERIAL_MARKER and the serial pass's marked-node checks
scripts/run_test_gate.py:1947,1986-1999      _FLAKE_RECORD; _flake_listed: nodeid membership only
scripts/_gate_pytest_plugin.py:24; scripts/select_tests.py:434   the marker's other readers
scripts/nightly_gate.py:557; scripts/nightly_status.py:86,307,728-735; scripts/nightly_bisect.py:196-201   flake_listed readers
scripts/gen_ad_ledger.py:126-132             _STATUS_PATTERNS (retired, superseded, deferred, shipped, allocated-open word groups)
PROGRESS.md:1-3                              # ProbOS Progress / blank / **AD-1428 S3b ...
DECISIONS.md:9-13                            --- / blank / ## Era V — Civilization (Phases 31-36) / blank / ### AD-1428 S3b ...
D:\ProbOS\prompts\bf-1087-...md:280,290-291,415,569   record-only commit first (R, open, issue 2173), then the repair moves entries; repaired_by a slice name
G:\tmp\flake-oracle-0430\...\gate-flake-record.json:237-265,687-714,1023-1069,1453-1480   the --write output for four of the five nodes (failure texts, trees, manifests); the wrapper push node at :1623-1639
```

## 15. Absence Verified (2026-12-21)

```
A1  CLAIM: no test or script pins the text of the three changed tests
    RUN:   Grep "issue1417_run_python|test_in_time_results_are_unchanged|test_correction_alias_keeps_current|cancelled_by_ttl" in the s2 tree (prompts excluded)
    FOUND: the tests themselves; tests/fixtures/file_durations.json:1367 (a duration key); PROGRESS.md:1517, DECISIONS.md:14111 (history)
    RUN:   Grep "test_ad1241_mcp_offer_budget|test_bf893_process_tree\.py|echo_mcp_server" in tests/ and scripts/
    FOUND: test_bf1030_process_timing_marker.py (PLACED, T1's module scope, kept), the server's other users (not changed)
    HOLDS: yes

A2  CLAIM: no test of the echo dispatch environment waits on a timeout
    RUN:   Grep '"slow"|slow|timed out|timeout' in tests/test_ad1241_mcp_offer_budget.py
    FOUND: :570, :576, :2456, :2461 (asyncio.wait_for on test events); :852 (the preload test's tool list); :861, :875 (its own bridge); :1190, :1196
    HOLDS: yes; "slow" is never called in the echo environment

A3  CLAIM: the flake record's `marked` field is not checked against the source's marks
    RUN:   Grep "marked" in tests/test_bf1030_flake_record.py; read scripts/gate_flake_record.py:124-169
    FOUND: test records only (:86, :115, :208, :305-309); the validator checks type and the class rules
    HOLDS: yes; the contract still sets it truthfully at each commit

A4  CLAIM: the gate's flake_listed reads nodeids only
    RUN:   Read scripts/run_test_gate.py:1986-1999
    FOUND: listed = {entry["nodeid"] for entry in record["entries"]}
    HOLDS: yes; adding entries lists them whatever their status

A5  CLAIM: marking T2's file breaks no consumer
    RUN:   Grep "process_timing" across the s2 tree (35 files); Read tests/test_bf1030_process_timing_marker.py:1-116
    FOUND: the guard needs a literal reason= and PLACED <= found; the wrapper's serial pass and map capture select by mark; gate_flake_record.py:149 (class B rule; T2 is class A)
    HOLDS: yes; T2's file adds about 21 s (file_durations.json:1367) to a --serial-process-timing run's serial pass

A6  CLAIM: no BF-1094 text exists on main
    RUN:   Glob prompts/bf-1094* in this worktree; the issue's enumeration (2026-12-21 04:18Z)
    FOUND: none before this file
    HOLDS: yes for this worktree and main
```

## 16. Prior Art and Blind Spots

- **Internal.** b699097a (the control of the test above T1: its own 30 s deadline and its log in the message), BF-951 (#1523, T2's widened window), BF-1087 (the record-then-repair order), the HXI lane Architect's consult of 2026-12-20 (#2211).
- **External.** No search: a test-only repair of ProbOS's own start-time premises, with no outside analogue worth a search. `docs/research/reference-projects.md` was not consulted for the same reason.
- **Blind spots, each decided.** The issue's T3 knob is inert (D6: request_timeout plus no per-server timeout). T2's task could outlive a failed premise (settled in `finally`). A probe that leaves a suspended child (patching `ProcessTree.attach` would) was rejected for P1L's spawn refusal. Listing the five nodes keeps them out of nightly bisection (section 8, intended). The preload test's bridge (`:860-876`) has the same 5 s and no recorded failure: left out. A late Python start of T1's printer in step 1 (30 s) and the shell agent's step 2 (30 s) were already bounded at 30 s.
