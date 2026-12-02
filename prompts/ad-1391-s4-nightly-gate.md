# AD-1391 S4a (#1968): the nightly record and its merge check (`scripts/nightly_status.py`)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30
**Amended 2026-11-30 (decision (A) on #1968, section 16):** the nightly S4b spawns passes S3a1's `--serial-process-timing`, and the record gains `consecutive_error`, whose `REPORT` at two error nights in a row surfaces a serial pass that refuses every night.

**File in the repository:** `prompts/ad-1391-s4-nightly-gate.md`. It holds the whole S4 decision (sections 2 and 15) and builds its first slice, **S4a**. S4b and S4c get their own prompts later (section 2, *The slicing*).
**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`.
**Design this builds:** the AD-1391 design answer, Q4 *The nightly* and Q6 row S4 (`logs/architect/inputs/ad1391-design-answer.md:134-171`, `:203`), and the probe reading on #1968 (comment `7280915042`, `logs/architect/inputs/architect-reading-1968.md:16`: S3a and S4 come first).
**Base:** `3cd5095605afeaa9188f314a7d428f75b0b85784` (tree `64dc9d6b49cac26dfa02661e919dfdd418a12936`), the head of the first AD-1391 batch (S1a, S1b1, S1b2), not yet merged. Blobs at the base:
- `PROGRESS.md` `010daff1ba0cc4988491efa7c2086b03f2e5cddf` (P-3)
- `DECISIONS.md` `42e37378200af647a62396ad8f75aace8c3e6aa1` (P-4)
- `scripts/run_test_gate.py` `062d5a5588230dc8ad71a9c05df8fe05a07124b6` (read by the tests, not edited)
- `scripts/gate_flake_record.py` `5baa65b84e71166d668b326a1009321b8860a1f3` (read, not edited)
- `scripts/select_tests.py` `d37acb9a166b012140938cfe7f1632cf63f8e752` (read, not edited)

**Batch:** `ad-1391-s3a-s4a`. S4a is built, reviewed and committed first; S3a1 (`prompts/ad-1391-s3a-serial-process-timing-pass.md`) is built on top of it, and the batch has one broad gate. P-1 and P-2 create files S3a1 does not touch. P-3 and P-4 anchor on S1b2's own lines, which S3a1 does not edit, so each still occurs once for both slices; S3a1's bullet then sits between S1b2's and S4a's.
**Number:** AD-1391 is #1968's own number. Nothing new is allocated.
**Dependencies:** none beyond the base. S4a reads `run_test_gate.py`'s manifest fields and refusal texts and pins them in tests; it changes no gate code. It spawns nothing, so it does not depend on S3a1's `--serial-process-timing` flag (section 2, *What the nightly imports and what it spawns*).
**Estimated tests:** one new file, `tests/test_ad1391_nightly_status.py`: 20 test functions, **66 collected cases**. No existing test changes.
**Scope:** `scripts/nightly_status.py` (new), its test file (new), one bullet in AD-1391's `PROGRESS.md` entry, two in its `DECISIONS.md` entry, and the regenerated AD ledger pair. Nothing runs the nightly yet. No scheduled task, GitHub write, standing order, `config/system.yaml`, gate or selector change. Nothing under `src/probos` changes, so the vessel needs no restart.
**Line endings:** the two tracker working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf`); the blocks below are LF, so match after normalising. Create the two new files with LF. All text is ASCII.

---

## 1. Problem

AD-1391 lets a change gate run only the tests its change selects. Selection can miss: a reader the map cannot see (data read through code, `DECISIONS.md:27`), code that names a path no test opens (the probe reading, `architect-reading-1968.md:14`), or an import-time effect. The design's answer is a **nightly full gate on main**: the canonical wrapper, run unselected once a night, whose verdict every merge checks (Q4, `ad1391-design-answer.md:134-171`). The probe reading relies on that backstop twice, so it ships before S2, the slice that makes selection depend on the map.

Nothing records a nightly verdict today, and nothing reads one at merge time. Searches for `nightly_status`, `nightly_gate`, `ProbOS-gate` and `nightly-ledger` find nothing outside `logs/` (section 14). The record is the contract every later reader shares: the merge check (S5's standing order), the bisect (P2a: "the red `status.json` (commit and `failed_nodeids`) and the last green night", `ad1391-design-answer.md:176`), the week report (P2b) and S2's map vouching. So the record comes first, and its shape is pinned before any of them is built.

## 2. Solution

### The slicing (decision 6)

S4 as designed is about 2,100 changed lines: the nightly runner (about 450 lines), the record and merge check (about 400), the document (about 150), and tests for each (about 1,100). That is more than three Builder milestones. It splits into three slices, each one Builder milestone, all `Refs #1968`.

S4a is above the 600-line guide: about 420 lines of module and 510 of tests. It stays one milestone because both files are given verbatim (P-1, P-2). The Builder's work is two creates, two tracker pairs, the ledger regeneration and a 26-row campaign, well under 150 tool calls. Splitting the record from its tests would leave an untested contract on the branch.

| Slice | Files | What it proves | Size (estimate) |
|---|---|---|---|
| **S4a (this prompt)** | `scripts/nightly_status.py`, `tests/test_ad1391_nightly_status.py` | The record: verdict rules over a real manifest's fields, atomic `status.json`, append-only ledger, `--check-merge` exit codes, reports for two skipped nights, two error nights and a stale record | about 930 lines, given verbatim |
| **S4b** | `scripts/nightly_gate.py` (the run stage), `tests/test_ad1391_nightly_gate.py` | A fake-runner test for lock wait, green, red, skipped, busy-then-green, error and re-vouch. Paths only under `tmp_path`. No GitHub | about 650 lines |
| **S4c** | `nightly_gate.py`'s launcher stage (create or refuse the worktree, fetch, re-run itself), its tests, `docs/development/nightly-gate.md` (the Captain's task steps, the red procedure and the manual bisect) | Launch order and no-push, run by a fake runner | about 450 lines |

S4a is built and gated on its own. S4b and S4c are drafted later against this record. Their design is fixed below, so neither changes S4a's contract.

### S4a: what the record module does

`scripts/nightly_status.py` owns the nightly's record, and nothing else:

- **`classify_manifest(manifest, *, receipt_written)`** reads a `run_test_gate.py` manifest. The result is a verdict (`green`, `red` or `error`) or `busy`. The table is in section 6 (`test_classify_reads_each_manifest_outcome`):
  - **green:** exit 0 with its receipt.
  - **red:** pytest exited 1 (failures) or 2 (a collection error), or the controller recorded failed nodes.
  - **busy:** the wrapper refused admission, either because the gate lock was held (exit 4, `run_test_gate.py:2159-2161`, text `:260-262`) or because another pytest was running (exit 2, text `:2001-2005`, `:2018`). Busy is never recorded. S4b polls again, and a night that never gets in is `skipped`.
  - **error:** everything else, including an interrupted run, a changed tree, or an exit 0 without its receipt.
- **`write_status(path, status)`** replaces `status.json` whole. It writes a temporary file in the same directory, fsyncs it, then calls `os.replace`, as the receipt writer does (`run_test_gate.py:1861-1870`). On Windows a reader holding the file refuses the replace with `PermissionError`, so the call is retried 5 times, 0.1 s apart. `replace` and `sleep` are injected, so tests need no sleep. An invalid record is refused before anything is written (`ValueError`), and the temporary file is removed on every path.
- **`append_ledger(path, status)`** appends the same record as one compact JSON line, fsynced. If a crash left a torn last line, the new row starts on a fresh line. The torn line then stays one bad line, and the new row stays readable.
- **`read_status`, `read_ledger`, `last_green`, `validate_status`, `next_consecutive_skipped`, `next_consecutive_error` and `default_state_root`** read the record back. S4b, P2a and P2b use them. The two counters share one private helper, `_next_streak`, and `validate_status` checks both counts through one table, `_STREAKS`.
- **The CLI** prints the latest record. With `--check-merge` it exits **3 on red**. Green, skipped, error and a missing record exit **0**, because they do not block. A record that cannot be read or is invalid exits **2**: the merge check could not be made, so it is reported rather than read as red. Three kinds of `REPORT`/`STALE` line are printed but never block: two or more skipped nights in a row, two or more error nights in a row, and a record that finished more than 30 h ago.

Standard library only (`test_the_record_imports_only_the_standard_library_it_needs`). There is no subprocess, network or GitHub call. The module never loads `run_test_gate.py`; only its tests do, to pin the texts and fields it reads.

### The record's schema (decision 3)

`status.json`, and each ledger line, is a `NightlyStatus` serialised with `asdict`:

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | int | 1 |
| `run_id` | str | `YYYYMMDD-HHMMSS`, local start time. It is unique per run, so a `--now` rerun on the same date gets its own label and receipt |
| `trigger` | str | `scheduled` or `now` |
| `verdict` | str | `green`, `red`, `skipped` or `error` |
| `started_at`, `finished_at` | str | ISO 8601 with a zone |
| `duration_seconds`, `lock_wait_seconds` | float | the whole run, and the time spent waiting for the lock |
| `gate_seconds` | float or null | the manifest's `elapsed_seconds` |
| `commit`, `tree` | str or null | main's commit and the tested tree (`tested_tree`). Green and red require `commit` |
| `gate_ran` | bool | false for a skipped night and for a re-vouch |
| `vouched_from` | str or null | the green `run_id` a re-vouch rests on |
| `label` | str or null | the wrapper's `--label`, `nightly-<run_id>` |
| `wrapper_exit_code`, `pytest_exit_code` | int or null | from the manifest |
| `failed_nodeids`, `flake_listed` | list or null | from the manifest (`run_test_gate.py:205-207`, `:2206`). Green requires `[]` |
| `receipt`, `receipt_sha256`, `manifest` | str or null | archived paths and the receipt's sha256. Green requires the sha256 |
| `map` | object | `{status, detail, path, vouched_at}`. `status` is one of `not-built`, `captured`, `revouched`, `refused` or `error`. `captured` and `revouched` are allowed only on a green night |
| `consecutive_skipped` | int | 0 unless the verdict is `skipped`, then the previous record's count plus 1 |
| `consecutive_error` | int | 0 unless the verdict is `error`, then the previous record's count plus 1 |
| `error` | str | `""` when none |

The record has **25 fields**. `consecutive_error` joins it before any record exists (nothing runs the nightly until S4b), so `schema_version` stays 1.

**Append rule.** One ledger line per run, whatever its verdict, written in the order Q4 gives: archive, then ledger, then status. A ledger line is never rewritten. `status.json` is the authority for the merge check, and the ledger is the history read by P2a (the last green night) and P2b.

### The S2 interface (decision 1)

- **The record.** S4a pins the `map` block now. A green night without a map records `map = {"status": "not-built", "detail": "AD-1391 S2 has not built the map capture", "path": null, "vouched_at": null}` (`NOT_BUILT`). The night is still green, because the gate receipt is the evidence and the map is not.
- **The hook (S4b).** `nightly_gate.py` calls a `MapHook` protocol with two methods:
  - `capture(*, commit, tree, receipt, archive_dir) -> MapOutcome`, after a green run, while holding no lock (S2's capture takes `GateLock` itself, Q3);
  - `revouch(*, commit, receipt_sha256, vouched_from) -> MapOutcome`, on a re-vouch night.

  The default `NoMapHook` returns `NOT_BUILT` from both. An exception from a hook records `map.status = "error"` with its text and leaves the verdict alone.
- **What S2 changes.** S2 replaces only the body of `nightly_gate.default_map_hook()`. The schema, the CLI, the exit codes and `MAP_STATUSES` stay as they are.

### Re-vouch (S4b, fixed here)

If the fetched main commit equals `last_green(read_ledger(...))["commit"]`, and that row's archived receipt still exists with the recorded sha256, the night does not rerun the gate. It records `verdict = green`, `gate_ran = false` and `vouched_from = <that run_id>`, copies `tree`, `receipt`, `receipt_sha256` and `failed_nodeids = []` from that row, and calls `hook.revouch`. A `--now` run on a commit whose last record is red always reruns.

### Paths and safety (decision 2)

| Path | Default | Parameter |
|---|---|---|
| state root (`status.json`, `nightly-ledger.jsonl`, archive `<YYYY-MM-DD>/`, the run log) | `%LOCALAPPDATA%\ProbOS-gate\nightly` (`default_state_root`) | `--state-root` in both scripts; `environ` in `main()` |
| the nightly worktree (S4b/S4c) | `D:\ProbOS-worktrees\nightly` | `--worktree` |
| the main repository (S4c, which creates the worktree) | `D:\ProbOS` | `--repo` |
| the deadline (S4b) | `05:00` local | `--deadline HH:MM`, or `--now` (start + 4 h) |

- **Where the defaults point.** `default_state_root` returns `None` when `LOCALAPPDATA` is unset (Linux CI). The CLI then refuses with exit 2 rather than guessing a home path. No default points at the vessel's data (`%LOCALAPPDATA%\ProbOS\data`) or `~/.probos`.
- **What the S4a tests touch.** They pass `--state-root <tmp_path>` or an explicit `environ`. They never read the process environment, the real `LOCALAPPDATA`, the repository's worktree list or the network.
- **S4b's runner protocol.** S4b injects every side effect through one `NightlyRunner` protocol:
  - `git(cwd, args) -> str`;
  - `gate_lock_free(lock_path) -> bool`, which acquires and releases `run_test_gate.GateLock`, loaded by path;
  - `run_wrapper(argv, cwd, log) -> int`, which runs `argv` in `cwd` with its output in `log`. `argv` always comes from `nightly_gate.wrapper_command(python, worktree, run_id)`, the one place the command is built, so the fake records it exactly;
  - `reexec(script, args, log) -> int` (S4c);
  - `now() -> datetime` and `sleep(seconds)`.

  `SystemRunner` is the only implementation that spawns anything. The fake runner records every call, asserts that every `cwd` and path lies under `tmp_path`, and refuses any git argument list containing `push`, `remote`, `credential` or `config`. The fake's `run_wrapper` writes a manifest built from `run_test_gate.GateResult`'s field names, with the wrapper's own stem pattern (`run_test_gate.py:476-483`). `sleep` advances the fake clock, so lock waits cost no time.
- **What the nightly imports and what it spawns.** The nightly spawns the wrapper by path and never calls its `main()` in-process. The command is `<worktree>/scripts/run_test_gate.py --serial-process-timing --label nightly-<run_id> --receipt logs/gates/nightly-<run_id>.receipt.json`, with no `--workers` (the wrapper's default). `--serial-process-timing` is S3a1's flag, off by default: with it the full gate runs the `process_timing`-marked tests in a serial pass after its parallel run. The nightly, scheduled and `--now` alike, is the caller meant to pass it (decision (A), recorded on #1968). The flag exists only once S3a1 merges, so **S4a spawns nothing and pins no flag; S4b does**: its tests pin `wrapper_command`'s whole list, the flag included and `--workers` absent. S4b also reads the manifest's `serial_pass` field (S3a1's), so S4b adds `serial_pass` to `MANIFEST_FIELDS`, and the fields test then pins it against S3a1's `GateResult`. Four reasons to spawn rather than import:
  - The wrapper's `repo_root` defaults to its own checkout (`:1925`).
  - It takes the gate lock itself (`:1993`).
  - The evidence must be the canonical CLI run (`orchestrator.agent.md:160`).
  - Under `pythonw.exe` `sys.stdout` is `None`, and the wrapper writes the console (`:956-960`). So S4b spawns the sibling `python.exe` with its output redirected to the run log.

  The nightly imports `nightly_status.py` and `GateLock`, both by path.

### Time and lock rules (decision 4, S4b; S4a pins only the record)

- **Start and deadline.** The 01:00 start is the scheduled task's trigger; the script does not wait for a clock time. `--deadline 05:00` is the next 05:00 after the start. `--now` sets the deadline to start + 4 h and marks the record `trigger = now`.
- **Polling the lock.** The nightly probes the lock immediately, then every **60 s** (`POLL_SECONDS`). When the probe finds it free, the nightly releases it and spawns the wrapper at once. `GateLock` is non-blocking (`:223`, `:228`), and the wrapper takes the lock itself, so the nightly cannot hold it across the spawn. Losing that race shows as a `busy` manifest, and polling continues. Another pytest process running also reads as `busy`.
- **Never getting the lock.** At the deadline without an admitted run the night is `skipped`.
- **Both counts on every record.** Every record S4b builds (green, red, skipped, error, re-vouch) takes `previous` from `read_status(status.json)`, read before the night's own write, and sets `consecutive_skipped = next_consecutive_skipped(previous, verdict)` and `consecutive_error = next_consecutive_error(previous, verdict)`. A record that is missing or unreadable counts as none (`previous = None`). So a `skipped` record carries `consecutive_error = 0`, an `error` record carries `consecutive_skipped = 0`, and any other verdict resets the other count.
- **Reporting skipped and error nights.** `nightly_status.py` prints `REPORT: N skipped nights in a row; tell the Captain (not blocking)` when N is 2 or more, and `REPORT: N error nights in a row; tell the Captain (not blocking)` likewise. The error report exists for the serial pass: a broken proof refuses with wrapper exit 5 every night, which reads `error` (section 15, blind spot 1) and never blocks, so without the report it would go unnoticed. Both exit 0.
- **No sleeping in tests.** S4a injects `now` into `main()` and `sleep` into `write_status`. S4b's clock is the runner's `now()` and `sleep()`.
- **One nightly at a time.** S4b holds a second `GateLock` on `<state_root>/nightly.lock` for the whole run, so a scheduled run and a `--now` run never write the record at once. S4c's re-run of itself is waited on by the parent that holds that lock.

### The lock across lanes (fact 3)

`D:\ProbOS-speech` is a linked worktree of `D:\ProbOS`, not a separate clone:
- its `.git` file reads `gitdir: D:/ProbOS/.git/worktrees/ProbOS-speech`;
- that directory's `commondir` reads `../..`, so its git common directory is `D:/ProbOS/.git`, the same as this worktree's (`git rev-parse --git-common-dir` printed `D:/ProbOS/.git`).

The lock is `<common dir>/probos-test-gate.lock` (`run_test_gate.py:459-468`), and linked worktrees share it (`tests/test_run_test_gate.py:423-437`). So one lock serialises the main lane, the HXI lane and a nightly worktree created from `D:\ProbOS`. The nightly takes only that lock. If a lane ever moves to a separate clone, its gates stop contending with the nightly; S4c's document says so, and nothing handles it.

### What S4 does NOT do (decision 5, confirmed)

- **No scheduled task.** The Captain's `Register-ScheduledTask` steps go in S4c's document. Neither the Builder nor the Architect runs them.
- **No GitHub writes.** The S4a module imports no subprocess or network module, and S4b's fake runner refuses `push`.
- **No standing order** (S5 edits them), **no `config/system.yaml`**, and **no bisect** (P2a). The manual bisect is text in S4c's document.
- **Always-full rules: nothing to add.** `scripts/nightly_status.py` is a `.py` outside `src/probos/` and `tests/`. The selector already sends every such path to the full suite as `unknown-module` (`select_tests.py:1387-1395`). Its test file selects itself (`tests/` `.py`). Neither file is the selector, its map or its ledger, so `SELECTOR_SELF_PATTERNS` (`:304-313`) stays unchanged. S2 decides whether the nightly's files join the gate-tooling tier when it wires the map hook.

### How the scripts meet the Engineering Principles

- **Output.** `print` is for CLI output only (`engineering-principles.md:78`). In `nightly_status.py` it appears only in `_say`, which `main()` uses. `_say` writes a character the console's encoding lacks as an escape, like `gate_flake_record.py:395-401`. Library functions return values or raise; they never print.
- **Exceptions, by tier.**
  - Propagate: `write_status` and `append_ledger` raise on an invalid record or a failed write. That is data integrity, and S4b turns it into its own exit code.
  - Log-and-degrade: `read_status` returns its problems, which the CLI reports with exit 2. `read_ledger` counts bad lines and continues.
  - Swallow: none.
- **Async and logging.** There is no async code. S4b runs under `pythonw.exe`, so it logs with `logging` to a file it configures in `main()`, never with `print`.

**Heavier designs rejected:**
- *Recording `busy` as a verdict.* Busy is a moment, not a night. A night that is busy until the deadline is `skipped`, which already carries the count.
- *Treating `error` as blocking.* An infrastructure fault (a lost receipt, a collection-validation failure) would freeze main overnight with no culprit to revert. Q4 says error does not block. Error is printed with its reason, two error nights in a row are reported, and S5 makes its triage a standing step.
- *A JSON Schema file or a validation library.* The record has 25 fields and is read by our own code. `validate_status` is about 50 lines of standard library and returns one line per broken rule.
- *A ledger reader that repairs the file.* The ledger is append-only history. A torn line is counted and skipped, never rewritten.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On the base, create P-1 (`scripts/nightly_status.py`) and P-2 (`tests/test_ad1391_nightly_status.py`) exactly as written. Run the focused command (section 6). |
| 2 | Builder | Run the mutation campaign (section 7). Record each file's sha256 first. |
| 3 | Builder | Apply P-3 and P-4, regenerate the AD ledger pair (section 9), and commit with explicit paths: `AD-1391 S4a: the nightly record and its merge check (Refs #1968)`. |
| 4 | Orchestrator | One consolidated focused check on the frozen candidate (section 6), then the Diff Reviewer (section 10). |
| 5 | Orchestrator | **Cross-slice check with S3a1** (same batch, built after S4a; S3a's section 3, step 8 makes it concrete). Read S3a1's manifest changes against `classify_manifest`. A serial-pass failure must leave `pytest_exit_code` at 1 or 2, or put its nodes in `failed_nodeids`. Otherwise `classify_manifest` reads that night as `error`, and error does not block a merge. A proof refusal (wrapper 5, pytest 0, no failed node) reads `error`, and two in a row print the error `REPORT`. `MANIFEST_FIELDS` must stay a subset of S3a1's `GateResult` fields. A mismatch is a hard stop for the Architect before the batch freezes. |

There is no real-machine run. S4a writes nothing outside `tmp_path`, and nothing calls it yet.

## 4. Builder: may and may not

**May:**
- wrap long lines and adjust comment and docstring wording, keeping every string the tests assert (section 6) and every fact the comments state;
- order the tests within the new test file.

**May not:**
- edit `scripts/run_test_gate.py`, `scripts/gate_flake_record.py`, `scripts/select_tests.py` or any file outside the scope line;
- create `scripts/nightly_gate.py`, `docs/development/nightly-gate.md` or any scheduled task (S4b and S4c);
- run `nightly_status.py` against a real `LOCALAPPDATA` or write anything under `%LOCALAPPDATA%\ProbOS-gate`;
- change a verdict rule, a problem string, an exit code or a schema field to make a test pass. A mismatch is a hard stop for the Architect, with the actual and expected values;
- commit a mutant, a `.mutbak` file or a measurement file;
- stage with `git add -A`.

A SEARCH (P-3, P-4) that does not match exactly once is a hard stop. Report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: the record module (`scripts/nightly_status.py`)

**P-1** (`scripts/nightly_status.py`, new file)

CREATE:
```python
"""AD-1391 S4a (#1968): the nightly full gate's record, and the merge check that reads it.

The nightly (``scripts/nightly_gate.py``, AD-1391 S4b) runs the canonical gate on main once a
night. This module owns what it records, and nothing else:

* ``classify_manifest`` reads a ``run_test_gate.py`` manifest as ``green``, ``red`` or
  ``error``, or as ``busy`` when the wrapper refused admission because the gate lock was held
  or another pytest process was running. Busy is not a verdict: the nightly waits and tries
  again, and a night that never gets in is recorded as ``skipped``.
* ``write_status`` replaces ``status.json`` whole (a temporary file in the same directory,
  fsync, then ``os.replace``), so a reader sees the old record or the new one, never a part.
  ``append_ledger`` appends the same record as one line of ``nightly-ledger.jsonl``.
* ``read_status``, ``read_ledger``, ``last_green`` and ``validate_status`` read them back.
* The command line prints the latest record. With ``--check-merge`` it exits 3 when the last
  night is red. Green, skipped, error and a missing record do not block (exit 0); a record
  that cannot be read or is invalid exits 2.

The record lives on the host, outside every repository and outside the vessel's data: by
default ``%LOCALAPPDATA%/ProbOS-gate/nightly``, and ``--state-root`` overrides it. Standard
library only. No network, no subprocess, no GitHub.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
VERDICTS: tuple[str, ...] = ("green", "red", "skipped", "error")
TRIGGERS: tuple[str, ...] = ("scheduled", "now")
#: What the nightly did with the test map. S4 always records ``not-built``; AD-1391 S2's
#: capture supplies the others through the hook ``nightly_gate.py`` calls, with no schema change.
MAP_STATUSES: tuple[str, ...] = ("not-built", "captured", "revouched", "refused", "error")
VOUCHED_MAP_STATUSES: frozenset[str] = frozenset({"captured", "revouched"})
STATUS_NAME = "status.json"
LEDGER_NAME = "nightly-ledger.jsonl"
EXIT_OK = 0
EXIT_UNREADABLE = 2
EXIT_RED = 3
#: A record older than this means the scheduled task did not run (24 h, the 4 h lock window
#: and a margin). Reported, not blocking.
STALE_AFTER = timedelta(hours=30)
#: This many skipped nights in a row are reported to the Captain. Not blocking.
REPORT_SKIPPED_NIGHTS = 2
#: This many error nights in a row are reported to the Captain. Not blocking: an error has no
#: culprit to revert. When the nightly runs S3a1's serial pass, a broken proof exits 5 nightly.
REPORT_ERROR_NIGHTS = 2
#: Each count of nights in a row, and the verdict it counts. Any other verdict resets it to 0.
_STREAKS: tuple[tuple[str, str], ...] = (
    ("consecutive_skipped", "skipped"),
    ("consecutive_error", "error"),
)
#: The two refusals of ``run_test_gate.py`` that mean "busy", not a failed night: the gate
#: lock (``GateLock.__enter__``, wrapper exit 4) and another pytest process (admission, exit 2).
LOCK_HELD_PREFIX = "Another run_test_gate.py invocation owns "
PYTEST_RUNNING_PREFIX = "Another pytest process is already running; wait for it to finish"
#: Every manifest field the nightly reads (this module and ``nightly_gate.py``). Each is a
#: ``run_test_gate.GateResult`` field; a test pins that.
MANIFEST_FIELDS: frozenset[str] = frozenset(
    {
        "wrapper_exit_code",
        "pytest_exit_code",
        "interrupted",
        "tree_changed",
        "error",
        "failed_nodeids",
        "flake_listed",
        "tested_tree",
        "label",
        "elapsed_seconds",
        "log_path",
        "junit_path",
        "collection_path",
        "worker_exit_log_path",
    }
)
_RUN_ID = re.compile(r"\d{8}-\d{6}")
_OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_REPLACE_ATTEMPTS = 5
_REPLACE_PAUSE_SECONDS = 0.1
_LISTED_NODES = 20


@dataclass(frozen=True)
class MapOutcome:
    """What the nightly did with the test map on one night."""

    status: str
    detail: str
    path: str | None = None
    vouched_at: str | None = None


NOT_BUILT = MapOutcome(status="not-built", detail="AD-1391 S2 has not built the map capture")


@dataclass(frozen=True)
class NightlyStatus:
    """One night's record: ``status.json`` holds the latest, the ledger every one.

    ``gate_ran`` is False for a skipped night and for a re-vouch (main had not moved since the
    last green night, so that night's receipt still stands and ``vouched_from`` names it).
    Times are ISO 8601 with a zone and durations are seconds. Paths are where the nightly
    archived the run's files, outside the repository.
    """

    run_id: str
    trigger: str
    verdict: str
    started_at: str
    finished_at: str
    duration_seconds: float
    lock_wait_seconds: float
    commit: str | None
    tree: str | None
    gate_ran: bool
    vouched_from: str | None
    label: str | None
    wrapper_exit_code: int | None
    pytest_exit_code: int | None
    gate_seconds: float | None
    failed_nodeids: list[str] | None
    flake_listed: list[str] | None
    receipt: str | None
    receipt_sha256: str | None
    manifest: str | None
    map: MapOutcome
    consecutive_skipped: int
    consecutive_error: int
    error: str
    schema_version: int = SCHEMA_VERSION

    def payload(self) -> dict[str, Any]:
        """The record as JSON-ready data."""
        return asdict(self)


@dataclass(frozen=True)
class Classification:
    """A gate manifest read as ``green``, ``red``, ``error`` or ``busy``, with why."""

    verdict: str
    reason: str


def classify_manifest(manifest: Mapping[str, Any], *, receipt_written: bool) -> Classification:
    """Read one ``run_test_gate.py`` manifest.

    Busy (retry, never recorded): the wrapper refused admission because the gate lock was held
    (exit 4) or another pytest process was running (exit 2, when that is its first error).
    Error: an interrupted run, a changed tree, or a green exit that records failed nodes or
    wrote no receipt. Red: pytest exited 1 (failures) or 2 (a collection error), or the
    controller recorded failed nodes. Anything else that is not green is error.
    """
    wrapper = manifest.get("wrapper_exit_code")
    pytest_code = manifest.get("pytest_exit_code")
    text = manifest.get("error")
    error = text if isinstance(text, str) else ""
    failed = manifest.get("failed_nodeids")
    if wrapper == 4 and error.startswith(LOCK_HELD_PREFIX):
        return Classification("busy", "the gate lock is held")
    if wrapper == 2 and error.startswith(PYTEST_RUNNING_PREFIX):
        return Classification("busy", "another pytest process is running")
    if manifest.get("interrupted") is True:
        return Classification("error", "the gate was interrupted")
    if manifest.get("tree_changed") is True:
        return Classification("error", "the tree changed while the gate ran")
    if wrapper == 0:
        if failed:
            return Classification("error", "a green gate records failed nodes")
        if not receipt_written:
            return Classification("error", "the gate exited 0 without its receipt")
        return Classification("green", "")
    if pytest_code in (1, 2) or (isinstance(failed, list) and failed):
        count = len(failed) if isinstance(failed, list) else "unknown"
        return Classification("red", f"pytest exited {pytest_code}; failed nodes: {count}")
    return Classification("error", f"the gate exited {wrapper}: {error or 'no error text'}")


def _next_streak(
    previous: Mapping[str, Any] | None, verdict: str, *, field: str, counted: str
) -> int:
    """``field``'s count after a night of ``verdict``: 0 unless the verdict is ``counted``."""
    if verdict != counted:
        return 0
    count = previous.get(field) if previous is not None else 0
    if type(count) is not int or count < 0:
        count = 0
    return count + 1


def next_consecutive_skipped(previous: Mapping[str, Any] | None, verdict: str) -> int:
    """The skipped-night count after a night of ``verdict``; ``previous`` is the last record."""
    return _next_streak(previous, verdict, field="consecutive_skipped", counted="skipped")


def next_consecutive_error(previous: Mapping[str, Any] | None, verdict: str) -> int:
    """The error-night count after a night of ``verdict``; ``previous`` is the last record."""
    return _next_streak(previous, verdict, field="consecutive_error", counted="error")


def _is_object_id(value: object) -> bool:
    return isinstance(value, str) and _OBJECT_ID.fullmatch(value) is not None


def _parse_time(value: object) -> datetime | None:
    """An ISO 8601 time that carries a zone, or None."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def validate_status(payload: object) -> list[str]:
    """Every rule the record breaks, one line each; [] when it is valid."""
    if not isinstance(payload, dict):
        return ["the record is not a JSON object"]
    problems: list[str] = []
    if payload.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    verdict = payload.get("verdict")
    if verdict not in VERDICTS:
        problems.append(f"verdict {verdict!r} is not one of {', '.join(VERDICTS)}")
    trigger = payload.get("trigger")
    if trigger not in TRIGGERS:
        problems.append(f"trigger {trigger!r} is not one of {', '.join(TRIGGERS)}")
    run_id = payload.get("run_id")
    if not (isinstance(run_id, str) and _RUN_ID.fullmatch(run_id)):
        problems.append("run_id is not YYYYMMDD-HHMMSS")
    commit = payload.get("commit")
    if commit is not None and not _is_object_id(commit):
        problems.append("commit is not an object id")
    for name in ("failed_nodeids", "flake_listed"):
        value = payload.get(name)
        if value is not None and not (
            isinstance(value, list) and all(isinstance(node, str) for node in value)
        ):
            problems.append(f"{name} is not a list of node ids")
    if _parse_time(payload.get("finished_at")) is None:
        problems.append("finished_at is not an ISO 8601 time with a zone")
    if not isinstance(payload.get("gate_ran"), bool):
        problems.append("gate_ran is not a boolean")
    if not isinstance(payload.get("error"), str):
        problems.append("error is not a string")
    for field, counted in _STREAKS:
        count = payload.get(field)
        if type(count) is not int or count < 0:
            problems.append(f"{field} is not a count")
        elif (verdict == counted) != (count > 0):
            problems.append(f"{field} does not match the verdict")
    block = payload.get("map")
    map_status = block.get("status") if isinstance(block, dict) else None
    if map_status not in MAP_STATUSES:
        problems.append(f"map status {map_status!r} is not one of {', '.join(MAP_STATUSES)}")
    elif map_status in VOUCHED_MAP_STATUSES and verdict != "green":
        problems.append("a map is vouched on a night that is not green")
    if verdict == "green":
        if not _is_object_id(commit):
            problems.append("a green night names no commit")
        if payload.get("failed_nodeids") != []:
            problems.append("a green night records failed nodes")
        sha = payload.get("receipt_sha256")
        if not (isinstance(sha, str) and _SHA256.fullmatch(sha)):
            problems.append("a green night has no receipt sha256")
    elif verdict == "red" and not _is_object_id(commit):
        problems.append("a red night names no commit")
    return problems


def _checked_payload(status: NightlyStatus) -> dict[str, Any]:
    payload = status.payload()
    problems = validate_status(payload)
    if problems:
        raise ValueError("refusing an invalid nightly status: " + "; ".join(problems))
    return payload


def write_status(
    path: Path,
    status: NightlyStatus,
    *,
    replace: Callable[[Path, Path], None] = os.replace,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Replace ``path`` with ``status`` whole: a reader sees the old record or the new one.

    The temporary file is written in the same directory and fsynced before the replace, and is
    removed on every path. Windows refuses to replace a file another process holds open (a
    reader, for milliseconds), so a ``PermissionError`` is retried; any other error propagates.
    """
    payload = _checked_payload(status)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        for attempt in range(1, _REPLACE_ATTEMPTS + 1):
            try:
                replace(temporary, path)
                break
            except PermissionError:
                if attempt == _REPLACE_ATTEMPTS:
                    raise
                sleep(_REPLACE_PAUSE_SECONDS)
    finally:
        temporary.unlink(missing_ok=True)


def append_ledger(path: Path, status: NightlyStatus) -> None:
    """Append ``status`` as one line of the ledger, fsynced. Lines are never rewritten."""
    payload = _checked_payload(status)
    line = json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() > 0:
            handle.seek(-1, os.SEEK_END)
            if handle.read(1) != b"\n":
                # A crash mid-append left a torn last line: close it, so it stays one bad
                # line and this row stays readable.
                line = "\n" + line
        handle.write(line.encode("ascii"))
        handle.flush()
        os.fsync(handle.fileno())


def read_status(path: Path) -> tuple[dict[str, Any] | None, list[str]]:
    """``(record, [])``; ``(None, [])`` when there is no record yet; ``(None, problems)``."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None, []
    except (OSError, ValueError) as exc:
        return None, [f"unreadable: {exc}"]
    try:
        payload = json.loads(text)
    except (ValueError, RecursionError) as exc:
        return None, [f"not JSON: {exc}"]
    problems = validate_status(payload)
    if problems:
        return None, problems
    return payload, []


def read_ledger(path: Path) -> tuple[list[dict[str, Any]], int]:
    """The valid rows in file order, and how many non-blank lines are not valid rows."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except FileNotFoundError:
        return [], 0
    rows: list[dict[str, Any]] = []
    bad = 0
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            bad += 1
            continue
        if validate_status(row):
            bad += 1
            continue
        rows.append(row)
    return rows, bad


def last_green(rows: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    """The newest green row, or None."""
    for row in reversed(rows):
        if row.get("verdict") == "green":
            return row
    return None


def default_state_root(environ: Mapping[str, str]) -> Path | None:
    """``%LOCALAPPDATA%/ProbOS-gate/nightly``; None when ``LOCALAPPDATA`` is unset."""
    local = environ.get("LOCALAPPDATA")
    return Path(local) / "ProbOS-gate" / "nightly" if local else None


def describe(payload: Mapping[str, Any], *, now: datetime) -> list[str]:
    """The lines the command prints for a valid record."""
    lines = [
        f"nightly: {payload['verdict']} run={payload['run_id']} trigger={payload['trigger']} "
        f"commit={payload.get('commit') or 'unknown'} finished={payload['finished_at']} "
        f"map={payload['map']['status']}"
    ]
    if payload["verdict"] == "green" and payload["gate_ran"] is False:
        lines.append(
            f"  re-vouched from run {payload.get('vouched_from')}: "
            "main has not moved since that green night"
        )
    if payload["verdict"] == "red":
        failed = payload.get("failed_nodeids")
        listed = set(payload.get("flake_listed") or [])
        if failed is None:
            lines.append("  failed: unknown (the gate left no failure record)")
        else:
            lines.append(f"  failed: {len(failed)}, flake-listed: {len(listed)}")
            for nodeid in failed[:_LISTED_NODES]:
                suffix = " (flake-listed)" if nodeid in listed else ""
                lines.append(f"  FAILED {nodeid}{suffix}")
            if len(failed) > _LISTED_NODES:
                lines.append(f"  ... and {len(failed) - _LISTED_NODES} more")
        lines.append("  a red night: only a revert of the culprit, or a fix gated full, may merge")
    if payload["verdict"] == "error":
        lines.append(f"  error: {payload['error']}")
    skipped = payload["consecutive_skipped"]
    if skipped >= REPORT_SKIPPED_NIGHTS:
        lines.append(f"REPORT: {skipped} skipped nights in a row; tell the Captain (not blocking)")
    errors = payload["consecutive_error"]
    if errors >= REPORT_ERROR_NIGHTS:
        lines.append(f"REPORT: {errors} error nights in a row; tell the Captain (not blocking)")
    finished = _parse_time(payload["finished_at"])
    if finished is not None and now - finished > STALE_AFTER:
        hours = int((now - finished).total_seconds() // 3600)
        lines.append(
            f"STALE: the last nightly run finished {hours} h ago; "
            "the task may not be running (not blocking)"
        )
    return lines


def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape."""
    encoding = sys.stdout.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def main(
    arguments: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    now: datetime | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        description="AD-1391: the nightly full gate's record (--check-merge exits 3 on red)"
    )
    parser.add_argument(
        "--check-merge", action="store_true", help="exit 3 when the last night is red"
    )
    parser.add_argument(
        "--state-root", type=Path, help="default: %%LOCALAPPDATA%%/ProbOS-gate/nightly"
    )
    args = parser.parse_args(arguments)
    root = args.state_root or default_state_root(os.environ if environ is None else environ)
    if root is None:
        _say("NIGHTLY STATUS UNREADABLE: LOCALAPPDATA is not set; pass --state-root")
        return EXIT_UNREADABLE
    path = root / STATUS_NAME
    payload, problems = read_status(path)
    if problems:
        for problem in problems:
            _say(f"NIGHTLY STATUS UNREADABLE: {path}: {problem}")
        return EXIT_UNREADABLE
    if payload is None:
        _say(f"nightly: no status at {path} (the nightly has not run); not blocking")
        return EXIT_OK
    for line in describe(payload, now=now or datetime.now(timezone.utc)):
        _say(line)
    if args.check_merge and payload["verdict"] == "red":
        _say("check-merge: BLOCKED (the last nightly is red)")
        return EXIT_RED
    if args.check_merge:
        _say("check-merge: not blocked")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
```

### Section 2: the tests (`tests/test_ad1391_nightly_status.py`)

**P-2** (`tests/test_ad1391_nightly_status.py`, new file)

CREATE:
```python
"""AD-1391 S4a (#1968): the nightly record and its merge check (scripts/nightly_status.py).

Every test writes only under tmp_path and passes the state root or the environment
explicitly: none reads the real LOCALAPPDATA, the vessel's data or the network.
"""

from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_status.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ns = _load("nightly_status", SCRIPT)

COMMIT = "a" * 40
TREE = "b" * 40
RECEIPT_SHA = "c" * 64
NODE_A = "tests/test_a.py::test_one"
NODE_B = "tests/test_b.py::test_two"
FINISHED = "2026-12-01T04:30:00+00:00"
NOW = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """``run_test_gate.py``, loaded under its own name so no other test module's copy moves."""
    name = "ad1391_s4a_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


def _status(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "run_id": "20261201-010000",
        "trigger": "scheduled",
        "verdict": "green",
        "started_at": "2026-12-01T00:00:00+00:00",
        "finished_at": FINISHED,
        "duration_seconds": 1800.0,
        "lock_wait_seconds": 0.0,
        "commit": COMMIT,
        "tree": TREE,
        "gate_ran": True,
        "vouched_from": None,
        "label": "nightly-20261201-010000",
        "wrapper_exit_code": 0,
        "pytest_exit_code": 0,
        "gate_seconds": 1500.0,
        "failed_nodeids": [],
        "flake_listed": [],
        "receipt": "2026-12-01/nightly-20261201-010000.receipt.json",
        "receipt_sha256": RECEIPT_SHA,
        "manifest": "2026-12-01/manifest.json",
        "map": ns.NOT_BUILT,
        "consecutive_skipped": 0,
        "consecutive_error": 0,
        "error": "",
    }
    values.update(changes)
    return ns.NightlyStatus(**values)


def _red(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "red",
        "wrapper_exit_code": 1,
        "pytest_exit_code": 1,
        "failed_nodeids": [NODE_A],
        "flake_listed": [],
        "receipt": None,
        "receipt_sha256": None,
    }
    values.update(changes)
    return _status(**values)


def _skipped(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "skipped",
        "gate_ran": False,
        "lock_wait_seconds": 14400.0,
        "label": None,
        "wrapper_exit_code": None,
        "pytest_exit_code": None,
        "gate_seconds": None,
        "failed_nodeids": None,
        "flake_listed": None,
        "receipt": None,
        "receipt_sha256": None,
        "manifest": None,
        "consecutive_skipped": 1,
    }
    values.update(changes)
    return _status(**values)


def _error(**changes: Any) -> Any:
    values: dict[str, Any] = {
        "verdict": "error",
        "wrapper_exit_code": 5,
        "receipt": None,
        "receipt_sha256": None,
        "consecutive_error": 1,
        "error": "the gate exited 5: pytest collection omitted required release test files",
    }
    values.update(changes)
    return _status(**values)


def _manifest(**changes: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "wrapper_exit_code": 0,
        "pytest_exit_code": 0,
        "interrupted": False,
        "tree_changed": False,
        "error": "",
        "failed_nodeids": [],
    }
    values.update(changes)
    return values


CLASSIFY_CASES = [
    pytest.param(_manifest(), True, "green", "", id="green"),
    pytest.param(_manifest(), False, "error", "without its receipt", id="green-exit-without-receipt"),
    pytest.param(
        _manifest(failed_nodeids=[NODE_A]), True, "error", "records failed nodes",
        id="green-exit-with-failures",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=1, pytest_exit_code=1, failed_nodeids=[NODE_A]),
        False, "red", "pytest exited 1; failed nodes: 1", id="failures",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=1, pytest_exit_code=1, failed_nodeids=None),
        False, "red", "failed nodes: unknown", id="failures-without-record",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=2, pytest_exit_code=2, failed_nodeids=None),
        False, "red", "pytest exited 2", id="collection-error",
    ),
    pytest.param(
        _manifest(wrapper_exit_code=3, pytest_exit_code=3, failed_nodeids=[NODE_A]),
        False, "red", "pytest exited 3; failed nodes: 1", id="internal-error-after-failures",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=5,
            error="pytest collection omitted required release test files: tests/test_a.py",
        ),
        True, "error", "the gate exited 5", id="collection-validation",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=130, pytest_exit_code=1, interrupted=True,
            failed_nodeids=[NODE_A], error="Interrupted",
        ),
        False, "error", "interrupted", id="interrupted",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=3, pytest_exit_code=1, tree_changed=True, failed_nodeids=[NODE_A]
        ),
        False, "error", "tree changed", id="tree-changed",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None,
            error="Another run_test_gate.py invocation owns D:/x/probos-test-gate.lock (pid=7)",
        ),
        False, "busy", "gate lock", id="lock-held",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=2, pytest_exit_code=None, failed_nodeids=None,
            error=(
                "Another pytest process is already running; wait for it to finish: "
                "7 python -m pytest | 8 python -m pytest"
            ),
        ),
        False, "busy", "another pytest", id="pytest-running",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=2, pytest_exit_code=None, failed_nodeids=None,
            error=(
                "Untracked or ignored root Python/pytest inputs can alter collection: x.py | "
                "Another pytest process is already running; wait for it to finish: 7 pytest"
            ),
        ),
        False, "error", "the gate exited 2", id="dirty-and-pytest-running",
    ),
    pytest.param(
        _manifest(
            wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None,
            error="Unable to enumerate running pytest processes (exit 1)",
        ),
        False, "error", "the gate exited 4", id="other-refusal",
    ),
]


@pytest.mark.parametrize(("manifest", "receipt", "verdict", "reason"), CLASSIFY_CASES)
def test_classify_reads_each_manifest_outcome(
    manifest: dict[str, Any], receipt: bool, verdict: str, reason: str
) -> None:
    result = ns.classify_manifest(manifest, receipt_written=receipt)
    assert result.verdict == verdict
    assert reason in result.reason


def test_the_fields_the_nightly_reads_are_gate_manifest_fields(gate: ModuleType) -> None:
    names = {field.name for field in dataclasses.fields(gate.GateResult)}
    assert ns.MANIFEST_FIELDS <= names, sorted(ns.MANIFEST_FIELDS - names)
    read_by_classify = {
        "wrapper_exit_code", "pytest_exit_code", "interrupted", "tree_changed", "error",
        "failed_nodeids",
    }
    assert read_by_classify <= ns.MANIFEST_FIELDS


def test_the_lock_refusal_text_is_gate_locks(gate: ModuleType, tmp_path: Path) -> None:
    lock = tmp_path / "probos-test-gate.lock"
    with gate.GateLock(lock):
        with pytest.raises(RuntimeError) as refused:
            with gate.GateLock(lock):
                pass
    # The wrapper records this text as the manifest's ``error`` (run_test_gate.py:2160-2162).
    text = gate._exception_text(refused.value)
    assert text.startswith(ns.LOCK_HELD_PREFIX)
    manifest = _manifest(wrapper_exit_code=4, pytest_exit_code=None, failed_nodeids=None, error=text)
    assert ns.classify_manifest(manifest, receipt_written=False).verdict == "busy"


def test_the_running_pytest_text_is_the_wrappers() -> None:
    # A consumer pin: the wrapper's admission message, which the nightly reads as busy.
    source = GATE_SCRIPT.read_text(encoding="utf-8")
    assert f'"{ns.PYTEST_RUNNING_PREFIX}: "' in source


def test_write_status_replaces_the_whole_record(tmp_path: Path) -> None:
    path = tmp_path / ns.STATUS_NAME
    ns.write_status(path, _status())
    ns.write_status(path, _red(run_id="20261202-010000"))
    payload, problems = ns.read_status(path)
    assert problems == []
    assert payload == json.loads(json.dumps(_red(run_id="20261202-010000").payload()))
    raw = path.read_bytes()
    assert raw.endswith(b"\n") and raw.isascii()
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


@pytest.mark.parametrize(
    ("error", "calls", "pauses"), [(OSError, 1, 0), (PermissionError, 5, 4)]
)
def test_a_failed_replace_keeps_the_old_record(
    tmp_path: Path, error: type[OSError], calls: int, pauses: int
) -> None:
    path = tmp_path / ns.STATUS_NAME
    ns.write_status(path, _status())
    before = path.read_bytes()
    seen: list[Path] = []
    slept: list[float] = []

    def refuse(source: Path, target: Path) -> None:
        seen.append(Path(source))
        raise error("refused")

    with pytest.raises(error):
        ns.write_status(path, _red(), replace=refuse, sleep=slept.append)
    assert len(seen) == calls
    assert len(slept) == pauses
    assert path.read_bytes() == before
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


def test_a_held_status_file_is_retried_without_real_sleep(tmp_path: Path) -> None:
    path = tmp_path / ns.STATUS_NAME
    calls: list[tuple[Path, Path]] = []
    slept: list[float] = []

    def held_twice(source: Path, target: Path) -> None:
        calls.append((Path(source), Path(target)))
        if len(calls) < 3:
            raise PermissionError("a reader holds the file")
        os.replace(source, target)

    ns.write_status(path, _status(), replace=held_twice, sleep=slept.append)
    assert len(calls) == 3
    assert slept == [0.1, 0.1]
    # Same directory as the record, so the replace is a rename, never a copy.
    assert all(source.parent == tmp_path for source, _ in calls)
    assert json.loads(path.read_text(encoding="utf-8"))["verdict"] == "green"
    assert [entry.name for entry in tmp_path.iterdir()] == [ns.STATUS_NAME]


def test_an_invalid_status_is_never_written(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="invalid nightly status"):
        ns.write_status(tmp_path / ns.STATUS_NAME, _status(verdict="busy"))
    with pytest.raises(ValueError, match="invalid nightly status"):
        ns.append_ledger(tmp_path / ns.LEDGER_NAME, _status(verdict="busy"))
    assert list(tmp_path.iterdir()) == []


def test_the_ledger_appends_one_line_per_run_and_closes_a_torn_tail(tmp_path: Path) -> None:
    ledger = tmp_path / ns.LEDGER_NAME
    assert ns.read_ledger(ledger) == ([], 0)
    ns.append_ledger(ledger, _status(run_id="20261201-010000"))
    ns.append_ledger(ledger, _red(run_id="20261202-010000"))
    with ledger.open("ab") as handle:
        handle.write(b'{"verdict": "gre')  # a crash mid-append
    ns.append_ledger(ledger, _skipped(run_id="20261203-010000"))
    rows, bad = ns.read_ledger(ledger)
    assert [row["run_id"] for row in rows] == [
        "20261201-010000", "20261202-010000", "20261203-010000",
    ]
    assert bad == 1
    raw = ledger.read_bytes()
    assert raw.endswith(b"\n") and raw.count(b"\n") == 4


def test_last_green_is_the_newest_green_row() -> None:
    rows = [
        _status(run_id="20261201-010000").payload(),
        _red(run_id="20261202-010000").payload(),
        _status(run_id="20261203-010000").payload(),
        _skipped(run_id="20261204-010000").payload(),
    ]
    found = ns.last_green(rows)
    assert found is not None and found["run_id"] == "20261203-010000"
    assert ns.last_green([]) is None
    assert ns.last_green([_red().payload()]) is None


@pytest.mark.parametrize(
    ("previous", "verdict", "expected"),
    [
        (None, "skipped", 1),
        ({"verdict": "skipped", "consecutive_skipped": 1}, "skipped", 2),
        ({"verdict": "skipped", "consecutive_skipped": 2}, "green", 0),
        ({"verdict": "error", "consecutive_skipped": 0}, "skipped", 1),
    ],
)
def test_consecutive_skipped_counts_only_skipped_nights(
    previous: dict[str, Any] | None, verdict: str, expected: int
) -> None:
    assert ns.next_consecutive_skipped(previous, verdict) == expected


@pytest.mark.parametrize(
    ("previous", "verdict", "expected"),
    [
        (None, "error", 1),
        ({"verdict": "error", "consecutive_error": 1}, "error", 2),
        ({"verdict": "error", "consecutive_error": 2}, "skipped", 0),
        ({"verdict": "skipped", "consecutive_skipped": 1, "consecutive_error": 0}, "error", 1),
    ],
)
def test_consecutive_error_counts_only_error_nights(
    previous: dict[str, Any] | None, verdict: str, expected: int
) -> None:
    assert ns.next_consecutive_error(previous, verdict) == expected


FACTORIES = {"green": _status, "red": _red, "skipped": _skipped, "error": _error}
VALIDATE_CASES = [
    pytest.param("green", "schema_version", 2, "schema_version is not 1", id="schema"),
    pytest.param("green", "verdict", "busy", "verdict 'busy' is not one of", id="verdict"),
    pytest.param("green", "trigger", "cron", "trigger 'cron' is not one of", id="trigger"),
    pytest.param("green", "run_id", "2026-12-01", "run_id is not YYYYMMDD-HHMMSS", id="run-id"),
    pytest.param("skipped", "commit", "abc", "commit is not an object id", id="commit"),
    pytest.param(
        "red", "failed_nodeids", NODE_A, "failed_nodeids is not a list of node ids",
        id="failed-type",
    ),
    pytest.param(
        "green", "finished_at", "2026-12-01T04:30:00",
        "finished_at is not an ISO 8601 time with a zone", id="naive-time",
    ),
    pytest.param(
        "skipped", "consecutive_skipped", 0, "consecutive_skipped does not match the verdict",
        id="skipped-zero",
    ),
    pytest.param(
        "green", "consecutive_skipped", 1, "consecutive_skipped does not match the verdict",
        id="green-counted",
    ),
    pytest.param(
        "error", "consecutive_error", 0, "consecutive_error does not match the verdict",
        id="error-zero",
    ),
    pytest.param(
        "green", "consecutive_error", 1, "consecutive_error does not match the verdict",
        id="green-error-counted",
    ),
    pytest.param(
        "error", "consecutive_error", -1, "consecutive_error is not a count", id="error-count"
    ),
    pytest.param(
        "green", "map", {"status": "maybe", "detail": "", "path": None, "vouched_at": None},
        "map status 'maybe' is not one of", id="map-status",
    ),
    pytest.param(
        "red", "map", {"status": "captured", "detail": "", "path": "m.json", "vouched_at": FINISHED},
        "a map is vouched on a night that is not green", id="map-on-red",
    ),
    pytest.param(
        "green", "failed_nodeids", [NODE_A], "a green night records failed nodes",
        id="green-failures",
    ),
    pytest.param(
        "green", "receipt_sha256", None, "a green night has no receipt sha256", id="green-receipt"
    ),
    pytest.param("red", "commit", None, "a red night names no commit", id="red-commit"),
    pytest.param("green", "error", None, "error is not a string", id="error-type"),
    pytest.param("green", "gate_ran", "yes", "gate_ran is not a boolean", id="gate-ran"),
]


@pytest.mark.parametrize(("base", "field", "value", "fragment"), VALIDATE_CASES)
def test_validate_status_refuses_one_rule_at_a_time(
    base: str, field: str, value: Any, fragment: str
) -> None:
    payload = FACTORIES[base]().payload()
    assert ns.validate_status(payload) == []
    payload[field] = value
    problems = ns.validate_status(payload)
    assert len(problems) == 1 and fragment in problems[0], problems


WRITERS = {"green": _status, "skipped": _skipped, "error": _error, "red": _red}
CHECK_CASES = [
    pytest.param("green", True, 0, "check-merge: not blocked", id="green"),
    pytest.param("skipped", True, 0, "check-merge: not blocked", id="skipped"),
    pytest.param("error", True, 0, "check-merge: not blocked", id="error"),
    pytest.param("red", True, 3, "check-merge: BLOCKED", id="red"),
    pytest.param("red", False, 0, "nightly: red", id="red-without-check"),
    pytest.param("missing", True, 0, "no status at", id="missing"),
    pytest.param("not-json", True, 2, "NIGHTLY STATUS UNREADABLE", id="not-json"),
    pytest.param("invalid", True, 2, "NIGHTLY STATUS UNREADABLE", id="invalid"),
]


@pytest.mark.parametrize(("kind", "check", "code", "text"), CHECK_CASES)
def test_check_merge_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], kind: str, check: bool, code: int, text: str
) -> None:
    path = tmp_path / ns.STATUS_NAME
    if kind in WRITERS:
        ns.write_status(path, WRITERS[kind]())
    elif kind == "not-json":
        path.write_text("{", encoding="utf-8")
    elif kind == "invalid":
        path.write_text(json.dumps({**_status().payload(), "verdict": "busy"}), encoding="utf-8")
    arguments = ["--state-root", str(tmp_path)] + (["--check-merge"] if check else [])
    assert ns.main(arguments, environ={}, now=NOW) == code
    out = capsys.readouterr().out
    assert text in out
    if not check:
        assert "check-merge" not in out


def test_two_skipped_nights_are_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["--check-merge", "--state-root", str(tmp_path)]
    ns.write_status(tmp_path / ns.STATUS_NAME, _skipped(consecutive_skipped=1))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    assert "REPORT:" not in capsys.readouterr().out
    ns.write_status(tmp_path / ns.STATUS_NAME, _skipped(consecutive_skipped=2))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    out = capsys.readouterr().out
    assert "REPORT: 2 skipped nights in a row" in out
    assert "check-merge: not blocked" in out


def test_two_error_nights_are_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    arguments = ["--check-merge", "--state-root", str(tmp_path)]
    ns.write_status(tmp_path / ns.STATUS_NAME, _error(consecutive_error=1))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    assert "REPORT:" not in capsys.readouterr().out
    ns.write_status(tmp_path / ns.STATUS_NAME, _error(consecutive_error=2))
    assert ns.main(arguments, environ={}, now=NOW) == 0
    out = capsys.readouterr().out
    assert "REPORT: 2 error nights in a row" in out
    assert "check-merge: not blocked" in out


@pytest.mark.parametrize(("hours", "stale"), [(29, False), (31, True)])
def test_a_stale_status_is_reported_not_blocking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], hours: int, stale: bool
) -> None:
    ns.write_status(tmp_path / ns.STATUS_NAME, _status())
    now = datetime.fromisoformat(FINISHED) + timedelta(hours=hours)
    assert ns.main(["--check-merge", "--state-root", str(tmp_path)], environ={}, now=now) == 0
    out = capsys.readouterr().out
    assert ("STALE:" in out) is stale
    if stale:
        assert "finished 31 h ago" in out


def test_a_red_night_names_its_failures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ns.write_status(
        tmp_path / ns.STATUS_NAME, _red(failed_nodeids=[NODE_A, NODE_B], flake_listed=[NODE_B])
    )
    assert ns.main(["--check-merge", "--state-root", str(tmp_path)], environ={}, now=NOW) == 3
    out = capsys.readouterr().out
    assert "failed: 2, flake-listed: 1" in out
    assert f"FAILED {NODE_A}\n" in out
    assert f"FAILED {NODE_B} (flake-listed)" in out
    assert "only a revert of the culprit, or a fix gated full, may merge" in out


def test_the_state_root_defaults_under_localappdata(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "ProbOS-gate" / "nightly"
    assert ns.default_state_root({"LOCALAPPDATA": str(tmp_path)}) == root
    assert ns.default_state_root({}) is None
    assert ns.main(["--check-merge"], environ={}, now=NOW) == 2
    assert "LOCALAPPDATA is not set" in capsys.readouterr().out
    ns.write_status(root / ns.STATUS_NAME, _red())
    assert ns.main(["--check-merge"], environ={"LOCALAPPDATA": str(tmp_path)}, now=NOW) == 3


ALLOWED_IMPORTS = frozenset(
    {
        "__future__", "argparse", "collections", "dataclasses", "datetime", "json", "os",
        "pathlib", "re", "sys", "time", "typing", "uuid",
    }
)


def test_the_record_imports_only_the_standard_library_it_needs() -> None:
    # No subprocess, network or GitHub client: the record cannot write anywhere but its files.
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= ALLOWED_IMPORTS, sorted(imported - ALLOWED_IMPORTS)
```

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_classify_reads_each_manifest_outcome` (14 cases) | The verdict table: green only with a receipt and no failures; red on pytest 1 or 2 or recorded failures; busy only for the two admission refusals, each as the first error; interrupted and changed-tree runs are error even with failures | M1-M7 |
| `test_the_fields_the_nightly_reads_are_gate_manifest_fields` | Every field in `MANIFEST_FIELDS` is a `GateResult` field (S3a's tripwire) | M22 |
| `test_the_lock_refusal_text_is_gate_locks` | A real second `GateLock` refusal, as the wrapper records it, reads as busy | M1 |
| `test_the_running_pytest_text_is_the_wrappers` | The wrapper's admission text holds the busy prefix | (consumer pin) |
| `test_write_status_replaces_the_whole_record` | Second write wins, ASCII, trailing newline, no stray file | (control) |
| `test_a_failed_replace_keeps_the_old_record` (2 cases) | Only `PermissionError` is retried (5 attempts, 4 pauses); the old record survives; the temporary file is removed | M9, M10 |
| `test_a_held_status_file_is_retried_without_real_sleep` | Retry with an injected sleep; the temporary file is in the record's directory | M12 |
| `test_an_invalid_status_is_never_written` | Validation precedes any write, for both files | M11 |
| `test_the_ledger_appends_one_line_per_run_and_closes_a_torn_tail` | Append-only; a torn line stays one bad line | M13 |
| `test_last_green_is_the_newest_green_row` | P2a's and the re-vouch's input | M21 |
| `test_consecutive_skipped_counts_only_skipped_nights` (4 cases) | Counting rule for skipped nights | M14, M15 |
| `test_consecutive_error_counts_only_error_nights` (4 cases) | Counting rule for error nights; a skipped night resets the error count | M14, M15, M26 |
| `test_validate_status_refuses_one_rule_at_a_time` (19 cases) | Each planted record breaks exactly one rule (base is valid first); the error base is `_error` | M16, M23, M25 |
| `test_check_merge_exit_codes` (8 cases) | 3 only for red under `--check-merge`; 0 for green, skipped, error, missing; 2 for unreadable or invalid | M17, M18 |
| `test_two_skipped_nights_are_reported_not_blocking` | `REPORT` at 2, not at 1; exit 0 | M19 |
| `test_two_error_nights_are_reported_not_blocking` | Error `REPORT` at 2, not at 1; exit 0 | M24 |
| `test_a_stale_status_is_reported_not_blocking` (2 cases) | `STALE` above 30 h only; exit 0 | M20 |
| `test_a_red_night_names_its_failures` | Failed and flake-listed nodes are printed | (bisect input) |
| `test_the_state_root_defaults_under_localappdata` | Default root; no guess when unset; the CLI reads the default | (paths) |
| `test_the_record_imports_only_the_standard_library_it_needs` | No subprocess, network or GitHub module | (review focus) |

Counts: 20 functions; 14 + 1 + 1 + 1 + 1 + 2 + 1 + 1 + 1 + 1 + 4 + 4 + 19 + 8 + 1 + 1 + 2 + 1 + 1 + 1 = **66 collected**.

**Focused command** (Builder after section 5, and the orchestrator on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_status.py -q -n 0 -p no:randomly
```
Expected: 66 passed. No other test file changes, and the module changes no code that another test exercises. After P-3 and P-4, the Builder also runs `tests/test_ad1184_ad_ledger.py` (section 9).

## 7. Mutation rows

The Architect did not execute these rows (a drafting call, no pytest); they are the Builder's targeted campaign. Run the baseline first. Mutate each single line in `scripts/nightly_status.py` in place, keeping a `.mutbak`, run the focused command, and restore after each row. At the end `git status` shows only the two new files (before P-3) and no `.mutbak`.

**One campaign of record.** The Builder records both files' sha256 first. If the committed files match, the orchestrator does not repeat the campaign. If the module differs, rerun every row; if only the test file differs, rerun the rows whose killing test changed.

| Row | Mutant | Expected |
|---|---|---|
| S4a-M0 | none | 66 pass |
| S4a-M1 | `if wrapper == 4 and error.startswith(LOCK_HELD_PREFIX):` becomes `if False:` | `lock-held` case and the lock-text test |
| S4a-M2 | `if manifest.get("interrupted") is True:` becomes `if False:` | `interrupted` case (reads red) |
| S4a-M3 | `if manifest.get("tree_changed") is True:` becomes `if False:` | `tree-changed` case (reads red) |
| S4a-M4 | in the `wrapper == 0` branch, `if failed:` becomes `if False:` | `green-exit-with-failures` (reads green) |
| S4a-M5 | `if not receipt_written:` becomes `if False:` | `green-exit-without-receipt` |
| S4a-M6 | `if pytest_code in (1, 2) or` becomes `if pytest_code in (1,) or` | `collection-error` (reads error) |
| S4a-M7 | `if wrapper == 2 and error.startswith(PYTEST_RUNNING_PREFIX):` becomes `if False:` | `pytest-running` (reads error) |
| S4a-M8 | `or (isinstance(failed, list) and failed)` deleted from the red condition | `internal-error-after-failures` (reads error) |
| S4a-M9 | `except PermissionError:` becomes `except OSError:` | `test_a_failed_replace_keeps_the_old_record[OSError-1-0]` (5 calls) |
| S4a-M10 | in the retry loop, `raise` becomes `break` | the `PermissionError` case (no exception) |
| S4a-M11 | in `_checked_payload`, `if problems:` becomes `if False:` | the invalid-never-written test |
| S4a-M12 | `temporary = path.with_name(...)` becomes `temporary = path.parent.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"` | the retry test's same-directory assertion |
| S4a-M13 | `line = "\n" + line` becomes `pass` | the ledger test (2 rows, `bad == 1`) |
| S4a-M14 | in `_next_streak`, `return count + 1` becomes `return count` | cases 1, 2 and 4 of both counting tests |
| S4a-M15 | in `_next_streak`, `if verdict != counted:` becomes `if False:` | case 3 of both counting tests (3, not 0) |
| S4a-M16 | in `validate_status`, `elif (verdict == counted) != (count > 0):` becomes `elif False:` | `skipped-zero`, `green-counted`, `error-zero`, `green-error-counted` |
| S4a-M17 | `if args.check_merge and payload["verdict"] == "red":` becomes `if payload["verdict"] == "red":` | `red-without-check` (exit 3) |
| S4a-M18 | the missing-record `return EXIT_OK` becomes `return EXIT_UNREADABLE` | `missing` |
| S4a-M19 | `if skipped >= REPORT_SKIPPED_NIGHTS:` becomes `if skipped > REPORT_SKIPPED_NIGHTS:` | the two-skipped test |
| S4a-M20 | `now - finished > STALE_AFTER` becomes `now - finished < STALE_AFTER` | both stale cases |
| S4a-M21 | in `last_green`, `reversed(rows)` becomes `rows` | the last-green test (finds the first) |
| S4a-M22 | add `"selection",` to `MANIFEST_FIELDS` | the fields test (`selection` is reserved for the selected gate and is no `GateResult` field) |
| S4a-M23 | delete `if payload.get("failed_nodeids") != []:` and its `append` | `green-failures` |
| S4a-M24 | `if errors >= REPORT_ERROR_NIGHTS:` becomes `if errors > REPORT_ERROR_NIGHTS:` | the two-error test |
| S4a-M25 | delete `("consecutive_error", "error"),` from `_STREAKS` | `error-zero`, `green-error-counted`, `error-count` (no problem reported) |
| S4a-M26 | in `next_consecutive_error`, `field="consecutive_error"` becomes `field="consecutive_skipped"` | error counting cases 2 (1, not 2) and 4 (2, not 1) |

## 8. Gate and completion

- **Gate.** S4a goes in the batch `ad-1391-s3a-s4a`, first, with S3a1 built on top of it. The batch has one canonical gate after both reviews converge and the base is merged in, run **without** `--serial-process-timing` (S3a's section 8 runs its demo gate with the flag separately):
  - command: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s3a-s4a --receipt logs/gates/ad-1391-s3a-s4a.receipt.json`;
  - workers: the default 12.

  Accept it only with exit 0, `failed_nodeids == []`, and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- **#1968** stays open. The orchestrator ticks S4a on its checklist when the batch merges, and adds S4b and S4c as unticked items (section 2, *The slicing*).

## 9. Tracking

**P-3** (`PROGRESS.md`, after the S1b2 bullet)

SEARCH:
```
- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays each first-parent `Merge pull request #` merge of a pinned tip since a date, from git objects alone, through the selector's own rule functions, in three columns: AD-1270f's path rules (frozen, and checked against the orchestrator's `fallback_rate.py` figure), S1 conservative (every map-dependent unknown full, hubs included) and S1 optimistic (map-independent rules only). Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
```
REPLACE:
```
- **S1b2, the selection probe (read-only).** `scripts/selection_probe.py` replays each first-parent `Merge pull request #` merge of a pinned tip since a date, from git objects alone, through the selector's own rule functions, in three columns: AD-1270f's path rules (frozen, and checked against the orchestrator's `fallback_rate.py` figure), S1 conservative (every map-dependent unknown full, hubs included) and S1 optimistic (map-independent rules only). Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
- **S4a, the nightly record and its merge check.** `scripts/nightly_status.py` owns the nightly full gate's record on the host (default `%LOCALAPPDATA%\ProbOS-gate\nightly`, outside every repository and the vessel's data). A gate manifest reads as green, red or error, or as busy when the wrapper refused admission (the gate lock held, or another pytest running). `status.json` is replaced whole (temporary file, fsync, `os.replace`, a bounded retry while a reader holds it), and the same record is appended to `nightly-ledger.jsonl`. `--check-merge` exits 3 on a red night; green, skipped, error and no record do not block, and an unreadable record exits 2. Two skipped nights in a row, two error nights in a row (a broken serial pass refuses with exit 5 each night) and a record older than 30 h are reported without blocking. Nothing runs the nightly yet: S4b adds `scripts/nightly_gate.py`, which spawns the full gate with `--serial-process-timing`, and S4c its launcher and the Captain's steps. Contract `prompts/ad-1391-s4-nightly-gate.md`.
```

**P-4** (`DECISIONS.md`, after the S1b2 selectability bullet)

SEARCH:
```
- *S1b2: the selectability control reads the optimistic figure, and an unreadable tip or object stops the run.* A window in which no merge is selectable under the conservative figure is a STOP or INDETERMINATE reading, not a broken probe, so it must print. The optimistic column fails a merge only on map-independent rules, so a window that holds a docs-only merge (`53fb5cfd`'s holds `664520fe` and `53b90d91`) has a selectable optimistic merge unless the probe is broken. A tip that is not a commit, or a git object the run cannot read, leaves no row to trust: the run prints only the failed premise.
```
REPLACE:
```
- *S1b2: the selectability control reads the optimistic figure, and an unreadable tip or object stops the run.* A window in which no merge is selectable under the conservative figure is a STOP or INDETERMINATE reading, not a broken probe, so it must print. The optimistic column fails a merge only on map-independent rules, so a window that holds a docs-only merge (`53fb5cfd`'s holds `664520fe` and `53b90d91`) has a selectable optimistic merge unless the probe is broken. A tip that is not a commit, or a git object the run cannot read, leaves no row to trust: the run prints only the failed premise.
- *S4a: only a red night blocks a merge, and red means pytest reported failures.* A night is red when pytest ran and exited 1 or 2 (failures or a collection error), or the controller recorded failed nodes. A refused admission (the gate lock, another pytest) is busy: it is retried until the deadline, then recorded as skipped. Anything else that is not green is error: an interrupted run, a changed tree, a green exit without its receipt, a collection-validation failure. An infrastructure fault therefore never freezes main. Two error nights in a row, or two skipped nights in a row, are reported to the Captain instead, because an error that repeats every night (a broken serial pass refusing with exit 5) would otherwise never surface.
- *S4a: the map block reads `not-built` until S2.* A green night without a map records `map.status = not-built` and stays green: the gate receipt is the evidence, and the map is not. S2's capture fills `captured`, `revouched`, `refused` or `error` through a hook that S4b calls, with no change to the record's schema.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, which must exit 0;
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Expected to move: the `PROGRESS.md:<line>` references that P-3's added line shifts, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

Scope: the two new files and the two tracker hunks (plus the regenerated ledger pair). Properties:
- **(a) No GitHub, network or subprocess.** `scripts/nightly_status.py` imports only the standard-library modules in `ALLOWED_IMPORTS`. It writes only the two files it is given (`status.json` with its temporary sibling, and the ledger) and prints only from `_say`.
- **(b) Atomic status.** The temporary file is created exclusively (`"x"`) in the record's own directory, flushed and fsynced before the replace, and unlinked on every path. Only `PermissionError` is retried, at most 5 attempts. An invalid record raises before any file is created.
- **(c) The verdict table is exact** (section 2 and the 14 cases). Busy needs the refusal text as the *first* error. Interrupted and changed-tree runs are error before any red rule applies. Green needs exit 0, no failed nodes and the receipt.
- **(d) Exit codes.** `--check-merge` exits 3 only for a valid red record. A missing record exits 0. An unreadable or invalid record exits 2 in both modes. Without `--check-merge`, red exits 0.
- **(e) Append-only ledger.** No ledger line is rewritten or deleted; a torn tail is closed with a newline before the new row.
- **(f) Consumer pins.** `MANIFEST_FIELDS` are `GateResult` fields; the two busy prefixes are the wrapper's texts. The tests load `run_test_gate.py` under a private module name and remove it afterwards.
- **(g) Hermetic tests.** Every path is under `tmp_path`; `main()` always gets an explicit `environ` or `--state-root`; there is no real sleep, network or `LOCALAPPDATA` read.
- **(h) Engineering Principles.** No `print` outside `_say`; exception tiers as section 2 says; type annotations on every public function.
- **(i) Scope.** No other file changes; no `nightly_gate.py`, document or scheduled task.
- **(j) Both night counts.** The record has 25 fields, `consecutive_error` right after `consecutive_skipped`. `validate_status` holds each count to the same rule through `_STREAKS`: a non-negative `int` (not `bool`), above 0 exactly when the verdict is the one it counts. `next_consecutive_skipped` and `next_consecutive_error` share `_next_streak`; any other verdict resets the count. `REPORT` lines print at 2 or more of either and never change the exit code.

The consumers that must accept the change:
- S4b's `nightly_gate.py`, which builds `NightlyStatus`, calls `classify_manifest`, `write_status`, `append_ledger`, `read_status`, `read_ledger`, `last_green`, `next_consecutive_skipped` and `next_consecutive_error`, and uses `NOT_BUILT`; it spawns the wrapper with `--serial-process-timing` (after S3a1 merges) and adds `serial_pass` to `MANIFEST_FIELDS`;
- S5's merge-time standing order, which runs `nightly_status.py --check-merge` and reads exit 3;
- P2a (bisect) and P2b (week report), which read the ledger through `read_ledger`;
- S3a1's manifest (section 3, step 5), built after S4a in the same batch;
- Linux CI (`.github/workflows/ci.yml`), where `LOCALAPPDATA` is unset and `GateLock` uses `fcntl`.

## 11. What this does NOT change

- `scripts/run_test_gate.py`, its receipt, manifest and lock; `scripts/gate_flake_record.py`; the flake record.
- `scripts/select_tests.py`: no tier or `SELECTOR_SELF_PATTERNS` entry (section 2, *What S4 does NOT do*).
- Any standing order (`.github/agents/orchestrator.agent.md`, `.github/copilot-instructions.md`, `docs/development/engineering-principles.md`): S5.
- `config/system.yaml`, anything under `src/probos`, `config/` or `pyproject.toml`. No vessel restart.
- No scheduled task, worktree, fetch, gate run, map capture or bisect: S4b, S4c, S2 and P2a.

## 12. Acceptance criteria

1. On the base, P-1 and P-2 create the two files, and P-3 and P-4 each match once. The ledger regenerates with `--check` exit 0, `tests/test_ad1184_ad_ledger.py` passes, and the pair moved only as section 9 says.
2. The focused command passes 66.
3. S4a-M1 to S4a-M26 are each killed as section 7 says (the campaign of record).
4. No file changes outside `scripts/nightly_status.py`, `tests/test_ad1391_nightly_status.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. No `.mutbak` file is left in the worktree.
5. The Diff Reviewer's properties (a) to (j) hold.
6. The orchestrator's cross-slice check with S3a1 (section 3, step 5) is recorded in the batch report.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `3cd50956`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:PROGRESS.md HEAD:DECISIONS.md HEAD:scripts/run_test_gate.py HEAD:scripts/gate_flake_record.py HEAD:scripts/select_tests.py` | `3cd50956...`, `64dc9d6b...`, `010daff1...`, `42e37378...`, `062d5a55...`, `5baa65b8...`, `d37acb9a...` |
| line endings | `git ls-files --eol PROGRESS.md DECISIONS.md scripts/run_test_gate.py scripts/gate_flake_record.py` | `i/lf w/crlf` for all four |
| `GateLock` is non-blocking and raises | read `run_test_gate.py:210-276` | `msvcrt.LK_NBLCK` `:223`; `fcntl.LOCK_EX \| fcntl.LOCK_NB` `:228`; `RuntimeError(f"Another run_test_gate.py invocation owns {self._path} ({owner})")` `:260-262` |
| lock path, common dir | read `:459-468` | `rev-parse --git-common-dir`; `/ "probos-test-gate.lock"` |
| linked worktrees share the lock | read `tests/test_run_test_gate.py:423-437` | `assert linked_lock == main_lock` |
| a second `GateLock` in one process is refused | read `tests/test_run_test_gate.py:405-414` | `pytest.raises(RuntimeError, match="Another run_test_gate.py")` |
| lock refusal is exit 4 with the manifest written | read `:1992-1993`, `:2151-2162`, `:2253` | `GateLock(lock_path)` inside the `try`; `snapshot_before is None` → `GATE REFUSED`, `wrapper_exit_code = 4`, `error = _exception_text(exc)`; `_write_manifest` in `finally` |
| another pytest is exit 2, first or later error | read `:2000-2018` | `"Another pytest process is already running; wait for it to finish: "` `:2003`, appended after worktree errors; `wrapper_exit_code = 3 if tree_changed else 2` |
| interrupt, changed tree, receipt failure | read `:2125-2150`, `:2163-2172`, `:2254-2278` | `wrapper_exit_code = 3` on tree change; `130` and `interrupted = True`; receipt failure → `5` |
| manifest fields | read `:167-207` | `GateResult`: `label`, `elapsed_seconds`, `wrapper_exit_code`, `pytest_exit_code`, `interrupted`, `error`, `tree_changed`, `log_path`, `junit_path`, `collection_path`, `worker_exit_log_path`, `tested_tree`, `failed_nodeids`, `flake_listed` |
| `flake_listed` is computed by the wrapper | read `:1637-1650`, `:2206` | `_flake_listed(repo_root, failed_nodeids)` from `docs/development/gate-flake-record.json` |
| artefact names and receipt rule | read `:471-483`, `:1946-1967` | `logs/gates/<UTC stamp>-<label>-<head12>-p<pid>-<nonce>.{log,xml,json}`; `.collection.json`, `.workers.jsonl`, `.failures.jsonl`; `--receipt` inside `logs/gates`, refused if it exists |
| atomic receipt pattern | read `:1861-1870` | temp `.{name}.{uuid}.tmp`, `"x"`, fsync, `os.replace`, `unlink(missing_ok=True)` in `finally` |
| CLI and default workers | read `:114`, `:1921-1931` | `DEFAULT_WORKERS = 12`; `--label`, `--preflight-only`, `--repo-root` (default `Path(__file__).parents[1]`), `--receipt`, `--workers`, `--dist` |
| console writes need stdout | read `:956-960` | `sys.stdout.write` |
| `_exception_text` | read `:962-965` | `str(exc)` plus notes, joined by ` \| ` |
| flake record has no `flake_listed` reader; manifests read by stem | read `gate_flake_record.py:1-48`, `:263-308` | `load_run(path)` uses `path.with_suffix(FAILURES_SUFFIX)`; `manifest_paths(gates_dir)` excludes `.receipt.json`, `.collection.json` |
| `_say` pattern | read `gate_flake_record.py:395-401` | `backslashreplace` |
| scripts and `print` | grep `print\(` in `docs/development/engineering-principles.md` | `:78` "`print()` is only for CLI/shell user-facing output" |
| the gate standing order | read `.github/agents/orchestrator.agent.md:155-164` | canonical wrapper, receipt, "A serial rerun is diagnostic only", flake record |
| scheduled tasks are documented, not in the repo | read `.github/agents/orchestrator.agent.md:176-186`; `DECISIONS.md:15` | "the trim watcher on the Captain's machine"; "a scheduled task writes `d:/ProbOS/logs/session-log-status.json`"; "The trim watcher ... is not in this repository" |
| the speech lane shares the common dir | read `D:\ProbOS-speech\.git`; read `D:\ProbOS\.git\worktrees\ProbOS-speech\commondir`; `git rev-parse --git-common-dir` here | `gitdir: D:/ProbOS/.git/worktrees/ProbOS-speech`; `../..`; `D:/ProbOS/.git` |
| a new `scripts/*.py` is full already | read `select_tests.py:1387-1395` | `.py` not measured and not `tests/` → `unknown-module` |
| tiers and self patterns | read `select_tests.py:251-313` | gate tooling `:264-267`; `SELECTOR_SELF_PATTERNS` `:304-313` |
| Python version | grep `requires-python` in `pyproject.toml` | `:9` `>=3.12` (`datetime.fromisoformat` accepts `Z` and offsets) |
| test-module loading pattern | read `tests/test_bf1030_flake_record.py:26-32`, `tests/test_run_test_gate.py:24-30` | `spec_from_file_location`, `sys.modules[name] = module` |
| `/logs/*` is ignored | grep in `.gitignore` | `:121` `/logs/*` |
| amendment base unchanged (2026-11-30, about 15:10Z) | `git rev-parse HEAD HEAD^{tree}` in this worktree | `3cd5095605afeaa9188f314a7d428f75b0b85784`, `64dc9d6b49cac26dfa02661e919dfdd418a12936` |
| no line-length setting to honour | grep `line-length\|line_length` in `pyproject.toml` | no match; new lines kept within 100 columns, as the existing P-1 and P-2 lines are |
| S3a's flag is off by default and the nightly is to pass it | read `logs/architect/inputs/prompt-s3a.md:5`, `:64`, `:137` | "off by default ... the nightly (S4b) passes the flag"; "S4b spawns the wrapper full with `--serial-process-timing`, including its `--now` runs; it reads `failed_nodeids`, `serial_pass` and `tested_tree`" |
| S3a's verdicts as S4a reads them | read `prompt-s3a.md:159-163`, `:2055` | serial-pass node failure: pytest 1 and the node in `failed_nodeids` (red); serial pytest exit 2 (red); proof refusal: wrapper 5, pytest 0, `failed_nodeids` `[]` (error); `serial_pass` a new defaulted `GateResult` field |
| S3a names this amendment | read `prompt-s3a.md:2220`, `:2234` | "S4b's tests pin its spawned command (the S4a amendment named in section 16)"; "S4b must spawn it with the flag" |
| batch order | read `prompt-s3a.md:151`, `:1987` | "S4a is built, reviewed and committed first; S3a1 is built on top of it"; batch `ad-1391-s3a-s4a`, gated once without the flag |
| tracker anchors | grep -c `S1b2, the selection probe \(read-only\)` and `S1b2: the selectability control reads the optimistic figure` in `*.md` | `PROGRESS.md:1` (line 6), `DECISIONS.md:1` (line 31); the other 2 hits are in `prompts/ad-1391-s1b2-selection-probe.md` |

**Each SEARCH occurs exactly once at the base:**
- P-3: `S1b2, the selection probe (read-only)` occurs once in `PROGRESS.md`, at line 6. The block is that one line.
- P-4: `S1b2: the selectability control reads the optimistic figure` occurs once in `DECISIONS.md`, at line 31. The block is that one line.
- P-1 and P-2 create new files (section 14).

## 14. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| none of S4's files, nor this prompt, exist yet | `ls scripts/nightly_gate.py scripts/nightly_status.py tests/test_ad1391_nightly_status.py docs/development/nightly-gate.md prompts/ad-1391-s4-nightly-gate.md` | all five "No such file" | yes |
| nothing references the nightly's names | grep `nightly_status\|nightly_gate\|ProbOS-gate\|nightly-ledger` (excluding `logs/`) | no files | yes |
| no scheduled task is defined in the repository | grep `ScheduledTask\|schtasks\|trim watcher` (excluding `logs/`) | only the product's `TaskScheduler` (`src/probos/cognitive/task_scheduler.py`, unrelated), `command_policy.py:193` (a denylist) and standing-order text naming the Captain's machine | yes |
| no script already writes under `%LOCALAPPDATA%\ProbOS-gate` | grep `ProbOS-gate\|LOCALAPPDATA` in `scripts/` | only `bf735_retire_room_workspace_rows.py:58,63` and `tts_audio_inventory.py:40,276`, both the vessel's `ProbOS\data` | yes |
| the base has no `--serial-process-timing` flag, so S4a cannot pin it | grep `serial-process-timing\|serial_process_timing\|serial_pass` in `scripts/` (2026-11-30, amendment) | 0 matches | yes |
| no reference-project row covers CI, gates or test selection | grep `(?i)\b(ci\|gate\|pytest\|test\|scheduler\|cron)\b` in `docs/research/reference-projects.md` | `:35` Aider, `:51` Google ADK, `:58` RAGFlow (agent projects; the hits are incidental) | yes |

**Not verified (no command was run):**
- that the two new files pass, and that the 26 rows die as section 7 says (drafting calls, no pytest). The amendment re-checked every case and row against P-1 by reading only;
- `git -C D:/ProbOS-speech rev-parse --git-common-dir` was denied by the bridge. The finding rests on reading the clone's `.git` file and the main repository's `worktrees/ProbOS-speech/commondir` (section 13);
- that `os.replace` raises `PermissionError` on this host while a reader holds `status.json` (documented behaviour; see section 15). The retry is tested with an injected failure;
- S3a1's manifest changes against code: only its amended prompt was read (the copy under `logs/architect/inputs/`); S3a1 is not built, and section 3, step 5 checks the built code;
- whether `pythonw.exe` exists beside the venv's `python.exe` (S4c's concern; the design's task line uses it).

## 15. Prior Art and Blind Spots

Date used: 2026-11-30. `docs/research/reference-projects.md` has no CI, gate or test-selection row (section 14), so no row is overdue for this problem and no row update is needed. Two targeted searches:

- **Periodic full runs as the backstop for selective testing.** Google's TAP runs selected tests before submission and, after submission, periodically schedules the affected tests. Breakages it finds go to culprit finding (bisection or the flake-aware FACF), and the SafeRevert work recommends reverts of breaking changes ([What Breaks Google?](https://research.google/pubs/what-breaks-google/), [ICST 2024](https://hackthology.com/pdfs/icst-2024.pdf), [Speculative testing](https://hackthology.com/speculative-testing-at-google-with-transition-prediction.html)). **Adopted in shape:** the nightly is the periodic unselected run, red names the failed nodes and which are flake-listed (Q4's red procedure, step 1, reruns when every failure is flake-listed, a crude flake-aware step), bisect is P2a, and revert is the default. **Not adopted:** prediction-driven scheduling; one host and one night need none.
- **Atomic replace on Windows.** `os.replace` is documented as atomic on POSIX only, and on Windows it fails with `PermissionError` while another process holds the target open. Projects retry: Uranium's `SaveFile` loops on `PermissionError` ([source](https://sources.debian.org/src/uranium/5.0.0-9/UM/SaveFile.py)), `esl01-atomicfile` retries with backoff ([source](https://docs.rs/crate/esl01-atomicfile/latest/source/src/lib.rs)), LUCI retries "Access denied" ([source](https://chromium.googlesource.com/infra/luci/luci-go/+/b00442272dfc/tokenserver/cmd/luci_machine_tokend/file.go)), and python/mypy#3215 recommends a Windows retry wrapper ([issue](https://github.com/python/mypy/issues/3215)). **Adopted:** a bounded retry on `PermissionError` only (5 attempts, 0.1 s), with the temporary file in the same directory. **Not adopted:** exponential backoff, because a reader holds `status.json` for milliseconds.

**Blind spots (named, not fixed here):**
1. **S3a's serial pass and the verdict.** S3a's amended prompt (section 3, step 8) gives a marked node failing in the serial pass pytest 1 and the node in `failed_nodeids` (red), and a serial pass pytest ends with exit 2 pytest 2 (red). A proof refusal is wrapper 5 with pytest 0 and no failed node, which reads `error` and does not block; a broken proof does that every night, which is why two error nights in a row print a `REPORT`. Section 3, step 5 checks the built code before the batch freezes.
2. **A real defect that reads as error.** A collection-validation failure (wrapper 5, pytest 0, for example a test file the run did not collect) is error, not red, so it does not block. It is printed with its reason; S5 must make an error night a triage step.
3. **A task that stops running.** The record then stays as it was, possibly green. The `STALE` line reports it after 30 h but does not block, because Q4 makes only red block.
4. **Windows replace atomicity is undocumented.** A reader sees the old or the new file in practice (a rename within one NTFS directory). A reader that holds the file through all 5 attempts makes the write fail loudly; S4b records that as its own exit code, and the previous record stands.
5. **Ledger growth.** One line of about 1.5 KB a night, about 0.5 MB a year; no rotation.
6. **A lane in a separate clone** has its own gate lock and does not contend with the nightly (section 2, *The lock across lanes*).
7. **Clock skew between `finished_at` and the reader.** Times carry their zone; staleness compares aware datetimes. A future `finished_at` reads as fresh.
8. **A skipped night resets the error count.** Error, skipped, error, skipped never reaches 2 in a row. Accepted: the `error:` line prints on every error night, and the record shows the last one.
9. **A nightly that forgets the flag** runs the marked tests in its parallel run and passes or fails as a per-change gate does. Nothing in S4a can refuse it; S4b's test of `wrapper_command` is the guard.

## 16. Review history (append-only)

- **Draft (2026-11-30).** Drafted by `claude-architect` (headless) at `3cd50956`, the head of the first AD-1391 batch. It splits S4 into S4a (this prompt, built here), S4b (the run stage) and S4c (the launcher and the document), and fixes the record's schema, the verdict rules, the S2 map interface, the re-vouch rule, the runner protocol and the lock rules for all three. Not run: pytest, the mutation rows, any script.
- **Amendment (2026-11-30, about 15:10Z), for decision (A) on #1968.** Amended in place by `claude-architect` (headless) at the same base `3cd50956`, from the cross-slice check made while amending S3a. Reason: the measured cost of an always-on serial pass (about 9 to 9.5 minutes a gate against a 3-minute acceptance, 134 gates) put it behind `--serial-process-timing`, off by default, with the nightly as the caller that passes it. Two changes follow:
  1. **The spawned command.** Section 2 now names `<worktree>/scripts/run_test_gate.py --serial-process-timing --label nightly-<run_id> --receipt logs/gates/nightly-<run_id>.receipt.json` (no `--workers`). The flag exists only once S3a1 merges, so S4a spawns nothing and pins no flag; S4b builds the list in `wrapper_command`, its tests pin it, and its runner's `run_wrapper` now takes that `argv`. S4b also adds `serial_pass` to `MANIFEST_FIELDS` when it reads it. Section 3 step 5, section 8 (the batch `ad-1391-s3a-s4a`, S4a first, gated without the flag), P-3 and the consumers list follow.
  2. **Error-night reporting.** Under (A) a broken serial pass refuses with exit 5 every night, which reads `error` and never blocks, so S4a reports it: `REPORT_ERROR_NIGHTS = 2`, the field `consecutive_error` (25 fields), `next_consecutive_error`, and `REPORT: N error nights in a row; tell the Captain (not blocking)` with exit 0. The two counters share `_next_streak`, and `validate_status` checks both through `_STREAKS` (DRY, rather than a copied block). P-1, P-2, the schema table, the time rules, the rejected designs, section 6 (20 functions, 66 cases), section 7 (M14 to M16 reworded for their moved anchors; M24 to M26 added), section 10 (property (j)), section 12, P-3, P-4 and section 15 (blind spots 1, 8, 9) follow.
  Re-checked by reading, since nothing ran: every planted record in `VALIDATE_CASES` against the new `validate_status` (each base valid, each case one problem, the `_error` base included); `_error` and the `CHECK_CASES` `error` record stay below the report threshold; the two-error test's records are fresh against `NOW`; each new and reworded mutation row against the test that kills it; the sum line; the P-3 and P-4 SEARCH blocks unchanged. S3a's amended prompt was read for its batch order, its verdicts and the sentence naming this amendment (section 13).
- **Review round 1 (2026-12-01, about 01:00Z), BLOCKED, three findings.** Diff Reviewer (gpt-6.1-sol) on the staged tree `73db89ef` over HEAD `36a1d3c0`. The orchestrator confirmed the first two by running the module and the third by searching the wrapper. Dispositions by `claude-architect` (headless, read-only consult):
  1. *P2, injected-only, new.* `classify_manifest` returns green for exit 0 with `failed_nodeids` null (the wrapper's "unknown"), which `validate_status` then refuses, so a classified green cannot be written. Reach: an unreadable controller `failures.jsonl` at exit 0. All 8 current-schema green manifests on hand record `[]`. **Carried to S4b** as S4b-R1 (#1968); S4a has no writer.
  2. *P2, injected-only, new.* `validate_status` accepts records missing a key or holding a wrong type (`receipt` absent, `schema_version: True`, `tree: 17`, `started_at: "not a time"`), and `last_green` passes such a ledger row through, so a caller that indexes its missing `receipt` raises `KeyError`. Reach: a hand-edited record or a mistyped `NightlyStatus` from S4b. **Carried to S4b** as S4b-R2 (#1968): the first writer must not merge without it, so no such row can exist.
  3. *P3, ordinary reach (documentation), new.* The `REPORT_ERROR_NIGHTS` comment (P-1, then line 264) stated S3a1's serial-pass refusal as present fact at a HEAD without that pass. **Fixed:** reworded as a condition ("When the nightly runs S3a1's serial pass, ..."), so the comment stays true at S4a, at S3a1 and after S4b. P-3 and P-4 stand: P-3 already says nothing runs the nightly yet, and P-4 states it hypothetically. No test reads the comment, and no mutation row or test case changes.
  Passed in round 1: section 10 (a) to (j); the four real manifests classify as specified; every `MANIFEST_FIELDS` name is a key of the real green manifest; M9 and M25 were killed again in memory; the tests are hermetic and do not sleep.
- **Review round 2 (2026-12-01, about 01:33Z), BLOCKED, one finding.** Diff Reviewer (gpt-6.1-sol) on the repair's delta. *P3, ordinary reach (documentation), new, a regression of the carry-over text:* item 2 above named `last_green` as the call that raises `KeyError`; `last_green` returns the selected row, and only a caller that indexes the missing `receipt` raises (the orchestrator confirmed it by running both). **Fixed** in item 2 above and in the S4b-R2 text on #1968. Round 2 verified finding 3's repair: the comment agrees with S3a1's contract, the module equals the amended P-1 block (`5ebebcd7`), the tests and tracker hunks are unchanged, and the ledger pair is program output (`--check` exits 0).
