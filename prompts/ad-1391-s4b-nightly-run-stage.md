# AD-1391 S4b2 (#1968): the nightly run stage (`scripts/nightly_gate.py`)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01 about 06:15Z, the B2 batching decision (read-only consult b2plan)

**File in the repository:** `prompts/ad-1391-s4b-nightly-run-stage.md`. It holds the slicing of AD-1391's B2 work into batches B2a and B2b (section 2) and batch **B2b**'s gate and acceptance (section 8), and builds **S4b2**, the first slice of B2b. The other slices: S4b1 (`prompts/ad-1391-s4b1-record-and-evidence-requirements.md`) and S3a2 (`prompts/ad-1391-s3a2-gate-balance-serial-evidence.md`), batch B2a; S4c (`prompts/ad-1391-s4c-nightly-launcher.md`), batch B2b.
**Status:** ready to build once batch B2a (S4b1, S3a2) has merged to `main`. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`. **Number:** none allocated.
**Design this builds:** S4's fixed design, `prompts/ad-1391-s4-nightly-gate.md` section 2 (*The S2 interface*, *Re-vouch*, *Paths and safety*, *Time and lock rules*, *How the scripts meet the Engineering Principles*) and section 15, with the three deviations of section 2 below.
**Base:** `526fbb3d8689e5779af9fd2b37533e71bf8ac5c4` (tree `d06eaf1acec424eebd60c6f4c697c938b2037b75`), the head of batch B1, plus S4b1's and S3a2's commits (batch B2a; B2b's worktree starts from `main` after B2a's merge, and any other commit `main` carries then must leave each SEARCH below matching once: a non-match is section 3's hard stop). Blobs at `526fbb3d`:
- `scripts/nightly_status.py` `5ebebcd7c9574e2b5fccc3d9c9cc708f3942fb78` (P-3; S4b1 edits other lines of it)
- `scripts/run_test_gate.py` `1ae178ec6544102b99670746d0023fbdbb394648` (read and loaded by path, not edited here)
- `PROGRESS.md`, `DECISIONS.md`: after S3a2 (P-4, P-5).

**Estimated tests:** one new file, `tests/test_ad1391_nightly_gate.py`: 39 functions, **59 collected** (round 1 repair). No existing test changes.
**Size:** `scripts/nightly_gate.py` about 590 lines and its tests about 780, both given verbatim (P-1, P-2), as S4a was.
**Line endings:** the tracker working copies are CRLF; blocks are LF. Create the two new files with LF. ASCII only.

---

## 1. Problem

The record (S4a) and its merge check exist, but nothing runs the nightly: `scripts/nightly_gate.py` does not exist (section 14). The S4 design fixes what it must do (S4 prompt, section 2): spawn the canonical wrapper unselected with `--serial-process-timing`, poll the gate lock, record green, red, skipped or error, re-vouch an unmoved main, call the map hook, and never push or print. S3a1's flag is in the wrapper now (`run_test_gate.py:2373-2380`, default off), and `serial_pass` is a `GateResult` field (`:234-236`), so S4b2 can spawn and pin both.

## 2. Solution

### The slicing of B2 into two batches (decision 1)

| Batch | Slice, in build order | Prompt | Files | Size |
|---|---|---|---|---|
| **B2a** | **S4b1** | `ad-1391-s4b1-record-and-evidence-requirements.md` | `nightly_status.py`, `run_test_gate.py`, their two test files | about 330 changed lines, given as SEARCH/REPLACE |
| **B2a** | **S3a2** | `ad-1391-s3a2-gate-balance-serial-evidence.md` | `select_tests.py`, one pin in `test_ad1270f_impact_selector.py`, a new test file | about 330 lines |
| **B2b** | **S4b2** (this) | `ad-1391-s4b-nightly-run-stage.md` | `nightly_gate.py` (new), its test file (new), one line of `nightly_status.py` | about 1,200 lines, verbatim |
| **B2b** | **S4c** | `ad-1391-s4c-nightly-launcher.md` | the launcher stage in `nightly_gate.py`, a new test file, `docs/development/nightly-gate.md` | about 650 lines |

| Batch | Broad gate | Merges |
|---|---|---|
| **B2a** | without the flag: `run_test_gate.py --label ad-1391-b2a --receipt logs/gates/ad-1391-b2a.receipt.json` (S4b1's and S3a2's section 8) | first |
| **B2b** (S4b2, S4c, BF-1035) | the live run of the run stage, whose wrapper receipt is the batch's gate receipt (section 8) | after B2a |
| **B3** (S2a, S1c1) | without the flag | after B2b |

Order: S4b1, S3a2 (batch B2a, gated and merged), then S4b2, S4c and BF-1035 (#2006, `prompts/bf-1035-host-client-removal-wait.md`; batch B2b, joined 2026-12-01 after the first live night, section 8), each slice built, reviewed and committed on its own. Two batches because four slices exceed the three-item WIP limit (`.github/agents/orchestrator.agent.md`, Batched execution). S4b1 first because S4b2 is the first writer of the record and the carried requirements say it must not merge without S4b-R1 and S4b-R2; B2a's merge settles that. S3a2 goes in B2a because B1's flagged demo gate already gave it real artefacts (S3a2's section 8), and S4b1's wrapper edits touch error paths only, so they do not change what those artefacts look like. S4c stays with S4b2 so that the live run proves the dispatch and default stage the Captain registers (S4c's C-6, C-7). B3 follows B2b because S2a replaces `default_map_hook()`'s body, in S4b2's module.

S4b2 alone is above the 600-line guide; it stays one milestone because both files are given verbatim (S4a's precedent, S4 prompt section 2): two creates, a one-line edit, two tracker hunks, the ledger regeneration and a 24-row campaign. Splitting the module from its tests would leave an untested writer on the branch.

### What the run stage does

`scripts/nightly_gate.py` (P-1) runs one night and records it. Its stages: S4b2 builds `--stage run` (the only choice, and the default, until S4c adds `launch`).

1. **Start.** `run_id` is the local start time (`YYYYMMDD-HHMMSS`). `previous` is `read_status(status.json)`, read before the night's own write; both night counts come from it through `next_consecutive_skipped` and `next_consecutive_error` (S4 prompt, *Time and lock rules*).
2. **The commit.** `git rev-parse HEAD` in the worktree. Not an object id: an error night.
3. **Re-vouch.** `revouch_source(rows, commit)` walks the ledger newest first: the newest green or red row decides. A green row on this commit is the source; a red row (on any commit) or a green on another commit means the gate runs. The source's archived receipt must exist under the state root with its recorded sha256, or the gate runs. A re-vouch records `green`, `gate_ran = false`, `vouched_from` = the run that ran the gate (the source's own `vouched_from` when the source is itself a re-vouch), and the source's `tree`, `receipt`, `receipt_sha256` and `manifest`, with `failed_nodeids = []`, and calls `hook.revouch`.
4. **The gate.** The deadline is `deadline_for(start, --deadline)` (section 2, deviation 3). The gate lock is `<git common dir>/probos-test-gate.lock` (`gate_lock_path`). Loop: at the deadline, a skipped night; when `gate_lock_free`, spawn `wrapper_command(...)` with `run_wrapper`, find the one new manifest named for the label (`manifest_pattern`), classify it; busy polls again after 60 s, when the wrapper's exit code agrees with its manifest (otherwise the run is the night, an error); anything else is the night. A probe that finds the lock held sleeps 60 s.
5. **The night's record.** The wrapper's exit code must equal the manifest's, or the night is error. A green or red manifest must have tested the commit's own tree (`tested_tree` equal to `git rev-parse --verify <commit>^{tree}`, read before the wait), or the night is error. A green manifest must show the serial pass was requested (`serial_pass_problem`: no block, or `reason == "not requested"`, is error). The manifest, JUnit report and collection artefact are copied to `<state root>/<YYYY-MM-DD>/`; on green the receipt too, with its sha256. A failed archive, a green manifest whose JUnit report or collection artefact is missing included, turns green into error and leaves red and error as they are. On green, `hook.capture` runs; a hook that raises or returns no valid `MapOutcome` records `map.status = error` and never changes the verdict.
6. **Write.** Under `nightly.lock`: `append_ledger`, then `write_status` (Q4's order). A fault while building the night becomes an error night; a fault while writing it exits 6 with nothing more recorded.

Exit codes of `nightly_gate.py`: **0** a night was recorded (any verdict); **2** no state root (`LOCALAPPDATA` unset and no `--state-root`) or an argument error; **4** another nightly holds `nightly.lock`; **6** the record could not be written. The verdict is read with `nightly_status.py`, never from the exit code.

### Deviations from the S4 design (decided here)

1. **A red night is never re-vouched away.** The S4 text re-vouched any night whose commit equals the last green's, and reran only a `--now` after red. A scheduled night after a red on the same commit would then record green from the older receipt and lift the merge block with no new evidence. Now any night (scheduled or `--now`) whose newest green-or-red row is red runs the gate. This strengthens the control; it weakens none.
2. **Two locks, not one (S4c).** The S4 text has the launcher hold `nightly.lock` while its re-run child runs. A child is a separate process and cannot hold a lock its parent holds (`GateLock` is one non-blocking OS lock per open handle, `run_test_gate.py:246-257`). So the run stage holds `nightly.lock` for the whole night (here), and S4c's launcher holds a second lock, `launch.lock`, across its fetch, checkout and the child's run. A second launcher is refused by `launch.lock`; a second run stage by `nightly.lock`.
3. **A late start waits at most 4 hours.** The S4 text made `--deadline 05:00` the next 05:00 after the start. With the task's `StartWhenAvailable` (S4c), a machine that slept through 01:00 starts the task on waking, at 08:00 say, and would then wait for the lock until 05:00 the next day, past the task's time limit. `deadline_for` takes the next `HH:MM`, but never later than start + 4 h (`MAX_WAIT`, the same 4 h `--now` waits). The arithmetic is in UTC, so the cap is 4 h of real time whatever the clock's zone; the clock time is read at the start's UTC offset (`SystemRunner.now()` has a fixed offset), so on the night the clocks go forward a `05:00` deadline falls at 06:00 by the new clock, still within the cap.

### What S4b and S3a2 must not contradict, and what this slice does not change (decision 5)

- S4a's record: the 25 fields, `MAP_STATUSES`, the verdict table, the exit codes and the CLI stay as S4a and S4b1 left them; S4b2 adds `serial_pass` to `MANIFEST_FIELDS` (P-3), as the S4 prompt said it would.
- S3a1's wrapper: S4b2 spawns it with `--serial-process-timing`, and with `--workers N` only when the nightly is given `--workers N` (otherwise the wrapper's default 12), and reads only `GateResult` fields. It edits nothing in it.
- **The texts that say "the AD-1391 nightly is to pass it"** (`run_test_gate.py:116`, `:2378`, `pyproject.toml`'s marker description, the docstring of `tests/test_bf1030_process_timing_marker.py`, `docs/development/engineering-principles.md:53`) stay as they are. S3a's prompt (section 2, *What S3a leaves*) assigned their rewording to S4b. They remain true until the Captain registers the task, nothing runs the nightly before then, and one of them is a standing order that B2 must not edit. **S5** rewords all five with its standing-order edits.
- **Always-full rules: nothing to add.** `scripts/nightly_gate.py` is a `.py` outside `src/probos/` and `tests/`, so the selector already sends it full as `unknown-module` (`select_tests.py:1387-1400`); the new test files select themselves; `SELECTOR_SELF_PATTERNS` (`:304-313`) names the selector's own files only. S2 decides whether the nightly's files join the gate-tooling tier.

### How the script meets the Engineering Principles under `pythonw.exe`

- **No console.** Under `pythonw.exe` `sys.stdout` and `sys.stderr` are None. The script never calls `print` (a test parses it); `main()` attaches a `logging.FileHandler` on `<state root>/nightly-gate.log` to the logger `probos.nightly_gate` and removes it on exit. The wrapper writes its console (`run_test_gate.py:985-989`), so the nightly spawns the sibling `python.exe` (`default_python`) with stdout and stderr appended to the night's `<label>.wrapper.log`, and `CREATE_NO_WINDOW` so no console window opens.
- **Exceptions, by tier.** Log-and-degrade: a fault in the night becomes an error night (`run_night`); a hook fault becomes `map.status = error`; an archive failure turns green into error. Propagate, at the top: a record that cannot be written is logged with its traceback and exits 6 (`_record_under_lock`). Swallow: none.
- **Injection.** The processes a night spawns (git, the wrapper), its gate-lock probe, its clock and its sleep are `NightlyRunner` methods; the archive, the record, the nightly's lock files and the log are file operations under the state root, which every test points at `tmp_path`; the hook is a `MapHook`; runner and hook are parameters of `main` and `run_night`. No `_private` name of another module is used: `nightly_status` and `run_test_gate.GateLock` are loaded by path and used through their public names.
- **Async:** none. **Network and GitHub:** none; `SystemRunner.git` refuses `push`, `remote`, `credential` and `config` before spawning.

**Heavier designs rejected:**
- *Importing the wrapper and calling its `main()` in-process.* The S4 prompt's four reasons hold (its own repo root, its own lock, the canonical CLI as evidence, no console under `pythonw.exe`).
- *Waiting on the gate lock with a blocking acquire.* `GateLock` is non-blocking and the wrapper must take the lock itself (S4 prompt, *Time and lock rules*).
- *Parsing the wrapper's console for its manifest path.* The manifest name is a fixed pattern (`run_test_gate.py:500-512`), which a test pins against the wrapper's own `_artifact_paths`.
- *A verdict in the exit code.* The record is the authority; a scheduler's "last result" would duplicate it and drift.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | In B2b's worktree (from `main` after B2a's merge, which holds S4b1's and S3a2's commits), create P-1 and P-2 exactly as written, and apply P-3. |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7); record the sha256 of the two new files and `scripts/nightly_status.py` first. |
| 4 | Builder | Apply P-4 and P-5, regenerate the ledger pair (S4b1's section 9 steps), and commit with explicit paths: `AD-1391 S4b2: the nightly run stage (Refs #1968)`. `git diff --cached --stat` first. |
| 5 | Orchestrator | Focused check on the frozen candidate, then the Diff Reviewer (section 10). |

**Hard stops:** a SEARCH that does not match once; an existing test that fails; a planted case whose message comes from a rule other than the one its test names (fix the fixture through the Architect, not the module).

## 4. Builder: may and may not

**May:** wrap lines; adjust comment and docstring wording keeping every fact; order tests within the new file.

**May not:**
- run `nightly_gate.py` against a real `LOCALAPPDATA`, a real worktree or the real gate lock, or with `SystemRunner` at all (the orchestrator runs section 8's live check);
- create `D:\ProbOS-worktrees\nightly`, any scheduled task or `docs/development/nightly-gate.md` (S4c and the Captain);
- edit `scripts/run_test_gate.py`, `scripts/select_tests.py`, any standing order, `pyproject.toml` or any existing test;
- change a verdict, an exit code, a record field or a message to make a test pass;
- commit a mutant or a `.mutbak`; stage with `git add -A`.

## 5. Implementation

### Section 1: the run stage (`scripts/nightly_gate.py`, new, LF)

**P-1** CREATE:
```python
"""AD-1391 S4b (#1968): the nightly full gate's run stage.

Once a night (the Captain's scheduled task, through AD-1391 S4c's launcher) or on demand
(``--now``), this script runs the canonical gate wrapper, unselected and with
``--serial-process-timing``, on the commit checked out in the nightly worktree, and records the
night through ``scripts/nightly_status.py``:

* When main has not moved since the newest green night, and no red night came after it, the night
  re-vouches that night's archived receipt instead of running the gate.
* Otherwise it probes the gate lock at once and then every 60 s until the deadline. When a probe
  finds the lock free it spawns the wrapper, which takes the lock itself. A run the wrapper refuses
  because the lock was held or another pytest was running is busy, and polling goes on. A night
  with no admitted run before the deadline is ``skipped``.
* A green night archives the receipt, manifest, JUnit report and collection artefact under
  ``<state root>/<YYYY-MM-DD>/`` and calls the map hook (``NoMapHook`` until AD-1391 S2).
* The record is appended to the ledger, then written to ``status.json``, while ``nightly.lock`` is
  held, so two nightlies never write the record at once.

The processes the nightly spawns, its gate-lock probe, its clock and its sleep go through
``NightlyRunner``, and ``SystemRunner`` is the only implementation that spawns anything; the
archive, the record, the nightly's lock files and the log are file operations under the state root.
Nothing here pushes or writes to GitHub. The task runs it under ``pythonw.exe``, which has no
console, so it never prints: it logs to ``<state root>/nightly-gate.log``.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Protocol

_SCRIPTS = Path(__file__).resolve().parent


def _load(name: str, path: Path) -> ModuleType:
    """A sibling script, loaded by path under a private name (``scripts/`` is not a package)."""
    loaded = sys.modules.get(name)
    if loaded is not None:
        return loaded
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


ns = _load("_nightly_gate_status", _SCRIPTS / "nightly_status.py")


def _gate_module() -> ModuleType:
    """``run_test_gate.py``, for ``GateLock``; loaded on first use."""
    return _load("_nightly_gate_run_test_gate", _SCRIPTS / "run_test_gate.py")


LOG = logging.getLogger("probos.nightly_gate")

POLL_SECONDS = 60.0
#: The longest a night waits for the gate lock. ``--now`` waits this long, and so does a scheduled
#: start that comes late (the machine slept through 01:00), whatever ``--deadline`` says.
MAX_WAIT = timedelta(hours=4)
DEFAULT_DEADLINE = "05:00"
DEFAULT_WORKTREE = Path(r"D:\ProbOS-worktrees\nightly")
NIGHTLY_LOCK_NAME = "nightly.lock"
LOG_NAME = "nightly-gate.log"
#: The wrapper's gate lock, in the git common directory every worktree of the repository shares.
GATE_LOCK_NAME = "probos-test-gate.lock"
#: ``serial_pass.reason`` when the wrapper ran without ``--serial-process-timing``.
SERIAL_NOT_REQUESTED = "not requested"
#: Git words the nightly never sends; ``SystemRunner.git`` refuses them before spawning.
FORBIDDEN_GIT_WORDS: frozenset[str] = frozenset({"push", "remote", "credential", "config"})
EXIT_RECORDED = 0
EXIT_USAGE = 2
EXIT_ALREADY_RUNNING = 4
EXIT_RECORD_FAILED = 6
_OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
_CLOCK = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class NightlyRunner(Protocol):
    """The processes a night spawns, its gate-lock probe and its clock.

    ``SystemRunner`` is the only implementation that spawns.
    """

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        """``git`` in ``cwd``: its standard output; ``RuntimeError`` on a nonzero exit."""
        ...

    def gate_lock_free(self, lock_path: Path) -> bool:
        """True when the gate lock could be taken (it is released at once)."""
        ...

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        """Run the wrapper's ``argv`` in ``cwd``, its output appended to ``log``: its exit code."""
        ...

    def now(self) -> datetime:
        """The local time, with its zone."""
        ...

    def sleep(self, seconds: float) -> None:
        """Wait."""
        ...


class MapHook(Protocol):
    """What the nightly does with the test map; AD-1391 S2 supplies the capture."""

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        """After a green run, holding no gate lock: a ``MapOutcome``."""
        ...

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        """On a re-vouch night: a ``MapOutcome``."""
        ...


class NoMapHook:
    """Until AD-1391 S2 builds the capture: every night records ``not-built``."""

    def capture(self, *, commit: str, tree: str | None, receipt: Path, archive_dir: Path) -> Any:
        return ns.NOT_BUILT

    def revouch(self, *, commit: str, receipt_sha256: str, vouched_from: str) -> Any:
        return ns.NOT_BUILT


def default_map_hook() -> MapHook:
    """The hook the nightly calls. AD-1391 S2 replaces this body, and nothing else."""
    return NoMapHook()


def refuse_unsafe_git(args: Sequence[str]) -> None:
    """Raise ``ValueError`` for a git command the nightly must never run (it never pushes)."""
    unsafe = sorted(FORBIDDEN_GIT_WORDS.intersection(args))
    if unsafe:
        raise ValueError(f"the nightly never runs git {', '.join(unsafe)}")


class SystemRunner:
    """The only runner that spawns anything: git and the gate wrapper."""

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        refuse_unsafe_git(args)
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            creationflags=_NO_WINDOW,
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)} exited {completed.returncode}: "
                f"{completed.stderr.strip()[:500]}"
            )
        return completed.stdout

    def gate_lock_free(self, lock_path: Path) -> bool:
        try:
            with _gate_module().GateLock(lock_path):
                return True
        except RuntimeError as exc:
            LOG.info("the gate lock is held: %s", exc)
            return False

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("ab") as handle:
            completed = subprocess.run(
                list(argv),
                cwd=cwd,
                stdin=subprocess.DEVNULL,
                stdout=handle,
                stderr=subprocess.STDOUT,
                check=False,
                creationflags=_NO_WINDOW,
            )
        return completed.returncode

    def now(self) -> datetime:
        return datetime.now().astimezone()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


def default_python(executable: str) -> Path:
    """The interpreter that runs the wrapper: ``python.exe`` beside ``pythonw.exe``.

    ``pythonw.exe`` has no console, and the wrapper writes to its console, so the nightly runs
    the sibling ``python.exe`` with its output sent to a log file.
    """
    path = Path(executable)
    return path.with_name("python.exe") if path.name.lower() == "pythonw.exe" else path


def wrapper_command(
    python: Path, worktree: Path, run_id: str, workers: int | None = None
) -> list[str]:
    """The one place the nightly's gate command is built: full, serial pass on.

    ``workers`` None passes no ``--workers``, so the wrapper's default applies. A count is passed
    on as ``--workers N``: the Gate workers standing order's lower count for a host whose commit
    charge is high before the gate, with its measured reason recorded by whoever chose it.
    """
    label = f"nightly-{run_id}"
    command = [
        str(python),
        str(worktree / "scripts" / "run_test_gate.py"),
        "--serial-process-timing",
        "--label",
        label,
        "--receipt",
        f"logs/gates/{label}.receipt.json",
    ]
    if workers is not None:
        command += ["--workers", str(workers)]
    return command


def manifest_pattern(label: str) -> re.Pattern[str]:
    """A gate manifest's name for ``label``: ``<UTC stamp>-<label>-<head>-p<pid>-<nonce>.json``."""
    return re.compile(
        rf"\d{{8}}T\d{{6}}\.\d{{6}}Z-{re.escape(label)}-[0-9a-f]{{7,40}}-p\d+-[0-9a-f]{{8}}\.json"
    )


def parse_clock(text: str) -> tuple[int, int]:
    """``HH:MM`` as (hour, minute); ``ValueError`` otherwise."""
    match = _CLOCK.fullmatch(text)
    if match is None:
        raise ValueError(f"not a HH:MM clock time: {text!r}")
    return int(match.group(1)), int(match.group(2))


def deadline_for(start: datetime, clock: str | None) -> datetime:
    """When the night stops waiting for the gate lock, in UTC.

    The next ``clock`` after ``start``, but never later than ``start + MAX_WAIT``; ``clock`` None
    (``--now``) is ``start + MAX_WAIT``. The arithmetic is in UTC, so the cap is 4 h of real time
    whatever ``start``'s zone. ``clock`` is read in ``start``'s zone: ``SystemRunner.now()`` has a
    fixed UTC offset, so on the night the clocks go forward ``05:00`` falls at 06:00 by the new
    clock, still within the cap.
    """
    begun = start.astimezone(timezone.utc)
    latest = begun + MAX_WAIT
    if clock is None:
        return latest
    hour, minute = parse_clock(clock)
    candidate = start.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate.astimezone(timezone.utc) <= begun:
        candidate += timedelta(days=1)
    return min(candidate.astimezone(timezone.utc), latest)


def gate_lock_path(runner: NightlyRunner, worktree: Path) -> Path:
    """The wrapper's gate lock: ``<git common dir>/probos-test-gate.lock``."""
    raw = runner.git(worktree, ["rev-parse", "--git-common-dir"]).strip()
    path = Path(raw)
    if not path.is_absolute():
        path = worktree / path
    return path.resolve() / GATE_LOCK_NAME


def revouch_source(rows: Sequence[Mapping[str, Any]], commit: str) -> Mapping[str, Any] | None:
    """The green row a night on ``commit`` may re-vouch, or None: the gate runs.

    The newest green or red row decides: a green on this commit is the source; a red (on any
    commit) or a green on another commit means the gate runs, so a red night is never re-vouched
    away.
    """
    for row in reversed(rows):
        verdict = row.get("verdict")
        if verdict == "red":
            return None
        if verdict == "green":
            return row if row.get("commit") == commit else None
    return None


def serial_pass_problem(block: object) -> str | None:
    """Why a green manifest's ``serial_pass`` is not the nightly's run; None when it is.

    The nightly always passes ``--serial-process-timing`` (``wrapper_command``), so a green run
    with no block, or one that reads ``not requested``, is not the run the nightly asked for.
    """
    if not isinstance(block, dict) or not isinstance(block.get("ran"), bool):
        return "the green gate's manifest has no serial_pass block"
    if block.get("reason") == SERIAL_NOT_REQUESTED:
        return "the gate ran without --serial-process-timing"
    return None


@dataclass(frozen=True)
class NightOptions:
    """One night's inputs; ``deadline`` is ``HH:MM``, or None for ``--now``; ``workers`` is the
    wrapper's ``--workers``, or None to pass none (the wrapper's default)."""

    state_root: Path
    worktree: Path
    python: Path
    trigger: str
    deadline: str | None
    workers: int | None = None


@dataclass(frozen=True)
class _Night:
    options: NightOptions
    runner: NightlyRunner
    run_id: str
    started: datetime
    previous: Mapping[str, Any] | None


def _seconds(start: datetime, end: datetime) -> float:
    """Elapsed real time: both ends in UTC, so a clock change between them does not count."""
    elapsed = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return round(max(elapsed.total_seconds(), 0.0), 3)


def _is_seconds(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and 0 <= value < float("inf")
    )


def _exit_code(value: object) -> int | None:
    return value if type(value) is int else None


def _node_ids(value: object) -> list[str] | None:
    if isinstance(value, list) and all(isinstance(node, str) for node in value):
        return list(value)
    return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _inside(root: Path, relative: str) -> Path | None:
    """``root / relative`` when it stays inside ``root``; None otherwise."""
    path = (root / relative).resolve()
    return path if path.is_relative_to(root.resolve()) else None


def _begin(options: NightOptions, runner: NightlyRunner) -> _Night:
    """A night starts: its run id is the local start time, and the last record sets both counts."""
    started = runner.now()
    previous, problems = ns.read_status(options.state_root / ns.STATUS_NAME)
    if problems:
        LOG.warning("the last status is unreadable, so both counts restart: %s", "; ".join(problems))
    return _Night(
        options=options,
        runner=runner,
        run_id=started.strftime("%Y%m%d-%H%M%S"),
        started=started,
        previous=previous,
    )


def _archive_dir(night: _Night) -> Path:
    return night.options.state_root / night.started.strftime("%Y-%m-%d")


def _record(night: _Night, verdict: str, **fields: Any) -> ns.NightlyStatus:
    """A ``NightlyStatus`` for ``night``: ``fields`` over the defaults of a night that ran nothing."""
    finished = night.runner.now()
    values: dict[str, Any] = {
        "run_id": night.run_id,
        "trigger": night.options.trigger,
        "verdict": verdict,
        "started_at": night.started.isoformat(),
        "finished_at": finished.isoformat(),
        "duration_seconds": _seconds(night.started, finished),
        "lock_wait_seconds": 0.0,
        "commit": None,
        "tree": None,
        "gate_ran": False,
        "vouched_from": None,
        "label": None,
        "wrapper_exit_code": None,
        "pytest_exit_code": None,
        "gate_seconds": None,
        "failed_nodeids": None,
        "flake_listed": None,
        "receipt": None,
        "receipt_sha256": None,
        "manifest": None,
        "map": ns.NOT_BUILT,
        "consecutive_skipped": ns.next_consecutive_skipped(night.previous, verdict),
        "consecutive_error": ns.next_consecutive_error(night.previous, verdict),
        "error": "",
    }
    values.update(fields)
    return ns.NightlyStatus(**values)


def _from_manifest(manifest: Mapping[str, Any]) -> dict[str, Any]:
    """The record's fields a gate manifest supplies, each kept only when it has the record's type."""
    tree = manifest.get("tested_tree")
    seconds = manifest.get("elapsed_seconds")
    return {
        "tree": tree if isinstance(tree, str) and _OBJECT_ID.fullmatch(tree) else None,
        "wrapper_exit_code": _exit_code(manifest.get("wrapper_exit_code")),
        "pytest_exit_code": _exit_code(manifest.get("pytest_exit_code")),
        "gate_seconds": float(seconds) if _is_seconds(seconds) else None,
        "failed_nodeids": _node_ids(manifest.get("failed_nodeids")),
        "flake_listed": _node_ids(manifest.get("flake_listed")),
    }


def _map_outcome(call: Callable[[], Any]) -> Any:
    """The hook's outcome, or a ``map.status = error`` one: a hook never changes the verdict."""
    try:
        outcome = call()
    except Exception as exc:  # log-and-degrade: the receipt is the evidence, the map is not
        LOG.exception("the map hook failed")
        return ns.MapOutcome(status="error", detail=f"{type(exc).__name__}: {exc}")
    if (
        not isinstance(outcome, ns.MapOutcome)
        or outcome.status not in ns.MAP_STATUSES
        or not isinstance(outcome.detail, str)
        or not all(value is None or isinstance(value, str) for value in (outcome.path, outcome.vouched_at))
    ):
        LOG.error("the map hook returned %r", outcome)
        return ns.MapOutcome(status="error", detail="the map hook returned no valid outcome")
    return outcome


def _archive(source: Path, archive_dir: Path, root: Path) -> str:
    """Copy ``source`` into the night's archive: its path under the state root, POSIX-style."""
    archive_dir.mkdir(parents=True, exist_ok=True)
    target = archive_dir / source.name
    shutil.copy2(source, target)
    return target.relative_to(root).as_posix()


def _gate_file(worktree: Path, relative: object) -> Path | None:
    """A file the manifest names, when it is one under the worktree's ``logs/gates``."""
    if not isinstance(relative, str):
        return None
    path = (worktree / relative).resolve()
    gates = (worktree / "logs" / "gates").resolve()
    return path if path.is_relative_to(gates) and path.is_file() else None


def _manifest_names(gates_dir: Path, pattern: re.Pattern[str]) -> set[str]:
    """The names in ``gates_dir`` of the manifests for one label."""
    if not gates_dir.is_dir():
        return set()
    return {path.name for path in gates_dir.iterdir() if pattern.fullmatch(path.name)}


def _read_manifest(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"the gate manifest is not a JSON object: {path.name}")
    return payload


def run_night(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> ns.NightlyStatus:
    """One night's record. A fault in the night is recorded as an error night."""
    night = _begin(options, runner)
    try:
        return _decide(night, hook)
    except Exception as exc:  # log-and-degrade: a fault is an error night, never a missing one
        LOG.exception("night %s failed", night.run_id)
        return _record(night, "error", error=f"{type(exc).__name__}: {exc}")


def _decide(night: _Night, hook: MapHook) -> ns.NightlyStatus:
    options = night.options
    commit = night.runner.git(options.worktree, ["rev-parse", "HEAD"]).strip()
    if not _OBJECT_ID.fullmatch(commit):
        return _record(
            night, "error", error=f"the nightly worktree's HEAD is not a commit: {commit[:80]!r}"
        )
    rows, bad = ns.read_ledger(options.state_root / ns.LEDGER_NAME)
    if bad:
        LOG.warning("the ledger has %d unreadable line(s); they are skipped", bad)
    source = revouch_source(rows, commit)
    if source is not None:
        vouched = _revouch(night, hook, commit, source)
        if vouched is not None:
            return vouched
    return _run_gate(night, hook, commit)


def _revouch(
    night: _Night, hook: MapHook, commit: str, source: Mapping[str, Any]
) -> ns.NightlyStatus | None:
    """A green record resting on ``source``'s archived receipt; None when that receipt is gone."""
    root = night.options.state_root
    receipt = source.get("receipt")
    sha = source.get("receipt_sha256")
    path = _inside(root, receipt) if isinstance(receipt, str) else None
    if path is None or not path.is_file() or _sha256_file(path) != sha:
        LOG.warning("run %s's archived receipt is missing or changed; the gate runs", source.get("run_id"))
        return None
    vouched_from = source.get("vouched_from") or source["run_id"]
    outcome = _map_outcome(
        lambda: hook.revouch(commit=commit, receipt_sha256=sha, vouched_from=vouched_from)
    )
    return _record(
        night,
        "green",
        commit=commit,
        tree=source.get("tree"),
        vouched_from=vouched_from,
        failed_nodeids=[],
        flake_listed=[],
        receipt=receipt,
        receipt_sha256=sha,
        manifest=source.get("manifest"),
        map=outcome,
    )


def _run_gate(night: _Night, hook: MapHook, commit: str) -> ns.NightlyStatus:
    """Poll the gate lock until an admitted run or the deadline, then record what the run shows."""
    options, runner = night.options, night.runner
    deadline = deadline_for(night.started, options.deadline)
    lock_path = gate_lock_path(runner, options.worktree)
    # The commit's tree never changes, so it is read once, before the wait: the evidence must be it.
    commit_tree = runner.git(
        options.worktree, ["rev-parse", "--verify", f"{commit}^{{tree}}"]
    ).strip()
    argv = wrapper_command(options.python, options.worktree, night.run_id, options.workers)
    label = f"nightly-{night.run_id}"
    gates_dir = options.worktree / "logs" / "gates"
    receipt = gates_dir / f"{label}.receipt.json"
    wrapper_log = _archive_dir(night) / f"{label}.wrapper.log"
    pattern = manifest_pattern(label)
    busy = "the gate lock was held"
    while True:
        now = runner.now()
        if now >= deadline:
            return _record(
                night,
                "skipped",
                commit=commit,
                lock_wait_seconds=_seconds(night.started, now),
                error=(
                    f"no admitted gate run before "
                    f"{deadline.astimezone(night.started.tzinfo).isoformat()} ({busy})"
                ),
            )
        if runner.gate_lock_free(lock_path):
            common = {
                "commit": commit,
                "label": label,
                "lock_wait_seconds": _seconds(night.started, runner.now()),
            }
            before = _manifest_names(gates_dir, pattern)
            exit_code = runner.run_wrapper(argv, options.worktree, wrapper_log)
            found = sorted(_manifest_names(gates_dir, pattern) - before)
            if len(found) != 1:
                return _record(
                    night,
                    "error",
                    gate_ran=True,
                    wrapper_exit_code=exit_code,
                    error=f"the gate run left {len(found)} manifests named for {label}",
                    **common,
                )
            manifest_path = gates_dir / found[0]
            manifest = _read_manifest(manifest_path)
            result = ns.classify_manifest(manifest, receipt_written=receipt.is_file())
            # A busy manifest whose exit code disagrees is not retried: _finish records the error.
            if result.verdict == "busy" and manifest.get("wrapper_exit_code") == exit_code:
                busy = result.reason
                LOG.info("the gate was busy (%s); polling again", busy)
                runner.sleep(POLL_SECONDS)
                continue
            return _finish(
                night, hook, manifest, manifest_path, receipt, exit_code, result, common,
                commit_tree,
            )
        runner.sleep(POLL_SECONDS)


def _finish(
    night: _Night,
    hook: MapHook,
    manifest: Mapping[str, Any],
    manifest_path: Path,
    receipt: Path,
    exit_code: int,
    result: Any,
    common: Mapping[str, Any],
    commit_tree: str,
) -> ns.NightlyStatus:
    """Record an admitted run: archive its files, call the hook on green, keep the manifest's fields."""
    options = night.options
    root = options.state_root
    archive_dir = _archive_dir(night)
    verdict = result.verdict
    error = "" if verdict in ("green", "red") else result.reason
    if manifest.get("wrapper_exit_code") != exit_code:
        verdict = "error"
        error = (
            f"the wrapper exited {exit_code} but its manifest records "
            f"{manifest.get('wrapper_exit_code')!r}"
        )
    elif verdict in ("green", "red") and manifest.get("tested_tree") != commit_tree:
        verdict = "error"
        error = (
            f"the gate tested tree {manifest.get('tested_tree')}, not commit "
            f"{common['commit']}'s tree {commit_tree}"
        )
    elif verdict == "green":
        problem = serial_pass_problem(manifest.get("serial_pass"))
        if problem is not None:
            verdict, error = "error", problem
    fields: dict[str, Any] = {**common, **_from_manifest(manifest), "gate_ran": True}
    try:
        fields["manifest"] = _archive(manifest_path, archive_dir, root)
        inputs = [
            _gate_file(options.worktree, manifest.get("junit_path")),
            _gate_file(options.worktree, manifest.get("collection_path")),
        ]
        for source in inputs:
            if source is not None:
                _archive(source, archive_dir, root)
        if verdict == "green":
            if None in inputs:
                raise FileNotFoundError(
                    "the manifest's JUnit report or collection artefact is not a file under "
                    "logs/gates"
                )
            fields["receipt"] = _archive(receipt, archive_dir, root)
            fields["receipt_sha256"] = _sha256_file(root / fields["receipt"])
    except OSError as exc:
        LOG.exception("archiving night %s failed", night.run_id)
        if verdict == "green":
            verdict, error = "error", f"the green run could not be archived: {exc}"
            fields.pop("receipt", None)
            fields.pop("receipt_sha256", None)
    if verdict == "green":
        fields["map"] = _map_outcome(
            lambda: hook.capture(
                commit=common["commit"],
                tree=fields["tree"],
                receipt=root / fields["receipt"],
                archive_dir=archive_dir,
            )
        )
    return _record(night, verdict, error=error, **fields)


def record_night(state_root: Path, status: ns.NightlyStatus) -> None:
    """The ledger first, then ``status.json`` (Q4's order): the history never lacks the latest."""
    ns.append_ledger(state_root / ns.LEDGER_NAME, status)
    ns.write_status(state_root / ns.STATUS_NAME, status)


def _record_under_lock(state_root: Path, night: Callable[[], ns.NightlyStatus]) -> int:
    """Build a night's record and write it while holding ``nightly.lock``: the exit code."""
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(_gate_module().GateLock(state_root / NIGHTLY_LOCK_NAME))
        except RuntimeError as exc:
            LOG.warning("another nightly holds %s: %s", NIGHTLY_LOCK_NAME, exc)
            return EXIT_ALREADY_RUNNING
        try:
            status = night()
            record_night(state_root, status)
        except Exception:  # propagate, at the top: logged with its traceback, exit 6
            LOG.exception("the night could not be recorded")
            return EXIT_RECORD_FAILED
    suffix = f" ({status.error})" if status.error else ""
    LOG.info("night %s: %s%s", status.run_id, status.verdict, suffix)
    return EXIT_RECORDED


def _run_stage(options: NightOptions, runner: NightlyRunner, hook: MapHook) -> int:
    """The run stage: one night, recorded under ``nightly.lock``."""
    return _record_under_lock(options.state_root, lambda: run_night(options, runner, hook))


def _clock_argument(text: str) -> str:
    try:
        parse_clock(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return text


def _workers_argument(text: str) -> int:
    """``--workers``: a whole number of at least 1, refused before anything runs.

    The wrapper refuses a count below 1 too, but only once spawned, leaving no manifest.
    """
    try:
        count = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a whole number: {text!r}") from exc
    if count < 1:
        raise argparse.ArgumentTypeError(f"--workers must be at least 1, not {count}")
    return count


def _path_argument(text: str) -> Path:
    """A path option, made absolute where the parser reads it.

    The wrapper and the launcher's re-run start in the worktree, so a relative path would name
    another place there. ``abspath`` keeps symbolic links (a venv's ``python`` may be one).
    """
    return Path(os.path.abspath(text))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AD-1391: the nightly full gate")
    parser.add_argument(
        "--stage", choices=("run",), default="run", help="run: one night in this worktree"
    )
    parser.add_argument(
        "--state-root", type=_path_argument, help="default: %%LOCALAPPDATA%%/ProbOS-gate/nightly"
    )
    parser.add_argument("--worktree", type=_path_argument, default=DEFAULT_WORKTREE)
    parser.add_argument(
        "--python",
        type=_path_argument,
        help="the wrapper's interpreter (default: python.exe beside this one)",
    )
    parser.add_argument(
        "--workers",
        type=_workers_argument,
        help="passed to the wrapper as --workers (default: none passed, so the wrapper's default)",
    )
    when = parser.add_mutually_exclusive_group()
    when.add_argument(
        "--deadline",
        type=_clock_argument,
        default=DEFAULT_DEADLINE,
        help="stop waiting for the gate lock at this local HH:MM (at most 4 h after the start)",
    )
    when.add_argument(
        "--now", action="store_true", help="an on-demand night (trigger 'now', at most 4 h)"
    )
    return parser


def _attach_log(path: Path) -> logging.Handler:
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(process)d %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    return handler


def main(
    arguments: Sequence[str] | None = None,
    *,
    runner: NightlyRunner | None = None,
    hook: MapHook | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    """The command line: its exit code (``EXIT_*``). The verdict is in the record, not here."""
    args = _parser().parse_args(arguments)
    state_root = args.state_root or ns.default_state_root(
        os.environ if environ is None else environ
    )
    if state_root is None:
        return EXIT_USAGE  # no LOCALAPPDATA and no --state-root: nowhere to log or to record
    state_root.mkdir(parents=True, exist_ok=True)
    handler = _attach_log(state_root / LOG_NAME)
    try:
        options = NightOptions(
            state_root=state_root,
            worktree=args.worktree,
            python=args.python or default_python(sys.executable),
            trigger="now" if args.now else "scheduled",
            deadline=None if args.now else args.deadline,
            workers=args.workers,
        )
        return _run_stage(options, runner or SystemRunner(), hook or default_map_hook())
    finally:
        LOG.removeHandler(handler)
        handler.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

### Section 2: `serial_pass` joins the fields the nightly reads (`scripts/nightly_status.py`)

**P-3**

SEARCH:
```
        "collection_path",
        "worker_exit_log_path",
    }
)
```
REPLACE:
```
        "collection_path",
        "worker_exit_log_path",
        "serial_pass",
    }
)
```

`test_the_fields_the_nightly_reads_are_gate_manifest_fields` (`tests/test_ad1391_nightly_status.py:236-243`) then pins it against `GateResult` (`run_test_gate.py:236`).

### Section 3: the tests (`tests/test_ad1391_nightly_gate.py`, new, LF)

**P-2** CREATE:
```python
"""AD-1391 S4b (#1968): the nightly run stage (scripts/nightly_gate.py).

A fake runner stands in for git, the gate lock, the wrapper and the clock. It records every call,
refuses any path outside tmp_path and any git command the nightly must never send, and its sleep
moves its own clock, so no test waits. Its wrapper writes a manifest whose keys are exactly
run_test_gate.GateResult's fields, under the wrapper's own file-name pattern.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import importlib.util
import json
import logging
import sys
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from types import ModuleType
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "nightly_gate.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


ng = _load("ad1391_nightly_gate", SCRIPT)
ns = ng.ns

COMMIT = "a" * 40
OTHER = "d" * 40
TREE = "b" * 40
OTHER_TREE = "c" * 40
NODE = "tests/test_a.py::test_one"
START = datetime(2026, 12, 1, 1, 0, tzinfo=timezone(timedelta(hours=1)))
RUN_ID = "20261201-010000"
LABEL = f"nightly-{RUN_ID}"
RECEIPT = b'{"status": "passed"}\n'
RECEIPT_SHA = hashlib.sha256(RECEIPT).hexdigest()
SERIAL = {
    "version": 1, "marker": "process_timing", "ran": True, "reason": None, "nodes": 41,
    "files": ["tests/test_t.py"], "seconds": 300.0, "exit_code": 0, "junit_path": None,
    "failed_nodeids": [],
}
OUTCOMES: dict[str, dict[str, Any]] = {
    "green": {},
    "red": {"wrapper_exit_code": 1, "pytest_exit_code": 1, "failed_nodeids": [NODE], "flake_listed": [NODE]},
    "error": {"wrapper_exit_code": 5, "error": "serial pass collected a different node set from the marked files"},
    "lock-held": {
        "wrapper_exit_code": 4, "pytest_exit_code": None, "failed_nodeids": None, "flake_listed": None,
        "serial_pass": None, "tested_tree": None, "elapsed_seconds": 1.0,
        "error": "Another run_test_gate.py invocation owns X/probos-test-gate.lock (pid=7)",
    },
    "pytest-running": {
        "wrapper_exit_code": 2, "pytest_exit_code": None, "failed_nodeids": None, "flake_listed": None,
        "serial_pass": None, "tested_tree": None, "elapsed_seconds": 1.0,
        "error": "Another pytest process is already running; wait for it to finish: 7 pytest",
    },
    "not-requested": {"serial_pass": {**SERIAL, "ran": False, "reason": "not requested"}},
    "no-serial-block": {"serial_pass": None},
    "other-tree": {"tested_tree": OTHER_TREE},
    "red-other-tree": {
        "wrapper_exit_code": 1, "pytest_exit_code": 1, "failed_nodeids": [NODE], "flake_listed": [NODE],
        "tested_tree": OTHER_TREE,
    },
    "no-junit": {"junit_path": "logs/gates/missing.xml"},
    "no-collection": {"collection_path": "logs/gates/missing.collection.json"},
}


class _Mountain(tzinfo):
    """A zone with clock changes, as zoneinfo's are, without tzdata on Windows: America/Denver's
    rules for the nights the tests use, by the wall clock: -06:00 from 2026-03-08 03:00 to
    2026-11-01 02:00 and from 2027-03-14 03:00, -07:00 otherwise."""

    def utcoffset(self, dt: datetime | None) -> timedelta:
        if dt is None:
            return timedelta(hours=-7)
        wall = dt.replace(tzinfo=None)
        summer = (
            datetime(2026, 3, 8, 3) <= wall < datetime(2026, 11, 1, 2)
            or wall >= datetime(2027, 3, 14, 3)
        )
        return timedelta(hours=-6 if summer else -7)

    def dst(self, dt: datetime | None) -> timedelta:
        return self.utcoffset(dt) - timedelta(hours=-7)

    def tzname(self, dt: datetime | None) -> str:
        return "MDT" if self.dst(dt) else "MST"


MOUNTAIN = _Mountain()


@pytest.fixture(scope="module")
def gate() -> Iterator[ModuleType]:
    """run_test_gate.py under its own name, so no other test module's copy moves."""
    name = "ad1391_s4b_run_test_gate"
    module = _load(name, GATE_SCRIPT)
    yield module
    sys.modules.pop(name, None)


class FakeRunner:
    """Records every call; refuses paths outside ``root`` and unsafe git; ``sleep`` moves its clock."""

    def __init__(
        self,
        gate: ModuleType,
        root: Path,
        *,
        outcomes: Sequence[str] = (),
        lock: Sequence[bool] = (),
        commit: str = COMMIT,
        wrapper_exit: int | None = None,
    ) -> None:
        self.fields = [field.name for field in dataclasses.fields(gate.GateResult)]
        self.root = root.resolve()
        self.outcomes = list(outcomes)
        self.lock = list(lock)
        self.commit = commit
        self.wrapper_exit = wrapper_exit
        self.clock = START
        self.calls: list[tuple[Any, ...]] = []
        self.runs = 0

    def _inside(self, path: Path) -> None:
        assert Path(path).resolve().is_relative_to(self.root), path

    def git(self, cwd: Path, args: Sequence[str]) -> str:
        self._inside(cwd)
        assert not ng.FORBIDDEN_GIT_WORDS.intersection(args), args
        self.calls.append(("git", *args))
        if list(args) == ["rev-parse", "HEAD"]:
            return f"{self.commit}\n"
        if list(args) == ["rev-parse", "--git-common-dir"]:
            return f"{self.root / 'common'}\n"
        if list(args) == ["rev-parse", "--verify", f"{self.commit}^{{tree}}"]:
            return f"{TREE}\n"
        raise AssertionError(f"unexpected git {list(args)}")

    def gate_lock_free(self, lock_path: Path) -> bool:
        self._inside(lock_path)
        self.calls.append(("probe",))
        return self.lock.pop(0) if self.lock else True

    def run_wrapper(self, argv: Sequence[str], cwd: Path, log: Path) -> int:
        self._inside(cwd)
        self._inside(log)
        self.calls.append(("wrapper", *argv))
        kind = self.outcomes.pop(0)
        self.runs += 1
        if kind == "no-manifest":
            return 5
        label = argv[list(argv).index("--label") + 1]
        gates = Path(cwd) / "logs" / "gates"
        gates.mkdir(parents=True, exist_ok=True)
        stem = f"20261201T000000.{self.runs:06d}Z-{label}-0123456789ab-p4242-{self.runs:08x}"
        (gates / f"{stem}.xml").write_text("<testsuites/>", encoding="utf-8")
        (gates / f"{stem}.collection.json").write_text("{}", encoding="utf-8")
        values = {
            "wrapper_exit_code": 0, "pytest_exit_code": 0, "interrupted": False, "tree_changed": False,
            "error": "", "elapsed_seconds": 1800.0, "tested_tree": TREE, "failed_nodeids": [],
            "flake_listed": [], "serial_pass": SERIAL, "log_path": f"logs/gates/{stem}.log",
            "junit_path": f"logs/gates/{stem}.xml",
            "collection_path": f"logs/gates/{stem}.collection.json", **OUTCOMES[kind],
        }
        manifest = dict.fromkeys(self.fields)
        manifest.update(values, label=label)
        assert set(manifest) == set(self.fields), "the fake writes only GateResult's fields"
        (gates / f"{stem}.json").write_text(json.dumps(manifest), encoding="utf-8")
        if values["wrapper_exit_code"] == 0:
            (Path(cwd) / argv[list(argv).index("--receipt") + 1]).write_bytes(RECEIPT)
        self.clock += timedelta(seconds=values["elapsed_seconds"])
        return values["wrapper_exit_code"] if self.wrapper_exit is None else self.wrapper_exit

    def now(self) -> datetime:
        return self.clock

    def sleep(self, seconds: float) -> None:
        self.calls.append(("sleep", seconds))
        self.clock += timedelta(seconds=seconds)


class RecordingHook:
    """A map hook that records its calls and raises or returns what the test plants."""

    def __init__(self, outcome: Any = None, error: Exception | None = None) -> None:
        self.outcome = ns.NOT_BUILT if outcome is None else outcome
        self.error = error
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def capture(self, **kwargs: Any) -> Any:
        self.calls.append(("capture", kwargs))
        if self.error is not None:
            raise self.error
        return self.outcome

    def revouch(self, **kwargs: Any) -> Any:
        self.calls.append(("revouch", kwargs))
        return self.outcome


def _options(tmp_path: Path, **changes: Any) -> Any:
    values: dict[str, Any] = {
        "state_root": tmp_path / "state",
        "worktree": tmp_path / "worktree",
        "python": tmp_path / "python.exe",
        "trigger": "scheduled",
        "deadline": "05:00",
    }
    values.update(changes)
    return ng.NightOptions(**values)


def _row(verdict: str, run_id: str, *, commit: str = COMMIT, **changes: Any) -> Any:
    """An earlier night's record, valid for its verdict."""
    ran = verdict != "skipped"
    values: dict[str, Any] = {
        "run_id": run_id,
        "trigger": "scheduled",
        "verdict": verdict,
        "started_at": "2026-11-30T01:00:00+01:00",
        "finished_at": "2026-11-30T01:40:00+01:00",
        "duration_seconds": 2400.0,
        "lock_wait_seconds": 0.0,
        "commit": commit,
        "tree": TREE,
        "gate_ran": ran,
        "vouched_from": None,
        "label": f"nightly-{run_id}" if ran else None,
        "wrapper_exit_code": {"green": 0, "red": 1, "error": 5}.get(verdict),
        "pytest_exit_code": {"green": 0, "red": 1, "error": 0}.get(verdict),
        "gate_seconds": 1800.0 if ran else None,
        "failed_nodeids": {"green": [], "red": [NODE], "error": []}.get(verdict),
        "flake_listed": [] if ran else None,
        "receipt": f"2026-11-30/nightly-{run_id}.receipt.json" if verdict == "green" else None,
        "receipt_sha256": RECEIPT_SHA if verdict == "green" else None,
        "manifest": None,
        "map": ns.NOT_BUILT,
        "consecutive_skipped": 1 if verdict == "skipped" else 0,
        "consecutive_error": 1 if verdict == "error" else 0,
        "error": "planted" if verdict in ("error", "skipped") else "",
    }
    values.update(changes)
    return ns.NightlyStatus(**values)


def _seed(state: Path, *rows: Any) -> None:
    """Earlier nights: each in the ledger (a green that ran, with its archived receipt), the last as status."""
    for row in rows:
        if row.verdict == "green" and row.gate_ran:
            path = state / row.receipt
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(RECEIPT)
        ns.append_ledger(state / ns.LEDGER_NAME, row)
    ns.write_status(state / ns.STATUS_NAME, rows[-1])


def _main_args(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "--stage", "run",
        "--state-root", str(tmp_path / "state"),
        "--worktree", str(tmp_path / "worktree"),
        "--python", str(tmp_path / "python.exe"),
        *extra,
    ]


# ---------------------------------------------------------------------------
# What the nightly spawns and finds: pinned against the wrapper itself
# ---------------------------------------------------------------------------


def test_the_nightly_spawns_the_full_gate_with_the_serial_pass(tmp_path: Path) -> None:
    python, worktree = tmp_path / "python.exe", tmp_path / "worktree"
    assert ng.wrapper_command(python, worktree, RUN_ID) == [
        str(python),
        str(worktree / "scripts" / "run_test_gate.py"),
        "--serial-process-timing",
        "--label",
        LABEL,
        "--receipt",
        f"logs/gates/{LABEL}.receipt.json",
    ]


def test_the_wrapper_accepts_the_nightly_command(gate: ModuleType) -> None:
    args = gate._parse_args(ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID)[2:])
    assert args.serial_process_timing is True and args.preflight_only is False
    assert args.workers == gate.DEFAULT_WORKERS and args.label == LABEL
    assert args.receipt == Path(f"logs/gates/{LABEL}.receipt.json")
    assert gate._slugify_label(LABEL) == LABEL, "the wrapper keeps the label, so its files carry it"


def test_a_worker_count_reaches_the_wrapper_only_when_given(gate: ModuleType, tmp_path: Path) -> None:
    default = ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID)
    counted = ng.wrapper_command(Path("python.exe"), Path("worktree"), RUN_ID, 8)
    assert "--workers" not in default and counted == [*default, "--workers", "8"]
    assert gate._parse_args(counted[2:]).workers == 8
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    code = ng.main(_main_args(tmp_path, "--workers", "8"), runner=runner, hook=RecordingHook(), environ={})

    spawned = [call for call in runner.calls if call[0] == "wrapper"]
    assert code == ng.EXIT_RECORDED and len(spawned) == 1
    assert list(spawned[0][1:]) == ng.wrapper_command(tmp_path / "python.exe", tmp_path / "worktree", RUN_ID, 8)


def test_the_manifest_name_is_the_wrappers(gate: ModuleType, tmp_path: Path) -> None:
    log, junit, manifest = gate._artifact_paths(tmp_path, label=LABEL, head="0123456789ab")
    pattern = ng.manifest_pattern(LABEL)
    assert pattern.fullmatch(manifest.name)
    for other in (
        log.name,
        junit.name,
        junit.with_suffix(".collection.json").name,
        f"{LABEL}.receipt.json",
        manifest.name.replace(LABEL, "nightly-20261201-010001"),
    ):
        assert not pattern.fullmatch(other), other


def test_the_gate_lock_is_the_wrappers(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "_git_common_dir", lambda _root: tmp_path.resolve() / "common")
    runner = FakeRunner(gate, tmp_path)
    assert ng.gate_lock_path(runner, tmp_path / "worktree") == gate._gate_lock_path(tmp_path / "worktree")


def test_the_serial_pass_texts_are_the_wrappers(gate: ModuleType) -> None:
    assert ng.SERIAL_NOT_REQUESTED == gate._SERIAL_NOT_REQUESTED


# ---------------------------------------------------------------------------
# One night
# ---------------------------------------------------------------------------


def test_a_green_night_is_archived_and_recorded(gate: ModuleType, tmp_path: Path) -> None:
    runner, hook, options = FakeRunner(gate, tmp_path, outcomes=["green"]), RecordingHook(), _options(tmp_path)

    status = ng.run_night(options, runner, hook)

    archive = options.state_root / "2026-12-01"
    assert (status.verdict, status.gate_ran, status.commit, status.tree) == ("green", True, COMMIT, TREE)
    assert (status.label, status.wrapper_exit_code, status.gate_seconds) == (LABEL, 0, 1800.0)
    assert (status.failed_nodeids, status.lock_wait_seconds, status.error) == ([], 0.0, "")
    assert status.receipt == f"2026-12-01/{LABEL}.receipt.json"
    assert status.receipt_sha256 == RECEIPT_SHA
    assert (options.state_root / status.manifest).is_file() and len(list(archive.iterdir())) == 4
    assert status.map == ns.NOT_BUILT and ns.validate_status(status.payload()) == []
    assert hook.calls == [
        ("capture", {"commit": COMMIT, "tree": TREE, "receipt": archive / f"{LABEL}.receipt.json", "archive_dir": archive})
    ]
    assert runner.calls == [
        ("git", "rev-parse", "HEAD"),
        ("git", "rev-parse", "--git-common-dir"),
        ("git", "rev-parse", "--verify", f"{COMMIT}^{{tree}}"),
        ("probe",),
        ("wrapper", *ng.wrapper_command(options.python, options.worktree, RUN_ID)),
    ]


def test_a_red_night_names_its_failures_and_captures_no_map(gate: ModuleType, tmp_path: Path) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["red"]), hook)

    assert (status.verdict, status.failed_nodeids, status.flake_listed) == ("red", [NODE], [NODE])
    assert (status.receipt, status.receipt_sha256) == (None, None) and status.manifest is not None
    assert status.map == ns.NOT_BUILT and hook.calls == []


def test_the_lock_is_polled_every_minute_without_sleeping(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"], lock=[False, False])

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert [call for call in runner.calls if call[0] in ("probe", "sleep")] == [
        ("probe",), ("sleep", 60.0), ("probe",), ("sleep", 60.0), ("probe",),
    ]
    assert status.verdict == "green" and status.lock_wait_seconds == 120.0


@pytest.mark.parametrize("kind", ["lock-held", "pytest-running"])
def test_a_busy_run_is_polled_again(gate: ModuleType, tmp_path: Path, kind: str) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=[kind, "green"])

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert status.verdict == "green" and status.lock_wait_seconds == 61.0
    assert [call[0] for call in runner.calls].count("wrapper") == 2 and ("sleep", 60.0) in runner.calls


@pytest.mark.parametrize(("previous", "count"), [(None, 1), ("skipped", 2)])
def test_no_admitted_run_before_the_deadline_is_skipped(
    gate: ModuleType, tmp_path: Path, previous: str | None, count: int
) -> None:
    if previous is not None:
        _seed(tmp_path / "state", _row(previous, "20261130-010000"))
    runner = FakeRunner(gate, tmp_path, lock=[False] * 1000)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.gate_ran, status.label, status.commit) == ("skipped", False, None, COMMIT)
    assert status.lock_wait_seconds == 14400.0 and status.consecutive_skipped == count
    assert runner.calls.count(("probe",)) == 240 and not any(call[0] == "wrapper" for call in runner.calls)


def test_an_error_night_keeps_its_reason_and_counts(gate: ModuleType, tmp_path: Path) -> None:
    _seed(tmp_path / "state", _row("error", "20261130-010000"))

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["error"]), RecordingHook())

    assert (status.verdict, status.consecutive_error, status.consecutive_skipped) == ("error", 2, 0)
    assert "serial pass collected a different node set" in status.error and status.gate_ran is True


# ---------------------------------------------------------------------------
# Re-vouch
# ---------------------------------------------------------------------------


def test_an_unmoved_main_revouches_the_last_green_receipt(gate: ModuleType, tmp_path: Path) -> None:
    _seed(tmp_path / "state", _row("green", "20261130-010000"))
    runner, hook = FakeRunner(gate, tmp_path), RecordingHook()

    status = ng.run_night(_options(tmp_path), runner, hook)

    assert (status.verdict, status.gate_ran, status.vouched_from) == ("green", False, "20261130-010000")
    assert (status.receipt, status.receipt_sha256) == ("2026-11-30/nightly-20261130-010000.receipt.json", RECEIPT_SHA)
    assert runner.calls == [("git", "rev-parse", "HEAD")]
    assert hook.calls == [
        ("revouch", {"commit": COMMIT, "receipt_sha256": RECEIPT_SHA, "vouched_from": "20261130-010000"})
    ]
    assert ns.validate_status(status.payload()) == []


def test_a_revouch_names_the_run_that_ran_the_gate(gate: ModuleType, tmp_path: Path) -> None:
    first = _row("green", "20261130-010000")
    again = _row(
        "green", "20261130-120000", gate_ran=False, vouched_from="20261130-010000", label=None,
        wrapper_exit_code=None, pytest_exit_code=None, gate_seconds=None, receipt=first.receipt,
    )
    _seed(tmp_path / "state", first, again)

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path), RecordingHook())

    assert (status.gate_ran, status.vouched_from) == (False, "20261130-010000")


@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_the_gate_runs_when_the_archived_receipt_is_gone(gate: ModuleType, tmp_path: Path, damage: str) -> None:
    row = _row("green", "20261130-010000")
    _seed(tmp_path / "state", row)
    receipt = tmp_path / "state" / row.receipt
    if damage == "missing":
        receipt.unlink()
    else:
        receipt.write_bytes(b"{}\n")

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["green"]), RecordingHook())

    assert (status.gate_ran, status.vouched_from) == (True, None)


@pytest.mark.parametrize(
    ("rows", "trigger"),
    [
        ([("green", COMMIT), ("red", COMMIT)], "scheduled"),
        ([("green", COMMIT), ("red", COMMIT)], "now"),
        ([("green", OTHER)], "scheduled"),
    ],
    ids=["red-after-green", "now-after-red", "moved"],
)
def test_a_red_night_or_a_moved_main_runs_the_gate(
    gate: ModuleType, tmp_path: Path, rows: list[tuple[str, str]], trigger: str
) -> None:
    _seed(tmp_path / "state", *(_row(verdict, f"2026113{index}-010000", commit=commit) for index, (verdict, commit) in enumerate(rows)))
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    status = ng.run_night(_options(tmp_path, trigger=trigger, deadline=None if trigger == "now" else "05:00"), runner, RecordingHook())

    assert (status.verdict, status.gate_ran, status.vouched_from) == ("green", True, None)
    assert any(call[0] == "wrapper" for call in runner.calls)


# ---------------------------------------------------------------------------
# What turns a run into an error, and what does not change a verdict
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hook", "detail"),
    [
        (RecordingHook(error=RuntimeError("boom")), "RuntimeError: boom"),
        (RecordingHook(outcome="captured"), "the map hook returned no valid outcome"),
    ],
    ids=["raises", "invalid"],
)
def test_a_map_hook_fault_is_a_map_error_not_a_verdict(
    gate: ModuleType, tmp_path: Path, hook: RecordingHook, detail: str
) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["green"]), hook)

    assert status.verdict == "green" and (status.map.status, status.map.detail) == ("error", detail)


@pytest.mark.parametrize(
    ("kind", "error"),
    [
        ("not-requested", "the gate ran without --serial-process-timing"),
        ("no-serial-block", "the green gate's manifest has no serial_pass block"),
    ],
)
def test_a_green_run_without_the_serial_pass_is_an_error(
    gate: ModuleType, tmp_path: Path, kind: str, error: str
) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), RecordingHook())

    assert (status.verdict, status.error, status.receipt) == ("error", error, None)


def test_a_wrapper_exit_that_disagrees_with_its_manifest_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"], wrapper_exit=1)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.error) == ("error", "the wrapper exited 1 but its manifest records 0")


@pytest.mark.parametrize("kind", ["other-tree", "red-other-tree"])
def test_a_run_of_another_tree_is_an_error(gate: ModuleType, tmp_path: Path, kind: str) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), hook)

    assert (status.verdict, status.commit, status.receipt) == ("error", COMMIT, None)
    assert status.error == f"the gate tested tree {OTHER_TREE}, not commit {COMMIT}'s tree {TREE}"
    assert hook.calls == []


@pytest.mark.parametrize("kind", ["no-junit", "no-collection"])
def test_a_green_run_missing_an_archive_input_is_an_error(
    gate: ModuleType, tmp_path: Path, kind: str
) -> None:
    hook = RecordingHook()

    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=[kind]), hook)

    assert (status.verdict, status.receipt, status.receipt_sha256) == ("error", None, None)
    assert status.error == (
        "the green run could not be archived: "
        "the manifest's JUnit report or collection artefact is not a file under logs/gates"
    )
    assert hook.calls == []


def test_a_busy_manifest_whose_exit_disagrees_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["lock-held", "green"], wrapper_exit=0)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    assert (status.verdict, status.error) == ("error", "the wrapper exited 0 but its manifest records 4")
    assert [call[0] for call in runner.calls].count("wrapper") == 1


@pytest.mark.parametrize("fault", ["not-a-commit", "git-fails"])
def test_a_fault_in_the_night_is_an_error_night(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    runner = FakeRunner(gate, tmp_path, commit="HEAD")
    if fault == "git-fails":

        def refuse(cwd: Path, args: Sequence[str]) -> str:
            raise RuntimeError("git rev-parse HEAD exited 128: fatal")

        monkeypatch.setattr(runner, "git", refuse)

    status = ng.run_night(_options(tmp_path), runner, RecordingHook())

    expected = {
        "not-a-commit": "the nightly worktree's HEAD is not a commit: 'HEAD'",
        "git-fails": "RuntimeError: git rev-parse HEAD exited 128: fatal",
    }[fault]
    assert (status.verdict, status.error, status.commit, status.gate_ran) == ("error", expected, None, False)


def test_a_run_that_leaves_no_manifest_is_an_error(gate: ModuleType, tmp_path: Path) -> None:
    status = ng.run_night(_options(tmp_path), FakeRunner(gate, tmp_path, outcomes=["no-manifest"]), RecordingHook())

    assert (status.verdict, status.gate_ran, status.wrapper_exit_code) == ("error", True, 5)
    assert status.error == f"the gate run left 0 manifests named for {LABEL}"


# ---------------------------------------------------------------------------
# Time
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "clock", "deadline"),
    [
        (START, "05:00", START.replace(hour=5)),
        (START.replace(hour=3, minute=30), "05:00", START.replace(hour=5)),
        (START.replace(hour=6), "05:00", START.replace(hour=10)),
        (START, None, START.replace(hour=5)),
    ],
    ids=["night", "late-night", "missed-start", "now"],
)
def test_the_deadline_is_the_next_clock_time_within_four_hours(
    start: datetime, clock: str | None, deadline: datetime
) -> None:
    assert ng.deadline_for(start, clock) == deadline


@pytest.mark.parametrize(
    ("start", "deadline"),
    [
        (datetime(2027, 3, 14, 0, 30, tzinfo=MOUNTAIN), datetime(2027, 3, 14, 11, 0, tzinfo=timezone.utc)),
        (datetime(2026, 11, 1, 1, 0, tzinfo=MOUNTAIN), datetime(2026, 11, 1, 11, 0, tzinfo=timezone.utc)),
        (
            datetime(2027, 3, 14, 1, 0, tzinfo=timezone(timedelta(hours=-7))),
            datetime(2027, 3, 14, 12, 0, tzinfo=timezone.utc),
        ),
    ],
    ids=["spring-zone", "fall-zone", "spring-fixed-offset"],
)
def test_the_four_hour_cap_is_real_time_across_a_clock_change(start: datetime, deadline: datetime) -> None:
    """spring-zone: 05:00 by the new clock, 3.5 h; fall-zone: the cap, 04:00 by the new clock;
    spring-fixed-offset (SystemRunner's clock): 06:00 by the new clock, the documented case."""
    found = ng.deadline_for(start, "05:00")
    assert found == deadline and found - start <= ng.MAX_WAIT


def test_elapsed_time_is_real_time_across_a_clock_change() -> None:
    start = datetime(2026, 11, 1, 1, 0, tzinfo=MOUNTAIN)
    assert ng._seconds(start, datetime(2026, 11, 1, 5, 0, tzinfo=MOUNTAIN)) == 18000.0


def test_a_bad_clock_is_refused_before_anything_runs(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path)
    with pytest.raises(SystemExit) as refused:
        ng.main(_main_args(tmp_path, "--deadline", "25:00"), runner=runner, environ={})
    assert refused.value.code == 2 and runner.calls == []


@pytest.mark.parametrize("count", ["0", "-1", "eight"])
def test_a_bad_worker_count_is_refused_before_anything_runs(
    gate: ModuleType, tmp_path: Path, count: str
) -> None:
    runner = FakeRunner(gate, tmp_path)
    with pytest.raises(SystemExit) as refused:
        ng.main(_main_args(tmp_path, "--workers", count), runner=runner, environ={})
    assert refused.value.code == 2 and runner.calls == []
    assert not (tmp_path / "state").exists(), "refused before the state root is made"


def test_relative_paths_are_resolved_where_the_parser_reads_them(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])
    arguments = ["--stage", "run", "--state-root", "state", "--worktree", "worktree", "--python", "python.exe"]

    code = ng.main(arguments, runner=runner, hook=RecordingHook(), environ={})

    spawned = [call for call in runner.calls if call[0] == "wrapper"]
    assert code == ng.EXIT_RECORDED and len(spawned) == 1
    assert spawned[0][1:3] == (
        str(tmp_path / "python.exe"),
        str(tmp_path / "worktree" / "scripts" / "run_test_gate.py"),
    )
    assert (tmp_path / "state" / ns.STATUS_NAME).is_file()


# ---------------------------------------------------------------------------
# The command line: the lock, the record, the exit codes
# ---------------------------------------------------------------------------


def test_main_records_the_night_in_the_ledger_then_the_status(gate: ModuleType, tmp_path: Path) -> None:
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    code = ng.main(_main_args(tmp_path), runner=runner, hook=RecordingHook(), environ={})

    state = tmp_path / "state"
    status, problems = ns.read_status(state / ns.STATUS_NAME)
    rows, bad = ns.read_ledger(state / ns.LEDGER_NAME)
    assert code == ng.EXIT_RECORDED and problems == [] and bad == 0 and rows == [status]
    assert f"night {RUN_ID}: green" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_a_second_nightly_is_refused_by_the_nightly_lock(gate: ModuleType, tmp_path: Path) -> None:
    state = tmp_path / "state"
    runner = FakeRunner(gate, tmp_path, outcomes=["green"])

    with gate.GateLock(state / ng.NIGHTLY_LOCK_NAME):
        code = ng.main(_main_args(tmp_path), runner=runner, hook=RecordingHook(), environ={})

    assert code == ng.EXIT_ALREADY_RUNNING and runner.calls == []
    assert not (state / ns.STATUS_NAME).exists()


def test_a_record_that_cannot_be_written_exits_6_and_keeps_the_ledger_row(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path, status: Any, **kwargs: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(ns, "write_status", refuse)

    code = ng.main(_main_args(tmp_path), runner=FakeRunner(gate, tmp_path, outcomes=["green"]), hook=RecordingHook(), environ={})

    state = tmp_path / "state"
    assert code == ng.EXIT_RECORD_FAILED and not (state / ns.STATUS_NAME).exists()
    assert len(ns.read_ledger(state / ns.LEDGER_NAME)[0]) == 1, "the ledger is written first"
    assert "the night could not be recorded" in (state / ng.LOG_NAME).read_text(encoding="utf-8")


def test_without_a_state_root_the_nightly_does_not_start() -> None:
    assert ng.main([], environ={}) == ng.EXIT_USAGE


@pytest.mark.parametrize("word", ["config", "credential", "push", "remote"])
def test_the_system_runner_refuses_unsafe_git_before_spawning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, word: str
) -> None:
    def spawned(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("git was spawned")

    monkeypatch.setattr(ng.subprocess, "run", spawned)
    with pytest.raises(ValueError, match=word):
        ng.SystemRunner().git(tmp_path, [word, "origin"])
    assert ng.FORBIDDEN_GIT_WORDS == {"push", "remote", "credential", "config"}


def test_a_held_gate_lock_is_logged_and_reads_as_not_free(
    gate: ModuleType, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger=ng.LOG.name)
    lock = tmp_path / ng.GATE_LOCK_NAME

    with gate.GateLock(lock):
        held = ng.SystemRunner().gate_lock_free(lock)

    messages = [record.getMessage() for record in caplog.records if record.name == ng.LOG.name]
    assert held is False and len(messages) == 1 and messages[0].startswith("the gate lock is held: ")
    assert ng.SystemRunner().gate_lock_free(lock) is True


def test_the_wrapper_runs_under_the_console_interpreter(tmp_path: Path) -> None:
    scripts = tmp_path / "Scripts"
    assert ng.default_python(str(scripts / "pythonw.exe")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "PythonW.EXE")) == scripts / "python.exe"
    assert ng.default_python(str(scripts / "python.exe")) == scripts / "python.exe"


# ---------------------------------------------------------------------------
# What the script may read, import and print
# ---------------------------------------------------------------------------


def test_the_nightly_reads_only_pinned_manifest_fields() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    read = {
        node.args[0].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "get"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "manifest"
        and node.args
        and isinstance(node.args[0], ast.Constant)
    }
    assert "serial_pass" in read and read <= ns.MANIFEST_FIELDS, sorted(read - ns.MANIFEST_FIELDS)


NIGHTLY_IMPORTS = frozenset(
    {
        "__future__", "argparse", "collections", "contextlib", "dataclasses", "datetime", "hashlib",
        "importlib", "json", "logging", "os", "pathlib", "re", "shutil", "subprocess", "sys", "time",
        "types", "typing",
    }
)


def test_the_nightly_imports_no_network_module_and_never_prints() -> None:
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add((node.module or "").split(".")[0])
    assert imported <= NIGHTLY_IMPORTS, sorted(imported - NIGHTLY_IMPORTS)
    printed = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
    ]
    assert printed == [], "pythonw.exe has no console: the nightly logs, it never prints"
```

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_the_nightly_spawns_the_full_gate_with_the_serial_pass` | the whole command: the flag, the label, the receipt, no `--workers` | M1 |
| `test_the_wrapper_accepts_the_nightly_command` | the wrapper parses it: flag on, default workers | M1 |
| `test_a_worker_count_reaches_the_wrapper_only_when_given` | no `--workers` by default; `--workers N` from the command line to the spawned command, last, parsed by the wrapper (the spawn is compared with `wrapper_command(..., 8)`, a seam check; the `8` and `[*default, "--workers", "8"]` are literals of the test) | M25, M26, M27 |
| `test_the_manifest_name_is_the_wrappers` | the pattern matches the wrapper's own manifest name and nothing else of the run | (consumer pin) |
| `test_the_gate_lock_is_the_wrappers` | the lock path equals `run_test_gate._gate_lock_path` | (consumer pin) |
| `test_the_serial_pass_texts_are_the_wrappers` | `not requested` is the wrapper's text | (consumer pin) |
| `test_a_green_night_is_archived_and_recorded` | archive, sha256, hook call, call order, a valid record; the spawned command equals `wrapper_command(...)`'s output (a seam check: the literal command is pinned once, by the first test, so a mutant inside `wrapper_command` changes both sides and is not killed here) | M22, M23 |
| `test_a_red_night_names_its_failures_and_captures_no_map` | red keeps the failures; no receipt, no capture | (control) |
| `test_the_lock_is_polled_every_minute_without_sleeping` | 60 s polls; lock wait measured | M21 |
| `test_a_busy_run_is_polled_again` (2) | both busy refusals poll again, after 60 s | M9, M10, M21 |
| `test_no_admitted_run_before_the_deadline_is_skipped` (2) | 240 probes, skipped, counts | M8, M24 |
| `test_an_error_night_keeps_its_reason_and_counts` | the error count from the last record | M19 |
| `test_an_unmoved_main_revouches_the_last_green_receipt` | no gate, the source's receipt, `hook.revouch` | (control) |
| `test_a_revouch_names_the_run_that_ran_the_gate` | a chain re-vouches the original run | M7 |
| `test_the_gate_runs_when_the_archived_receipt_is_gone` (2) | missing or changed receipt runs the gate | M6 |
| `test_a_red_night_or_a_moved_main_runs_the_gate` (3) | deviation 1 | M4, M5 |
| `test_a_map_hook_fault_is_a_map_error_not_a_verdict` (2) | a hook never changes the verdict | M13, M14 |
| `test_a_green_run_without_the_serial_pass_is_an_error` (2) | the run must be the one the nightly asked for | M12 |
| `test_a_wrapper_exit_that_disagrees_with_its_manifest_is_an_error` | exit code and manifest agree | M11 |
| `test_a_fault_in_the_night_is_an_error_night` (2) | log-and-degrade | (control) |
| `test_a_run_that_leaves_no_manifest_is_an_error` | no manifest | (control) |
| `test_the_deadline_is_the_next_clock_time_within_four_hours` (4) | deviation 3 | M2, M3 |
| `test_a_bad_clock_is_refused_before_anything_runs` | argparse exit 2, nothing runs | (control) |
| `test_a_bad_worker_count_is_refused_before_anything_runs` (3) | argparse exit 2, nothing runs, no state root | M28 |
| `test_main_records_the_night_in_the_ledger_then_the_status` | end to end through `main` | (control) |
| `test_a_second_nightly_is_refused_by_the_nightly_lock` | exit 4, nothing runs or is written | M16 |
| `test_a_record_that_cannot_be_written_exits_6_and_keeps_the_ledger_row` | exit 6; the ledger first | M15 |
| `test_without_a_state_root_the_nightly_does_not_start` | exit 2 | (control) |
| `test_the_system_runner_refuses_unsafe_git_before_spawning` (4) | no push, remote, credential or config | M17 |
| `test_the_wrapper_runs_under_the_console_interpreter` | `python.exe` beside `pythonw.exe` | M18 |
| `test_the_nightly_reads_only_pinned_manifest_fields` | every `manifest.get("...")` is in `MANIFEST_FIELDS` | M20 |
| `test_the_nightly_imports_no_network_module_and_never_prints` | imports allow-list; no `print` | (review focus) |
| `test_a_run_of_another_tree_is_an_error` (2) | round 1, F1: a green or red run whose `tested_tree` is not the commit's tree is an error night; no receipt, no capture | M33, M34 |
| `test_a_green_run_missing_an_archive_input_is_an_error` (2) | F4: no JUnit report or no collection artefact turns green into the archive error | M31 |
| `test_a_busy_manifest_whose_exit_disagrees_is_an_error` | F5: busy is retried only when the exit codes agree | M32 |
| `test_the_four_hour_cap_is_real_time_across_a_clock_change` (3) | F3: UTC arithmetic; a zone-aware clock gets 05:00 and an exact cap on both clock-change nights; the fixed-offset case pins the documented 06:00 | M29 |
| `test_elapsed_time_is_real_time_across_a_clock_change` | F3: `_seconds` in UTC | M30 |
| `test_relative_paths_are_resolved_where_the_parser_reads_them` | F2: relative `--worktree` and `--python` reach the wrapper absolute | M35, M36 |
| `test_a_held_gate_lock_is_logged_and_reads_as_not_free` | F7: a contended probe logs one line and returns False, a free lock True (a scratch `GateLock` under `tmp_path`) | M37 |

Counts: 39 functions; 1+1+1+1+1+1+1+1+1+2+2+1+1+1+2+3+2+2+1+2+1+4+1+3+1+1+1+1+4+1+1+1+2+2+1+3+1+1+1 = **59 collected**.

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_nightly_gate.py tests/test_ad1391_nightly_status.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly
```
Expected: all pass; 59 and 101 collected in the first two files. No test sleeps; every path is under `tmp_path`.

## 7. Mutation rows

Not run by the Architect. Mutate in place (keep a `.mutbak`), run the first two files of the focused command, restore. Killed by at least the named tests. One campaign of record: the sha256 of `scripts/nightly_gate.py`, `scripts/nightly_status.py` and the new test file.

| Row | Mutant (in `scripts/nightly_gate.py` unless named) | Killed by (at least) |
|---|---|---|
| S4b2-M0 | none | all pass |
| S4b2-M1 | delete `"--serial-process-timing",` in `wrapper_command` | the command and wrapper-parse tests (not the green night: its expected call is `wrapper_command`'s own output) |
| S4b2-M2 | `return min(candidate.astimezone(timezone.utc), latest)` becomes `return candidate.astimezone(timezone.utc)` | deadline `missed-start` |
| S4b2-M3 | `candidate += timedelta(days=1)` becomes `pass` | deadline `missed-start` |
| S4b2-M4 | in `revouch_source`, `if verdict == "red":` becomes `if False:` | `red-after-green`, `now-after-red` |
| S4b2-M5 | `return row if row.get("commit") == commit else None` becomes `return row` | `moved` |
| S4b2-M6 | in `_revouch`, delete `or _sha256_file(path) != sha` | receipt `changed` |
| S4b2-M7 | `vouched_from = source.get("vouched_from") or source["run_id"]` becomes `vouched_from = source["run_id"]` | the chained re-vouch |
| S4b2-M8 | `if now >= deadline:` becomes `if now > deadline:` | both skipped cases (241 probes) |
| S4b2-M9 | delete the `runner.sleep(POLL_SECONDS)` before `continue` | both busy cases (lock wait 1.0) |
| S4b2-M10 | `if result.verdict == "busy" and manifest.get("wrapper_exit_code") == exit_code:` becomes `if False:` | both busy cases |
| S4b2-M11 | `if manifest.get("wrapper_exit_code") != exit_code:` becomes `if False:` | the exit-mismatch test |
| S4b2-M12 | `if block.get("reason") == SERIAL_NOT_REQUESTED:` becomes `if False:` | `not-requested` |
| S4b2-M13 | in `_map_outcome`, `except Exception as exc:` becomes `except ValueError as exc:` | hook `raises` (the night turns error) |
| S4b2-M14 | `not isinstance(outcome, ns.MapOutcome)` becomes `False` | hook `invalid` (the night turns error) |
| S4b2-M15 | swap the two lines of `record_night` | the exit-6 test (the ledger is empty) |
| S4b2-M16 | `stack.enter_context(_gate_module().GateLock(state_root / NIGHTLY_LOCK_NAME))` becomes `pass` | the second-nightly test |
| S4b2-M17 | delete `refuse_unsafe_git(args)` in `SystemRunner.git` | all four unsafe-git cases ("git was spawned") |
| S4b2-M18 | `== "pythonw.exe"` becomes `== "pythonw"` | the console-interpreter test |
| S4b2-M19 | in `_record`, `ns.next_consecutive_error(night.previous, verdict)` becomes `0` | the error-night test |
| S4b2-M20 | `scripts/nightly_status.py`: delete `"serial_pass",` from `MANIFEST_FIELDS` | the pinned-fields test |
| S4b2-M21 | `"lock_wait_seconds": _seconds(night.started, runner.now()),` becomes `"lock_wait_seconds": 0.0,` | the poll test, both busy cases |
| S4b2-M22 | delete `fields["receipt_sha256"] = _sha256_file(root / fields["receipt"])` | the green night |
| S4b2-M23 | the `if verdict == "green":` before `fields["map"] = ...` becomes `if False:` | the green night (no capture call) |
| S4b2-M24 | in the skipped `_record`, delete `commit=commit,` | both skipped cases |
| S4b2-M25 | in `wrapper_command`, `if workers is not None:` becomes `if False:` | the worker-count test |
| S4b2-M26 | in `_run_gate`, `wrapper_command(options.python, options.worktree, night.run_id, options.workers)` becomes `wrapper_command(options.python, options.worktree, night.run_id)` | the worker-count test (through `main`) |
| S4b2-M27 | in `main`, `workers=args.workers,` becomes `workers=None,` | the worker-count test (through `main`) |
| S4b2-M28 | in `_workers_argument`, `if count < 1:` becomes `if False:` | bad worker count `0`, `-1` |
| S4b2-M29 | in `deadline_for`, `latest = begun + MAX_WAIT` becomes `latest = start + MAX_WAIT` | cap `spring-zone`, `fall-zone` |
| S4b2-M30 | in `_seconds`, `elapsed = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)` becomes `elapsed = end - start` | the elapsed-time test |
| S4b2-M31 | in `_finish`, `if None in inputs:` becomes `if False:` | `no-junit`, `no-collection` |
| S4b2-M32 | in `_run_gate`, delete ` and manifest.get("wrapper_exit_code") == exit_code` | the busy-mismatch test |
| S4b2-M33 | `elif verdict in ("green", "red") and manifest.get("tested_tree") != commit_tree:` becomes `elif False:` | `other-tree`, `red-other-tree` |
| S4b2-M34 | `elif verdict in ("green", "red") and` becomes `elif verdict in ("green",) and` | `red-other-tree` |
| S4b2-M35 | `parser.add_argument("--worktree", type=_path_argument, default=DEFAULT_WORKTREE)`: `type=_path_argument` becomes `type=Path` | the relative-paths test |
| S4b2-M36 | in `--python`, `type=_path_argument,` becomes `type=Path,` | the relative-paths test |
| S4b2-M37 | in `SystemRunner.gate_lock_free`, delete `LOG.info("the gate lock is held: %s", exc)` | the held-lock test |

**Round 1 repair:** the campaign of record is redone in full, M0 to M37, on the repaired blobs: `FakeRunner`, which every run-night test uses, changed, so no earlier result carries over.

Not rows: `_inside`'s and `_gate_file`'s containment (no planted manifest names a path outside the worktree; a reviewer property instead); the `len(found) != 1` versus `not found` difference (no test plants two manifests for one label, which the wrapper's unique stem prevents).

## 8. Gate, acceptance and completion (batch B2b)

**Who runs what.** The orchestrator runs every step here, once S4b2, S4c and BF-1035 (its record commit and its proof under load included) are each reviewed and committed and `main` is merged in. The Builder runs only focused commands and campaigns. **Nobody runs** the launcher stage (`nightly_gate.py` without `--stage run`), anything under `D:\ProbOS-worktrees\nightly` or `%LOCALAPPDATA%\ProbOS-gate`, `Register-ScheduledTask` or `Start-ScheduledTask`: those are the Captain's, after the merge (S4c's document).

1. **The batch gate is one live run of the run stage** (decision 1), on the frozen head. It spawns the batch worktree's own canonical wrapper, `scripts/run_test_gate.py --serial-process-timing --label nightly-<run_id> --receipt logs/gates/nightly-<run_id>.receipt.json` with the worker count chosen below (P-1's `wrapper_command` passes `--workers N` on, and nothing when none is given, so the wrapper's default 12 applies), under the wrapper's normal admission and preflight. Every collected node runs exactly once: the parallel run leaves out exactly the marked nodes and the wrapper refuses a worker whose collection or marked set differs (`run_test_gate.py:1498-1520`); the marked nodes run serially, the mode AD-1391 adopted for them. S4b2 and S4c change no file under `src/probos`; BF-1035 changes `src/probos/audio/expressive/host_client.py` and its test file, neither among the marked nodes, so the flag does not change how they run. It is also the only check of `SystemRunner`, the real wrapper's names and exit codes, and the archive before the Captain registers a task that runs unattended. It holds the gate lock for a full flagged gate (B1's demo gate at 8 workers: 2,017 s parallel and 501 s serial, about 42 minutes; fewer at 12), records into a scratch state root under the worktree's ignored `logs/`, and never touches the real record. From the batch worktree's root:
   `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_gate.py --stage run --now --worktree <absolute path of the batch worktree> --state-root <absolute path of the batch worktree>\logs\nightly-acceptance [--workers <count>]`
   **The worker count (the Gate workers standing order: 12 by default, a lower count only with a measured, recorded reason; the thresholds below are the Architect's ruling on #1968).** Read the host's commit charge (committed bytes over the commit limit, as the B1 memory logs sample it) just before the run. At or below 51%: pass no `--workers` (the wrapper's 12). Above 51% and at or below 60%: `--workers 8`. Above 60%: `--workers 3` (about 1 h 40 min, estimated from the 8-worker run, not measured). A count other than 12 needs its measured reason in the gate report and on #1968: the reading, and B1's two 8-worker gates on this host (58.0% before, 86.3% peak; 64.7% before, 99.0% peak, that one including a 16.5 GB rise outside Python at 06:16:05Z).
   **Accept only if all hold:**
   - `nightly_gate.py` exits 0, and `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --state-root <same>` prints `nightly: green ... trigger=now ... map=not-built`; the ledger holds one row; the archive directory holds the receipt, the manifest, the JUnit report, the collection artefact and the wrapper log.
   - The wrapper's receipt is validated where the wrapper wrote it, `logs/gates/nightly-<run_id>.receipt.json` in the batch worktree (not the archived copy), as any gate receipt is; it is the batch's gate receipt and the gate report names the label `nightly-<run_id>` and that path.
   - In the wrapper's manifest: `wrapper_exit_code == 0`, `failed_nodeids == []`, `tested_tree` equal to `git rev-parse HEAD^{tree}`, `collection_totals.workers` equal to the count chosen above (12 when none was passed), `collection_totals.workers_lost == 0`, and `serial_pass.ran == true`.

   A red or error record is a hard stop for the Architect with the record and the wrapper log. **A skipped record (the 4 h wait ran out) is no result: rerun when the host is quiet; not a hard stop.** If the Captain rules that per-change gates must run without the flag, B2b adds one unflagged gate, `run_test_gate.py --label ad-1391-b2b --receipt logs/gates/ad-1391-b2b.receipt.json`, on the same head.

   **First live night (2026-12-01, run `20261201-073855`, head `045de54d`, tree `98f5c8f8`, 12 workers at 42.1% commit charge): red** on `tests/test_ad1378_s0_host_client.py::test_close_while_the_worker_is_being_spawned_leaves_nothing_running` (flake-listed; #2006's mechanism, the `host_client.py:286` could-not-be-removed warning). The red path behaved as specified (record red, `receipt` null, serial pass not run with its reason, `--check-merge` exit 3); the green path stayed unproven. Architect ruling (15:20Z): BF-1035 joins B2b as its third item, and the batch's gate is a new live night on the final tree at the count the thresholds above give (avoiding #2006 is not a reason for a lower count). No canonical gate runs again on tree `98f5c8f8`. The accept list adds, for BF-1035, its section 9 step 2: both #2006 nodes in the run's `<stem>.passed.jsonl`, and the count of could-not-be-removed and did-not-end lines reported.
2. **The tree after it.** `git status --porcelain` is empty (the scratch root and gate artefacts are under ignored `logs/`). Every step after the live run must leave the tree unchanged: a change to the candidate after it invalidates the gate, as for any gate.
3. **S3a2 on the live run's artefacts (a condition).** On the live run's own artefacts (the manifest's `collection_path` and `junit_path`): `d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --gate-balance <collection_path> <junit_path>` exits 0 and prints a `serial pass:` line naming `serial:gw0` and the manifest's `serial_pass.nodes`. Then `d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_ad1270f_impact_selector.py::test_gate_balance_against_the_live_shipped_gate" -q -n 0 -p no:randomly` passes in the batch worktree (its newest collection artefact is now the flagged run's). S3a2 merged with batch B2a, so a failure here is a **hard stop for the Architect on code that has already merged**: the repair is a fix to S3a2's merged code, not a change to B2b's candidate.
4. **Then** push one PR for the batch (`Refs #1968`, `Refs #2006`; no release words in its title, body or commits). After the merge the orchestrator tells the Captain that the task can be registered (S4c's document, a required action, not a choice), and ticks S4b and S4c on #1968 (S4b-R1 to S4b-R4 and S3a2 are ticked when B2a merges).

Steps 2 and 3 read the candidate and write only under ignored `logs/`, so the gate of step 1 stands.

## 9. Tracking

**P-4** (`PROGRESS.md`; the empty line before the `#1905 F5` heading and that heading, so the bullet joins the end of AD-1391's entry)

SEARCH:
```

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```
REPLACE:
```
- **S4b2, the nightly run stage.** `scripts/nightly_gate.py --stage run` runs one night in the nightly worktree under `nightly.lock`: it re-vouches the newest green receipt when main has not moved and no red night came after it; otherwise it polls the gate lock every 60 s, at most 4 h, spawns the canonical wrapper full with `--serial-process-timing`, and `--workers N` when given one (the sibling `python.exe`, output to a log), and records green, red, error or skipped through `nightly_status.py`, ledger first. A green or red run counts only when it tested the commit's own tree. A green night archives its receipt, manifest, JUnit report and collection artefact under the state root (one of them missing makes it an error night) and calls the map hook (`not-built` until S2). It never prints, pushes or writes to GitHub; it logs to `nightly-gate.log`. Exit 0 means a night was recorded, 4 another nightly is running, 6 the record could not be written. S4c adds the launcher stage and the Captain's steps. Contract `prompts/ad-1391-s4b-nightly-run-stage.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```

**P-5** (`DECISIONS.md`)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S4b2: a red night is never re-vouched away.* The newest green-or-red row decides a re-vouch: a red night on any commit means the next night, scheduled or `--now`, runs the gate, so an older green receipt never vouches for a night after a red one. The merge block itself is S4a's: `--check-merge` blocks only while the last record is red, so any later record, green, skipped or error, ends it. A re-vouch names the run that ran the gate, and needs that run's archived receipt with its recorded sha256.
- *S4b2: a night's evidence is its commit's.* A green or red run counts only when its manifest's `tested_tree` is the tree of the commit the night records (`git rev-parse --verify <commit>^{tree}`, read before the wait); otherwise the night is an error, so a checkout during the wait cannot attach one commit's evidence to another.
- *S4b2: a night waits at most 4 hours for the gate lock.* `--deadline 05:00` means the next 05:00, but never later than 4 h after the start, so a task started late (the machine slept through 01:00) does not wait into the next day. The cap is real time (UTC arithmetic); the clock time is read at the start's UTC offset, so on the night the clocks go forward a 05:00 deadline falls at 06:00 by the new clock.
- *S4b2: the nightly passes a worker count on; it never chooses one.* `nightly_gate.py --workers N` reaches the wrapper as `--workers N`; without it the wrapper's default applies. The script does not read the host's memory: the count is the operator's, under the Gate workers standing order (12 by default; a lower count needs a measured, recorded reason) and the Architect's thresholds on #1968 (commit charge before the gate at or below 51%: 12; above 51%: 8; above 60%: 3). The Captain's task (S4c) passes `--workers 8`: B1's two 8-worker gates on this host started at 58.0% and 64.7% of the commit limit and peaked at 86.3% and 99.0%.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair as S4b1's section 9 says.

## 10. Diff Reviewer: properties to verify

- **(a) No push, network or console.** `SystemRunner` is the only spawner; `git` refuses the four words before spawning; no `print`; imports within the test's allow-list; logging only through `probos.nightly_gate`, whose handler `main` removes.
- **(b) The spawned command** is `wrapper_command`'s list exactly (flag on; no `--workers` unless the nightly was given `--workers N`, then `--workers N` last; a count below 1 or not a whole number is refused by the nightly's parser, exit 2, before anything runs), run with the console interpreter and `CREATE_NO_WINDOW`, output appended to the night's wrapper log; every path in it is absolute (the parser makes `--state-root`, `--worktree` and `--python` absolute).
- **(c) The verdict comes from `classify_manifest`**, then only these turn it into error: a wrapper exit that disagrees with the manifest (a busy manifest included, which is then not retried), a green or red manifest whose `tested_tree` is not the commit's tree, a green manifest without the requested serial pass, a failed archive of a green run (a missing JUnit report or collection artefact included). Busy is never recorded. A hook never changes a verdict.
- **(d) Re-vouch** follows section 2, item 3 and deviation 1; the receipt is checked inside the state root by sha256.
- **(e) Locks and time.** `nightly.lock` is held across the whole night and the write; the gate lock is only probed (acquired and released) and never held across the spawn; every wait is `runner.sleep(60)`; the deadline is `deadline_for`, in UTC (the cap is real time; the clock time follows the start's offset); `SystemRunner.gate_lock_free` logs each contended probe.
- **(f) The record.** Every record goes through `NightlyStatus` and S4b1's `validate_status`; both counts come from the record read before the night's own write; the ledger is written before the status.
- **(g) Hermetic tests.** Every path is under `tmp_path` (the fake asserts it); no real sleep, git, lock on the common directory, `LOCALAPPDATA` or network; the wrapper module is loaded under a private name and removed.
- **(h) Scope.** Two new files, P-3's one line, the trackers and the ledger pair.

Consumers that must accept it: S4c's launcher (which calls `main` with `--stage run` through a re-run, and `_record_under_lock` for its own error nights); S2's map capture (`default_map_hook`'s body); S5's standing order (`nightly_status.py --check-merge` reads what this writes); P2a and P2b (the ledger and the archive); the Captain's task (S4c's document); Linux CI (`LOCALAPPDATA` unset; `CREATE_NO_WINDOW` absent, so 0).

## 11. What this does NOT change

The wrapper and its receipt, manifest, lock and exit codes; the record's schema and S4a's CLI; `select_tests.py`; the five "is to pass it" texts and every standing order (S5); `config/system.yaml`, `pyproject.toml`, anything under `src/probos` (no vessel restart). No scheduled task, no worktree, no GitHub write.

## 12. Acceptance criteria

1. P-1 and P-2 create the two files; P-3 to P-5 match once; the ledger regenerates with `--check` exit 0.
2. The focused command passes; the new file collects 59.
3. S4b2-M1 to M37 are killed as section 7 says.
4. Section 8's steps 1 to 3 pass, run by the orchestrator, for batch B2b.
5. Section 10's properties hold.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-01, at `526fbb3d`)

| Claim | Command | Hit |
|---|---|---|
| base, tree, blobs | `git rev-parse HEAD HEAD^{tree} HEAD:scripts/nightly_status.py HEAD:scripts/run_test_gate.py` | as in the header |
| the record API S4b2 uses | read `scripts/nightly_status.py:38-146`, `:157-210`, `:292-396` | `NightlyStatus` (25 fields), `MapOutcome`, `NOT_BUILT`, `MAP_STATUSES`, `classify_manifest`, `next_consecutive_*`, `write_status`, `append_ledger`, `read_status`, `read_ledger`, `last_green`, `default_state_root`, `STATUS_NAME`, `LEDGER_NAME` |
| `MANIFEST_FIELDS` and its pin | read `nightly_status.py:67-86`; `tests/test_ad1391_nightly_status.py:236-243` | 14 names ending `"worker_exit_log_path",`; subset of `GateResult` |
| `--workers`: its check and where the count lands (2026-12-01, at `1afd8b42`) | read `run_test_gate.py:2373`, `:2391-2392`, `:174-181`, `:218` | `type=int, default=DEFAULT_WORKERS`; `SystemExit("--workers must be at least 1")` after parsing, inside the spawned wrapper; `CollectionTotals.workers` and `.workers_lost`, the manifest's `collection_totals` |
| the flag and its default | read `run_test_gate.py:2363-2381` | `--serial-process-timing`, `store_true`; `--workers` default `DEFAULT_WORKERS` (`:114`, 12) |
| `serial_pass` and its "not requested" text | read `run_test_gate.py:127`, `:234-236`, `:2543-2551` | `_SERIAL_NOT_REQUESTED = "not requested"`; the field; the unflagged block |
| artefact names | read `run_test_gate.py:450-452`, `:500-512`, `:2394-2402` | `_slugify_label`; `<UTC %Y%m%dT%H%M%S.%fZ>-<label>-<head>-p<pid>-<nonce8>.{log,xml,json}`; `--short=12` head; `.collection.json` and `.workers.jsonl` from the JUnit path |
| receipt rules | read `run_test_gate.py:2406-2417` | relative to the repo root; inside `logs/gates`; refused if it exists (`SystemExit`, before any manifest) |
| the lock | read `run_test_gate.py:239-305`, `:488-497` | non-blocking; `RuntimeError` text; `__exit__` unlocks and closes; `<common dir>/probos-test-gate.lock` |
| busy refusals and exit codes | read `run_test_gate.py:2446-2471`, `:2673-2684` | exit 4 with the lock text; exit 2 with "Another pytest process is already running" |
| the receipt is written only at exit 0 | read `run_test_gate.py:2776-2801` | `if receipt_path is not None and wrapper_exit_code == 0:`; on failure exit 5 and the manifest rewritten |
| the console | read `run_test_gate.py:985-989` | `sys.stdout.write` |
| `tested_tree` (2026-12-01, round 1) | read `run_test_gate.py:1799-1809`, `:2482` | `git write-tree` of the materialized root, set before preflight; "A full gate refuses an index that differs from HEAD, so there it is ``HEAD^{tree}``"; None when git cannot write it |
| the venv | glob `D:/ProbOS/.venv/Scripts/pythonw.exe`; read `D:/ProbOS/.venv/pyvenv.cfg:4` | the file exists; `version_info = 3.12.13` |
| `/logs/*` and `__pycache__/` are ignored | grep `.gitignore` | `:121` `/logs/*`; `:8` `__pycache__/` |
| new `scripts/*.py` is full already | read `select_tests.py:1387-1400`, `:304` | `unknown-module`; `SELECTOR_SELF_PATTERNS` |
| the five "is to pass it" texts | grep `is to pass` in `scripts/`, `tests/`, `pyproject.toml`, `docs/` | `run_test_gate.py:116`, `:2378`; `pyproject.toml` marker; the BF-1030 test docstring; `engineering-principles.md:53` (S3a's C-1 to C-3) |
| retired-name scan | read `tests/test_standing_orders_layout.py:154`, `:161` | scans `scripts/` and `tests/` |

**Each SEARCH occurs exactly once:** P-3 `"worker_exit_log_path",` occurs once in `scripts/nightly_status.py` (`:84`, inside `MANIFEST_FIELDS`; S4b1 does not edit those lines). P-4 and P-5: the anchors of S4b1's section 13 (`PROGRESS.md:26`, `DECISIONS.md:60` at the base), still once after S4b1 and S3a2, which insert before them. P-1 and P-2 are new files (section 14).

## 14. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| none of B2's new files exists | glob `scripts/nightly_gate.py`, `tests/test_ad1391_nightly_gate.py`, `tests/test_ad1391_nightly_launcher.py`, `tests/test_ad1391_gate_balance_serial.py`, `docs/development/nightly-gate.md` | none | yes |
| nothing references the run stage's names | grep `nightly_gate\|launch\.lock\|nightly\.lock` in `scripts/`, `tests/`, `src/`, `docs/` | only `scripts/nightly_status.py` (its docstrings name `nightly_gate.py`) | yes |
| no scheduled task in the repository | S4a's section 14 (grep `ScheduledTask\|schtasks`) | none defined | yes |

**Not verified (no command was run):** that the tests pass and the rows die (no pytest); the live run of section 8 (the orchestrator's); that `CREATE_NO_WINDOW` keeps a window from flashing under `pythonw.exe` (documented `subprocess` behaviour on Windows); the live run's length at the count section 8 chooses (B1's demo gate, flagged at 8 workers on `526fbb3d`, measured 2,016.95 s parallel and 500.578 s serial, as reported by the orchestrator on #1968; not re-measured here).

## 15. Prior Art and Blind Spots

Date used: 2026-12-01. `docs/research/reference-projects.md` has no CI, gate or scheduler row (S4a section 14): no row is overdue for this problem. The periodic-full-run prior art (Google TAP and its culprit finding) is S4a's section 15 and is not repeated. One fact checked: a task started on demand bypasses `ExecutionTimeLimit` ([TaskSettings.ExecutionTimeLimit](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit)), which S4c's document uses.

**Blind spots (named; the first three are handled):**
1. **A late start** waits at most 4 h (deviation 3).
2. **Re-vouching a red away** (deviation 1).
3. **A run the nightly did not ask for** (no flag): green turns error (`serial_pass_problem`).
4. **The probe takes the gate lock for an instant** every 60 s; a per-change gate that starts in that instant is refused with exit 4 and retried by its caller. The window is the length of one open and lock.
5. **Busy attempts leave manifests** in the nightly worktree's `logs/gates` (each refused run writes a `.log` and a `.json`): up to 240 small files on a night the lock is never free. They are ignored by git; S4c's document says where they are.
6. **A crash between the ledger and the status** leaves the ledger one night ahead of `status.json`; the merge check then reads the previous night. The next night corrects it.
7. **The archive grows** by one gate's artefacts a night (the JUnit report is the largest part); no rotation in part 1.
8. **Clock changes** (round 1). The cap is real time (UTC). The deadline's clock time follows the start's offset, so on the spring-forward night `05:00` falls at 06:00 by the new clock (documented, within the cap); S4c's trigger starts at 01:00 local all year.

## 16. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `526fbb3d`, with the batch's slicing (four slices) and acceptance. Deviations from the S4 design, each recorded in section 2: a red night is never re-vouched away; two locks (`nightly.lock` for the run stage, `launch.lock` for S4c); a 4-hour cap on every wait. The five "is to pass it" texts move from S4b to S5. Not run: pytest, the mutation rows, any script.
- **Revision (2026-12-01, about 06:15Z): the B2 batching decision (read-only consult b2plan; recorded on #1968, comment `7302476812`).** Decided: four slices exceed the three-item WIP limit, so B2 becomes B2a (S4b1, S3a2; unflagged gate `ad-1391-b2a`) and B2b (S4b2, S4c), with B3 (S2a, S1c1) after B2b. Dispositions: section 2's slicing table and order rewritten (A1); section 8 rewritten for B2b (A2): the unflagged `ad-1391-b2` gate is deleted, the live `--stage run --now` is the batch gate with a six-part manifest acceptance and its receipt validated in `logs/gates/`, a skipped record is a rerun and not a hard stop, the S3a2 live-artefact check is a condition whose failure is a hard stop on merged code, and the old closing line ("the gate of step 1 stands") is replaced by a tree-unchanged rule after the live run; acceptance criterion 4 follows the renumbering. The header now names B2b and a base of `main` after B2a's merge. Kept: the three deviations, the two locks, the red-night rule, the 4 h cap (the designed answer to a contended host: a skipped night counted in `consecutive_skipped`), the five texts in S5. The test fixture's `"nodes": 41` is an arbitrary literal and stays; no prose quotes a live marked-node count. P-1 to P-5 are unchanged (no SEARCH text was edited).
- **Amendment (2026-12-01, about 12:25Z): S4b2-M1's kill claim (read-only consult; prose only).** The campaign of record (oracle blobs `scripts/nightly_gate.py` `1732ebcd`, `tests/test_ad1391_nightly_gate.py` `d2cf13c6`, `scripts/nightly_status.py` `be7f8613`) killed M1 with the command and wrapper-parse tests only; `test_a_green_night_is_archived_and_recorded` passed, because its expected wrapper call is `ng.wrapper_command(...)`, the mutated function. Decided: the assertion stays a seam check (the literal command is pinned once, by `test_the_nightly_spawns_the_full_gate_with_the_serial_pass`, and a literal copy would kill no further row); the same holds for the worker-count test's spawn comparison. Section 6's green-night row drops M1 and both rows name the seam check; section 7's M1 cell names only its killers. Rows killed by more tests than named (M22 +3, M23 +2) are within "at least" and unchanged. No code, test or blob changes; P-1 to P-5 and the campaign of record stand.
- **Round 1 repair (2026-12-01, about 13:00Z): eight Diff Reviewer findings on the staged candidate (tree `a3720227`), read-only consult.** Design holds. All eight are repaired in the slice (new code; the S3a2 round-1 precedent). F1: a green or red run must have tested the commit's own tree (`rev-parse --verify <commit>^{tree}`, read before the wait); a different `tested_tree` is an error night. F2: the parser makes `--state-root`, `--worktree` and `--python` absolute (`_path_argument`, `os.path.abspath`, which keeps a venv's `python` link). F3: `deadline_for` and `_seconds` work in UTC, so the 4 h cap is real time for any zone; the clock time follows the start's offset, so with `SystemRunner` the deadline is 06:00 by the new clock on the spring-forward night. That is documented (docstring, deviation 3, P-5, S4c's document) and pinned by a test; a runner-side local-time method was rejected, as a Protocol change for one hour once a year. F4: a green whose JUnit report or collection artefact is missing becomes the archive error. F5: busy is retried only when the wrapper's exit code agrees with its manifest. F6: P-5's merge-block sentence now states the true guarantee. F7: each contended probe is logged (`LOG.info`, at most 240 lines a night, each naming the holder). F8: the module, Protocol and section 2 texts name what `NightlyRunner` injects. Also corrected: P-5's and section 8's worker-count attribution (the thresholds are the Architect's ruling on #1968; the charge figures are B1's measurements). Tests 32/48 to 39/59; rows M29 to M37 new, M2 and M10 reworded; the campaign of record is redone in full. S4c's C-1, C-5 to C-9 follow (S4c's section 16).
