# BF-1030 S1b (#1967): the supervisor's parent-death test looks at the child instead of inferring it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30: repair of S1b-R2-1 under the second brake (`Design: holds`, a one-step repair of R1, not R2): the observation's deadline now starts before its first probe, and every statement of its bound says what holds when a probe stalls (section 15).
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30 (third revision): rebased on main `53fb5cfd` (BF-1030 merged as #1983); tracker blocks P-1 (`PROGRESS.md`) and P-2 (`DECISIONS.md`) and the ledger regeneration added (section 10), with the operation order and acceptance to match; the delta review's READY and its three scheduled residuals recorded (section 15). The section 5 REPLACE is unchanged.

**Status:** ready to build. **Owning issue:** #1967 (slice S1b of BF-1030). Commit and PR text say `Refs #1967`. #1967 stays open until the orchestrator's completion rule is met (contract `prompts/bf-1030-flaky-tests-and-flake-record.md`, section 9).
**Decision this prompt carries out:** the S1b brake answer of 2026-11-30, option **R1, "observe, do not infer"** (recorded on #1967, comment 7271657138; the answer is `logs/architect/inputs/s1b-brake-answer.md`, gitignored). Design line of that brake: `Design: suspect`. The cleanup worked out whether the child was gone from the branch the supervisor took, instead of looking. R1 deletes that branch logic.
**Base:** main `53fb5cfd` (the merge of #1983, BF-1030). The test pair was written at `528a7064`; between the two, `tests/test_run_test_gate.py` changed only in four hunks at base lines 3520 and later (BF-1030 S2b), and `scripts/_gate_process_supervisor.py` not at all, so the function (`:1870-1919`) and its helper (`:1652-1670`) are byte-identical and the section 5 SEARCH matches once at `53fb5cfd` (section 12). The tracker anchors of section 10 exist on main since that merge.
**Number:** BF-1030 is #1967's own number. Nothing new is allocated.
**Dependencies:** none. The slice may share the canonical gate with BF-1031 (section 8), but nothing in it depends on BF-1031.
**Estimated tests:** 1 test rewritten in place (`test_supervisor_parent_death_terminates_child`). 0 added, 0 removed. The file's collected count is unchanged.
**Scope:** tests only: one function in `tests/test_run_test_gate.py`. No production code, no config, no `pyproject.toml` change, no vessel restart.
**Line endings:** the working copy is CRLF (`git ls-files --eol`: `i/lf w/crlf`). The blocks below are LF, so match after normalising. All text is ASCII.

---

## 1. Problem

`test_supervisor_parent_death_terminates_child` (`tests/test_run_test_gate.py:1870-1919` at the base) checks that `scripts/_gate_process_supervisor.py` ends its command when the process named by `--parent-pid` dies. The base test starts a parent script, and that script starts the supervisor, so the test holds a handle on neither the supervisor nor the child. It gives the child 5 s to write its pid (`:1902-1905`) and the supervisor 5 s to end it (`:1909-1915`). On 2026-09-06 a loaded gate host lost that clock: `assert not True  +  where True = _process_exists(79584)` (contract section 14, the 09-06 failure text).

**History of the repair (all 2026-11-30, #1967):**
- **S1 rounds 1 to 3** (contract amendment record, its line 8). R1-1: under mutant S1-M3 the old harness leaked the child, reproduced. R2-1..4: the repair by pid files signalled by pid. R3-1..4: the repair by a stop file still held no handle. The first brake (`Design: suspect`, redesign) rebuilt the test around processes it owns: a watched process standing in for the parent, the supervisor started by the test itself, and `sup.wait(timeout=30) == 125` as the join.
- **S1 round 4** on the rebuilt test (`logs/architect/inputs/s1-review-round4.md`). R4-1 (P2, ordinary): any return of the supervisor set `joined = True`, so a supervisor that exits 125 without ending its child left the child running at test return with no note. Reproduced by execution with a mutant at `scripts/_gate_process_supervisor.py:218`. R4-2 and R4-3 (P3): wording. The second brake split the test off as slice S1b.
- **S1b round 1** on the repair of R4-1 (`logs/architect/inputs/s1b-review-round1.md`). S1b-R1-1 (P2, ordinary): a supervisor that returns 0 fails `assert exit_code == 125` before `outlived` is set, so the cleanup again took the return for a join. Reproduced by execution: `supervisor return=0 ... child_alive=True ... cleanup notes=[]`. S1b-R1-2 (P3, injected only): the docstring promised that the primary failure is never replaced, but building a note can raise.

Each round found a new path where inferring the child's state from how the supervisor ended was wrong. The body of the rebuilt test held across rounds 4 and S1b-1: owned `Popen` handles, the reap of the watched process, and `sup.wait(timeout=30) == 125`.

## 2. Solution

Keep the rebuilt body. Rewrite the cleanup so it never infers the child's state: after it has dealt with the processes it owns, it **looks** at the child once, whatever came before.

**The cleanup, step by step** (the `finally`; the brake's steps 1 to 6):
1. **Stop file.** Create `stop-child.txt`. The child polls it every 0.1 s and leaves when it exists. Guarded: `except Exception` records `the stop file could not be created: <fault>`.
2. **Watched process.** Kill it if it still runs, then reap it with `wait(timeout=10)`. Guarded: records `the watched process <pid> was not reaped: <fault>`.
3. **Supervisor** (only if it was started). Close its stdin, which is a no-op after a normal release; an unreleased supervisor reads EOF and refuses with 125 without a child (`:181-184`). Guarded: records `the supervisor's stdin could not be closed: <fault>`. Then `wait(10)`; on timeout `terminate()` and `wait(10)`; on timeout `kill()` and `wait(10)`. Guarded as one operation: records `the supervisor <pid> was not reaped: <fault>`. No variable records how it ended.
4. **Observe the child.** One guarded operation. If `liveness-child.txt` exists, read the pid, start a 10 s deadline, then poll `_process_exists(pid)` until it is false or the deadline has passed, sleeping 0.2 s between polls (the bound on a stalled probe: Accepted residuals, below). The last poll decides. If the pid is still alive at the deadline, record `survivor: child <pid> still exists 10 s after cleanup`. If there is no pid file, record `child never wrote its pid; not observable`, which only happens alongside a primary failure (the premise, or a supervisor that did not start). A fault records `the supervised child could not be observed: <fault>`. `_process_exists` only looks: on Windows it runs `Get-Process` (`:1652-1665`), on POSIX `os.kill(pid, 0)`, which sends no signal (`:1666-1670`).
5. **Report.** Each problem gets the prefix `BF-1030 cleanup: `. With a primary failure, each is attached to it with `add_note`. With none, `pytest.fail` reports them all, so a survivor or an unobserved child fails a passing run.
6. **Removed:** `outlived`, `joined`, `done_file` (the child no longer writes one) and the `os.name` branch. The stop file stays: it lets an orphaned child end by itself, for example after a Windows `TerminateProcess`. `process-pids.txt` is not written: the leak check (section 7) uses a probe on the child's pid file, and the two owned processes are reaped by `Popen.wait`, whose failure is already a note.

**The body** is v7b's (contract v7b, Section 2) with one change: `outlived` goes, and the last assertion is `assert not _process_exists(child_pid), ...`.

**Accepted residuals (recorded, not fixed):**
- On Windows a pid reused within the 10 s poll gives a false survivor note: a spurious note (on a passing run, a spurious failure), never a signal to another process. The body's own `assert not _process_exists(child_pid)` has had the same exposure since the base.
- The observation polls the child's pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight is not cut short. On Windows each probe is a PowerShell with no timeout (`tests/test_run_test_gate.py:1654-1664`), so a stalled probe holds the cleanup until it returns; pytest's 180 s timeout (`pyproject.toml:190`) is the outer bound. The same helper serves the body's last assertion and 13 call lines in the file; its missing timeout is a shared residual, tracked as a follow-up (section 15).
- The two-fault residual: a supervisor ended without joining its child (killed, or terminated on Windows) and a stop file that could not be created. The child lives for up to its own 120 s ceiling, and the test reports it.

**Heavier designs rejected:**
- Keep `joined` and patch the next branch (the in-hand repair, `s1b-repair-in-hand.diff`): it is the suspect choice, and it is not built.
- Signal the child by pid in the cleanup: it would reintroduce signalling a process the test does not own (rounds 2 and 3).
- A done file written by the child: it only exists when the child leaves through the stop file, so it cannot tell "ended by the supervisor" from "still running". Looking at the pid tells both apart.
- Widen the two 5 s windows of the base test (option R2): that is the next brake's fallback, not this slice.

**Linux CI (`.github/workflows/ci.yml:82`, `-n auto`), by reading, not run:**
- `_process_exists` takes its POSIX branch: `os.kill(pid, 0)`, `ProcessLookupError` reads as gone (`tests/test_run_test_gate.py:1666-1670`). `PermissionError` is not caught there: in the body it becomes the primary failure, in the cleanup's observation a `could not be observed` note.
- The supervisor starts the child in its own session (`scripts/_gate_process_supervisor.py:197-199`). On parent death it sends SIGTERM to the group, then SIGKILL after 5 s (`:30-45`), and `process.wait()` reaps the child (`:218-219`), so the body's assertion sees the pid gone.
- The watched process must be reaped: the supervisor's POSIX probe `os.kill(pid, 0)` (`:68-74`) is true for an unreaped zombie. The body and the cleanup both reap it.
- The cleanup's `terminate()` is a SIGTERM, which the supervisor answers by ending and joining its child (`:191-193`, `:208-211`). `kill()` does not join; the child, in its own session, then leaves through the stop file.
- A child orphaned by a supervisor that exited without a join is reparented and reaped by init on a GitHub runner. In a container whose PID 1 does not reap, a zombie would read as alive and give a survivor note. That path needs a mutant or a killed supervisor; the ordinary path is reaped by the supervisor.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On `53fb5cfd`, in this order: the test pair (section 5, one SEARCH/REPLACE); P-1 (`PROGRESS.md`) and P-2 (`DECISIONS.md`), section 10; then the ledger regeneration (section 10: `gen_ad_ledger.py`, `--check`, `tests/test_ad1184_ad_ledger.py`). Focused (section 6; command and expected counts unchanged). The mutation campaign (section 7) is already of record: the rows ran on v1, and S1b-M0 and S1b-C1 reran on the repair ("The revision on the existing candidate", below); the supervisor is unchanged at `53fb5cfd`, so the campaign is not repeated when the function is byte-equal to the REPLACE. No number is allocated. Commit: `BF-1030 S1b: the supervisor's parent-death test observes the child after cleanup (Refs #1967)`. |
| 2 | Orchestrator | One consolidated focused check on the frozen candidate. Diff Reviewer: the **full review of the new function text** (done, round S1b-2) and the **delta review** of the second revision (done, round S1b-3: READY, section 15). On the rebased candidate, a delta review of the tracker and ledger hunks only; the function text is not re-reviewed if it is byte-equal to the reviewed one. |
| 3 | Orchestrator | Gate (section 8), push, CI, merge. |

**Diff Reviewer: scope and properties to verify.** Scope: the new text of `test_supervisor_parent_death_terminates_child` only. The body findings of rounds 1 to 4 stand and are not re-litigated. Properties:
- (a) There is no path, ordinary or injected, where the test returns without either seeing the child gone after cleanup or attaching a note about it (`survivor`, `child never wrote its pid; not observable`, or `could not be observed`). A run that ends with no observation and no note is the defect. An interruption (`KeyboardInterrupt`) propagating out of the cleanup is the documented exception.
- (b) The docstring claims nothing the code does not do. In particular: each cleanup operation catches `Exception` and records a note; building a note can still raise; an interruption propagates; a survivor is reported, not prevented; the residual is the two-fault case.
- (c) Nothing in the function decides the child's state from the supervisor's exit path or exit code: no `joined`, `outlived`, `done_file` or `os.name` branch.
- (d) The function signals only processes it holds a `Popen` for (the watched process and the supervisor). The observation never sends a signal.
- (e) Every cleanup operation sits in its own `try`/`except Exception` and records a note. No `except BaseException` in the cleanup. The body's `except BaseException` re-raises.
- (f) On Linux, by reading: the POSIX branches of `_process_exists` and of the supervisor (section 2) give the same verdicts as on Windows on the ordinary path.

The consumers that must accept the change: pytest 9.0.3 (collection, and rendering of `add_note` notes), the canonical gate's workers (`addopts = "-n 16 --dist=loadfile"`, `pyproject.toml:196`; the wrapper runs 12), and Linux CI (`.github/workflows/ci.yml:82`).

**The revision on the existing candidate.** The candidate (tree `3c0d0084e7813c924674792239c871567d00dca8`) already holds v1's REPLACE, so the section 5 SEARCH no longer matches there; the SEARCH is unchanged and still serves a build from the base. On the candidate the Builder makes only the two edits that turn v1's function into this REPLACE: the `deadline = time.monotonic() + 10` line moves above the first `alive = _process_exists(observed_pid)`, and the docstring's `for at most 10 s` line becomes the three lines of section 5. Then the focused command (section 6) and, of the mutation rows, only S1b-M0 and S1b-C1 rerun (only the observation's timing moved). The other rows' results stand.

**Delta review (done 2026-11-30, round S1b-3: READY, section 15).** Against tree `3c0d0084e7813c924674792239c871567d00dca8`. Properties to verify:
- (a) the diff touches only the swapped deadline line and the docstring sentence;
- (b) every bound stated in the docstring and in this prompt holds on every path, a stalled probe included;
- (c) S1b-C1 and the passing path still behave as their rows say.

**Next brake, already decided (second brake answer, 2026-11-30):** if the delta review returns a P2 or worse with ordinary reach in the cleanup's own logic, S1b goes straight to **R2** without another Architect call. Anything traced to `_process_exists` is a residual for the follow-up item (section 15) and does not trip the brake. R2: change only the two 5 s windows of the test as it is at main, and whatever the parent script's wait needs to match; one delta review. If R2 is blocked too, the fallback is R3.

## 4. Builder: may and may not

**May:**
- adjust the wording of a comment or of the docstring, keeping every fact the docstring contract lists (section 2, property (b)).

**May not:**
- change anything outside this function and the section 10 tracker files (P-1, P-2 and the regenerated ledger pair): `_process_exists`, any other test, `scripts/_gate_process_supervisor.py`, `scripts/run_test_gate.py`, `pyproject.toml`, anything under `src/probos`;
- add `joined`, `outlived`, a done file, an `os.name` branch, or any decision based on the supervisor's exit code inside the cleanup;
- send a signal to the child's pid, or call `taskkill` or `os.kill` on it;
- widen or narrow any window (60 s, 10 s, 30 s, the cleanup's 10 s waits, the 10 s observation, the 0.2 s poll), add a retry, a skip or a mark;
- add an import, or write `process-pids.txt`;
- commit the probe, a mutant or a `.mutbak` file.

A SEARCH that does not match once is a hard stop: report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: the supervisor's parent-death test (`tests/test_run_test_gate.py`)

One pair replaces the whole function. The SEARCH is the base function (`tests/test_run_test_gate.py:1870-1919`) verbatim; the REPLACE is the final text.

SEARCH:
```
def test_supervisor_parent_death_terminates_child(tmp_path: Path) -> None:
    pid_file = tmp_path / "liveness-child.txt"
    supervisor_pid_file = tmp_path / "supervisor-pid.txt"
    child_code = (
        "from pathlib import Path; import os,time; "
        f"Path({str(pid_file)!r}).write_text(str(os.getpid())); "
        "time.sleep(60)"
    )
    supervisor = REPO_ROOT / "scripts" / "_gate_process_supervisor.py"
    parent_code = (
        "from pathlib import Path\n"
        "import os, subprocess, sys, time\n"
        "process = subprocess.Popen(\n"
        "    [sys.executable, "
        f"{str(supervisor)!r}, '--parent-pid', str(os.getpid()), '--', "
        f"sys.executable, '-c', {child_code!r}],\n"
        "    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, "
        "stderr=subprocess.DEVNULL,\n"
        ")\n"
        f"Path({str(supervisor_pid_file)!r}).write_text(str(process.pid))\n"
        "process.stdin.write(b'G')\n"
        "process.stdin.close()\n"
        f"target = Path({str(pid_file)!r})\n"
        "for _ in range(100):\n"
        "    if target.exists():\n"
        "        break\n"
        "    time.sleep(0.05)\n"
        "os._exit(0)\n"
    )
    parent = subprocess.Popen([sys.executable, "-c", parent_code])
    try:
        parent.wait(timeout=10)
        deadline = time.monotonic() + 5
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.exists(), "the supervised child never started"
        child_pid = int(pid_file.read_text())
        supervisor_pid = int(supervisor_pid_file.read_text())

        deadline = time.monotonic() + 5
        while (
            _process_exists(child_pid) or _process_exists(supervisor_pid)
        ) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not _process_exists(child_pid)
        assert not _process_exists(supervisor_pid)
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait()
```
REPLACE:
```
def test_supervisor_parent_death_terminates_child(tmp_path: Path) -> None:
    """The supervisor ends its command when the process it watches dies, and returns only after joining it.

    BF-1030 (#1967). The old test started a parent script that started the supervisor, so it held a handle on neither
    the supervisor nor the child. It gave the child 5 s to start and the supervisor 5 s to notice, and lost that clock
    on a loaded host (2026-09-06: the child still existed). Here the test starts the supervisor itself and gives it the
    pid of a watched process it also owns, which stands in for the parent. Once the child has written its pid, the test
    kills and reaps the watched process (on POSIX an unreaped zombie still passes the supervisor's ``os.kill(pid, 0)``
    probe), requires ``sup.wait(timeout=30) == 125``, and then requires the child to be gone. 125 is the parent-death
    path, which ends the child and waits for it before it returns (``scripts/_gate_process_supervisor.py:217-220``).
    The refusals that also return 125 (``:169-184``) start no child, so the pid-file premise fails before them.

    Modelling: the watched process is not the supervisor's OS parent; this test is. The supervisor never uses its OS
    parentage. It detects the death only through ``_parent_is_alive(parent_pid)`` (``:217``, a pid probe at
    ``:48-74``), and it reads stdin once, for the ``G`` release (``:181-184``). The wrapper passes its own pid as
    ``--parent-pid`` (``scripts/run_test_gate.py:985``).

    Cleanup. The ``finally`` creates a stop file that the child polls every 0.1 s, kills and reaps the watched
    process, closes the supervisor's stdin and gives the supervisor 10 s to return, then terminates it and waits 10 s,
    then kills it and waits 10 s. Then it looks at the child, whatever happened before: it reads the child's pid file
    and polls that pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight
    is not cut short. On Windows each probe is a PowerShell with no timeout, so a stalled probe holds the cleanup until
    it returns; pytest's 180 s timeout is the outer bound. The poll only looks; it never sends a signal. Each of these
    operations catches ``Exception`` and records a note. Building a note can itself still raise, and an interruption
    such as ``KeyboardInterrupt`` propagates and ends the cleanup. The notes are attached to the test's own failure, or
    fail the test when there is none. A child still alive after the poll is reported as a survivor, not prevented. On
    an unmodified supervisor that takes two faults: a supervisor ended without joining its child (killed, or
    terminated on Windows) and a stop file that could not be created. The child then lives for up to its own 120 s
    ceiling, and the test reports it.
    """
    pid_file = tmp_path / "liveness-child.txt"
    stop_file = tmp_path / "stop-child.txt"
    child_code = (
        "import os, time\n"
        "from pathlib import Path\n"
        f"pid_file = Path({str(pid_file)!r})\n"
        "staging = pid_file.with_name(pid_file.name + '.tmp')\n"
        "staging.write_text(str(os.getpid()))\n"
        "os.replace(staging, pid_file)\n"
        f"stop = Path({str(stop_file)!r})\n"
        "end = time.monotonic() + 120\n"
        "while not stop.exists() and time.monotonic() < end:\n"
        "    time.sleep(0.1)\n"
    )
    supervisor = REPO_ROOT / "scripts" / "_gate_process_supervisor.py"
    watched = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    sup: subprocess.Popen[bytes] | None = None
    primary: BaseException | None = None
    try:
        sup = subprocess.Popen(
            [
                sys.executable,
                str(supervisor),
                "--parent-pid",
                str(watched.pid),
                "--",
                sys.executable,
                "-c",
                child_code,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        assert sup.stdin is not None
        sup.stdin.write(b"G")
        sup.stdin.close()
        deadline = time.monotonic() + 60
        while not pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.exists(), "premise: the supervised child never wrote its pid file within 60 s"
        child_pid = int(pid_file.read_text())

        watched.kill()
        watched.wait(timeout=10)
        try:
            exit_code: int | None = sup.wait(timeout=30)
        except subprocess.TimeoutExpired:
            exit_code = None
        assert exit_code == 125, (
            f"the supervisor {sup.pid} did not end and join its child {child_pid} within 30 s of the watched "
            f"process's death (wait returned {exit_code!r}; None is a timeout)"
        )
        assert not _process_exists(child_pid), (
            f"the supervised child {child_pid} still exists after the supervisor returned 125"
        )
    except BaseException as error:
        primary = error
        raise
    finally:
        problems: list[str] = []
        try:
            stop_file.write_text("")
        except Exception as fault:
            problems.append(f"the stop file could not be created: {fault!r}")
        try:
            if watched.poll() is None:
                watched.kill()
            watched.wait(timeout=10)
        except Exception as fault:
            problems.append(f"the watched process {watched.pid} was not reaped: {fault!r}")
        if sup is not None:
            try:
                if sup.stdin is not None:
                    sup.stdin.close()  # an unreleased supervisor reads EOF and refuses (125) without a child
            except Exception as fault:
                problems.append(f"the supervisor's stdin could not be closed: {fault!r}")
            try:
                try:
                    sup.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    sup.terminate()
                    try:
                        sup.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        sup.kill()
                        sup.wait(timeout=10)
            except Exception as fault:
                problems.append(f"the supervisor {sup.pid} was not reaped: {fault!r}")
        # Look, do not infer: whatever path ended the supervisor, the child's own pid says whether it is gone.
        try:
            if pid_file.exists():
                observed_pid = int(pid_file.read_text())
                deadline = time.monotonic() + 10
                alive = _process_exists(observed_pid)
                while alive and time.monotonic() < deadline:
                    time.sleep(0.2)
                    alive = _process_exists(observed_pid)
                if alive:
                    problems.append(f"survivor: child {observed_pid} still exists 10 s after cleanup")
            else:
                problems.append("child never wrote its pid; not observable")
        except Exception as fault:
            problems.append(f"the supervised child could not be observed: {fault!r}")
        if problems:
            if primary is not None:
                for problem in problems:
                    primary.add_note(f"BF-1030 cleanup: {problem}")
            else:
                pytest.fail("BF-1030 cleanup: " + "; ".join(problems))
```

**Design notes:**
- **The timeout is the assertion.** `subprocess.TimeoutExpired` from `sup.wait(timeout=30)` sets `exit_code = None`, so a supervisor that never returns fails at `assert exit_code == 125`, whose message names the child's pid, with no exception chain in front of it.
- **Bounds.** The body waits at most 60 s for the pid file, 10 s for the watched reap and 30 s for the supervisor. The cleanup waits 10 s for the watched reap, up to 3 x 10 s for the supervisor, and about 10 s for the observation: its deadline starts before the first probe and is checked between probes, so a probe in flight is not cut short. On Windows each probe is a PowerShell with no timeout (`tests/test_run_test_gate.py:1654-1664`), so a stalled probe holds the cleanup until it returns; pytest's 180 s timeout (`pyproject.toml:190`) is the outer bound. The body's `assert not _process_exists(child_pid)` has the same exposure (shared helper; follow-up in section 15).
- **The primary-error pattern** is the wrapper's own: `scripts/run_test_gate.py:644` (`active_error: BaseException | None = None`), `:671` (`active_error = exc`), `:689-690` (`active_error.add_note(message)`). `add_note` needs Python 3.11+; `pyproject.toml:9` requires 3.12, and pytest 9.0.3 renders notes.
- **The child's pid file is written whole** (staging file and `os.replace`), so once it exists it is complete. The test reads it for the assertion, the messages and the observation, never to signal.
- **No new import.** The function uses `subprocess`, `sys`, `time`, `pytest`, `Path` and `REPO_ROOT`, all at `tests/test_run_test_gate.py:11-20`. It no longer uses `os` itself (the child's code does, inside its string).
- **`sup.stdin.close()` twice** is safe: closing a closed file object is a no-op.

## 6. Tests (named)

| Test | Property |
|---|---|
| `tests/test_run_test_gate.py::test_supervisor_parent_death_terminates_child` (rewritten) | When the watched process dies, the supervisor returns 125 within 30 s and its child is gone. Whatever the supervisor did, the test returns only after it has seen the child gone or attached a note saying it could not (section 3, property (a)). |

**Focused command** (Builder, after section 5; orchestrator, on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_run_test_gate.py::test_supervisor_parent_death_terminates_child" -q -n 0 -p no:randomly
```
Expected: `1 passed`. Run it three times; all three pass. Report the durations (a few seconds each on Windows: each `_process_exists` call starts a PowerShell).

Collection check: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_run_test_gate.py --collect-only -q -n 0` reports the same count before and after the edit (the Builder records both numbers).

## 7. Mutation rows

Not executed by the Architect (drafting call). These rows are the Builder's targeted campaign (Testing Standards: baseline first, single-line anchors, in place with `.mutbak`, restore after each row, `git diff --stat scripts/ tests/` shows only the section 5 change at the end). One campaign of record: if the Builder runs it on the exact committed files, the orchestrator does not repeat it; the Builder records each mutated file's sha256 before the campaign.

**Leak-check method: the probe.** "Gone at return" is measured by the orchestrator's scratch pytest plugin, `leak-probe-plugin.py` (its copy is `logs/architect/inputs/leak-probe-plugin.py`, gitignored; it is not part of the build and is never committed). After the test function, its `finally` included, has returned, it reads the child's pid from `liveness-child.txt` in the test's `tmp_path` and writes to `$PROBE_LOG` whether the child was alive at return and how long after the return it was gone (it watches up to 10 s). Its `done file present` field means nothing after this rewrite; ignore it. Run (PowerShell), with the file copied under an importable name to a scratch directory outside the repository:
```
$env:PYTHONPATH = "<scratch>"; $env:PROBE_LOG = "<scratch>\probe.log"
d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_run_test_gate.py::test_supervisor_parent_death_terminates_child" -q -n 0 -p no:randomly -p bf1030_leak_probe
```
(`<scratch>\bf1030_leak_probe.py` is the copy.) The orchestrator gives the Builder the scratch path in its brief. If the Builder has none, it runs the rows without `-p bf1030_leak_probe`, reports the pytest results and notes, and the orchestrator runs the probe column on the same mutants.

The test's two owned processes need no external check: they are reaped by `Popen.wait`, and a failed reap is a `was not reaped` note.

| Row | Mutant (one edit each, then restore) | Expected |
|---|---|---|
| S1b-M0 (baseline) | none | Passes. Probe: `alive at test return = False`. |
| S1b-M1 (was S1-M3) | `_parent_is_alive` (`scripts/_gate_process_supervisor.py:48`) returns `True`: insert `    return True` as the first line of its body (before `:49`). | Killed at `assert exit_code == 125` after 30 s (`wait returned None`); the message names the child's pid. The cleanup's stop file ends the child, the supervisor sees its command exit and returns within its 10 s. No `BF-1030 cleanup:` note. Probe: `alive at test return = False`. |
| S1b-M2 (was S1-M4) | `_terminate_child_tree` (`:16`) returns at its first line: insert `    return` before `:17`. | Killed at the same assertion: the parent-death path waits on a child it never ended. The stop file ends the child, `process.wait()` returns and the supervisor returns 125 within the cleanup's 10 s. No note. Probe: `alive at test return = False`. |
| S1b-M3 (R4-1) | The parent-death branch ends the supervisor without ending its child: `:218` `                _terminate_child_tree(process)` becomes `                os._exit(125)` (`os` is imported at `:6`; `os._exit` skips the `finally` at `:222-225`). | Killed at `assert not _process_exists(child_pid)`: the supervisor returned 125 and the child still runs. The cleanup's stop file ends it and the observation sees it gone. No note. Probe: `alive at test return = False`. |
| S1b-M4 (S1b-R1-1) | `:218` becomes `                os._exit(0)`. | Killed at `assert exit_code == 125` (`wait returned 0`). The stop file ends the child and the observation sees it gone. No note. Probe: `alive at test return = False`. |
| S1b-C1 (survivor control) | S1b-M3, and in the test's cleanup `stop_file.write_text("")` becomes `pass`. | Fails at the same assertion as S1b-M3, with exactly one note: `BF-1030 cleanup: survivor: child <pid> still exists 10 s after cleanup`. No `was not reaped` note, so both owned processes were reaped. Probe: `alive at test return = True`, and not gone within the probe's 10 s. The child ends by itself within 120 s of its start: `Get-Process -Id <pid> -ErrorAction SilentlyContinue` returns nothing two minutes after the run. By reading, the same holds on POSIX (the supervisor exited without a group kill). The older control built on S1b-M1 instead reports a survivor only on Windows: on POSIX the cleanup's SIGTERM makes the supervisor join its child. |
| S1b-C2 (the observation is what makes the child gone) | S1b-M3, and the test's observation step is deleted: from the `# Look, do not infer` comment through its `except Exception as fault:` clause and the `problems.append(...)` under it. | Fails at the same assertion as S1b-M3, with no note. Probe: `alive at test return = True`, gone well under a second after the return (the stop file was written, but nothing waited for the child). This is the round-4 R4-1 defect, reproduced. If the probe reports `False`, run the row twice more: one `True` is enough. Three `False` results go to the Architect as evidence, not as a build fault. |
| S1b-F1 (fault, not mutant: the unobservable note) | In the test's `child_code`, `"os.replace(staging, pid_file)\n"` becomes `"pass\n"`. | Fails at the premise after 60 s (`premise: the supervised child never wrote its pid file within 60 s`) with the note `BF-1030 cleanup: child never wrote its pid; not observable`. The child leaves through the stop file. Probe: `no pid file at test return`. |

Runtimes: S1b-M1 and S1b-M2 about 31 to 35 s; S1b-M3, S1b-M4 and S1b-C2 a few seconds; S1b-C1 about 15 s plus about 10 s; S1b-F1 about 60 s.

## 8. Gate and completion

- **Gate.** S1b may share the canonical gate with BF-1031 (one batch, two issues, within the limit of three). Nothing in S1b depends on BF-1031, and nothing in BF-1031 depends on S1b. Condition: S1b's review has converged before the batch tree is frozen. If it has not, the gate is not held for S1b: S1b gets its own receipted gate later, `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1030-s1b --receipt logs/gates/bf-1030-s1b.receipt.json`, at the default 12 workers. Either way, accept the gate only with exit 0, `failed_nodeids == []` and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}` (once the BF-1030 batch has merged and those fields exist).
- **#1967.** It stays open until S1b lands, with an unchecked line `S1b: supervisor parent-death test (R1 rescope)`. AD-1391 (#1968) can start, but cannot be marked complete until #1967 closes (contract section 9).

## 9. What this does NOT change

- `scripts/_gate_process_supervisor.py`, `scripts/run_test_gate.py`, anything under `src/probos`, `config/`, `pyproject.toml`. No vessel restart.
- `_process_exists` (`tests/test_run_test_gate.py:1652-1670`). Six other tests use it (`:1703-1707`, `:1852-1856`, `:2011-2017`, `:2077-2081`). Its Windows branch reads a PowerShell that runs but fails as "gone" (`returncode == 0` is the only "exists"); that is shared behaviour and out of scope (section 13, blind spot 3).
- Every other test in the file, including `test_supervisor_posix_signal_terminates_command_and_descendant` (`:2032`).
- The two 5 s windows of the base are replaced by this rewrite, not widened (widening is option R2 of the next brake).

## 10. Tracking

The BF-1030 entries exist on main since #1983 (`53fb5cfd`). Two pairs, applied by the Builder after the section 5 pair and in this order. Each SEARCH occurs exactly once in its file at `53fb5cfd` (section 12). Both files are CRLF in the working copy (`i/lf w/crlf`); the blocks are LF, so match after normalising. All text is ASCII.

**P-1** (`PROGRESS.md`, the BF-1030 entry, its "Deterministic (S1)" list)

SEARCH:
```
  - The lowered-run test lowers 30 s to 20 s instead of 5 s to 2 s.
```
REPLACE:
```
  - The lowered-run test lowers 30 s to 20 s instead of 5 s to 2 s.
  - The supervisor's parent-death test (S1b) starts the supervisor itself, cleans up only processes it holds and, after cleanup, looks at the child's pid instead of inferring its state: a survivor is reported, not prevented. The Windows liveness probe has no timeout (a shared residual, recorded).
```

**P-2** (`DECISIONS.md`, the BF-1030 entry, after its last bullet)

SEARCH:
```
- *Failure texts* travel in the controller's `<stem>.failures.jsonl`, not in the manifest, which keeps three fields that AD-1391 reads by name.
```
REPLACE:
```
- *Failure texts* travel in the controller's `<stem>.failures.jsonl`, not in the manifest, which keeps three fields that AD-1391 reads by name.
- *S1b, observe, do not infer.* The supervisor's parent-death test was split off as slice S1b at S1's second brake (`Design: holds`). At the S1b brake, R1: after cleanup the test looks at the child's pid, because each review round had found another path where reading the child's state from how the supervisor ended was wrong. The bound on that observation got a one-step repair, not R2: its unbounded part is the shared Windows probe's missing timeout, which R2 would call the same way. R2 (widen the base test's two 5 s windows) stays the decided fallback.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, not hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` (exit 0), then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: only the report's `PROGRESS.md:<line>` references that P-1's added line shifts (the report cites no `DECISIONS.md` line) and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none. #1967's S1b checklist line: orchestrator, under section 8.

## 11. Acceptance criteria

1. On `53fb5cfd`, the Builder applied the test pair, then P-1, then P-2, then regenerated the ledger (section 10). Each SEARCH matched once. The function equals the REPLACE text, byte-equal to the reviewed function (`tests/test_run_test_gate.py:1870-2009` in blob `fd5ed85e7d6e`); a wording change to a comment or the docstring is allowed by section 4 but then needs a delta review of the function. `gen_ad_ledger.py --check` exits 0, `tests/test_ad1184_ad_ledger.py` passes, and the ledger pair moved only as section 10 says. No number was allocated.
2. The focused command passes three times serially, and the collected count of `tests/test_run_test_gate.py` is unchanged.
3. S1b-M1 to S1b-M4 are killed, each with no `BF-1030 cleanup:` note and the probe showing the child gone at test return. S1b-C1 reports exactly the survivor note and the probe shows the child alive at return. S1b-C2 shows the child alive at return with no note. S1b-F1 carries the `not observable` note.
4. The function contains none of `joined`, `outlived`, `done_file`, `done-child`, `os.name` or `process-pids` (Grep over the function's line range).
5. No file outside `tests/test_run_test_gate.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` changes, and no `.mutbak` or probe file is left in the worktree.
6. The Diff Reviewer's properties (a) to (f) hold, then the delta review's (a) to (c) (section 3), or the next-brake rule (section 3) is applied.
7. The gate meets section 8.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Verified Against Codebase (2026-11-30, at `528a7064`; this worktree's HEAD `8fb9dd2e` has no change to the two files. Third revision: re-verified at `53fb5cfd`, rows marked "(at 53fb5cfd)")

| Claim | Command | Hit |
|---|---|---|
| this worktree is the new base (at 53fb5cfd) | `git rev-parse HEAD` | `53fb5cfd68514e87c90a8b603abb086890e17078` |
| the test pair's SEARCH is untouched by #1983 (at 53fb5cfd) | `git diff --stat 528a7064 53fb5cfd -- tests/test_run_test_gate.py scripts/_gate_process_supervisor.py PROGRESS.md DECISIONS.md` | `DECISIONS.md 9 +`, `PROGRESS.md 7 +`, `tests/test_run_test_gate.py 160 ++--`; the supervisor is absent (unchanged) |
| #1983's test hunks are elsewhere (S2b) (at 53fb5cfd) | `git diff -U0 528a7064 53fb5cfd -- tests/test_run_test_gate.py \| grep -n "^@@"` | four hunks: `-3520,3`, `-3527,2`, `-3532,0`, `-3534`; none below line 3520, so `:1652-1670` and `:1870-1919` are byte-identical |
| the SEARCH's first line occurs once (at 53fb5cfd) | Grep `def test_supervisor_parent_death_terminates_child\|^def _process_exists\|liveness-child` in `tests/test_run_test_gate.py` | `1652: def _process_exists(...)`, `1870: def test_supervisor_parent_death_terminates_child(...)`, `1871: pid_file = tmp_path / "liveness-child.txt"`, one each |
| P-1's SEARCH occurs once (at 53fb5cfd) | Grep (count) `The lowered-run test lowers 30 s to 20 s instead of 5 s to 2 s\.` in `PROGRESS.md` | `PROGRESS.md:1` (line 6, inside the BF-1030 entry at line 3) |
| P-2's SEARCH occurs once (at 53fb5cfd) | Grep (count) ``travel in the controller's `<stem>\.failures\.jsonl`, not in the manifest, which keeps three fields that AD-1391 reads by name\.`` in `DECISIONS.md` | `DECISIONS.md:1` (line 20, the last bullet of the BF-1030 entry whose heading is line 13; line 22 starts BF-1009) |
| tracker line endings (at 53fb5cfd) | `git ls-files --eol PROGRESS.md DECISIONS.md tests/test_run_test_gate.py` | `i/lf w/crlf` for all three |
| the ledger pair and its check (at 53fb5cfd) | read `scripts/gen_ad_ledger.py:24-32, 72-73` | `_OUTPUT = ... "open-ads-report.md"`, `_SNAPSHOT = ... "ad-ledger-snapshot.json"`; `--check` is what `tests/test_ad1184_ad_ledger.py` runs |
| the report cites PROGRESS lines, not DECISIONS lines (at 53fb5cfd) | Grep `DECISIONS\.md:\d+\|PROGRESS\.md:\d+` in `docs/development/open-ads-report.md` | `312: PROGRESS.md:1901`, `313: PROGRESS.md:1907`; no `DECISIONS.md:` hit |
| the reviewed function's blob (at 53fb5cfd) | `git show fd5ed85e7d6e \| grep -n "def test_supervisor_parent_death_terminates_child\|deadline = time.monotonic() + 10\|^def test_supervisor_posix"`; then `^def ` lines | `1870: def test_supervisor_parent_death_terminates_child`, `1993: deadline = time.monotonic() + 10`, next `def` at `2012`: the function is `:1870-2009`, 140 lines, the REPLACE's length |
| S1's split brake was `Design: holds` (at 53fb5cfd) | Grep `second brake` in `prompts/bf-1030-flaky-tests-and-flake-record.md` | `8: second brake (2026-11-30, \`Design: holds\`, split, #1967)` |
| base and worktree identical for the two files | `git diff --stat 528a7064 HEAD -- tests/test_run_test_gate.py scripts/_gate_process_supervisor.py` | no output |
| main is `528a7064` | `git log -3 --format="%h %s" origin/main` | `528a7064 Merge pull request #1971 ...` |
| the base function, verbatim | read `tests/test_run_test_gate.py:1870-1919` | `1870: def test_supervisor_parent_death_terminates_child(tmp_path: Path) -> None:` ... `1919:             parent.wait()` |
| `_process_exists` | read `tests/test_run_test_gate.py:1652-1670` | `1653: if os.name == "nt":`; `1660` `Get-Process -Id ...`; `1665: return completed.returncode == 0`; `1667: os.kill(process_id, 0)`; `1668: except ProcessLookupError:` |
| its other users | Grep `_process_exists\(` in `tests/` | `1703`, `1706`, `1707`, `1852`, `1856`, `1911`, `1914`, `1915`, `2011`, `2017`, `2077`, `2080`, `2081` |
| imports the function uses | Grep `^import|^from|^REPO_ROOT` in the test file | `11: import subprocess`, `12: import sys`, `13: import time`, `14: from pathlib import Path`, `17: import pytest`, `20: REPO_ROOT = ...` |
| supervisor: `_terminate_child_tree` | read `scripts/_gate_process_supervisor.py:16-45` | `17-23` Windows `taskkill /PID ... /T /F`; `30-45` POSIX `killpg` SIGTERM, 5 s, SIGKILL |
| supervisor: `_parent_is_alive` | read `:48-74` | `48: def _parent_is_alive(process_id: int) -> bool:`; `61-65` OpenProcess / WaitForSingleObject; `69: os.kill(process_id, 0)` |
| supervisor: refusals, release, handler, child, branches | read `:165-225` | `169-184` refusals return 125 before any child; `181-182` the one stdin read; `191-193` SIGINT/SIGTERM handlers on POSIX; `198-199` `start_new_session`; `208-211` signal path joins; `217-220` parent death: `_terminate_child_tree`, `process.wait()`, `return 125`; `222-225` the `finally` |
| `os` imported in the supervisor | read `:6` | `6: import os` |
| the wrapper passes `--parent-pid` | Grep `parent-pid|_gate_process_supervisor` in `scripts/run_test_gate.py` | `580`, `591`, `973`, `985`, `1809` |
| the wrapper's primary-error pattern | Grep `add_note|active_error` in `scripts/run_test_gate.py` | `644`, `671`, `689`, `690: active_error.add_note(message)` |
| the direct-spawn sibling test | Grep `def test_supervisor_posix_signal_terminates_command_and_descendant` | `tests/test_run_test_gate.py:2032` |
| Python and pytest | `pyproject.toml:9`; `d:/ProbOS/.venv/Scripts/pytest.exe --version` | `requires-python = ">=3.12"`; `pytest 9.0.3` |
| worker addopts | Grep `addopts` in `pyproject.toml` | `196: addopts = "-n 16 --dist=loadfile"` |
| Linux CI runs the suite | Grep `pytest|runs-on` in `.github/workflows` | `ci.yml:17 runs-on: ubuntu-latest`; `ci.yml:82 uv run python -m pytest tests/ -n auto ...` |
| line endings | `git ls-files --eol tests/test_run_test_gate.py` | `i/lf w/crlf` |
| the contract's stub names this file | read the contract's Section 2 (`prompts/bf-1030-flaky-tests-and-flake-record.md:272-274`) | `... its own prompt (prompts/bf-1030-s1b-supervisor-parent-death-test.md ...)` |
| the 2026-09-06 failure | the contract, section 14 (`:3155`) | `14: assert not True  +  where True = _process_exists(79584)` |
| the probe's behaviour | read `logs/architect/inputs/leak-probe-plugin.py:34-54` | `hookwrapper` on `pytest_runtest_call`; reads `liveness-child.txt`; writes `alive at test return = ...` to `PROBE_LOG` |
| the probe is outside the build | `git status --short --ignored logs/architect/inputs` | `!! logs/architect/` |
| pytest's outer timeout (added 2026-11-30, revision) | Grep `timeout` in `pyproject.toml` | `190: timeout = 180` |
| the helper's PowerShell has no timeout (added 2026-11-30, revision) | `git show 3c0d0084e7813c924674792239c871567d00dca8:tests/test_run_test_gate.py`, grep `_process_exists\(\|powershell\|timeout=`; read `:1652-1670` at the base | `1652: def _process_exists(...)`, `1656: "powershell.exe",`; the `subprocess.run(...)` at `:1654-1664` has no `timeout=` (the review's `:1654-1664`); the function's own `timeout=` hits are `1942`, `1944`, `1966`, `1977`, `1981`, `1984`, none in the helper |
| the candidate's observation lines (added 2026-11-30, revision) | the same `git show ... \| grep -n` | `1991: alive = _process_exists(observed_pid)` (first probe, before the deadline in v1), `1995` (the loop's probe) |

## 13. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The BF-1030 batch contract edits nothing in this function | Grep `_process_exists\|parent_death\|def test_supervisor` in `prompts/bf-1030-flaky-tests-and-flake-record.md` | `:34`, `:105`, `:274`, `:2978`, `:3155`: problem text, the census row, the stub, the tests row, the verified row. No SEARCH/REPLACE. | yes |
| No other test reads this test's files | Grep `liveness-child\|stop-child\|done-child\|process-pids` in `tests/test_run_test_gate.py` | `1871` only (this function) | yes |
| The supervisor never uses its OS parentage, and reads stdin once | Grep `getppid\|stdin\|os\.read\(` in `scripts/_gate_process_supervisor.py` | `181`, `182` (the release read), `202` (`stdin=subprocess.DEVNULL` for the child) | yes |
| The new function needs no import | the names it uses against the import block (section 12) | all present at `:11-20` | yes |
| The helper's exposure is shared, not this cleanup's (added 2026-11-30, revision) | the orchestrator ran `rg -c "_process_exists\("` on `tests/test_run_test_gate.py` at main and at the candidate; the Architect's own `git show 3c0d0084...:tests/test_run_test_gate.py \| grep -n "_process_exists("` | 14 lines in each: 1 definition (`:1652`) and 13 call lines (candidate `:1703`, `:1706`, `:1707`, `:1852`, `:1856`, `:1951`, `:1991`, `:1995`, `:2099`, `:2105`, `:2165`, `:2168`, `:2169`; `:1703` and `:2165` hold two calls each). Every call runs the same untimed PowerShell on Windows, the version at main included, so R2 has the same exposure | yes |

## 14. Prior Art and Blind Spots

- **Internal.** The primary-error and `add_note` pattern is the wrapper's (`scripts/run_test_gate.py:644-690`), adopted unchanged. The direct-spawn shape is `test_supervisor_posix_signal_terminates_command_and_descendant` (`:2032`). "Observe, do not infer" is the repository's standing preference for empirical evidence over inference (architect standing orders: counting live markers found more defects than reading).
- **External.** Skipped: this is ProbOS-specific test plumbing for one supervisor script, with no outside analogue that would change the design. No overdue entry of `docs/research/reference-projects.md` applies (date used: 2026-11-30).
- **Blind spots.**
  1. Windows pid reuse within the 10 s poll: a spurious survivor note, never a signal. Accepted (section 2).
  2. The observation polls that pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight is not cut short. On Windows each probe is a PowerShell with no timeout, so a stalled probe holds the cleanup until it returns; pytest's 180 s timeout is the outer bound. Accepted here; the helper's missing timeout is the follow-up item in section 15.
  3. `_process_exists` reads a PowerShell that starts but fails as "gone". Shared by six other tests; out of scope. A missing `powershell.exe` raises instead, which the body reports as its failure and the cleanup as a `could not be observed` note.
  4. A POSIX `PermissionError` from `os.kill(pid, 0)` (a reused pid owned by another user) is not caught by `_process_exists`: the body reports it, the cleanup notes it.
  5. A container whose PID 1 does not reap orphans would show a zombie as a survivor, only on paths where the supervisor exited without a join (section 2, Linux).

## 15. Review history (append-only)

- **S1b round 2, full review of v1 (2026-11-30, 07:43Z to 08:01Z; `logs/architect/inputs/s1b-review-round2.md`, gitignored).** S1b-R2-1 (P2, ordinary, verified by execution): the observation's "at most 10 s" did not hold. The first `_process_exists` ran before the deadline was set (candidate `:1991` before `:1992`), and the Windows helper's PowerShell has no timeout (`:1654-1664`), so a probe can run past the deadline (`PASSING_OBSERVATION_BOUND elapsed_s=11.219`, `OBSERVATION_BOUND elapsed_s=19.110` with 6 s queries). The reviewer proposed R2. The P3 carried forward is S1b-R1-2 (building a note can raise), unchanged and already in the docstring. The review confirmed M0, M4, C1 and C2 against their rows.
- **Second brake decision (2026-11-30; `logs/architect/inputs/s1b-brake2-answer.md`, gitignored; recorded on #1967, comment 7272606377).** `Design: holds.` A one-step repair of R1, not R2. The brake's trigger was a P2 in this cleanup. The cleanup's own parts were the first probe outside the deadline and a promised bound it could not keep, and both are one-line fixes. The unbounded part comes from the shared helper, which R2 calls in the same way (in its 5 s loop and its two final asserts), so R2 would bound nothing. Repair: the deadline moves above the first probe, and the bound reads the same in the docstring, section 2, the Bounds note and blind spot 2. Only S1b-M0 and S1b-C1 rerun. The next review is a delta review (section 3) under the next-brake rule there.
- **Follow-up (not filed here).** The helper's missing `timeout=` on its Windows `subprocess.run` (`tests/test_run_test_gate.py:1654-1664`) goes into the wave's one consolidated follow-up issue as a checklist item. The orchestrator files that issue and allocates its number under the BF rule. Its scope: a `timeout=` on the helper, and a decision on how `subprocess.TimeoutExpired` reads at the 13 call lines. It is out of S1b's scope (section 4: S1b may not change `_process_exists`).
- **S1b round 3, delta review of the one-step repair (2026-11-30, 08:48Z to 09:07Z; `logs/architect/inputs/s1b-review-round3.md`, gitignored). READY.** No must-fix; no new ordinary-reach P2 or worse in the cleanup's own logic, so the next brake (section 3) is not triggered and R2 is not taken. The diff was the prescribed one file, +4/-2; the REPLACE equals the candidate function. M0 passed (one probe, 0.188 s); C1 failed at the expected assertion with exactly the survivor note (26 probes, 10.297 s). Three residuals, scheduled, none repaired in S1b:
  1. P2, ordinary, not new: the shared helper's Windows PowerShell has no `timeout=` (`tests/test_run_test_gate.py:1654-1664`). A helper residual; it does not trip the brake.
  2. P3, injected-only, newly measured: the "120 s" self-expiry is not a literal ceiling. C1's child lived 120.135 s, because its timer starts after the pid is published and checks the deadline before sleeping (`:1910-1912` in the candidate). Applies to section 7's C1 row ("within 120 s of its start") and the docstring's "120 s ceiling".
  3. P3, injected-only, not new: formatting a diagnostic can raise inside the cleanup (already stated in the docstring).
  All three go to the wave's one consolidated follow-up issue (filed by the orchestrator, number under the BF rule). Items 2 and 3 are **not** repaired in the test text: the reviewed function stays byte-equal to the function in the oracle's blob `fd5ed85e7d6e` (`:1870-2009`), so the review's verdict holds for what lands. Section 7's C1 row is left as recorded (append-only); read its "within 120 s" as "about 120 s plus start-up and the last poll".
- **Third revision (2026-11-30, after round S1b-3).** Rebased on `53fb5cfd` (#1983 merged); tracker pairs P-1 and P-2 and the ledger regeneration added (section 10); operation order and acceptance updated. The section 5 SEARCH and REPLACE are unchanged.
